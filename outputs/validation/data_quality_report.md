# Data Quality Report

_Dataset: `practice-data.csv` - fictional / synthetic practice data._

## Dimensions and types
- Records (rows): **160**, columns: **6**

| Column | Data type | Missing values |
|---|---|---|
| customer_id | object | 0 |
| tenure_months | int64 | 0 |
| monthly_charge | int64 | 0 |
| tickets | int64 | 0 |
| contract | object | 0 |
| churn | int64 | 0 |

## Duplicates and identifiers
- Exact duplicate rows: **0**
- Records: **160**  |  distinct `customer_id` values: **8**
- Records per `customer_id`: min 20, max 20
- **Records are not unique customers.** The same `customer_id` appears on many records with different attribute values and the record structure is undocumented, so unique-customer churn cannot be reliably analysed. Records were kept as supplied (no deduplication, no aggregation); all rates are record-level.

## Value ranges
- tenure_months: 1 to 60
- monthly_charge: 104 to 897 (currency unit not documented)
- churn counts (0 = retained, 1 = churned): {'0': 128, '1': 32}
- contract counts: {'Quarterly': 55, 'Annual': 54, 'Monthly': 51}
- tickets counts: {'0': 19, '1': 24, '2': 17, '3': 18, '4': 15, '5': 19, '6': 16, '7': 15, '8': 17}

## Validation outcome
- Blocking errors: **0**
- Warnings: **1**
  - customer_id is not unique: 8 distinct IDs across 160 records (152 repeated occurrences). Records are NOT deduplicated or aggregated; all rates are record-level and unique-customer churn cannot be reliably calculated.
