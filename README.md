# Customer Churn - Explore Churn Drivers (EDA)

**Swynex Technologies - Data Science Internship - Task 02**

> **Synthetic data notice:** `practice-data.csv` is a **fictional / synthetic** practice dataset supplied with the task. No real customer data, credentials or personal information is used anywhere in this project.

> **Records are not unique customers.** The dataset has **160 records** but only **8 distinct `customer_id` values** (each appears 20 times with different attribute values). The record structure is undocumented, so records cannot be reliably mapped to unique customers. **Every churn rate in this project is a *record-level* churn rate** (share of records with `churn = 1`) and **not** a unique-customer churn rate. A reliable unique-customer churn analysis is not possible with this file. No records were deduplicated or aggregated.

## 1. Project overview
An exploratory data analysis (EDA) of a simulated customer-churn dataset. It compares **record-level churn rates by tenure** and **by support tickets** and adds supporting views (churn distribution, contract type, monthly charge, correlations). It is an EDA only - **no prediction model is built**.

## 2. Objective
Compare churn rates by tenure and support tickets (task brief) - calculated at record level, because unique-customer churn cannot be reliably derived from this dataset - with reproducible code, plots, validation evidence and documentation.

## 3. Dataset description
`data/original/practice-data.csv` - 160 records, 6 fields (documented in `data/original/data-dictionary.csv`):

| Field | Type | Meaning |
|---|---|---|
| customer_id | text | Synthetic identifier (kept as text) |
| tenure_months | integer | Tenure in months (observed 1-60) |
| monthly_charge | integer | Monthly charge (observed 104-897; currency not documented) |
| tickets | integer | Number of support tickets (observed 0-8) |
| contract | text | Monthly / Quarterly / Annual |
| churn | integer | 0 = retained, 1 = churned (0/1 meaning assumed by convention) |

Data-quality facts found (from `outputs/validation/data_quality_report.md`): no missing values; no exact duplicate rows; correct data types; churn values only 0/1; **`customer_id` is not unique - only 8 distinct IDs, each appearing 20 times, with different values in other fields.**

### Records vs unique customers
- **Unit of analysis = record (one row).** 160 records; 8 distinct `customer_id` values; 20 records per ID.
- Within every one of the 8 IDs (`outputs/summary/records_per_customer_id.csv`), the records include **both** `churn = 0` and `churn = 1`, **all three** contract types, and tenure values spread across most of 1-60 months. The data dictionary does not say what a record represents (e.g. a snapshot or a period), so the structure is unknown.
- Therefore **unique-customer churn cannot be reliably analysed**. Collapsing to one row per ID would leave 8 rows and require arbitrary rules (which row, which churn value, which tenure) that the data cannot justify, so **nothing was deduplicated or aggregated**. The original file is preserved unchanged (checksum-verified, test T07).
- Wording used everywhere: *records*, and *record-level churn rate* = records with `churn = 1` in a group / all records in the group x 100. Charts, tables and findings use the same wording.

## 4. Tools and technologies
Python 3, pandas, NumPy, SciPy (chi-square / Spearman tests), Matplotlib, Seaborn, Jupyter Notebook (nbformat / nbconvert / ipykernel).

## 5. Project structure
```
customer-churn-analysis/
├── data/
│   ├── original/            # supplied inputs, never modified (+ CHECKSUMS.sha256)
│   └── processed/           # churn_working.csv  (working copy + derived group columns)
├── notebooks/
│   └── customer_churn_eda.ipynb      # executed notebook (all outputs saved)
├── src/
│   ├── data_validation.py   # loading, validation rules, data profiling
│   └── eda_analysis.py      # grouping, churn-rate tables, statistics, plots
├── outputs/
│   ├── plots/               # 8 PNG charts
│   ├── summary/             # result tables (CSV) + key_findings.md
│   └── validation/          # data_quality_report, validation-results (csv + md)
├── evidence/                # test logs (T01-T11), fresh-setup log, executed-notebook HTML, synthetic test inputs
├── README.md
├── requirements.txt
├── run_analysis.py          # runs the full pipeline
└── run_validation_tests.py  # runs and records the validation tests
```

