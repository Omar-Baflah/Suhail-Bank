# Suhail Analytics

Four tools accept one string parameter named `payload` containing a JSON object. All fields are validated again inside the plugin. The provider needs no credentials. Only the synthetic CSVs belong in the package.

| Tool | Example payload |
| --- | --- |
| describe_dataset | `{"dataset":"financing"}` |
| aggregate | `{"dataset":"financing","operation":"count","filters":{"product":"personal","days_past_due":{"gt":90},"status":"active"}}` |
| compute_kpi | `{"metric":"npl_ratio","filters":{"product":"auto","region":["Eastern Province"]}}` |
| compare_periods | `{"metric":"dispute_rate","period":"2025-Q2","period2":"2025-Q3"}` |

Use describe_dataset with {} to discover columns, filter domains, metrics and coverage. Use group_by for one categorical dimension. A period accepts Gregorian YYYY, YYYY-MM, YYYY-Qn, ISO date, H:YYYY-MM-DD or inclusive start/end dates in an object. Use as_of for an explicit reporting cutoff. Sum amount_sar for converted amounts. A single-currency amount remains in that currency. The root README covers installation and debugging.
