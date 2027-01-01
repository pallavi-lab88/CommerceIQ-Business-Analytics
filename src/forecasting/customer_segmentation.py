"""Module 2: K-Means Customer Segmentation on RFM Features.

Design highlights:
- Uses person-level `customer_unique_id` RFM features (`recency_days`,
  `frequency`, `monetary_item_gmv`).
- Applies `log1p` transform to skewed Frequency and Monetary variables, then
  standardizes with `StandardScaler`.
- Evaluates candidate cluster counts using silhouette score (with safe sub-sampling
  when N > 5,000 so memory stays well within 8 GB RAM on Windows 11).
- Generates data-driven cluster descriptions from actual cluster medians/means
  and cross-tabulates against rule-based RFM segments (plus Adjusted Rand Index).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.analytics.rfm import compute_rfm_scores

logger = logging.getLogger(__name__)

SILHOUETTE_MAX_SAMPLE = 5_000


def _describe_cluster(row: pd.Series, overall_r: float, overall_f: float, overall_m: float) -> str:
    """Create a transparent description derived strictly from cluster vs overall medians."""
    r_label = "Recent" if row["median_recency_days"] <= overall_r else "Less Recent"
    f_label = "Higher-Frequency" if row["median_frequency"] > overall_f else "Single/Low-Frequency"
    m_label = "Higher-Spend" if row["median_monetary_gmv"] >= overall_m else "Lower-Spend"
    return f"{r_label}, {f_label}, {m_label}"


def run_customer_segmentation(
    fact_orders: pd.DataFrame,
    k_range: tuple[int, ...] = (2, 3, 4, 5, 6),
    random_seed: int = 42,
) -> dict[str, Any]:
    """Fit K-Means on scaled RFM features, evaluate via silhouette, compare to rule-based RFM."""
    rfm_df, as_of_date = compute_rfm_scores(fact_orders)
    n_customers = len(rfm_df)

    valid_ks = [k for k in k_range if 2 <= k < n_customers]
    if n_customers < 10 or not valid_ks:
        return {
            "status": "INSUFFICIENT_DATA",
            "reason": f"Need at least 10 unique customers for K-Means evaluation; found {n_customers}.",
        }

    # Log1p compresses heavy right-skew on marketplace frequency & monetary spend.
    X_raw = np.column_stack(
        [
            rfm_df["recency_days"].to_numpy(dtype=float),
            np.log1p(rfm_df["frequency"].to_numpy(dtype=float)),
            np.log1p(np.clip(rfm_df["monetary_item_gmv"].to_numpy(dtype=float), 0.0, None)),
        ]
    )

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_raw)

    eval_rows: list[dict[str, Any]] = []
    fitted_models: dict[int, KMeans] = {}
    sample_size = SILHOUETTE_MAX_SAMPLE if n_customers > SILHOUETTE_MAX_SAMPLE else None

    for k in valid_ks:
        km = KMeans(n_clusters=k, n_init=10, max_iter=300, random_state=random_seed)
        labels = km.fit_predict(X_scaled)
        n_unique_labels = len(set(labels))
        if n_unique_labels < 2:
            sil = None
        else:
            sil = float(
                silhouette_score(
                    X_scaled,
                    labels,
                    sample_size=sample_size,
                    random_state=random_seed,
                )
            )
        eval_rows.append(
            {
                "k": k,
                "unique_clusters_found": n_unique_labels,
                "silhouette_score": round(sil, 4) if sil is not None else None,
                "silhouette_sampled": sample_size is not None,
                "inertia": round(float(km.inertia_), 2),
            }
        )
        fitted_models[k] = km

    scorable = [r for r in eval_rows if r["silhouette_score"] is not None]
    if not scorable:
        return {
            "status": "INSUFFICIENT_SEPARATION",
            "reason": "Could not form at least 2 distinct clusters across candidate k values.",
            "k_evaluation": eval_rows,
        }

    best_eval = max(scorable, key=lambda r: float(r["silhouette_score"]))
    best_k = int(best_eval["k"])
    best_sil = float(best_eval["silhouette_score"])
    best_km = fitted_models[best_k]

    clustered = rfm_df.copy()
    clustered["cluster_id"] = best_km.labels_.astype(int)

    overall_r = float(clustered["recency_days"].median())
    overall_f = float(clustered["frequency"].median())
    overall_m = float(clustered["monetary_item_gmv"].median())

    summary = clustered.groupby("cluster_id", as_index=False).agg(
        customer_count=("customer_unique_id", "count"),
        median_recency_days=("recency_days", "median"),
        mean_recency_days=("recency_days", "mean"),
        median_frequency=("frequency", "median"),
        mean_frequency=("frequency", "mean"),
        median_monetary_gmv=("monetary_item_gmv", "median"),
        mean_monetary_gmv=("monetary_item_gmv", "mean"),
        total_monetary_gmv=("monetary_item_gmv", "sum"),
    )
    summary["customer_share_pct"] = (summary["customer_count"] / n_customers * 100.0).round(2)
    total_gmv = float(summary["total_monetary_gmv"].sum())
    summary["gmv_share_pct"] = (
        (summary["total_monetary_gmv"] / total_gmv * 100.0).round(2) if total_gmv > 0 else 0.0
    )
    for col in (
        "median_recency_days",
        "mean_recency_days",
        "median_frequency",
        "mean_frequency",
        "median_monetary_gmv",
        "mean_monetary_gmv",
        "total_monetary_gmv",
    ):
        summary[col] = summary[col].round(2)

    summary["cluster_profile"] = [
        _describe_cluster(row, overall_r, overall_f, overall_m)
        for _, row in summary.iterrows()
    ]

    # Compare K-Means clusters with rule-based RFM segments
    crosstab_df = pd.crosstab(clustered["cluster_id"], clustered["segment"]).reset_index()
    ari = float(adjusted_rand_score(clustered["segment"], clustered["cluster_id"]))

    quality_note = (
        f"Weak cluster separation (silhouette={best_sil:.3f} < 0.25): marketplace buyers are mostly "
        "one-time purchasers, so rule-based RFM segments may be more actionable."
        if best_sil < 0.25
        else (
            f"Moderate cluster separation (silhouette={best_sil:.3f})."
            if best_sil < 0.50
            else f"Strong cluster separation (silhouette={best_sil:.3f})."
        )
    )

    pipeline_obj = Pipeline([("scaler", scaler), ("kmeans", best_km)])

    return {
        "status": "COMPLETED",
        "n_customers": n_customers,
        "rfm_reference_date": str(as_of_date.date()),
        "features_used": ["recency_days", "log1p(frequency)", "log1p(monetary_item_gmv)"],
        "selected_k": best_k,
        "best_silhouette_score": best_sil,
        "quality_interpretation": quality_note,
        "adjusted_rand_index_vs_rule_rfm": round(ari, 4),
        "k_evaluation": eval_rows,
        "cluster_summary": summary.to_dict(orient="records"),
        "crosstab_vs_rule_rfm": crosstab_df.to_dict(orient="records"),
        "model_object": pipeline_obj,
        "clustered_df": clustered,
    }


def save_segmentation_artifacts(
    result: dict[str, Any],
    output_dir: Path,
    prefix: str = "customer_segmentation",
) -> dict[str, str]:
    """Persist K-Means pipeline, evaluation JSON, cluster CSVs, and Plotly HTML chart."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    if result.get("status") != "COMPLETED":
        meta_path = output_dir / f"{prefix}_metrics.json"
        meta_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        return {"metrics_json": str(meta_path)}

    model_path = output_dir / f"{prefix}_model.joblib"
    joblib.dump(result["model_object"], model_path)
    paths["model_joblib"] = str(model_path)

    summary_csv = output_dir / f"{prefix}_clusters.csv"
    pd.DataFrame(result["cluster_summary"]).to_csv(summary_csv, index=False)
    paths["clusters_csv"] = str(summary_csv)

    crosstab_csv = output_dir / f"{prefix}_vs_rfm.csv"
    pd.DataFrame(result["crosstab_vs_rule_rfm"]).to_csv(crosstab_csv, index=False)
    paths["crosstab_csv"] = str(crosstab_csv)

    # Sample scatter plot to keep HTML lightweight in browser
    plot_df = result["clustered_df"]
    if len(plot_df) > 3000:
        plot_df = plot_df.sample(n=3000, random_state=42)
    plot_df = plot_df.copy()
    plot_df["cluster_id"] = plot_df["cluster_id"].astype(str)
    fig = px.scatter(
        plot_df,
        x="recency_days",
        y="monetary_item_gmv",
        color="cluster_id",
        hover_data=["frequency", "segment"],
        title=f"K-Means Customer Clusters (k={result['selected_k']}, silhouette={result['best_silhouette_score']:.3f})",
        labels={"recency_days": "Recency (days)", "monetary_item_gmv": "Historical Item GMV"},
        template="plotly_white",
    )
    html_path = output_dir / f"{prefix}_chart.html"
    fig.write_html(html_path, include_plotlyjs="cdn")
    paths["chart_html"] = str(html_path)

    serializable = {k: v for k, v in result.items() if k not in {"model_object", "clustered_df"}}
    meta_path = output_dir / f"{prefix}_metrics.json"
    meta_path.write_text(json.dumps(serializable, indent=2, default=str), encoding="utf-8")
    paths["metrics_json"] = str(meta_path)
    return paths
