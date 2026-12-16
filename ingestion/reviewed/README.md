# Reviewed transcriptions

> One hand-checked, checksum-pinned Markdown file per bank document. These are what the knowledge base indexes.

The file name is the key used in passage IDs: for example, `v2.5` is section 5 of `v2.md`. The Chatflow refers to these IDs, so keep the names stable. Checksums are in [manifest.json](../manifest.json).

| File | Source document |
| --- | --- |
| card.md | الشروط_والأحكام_البطاقات_الائتمانية.pdf (credit card terms) |
| fee.md | Fee_Schedule_2026_جدول_الرسوم.pdf |
| handbook.md | KPI_Definitions_Handbook_v3.1.docx |
| memo.md | RMD_Memo_2025-031.pdf |
| risk.md | بيان_الرغبة_في_المخاطر_2025.docx (risk appetite statement) |
| v1.md | Complaints_Policy_2023.pdf (complaints policy, version 1) |
| v2.md | سياسة_معالجة_الشكاوى_الإصدار_2.pdf (complaints policy, version 2) |

> [!WARNING]
> Do not edit these files casually. Any change alters the checksum, so the upload check and the Chatflow's evidence gate will reject the passage until the manifest is updated and the app is rebuilt.

## Adding a document

Indexing fails closed. `ingestion/build.py` stops with "Review new or missing documents before indexing" while `documents/` holds a file that has no reviewed transcription, and the Chatflow only accepts passages whose checksum it was built with. To add a file:

1. Copy it into `documents/`.
2. Draft the text with the same extractors: `extract_pdf(path, "layout", {})` in `ingestion/extract.py` for a PDF, python-docx for a DOCX. Then correct it against the original: Arabic letter forms, right-to-left numbers and percent signs, and table rows.
3. Save it here as `<key>.md`. The first line is `Source — <file name>`, each page starts with `## Page N`, and each clause with `## N. Title`, so passages get section citations.
4. In `ingestion/build.py`, add the key to `SCOPE` with a one-line effective-date or version note. In `ingestion/manifest.json`, add the key with `source`, the file's `sha256` and the transcription's `review_sha256` (computed with LF line endings).
5. For a PDF, add a few `["<key><page>", "<exact phrase>"]` checks to `ingestion/probes.json`. Then run `python -m ingestion.extract` and `pytest`.
6. Upload with `python -m ingestion.upload --upload` (needs `DIFY_API_URL`, `DIFY_DATASET_ID` and `DIFY_DATASET_KEY`).
7. Rebuild the Chatflow with `python -m app.build --dataset <KB id>`, then import, publish and re-run the evaluation, because the approved passage checksums are compiled into the workflow.
