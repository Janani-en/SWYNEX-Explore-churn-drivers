"""Exploratory analysis helpers: grouping, churn-rate tables, statistics and plots.

IMPORTANT - records vs customers
--------------------------------
The dataset has 160 rows (records) but only 8 distinct customer_id values, each repeated
20 times with different attribute values. The record structure is not documented, so the
rows cannot be reliably mapped to unique customers. Every rate in this module is therefore
a RECORD-LEVEL churn rate:

    record-level churn rate (%) = records with churn = 1 in a group / all records in that group x 100

It is NOT a unique-customer churn rate. Rates are in PERCENT; counts are labelled as counts.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

CHURN_LABELS = {0: "Retained (0)", 1: "Churned (1)"}
CHURN_COLORS = {"Retained (0)": "#4C78A8", "Churned (1)": "#E45756"}
BAR_COLOR = "#4C78A8"
SYNTHETIC_NOTE = "Synthetic data: {n} records (customer_id repeats; not unique customers)"

# Group definitions (rationale documented in README / notebook)
TENURE_EDGES = [-1, 12, 24, 36, 48, np.inf]
TENURE_LABELS = ["0-12", "13-24", "25-36", "37-48", "49+"]
TICKET_EDGES = [-1, 2, 5, np.inf]
TICKET_LABELS = ["0-2", "3-5", "6+"]


# ------------------------------------------------------------------------ preparation
def prepare_working_data(df: pd.DataFrame) -> pd.DataFrame:
    """Return a working copy with churn as integer and two derived group columns.

    No values are replaced or dropped. Validation has already guaranteed
    there are no missing values, so the integer cast loses nothing.
    """
    work = df.copy()
    work["churn"] = work["churn"].astype(int)
    work["tickets"] = work["tickets"].astype(int)
    work["tenure_group"] = pd.cut(work["tenure_months"], bins=TENURE_EDGES, labels=TENURE_LABELS)
    work["ticket_group"] = pd.cut(work["tickets"], bins=TICKET_EDGES, labels=TICKET_LABELS)
    work["churn_status"] = work["churn"].map(CHURN_LABELS)
    return work


# ----------------------------------------------------------------------------- tables
def record_structure_table(df: pd.DataFrame) -> pd.DataFrame:
    """Describe what is observed within each repeated customer_id (no records are merged or dropped)."""
    grouped = df.groupby("customer_id")
    table = grouped.agg(
        records=("churn", "count"),
        records_with_churn_1=("churn", "sum"),
        distinct_churn_values=("churn", "nunique"),
        distinct_contract_values=("contract", "nunique"),
        distinct_ticket_values=("tickets", "nunique"),
        tenure_min=("tenure_months", "min"),
        tenure_max=("tenure_months", "max"),
    ).reset_index()
    return table


def wilson_interval(churned: int, records: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion, in percent.

    Assumes the records are independent, which is NOT guaranteed here (repeated customer_id),
    so the interval is indicative only.
    """
    if records == 0:
        return (np.nan, np.nan)
    p = churned / records
    denom = 1 + z**2 / records
    centre = (p + z**2 / (2 * records)) / denom
    half = z * np.sqrt(p * (1 - p) / records + z**2 / (4 * records**2)) / denom
    return (100 * (centre - half), 100 * (centre + half))


