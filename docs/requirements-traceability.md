# Requirements traceability

Each requirement in the brief → where it is → proof.

| Brief | Where | Proof | Status |
| --- | --- | --- | --- |
| Answers from documents, data or both, in both languages | [route.py](../app/route.py), [render.py](../app/render.py), [verify_answer.py](../app/verify_answer.py) | [test_answers.py](../tests/test_answers.py), live evaluation | Done |
| Ingest all 7 documents | [ingestion/upload.py](../ingestion/upload.py) | All 53 sections verified in Dify | Done |
| Arabic extraction and search | [ingestion/reviewed/](../ingestion/reviewed), [query.py](../app/query.py) | [rag.md](rag.md) | Done |
| Right source when documents conflict | [policy.py](../plugin/bank/policy.py), [evidence.py](../app/evidence.py) | Policy date tests | Done |
| 4 plugin tools with validation | [plugin/tools/](../plugin/tools), [plugin/bank/](../plugin/bank) | Plugin tests, debug logs | Done |
| KPIs exactly as the handbook says | [metrics.py](../plugin/bank/metrics.py) | Independent recompute: [test_bank_audit.py](../plugin/tests/test_bank_audit.py), [analytics-audit.md](analytics-audit.md) | Done |
| No eval/exec, clear errors | [schema.py](../plugin/bank/schema.py), [engine.py](../plugin/bank/engine.py) | [test_contract.py](../tests/test_contract.py) | Done |
| `.difypkg` installs | [scripts/package.py](../scripts/package.py) | Signed 0.1.1 installed on a clean Dify | Done |
| Chatflow | [ask_suhail_bank.yml](../app/ask_suhail_bank.yml) | Imported and published on a clean Dify 1.21.0 | Done. Public at the link in the README |
| Evaluation via Dify API | [evaluate.py](../eval/evaluate.py) | 10/10, 42/42, 50/50 · [failure analysis](../eval/failure_analysis.md) | Done |
| README, `.env.example` | [README.md](../README.md), [.env.example](../.env.example) | | Done |
| Remote debug mode | [main.py](../plugin/main.py), [bridge.py](../plugin/bridge.py) | [debug-evidence.json](debug-evidence.json) | Done |
| Stretch: memory, Arabic normalisation, caching | Route state, query.py, data cache | Tests | Done. No reranker ([why](rag.md#reranking)) |

## Known risks

| Risk | What we do |
| --- | --- |
| Public link runs through a free tunnel from one PC | Keep the PC, Docker, Ollama and the tunnel running; the link changes if the tunnel restarts |
| Small model picks the wrong tool or argument | Code checks and fixes known mistakes; new wording can still fail |
| A real number used for the wrong event | Number check catches made-up numbers, not misused ones |
| Rounding hides a breach | Compare before rounding |
| Data leaks | Only totals returned, never rows. No customer data in answers |
| Scores look better than reality | Held-out set was used for fixes; hidden set will score lower |
| Slow under load | ~1 s per answer for one user; no load test done |
