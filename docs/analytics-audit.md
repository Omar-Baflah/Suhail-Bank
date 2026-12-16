# Analytics audit

Every KPI was recomputed by hand from the raw CSVs (Python CSV reader + Decimal), separately from the plugin, and compared. They match. Tests: [test_bank_audit.py](../plugin/tests/test_bank_audit.py), [test_quarterly_audit.py](../plugin/tests/test_quarterly_audit.py).

```powershell
python -m pytest plugin/tests -q
```

## Findings

**1. Pooling quarters can hide a breach (high).**
Q3 2025 disputes: 53 / 7,608 = 0.70% → **breach** of 0.60%.
Q4 2025: 28 / 7,610 = 0.37%.
Q3 + Q4 together: 81 / 15,218 = 0.53% → looks fine.
So the app checks each full quarter on its own. Shorter periods and single regions are shown as indicative only.

**2. Rounding can hide a breach.**
Q2 2025 fraud: 27 / 19,140 = 0.14107%. Shows as "0.14%", but it is above the 0.14% limit. The plugin compares before rounding.

**3. Product names (H36, fixed).**
"car financing" was not a known product and returned an error. Now mapped to "auto" before the plugin call.

**4. Data problems** (details in [data.md](data.md)):
- 262 loans owe more than they borrowed. Kept as is, as the handbook says. Bank should check them.
- No "extended" flag on complaints, so SLA compliance (90.43%) is a best case.
