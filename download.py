"""Download Thunderbird.net Kazakh gettext resources from Pontoon."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PONTOON = "https://pontoon.mozilla.org"
LOCALE = "kk"
PROJECT = "thunderbirdnet"


def resource_path(value):
    path = PurePosixPath(value)
    if (
        path.is_absolute() or not path.parts or ".." in path.parts
        or any(char in value for char in '\\:*?"<>|\0')
        or path.as_posix() != value
    ):
        raise ValueError(f"Invalid resource path: {value!r}")
    return path


def catalog():
    request = Request(
        f"{PONTOON}/{LOCALE}/{PROJECT}/parts/",
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
    )
    with urlopen(request, timeout=60) as response:
        return {
            resource_path(row["title"]): row
            for row in json.load(response)
            if row["title"] != "all-resources"
        }


def save(path, data, *, sync):
    status = "added"
    if sync and path.is_file():
        if path.read_bytes() == data:
            return "unchanged"
        status = "modified"
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            temporary.write(data)
        except BaseException:
            temporary.close()
            temp_path.unlink()
            raise
    try:
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)
    return status


def download_translation(path, *, sync):
    query = urlencode({"slug": PROJECT, "code": LOCALE, "part": str(path)})
    with urlopen(f"{PONTOON}/translations/?{query}", timeout=60) as response:
        if response.headers.get_content_disposition() != "attachment":
            raise ValueError("Pontoon did not return a resource attachment")
        return save(ROOT / "translation" / path, response.read(), sync=sync)


def report(tree, paths, results, args):
    counts = Counter(results.values())
    if not args.sync:
        print(f"{tree}/: {len(results) - counts['failed']} downloaded, "
              f"{len(paths) - len(results)} already on disk.", flush=True)
        return

    for path, status in results.items():
        if status in ("added", "modified"):
            print(f"{status}  {tree}/{path}")
    if not args.resources:
        root = ROOT / tree
        extensions = {".po", ".ftl", ".properties", ".ini", ".dtd"}
        local = {PurePosixPath(file.relative_to(root)) for file in root.rglob("*")
                 if file.suffix in extensions and file.is_file()}
        for path in sorted(local.difference(paths)):
            print(f"obsolete (kept)  {tree}/{path}")
            counts["obsolete"] += 1
    statuses = ("added", "modified", "unchanged", "obsolete", "failed")
    print(f"{tree}/: " + ", ".join(f"{counts[key]} {key}" for key in statuses), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resources", nargs="*", metavar="RESOURCE",
                        help="Pontoon paths. Defaults to every Thunderbird.net Kazakh resource.")
    parser.add_argument("--list", action="store_true", help="List resources and pending counts.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--refresh", action="store_true", help="Replace existing local copies.")
    mode.add_argument("--sync", action="store_true",
                      help="Update changed files and report changes. Keep obsolete files.")
    args = parser.parse_args()
    if args.sync and args.list:
        parser.error("--sync cannot be used with --list.")

    available = catalog()
    paths = sorted({resource_path(value) for value in args.resources} if args.resources else available)
    unknown = set(paths).difference(available)
    if unknown:
        parser.error("Unknown resource(s): " + ", ".join(map(str, sorted(unknown))))
    if not paths:
        parser.error("No matching resources.")
    if args.list:
        for path in paths:
            row = available[path]
            print(f"{row['unreviewed']:4} unreviewed  {row['approved']:4}/{row['total']:<4}  {path}")
        return 0

    update = args.refresh or args.sync
    to_download = [path for path in paths if update or not (ROOT / "translation" / path).is_file()]
    translations = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {path: pool.submit(download_translation, path, sync=args.sync) for path in to_download}
        for path, future in futures.items():
            try:
                translations[path] = future.result()
            except (OSError, ValueError) as error:
                translations[path] = "failed"
                print(f"Kazakh download failed for {path}: {error}", file=sys.stderr)
    report("translation", paths, translations, args)
    return int("failed" in translations.values())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
