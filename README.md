# Ask Suhail Bank · اسأل بنك سهيل

An Arabic and English assistant for seven banking documents and three synthetic retail datasets. The Python engine computes amounts and ratios. Qwen interprets questions and explains retrieved clauses. Source files are preserved under `documents/` and `data/`.

**Integration status** — Local inference, retrieval, analytics, package content and evaluation have been exercised. [Chatflow YAML](app/suhail.yml) is generated and unbound. [The package](plugin/suhail_analytics.difypkg) is an unsigned ZIP candidate. Neither has been installed in Dify. A Studio export, live debugging, API measurements and public URL remain outstanding. See [release review](docs/review.md).

## Architecture

```mermaid
flowchart LR
  U[Question] --> G[Input guard]
  G --> Q[Qwen2.5 14B via Ollama]
  Q --> R[Validate intent and entities]
  S[Conversation request] --> R
  R --> S
  R -->|Documents| K[Expand query and retrieve sections]
  K --> V[Check hashes and policy editions]
  V --> L[Qwen explanation]
  L --> C[Validate numbers and citations]
  R -->|Data or combined| T[Four Dify tools]
  T --> P[Strict schemas and pandas]
  D[CSV snapshots] --> P
  B[Reviewed policy rules] --> P
  P --> F[Bilingual templates and citations]
  R -->|Unsupported| X[Refuse or clarify]
```

- [Chatflow](app/README.md) explicitly selects a tool or document retrieval. Financial comparisons use reviewed dated rules with source sections. They do not require another model call or a live similarity search for each threshold. This trades manual rule maintenance for stable comparisons. Unmodeled mixed questions are limited. The two model nodes run sequentially only on the document path.
- [Analytics](plugin/README.md) uses pandas for auditable, vectorized operations on 137,261 rows and Pydantic for bounded request schemas. Currency uses integer minor units and Decimal arithmetic. The engine compares before rounding. A larger dataset could replace the storage layer with a parameterized database.
- [Data quality](docs/data.md) explains the single financing snapshot, missing complaint extension flag, 32 open complaints and 262 balances above principal. Calendar quarters use Gregorian dates. The Hijri lookup covers only verified dates in the supplied range.
- [Retrieval](docs/rag.md) uses 53 reviewed, checksum-pinned sections. Arabic glyph order and table corrections are verified separately. Local glossary BM25 reached 17/18 target sections at five on development probes, versus 4/18 with Nomic alone. Dify full-text retrieval requires its own benchmark.
- Normalization keeps raw files intact, folds script variants and bidirectional marks on search copies and preserves decimals, dates and percentages. Field-specific aliases map regions before grouping. Unknown names reaching the plugin are rejected. A model can still omit an entity. Bare quarter follow-ups replace the previous quarter and recompute, with state limited to the conversation.
- No dynamic queries or row-returning tools. The plugin validates payloads independently, limits grouping and logs summaries to stderr. The evidence gate requires exact approved passages. Financial prose, unusual dates, adversarial instructions and indirect disclosure still require monitoring.

## Windows setup