**Original-to-output workflow:** `data/original/practice-data.csv` -> validation (`src/data_validation.py`) -> working copy `data/processed/churn_working.csv` -> tables in `outputs/summary/` -> charts in `outputs/plots/`.

## 6. Steps performed
1. Read the task brief, learning guide, submission checklist, data dictionary and validation template.
2. Copied the supplied files into `data/original/` and recorded SHA-256 checksums so their integrity can be proven.
3. Profiled and validated the data (dimensions, types, missing values, duplicates, IDs, ranges, churn/contract values).
4. Created a working copy with two derived columns (`tenure_group`, `ticket_group`); no values replaced or dropped.
5. Calculated record counts and record-level churn rates (%) with 95% Wilson intervals (indicative only - records may not be independent) by tenure group, ticket group, exact ticket count and contract type.
6. Compared monthly charge by churn status; computed Spearman/Pearson correlations and chi-square tests.
7. Saved 8 charts, summary tables and generated key findings; ran the notebook end to end.
8. Executed 11 validation tests and saved logs as evidence.

*Preceding task output:* the learning guide says to begin from the previous task's output if available. No earlier output was supplied for this task, so a small baseline was reconstructed from `practice-data.csv` (the working copy above).

## 7. Key findings (actual results; counts in brackets)
Overall: **32 of 160 records have `churn = 1` (20.0% record-level churn rate)**. This is *not* the share of unique customers who churned.

| Tenure group (months) | Records | Records with churn = 1 | Record-level churn rate |
|---|---|---|---|
| 0-12 | 35 | 12 | **34.3%** |
| 13-24 | 33 | 6 | 18.2% |
| 25-36 | 27 | 3 | 11.1% |
| 37-48 | 27 | 4 | 14.8% |
| 49+ | 38 | 7 | 18.4% |

| Support tickets | Records | Records with churn = 1 | Record-level churn rate |
|---|---|---|---|
| 0-2 | 60 | 9 | 15.0% |
| 3-5 | 52 | 11 | 21.2% |
| 6+ | 48 | 12 | 25.0% |

- **Tenure:** the 0-12 month group of records has the highest record-level churn rate (34.3%, 12 of 35 records, vs 20.0% overall); later groups are lower with no steady trend. This does not mean 34.3% of customers churn in their first year.
- **Tickets:** record-level churn rate rises modestly with ticket group, but by exact ticket count the pattern is irregular (e.g. 6 tickets 37.5%, 8 tickets 17.6%, 2 tickets 5.9%).
- **Contract type (record-level):** Annual 18.5%, Monthly 19.6%, Quarterly 21.8% - essentially no difference.
- **Monthly charge:** mean 462.6 (records with churn = 1) vs 504.5 (records with churn = 0); distributions overlap heavily.
- **Correlations (Spearman, record level, with churn):** tenure -0.14 (p = 0.078), tickets +0.07 (p = 0.36), monthly charge -0.07 (p = 0.39). **Chi-square p-values:** tenure group 0.17, ticket group 0.42, contract 0.91. **No result is significant at the 5% level.**
- These are descriptive record-level associations on a small synthetic sample; they do **not** show that tenure or tickets *cause* churn.

