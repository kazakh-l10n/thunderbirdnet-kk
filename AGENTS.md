# Thunderbird.net Kazakh translation review

## Compare and translate

- Edit Kazakh gettext resources in `translation/` in place (`LC_MESSAGES/messages.po`). The PO file already contains each English `msgid` (and `msgid_plural`, `msgctxt`, extracted comments `#.`, and source references `#:`), so no separate `source/` directory is needed.
- Inspect and edit entries using Python's `polib`.
- Translate untranslated and review fuzzy entries in Kazakh. Preserve `msgctxt`, `msgid`, `msgid_plural`, comments, occurrences, and flags (remove `fuzzy` once reviewed). For plural entries, populate `msgstr[0]` (and any required plural forms matching the PO header `Plural-Forms`).
- When a sync reverts a reviewed translation, compare the previous wording in Git history with the current English `msgid` before restoring it. Leave unrelated approved translations intact.
- Work in batches of 50 entries, ordered by position in `translation/LC_MESSAGES/messages.po`. Count each entry once.

## Shared terminology and style

- Follow `../translate/data/locales/kk/rules.md` and `../translate/data/locales/kk/glossary.po`.
- Reuse and stay consistent with approved wording in `../mozillaorg-kk/translation/` and `../firefoxcom-kk/translation/` (and `../firefox-kk/translation/` where applicable).
- Use «Интернет» for “Internet”, «веб» for the Web, «мәселелерді шешу» for general troubleshooting, «адрес» for “address”, «курсор» for “cursor”, and «қол жеткізу» for the verb “access”. Use «өшіру» for “remove” and «сөндіру» for “disable”.
- Preserve printf/Python placeholders (e.g. `%(name)s`, `%s`), HTML tags/attributes, escapes, punctuation, and significant line breaks. Keep UTF-8 and LF line endings.

## Verification

- Parse edited `.po` files with `polib.pofile()`. Check for duplicate `(msgctxt, msgid)` keys, matching placeholders and HTML tags, valid plural forms, and no unintended changes to `msgid`/`msgctxt`.
- Run `git diff --check -- translation/`. Report any remaining untranslated or fuzzy entries and the last entry reviewed when work is incomplete.
