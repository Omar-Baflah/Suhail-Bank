# Data quality and calculation review

The [column profile](data.json) covers the three unmodified synthetic CSV files. Regenerate it from the repository root with `python scripts/profile_data.py`. Run `python -m pytest plugin/tests -q` for validation, edge cases and independent calculations.

| Source | Rows | Unique record IDs | Reporting coverage | Missing fields |
| --- | ---: | ---: | --- | --- |
| Transactions | 121,121 | 121,121 | 1 Jan 2025 to 30 Jun 2026 | None |
| Complaints | 6,140 | 6,140 | Opened 1 Jan 2025 to 30 Jun 2026 | 32 closing dates |
| Financing | 10,000 | 10,000 | Snapshot at 30 Jun 2026 | None |

All three passed [schema and value checks](../plugin/bank/data.py) for required fields, unique record identifiers, dates, money, permitted categories and relevant flags. Customer identifiers can legitimately repeat. Each file contains 19 regional spellings for seven administrative regions. [Scoped aliases](../plugin/bank/entities.py) resolve spelling, spacing and script variation before grouping. For example, 463 exact عسير labels and nine with a trailing space give 472 complaints. A transaction records where the payment occurred. The other files record customer region.

## Financing exception

**262 active contracts have outstanding balances above original principal.** An independent pass with Python's CSV reader and decimal arithmetic found 136 personal, 103 mortgage and 23 auto contracts. The total excess is SAR 3,739,249.33. Of the 262 contracts, 70 are more than 90 days past due. The files do not explain the difference. Ask the data owner to reconcile it. Capping or deleting these records would change the risk measure, so the calculator retains the reported balances per handbook §4.1.

All 717 closed contracts have zero balance. The 9,283 active contracts produce the following results. Only balances over 90 days past due enter the numerator. Disbursement dates cannot establish prior balances.

| Product | Past due over 90 days, SAR | Active balance, SAR | NPL | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Personal | 12,065,812.16 | 261,362,283.88 | 4.62% | 3.00% |
| Auto | 2,636,100.33 | 107,408,711.75 | 2.45% | 3.50% |
| Mortgage | 15,379,982.18 | 1,410,486,598.24 | 1.09% | 1.50% |

The 2025 risk statement remains in force until its successor is approved. No successor appears in the supplied evidence. Its §3 limits are product-specific. A regional comparison is indicative and a blended rate has no single product limit.

## Complaints

All 32 blank closing dates belong to open cases. Every closed case has a valid closing date on or after opening. The 6,108 closed cases total 21,353 calendar days. Their mean is 3.50 days. Open cases remain available for counts and age analysis. A historical cutoff treats later closures as still open.

Among 4,096 complaints opened in 2025, 42 closed after year-end. At the supplied snapshot 3,704 met the three-day fraud or five-day other-category deadline, giving **90.43%**. A 31 Dec 2025 reporting cutoff reduces the denominator to 4,054. Policy v2 §5.1 counts extensions as failures. There is no extension flag, so date-based compliance is an upper bound if an otherwise timely case had an extension. The Q2 2025 fee subset totaled 1,214 days over 299 closures, or 4.06 days.

## Transactions

The 546 distinct Gregorian and Hijri date pairs matched Windows .NET `System.Globalization.UmAlQuraCalendar` on every day. [Date conversion](../plugin/bank/dates.py) uses those verified month starts within the supplied coverage. Quarters remain Gregorian. The profile counts distinct literal values, including a blank where present.

There are 114,081 completed, 1,767 reversed and 5,273 declined transactions. The fraud denominator includes reversals. In Q2 2025, 27 of 19,140 eligible transactions imply 0.1410658%, exceeding the 0.14% maximum despite the same two-decimal display. Disputes use completed credit card transactions only. The rate rose from 35/7,622 in Q2 to 53/7,608 in Q3. The 1 July amendment reduced the maximum from 0.80% to 0.60%, so Q3 breached it.

All five currency codes have handbook Appendix A conversion rates. Money is parsed in minor units, converted at fixed rates with integer arithmetic and rounded only for display. The Q1 2026 international credit card fee calculation covers 723 completed transactions, SAR 896,552.14 converted base and SAR 22,413.80 in fees excluding VAT.

[Independent tests](../plugin/tests/test_bank_audit.py) recompute spend, fraud, dispute rates and fees for each of six quarters directly from CSV rows, and NPL for each product. They also check the fractional fraud breach and reject inputs that would incorrectly narrow KPI denominators. These checks exercise Python calculations independently of Dify and model routing.
