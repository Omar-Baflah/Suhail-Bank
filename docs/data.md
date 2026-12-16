# Data quality and calculations

> What the three CSV files contain, the exceptions found in them, and the reference numbers every KPI is checked against.

```powershell
python scripts/profile_data.py        # regenerate the column profile (docs/data.json)
python -m pytest plugin/tests -q      # validation, edge cases and independent calculations
```

| Source | Rows | Unique record IDs | Coverage | Missing fields |
| --- | ---: | ---: | --- | --- |
| Transactions | 121,121 | 121,121 | 1 Jan 2025 to 30 Jun 2026 | None |
| Complaints | 6,140 | 6,140 | Opened 1 Jan 2025 to 30 Jun 2026 | 32 closing dates |
| Financing | 10,000 | 10,000 | Snapshot at 30 Jun 2026 | None |

All three files pass the [schema and value checks](../plugin/bank/data.py): required fields, unique record IDs, dates, money, allowed categories and flags. Customer IDs can legitimately repeat. The full [column profile](data.json) is generated from the unmodified files.

**Regions.** Each file spells its seven regions in 19 ways. [Scoped aliases](../plugin/bank/entities.py) resolve spelling, spacing and script before grouping. For example, 463 exact "عسير" labels plus nine with a trailing space give 472 complaints. Transactions record where the payment happened; complaints and financing record the customer's region.

## Financing

> [!WARNING]
> **262 active contracts have an outstanding balance above the original principal** (136 personal, 103 mortgage, 23 auto; SAR 3,739,249.33 in total excess; 70 of them more than 90 days past due). The files do not explain it, so the data owner should reconcile it. Capping or deleting these rows would change the risk measure, so the calculator keeps the reported balances, as handbook §4.1 defines.

All 717 closed contracts have a zero balance. The 9,283 active contracts give these NPL ratios (only balances more than 90 days past due count in the numerator):

| Product | Over 90 days past due, SAR | Active balance, SAR | NPL | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Personal | 12,065,812.16 | 261,362,283.88 | **4.62%** | 3.00% |
| Auto | 2,636,100.33 | 107,408,711.75 | 2.45% | 3.50% |
| Mortgage | 15,379,982.18 | 1,410,486,598.24 | 1.09% | 1.50% |

The 2025 risk statement stays in force until a successor is approved, and none was supplied. Its §3 limits are per product, so a regional comparison is only indicative, and a blended rate across products has no single limit. Disbursement dates cannot reconstruct earlier balances.

## Complaints

- All 32 blank closing dates belong to open cases. Every closed case closes on or after its opening date.
- The 6,108 closed cases took 21,353 calendar days in total, a mean of **3.50 days**. Open cases still count for volumes and age.
- A historical cutoff treats cases closed after that date as still open.

**SLA compliance, 2025.** Of 4,096 complaints opened in 2025, 3,704 met the deadline (3 days for fraud, 5 for other categories) at the data snapshot: **90.43%**. 42 closed after year-end, so a 31 December 2025 reporting cutoff reduces the denominator to 4,054. The Q2 2025 fee subset averaged 4.06 days (1,214 days over 299 closures).

> [!NOTE]
> Policy v2 §5.1 counts extended complaints as failures, but the data has no extension flag. Date-based compliance is therefore an upper bound: a timely closure that was formally extended would be counted as met.

## Transactions

- **Status:** 114,081 completed, 1,767 reversed, 5,273 declined.
- **Hijri dates:** all 546 distinct Gregorian–Hijri date pairs match Windows .NET `UmAlQuraCalendar` on every day. [Date conversion](../plugin/bank/dates.py) uses those verified month starts within the data range. Quarters are Gregorian.
- **Fraud rate:** the denominator includes reversals. In Q2 2025, 27 of 19,140 eligible transactions is 0.1410658%, above the 0.14% maximum even though both display as 0.14%. Comparisons use full precision.
- **Dispute rate:** completed credit card transactions only. It rose from 35/7,622 in Q2 to 53/7,608 in Q3 2025. The 1 July amendment lowered the maximum from 0.80% to 0.60%, so **Q3 breached it**.
- **Currencies:** all five currency codes have rates in handbook Appendix A. Money is parsed in minor units, converted with integer arithmetic and rounded only for display. Q1 2026 international credit card fees: 723 completed transactions, SAR 896,552.14 converted base, SAR 22,413.80 in fees excluding VAT.

[Independent tests](../plugin/tests/test_bank_audit.py) recompute spend, fraud, dispute rates and fees for each of the six quarters straight from the CSV rows, plus NPL for each product. They also check the fractional fraud breach and reject inputs that would wrongly narrow a KPI denominator. These tests check the Python calculations only, not Dify or the model's routing.