def churn_rate_table(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Records, churned records, retained records and record-level churn rate (%) for each group."""
    grouped = df.groupby(group_col, observed=False)["churn"].agg(records="count", churned_records="sum")
    table = grouped.reset_index()
    table["retained_records"] = table["records"] - table["churned_records"]
    table["record_churn_rate_pct"] = (100 * table["churned_records"] / table["records"]).round(1)
    ci = [wilson_interval(int(c), int(n)) for c, n in zip(table["churned_records"], table["records"])]
    table["ci95_low_pct"] = [round(lo, 1) for lo, _ in ci]
    table["ci95_high_pct"] = [round(hi, 1) for _, hi in ci]
    table["share_of_records_pct"] = (100 * table["records"] / len(df)).round(1)
    return table


def overall_churn_table(df: pd.DataFrame) -> pd.DataFrame:
    counts = df["churn"].value_counts().reindex([0, 1], fill_value=0)
    table = pd.DataFrame({
        "churn_value": [0, 1],
        "status": [CHURN_LABELS[0], CHURN_LABELS[1]],
        "records": counts.values,
    })
    table["share_of_records_pct"] = (100 * table["records"] / len(df)).round(1)
    return table


def charge_by_churn_table(df: pd.DataFrame) -> pd.DataFrame:
    summary = df.groupby("churn_status")["monthly_charge"].agg(
        records="count", mean="mean", median="median", std="std", min="min", max="max"
    )
    return summary.round(1).reset_index()


NUMERIC_FOR_CORR = ["tenure_months", "monthly_charge", "tickets", "churn"]


def correlation_tables(df: pd.DataFrame) -> dict:
    """Pearson and Spearman matrices plus Spearman p-values against churn.

    With a 0/1 churn column, Pearson r equals the point-biserial correlation.
    """
    pearson = df[NUMERIC_FOR_CORR].corr(method="pearson").round(3)
    spearman = df[NUMERIC_FOR_CORR].corr(method="spearman").round(3)
    rows = []
    for col in ["tenure_months", "monthly_charge", "tickets"]:
        rho, p_value = stats.spearmanr(df[col], df["churn"])
        rows.append({"feature": col, "spearman_rho_with_churn": round(float(rho), 3),
                     "p_value": round(float(p_value), 4)})
    return {"pearson": pearson, "spearman": spearman, "vs_churn": pd.DataFrame(rows)}


def chi_square_tests(df: pd.DataFrame) -> pd.DataFrame:
    """Chi-square test of independence between churn and each grouping."""
    rows = []
    for label, col in [("Tenure group", "tenure_group"), ("Ticket group", "ticket_group"), ("Contract type", "contract")]:
        contingency = pd.crosstab(df[col], df["churn"])
        chi2, p_value, dof, expected = stats.chi2_contingency(contingency)
        rows.append({
            "comparison": f"{label} vs churn", "chi2": round(float(chi2), 3), "dof": int(dof),
            "p_value": round(float(p_value), 4), "min_expected_count": round(float(expected.min()), 1),
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------ plots
def _finish(fig: plt.Figure, save_path: Path | None, n_records: int) -> plt.Figure:
    fig.text(0.99, 0.005, SYNTHETIC_NOTE.format(n=n_records), ha="right", va="bottom", fontsize=8, color="gray")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=150)
    return fig


def plot_churn_rate_bars(table: pd.DataFrame, group_col: str, xlabel: str, title: str,
                         overall_rate_pct: float, n_records: int, save_path: Path | None = None) -> plt.Figure:
    """Bar chart of churn rate (%) per group with 95% Wilson intervals and record counts."""
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(table))
    rates = table["record_churn_rate_pct"].to_numpy(dtype=float)
    lower = rates - table["ci95_low_pct"].to_numpy(dtype=float)
    upper = table["ci95_high_pct"].to_numpy(dtype=float) - rates
    ax.bar(x, rates, color=BAR_COLOR, width=0.6, label="Record-level churn rate (% of records in group)")
    ax.errorbar(x, rates, yerr=[lower, upper], fmt="none", ecolor="black", capsize=4, label="95% Wilson interval")
    ax.axhline(overall_rate_pct, color="#E45756", linestyle="--", label=f"Overall record-level churn rate ({overall_rate_pct:.1f}%)")
    for xi, rate, n, k, hi in zip(x, rates, table["records"], table["churned_records"], table["ci95_high_pct"]):
        ax.text(xi, hi + 1.5, f"{rate:.1f}%\n({int(k)} of {int(n)} records)", ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(table[group_col].astype(str))
    ax.set_ylim(0, float(table["ci95_high_pct"].max()) + 14)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Record-level churn rate (% of records)")
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=8)
    return _finish(fig, save_path, n_records)


def plot_churn_distribution(table: pd.DataFrame, n_records: int, save_path: Path | None = None) -> plt.Figure:
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(6, 5))
    colors = [CHURN_COLORS[s] for s in table["status"]]
    ax.bar(table["status"], table["records"], color=colors)
    for i, (n, pct) in enumerate(zip(table["records"], table["share_of_records_pct"])):
        ax.text(i, n + 2, f"{int(n)} records\n({pct:.1f}% of all records)", ha="center", va="bottom", fontsize=10)
    ax.set_ylim(0, table["records"].max() * 1.2)
    ax.set_xlabel("Churn status")
    ax.set_ylabel("Number of records (count)")
    ax.set_title("Churn Distribution (record level)")
    return _finish(fig, save_path, n_records)


def plot_numeric_distributions(df: pd.DataFrame, save_path: Path | None = None) -> plt.Figure:
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    specs = [("tenure_months", "Tenure (months)", 12), ("monthly_charge", "Monthly charge (currency unit not documented)", 15),
             ("tickets", "Support tickets (count)", 9)]
    for ax, (col, label, bins) in zip(axes, specs):
        ax.hist(df[col], bins=bins, color=BAR_COLOR, edgecolor="white")
        ax.set_xlabel(label)
        ax.set_ylabel("Number of records (count)")
        ax.set_title(f"Distribution of {col}")
    return _finish(fig, save_path, len(df))


def plot_charge_by_churn(df: pd.DataFrame, save_path: Path | None = None) -> plt.Figure:
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    order = [CHURN_LABELS[0], CHURN_LABELS[1]]
    sns.histplot(data=df, x="monthly_charge", hue="churn_status", hue_order=order, palette=CHURN_COLORS,
                 bins=15, stat="percent", common_norm=False, element="step", ax=axes[0])
    axes[0].set_xlabel("Monthly charge (currency unit not documented)")
    axes[0].set_ylabel("Share of records within each status (%)")
    axes[0].set_title("Monthly Charge Distribution by Churn Status (records)")
    axes[0].get_legend().set_title("Churn status")
    sns.boxplot(data=df, x="churn_status", y="monthly_charge", order=order, hue="churn_status",
                palette=CHURN_COLORS, legend=False, ax=axes[1], fliersize=0)
    sns.stripplot(data=df, x="churn_status", y="monthly_charge", order=order, color="black", alpha=0.35, size=3, ax=axes[1])
    axes[1].set_xlabel("Churn status")
    axes[1].set_ylabel("Monthly charge (currency unit not documented)")
    axes[1].set_title("Monthly Charge by Churn Status (box + individual records)")
    return _finish(fig, save_path, len(df))


def plot_correlation_heatmap(spearman: pd.DataFrame, n_records: int, save_path: Path | None = None) -> plt.Figure:
    sns.set_theme(style="white")
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.heatmap(spearman, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, square=True,
                cbar_kws={"label": "Spearman correlation coefficient"}, ax=ax)
    ax.set_title("Spearman Correlation Matrix (record level)\n(association only - not causation)")
    return _finish(fig, save_path, n_records)


# --------------------------------------------------------------------- key findings
def _fmt_rows(table: pd.DataFrame) -> str:
    """'group: rate% (churned records of records)' for every row, keeping group labels as text."""
    labels = table.iloc[:, 0].astype(str).tolist()
    return "; ".join(
        f"{label}: {rate:.1f}% ({int(k)} of {int(n)} records)"
        for label, rate, k, n in zip(labels, table["record_churn_rate_pct"], table["churned_records"], table["records"])
    )


def generate_key_findings(overall: pd.DataFrame, tenure: pd.DataFrame, tickets: pd.DataFrame,
                          tickets_exact: pd.DataFrame, contract: pd.DataFrame, charge: pd.DataFrame,
                          corr_vs_churn: pd.DataFrame, chi2: pd.DataFrame) -> str:
    """Findings computed directly from the result tables (nothing hand-typed)."""
    total = int(overall["records"].sum())
    churned = int(overall.loc[overall["churn_value"] == 1, "records"].iloc[0])
    lines = ["# Key Findings (generated from the data)", "",
             "_Synthetic practice data. All rates are **record-level** churn rates (share of records with churn = 1), "
             "NOT unique-customer churn rates: the 160 records carry only 8 distinct `customer_id` values and the record structure "
             "is undocumented. Group differences are descriptive; correlation does not prove causation._", ""]
    lines.append(f"- **Overall record-level churn:** {churned} of {total} records have churn = 1 ({100 * churned / total:.1f}% of records).")
    lines.append("- **Record-level churn rate by tenure group (% of records, counts in brackets):** " + _fmt_rows(tenure) + ".")
    hi, lo = tenure.loc[tenure["record_churn_rate_pct"].idxmax()], tenure.loc[tenure["record_churn_rate_pct"].idxmin()]
    lines.append(f"  - Highest: {hi.iloc[0]} months ({hi['record_churn_rate_pct']:.1f}%); lowest: {lo.iloc[0]} months ({lo['record_churn_rate_pct']:.1f}%).")
    lines.append("- **Record-level churn rate by support-ticket group:** " + _fmt_rows(tickets) + ".")
    lines.append("  - By exact ticket count: " + "; ".join(f"{int(label)} ticket(s): {rate:.1f}% of records" for label, rate in zip(tickets_exact.iloc[:, 0], tickets_exact["record_churn_rate_pct"])) + ".")
    lines.append("- **Record-level churn rate by contract type:** " + _fmt_rows(contract) + ".")
    ch = charge.set_index("churn_status")
    lines.append(f"- **Monthly charge:** mean {ch.loc[CHURN_LABELS[1], 'mean']:.1f} (records with churn = 1) vs {ch.loc[CHURN_LABELS[0], 'mean']:.1f} (records with churn = 0); "
                 f"median {ch.loc[CHURN_LABELS[1], 'median']:.1f} vs {ch.loc[CHURN_LABELS[0], 'median']:.1f}.")
    lines.append("- **Spearman correlation with churn (record level):** " + "; ".join(
        f"{r.feature} rho={r.spearman_rho_with_churn:+.3f} (p={r.p_value:.3f})" for r in corr_vs_churn.itertuples()) + ".")
    lines.append("- **Chi-square tests (churn vs grouping, record level):** " + "; ".join(
        f"{r.comparison} p={r.p_value:.3f}" for r in chi2.itertuples()) + ".")
    lines += ["", "## Caution",
              "- Groups are small (see record counts); 95% Wilson intervals on the charts are wide and overlap.",
              "- `customer_id` repeats (8 distinct IDs, each on 20 records, with differing values) and the record structure is unknown, so a reliable "
              "unique-customer churn rate cannot be calculated from this file. Nothing was deduplicated or aggregated.",
              "- Records may not be independent, so Wilson intervals and p-values are indicative only.",
              "- No business explanation for any pattern is supported by this dataset."]
    return "\n".join(lines) + "\n"
