# Thunderbird.net Kazakh translation review

`translation/` holds the Kazakh gettext resource exported by Pontoon for Thunderbird.net (`kk/thunderbirdnet`). Each `.po` file contains both the English source strings (`msgid`, comments, and references) and Kazakh translations (`msgstr`), so no separate `source/` directory is needed.

## Sync from Pontoon

Run from this directory with Python 3.10 or later (for example, `%USERPROFILE%\venv-po\Scripts\python.exe`). Downloads are public. Install the dependencies for PO review and uploads with `python -m pip install -r requirements.txt`.

```powershell
git status --short -- translation
python download.py --sync
git diff --stat -- translation
```

Preserve local work before syncing because changed downloads replace local copies. `--sync` fetches every resource listed for Kazakh Thunderbird.net. It leaves byte-identical files untouched and reports obsolete files without deleting them. Check for failed downloads before committing the sync as the baseline for the next review.

Pass a resource path to sync just that file. Running `python download.py` without a mode fills in missing files.

## Review new and changed messages

1. Translate untranslated entries and review fuzzy entries in `translation/LC_MESSAGES/messages.po`.
2. Keep wording consistent with `../mozillaorg-kk/translation/` and `../firefoxcom-kk/translation/`.
3. Follow the Kazakh style guide, glossary, and batch workflow in [AGENTS.md](AGENTS.md). Check edited `.po` files with `polib` for valid syntax, duplicate keys, preserved placeholders and HTML tags, and valid plural forms. Run `git diff --check -- translation/`.
4. Commit the reviewed Kazakh changes separately from the sync. Use that review commit or the affected resource paths when uploading.

`python download.py --list` shows counts of pending suggestions and approved entries in Pontoon. Use the Unreviewed filter to review them in the editor. [Pontoon's Kazakh Thunderbird.net editor](https://pontoon.mozilla.org/kk/thunderbirdnet/)

## Upload reviewed translations

Run in the terminal where `PONTOON_PAT` is set. Pass one or more resource paths to upload the current working-tree copies. To select files added or modified anywhere under `translation/` since the sync, use `--base` with the sync commit. Add new files to Git so the comparison can see them.

```cmd
python upload.py LC_MESSAGES/messages.po --dry-run
python upload.py LC_MESSAGES/messages.po
python upload.py --base BASE_REV --dry-run
python upload.py --base BASE_REV
```

Use `--commit REV` to select translation files added or modified by one commit and upload the versions stored in that commit. Merge commits are compared with their first parent. Include resource paths to upload only those files from the selected commit.

```cmd
python upload.py --commit REV --dry-run
python upload.py --commit REV
```

The script uploads the complete contents of each selected file. Pontoon requires translator rights and either replaces the current approved translation or approves a matching suggestion. This includes entries that changed in Pontoon after the local export. Each response reports updated entries, unchanged entries, and unknown keys. If Pontoon reports an unknown key, check the resource path and key against the current Pontoon resource before retrying.

The script appends one JSON record per upload attempt to `pontoon-upload.jsonl`, including the resource, UTC timestamp, HTTP status, and Pontoon's JSON response when available. For failed uploads or unexpected responses, it also shows and logs up to 4,096 characters of the response body, the content type, and any request IDs it receives. Git ignores the log, and dry runs leave it alone.

If an upload stops, find the failed resource in the terminal output or the log. Reuse the same selection with `--resume-from` to retry that file and continue through the remaining files.

```cmd
python upload.py --base BASE_REV --resume-from LC_MESSAGES/messages.po
```

[REST API and authentication](https://pontoon.mozilla.org/docs/dev/api/) · [Downloading translations](https://pontoon.mozilla.org/docs/localizer/translate/) · [Thunderbird's thunderbird.net-l10n repository](https://github.com/thundernest/thunderbird.net-l10n)
