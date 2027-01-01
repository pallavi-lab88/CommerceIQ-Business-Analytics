"""Generators for JSON and Markdown Data Quality & Reconciliation reports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.preprocessing.cleaners import CleanedBundle
from src.validation.checks import QualityCheckResult, ReconciliationSummary


def build_report_payload(
    bundle: CleanedBundle,
    checks: list[QualityCheckResult],
    reconciliation: ReconciliationSummary,
    data_source: str,
    run_id: str,
) -> dict:
    """Assemble a JSON-serializable report dictionary."""
    pass_count = sum(1 for c in checks if c.status == "PASS")
    warn_count = sum(1 for c in checks if c.status == "WARN")
    fail_count = sum(1 for c in checks if c.status == "FAIL")

    tables_payload: dict[str, dict] = {}
    for name, s in bundle.summaries.items():
        tables_payload[name] = {
            "original_rows": s.original_rows,
            "processed_rows": s.processed_rows,
            "total_excluded": s.total_excluded,
            "exact_duplicates_removed": s.exact_duplicates_removed,
            "key_duplicates_removed": s.key_duplicates_removed,
            "missing_values_before": s.missing_values_before,
            "missing_values_after": s.missing_values_after,
            "invalid_records": s.invalid_records,
            "excluded_reasons": s.excluded_reasons,
            "cleaning_actions": s.cleaning_actions,
        }

    return {
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": data_source,
        "summary": {
            "total_checks": len(checks),
            "passed": pass_count,
            "warnings": warn_count,
            "failed": fail_count,
            "reconciled": reconciliation.is_reconciled,
        },
        "reconciliation": reconciliation.to_dict(),
        "unmatched_foreign_keys": bundle.unmatched_foreign_keys,
        "tables": tables_payload,
        "quality_checks": [c.to_dict() for c in checks],
        "notes": bundle.notes,
    }


def render_markdown_report(payload: dict) -> str:
    """Render a clean human-readable Markdown Data Quality Report."""
    s = payload["summary"]
    r = payload["reconciliation"]
    lines: list[str] = [
        "# CommerceIQ – Data Quality & Reconciliation Report",
        "",
        f"- **Run ID:** `{payload['run_id']}`",
        f"- **Generated (UTC):** `{payload['generated_at_utc']}`",
        f"- **Data Source:** `{payload['data_source']}`",
        f"- **Checks Summary:** `{s['passed']} PASS` · `{s['warnings']} WARN` · `{s['failed']} FAIL`",
        f"- **Financial & Grain Reconciliation:** `{'RECONCILED' if s['reconciled'] else 'FAILED'}`",
        "",
        "---",
        "",
        "## 1. Row Counts & Exclusion Summary",
        "",
        "| Table | Original Rows | Processed Rows | Excluded / Collapsed | Exact Dups | Key Dups |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, info in payload["tables"].items():
        lines.append(
            f"| `{name}` | {info['original_rows']:,} | {info['processed_rows']:,} | "
            f"{info['total_excluded']:,} | {info['exact_duplicates_removed']:,} | "
            f"{info['key_duplicates_removed']:,} |"
        )

    lines.extend(
        [
            "",
            "## 2. Financial & Order Count Reconciliation",
            "",
            "| Metric | Transactional Grain | Reporting Grain (`fact_orders`) | Status |",
            "|---|---:|---:|---|",
            f"| Order Count | {r['orders_count_clean']:,} | {r['fact_orders_count']:,} | "
            f"{'PASS' if r['orders_count_clean'] == r['fact_orders_count'] else 'FAIL'} |",
            f"| Item Price Total | {r['items_total_raw_grain']:,.2f} | {r['items_total_fact_grain']:,.2f} | "
            f"{'PASS' if abs(r['items_total_raw_grain'] - r['items_total_fact_grain']) <= 0.01 else 'FAIL'} |",
            f"| Freight Total | {r['freight_total_raw_grain']:,.2f} | {r['freight_total_fact_grain']:,.2f} | "
            f"{'PASS' if abs(r['freight_total_raw_grain'] - r['freight_total_fact_grain']) <= 0.01 else 'FAIL'} |",
            f"| Payment Total | {r['payment_total_raw_grain']:,.2f} | {r['payment_total_fact_grain']:,.2f} | "
            f"{'PASS' if abs(r['payment_total_raw_grain'] - r['payment_total_fact_grain']) <= 0.01 else 'FAIL'} |",
            "",
            f"- **Gross Order Value (`items + freight`):** `{r['gross_order_value_fact']:,.2f}`",
            f"- **Payment − Gross Difference (vouchers/rounding/canceled):** `{r['payment_vs_gross_diff']:,.2f}`",
            "",
            "## 3. Unmatched Foreign Keys (Pre-Enforcement)",
            "",
            "| Relationship | Unmatched Count |",
            "|---|---:|",
        ]
    )
    for fk, count in payload["unmatched_foreign_keys"].items():
        lines.append(f"| `{fk}` | {count:,} |")

    lines.extend(["", "## 4. Missing Values, Invalid Records & Exclusions", ""])
    for name, info in payload["tables"].items():
        lines.append(f"### `{name}`")
        lines.append(
            f"- **Missing (Before):** `{info['missing_values_before'] or 'None'}`"
        )
        lines.append(
            f"- **Missing (After):** `{info['missing_values_after'] or 'None'}`"
        )
        lines.append(
            f"- **Invalid / Flagged Records:** `{info['invalid_records'] or 'None'}`"
        )
        lines.append(
            f"- **Excluded Reasons:** `{info['excluded_reasons'] or 'None'}`"
        )
        lines.append("- **Cleaning Actions:**")
        for action in info["cleaning_actions"]:
            lines.append(f"  - {action}")
        lines.append("")

    lines.extend(
        [
            "## 5. Automated Data Quality Checks",
            "",
            "| Status | Table | Check | Metric | Threshold | Notes |",
            "|---|---|---|---|---|---|",
        ]
    )
    for chk in payload["quality_checks"]:
        lines.append(
            f"| **{chk['status']}** | `{chk['table_name']}` | `{chk['check_name']}` | "
            f"`{chk['metric_value']}` | `{chk['threshold']}` | {chk['details']} |"
        )

    lines.extend(["", "## 6. Methodology Notes", ""])
    for note in payload["notes"]:
        lines.append(f"- {note}")

    return "\n".join(lines) + "\n"


def write_quality_reports(
    payload: dict,
    reports_dir: Path,
    filename_prefix: str = "data_quality_report",
) -> tuple[Path, Path]:
    """Write JSON and Markdown Data Quality reports to `reports_dir`."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = reports_dir / f"{filename_prefix}.json"
    md_path = reports_dir / f"{filename_prefix}.md"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown_report(payload), encoding="utf-8")
    return json_path, md_path
