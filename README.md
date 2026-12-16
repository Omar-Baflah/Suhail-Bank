# Ask Suhail Bank · اسأل بنك سهيل

An Arabic and English assistant for seven banking documents and three synthetic retail datasets. The Python engine computes amounts and ratios. Qwen interprets questions and explains retrieved clauses. Source files are preserved under `documents/` and `data/`.

**December 16 Studio draft** · [Node-by-node guide](docs/studio-guide.md) · [Actual draft export](app/suhail-export.yml) · [Policy checks](docs/semantic.md) · [Plugin audit](docs/plugin-audit.md). The new draft has isolated tests and configuration readback only. The installed plugin, remote debug evidence and API results refer to the December 15 release. The revised flow awaits manual testing and publication.

## Architecture

```mermaid
flowchart LR
  U[User] --> S[Screen input] --> G{Interpretation needed?}
  G -->|Social, unsafe or unclear| R[Local response]
  G -->|Explicit rule or follow-up| J[Select input]
  G -->|Other| P[Qwen extracts JSON] --> J
  J --> V[Validate and resolve context] --> D{Required evidence}
  D -->|Clarify| C[Ask for clarification]
  D -->|Historical financing| H[Keep pending choice] --> C
  D -->|Analytics or risk comparison| T[One of four tools] --> F[Shared formatter] --> A[Save on success and reply]
  D -->|Policy| K[Expand and retrieve] --> E[Verify and select clauses]
  E -->|Exact rule or missing evidence| M[Select response]
  E -->|Explanation| L[Qwen explains] --> B[Validate draft] --> M
  M --> W[Remember cited topic and reply]
```

- [Chatflow](app/README.md) explicitly selects a tool or document retrieval. Financial comparisons use reviewed dated rules with source sections. They do not require another model call or a live similarity search for each threshold. This trades manual rule maintenance for stable comparisons. Unmodeled mixed questions are limited. Simple social turns use neither model node. Free-form document requests can use both.
- [Analytics](plugin/README.md) uses pandas for auditable, vectorized operations on 137,261 rows and Pydantic for bounded request schemas. Currency uses integer minor units and Decimal arithmetic. The engine compares before rounding. A larger dataset could replace the storage layer with a parameterized database.
- [Data quality](docs/data.md) explains the single financing snapshot, missing complaint extension flag, 32 open complaints and 262 balances above principal. Calendar quarters use Gregorian dates. The Hijri lookup covers only verified dates in the supplied range.
- [Retrieval](docs/rag.md) uses 53 reviewed, checksum-pinned sections. Arabic glyph order and table corrections are verified separately. Local glossary BM25 reached 17/18 target sections at five on development probes, versus 4/18 with Nomic alone. Dify full-text retrieval requires its own benchmark.
- Normalization keeps raw files intact, folds script variants and bidirectional marks on search copies and preserves decimals, dates and percentages. Field-specific aliases map regions before grouping. Unknown names reaching the plugin are rejected. A model can still omit an entity. Bare quarter follow-ups replace the previous quarter and recompute, with state limited to the conversation.
- No dynamic queries or row-returning tools. The plugin validates payloads independently, limits grouping and logs summaries to stderr. The evidence gate requires exact approved passages. Financial prose, unusual dates, adversarial instructions and indirect disclosure still require monitoring.

## Windows setup

Use Python 3.12, uv, Git, Ollama and Docker Desktop with Compose. Tested with CPython 3.12.13 and Dify SDK 0.11.1. Start PowerShell at the repository root.

```powershell
$env:PYTHONUTF8 = '1'
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-core.txt
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe plugin/offline.py compute_kpi plugin/example.json
ollama list
.venv/Scripts/python.exe -m app.local "Did the credit card dispute rate breach the limit in Q3 2025?"
```

Pull qwen2.5:14b and nomic-embed-text via Ollama if missing. Keep Ollama private. The full environment also supports the core commands by substituting .dify-venv for .venv.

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

**Remote debug, verified.** Use a development workspace before installing the release package to avoid a duplicate provider. In Plugins open remote debugging. Use the temporary key and the local listener on 127.0.0.1 port 5003. Save plugin/.env before launching Python.

```powershell
Set-Location plugin
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
../.dify-venv/Scripts/python.exe -m main
```

Check the [SDK settings](https://github.com/langgenius/dify-plugin-sdks/blob/main/src/dify_plugin/config/config.py). Use INSTALL_METHOD=remote, REMOTE_INSTALL_HOST, REMOTE_INSTALL_PORT and REMOTE_INSTALL_KEY. Dify must show a debugging plugin. Bind the debugging tools in Studio. Run the Q3 question and check the terminal JSON for action, validated parameters, normalized filters, cohort count, policy, outcome and timing. Try an unknown region directly in a tool test and confirm UNKNOWN_REGION. Stop with Ctrl+C, add a scoped alias in bank/entities.py, rerun the test and restart the same command. Recheck through Studio without packaging. Return to root with `Set-Location ..`. Revoke the temporary key after rehearsal.

## Packaging and release

The [signed package](plugin/suhail_analytics.difypkg) was built with the [official Windows amd64 CLI 0.6.17](https://github.com/langgenius/dify-plugin-daemon/releases/tag/0.6.17). Verify CLI SHA256 cfab52931ec4bf8265f50c48b9a9a922870445db16479ba1b103083591f2744c and save as .local/dify.exe.

```powershell
.local/dify.exe signature verify plugin/suhail_analytics.difypkg -p plugin/suhail.pub
.dify-venv/Scripts/python.exe scripts/package.py --sdk-check
```

For a new build use `.dify-venv/Scripts/python.exe scripts/package.py --cli .local/dify.exe --sign-key .private/suhail.private.pem` with your own key. Generate a fresh pair in an empty private folder with `dify signature generate -f suhail`. Update the trusted public key mount and rebind the new version before exporting again.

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

**Local tests** reached 83% statement coverage across bank, bridge and app. See [failure analysis](eval/failure_analysis.md) for installed API measurements and separate earlier offline results.

[Performance](docs/performance.json) for Q3 dispute rate was 432 ms on first load and 8.09 ms median, 8.80 ms p95 on 40 repeated calls. DataFrames occupied approximately 35 MB combined, excluding interpreter overhead. Ollama reported Qwen at 9.5 GB and 100% GPU with 4,096 context. A cold extraction took 7.69 s including 7.04 s load. Three subsequent extractions took 0.47–0.68 s. Another reload took 172 s during GPU saturation, so cold starts can exceed request timeouts. The original local question replay had 722 ms median and 1.63 s p95. These figures exclude Dify, browser transport and multiple concurrent users.

Prioritize broader time and location interpretation, semantic checks for table values and multilingual embedding trials on independently authored prompts.
