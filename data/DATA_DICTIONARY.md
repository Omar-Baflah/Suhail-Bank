# Data dictionary — Suhail Bank datasets

All files are UTF-8 CSV. All data is synthetic.

## transactions.csv: card transactions (1 Jan 2025 – 30 Jun 2026)

| Column | Type | Description |
|---|---|---|
| txn_id | string | Unique transaction ID |
| customer_id | string | Customer ID |
| txn_date | date (YYYY-MM-DD) | Gregorian transaction date |
| txn_date_hijri | string (YYYY-MM-DD) | Hijri (Umm al-Qura) transaction date |
| product | string (AR) | Card product: بطاقة ائتمانية، بطاقة مدى، بطاقة مسبقة الدفع |
| channel | string (AR) | نقاط البيع، التجارة الإلكترونية، صراف آلي |
| merchant_category | string (AR) | Merchant category, e.g. إلكترونيات، سفر، مطاعم، بقالة، وقود، أزياء، سحب نقدي |
| region | string (AR) | Administrative region where the transaction took place |
| amount | decimal | Amount in the transaction currency |
| currency | string | ISO currency code (SAR, USD, EUR, AED, GBP) |
| is_international | 0/1 | 1 if the transaction was international |
| status | string | COMPLETED, DECLINED, REVERSED |
| is_disputed | 0/1 | 1 if the customer disputed the transaction |
| is_fraud | 0/1 | 1 if the transaction was confirmed as fraud |

## complaints.csv: customer complaints (opened 1 Jan 2025 – 30 Jun 2026)

| Column | Type | Description |
|---|---|---|
| complaint_id | string | Unique complaint ID |
| customer_id | string | Customer ID |
| opened_date | date | Date the complaint was registered |
| closed_date | date / empty | Date the final resolution was communicated (empty if still open) |
| product | string (AR) | بطاقة ائتمانية، بطاقة مدى، تمويل شخصي، حساب جاري، تمويل عقاري |
| category | string (AR) | رسوم، احتيال أو عملية غير مصرح بها، اعتراض على عملية، تأخر التحويل، خدمة العملاء، التمويل |
| channel | string (AR) | التطبيق، مركز الاتصال، الفرع، محالة من ساما |
| region | string (AR) | Customer's administrative region |
| status | string (AR) | مغلقة (closed) / مفتوحة (open) |

## financing.csv: financing portfolio snapshot (as of 30 Jun 2026)

| Column | Type | Description |
|---|---|---|
| contract_id | string | Unique contract ID |
| customer_id | string | Customer ID |
| product | string (AR) | تمويل شخصي، تمويل عقاري، تمويل سيارات |
| region | string (AR) | Customer's administrative region |
| disbursement_date | date | Disbursement date |
| principal_sar | decimal | Original financed amount (SAR) |
| outstanding_sar | decimal | Outstanding balance at snapshot date (SAR) |
| days_past_due | integer | Days past due at snapshot date |
| status | string (AR) | قائم (active) / مغلق (closed) |
| as_of_date | date | Snapshot date |

## Notes

- The data comes from several source systems. Expect real-world quality issues in free-text fields such as `region`.
- KPI definitions, FX rates and thresholds are **not** in the data. They are in the documents.
