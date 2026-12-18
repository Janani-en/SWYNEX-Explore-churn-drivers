#!/usr/bin/env python3
"""Execute the validation tests and record REAL observed results.

Each test runs `run_analysis.py` in a separate process, saves a log to
`evidence/`, and PASS/FAIL is decided by code from what was actually observed.
Results are written to outputs/validation/validation-results.csv (same columns
as data/original/validation-template.csv) and validation-results.md.

Usage: python run_validation_tests.py
"""
from __future__ import annotations

import csv
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / "data" / "original" / "practice-data.csv"
EVIDENCE = ROOT / "evidence"
INPUTS = EVIDENCE / "test_inputs"
RUNS = EVIDENCE / "test_runs"
RESULTS_DIR = ROOT / "outputs" / "validation"
EXPECTED_PLOTS = 8


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_pipeline(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "run_analysis.py", *args], cwd=ROOT, capture_output=True, text=True)


def files_under(folder: Path) -> list[str]:
    return sorted(rel(p) for p in folder.rglob("*") if p.is_file()) if folder.exists() else []


def write_log(name: str, title: str, command: str, proc: subprocess.CompletedProcess | None, checks: list[tuple[str, bool]],
              extra: str = "") -> str:
    path = EVIDENCE / name
    lines = [f"EVIDENCE LOG: {title}", f"Command: {command}"]
    if proc is not None:
        lines += [f"Exit code: {proc.returncode}", "--- STDOUT ---", proc.stdout.rstrip() or "(empty)",
                  "--- STDERR ---", proc.stderr.rstrip() or "(empty)"]
    if extra:
        lines += ["--- DETAILS ---", extra.rstrip()]
    lines += ["--- CHECKS ---"] + [f"[{'OK' if ok else 'FAILED'}] {text}" for text, ok in checks]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rel(path)


def failing_run_args(input_file: Path, tag: str) -> tuple[list[str], Path, Path]:
    out_dir, proc_dir = RUNS / tag / "outputs", RUNS / tag / "processed"
    return ["--input", rel(input_file), "--output-dir", rel(out_dir), "--processed-dir", rel(proc_dir)], out_dir, proc_dir


