# Assignment traceability and release review

| Brief | Component | Evidence and status |
| --- | --- | --- |
| §§1–3 bilingual, mixed-source answers | app/route.py, render.py, ground.py | Offline replay and tests/test_answers.py. Model interpretation can fail. |
| Seven documents | ingestion/upload.py | Live verification matched all 53 segments. |
| Arabic and indexing | ingestion/reviewed and benchmark.py | Local retrieval benchmark and live document answers. See eval/failure_analysis.md. |
| Source precedence, historical rules | plugin/bank/policy.py, app/evidence.py | Policy boundary tests and section checks. Broad historical questions still depend on language interpretation. |
| Four tools and validation | plugin/tools and plugin/bank | SDK invocation checks, independent CSV tests and remote logs. |
| Financial calculations | metrics.py, engine.py | Independent CSV arithmetic in test_bank_audit.py and eval/reference.py. See data.md. |
| Safe execution and structured errors | schema.py, bridge.py, engine.py | tests/test_contract.py and plugin tests. No arbitrary expressions. |
| Installable plugin | scripts/package.py | Official CLI, signature verification and local installation passed. |
| Chatflow | app/suhail-export.yml | Bound and published locally. External URL pending. |
| Evaluation | eval/evaluate.py | Live dify_*.json reports and failure_analysis.md. |
| §4 Git deliverables | README, .env.example, app, plugin, eval | Local repository. No external submission. |
| Remote debugging | plugin/main.py and bridge.py | docs/debug-evidence.json, Python restart and installed Q3 parity verified. |
| Stretch | state, normalization, caching | Quarter follow-up and cache tests. No reranker deployment. |

## Review findings

- **Critical, assignment.** External HTTPS and availability monitoring await authorization. Local API tests do not establish browser access.
- **High, plugin.** Isolated archive and installed calls passed. Stop remote debugging before installing the signed build and exporting from Studio.
- **High, financial.** Rounding could conceal breaches. Decimal comparison precedes presentation. Regression tests cover Q2 fraud and the July amendment. Preserve the 262 high balances for reconciliation. Quarterly risk thresholds are indicative when applied to subsets or partial periods.
- **High, retrieval.** A plausible answer could misinterpret an extension as extra days. The approved section now carries an English gloss for English queries. A flagged additive interpretation can fall back to the translated passage. The model can still misread a table or use a real number with the wrong meaning.
- **High, security.** Reject duplicate JSON keys, unverifiable chunks and invented source positions. Log validated parameters and summaries. SDK protocol messages use the SDK, diagnostic logs use stderr. Dataset requests are bounded and return aggregate information. No minimum cell size or protection against differencing across requests. Never substitute real client data without authorization, row-level controls and disclosure review. No completed dependency vulnerability scan or public endpoint test.
- **Medium, evaluation.** Strict route and language checks can penalize semantically sound replies. A guessed number can also match the correct unit. Preserve per-field results and manually inspect financial meaning. Development and held-out templates overlap.
- **Medium, performance.** Avoid generation for calculations. Keep data cached by path metadata, restart after a same-size replacement with a preserved timestamp. Heavy GPU contention can dominate response time. No concurrency or uptime claim.
- **High, reproducibility.** SDK and extraction dependencies resolved together under Python 3.12. Rebinding requires private workspace credentials.
- **High, interview.** A tool call with Tabouk Province raised UNKNOWN_REGION. Adding a scoped alias and restarting Python returned 307 complaints without rebuilding. Reverted the alias and verified the installed error. Rehearse personally before screen sharing.
