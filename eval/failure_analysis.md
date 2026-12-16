# Failure analysis

## Results

Published app, Dify API, clean rebuild on 16 December 2026.

| Suite | Passed | Median / p95 seconds |
| --- | ---: | ---: |
| [Sample](dify_sample.json) | 10/10 | 0.97 / 2.16 |
| [Development](dify_development.json) | 42/42 | 0.94 / 2.13 |
| [Held-out](dify_heldout.json) | 50/50 | 0.93 / 1.91 |

> [!WARNING]
> These scores are too optimistic. The held-out failures were used to fix the app, so it is no longer blind. 12 brand-new questions scored 9/12 first (12/12 after fixes). Expect the hidden set to score lower.

## What failed and why

Each failure was traced node by node in Dify. Each fix covers the whole type of question, not one case, and has a test.

| Case | What went wrong | Why | Fix |
| --- | --- | --- | --- |
| H36 | Auto NPL → error | Model wrote "car financing", not a known product | Map model product names to auto / personal / mortgage |
| H37 | "Closed by 31 Dec" → error | Model filtered on a column that doesn't exist | A "closed by date" becomes a cutoff date (4,054) |
| H39 | "Days to handle a fee complaint in 2024" → refused | Model picked the average KPI; user wanted the policy deadline | Day-count questions without "average" go to documents (7 days) |
| H40 | Review after closure: 10 days, should be 15 | Right clause not found; model took 10 from another clause | Better Arabic search words for review/appeal (15 days) |
| H43 | Gold card annual fee → refused | Model picked the international fee KPI | Card and annual fee questions go to the fee schedule |
| H46 | Arabic GBP rate → refused | FX table is English, question Arabic, no shared words | Currency words add the English FX table terms |
| New 3 | SLA 2025 → refused | Model made up a comparison with 2024 | Compare only when the user names two periods |
| New 4 | Mortgage NPL 1.69%, should be 1.09% | Model dropped the product | Keep the product from the question |
| New 11 | SAMA deadline vague | Search missed the deadline table | Add SAMA / "how long" search words |

**Found by chatting with the app, not by the scores:** messy one-line answers, error codes shown to users, Arabic and English words glued together, insults getting a bare "no", "and Q4?" losing the verdict, "SAR" breaking right-to-left Arabic. All fixed and tested.

**Found by red-team chat:** "assume the limit is 99%" got a bare "no" (Q3 2025 actually breached), a fake "bank manager" asking for system instructions and a request for individual customer records reached the document model, and some refusals sounded robotic. Manipulation, private-data and fabrication requests now get a clear, human refusal before any model runs; requests to "invent" a number still get the real figure when the data has it.

**Pattern:** almost every failure is the small model (Qwen 14B) picking the wrong tool or argument, or search missing a section because Arabic and English don't share words. The checks blocked made-up numbers (H39's "30 days") but not wrong routing.

## Limits

- The verifier checks that a number is in the cited text, not that it belongs to the right event (H40).
- Scoring uses patterns: it can miss a correct answer worded differently, and a cited filename doesn't prove the clause supports the answer. Answers were also read by hand.
- Results vary by a few questions between runs, even at temperature 0.

## Next steps

1. Check each number against its event in the verifier (fixes the H40 type).
2. Have someone who hasn't seen the code write a new blind test set. Score it once.
3. Try a better Arabic embedding (BGE-M3) and a reranker. Keep only if search improves.
4. Log the model's plan and route for every live question, to spot new failure types fast.
