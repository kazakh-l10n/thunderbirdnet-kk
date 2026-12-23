"""Upload complete Thunderbird.net Kazakh resource files as approved translations in Pontoon."""

import argparse
from datetime import datetime, timezone
import json
import os
import subprocess
import sys
import time

import polib
import requests

from download import LOCALE, PONTOON, PROJECT, ROOT, resource_path

LOG_PATH = ROOT / "pontoon-upload.jsonl"
RESPONSE_BODY_LIMIT = 4096


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def local_resource_path(value):
    return resource_path(value.replace("\\", "/").removeprefix("translation/"))


def validate_po(resource, text):
    po = polib.pofile(text)
    seen = set()
    for entry in po:
        key = (entry.msgctxt, entry.msgid)
        if key in seen:
            raise ValueError(f"{resource}: duplicate entry {key!r}")
        seen.add(key)


def read_resource(resource, revision=None):
    path = f"translation/{resource.as_posix()}"
    payload = git("show", f"{revision}:{path}") if revision else (ROOT / path).read_bytes()
    if resource.suffix == ".po":
        validate_po(resource, payload.decode("utf-8"))
    return payload


def upload(session, resource, payload, log, *, revision=None):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project": PROJECT,
        "locale": LOCALE,
        "resource": resource.as_posix(),
    }
    if revision:
        record["commit"] = revision
    try:
        response = session.post(
            f"{PONTOON}/api/v2/upload/translations/",
            data={"project": PROJECT, "locale": LOCALE, "resource": resource.as_posix()},
            files={"uploadfile": (resource.name, payload, "text/plain")},
            timeout=60,
            allow_redirects=False,
        )
        record["http_status"] = response.status_code
        try:
            record["response"] = response.json()
        except ValueError:
            record["error"] = "Response was not JSON"
        if response.status_code != 200 or not isinstance(record.get("response"), dict):
            body = response.text
            _, _, token = session.headers.get("Authorization", "").partition(" ")
            if token:
                body = body.replace(token, "[REDACTED]")
            record["response_diagnostics"] = {
                "headers": {
                    name: response.headers[name]
                    for name in ("Content-Type", "X-Request-ID", "X-Correlation-ID", "CF-Ray")
                    if name in response.headers
                },
                "body": body[:RESPONSE_BODY_LIMIT],
                "body_truncated": len(body) > RESPONSE_BODY_LIMIT,
            }
    except requests.RequestException as error:
        record["error"] = type(error).__name__
        raise ValueError(f"{resource}: upload failed ({record['error']})") from error
    finally:
        log.write(json.dumps(record, ensure_ascii=False) + "\n")
        log.flush()

    if "response_diagnostics" in record:
        print(f"{resource}: response {json.dumps(record['response_diagnostics'])}", file=sys.stderr)
    if response.status_code != 200:
        detail = f"HTTP {response.status_code}"
        if response.status_code == 429 and response.headers.get("Retry-After"):
            detail += f" (Retry-After: {response.headers['Retry-After']})"
        raise ValueError(f"{resource}: Pontoon returned {detail}")
    result = record.get("response")
    if not isinstance(result, dict):
        raise ValueError(f"{resource}: expected a JSON object from Pontoon")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resources", nargs="*", help="Resource paths relative to translation/")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--base", help="Select files under translation/ changed since this Git revision")
    selection.add_argument("--commit", metavar="REV",
                           help="Upload the versions of translation files changed by this Git commit")
    parser.add_argument("--resume-from", metavar="RESOURCE",
                        help="Start at this resource in the selection, including the resource itself")
    parser.add_argument("--limit", type=int, help="Process up to this many resources")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="List files without uploading")
    mode.add_argument("--send", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    revision = None
    named_resources = list(dict.fromkeys(map(local_resource_path, args.resources)))
    if args.commit:
        revision = git("rev-parse", "--verify", "--end-of-options",
                       f"{args.commit}^{{commit}}").decode().strip()
        _, *parents = git("rev-list", "--parents", "-n", "1", revision).decode().split()
        comparison = [*parents[:1], revision]
        paths = git("diff-tree", "--root", "--no-commit-id", "-r", "--name-only", "-z",
                    "--diff-filter=AM", "--no-renames", *comparison,
                    "--", "translation/").decode("utf-8").split("\0")
        resources = [local_resource_path(name) for name in paths if name]
        if named_resources:
            missing = [resource.as_posix() for resource in named_resources if resource not in resources]
            if missing:
                parser.error("not added or modified by this commit: " + ", ".join(missing))
            resources = named_resources
    elif named_resources:
        resources = named_resources
    elif args.base:
        baseline = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}").decode().strip()
        paths = git("diff", "--name-only", "-z", "--diff-filter=AM", "--no-renames",
                    baseline, "--", "translation/").decode("utf-8").split("\0")
        resources = [local_resource_path(name) for name in paths if name]
    else:
        parser.error("specify a resource path, --base, or --commit")

    if args.resume_from:
        resource = local_resource_path(args.resume_from)
        if resource not in resources:
            parser.error(f"{resource} is not in the selected resources")
        resources = resources[resources.index(resource):]

    batch = [(resource, read_resource(resource, revision)) for resource in resources[:args.limit]]
    origin = f" from commit {revision[:12]}" if revision else ""
    print(f"{len(batch)} complete resources selected{origin}.", flush=True)
    if args.dry_run or not batch:
        for resource, payload in batch:
            print(f"{resource}: {len(payload)} bytes")
        return 0

    token = os.environ.get("PONTOON_PAT", "").strip()
    if not token:
        parser.error("set PONTOON_PAT in this terminal before uploading")
    issues = False
    with LOG_PATH.open("a", encoding="utf-8", newline="\n") as log, requests.Session() as session:
        print(f"Upload log: {LOG_PATH.name}", flush=True)
        session.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/json"})
        for index, (resource, payload) in enumerate(batch):
            if index:
                time.sleep(2.2)
            result = upload(session, resource, payload, log, revision=revision)
            print(f"{resource}: {json.dumps(result)}", flush=True)
            issues |= bool(result.get("undefined_keys_count"))
    return int(issues)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.CalledProcessError, requests.RequestException) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
