# Failure analysis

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

Run the API suites against a published private test app. Inspect retrieval resources, tool inputs, source references and the rendered answer for every failure. Add independently authored paraphrases and multilingual prompts that do not reuse quarter templates. Re-evaluate temporal grounding and unsupported location detection before relying on any new score.
