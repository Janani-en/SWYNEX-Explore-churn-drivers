#!/usr/bin/env python3
"""Run the full customer churn EDA pipeline.

All churn rates are RECORD-LEVEL rates (160 records, only 8 distinct customer_id values).

Usage (from the project folder):
    python run_analysis.py
    python run_analysis.py --input data/original/practice-data.csv --output-dir outputs --processed-dir data/processed

Exit code 0 = success, 1 = input failed validation (nothing is written).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless / no display needed

import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import data_validation as dv  # noqa: E402
from src import eda_analysis as eda  # noqa: E402


def _show(path: Path) -> str:
    """Print paths relative to the project folder when possible (portable logs)."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def run_pipeline(input_path: Path, output_dir: Path, processed_dir: Path) -> int:
    print(f"[1/5] Loading input: {_show(input_path)}")
    try:
        raw = dv.load_raw_data(input_path)
        validation = dv.validate_dataframe(raw)
    except dv.DataValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("Analysis stopped. No outputs were generated.", file=sys.stderr)
        return 1

    for warning in validation.warnings:
        print(f"WARNING: {warning}")
    if not validation.is_valid:
        print("ERROR: input failed validation:", file=sys.stderr)
        for error in validation.errors:
            print(f"  - {error}", file=sys.stderr)
        print("Analysis stopped. No outputs were generated.", file=sys.stderr)
        return 1
    print(f"[2/5] Validation passed: {len(raw)} rows, {raw.shape[1]} columns, {len(validation.warnings)} warning(s)")

    plots_dir, summary_dir, validation_dir = output_dir / "plots", output_dir / "summary", output_dir / "validation"
    for folder in (plots_dir, summary_dir, validation_dir, processed_dir):
        folder.mkdir(parents=True, exist_ok=True)

    profile = dv.profile_dataframe(raw)
    (validation_dir / "data_quality_report.md").write_text(dv.profile_to_markdown(profile, validation), encoding="utf-8")
    (validation_dir / "data_quality_report.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")

    print("[3/5] Preparing working copy (no values replaced or dropped)")
    work = eda.prepare_working_data(raw)
    work.drop(columns=["churn_status"]).to_csv(processed_dir / "churn_working.csv", index=False)
    n = len(work)

    print("[4/5] Computing churn-rate tables and statistics")
    overall = eda.overall_churn_table(work)
    overall_rate = float(100 * work["churn"].mean())
    tenure = eda.churn_rate_table(work, "tenure_group")
    tickets = eda.churn_rate_table(work, "ticket_group")
    tickets_exact = eda.churn_rate_table(work.assign(tickets_exact=work["tickets"]), "tickets_exact")
    contract = eda.churn_rate_table(work, "contract")
    charge = eda.charge_by_churn_table(work)
    structure = eda.record_structure_table(work)
    corr = eda.correlation_tables(work)
    chi2 = eda.chi_square_tests(work)

    tables = {"churn_overall": overall, "churn_by_tenure_group": tenure, "churn_by_ticket_group": tickets,
              "churn_by_ticket_count": tickets_exact, "churn_by_contract": contract,
              "monthly_charge_by_churn": charge, "correlation_spearman_with_churn": corr["vs_churn"],
              "chi_square_tests": chi2, "records_per_customer_id": structure}
    for name, table in tables.items():
        table.to_csv(summary_dir / f"{name}.csv", index=False)
    corr["pearson"].to_csv(summary_dir / "correlation_matrix_pearson.csv")
    corr["spearman"].to_csv(summary_dir / "correlation_matrix_spearman.csv")
    findings = eda.generate_key_findings(overall, tenure, tickets, tickets_exact, contract, charge, corr["vs_churn"], chi2)
    (summary_dir / "key_findings.md").write_text(findings, encoding="utf-8")

    print("[5/5] Saving plots")
    figures = [
        eda.plot_numeric_distributions(work, plots_dir / "01_numeric_distributions.png"),
        eda.plot_churn_distribution(overall, n, plots_dir / "02_churn_distribution.png"),
        eda.plot_churn_rate_bars(tenure, "tenure_group", "Tenure group (months)", "Record-Level Churn Rate by Tenure Group",
                                 overall_rate, n, plots_dir / "03_churn_rate_by_tenure_group.png"),
        eda.plot_churn_rate_bars(tickets, "ticket_group", "Support tickets per record (count)", "Record-Level Churn Rate by Support-Ticket Group",
                                 overall_rate, n, plots_dir / "04_churn_rate_by_ticket_group.png"),
        eda.plot_churn_rate_bars(tickets_exact, "tickets_exact", "Support tickets per record (exact count)",
                                 "Record-Level Churn Rate by Exact Ticket Count (supplementary)", overall_rate, n,
                                 plots_dir / "05_churn_rate_by_ticket_count.png"),
        eda.plot_churn_rate_bars(contract, "contract", "Contract type", "Record-Level Churn Rate by Contract Type",
                                 overall_rate, n, plots_dir / "06_churn_rate_by_contract.png"),
        eda.plot_charge_by_churn(work, plots_dir / "07_monthly_charge_by_churn.png"),
        eda.plot_correlation_heatmap(corr["spearman"], n, plots_dir / "08_correlation_heatmap.png"),
    ]
    for fig in figures:
        plt.close(fig)
    print(f"Done. Outputs written to: {_show(output_dir)}  |  working data: {_show(processed_dir / 'churn_working.csv')}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Customer churn EDA pipeline (synthetic practice data)")
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "original" / "practice-data.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    parser.add_argument("--processed-dir", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()
    return run_pipeline(args.input, args.output_dir, args.processed_dir)


if __name__ == "__main__":
    sys.exit(main())
