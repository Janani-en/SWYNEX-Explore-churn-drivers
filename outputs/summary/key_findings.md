# Key Findings (generated from the data)

_Synthetic practice data. All rates are **record-level** churn rates (share of records with churn = 1), NOT unique-customer churn rates: the 160 records carry only 8 distinct `customer_id` values and the record structure is undocumented. Group differences are descriptive; correlation does not prove causation._

- **Overall record-level churn:** 32 of 160 records have churn = 1 (20.0% of records).
- **Record-level churn rate by tenure group (% of records, counts in brackets):** 0-12: 34.3% (12 of 35 records); 13-24: 18.2% (6 of 33 records); 25-36: 11.1% (3 of 27 records); 37-48: 14.8% (4 of 27 records); 49+: 18.4% (7 of 38 records).
  - Highest: 0-12 months (34.3%); lowest: 25-36 months (11.1%).
- **Record-level churn rate by support-ticket group:** 0-2: 15.0% (9 of 60 records); 3-5: 21.2% (11 of 52 records); 6+: 25.0% (12 of 48 records).
  - By exact ticket count: 0 ticket(s): 15.8% of records; 1 ticket(s): 20.8% of records; 2 ticket(s): 5.9% of records; 3 ticket(s): 16.7% of records; 4 ticket(s): 26.7% of records; 5 ticket(s): 21.1% of records; 6 ticket(s): 37.5% of records; 7 ticket(s): 20.0% of records; 8 ticket(s): 17.6% of records.
- **Record-level churn rate by contract type:** Annual: 18.5% (10 of 54 records); Monthly: 19.6% (10 of 51 records); Quarterly: 21.8% (12 of 55 records).
- **Monthly charge:** mean 462.6 (records with churn = 1) vs 504.5 (records with churn = 0); median 442.5 vs 519.5.
- **Spearman correlation with churn (record level):** tenure_months rho=-0.140 (p=0.078); monthly_charge rho=-0.069 (p=0.388); tickets rho=+0.073 (p=0.357).
- **Chi-square tests (churn vs grouping, record level):** Tenure group vs churn p=0.173; Ticket group vs churn p=0.421; Contract type vs churn p=0.908.

## Caution
- Groups are small (see record counts); 95% Wilson intervals on the charts are wide and overlap.
- `customer_id` repeats (8 distinct IDs, each on 20 records, with differing values) and the record structure is unknown, so a reliable unique-customer churn rate cannot be calculated from this file. Nothing was deduplicated or aggregated.
- Records may not be independent, so Wilson intervals and p-values are indicative only.
- No business explanation for any pattern is supported by this dataset.