Use Python 3.12, uv, Git, Ollama and Docker Desktop with Compose. These PowerShell examples start at the repository root. The local core was tested with CPython 3.12.13. The [SDK](https://pypi.org/project/dify-plugin/0.11.1/) requires Python 3.12 or later. The SDK and CLI were unavailable for the local run. Use separate environments if their dependencies differ.

```powershell
$env:PYTHONUTF8 = '1'
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-core.txt
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe plugin/offline.py compute_kpi plugin/example.json
ollama list
.venv/Scripts/python.exe -m app.local "Did the credit card dispute rate breach the limit in Q3 2025?"
```

On a new host, pull `qwen2.5:14b` and `nomic-embed-text` through Ollama if missing. No paid service is needed. Keep Ollama private. The core environment suffices for offline replay and tests. For the complete development dependencies run the following on a networked machine. Top-level versions are pinned. Full dependency resolution remains unverified.

```powershell
uv venv --python 3.12 .dify-venv
uv pip install --python .dify-venv/Scripts/python.exe -r requirements.txt
.dify-venv/Scripts/python.exe -m ingestion.extract
.venv/Scripts/python.exe -m ingestion.upload
.venv/Scripts/python.exe -m app.build
```

Extraction was separately exercised with the versions in [extraction.json](ingestion/extraction.json). The upload command above performs a dry run. Follow [Dify setup](app/README.md) to create the KB, bind the workflow and test publication. Root .env.example documents process variables for upload and evaluation. These clients read environment variables directly. The plugin reads plugin/.env. Keep these credentials separate.

## Running in debug mode

**Offline fallback, tested.** Run the core setup first. The following uses the same dispatch and computation functions as the SDK adapter. Expect 53 disputed out of 7,608 eligible transactions, 0.70% displayed and a breach of 0.60% effective July 1.

```powershell
.venv/Scripts/python.exe plugin/offline.py compute_kpi plugin/example.json
.venv/Scripts/python.exe -m pytest plugin/tests -q
```

**Remote debug, pending live verification.** Start the private instance and install the SDK as above. In Dify Plugins open remote debugging. Use the exact listener and temporary key shown there. The example assumes a local listener on 5003. Avoid exposing that port to the network. From the root run the following, saving the edited file before starting Python.

```powershell
Set-Location plugin
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
../.dify-venv/Scripts/python.exe -m main
```

Check the [SDK settings](https://github.com/langgenius/dify-plugin-sdks/blob/main/src/dify_plugin/config/config.py). Use INSTALL_METHOD=remote, REMOTE_INSTALL_HOST, REMOTE_INSTALL_PORT and REMOTE_INSTALL_KEY. Dify must show a debugging plugin. Bind the debugging tools in Studio. Run the Q3 question and check the terminal JSON for action, validated parameters, normalized filters, cohort count, policy, outcome and timing. Try an unknown region directly in a tool test and confirm UNKNOWN_REGION. Stop with Ctrl+C, add a scoped alias in bank/entities.py, rerun the test and restart the same command. Recheck through Studio without packaging. Return to root with `Set-Location ..`. Revoke the temporary key after rehearsal.

## Packaging and release

Download and verify the [official CLI](https://github.com/langgenius/dify-plugin-daemon/releases) and make its executable available as dify. Run `.venv/Scripts/python.exe scripts/package.py` from the root. It stages the SDK layout with an explicit file allowlist and the three CSVs, invokes `dify plugin package suhail_analytics` and checks archive contents. The included candidate was built with `scripts/package.py --archive` because CLI access was blocked. This mode does not perform official validation or signing.

After official packaging, use Plugins → Install from local package on an instance that accepts the package's trust chain. Compare an installed query and an error with debug mode. Never disable signature checks for convenience. Import and re-export the bound DSL and complete the [private hosting checklist](app/README.md) before requesting public access.

## Tests and evaluation

```powershell
.venv/Scripts/python.exe -m pytest -q --cov=bank --cov=bridge --cov=app
.venv/Scripts/ruff.exe check app plugin ingestion eval scripts tests
.venv/Scripts/python.exe scripts/profile_data.py
.venv/Scripts/python.exe scripts/bench.py
New-Item -ItemType Directory -Force .local | Out-Null
.venv/Scripts/python.exe -m app.local --suite eval/sample_questions.json --out .local/sample.json
.venv/Scripts/python.exe eval/evaluate.py --replay .local/sample.json
```

For live scoring set DIFY_API_BASE including /v1 and DIFY_APP_KEY through secure process configuration. Run `.venv/Scripts/python.exe eval/evaluate.py`. Repeat with `--suite development` or `--suite heldout`. Each item uses a fresh user ID. The [chat API](https://docs.dify.ai/api-reference/chat-messages/send-chat-message) receives only the question and request metadata. Results go to eval/dify_*.json. Nonzero exit indicates a failure. Keep all evaluation materials outside the knowledge base.

**Local evidence** — 150 tests passed, 83% statement coverage across bank, bridge and app. The original suite scored 10/10 locally, development 42/42 and internal held-out 45/50. Repeated evaluation and template overlap limit generalization. Read [failure analysis](eval/failure_analysis.md) before interpreting these results. No live Dify score exists.

[Performance](docs/performance.json) for Q3 dispute rate was 432 ms on first load and 8.09 ms median, 8.80 ms p95 on 40 repeated calls. DataFrames occupied approximately 35 MB combined, excluding interpreter overhead. Ollama reported Qwen at 9.5 GB and 100% GPU with 4,096 context. A cold extraction took 7.69 s including 7.04 s load. Three subsequent extractions took 0.47–0.68 s. Another reload took 172 s during GPU saturation, so cold starts can exceed request timeouts. The original local question replay had 722 ms median and 1.63 s p95. These figures exclude Dify, browser transport and multiple concurrent users.

Future work should prioritize live provider parity, broader time and location interpretation, semantic checks for table values, and testing multilingual embeddings against an independently authored corpus.
