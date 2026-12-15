# Assignment traceability and release review

| Brief | Component | Evidence and status |
| --- | --- | --- |
| §§1–3 bilingual, mixed-source answers | app/route.py, render.py, ground.py | Offline replay and tests/test_answers.py. Model interpretation can fail. |
| Part 1, seven documents | ingestion/extract.py, build.py, upload.py | extraction.json, tests and dry run. Live ingestion pending. |
| Arabic, structure, indexing, relevance | ingestion/reviewed, search.py, benchmark.py | docs/rag.md and retrieval.json. Dify retrieval untested. |
| Source precedence, historical rules | plugin/bank/policy.py, app/evidence.py | Policy boundary tests and section checks. Broad historical questions still depend on language interpretation. |
| Part 2, four actions, validation, aliases, dates | plugin/tools and plugin/bank | plugin/tests, eval/test_independent.py. Direct Python validated. SDK invocation pending. |
| Financial calculations | metrics.py, engine.py | Independent CSV arithmetic in test_bank_audit.py and eval/reference.py. See data.md. |
| Safe execution and structured errors | schema.py, bridge.py, engine.py | tests/test_contract.py and plugin tests. No arbitrary expressions. |
| Installable package | scripts/package.py | ZIP integrity and source parity checked. Official CLI validation, signing and installation pending. |
| Part 3, Chatflow routing, language, refusal | app/build.py, app/suhail.yml | Static graph test and local rehearsal. Studio import, provider binding, export and external link pending. |
| Part 4, API evaluator and failure review | eval/evaluate.py and failure_analysis.md | Unit tests and offline reports. No deployed API score. |
| §4 Git deliverables | README, .env.example, app, plugin, eval | Local repository. No external submission. |
| §§5–6 remote debug, terminal logs, edit/restart | plugin/main.py, bridge.py and README | Offline invocation tested. Remote connection, screen-share rehearsal and installed parity remain release blockers. |
| Stretch | state, normalization, caching | Quarter follow-up and cache tests. No reranker deployment. |

## Review findings

- **Critical, assignment.** A self-hosted stack, published app and demonstrated remote session remain required. A generated YAML and an unsigned archive cannot prove those requirements.
- **High, plugin.** Remote runtime could differ in dependency resolution and packaged paths. Test source parity and loading under an isolated extracted package. Rebuild through the official CLI and repeat in Dify.
- **High, financial.** Rounding could conceal breaches. Decimal comparison precedes presentation. Regression tests cover Q2 fraud and the July amendment. Preserve the 262 high balances for reconciliation. Quarterly risk thresholds are indicative when applied to subsets or partial periods.
- **High, retrieval.** A plausible answer could misinterpret an extension as extra days. The approved section now carries an English gloss for English queries. A flagged additive interpretation can fall back to the translated passage. The model can still misread a table or use a real number with the wrong meaning.
- **High, security.** Reject duplicate JSON keys, unverifiable chunks and invented source positions. Log validated parameters and summaries. SDK protocol messages use the SDK, diagnostic logs use stderr. Dataset requests are bounded and return aggregate information. No minimum cell size or protection against differencing across requests. Never substitute real client data without authorization, row-level controls and disclosure review. No completed dependency vulnerability scan or public endpoint test.
- **Medium, evaluation.** Strict route and language checks can penalize semantically sound replies. A guessed number can also match the correct unit. Preserve per-field results and manually inspect financial meaning. Development and held-out templates overlap.
- **Medium, performance.** Avoid generation for calculations. Keep data cached by path metadata, restart after a same-size replacement with a preserved timestamp. Heavy GPU contention can dominate response time. No concurrency or uptime claim.
- **High, reproducibility.** Python 3.12 core checks ran separately from extraction. Verify all dependencies together on an internet-connected clean machine before release. No SDK or CLI in the restricted session.
- **High, interview.** Practice the full edit/restart exercise against a private Dify workspace. The offline exercise only verifies the business layer.
