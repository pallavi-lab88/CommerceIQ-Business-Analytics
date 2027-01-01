"""Module 4: Monthly Cohort Retention Analysis.

Strictly uses `customer_unique_id` for cohort membership and retention.
CRITICAL METHODOLOGY RULE:
Future / unobservable cohort periods (`cohort_month + offset > max_observed_month`)
are returned as `NaN` (`None`), NEVER coerced to 0% retention.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_cohort_retention(
    fact_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute tidy cohort retention table and observable-only heatmap matrix.

    Returns:
        Tuple of:
          - long_df: columns [cohort_year_month, period_month, months_since_acquisition,
                              cohort_size, active_customers, retention_pct, is_observable]
          - matrix_df: pivot table indexed by cohort_year_month, columns = months_since_acquisition,
                       values = retention_pct (NaN for future unobservable periods)
    """
    if fact_orders.empty:
        return (
            pd.DataFrame(
                columns=[
                    "cohort_year_month",
                    "period_month",
                    "months_since_acquisition",
                    "cohort_size",
                    "active_customers",
                    "retention_pct",
                    "is_observable",
                ]
            ),
            pd.DataFrame(),
        )

    df = fact_orders[["customer_unique_id", "cohort_year_month", "purchase_year_month"]].drop_duplicates()
    df["cohort_period"] = pd.PeriodIndex(df["cohort_year_month"], freq="M")
    df["purchase_period"] = pd.PeriodIndex(df["purchase_year_month"], freq="M")
    df["months_since_acquisition"] = (
        (df["purchase_period"].dt.year - df["cohort_period"].dt.year) * 12
        + (df["purchase_period"].dt.month - df["cohort_period"].dt.month)
    )

    max_observed_period = df["purchase_period"].max()
    cohort_sizes = (
        df[df["months_since_acquisition"] == 0]
        .groupby("cohort_year_month")["customer_unique_id"]
        .nunique()
        .to_dict()
    )

    # Active counts per observed (cohort, offset)
    active_counts = (
        df.groupby(["cohort_year_month", "months_since_acquisition"])["customer_unique_id"]
        .nunique()
        .to_dict()
    )

    all_cohorts = sorted(cohort_sizes.keys())
    min_cohort_period = pd.Period(all_cohorts[0], freq="M")
    max_calendar_offset = (
        (max_observed_period.year - min_cohort_period.year) * 12
        + (max_observed_period.month - min_cohort_period.month)
    )
    max_offset = max(int(df["months_since_acquisition"].max()), int(max_calendar_offset))

    rows: list[dict] = []
    for cohort_str in all_cohorts:
        cohort_period = pd.Period(cohort_str, freq="M")
        size = int(cohort_sizes[cohort_str])
        for offset in range(0, max_offset + 1):
            target_period = cohort_period + offset
            is_observable = target_period <= max_observed_period
            if is_observable:
                active = int(active_counts.get((cohort_str, offset), 0))
                retention = round(100.0 * active / size, 2) if size > 0 else np.nan
            else:
                active = None  # type: ignore[assignment]
                retention = np.nan

            rows.append(
                {
                    "cohort_year_month": cohort_str,
                    "period_month": str(target_period),
                    "months_since_acquisition": offset,
                    "cohort_size": size,
                    "active_customers": active,
                    "retention_pct": retention,
                    "is_observable": bool(is_observable),
                }
            )

    long_df = pd.DataFrame(rows)
    matrix_df = long_df.pivot(
        index="cohort_year_month",
        columns="months_since_acquisition",
        values="retention_pct",
    )
    matrix_df.index.name = "cohort_year_month"
    matrix_df.columns.name = "months_since_acquisition"
    return long_df, matrix_df
