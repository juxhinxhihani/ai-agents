---
description: Write the change record for the staged change and append it to the Word docs
---
Load the `business-tech-docs-word` skill. Write `docs/changes/YYYY-MM-DD-<slug>.md` for the staged change $ARGUMENTS using the template, then append it to `docs/word/Business-Documentation.docx` and `docs/word/Technical-Documentation.docx` with `scripts/docs-append.py`. Stage the record and both .docx files.
