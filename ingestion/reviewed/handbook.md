Source — KPI_Definitions_Handbook_v3.1.docx

# KPI Definitions Handbook — Retail Banking

Suhail Bank | دليل تعريفات مؤشرات الأداء | Version 3.1, January 2025

## 1. Purpose and general conventions

This handbook is the single source of truth for how Retail Banking KPIs are calculated. Where a policy or the Risk Appetite Statement refers to a KPI, the definition in this handbook applies.

General conventions

- Periods. Quarters are Gregorian calendar quarters (Q1 = January–March, etc.). The fiscal year is the calendar year. Hijri dates in source systems are informational only and are not used for period assignment.

- Date used for period assignment. Transactions are assigned by transaction date; complaints by the date the complaint was opened.

- Currency. All monetary KPIs are reported in Saudi riyals (SAR). Foreign currency amounts are converted at the fixed reporting rates in Appendix A.

- Regions. The bank reports by administrative region using the official Arabic region name (e.g. المنطقة الشرقية for the Eastern Province). Source-system spelling variants must be mapped to the official name before aggregation.

- Percentages are reported to two decimal places.

## 2. Card KPIs

### 2.1 Credit card dispute rate (نسبة الاعتراض على عمليات البطاقات الائتمانية)

> Dispute rate = number of COMPLETED credit card transactions flagged as disputed ÷ number of COMPLETED credit card transactions

- Scope: product = بطاقة ائتمانية only. Mada and prepaid cards are excluded.

- Only transactions with status COMPLETED are counted, in both numerator and denominator. DECLINED and REVERSED transactions are excluded.

- Count-based (not value-based).

### 2.2 Card fraud rate (نسبة عمليات الاحتيال)

> Fraud rate = number of card transactions flagged as fraud ÷ number of card transactions with status COMPLETED or REVERSED

- Scope: all card products (credit, mada, prepaid).

- Declined transactions are excluded from both numerator and denominator.

### 2.3 Card spend

> Card spend = sum of transaction amounts in SAR for COMPLETED transactions

International transactions are converted to SAR using Appendix A.

## 3. Complaint KPIs

### 3.1 Resolution time (مدة المعالجة)

> Resolution time (days) = closed_date − opened_date, in calendar days.

Only closed complaints have a resolution time. Average resolution time is the simple mean over closed complaints.

### 3.2 Complaint SLA compliance (نسبة الالتزام بمستوى خدمة الشكاوى)

> SLA compliance = closed complaints resolved within the SLA for their category ÷ all closed complaints

- The SLA for each category is set in the Complaints Handling Policy currently in force.

- A complaint is “within SLA” if resolution time ≤ the SLA days for its category.

- Complaints that are still open at the reporting date are excluded.

- Complaints whose deadline was extended are counted as outside SLA.

## 4. Credit risk KPIs

### 4.1 Non-performing financing ratio — NPL ratio (نسبة التعثر)

> NPL ratio = outstanding balance of active contracts with days past due > 90 ÷ total outstanding balance of active contracts

- Calculated per product (personal, auto, mortgage) and, where requested, per region.

- Only contracts with status قائم (active) are included. Closed contracts (مغلق) are excluded.

- The ratio is balance-weighted. A count-based ratio (number of contracts) is used for operational follow-up only and must not be used for Risk Appetite monitoring.

- Measured at the snapshot date (as_of_date).

## 5. Glossary of Arabic field values


| Arabic value | English |
| --- | --- |
| بطاقة ائتمانية | Credit card |
| بطاقة مدى | Mada debit card |
| بطاقة مسبقة الدفع | Prepaid card |
| نقاط البيع | Point of sale (POS) |
| التجارة الإلكترونية | E-commerce |
| صراف آلي | ATM |
| تمويل شخصي / عقاري / سيارات | Personal / mortgage / auto financing |
| احتيال أو عملية غير مصرح بها | Fraud or unauthorised transaction |
| اعتراض على عملية | Transaction dispute |
| رسوم | Fees |
| مغلقة / مفتوحة | Closed / open (complaints) |
| قائم / مغلق | Active / closed (financing) |


## Appendix A — Fixed reporting FX rates (SAR per 1 unit)


| Currency | Rate |
| --- | --- |
| USD | 3.75 |
| EUR | 4.10 |
| AED | 1.02 |
| GBP | 4.75 |


These rates apply for all reporting periods in 2025 and 2026 unless amended by Finance.
