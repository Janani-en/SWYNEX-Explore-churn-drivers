"""Data loading, validation and profiling for the customer churn EDA project.

Design rules (from the task brief):
* The original input file is only ever READ, never modified.
* Missing values are never silently replaced. If a required field has a
  missing value the pipeline stops with a clear error instead.
* Every problem is reported in plain language so a reviewer can follow it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["customer_id", "tenure_months", "monthly_charge", "tickets", "contract", "churn"]
NUMERIC_COLUMNS = ["tenure_months", "monthly_charge", "tickets", "churn"]
ALLOWED_CONTRACTS = ["Monthly", "Quarterly", "Annual"]  # observed values; see README "Assumptions"
ALLOWED_CHURN_VALUES = [0, 1]


class DataValidationError(Exception):
    """Raised when the input cannot be analysed safely."""

    def __init__(self, message: str, errors: list[str] | None = None):
        super().__init__(message)
        self.errors = errors or [message]


@dataclass
class ValidationResult:
    """Collects blocking errors and non-blocking warnings."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.errors


# --------------------------------------------------------------------------- loading
def load_raw_data(path: str | Path) -> pd.DataFrame:
    """Read the CSV exactly as supplied (no cleaning, no imputation)."""
    path = Path(path)
    if not path.exists():
        raise DataValidationError(f"Input file not found: {path}")
    if not path.is_file():
        raise DataValidationError(f"Input path is not a file: {path}")
    try:
        # customer_id must stay text (see data dictionary)
        return pd.read_csv(path, dtype={"customer_id": str})
    except pd.errors.EmptyDataError:
        raise DataValidationError(f"Input file is empty (no header or data): {path}")
    except pd.errors.ParserError as exc:
        raise DataValidationError(f"Input file could not be parsed as CSV: {exc}")


# ------------------------------------------------------------------------ validation
def validate_dataframe(df: pd.DataFrame) -> ValidationResult:
    """Check the dataframe against the documented constraints."""
    result = ValidationResult()

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        result.errors.append(f"Missing required column(s): {', '.join(missing_cols)}")
        return result  # later checks need these columns
    extra_cols = [c for c in df.columns if c not in REQUIRED_COLUMNS]
    if extra_cols:
        result.warnings.append(f"Unexpected extra column(s) ignored: {', '.join(extra_cols)}")

    if len(df) == 0:
        result.errors.append("Input has a header but contains 0 data rows.")
        return result

    # Missing values: reported, never filled in.
    for col in REQUIRED_COLUMNS:
        n_missing = int(df[col].isna().sum())
        if n_missing:
            result.errors.append(f"Column '{col}' has {n_missing} missing value(s); values are not imputed.")

    # Numeric type check (conversion is used only to DETECT bad values).
    numeric_ok = {}
    for col in NUMERIC_COLUMNS:
        values = df[col].dropna()
        converted = pd.to_numeric(values, errors="coerce")
        bad = values[converted.isna()]
        if len(bad):
            examples = ", ".join(repr(v) for v in bad.head(3))
            result.errors.append(f"Column '{col}' has {len(bad)} non-numeric value(s), e.g. {examples}.")
            numeric_ok[col] = None
        else:
            numeric_ok[col] = converted

    # Range / domain checks.
    for col in ["tenure_months", "monthly_charge", "tickets"]:
        values = numeric_ok[col]
        if values is not None and (values < 0).any():
            result.errors.append(f"Column '{col}' has {int((values < 0).sum())} negative value(s); expected >= 0.")
    tickets = numeric_ok["tickets"]
    if tickets is not None and (tickets % 1 != 0).any():
        result.errors.append("Column 'tickets' has non-whole-number value(s); expected a count.")
    churn = numeric_ok["churn"]
    if churn is not None and (~churn.isin(ALLOWED_CHURN_VALUES)).any():
        bad_values = sorted(churn[~churn.isin(ALLOWED_CHURN_VALUES)].unique().tolist())
        result.errors.append(f"Column 'churn' has unexpected value(s) {bad_values}; allowed values are {ALLOWED_CHURN_VALUES}.")
    contracts = df["contract"].dropna()
    unexpected = sorted(set(contracts) - set(ALLOWED_CONTRACTS))
    if unexpected:
        result.errors.append(f"Column 'contract' has unexpected value(s) {unexpected}; allowed values are {ALLOWED_CONTRACTS}.")

    # Duplicate checks are warnings: the analyst must decide what they mean.
    n_exact = int(df.duplicated().sum())
    if n_exact:
        result.warnings.append(f"{n_exact} exact duplicate row(s) found; they are flagged but retained.")
    ids = df["customer_id"].dropna()
    n_dup_ids = int(ids.duplicated().sum())
    if n_dup_ids:
        result.warnings.append(
            f"customer_id is not unique: {ids.nunique()} distinct IDs across {len(ids)} records "
            f"({n_dup_ids} repeated occurrences). Records are NOT deduplicated or aggregated; all rates are record-level "
            f"and unique-customer churn cannot be reliably calculated."
        )
    return result


