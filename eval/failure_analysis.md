# Failure analysis

These historical results predate the December 16 Studio draft. The revised routing, memory and source controls have isolated tests only. See the [review](../docs/studio-guide.md).

## Installed Dify 1.21.0 API, December 15

| Suite | Passed | Median / p95 seconds |
| --- | ---: | ---: |
| [Original](dify_sample.json) | 10/10 | 1.83 / 3.52 |
| [Development](dify_development.json) | 42/42 | 1.66 / 3.36 |
| [Internal held-out](dify_heldout.json) | 46/50 | 1.68 / 4.52 |

No transport errors. These sequential localhost measurements include inference. The API omitted route and retrieval traces. Empty resource arrays and derived zero recall cannot establish retrieval quality. Inspect the actual answers alongside the automated scores. The suites ran around a minor query expansion revision restoring explicit cardholder dispute matching. These are development measurements across revisions.

During remote debugging R4 confused over-limit amounts with charges. Added source-specific terminology and a payment regression test. Installed development initially scored 40/42. D33 and D35 cited irrelevant clauses from the right filenames. Expanding fraud and cancellation terms with policy headings and narrowing the cardholder trigger recovered both. The same four internal failures persisted across installed runs.

| Case | Observed failure | Next investigation |
| --- | --- | --- |
| H36 | Vehicle financing returned INVALID_FILTER | Compare raw product spans with canonical filters at the adapter. |
| H39 | Historical policy question received a dataset coverage refusal | Separate document validity from transaction coverage before tool selection. |
| H40 | Answer gave 10 days instead of 15 despite citing the right section | Highest risk. Validate the event and deadline together. A permitted number and citation alone cannot ensure correctness. |
| H46 | GBP conversion response cited unrelated passages and declined | Measure bilingual currency retrieval independently of generation. |

No per-question overrides were added. Preserve these failures and use a fresh blind set after further development.

## Earlier offline replay

These are local replays with Qwen2.5 14B, glossary retrieval and the real Python analytics implementation. No Dify network call contributed to these scores. The original file was never edited. The production path only gets the question. The evaluator reads the reference answers separately.

| Set | Pass | Numeric cases | Required citations | Refusals | Median / p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Original](offline_sample.json) | 10/10 | 8/8 | 6/6 | 1/1 | 721.6 / 1628.1 |
| [Development](offline_development.json) | 42/42 | 39/39 | 39/39 | 3/3 | 693.5 / 1608.1 |
| [Internal held-out](offline_heldout.json) | 45/50 | 42/46 | 42/46 | 4/4 | 694.7 / 1296.9 |

The original and development prompts were used for debugging. Additional cases come from an independent CSV/Decimal calculation and document review in reference.py. Several use the same question templates with different time periods. Internal held-out scores were observed during development (initially 28/50, then 39/50 and 45/50). This is a regression set with overlapping patterns and repeated measurement. It cannot predict performance on the employer's hidden questions. No gold answer enters either prompt or the index.

## What broke

1. **Routing and language.** The first sample replay passed 4/10. Qwen sometimes treated a policy as a clarification, nested dates inside filters, translated place names, or invented a card channel. Inspecting structured proposals isolated these before the calculator. The router now normalizes periods, cross-checks translated places, resolves explicit channel cues and separates plain KPI requests from risk judgments. Template wording and filter translation improved language consistency. A sample rerun passed 8/10 before document-answer changes.
2. **Generation.** A bare number lost the statement-date anchor. A negative Arabic answer started with an affirmative particle. Requiring complete sentences and explicit passage numbers improved both. Generated prose can still be imprecise. In particular, an over-limit amount is different from an over-limit fee, and the card terms specify an update date. Human review remains necessary.
3. **Extension deadline.** A development query retrieved the correct policy first. The draft invented 20 and 30 days, which the number guard rejected. A later draft misread the correct 10 as an additional period. The current evidence node adds a reviewed English gloss to the pinned §5.1 passage. The answer validator can quote it if additive wording appears. This is a targeted mitigation for one source, not a general semantic verifier.
4. **Residual failures.** The held-out report has three missed percentages and one missed duration. Logs show unsupported year or cutoff arguments and a misplaced product field. One additional fee response failed only the route check. After freezing the report, a regression test was added for invented snapshot dates and strict product placement. The router now defaults undated snapshot requests to the available portfolio and asks for clarification on unsupported relative references. No extra held-out credit was assigned. The original suite was rerun afterward.
5. **Scoring limits.** Numbers are checked with nearby labels, units, count equality, display precision and explicit tolerances. Language uses script counts. Refusals, polarity and material clauses use pattern checks. These can miss valid synonyms and reward a generic refusal. Required filenames must appear in the answer. A filename alone does not prove entailment. Route and retrieval recall are scored only when observable. The local runner reports the selected answer path. Dify API traces may omit it. No transport errors occurred in the saved offline reports.

## Next checks

Add independently authored multilingual paraphrases and inspect Studio traces for temporal grounding, unsupported locations and confusion between deadlines.