## 8. Assumptions and decisions
- **Tenure intervals:** 12-month blocks (0-12, 13-24, 25-36, 37-48, 49+) - easy to interpret and give 27-38 records per group. A coarser 3-group sensitivity check is in the notebook.
- **Ticket groups:** 0-2, 3-5, 6+ (48-60 records each); exact counts shown as a supplementary chart. Group labels are descriptive judgements, not business definitions.
- **Missing values:** none present; none imputed. If a required value were missing the pipeline stops with an error (test T05).
- **Duplicates:** no exact duplicate rows (rows would be flagged and kept, not silently removed). `customer_id` repeats (8 IDs x 20 rows) with different attribute values, so every row is treated as one **record** (not as a unique customer); no deduplication or aggregation is applied. This is flagged as a warning and listed as a limitation.
- **Record-level churn rate (%)** = records with churn = 1 in group / all records in group x 100. It is not a unique-customer churn rate. Counts (records) and percentages are always labelled separately.
- **Exclusions / transformations:** no rows or columns removed; `churn` and `tickets` cast to integer; derived columns added.
- **Allowed values** used for validation: churn in {0, 1}; contract in {Monthly, Quarterly, Annual} (the observed values); numeric fields >= 0; tickets whole numbers.

## 9. Validation results
Executed by `run_validation_tests.py`; PASS/FAIL is decided by code from observed output. Full table: `outputs/validation/validation-results.csv` / `.md`.

| ID | Test | Result | Evidence |
|---|---|---|---|
| T01 | Normal case: supplied dataset loads, validation passes, 8 plots + tables created | PASS | `evidence/T01_normal_run.log` |
| T02 | Empty input (header only, 0 rows): controlled error, nothing written | PASS | `evidence/T02_empty_input.log` |
| T03 | Invalid input (`churn` = 2): detected and rejected, nothing written | PASS | `evidence/T03_invalid_churn_value.log` |
| T04 | Missing required column (`churn`): detected, nothing written | PASS | `evidence/T04_missing_column.log` |
| T05 | Missing value (blank tenure): reported, not imputed, nothing written | PASS | `evidence/T05_missing_value.log` |
| T06 | Non-existent input file: controlled error | PASS | `evidence/T06_file_not_found.log` |
| T07 | Original input files unchanged (SHA-256) | PASS | `evidence/T07_original_unchanged.log` |
| T08 | Reproducibility: two runs give identical tables/findings/working data | PASS | `evidence/T08_reproducibility.log` |
| T09 | Zero-byte input file: controlled error | PASS | `evidence/T09_zero_byte_file.log` |
| T10 | All 160 records preserved in working file; no deduplication or aggregation | PASS | `evidence/T10_records_preserved.log` |
| T11 | Record-level terminology consistent across tables, findings, README, notebook and plot labels | PASS | `evidence/T11_terminology_consistency.log` |

Test inputs (`evidence/test_inputs/`) are synthetic variants of the practice data, described in the README in that folder.

## 10. Limitations
- Small synthetic dataset (160 records); several groups have fewer than 30 records, so rates are unstable and 95% intervals are wide.
- **Only 8 distinct `customer_id` values for 160 records, with differing attribute values and an undocumented record structure: unique-customer churn cannot be reliably analysed. All rates are record-level; records may not be independent, so Wilson intervals and p-values are indicative only.**
- No time dimension, no reasons for churn, no currency unit for `monthly_charge`; no causal or business explanation is supported.
- Multiple comparisons on one small dataset - patterns may be chance.
- Findings apply to this fictional dataset only and are not unique-customer churn rates.

## 11. Installation instructions
Requires Python 3.9+.
```bash
cd customer-churn-analysis
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 12. How to run the project
```bash
python run_analysis.py            # validate data, create tables, plots, key findings
python run_validation_tests.py    # run and record validation tests T01-T11
jupyter notebook notebooks/customer_churn_eda.ipynb   # open the notebook (Run All)
# or execute it headless:
jupyter nbconvert --to notebook --execute --inplace notebooks/customer_churn_eda.ipynb
```
All paths are relative to the project folder, so the project can be run from any location. The scripts exit with code 1 and print a clear message (writing no results) if the input is empty, has missing required columns/values or invalid values; use `--input <file>` to analyse another CSV with the same fields.
