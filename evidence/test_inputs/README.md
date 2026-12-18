# Synthetic test inputs

All files are SYNTHETIC test inputs derived from the fictional `practice-data.csv` by `run_validation_tests.py`. The original file is not modified.

| File | Deliberate change |
|---|---|
| T02_header_only.csv | header row only, 0 data rows |
| T09_zero_byte.csv | completely empty file |
| T03_invalid_churn_value.csv | row 4 (CUSTOMER-004) has churn = 2 |
| T04_missing_churn_column.csv | `churn` column removed |
| T05_missing_tenure_value.csv | row 6 has blank tenure_months |
