# Offline analytics review

The review used the original synthetic CSVs, KPI handbook §§2–4 and Appendix A, risk statement §§1–4, RMD memo §2, complaints policy v2 §§5–5.1 and the fee schedule on page 1. The calculations below are independent of model output. Run `python -m pytest plugin/tests -q` from the repository root. The review run passed 63 tests, including five in [test_audit_revision.py](../plugin/tests/test_audit_revision.py).

## Findings in the reviewed version

**High · Reporting frequency.** A rule's validity window and its monitoring frequency are different. The dispute limit changed on 1 July 2025. Q3 breached it with 53/7,608 disputed transactions, while Q4 had 28/7,610. Pooling the second half gives 81/15,218 or 0.53%, below the 0.60% maximum. Splitting only at amendments can therefore conceal a quarterly breach. For a multi-quarter compliance question, evaluate each complete quarter separately. Describe shorter periods and regional slices as indicative comparisons. The same caution applies to portfolio-wide fraud comparisons. The quarter regression test demonstrates why pooling is insufficient.

**Medium · Vehicle product resolution (H36).** The recorded answer returned INVALID_FILTER. A direct call with the original Arabic product label تمويل سيارات succeeded. The English phrase `car financing` reproduced the same two suggestions in the same order. The saved result lacks the original arguments, so the exact failing phrase is unknown. Normalize explicit vehicle-finance evidence to a supported product before invocation. Preserve clarification for ambiguous financing products. This review did not rerun the conversation.

**Material data exception · Financing.** The independent decimal calculation for all 2,003 active vehicle contracts found SAR 2,636,100.33 more than 90 days past due out of SAR 107,408,711.75 outstanding. This yields 2.45%, below both the 3.00% warning and 3.50% maximum. The calculation retains all 23 active vehicle balances above principal, consistent with the handbook. See the [data report](data.md) for the wider exception.

**Measurement limitation · Complaint extensions.** Reconstructing complaint status independently at 31 March 2025, 31 December 2025 and 30 June 2026 matched each open-age total, closed-duration total and date-based SLA numerator and denominator. No extension indicator exists. A timely closure with an unobserved extension could overstate compliance. Transaction flags likewise have no separate discovery timestamps, so historical transaction analyses use the supplied flags as recorded.

The [separate CSV audit](../plugin/tests/test_bank_audit.py) also checks all six quarters of credit card fees, card spend, disputes and fraud, plus all three financing products. In Q2 2025, 27 fraud cases out of 19,140 eligible transactions exceed 0.14% before rounding. Comparisons use the original precision. These tests measure local calculation behavior only.
