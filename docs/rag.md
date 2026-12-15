# Knowledge base and retrieval review

The submission includes the seven original bank documents, approved Markdown, source and transcription checksums, a local benchmark and a loopback-only Dify importer. Live verification matched 53 sections across seven documents. A 1,000-token ceiling split sections in the handbook and fee schedule. Raising the ceiling and reindexing those documents restored section integrity.

## Rebuild and inspect

Run from the project root in the development environment.

```powershell
python -m ingestion.extract
python -m pytest ingestion -q
python -m ingestion.upload
python -m ingestion.benchmark
```

The last command uses local Ollama with `nomic-embed-text` and overwrites the retrieval report. The extraction command writes local diagnostics under `ingestion/.audit/` and refreshes [the extraction report](../ingestion/extraction.json). Keep the audit directory, benchmark cases, development material and evaluation files out of Dify.

[The manifest](../ingestion/manifest.json) pins the original bytes and each reviewed UTF-8 transcription with LF line endings. The builder rejects changed or duplicate sources, missing files and unreviewed additions. Source and section references are embedded in each passage because metadata can be lost during export. Reuse the existing KB for unchanged inputs. A change requires checking the new edition, updating the affected transcript, dates, scope, checksums, tests and any corresponding analytics rules, then rebuilding in a separate KB. There is no automatic approval or live incremental patching.

### Extraction evidence

All nine PDF pages had embedded text. Visual review of rendered pages confirmed the column order, thresholds, fee notes and section continuations. OCR would introduce a second transcription risk. The same 32 supplied diagnostic probes were rerun against the originals. Matching requires a phrase on the correct page after Unicode compatibility normalization, stripping format and combining marks and collapsing whitespace and table separators.

| Parser | Matches | Median ms for five PDFs |
| --- | ---: | ---: |
| pypdf 6.21.4 | 18/32 | 64.3 |
| pdfplumber 0.11.9 default | 7/32 | 244.7 |
| pdfplumber with layout pass | 32/32 | 236.9 |

Three measured runs followed one warm-up. The earlier 19/32 pypdf result used another version. These probes do not establish general accuracy or correct table alignment. The DOCX audit used python-docx 1.2.0 in document order and matched 57 top-level paragraphs and six tables containing 32 rows including headers. Word citations use sections, since pagination depends on rendering.

The layout pass is specific to these PDFs. It groups glyphs by vertical position, separates columns at horizontal gaps, preserves ligature contents, restores Arabic reading order and keeps numeric and Latin runs readable. It quarantines near-zero-width DejaVu glyphs with positions for inspection, including apparent digits. Do not apply this heuristic to new fonts without rendered-page review.

The builder uses [reviewed Markdown](../ingestion/reviewed/) from the supplied extraction review. The audit checks its fidelity and does not regenerate the editorial corrections. These include the bilingual fee table and amendment, the memo header and previous/new columns, complaint table headers, numbered clauses and displaced percent signs. Some diacritics and punctuation differ from print. Local package metadata identifies pdfplumber and python-docx as MIT and pypdf as BSD-3-Clause. Preserve applicable notices if redistributing dependencies. [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) was used separately for visual inspection. Its AGPL/commercial licensing warrants review before incorporating or redistributing it. No renderer or model weights are bundled.

## Chunking and historical scope

The builder emits 53 passages ranging from 189 to 1,108 characters including metadata, with median 394. It keeps clause numbers, KPI conditions, unit labels, headers, row values and effective dates together. Complaint policy sections 3 and 7 span pages and retain both page references. Missing or oversized evidence calls for human review. The small collection does not need recursive splitting.

A local comparison used the same 18 development probes and current glossary search. The fixed baseline collapsed whitespace, joined the prepared sections per source and wrapped at 500 characters without overlap or breaking words or hyphens. This approximates the observed passage size. A strict hit required the entire targeted section body from its heading onward in one retrieved passage from the correct source. This intentionally measures completeness and favors structural boundaries. It does not measure how often a partial passage would suffice.

| Layout | Passages | Intact targets | Complete targets in top five |
| --- | ---: | ---: | ---: |
| Fixed windows | 46 | 7/18 | 7/18 |
| Sections | 53 | 18/18 | 18/18 |

For reproducibility, run this from the repository root with Python. The source order comes from the manifest.

```python
from itertools import groupby
from textwrap import wrap
from ingestion.build import corpus
from ingestion.benchmark import PROBES
from ingestion.search import rank

docs = corpus()
fixed = []
for source, rows in groupby(docs, lambda row: row["source"]):
    text = " ".join(" ".join(row["text"].split()) for row in rows)
    for piece in wrap(text, 500, break_long_words=False, break_on_hyphens=False):
        fixed.append(dict(source=source, text=piece))
for index in (fixed, docs):
    intact = hits = 0
    for _, query, target in PROBES:
        gold = next(c for c in docs if c["id"] == target)
        body = " ".join(" ".join(gold["text"].splitlines()[2:]).split())
        def match(c):
            return c["source"] == gold["source"] and body in " ".join(c["text"].split())
        intact += any(map(match, index))
        hits += any(map(match, rank(query, index)[:5]))
    print(len(index), intact, hits)
```