# -------------------------------------------------------------------------- profiling
def profile_dataframe(df: pd.DataFrame) -> dict:
    """Facts for the data-understanding step (dimensions, types, missing, duplicates ...)."""
    ids = df["customer_id"]
    id_counts = ids.value_counts()
    profile = {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "missing_values": {c: int(v) for c, v in df.isna().sum().items()},
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "unique_customer_ids": int(ids.nunique()),
        "repeated_customer_id_rows": int(ids.duplicated().sum()),
        "rows_per_customer_id_min": int(id_counts.min()),
        "rows_per_customer_id_max": int(id_counts.max()),
        "numeric_summary": df[NUMERIC_COLUMNS].describe().round(2).to_dict(),
        "churn_counts": {str(k): int(v) for k, v in df["churn"].value_counts().sort_index().items()},
        "contract_counts": {str(k): int(v) for k, v in df["contract"].value_counts().items()},
        "ticket_counts": {str(k): int(v) for k, v in df["tickets"].value_counts().sort_index().items()},
        "tenure_range": [int(df["tenure_months"].min()), int(df["tenure_months"].max())],
        "monthly_charge_range": [int(df["monthly_charge"].min()), int(df["monthly_charge"].max())],
    }
    return profile


def profile_to_markdown(profile: dict, validation: ValidationResult) -> str:
    """Human-readable data quality report (synthetic data)."""
    lines = [
        "# Data Quality Report",
        "",
        "_Dataset: `practice-data.csv` - fictional / synthetic practice data._",
        "",
        "## Dimensions and types",
        f"- Records (rows): **{profile['rows']}**, columns: **{profile['columns']}**",
        "",
        "| Column | Data type | Missing values |",
        "|---|---|---|",
    ]
    for col, dtype in profile["dtypes"].items():
        lines.append(f"| {col} | {dtype} | {profile['missing_values'][col]} |")
    lines += [
        "",
        "## Duplicates and identifiers",
        f"- Exact duplicate rows: **{profile['exact_duplicate_rows']}**",
        f"- Records: **{profile['rows']}**  |  distinct `customer_id` values: **{profile['unique_customer_ids']}**",
        f"- Records per `customer_id`: min {profile['rows_per_customer_id_min']}, max {profile['rows_per_customer_id_max']}",
        "- **Records are not unique customers.** The same `customer_id` appears on many records with different attribute values and the "
        "record structure is undocumented, so unique-customer churn cannot be reliably analysed. Records were kept as supplied "
        "(no deduplication, no aggregation); all rates are record-level.",
        "",
        "## Value ranges",
        f"- tenure_months: {profile['tenure_range'][0]} to {profile['tenure_range'][1]}",
        f"- monthly_charge: {profile['monthly_charge_range'][0]} to {profile['monthly_charge_range'][1]} (currency unit not documented)",
        f"- churn counts (0 = retained, 1 = churned): {profile['churn_counts']}",
        f"- contract counts: {profile['contract_counts']}",
        f"- tickets counts: {profile['ticket_counts']}",
        "",
        "## Validation outcome",
        f"- Blocking errors: **{len(validation.errors)}**",
    ]
    lines += [f"  - {e}" for e in validation.errors]
    lines.append(f"- Warnings: **{len(validation.warnings)}**")
    lines += [f"  - {w}" for w in validation.warnings]
    return "\n".join(lines) + "\n"
