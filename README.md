<div align="center">

<img src="plugin/_assets/icon.svg" alt="Ask Suhail Bank" width="96">

# Ask Suhail Bank · اسأل بنك سهيل

**A bilingual Arabic/English RAG and analytics agent built in Dify.**

![Dify](https://img.shields.io/badge/Dify-1.21.0_self--hosted-1C64F2)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![Model](https://img.shields.io/badge/LLM-Qwen2.5_14B_(Ollama)-555)
![Tests](https://img.shields.io/badge/tests-199_passing-2EA44F)
![Eval](https://img.shields.io/badge/live_eval-102%2F102-2EA44F)

[Architecture](#architecture) · [Getting started](#getting-started) · [Running in debug mode](#running-in-debug-mode) · [Evaluation](#evaluation) · [Design decisions](#design-decisions-and-trade-offs)

</div>

Suhail Bank managers ask questions in Arabic and English. Some need **documents** (policies, the risk appetite statement, the KPI handbook, the fee schedule, card terms, an internal memo), some need **data** (transactions, complaints and financing CSVs), and many need **both**: a dated threshold from a document plus a number computed from the data.

Ask Suhail Bank answers in the language of the question, shows the numbers, the threshold or definition it used and the sources, and says clearly when the sources cannot answer.

```text
Q: Did the credit card dispute rate breach the limit in Q3 2025?

Breach — above the 0.60% maximum.
Dispute rate: 0.70% (53 of 7,608)
- Maximum 0.60% · Early warning 0.50% (above warning level) · Effective 2025-07-01
- Period: 2025-07-01 to 2025-09-30
Sources: transactions.csv · KPI_Definitions_Handbook_v3.1.docx §2.1 · بيان_الرغبة_في_المخاطر_2025.docx §2 · RMD_Memo_2025-031.pdf §2

Q: and Q4?
No breach — 0.37% (28 of 7,610), within the 0.60% maximum.
```

> [!IMPORTANT]
> **Published app:** [https://sydney-templates-surgeons-depends.trycloudflare.com/chat/QvKm8WBZdMxqk9hT](https://sydney-templates-surgeons-depends.trycloudflare.com/chat/QvKm8WBZdMxqk9hT) · **DSL:** [app/ask_suhail_bank.yml](app/ask_suhail_bank.yml)
>
> The app runs on self-hosted Dify 1.21.0 and stays online until the evaluation is confirmed.

## Features

- **Routes every question** to documents, data, both, or a clear refusal, with one model call and tested rules.
- **Custom Dify tool plugin** `suhail_analytics`: four actions over 137,261 rows, strict schemas, no `eval`/`exec`, no model-written pandas or SQL.
- **KPIs computed exactly as the handbook defines them** and compared with the threshold in force on that date (the dispute limit is 0.80% in Q2 2025 and 0.60% from Q3).
- **Arabic-aware**: "Eastern Province", "الشرقية" and "المنطقه الشرقيه" resolve to the same region. Saudi dialect, Hijri dates and Arabic spelling variants work.
- **Cited answers**: every answer lists its documents with section numbers, or the CSV it came from. A verifier rejects document answers whose numbers or citations are not in the retrieved text.
- **Conversation**: follow-ups ("and Q4?"), greetings and clarifying questions. Off-topic questions, prompt injection and customer-data requests are refused.

## Requirements coverage

How each part of the brief is met. The full matrix with evidence is in [docs/requirements-traceability.md](docs/requirements-traceability.md).

| Brief requirement | Where |
| --- | --- |
| **Part 1 · Knowledge base:** all 7 documents (5 PDF, 2 DOCX) ingested | Dify KB "Suhail Bank Documents": 7 documents, 53 sections · [ingestion/](ingestion) |
| Extraction, cleaning, chunking, embedding, retrieval mode and reranking, justified | [Part 1 decisions](#part-1--knowledge-base) · [docs/rag.md](docs/rag.md) |
| Arabic quality checked (ligatures, normalisation, RTL numbers) | [ingestion/extraction.json](ingestion/extraction.json) · [docs/rag.md](docs/rag.md) |
| Conflicting documents resolved by authority and date | Dated rules in [plugin/bank/policy.py](plugin/bank/policy.py) · evidence gate in [app/evidence.py](app/evidence.py) |
| Answers cite source documents | Tool sources and section citations · [app/verify_answer.py](app/verify_answer.py) |
| **Part 2 · Plugin:** `describe_dataset`, `aggregate`, `compute_kpi`, `compare_periods` | [plugin/](plugin) |
| No arbitrary code execution, schema validation on every input | Pydantic strict models in [plugin/bank/schema.py](plugin/bank/schema.py) |
| Structured, recoverable errors with suggestions | [plugin/bank/errors.py](plugin/bank/errors.py), e.g. `UNKNOWN_REGION` with "Did you mean" |
| Arabic-aware matching | [plugin/bank/entities.py](plugin/bank/entities.py) |
| pytest unit tests and a `.difypkg` that installs | [plugin/tests/](plugin/tests) · signed [suhail_analytics.difypkg](plugin/suhail_analytics.difypkg), installed with signature verification on |
| **Part 3 · Orchestration:** documents / data / both routing, explained | [Architecture](#architecture) · [app/route.py](app/route.py) |
| Numbers, threshold or definition, and sources in one answer | [app/render.py](app/render.py) |
| Answer in the question's language, refuse when unanswerable | Bilingual templates and language checks (102/102 correct language, 8/8 refusals) |
| **Part 4 · Evaluation:** script through the Dify API scoring numbers, sources and refusals | [eval/evaluate.py](eval/evaluate.py) |
| Failure analysis | [eval/failure_analysis.md](eval/failure_analysis.md) |
| **Deliverables:** README, `.env.example`, DSL, app link, debug mode | This file · [.env.example](.env.example) · [plugin/.env.example](plugin/.env.example) · [DSL](app/ask_suhail_bank.yml) · [debug mode](#running-in-debug-mode) |
| **Stretch goals:** memory, caching, Arabic normalisation in retrieval | "and Q4?" follow-ups · cached data loading in [plugin/bank/data.py](plugin/bank/data.py) · [app/query.py](app/query.py) · reranker discussed in [production path](#production-path) |

## Architecture

```mermaid
flowchart LR
  U[Question] --> G[Input guard]
  G --> Q[Plan: Qwen2.5 14B extracts intent as JSON]
  Q --> R[Route: validate intent and entities in code]
  S[(Conversation state)] <--> R
  R -->|Documents| K[Expand Arabic query, full-text retrieval]
  K --> V[Evidence gate: approved passages and editions]
  V --> L[Qwen writes the answer]
  L --> C[Verify numbers and citations]
  R -->|Data or both| T[suhail_analytics plugin]
  D[(CSV files)] --> T
  B[Dated policy rules] --> T
  T --> F[Bilingual template with verdict and sources]
  R -->|Unsupported| X[Refuse or clarify]
```

**Routing choice: own design, not a Question Classifier or an Agent.** One model call turns the question into JSON (intent, metric, period, region, product). A code node ([app/route.py](app/route.py)) validates it and picks the branch.

- A **Question Classifier** only picks a class. Data questions still need a second step to extract the parameters, and the class itself cannot be checked.
- An **Agent with function calling** on a local 14B model repeats calls, picks wrong tools and adds a model call per step. Breach verdicts would depend on the model doing a comparison.
- **This design** uses one model call (about 0.5 s), then deterministic rules pinned by tests. Breach verdicts come from code, never from the model. The cost is maintaining the rules when metrics or policies change.

| Folder | Contents |
| --- | --- |
| [`plugin/`](plugin) | Dify tool plugin: four actions, engine in `bank/`, tests, signed `.difypkg` |
| [`app/`](app) | DSL export, Python for each Code node, prompts, generator `build.py`, [Dify setup guide](app/README.md) |
| [`ingestion/`](ingestion) | Extraction, reviewed transcriptions, KB upload and retrieval benchmark |
| [`eval/`](eval) | Evaluation script, question sets, live results, failure analysis |
| [`docs/`](docs) | Retrieval, data quality, analytics audit, debug and performance evidence |
| [`tests/`](tests) | Chatflow node tests that run without Dify or a model |

## Getting started

### Prerequisites

- Windows with PowerShell (the commands below), Git, [uv](https://docs.astral.sh/uv/) and Python 3.12
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Compose
- [Ollama](https://ollama.com) with `qwen2.5:14b` and `nomic-embed-text` pulled (Qwen needs about 10 GB of GPU memory)

### Quick check without Dify

```powershell
$env:PYTHONUTF8 = '1'
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-core.txt
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe plugin/offline.py compute_kpi plugin/example.json
.venv/Scripts/python.exe -m app.local "Did the credit card dispute rate breach the limit in Q3 2025?"
```

### Full setup on Dify

The detailed guide with checks is in [app/README.md](app/README.md). In short:

1. **Start Dify 1.21.0.** Clone the `docker` folder of Dify 1.21.0 into `.local/dify`, run `scripts/setup_dify.py` (generates secrets and binds ports to 127.0.0.1 only), then run `docker compose -p suhail up -d` in `.local/dify/docker`. Create the admin account at http://127.0.0.1:8080/install.
2. **Models.** Install the Ollama provider from the marketplace. Add `qwen2.5:14b` (chat, 4,096 context, 350 output tokens) and `nomic-embed-text`, both with base URL `http://host.docker.internal:11434`.
3. **Plugin.** Plugins → Install from local package → [plugin/suhail_analytics.difypkg](plugin/suhail_analytics.difypkg).
4. **Knowledge base.** Create an empty KB (High Quality, `nomic-embed-text`, full-text search, top 5, no reranker) and a dataset API key. Then upload and verify the 53 reviewed sections:

   ```powershell
   uv venv --python 3.12 .dify-venv
   uv pip install --python .dify-venv/Scripts/python.exe -r requirements.txt
   Copy-Item .env.example .env   # fill in DIFY_DATASET_ID and DIFY_DATASET_KEY
   Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v }
   .venv/Scripts/python.exe -m ingestion.upload --upload
   ```

5. **Chatflow.** Studio → Import DSL → [app/ask_suhail_bank.yml](app/ask_suhail_bank.yml). Open the "Bank policies" node and select the KB: KB IDs differ per workspace, so the export leaves it empty. Alternatively, `python -m app.build --dataset <KB id>` writes a pre-bound copy to `.local/bound.yml`. Publish, then create an app API key (set `DIFY_APP_KEY` in `.env`) for the evaluation.

> [!WARNING]
> Keep Ollama, the Dify console and all keys private. `.env`, `plugin/.env` and `.private/` are gitignored: never commit or zip them.

## Running in debug mode

The plugin runs on your machine and connects to Dify through remote debugging, so you can edit code and re-ask a question without repackaging or reinstalling.

1. In Dify, open **Plugins** and click the **debug** icon. Copy the host, port and debug key.
2. Put them in the plugin's `.env`:

   ```powershell
   Set-Location plugin
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   notepad .env   # INSTALL_METHOD=remote, REMOTE_INSTALL_HOST=127.0.0.1, REMOTE_INSTALL_PORT=5003, REMOTE_INSTALL_KEY=<debug key>
   ```

3. Start the plugin:

   ```powershell
   ../.dify-venv/Scripts/python.exe -m main
   ```

   The plugin appears in the workspace marked as **debugging**. In Studio, select the debugging provider in the four tool nodes.
4. Ask a question in the app. The terminal logs one JSON line per tool call through Python `logging` (stderr): the action, the validated parameters, normalised filters, row count, result, policy verdict, any error, and timing.

   ```json
   {"tool": "compute_kpi", "params": {"metric": "dispute_rate", "period": "2025-Q3"}, "filters": {}, "n": 7608, "value": 0.7,
    "policy": {"effective": "2025-07-01", "maximum": 0.6, "source": "RMD_Memo_2025-031.pdf §2", "breach": true}, "ok": true, "error": null, "ms": 443.03}
   ```

5. **Change and re-run.** Stop with `Ctrl+C`, edit the code (for example, add a region alias in `bank/entities.py`), run the tests, start `python -m main` again and re-ask the question in Studio. Return to the root with `Set-Location ..`.

To locate a wrong answer, compare the Studio trace with the terminal log. The Plan node shows the model's tool arguments, the Route node shows the routing decision, the retrieval node shows the retrieved sections, and the terminal shows what the plugin computed.

> [!TIP]
> **Fallback if the network fails:** call the same dispatch and engine functions directly, without Dify.
>
> ```powershell
> .venv/Scripts/python.exe plugin/offline.py compute_kpi plugin/example.json   # 53 of 7,608 = 0.70%, breach of 0.60%
> .venv/Scripts/python.exe -m pytest plugin/tests -q
> ```

## Packaging

The signed package was built with the official [Dify plugin CLI 0.6.17](https://github.com/langgenius/dify-plugin-daemon/releases/tag/0.6.17), saved as `.local/dify.exe`:

```powershell
.local/dify.exe signature verify plugin/suhail_analytics.difypkg -p plugin/suhail.pub
.dify-venv/Scripts/python.exe scripts/package.py --cli .local/dify.exe --sign-key .private/suhail.private.pem   # rebuild with your own key
```

A test checks that the plugin source matches the package. After any plugin change, bump the version in `plugin/manifest.yaml` and rebuild. Then uninstall the old version and install the new one, because Dify has no in-place upgrade for local packages.

## Evaluation

```powershell
$env:DIFY_API_BASE = 'http://127.0.0.1:8080/v1'   # and DIFY_APP_KEY, loaded from .env
.venv/Scripts/python.exe eval/evaluate.py                       # 10 sample questions
.venv/Scripts/python.exe eval/evaluate.py --suite development   # 42 questions
.venv/Scripts/python.exe eval/evaluate.py --suite heldout       # 50 questions
```

The script calls the published app through the [Dify chat API](https://docs.dify.ai/api-reference/chat-messages/send-chat-message), with a fresh user per question. It scores numbers with unit-aware tolerance, cited source files, refusals of unanswerable questions, and answer language. Results go to `eval/dify_<suite>.json`, and the exit code is nonzero when anything fails.

| Suite | Passed | Median / p95 latency |
| --- | --- | --- |
| Sample | 10/10 | 0.97 s / 2.16 s |
| Development | 42/42 | 0.94 s / 2.13 s |
| Held-out | 50/50 | 0.93 s / 1.91 s |

These results come from a clean rebuild (fresh Dify, KB and plugin install). The held-out set guided some fixes, so it is no longer fully blind: 12 new unseen questions scored 9/12 before fixes and 12/12 after. What failed, why, and what comes next is in [eval/failure_analysis.md](eval/failure_analysis.md).

## Design decisions and trade-offs

### Part 1 · Knowledge base

- **Extraction:** the PDF and DOCX parsers broke Arabic letter order and table columns (7 to 18 of 32 phrase checks passed). The documents were transcribed and reviewed into [ingestion/reviewed/](ingestion/reviewed) (32/32), and every section is checksum-pinned. *Trade-off:* each new document needs a review step ([procedure](ingestion/reviewed/README.md#adding-a-document)).
- **Arabic:** original files stay untouched. Search copies apply NFKC (which splits ligatures), remove diacritics, tatweel and direction marks, fold أ/إ/آ to ا and ى to ي, and convert Arabic-Indic digits and the Arabic decimal and percent signs. Decimals, dates and percentages are preserved.
- **Chunking:** one chunk per document section (53 chunks), so a clause stays with its table and section number, and every citation can name a section.
- **Embedding:** `nomic-embed-text` (768 dimensions) runs locally through Ollama, so no document leaves the machine. *Trade-off:* its Arabic is weak; alone it found 4 of 18 target sections.
- **Retrieval mode:** full-text search, with an Arabic query expansion ([app/query.py](app/query.py)) that adds glossary terms and spelling variants. Local BM25 with the glossary found 17 of 18 target sections in the top five.
- **Reranking:** none. The top five already hold the target sections, the verifier checks every cited figure, and a third GPU model would add latency without a measured gain. See the [production path](#production-path).
- **Conflicting documents:** the newer edition wins from its effective date. Complaints policy v2 replaces v1 from 1 January 2025, and the RMD memo lowers the dispute limit from 0.80% to 0.60% from 1 July 2025. Questions about earlier periods use the rule in force then.

### Part 2 · Plugin

- **pandas** for auditable, vectorised operations, and **Pydantic** strict schemas (`extra="forbid"`) on every input. Money uses Decimal, and comparisons happen before rounding.
- **No code from the model:** the model only fills fixed fields (metric, period, filters), and the plugin maps them to fixed operations.
- **Errors** look like `{"ok": false, "error": {"code", "message", "suggestions"}}`, so the agent can recover. For example, `UNKNOWN_REGION` lists the closest valid names.
- *Trade-off:* the CSVs are loaded once into memory (about 35 MB). A much larger dataset would need a database with parameterised queries.

### Part 3 · Orchestration

- See the [routing choice](#architecture). Combined answers come from the tool result, which carries the computed value, the dated threshold and its source, so no second model call is needed.
- Templates write data answers in Arabic or English. Qwen writes document answers, which are then checked: numbers must appear in the retrieved text, citations must match, and the language must match the question.
- *Trade-off:* the rules must be updated when metrics or policies change. [tests/](tests) pins each rule, so a change cannot silently break another.

### Part 4 · Evaluation

- Pattern-based scoring is cheap and repeatable. *Trade-off:* it can miss valid synonyms, and a cited filename does not prove that the clause supports the answer, so answers were also read by hand.

### Models

Qwen2.5 14B and Nomic run locally through Ollama: free, private, and no cloud API or ALLaM. *Trade-off:* this needs one GPU and takes about 1 s per answer. Numbers never depend on the model: it only proposes parameters and writes document prose, and code checks both.

## Deployment and configuration

| Component | Setting |
| --- | --- |
| Dify | Self-hosted Community Edition **1.21.0**, Docker Compose (project `suhail`), port 8080 |
| App | Chatflow (advanced-chat) "Ask Suhail Bank" · [DSL](app/ask_suhail_bank.yml) |
| Chat model | Ollama `qwen2.5:14b`: temperature 0, 4,096 context, 350 output tokens, JSON output |
| Embedding model | Ollama `nomic-embed-text`, 768 dimensions |
| Knowledge base | 7 documents, 53 sections, High Quality indexing, full-text search, top 5, no reranker, no score threshold |
| Plugin | `suhailbank/suhail_analytics` 0.1.1, signed, signature verification on |

### Production path

For a bank-wide corpus rather than seven reviewed documents:

1. **Hybrid search** with a strong multilingual embedding such as BGE-M3.
2. **Rerank** the top 20 to 50 candidates with a multilingual cross-encoder (BGE reranker v2 m3 self-hosted, or Cohere Rerank if cloud processing is approved), and pass the top five to the model. Keep the reranker only if held-out source recall improves enough to justify the latency.
3. **Keep the review gate** for new documents, and rerun the full evaluation after every retrieval change.

## Further reading

[Retrieval](docs/rag.md) · [Data quality](docs/data.md) · [Analytics audit](docs/analytics-audit.md) · [Plugin](plugin/README.md) · [Dify setup and hosting](app/README.md) · [Failure analysis](eval/failure_analysis.md) · [Requirements traceability](docs/requirements-traceability.md)