The 2023 complaint policy applies from 1 March 2023 through 31 December 2024. Use v2 for complaints opened from 1 January 2025. Apply the RMD amendment only to the credit card dispute row from Q3 2025. Read the fee table with the SAR-equivalent note and apply the correct year. The risk statement continues until replaced. No later statement is supplied. Retrieval alone cannot settle conflicts. Require the relevant dated evidence for policy answers and use the analytics rules for comparisons. Query wording can still confuse version selection.

## Retrieval evidence

[The recorded trial](../ingestion/retrieval.json) used nine English and nine Arabic development queries, including cross-language cases, each labeled to a single target section. Reciprocal rank is zero for missing targets. Results precede the addition of English inflections for escalations and reviews after a missed complaint escalation query. The structural comparison above includes that change and is a tuned replay. Neither trial is a held-out evaluation or a Dify score.

| Local search | Recall@1 | Recall@3 | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| BM25 | .278 | .500 | .500 | .405 |
| BM25 with bilingual glossary | .722 | .889 | .944 | .814 |
| Nomic vector | .111 | .167 | .222 | .194 |
| Nomic with 0.5 cutoff | .111 | .167 | .222 | .186 |
| Glossary hybrid, 25% vector | .722 | .833 | .944 | .800 |
| Glossary hybrid, 50% vector | .722 | .833 | .889 | .792 |
| Glossary hybrid, 75% vector | .556 | .722 | .833 | .680 |

Glossary search reached 8/9 English and 9/9 Arabic targets at five. Nomic reached 2/9 in each language. Hybrid scoring mixes the embedding dot product with BM25 divided by the best lexical score. A separate neural reranker was not tested. Nomic returned 768 dimensions, indexed 53 passages in 1.549 s and showed 323 MB in Ollama on GPU. Query embedding and local scoring took 39.27 ms median and 4,282.82 ms p95. With 18 observations, nearest-rank p95 is the maximum. The machine was shared with concurrent development. No service-level claim follows from this result.

The [Ollama embedding provider](https://github.com/langgenius/dify-official-plugins/blob/main/models/ollama/models/text_embedding/text_embedding.py) uses the embed API. The installed [Nomic v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) is Apache-2.0. Alternatives include [BGE-M3](https://huggingface.co/BAAI/bge-m3) (MIT, 1,024 dimensions), [multilingual E5 base](https://huggingface.co/intfloat/multilingual-e5-base) (MIT, 768) and [Qwen3 Embedding 0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) (Apache-2.0, default 1,024). [BGE](https://ollama.com/library/bge-m3) and [Qwen](https://ollama.com/library/qwen3-embedding) have Ollama tags. The alternatives were unavailable locally. Benchmark them with the appropriate query instructions, watch GPU residency alongside Qwen2.5 and rebuild the index when changing models.

## Dify binding and acceptance

1. Configure the private Ollama provider and register the installed embedding model. Create a dedicated empty knowledge base with High Quality indexing. Choose [General chunking](https://docs.dify.ai/en/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text). Parent-child retrieval can return larger parent passages for small matches, but here sections already carry the relevant context. No parent-child trial was run.
2. Use [full-text retrieval](https://docs.dify.ai/en/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods) with bilingual query expansion, top five, score threshold disabled and no external reranker. High Quality makes hybrid experiments possible. The app query expansion and Dify tokenizer differ from the local glossary baseline. Verify the actual effective top K in the node and KB preview.
3. Set process environment variables `DIFY_API_URL` (for example `http://127.0.0.1:8080/v1`), `DIFY_DATASET_ID` (KB UUID) and `DIFY_DATASET_KEY` (Knowledge API key). The importer reads the process environment only. Never put the key in a workflow or command history.
4. Run `python -m ingestion.upload --upload` once. The [document API](https://github.com/langgenius/dify/blob/main/api/controllers/service_api/dataset/document.py) receives seven documents with custom section delimiters, 2,000-token ceiling, zero overlap and cleanup disabled. The script refuses a populated KB. After indexing, `python -m ingestion.upload --verify` checks all enabled segments in order against the approved text. A mismatch blocks acceptance. Inspect the split preview and whitespace handling before retrying in a fresh KB.
5. Bind the verified KB to the Chatflow retrieval node in Studio, confirm the provider and inspect retrieved content. Each passage must begin with the original filename and section in square brackets. Try English card terms, Arabic FX rates, historical and current complaint deadlines and the July dispute amendment. Check applicability and citation accuracy separately. An answer can contain a supported number with the wrong meaning. Preserve the successful DSL export and rerun the API evaluation.