def run_failure_case(test_id: str, case: str, expected: str, input_file: Path, must_contain: str, log_name: str) -> dict:
    """A case where the pipeline must stop with a clear message and write nothing."""
    args, out_dir, proc_dir = failing_run_args(input_file, test_id)
    proc = run_pipeline(args)
    written = files_under(out_dir) + files_under(proc_dir)
    checks = [
        ("Exit code is 1 (controlled failure)", proc.returncode == 1),
        (f"Error message contains: '{must_contain}'", must_contain in proc.stderr),
        ("No Python traceback shown to the user", "Traceback" not in proc.stderr),
        ("No plots, summaries or processed data were written", not written),
    ]
    command = "python run_analysis.py " + " ".join(args)
    log = write_log(log_name, f"{test_id} - {case}", command, proc, checks, extra=f"Files written by this run: {written or 'none'}")
    message = next((l.strip() for l in proc.stderr.splitlines() if must_contain in l), proc.stderr.strip().splitlines()[0] if proc.stderr.strip() else "no message")
    observed = (f"Exit code {proc.returncode}. Message: \"{message.lstrip('- ').strip()}\" "
                f"Files written: {len(written)}.")
    return {"test_id": test_id, "test_case": case, "expected": expected, "observed": observed,
            "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log}


def build_test_inputs() -> dict[str, Path]:
    """Create small synthetic test inputs derived from the original (original is never touched)."""
    INPUTS.mkdir(parents=True, exist_ok=True)
    base = pd.read_csv(ORIGINAL, dtype={"customer_id": str})
    paths = {}
    base.head(0).to_csv(INPUTS / "T02_header_only.csv", index=False)
    paths["empty"] = INPUTS / "T02_header_only.csv"
    (INPUTS / "T09_zero_byte.csv").write_text("")
    paths["zero"] = INPUTS / "T09_zero_byte.csv"
    bad_churn = base.copy()
    bad_churn.loc[3, "churn"] = 2
    bad_churn.to_csv(INPUTS / "T03_invalid_churn_value.csv", index=False)
    paths["bad_churn"] = INPUTS / "T03_invalid_churn_value.csv"
    base.drop(columns=["churn"]).to_csv(INPUTS / "T04_missing_churn_column.csv", index=False)
    paths["missing_col"] = INPUTS / "T04_missing_churn_column.csv"
    missing_val = base.copy()
    missing_val.loc[5, "tenure_months"] = None
    missing_val.to_csv(INPUTS / "T05_missing_tenure_value.csv", index=False)
    paths["missing_val"] = INPUTS / "T05_missing_tenure_value.csv"
    (INPUTS / "README.md").write_text(
        "# Synthetic test inputs\n\nAll files are SYNTHETIC test inputs derived from the fictional `practice-data.csv` "
        "by `run_validation_tests.py`. The original file is not modified.\n\n"
        "| File | Deliberate change |\n|---|---|\n"
        "| T02_header_only.csv | header row only, 0 data rows |\n"
        "| T09_zero_byte.csv | completely empty file |\n"
        "| T03_invalid_churn_value.csv | row 4 (CUSTOMER-004) has churn = 2 |\n"
        "| T04_missing_churn_column.csv | `churn` column removed |\n"
        "| T05_missing_tenure_value.csv | row 6 has blank tenure_months |\n", encoding="utf-8")
    return paths


def main() -> int:
    if RUNS.exists():
        shutil.rmtree(RUNS)
    EVIDENCE.mkdir(exist_ok=True)
    inputs = build_test_inputs()
    results = []

    # T01 normal case (default paths -> real project outputs)
    proc = run_pipeline([])
    plots = files_under(ROOT / "outputs" / "plots")
    summaries = files_under(ROOT / "outputs" / "summary")
    working = ROOT / "data" / "processed" / "churn_working.csv"
    working_rows = len(pd.read_csv(working)) if working.exists() else -1
    checks = [("Exit code is 0", proc.returncode == 0),
              ("Output says validation passed with 160 rows and 6 columns", "Validation passed: 160 rows, 6 columns" in proc.stdout),
              (f"{EXPECTED_PLOTS} plot files exist", len(plots) == EXPECTED_PLOTS),
              ("Key findings and churn-rate tables exist",
               all((ROOT / "outputs" / "summary" / f).exists() for f in ["key_findings.md", "churn_by_tenure_group.csv", "churn_by_ticket_group.csv"])),
              ("Processed working file has 160 rows", working_rows == 160)]
    log = write_log("T01_normal_run.log", "T01 - Normal case", "python run_analysis.py", proc, checks,
                    extra="Plots:\n" + "\n".join(plots) + "\nSummary files:\n" + "\n".join(summaries))
    results.append({"test_id": "T01", "test_case": "Normal input: supplied practice-data.csv is loaded and the full analysis runs",
                    "expected": "Exit code 0; validation passes on 160 rows x 6 columns; 8 plots, summary tables, key findings and processed working file are created",
                    "observed": f"Exit code {proc.returncode}; {'validation passed on 160 rows x 6 columns; ' if checks[1][1] else 'validation message missing; '}"
                                f"{len(plots)} plots, {len(summaries)} summary files, processed file with {working_rows} rows",
                    "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log})

    results.append(run_failure_case(
        "T02", "Missing or empty input: CSV with a header but 0 data rows",
        "Controlled error (exit code 1) saying the input has 0 data rows; no plots, tables or processed data are created",
        inputs["empty"], "0 data rows", "T02_empty_input.log"))
    results.append(run_failure_case(
        "T03", "Constraint violation: one row has churn = 2 (allowed values are 0 and 1)",
        "Controlled error (exit code 1) naming the unexpected churn value 2; no plots, tables or processed data are created",
        inputs["bad_churn"], "unexpected value(s) [2]", "T03_invalid_churn_value.log"))
    results.append(run_failure_case(
        "T04", "Constraint violation: required column 'churn' is missing",
        "Controlled error (exit code 1) naming the missing column 'churn'; nothing is written",
        inputs["missing_col"], "Missing required column(s): churn", "T04_missing_column.log"))
    results.append(run_failure_case(
        "T05", "Missing value: one row has a blank tenure_months",
        "Controlled error (exit code 1) reporting 1 missing value in 'tenure_months'; value is NOT imputed; nothing is written",
        inputs["missing_val"], "'tenure_months' has 1 missing value", "T05_missing_value.log"))

    # T06 non-existent file
    missing_path = INPUTS / "does_not_exist.csv"
    args, out_dir, proc_dir = failing_run_args(missing_path, "T06")
    proc = run_pipeline(args)
    written = files_under(out_dir) + files_under(proc_dir)
    checks = [("Exit code is 1", proc.returncode == 1), ("Message says input file not found", "Input file not found" in proc.stderr),
              ("No traceback", "Traceback" not in proc.stderr), ("Nothing written", not written)]
    log = write_log("T06_file_not_found.log", "T06 - Non-existent input file", "python run_analysis.py " + " ".join(args), proc, checks,
                    extra=f"Files written: {written or 'none'}")
    results.append({"test_id": "T06", "test_case": "Missing input: path to a file that does not exist",
                    "expected": "Controlled error (exit code 1) saying the input file was not found; nothing is written",
                    "observed": f"Exit code {proc.returncode}. Message: \"{proc.stderr.splitlines()[0] if proc.stderr else 'none'}\" Files written: {len(written)}.",
                    "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log})

    results.append(run_failure_case(
        "T09", "Empty input: completely empty (zero-byte) file",
        "Controlled error (exit code 1) saying the input file is empty; nothing is written",
        inputs["zero"], "Input file is empty", "T09_zero_byte_file.log"))

    # T07 original files unchanged
    mismatches, lines = [], []
    for line in (ROOT / "data" / "original" / "CHECKSUMS.sha256").read_text().splitlines():
        expected_hash, name = line.split()
        actual_hash = sha256(ROOT / "data" / "original" / name)
        lines.append(f"{name}: expected {expected_hash[:16]}... actual {actual_hash[:16]}... {'match' if actual_hash == expected_hash else 'MISMATCH'}")
        if actual_hash != expected_hash:
            mismatches.append(name)
    checks = [("All original input files match the SHA-256 recorded when they were copied", not mismatches)]
    log = write_log("T07_original_unchanged.log", "T07 - Original inputs preserved", "sha256 comparison with data/original/CHECKSUMS.sha256", None, checks, extra="\n".join(lines))
    results.append({"test_id": "T07", "test_case": "Original input files are preserved without modification after all runs",
                    "expected": "SHA-256 of every file in data/original matches the checksum recorded at copy time",
                    "observed": f"{len(lines) - len(mismatches)} of {len(lines)} files match" + (f"; mismatches: {mismatches}" if mismatches else ""),
                    "pass_fail": "PASS" if not mismatches else "FAIL", "evidence": log})

    # T08 reproducibility: two runs give identical tables and findings
    dirs = {}
    for tag in ("run_a", "run_b"):
        out_dir, proc_dir = RUNS / "T08" / tag / "outputs", RUNS / "T08" / tag / "processed"
        p = run_pipeline(["--output-dir", rel(out_dir), "--processed-dir", rel(proc_dir)])
        dirs[tag] = (out_dir, proc_dir, p.returncode)
    compare = []
    for folder_idx, sub in ((0, "summary"), (0, "validation"), (1, "")):
        a_dir, b_dir = dirs["run_a"][folder_idx] / sub, dirs["run_b"][folder_idx] / sub
        for fa in sorted(p for p in a_dir.glob("*") if p.is_file()):
            compare.append((rel(fa).split("run_a/")[-1], sha256(fa) == sha256(b_dir / fa.name) if (b_dir / fa.name).exists() else False))
    checks = [("Both runs exit with code 0", dirs["run_a"][2] == 0 and dirs["run_b"][2] == 0),
              ("At least 10 output files compared", len(compare) >= 10)] + [(f"Identical: {name}", same) for name, same in compare]
    log = write_log("T08_reproducibility.log", "T08 - Reproducibility", "two runs of run_analysis.py into separate folders", None, checks)
    same_count = sum(1 for _, s in compare if s)
    results.append({"test_id": "T08", "test_case": "Reproducibility: running the pipeline twice gives identical summary tables, findings, quality report and working data",
                    "expected": "Every compared output file has an identical SHA-256 in both runs",
                    "observed": f"{same_count} of {len(compare)} compared files identical; exit codes {dirs['run_a'][2]} and {dirs['run_b'][2]}",
                    "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log})

    # T10 records preserved: no deduplication / aggregation
    original_df = pd.read_csv(ORIGINAL, dtype={"customer_id": str})
    working_df = pd.read_csv(ROOT / "data" / "processed" / "churn_working.csv", dtype={"customer_id": str})
    same_values = working_df[original_df.columns.tolist()].equals(original_df)
    checks = [("Working file has the same number of records as the original (160)", len(working_df) == len(original_df) == 160),
              ("Working file still has 8 distinct customer_id values on 160 records", working_df["customer_id"].nunique() == 8),
              ("Original columns in the working file are identical to the original (no values changed)", same_values)]
    log = write_log("T10_records_preserved.log", "T10 - Records preserved", "compare data/processed/churn_working.csv with data/original/practice-data.csv", None, checks,
                    extra=f"original rows={len(original_df)}, working rows={len(working_df)}, distinct customer_id={working_df['customer_id'].nunique()}")
    results.append({"test_id": "T10", "test_case": "All 160 records are preserved: no deduplication or aggregation of repeated customer_id values",
                    "expected": "Working file has 160 records, 8 distinct customer_id values and original columns identical to the original file",
                    "observed": f"{len(working_df)} records; {working_df['customer_id'].nunique()} distinct customer_id values; original columns identical: {same_values}",
                    "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log})

    # T11 terminology consistency (records vs unique customers)
    import json, re
    summary = ROOT / "outputs" / "summary"
    table_checks = []
    for name in ["churn_by_tenure_group", "churn_by_ticket_group", "churn_by_ticket_count", "churn_by_contract"]:
        cols = pd.read_csv(summary / f"{name}.csv", nrows=0).columns.tolist()
        table_checks.append((f"{name}.csv has 'records' and 'record_churn_rate_pct' and no 'customers'/'churn_rate_pct' column",
                             {"records", "record_churn_rate_pct"} <= set(cols) and not ({"customers", "churn_rate_pct"} & set(cols))))
    for name in ["churn_overall", "monthly_charge_by_churn"]:
        cols = pd.read_csv(summary / f"{name}.csv", nrows=0).columns.tolist()
        table_checks.append((f"{name}.csv has 'records' and no 'customers' column", "records" in cols and "customers" not in cols))
    findings_text = (summary / "key_findings.md").read_text(encoding="utf-8")
    quality_text = (RESULTS_DIR / "data_quality_report.md").read_text(encoding="utf-8")
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    nb = json.loads((ROOT / "notebooks" / "customer_churn_eda.ipynb").read_text(encoding="utf-8"))
    nb_markdown = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "markdown")
    nb_all = "\n".join("".join(c["source"]) for c in nb["cells"])
    code_text = (ROOT / "src" / "eda_analysis.py").read_text(encoding="utf-8") + (ROOT / "run_analysis.py").read_text(encoding="utf-8")
    # phrases that would wrongly present record-level rates as unique-customer rates
    risky = re.compile(r"\d+(\.\d+)?% of customers|customers churned|customers with more|customers in their first|Number of customers|churn rate \(% of customers", re.I)
    def strip_negations(text: str) -> str:
        """Drop sentences that deliberately quote a wrong reading in order to say it must NOT be made."""
        return re.sub(r"[^.\n]*(does not mean|\*\*not\*\* be read as)[^\n]*", "", text)

    doc_checks = [
        ("key_findings.md says 'record-level' and 'NOT unique-customer'", "record-level" in findings_text and "NOT unique-customer" in findings_text),
        ("data_quality_report.md says records are not unique customers", "Records are not unique customers" in quality_text),
        ("README states record-level churn rates and the repeated-ID limitation", "record-level" in readme_text and "unique-customer churn cannot be reliably" in readme_text),
        ("Notebook markdown states record-level rates and the repeated-ID limitation", "record-level" in nb_markdown.lower() and "cannot be reliably" in nb_markdown),
        ("Plot code uses 'Record-level churn rate' axis/legend labels and 'Number of records'",
         "Record-level churn rate (% of records)" in code_text and "Number of records (count)" in code_text and "Record-Level Churn Rate by Tenure Group" in code_text),
        ("No phrase presenting record rates as customer rates in README / notebook / findings / plot code (explicit negations such as \"does not mean ...% of customers\" are excluded)",
         not any(risky.search(strip_negations(t)) for t in (readme_text, nb_all, findings_text, code_text))),
    ]
    checks = table_checks + doc_checks
    log = write_log("T11_terminology_consistency.log", "T11 - Records vs customers terminology", "text checks on summary tables, findings, README, notebook and plot code", None, checks,
                    extra="Note: plot images are checked through the plotting code labels, and visually reviewed separately.")
    results.append({"test_id": "T11", "test_case": "Record-level terminology is consistent across summary tables, key findings, quality report, README, notebook and plot labels",
                    "expected": "Tables use 'records'/'record_churn_rate_pct'; documents state record-level rates and the repeated-ID limitation; no wording presents record rates as unique-customer rates",
                    "observed": f"{sum(ok for _, ok in checks)} of {len(checks)} consistency checks passed",
                    "pass_fail": "PASS" if all(ok for _, ok in checks) else "FAIL", "evidence": log})

    results.sort(key=lambda r: r["test_id"])
    # write results
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    columns = ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]
    with open(RESULTS_DIR / "validation-results.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    md = ["# Validation Results", "", "_Generated by `run_validation_tests.py`. PASS/FAIL is decided by code from observed output; see the evidence logs._", "",
          "| Test ID | Test case | Expected | Actual observed | Result | Evidence |", "|---|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['test_id']} | {r['test_case']} | {r['expected']} | {r['observed'].replace('|', '/')} | **{r['pass_fail']}** | `{r['evidence']}` |")
    passed = sum(r["pass_fail"] == "PASS" for r in results)
    md += ["", f"**Summary: {passed} of {len(results)} tests passed.**"]
    (RESULTS_DIR / "validation-results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    shutil.rmtree(RUNS, ignore_errors=True)  # scratch output folders; the logs keep the evidence
    for r in results:
        print(f"{r['test_id']}: {r['pass_fail']}  ({r['evidence']})")
    print(f"{passed} of {len(results)} tests passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
