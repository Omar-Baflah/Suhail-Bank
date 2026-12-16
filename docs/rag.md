# Knowledge base (RAG)

7 documents → 53 sections → Dify knowledge base. Every choice below was tested.

| Choice | What we did | Why |
| --- | --- | --- |
| Extraction | Hand-reviewed text, checksum-locked | Parsers broke Arabic. Best parser: 18/32 checks. Reviewed text: 32/32 |
| Chunking | 1 chunk = 1 document section | Keeps rule + table + section number together. 18/18 sections intact vs 7/18 with fixed 500-character chunks |
| Embedding | `nomic-embed-text` (local, Ollama) | Free and private. Weak in Arabic (found 4/18 alone), so not used for search |
| Search mode | Full-text, top 5, with Arabic word expansion | Found 17/18 sections in top 5. Vector and hybrid did not do better |
| Reranker | None | Top 5 already right. Would cost GPU and time for no gain |

## Extraction

PDF parsers mixed up Arabic letter order and table columns:

| Parser | Arabic phrase checks passed |
| --- | ---: |
| pypdf | 18/32 |
| pdfplumber | 7/32 |
| pdfplumber + our layout fix | 32/32 |

So every document was transcribed, checked by eye against the original, and saved in [ingestion/reviewed/](../ingestion/reviewed). A checksum locks each file. If text changes, upload fails. No OCR needed: all PDFs have real text.

## Arabic

- Original files never change. Only the search copy is cleaned.
- Cleaning: split ligatures (NFKC), remove diacritics, tatweel and direction marks, أ/إ/آ → ا, ى → ي, Arabic digits → 0-9, ٪ → %.
- Dify search needs exact words, so [app/query.py](../app/query.py) adds spelling variants (الغاء → إلغاء, البطاقه → البطاقة) and English↔Arabic terms.

## Conflicting documents

Newer rule wins from its start date. Older periods use the older rule.

| Topic | Rule used |
| --- | --- |
| Complaints before 2025 | Complaints Policy 2023 (v1) |
| Complaints from 1 Jan 2025 | Complaints policy v2 (replaces v1) |
| Card dispute limit | 0.80% (risk statement) → 0.60% from 1 Jul 2025 (RMD memo) |
| Risk limits | Risk appetite statement 2025 (no newer one) |

## Search test

18 test questions (9 English, 9 Arabic), each with one correct section:

| Search | Found in top 5 |
| --- | ---: |
| Plain keyword (BM25) | 9/18 |
| **Keyword + Arabic/English word list** | **17/18** |
| Vector (Nomic) | 4/18 |
| Hybrid (keyword + 25% vector) | 17/18, ranked worse |

Full numbers: [ingestion/retrieval.json](../ingestion/retrieval.json).

## Reranking

Not used:

- Only 53 sections. Top 5 already holds the right one.
- The verifier rejects any number not in the cited text, so a bad passage can't sneak into an answer.
- A reranker is a third model on the same GPU: slower, with no measured gain.

For a big bank-wide library: add one (BGE reranker v2 m3) and keep it only if tests improve. See [production path](../README.md#production-path).

## Upload to Dify

1. Create an empty knowledge base: High Quality, `nomic-embed-text`, full-text search, top 5, no reranker, no score threshold.
2. Set `DIFY_API_URL`, `DIFY_DATASET_ID`, `DIFY_DATASET_KEY` (in `.env`).
3. Run `python -m ingestion.upload --upload`. It sends the 7 documents split by section, then checks all 53 sections match the reviewed text. Any mismatch = fail.
4. Select the knowledge base in the Chatflow's "Bank policies" node.

Rebuild or re-test from scratch:

```powershell
python -m ingestion.extract     # re-run the extraction checks
python -m pytest ingestion -q
python -m ingestion.benchmark   # re-run the search test
```
