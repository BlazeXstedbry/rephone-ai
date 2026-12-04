"""Pandas-driven Dataset Intelligence analytics service backed by SQLAlchemy."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.ml.model_registry import registry
from app.services.dataset_service import load_active_dataframe


def compute_market_insights(
    brand: str | None = None,
    storage_gb: int | None = None,
    age_years: float | None = None,
    condition: str | None = None,
    city: str | None = None,
) -> dict[str, Any]:
    full_df = load_active_dataframe()
    target = "estimated_resale_price_inr"

    available_filters = {
        "brands": sorted(full_df["brand"].dropna().astype(str).unique().tolist()) if "brand" in full_df.columns else [],
        "storage_options_gb": sorted([int(v) for v in full_df["storage_gb"].dropna().unique().tolist()]) if "storage_gb" in full_df.columns else [],
        "age_options_years": sorted([float(v) for v in full_df["age_years"].dropna().unique().tolist()]) if "age_years" in full_df.columns else [],
        "conditions": sorted(full_df["condition"].dropna().astype(str).unique().tolist()) if "condition" in full_df.columns else [],
        "cities": sorted(full_df["city"].dropna().astype(str).unique().tolist()) if "city" in full_df.columns else [],
    }

    df = full_df.copy()
    if brand and brand.lower() != "all" and "brand" in df.columns:
        df = df[df["brand"].astype(str).str.lower() == brand.lower()]
    if storage_gb is not None and "storage_gb" in df.columns:
        df = df[df["storage_gb"] == float(storage_gb)]
    if age_years is not None and "age_years" in df.columns:
        df = df[df["age_years"] == float(age_years)]
    if condition and condition.lower() != "all" and "condition" in df.columns:
        df = df[df["condition"].astype(str).str.lower() == condition.lower()]
    if city and city.lower() != "all" and "city" in df.columns:
        df = df[df["city"].astype(str).str.lower() == city.lower()]

    if df.empty:
        return {
            "title": "Dataset Market Insights",
            "display_heading": "Dataset Intelligence",
            "source_label": "Synthetic Educational Indian Smartphone Dataset (KumarXAI / Hugging Face, Apache-2.0)",
            "is_synthetic": True,
            "empty": True,
            "limited_data": True,
            "available_filters": available_filters,
            "dataset_statistics": {
                "total_dataset_rows": int(len(full_df)),
                "row_count": 0,
                "mean_price_inr": 0.0,
                "median_price_inr": 0.0,
                "std_price_inr": 0.0,
                "min_price_inr": 0.0,
                "max_price_inr": 0.0,
            },
            "by_brand": [],
            "by_storage": [],
            "by_age": [],
            "by_battery_health": [],
            "by_condition": [],
            "by_city": [],
            "by_ram": [],
            "price_distribution": [],
            "scatter_sample": [],
            "ols_reference_curve": [],
            "deterministic_insights": [
                "No dataset records match the selected combination of filters. Reset or broaden one filter."
            ],
        }

    # 1 & 2. Average & median price by brand (+ composition share)
    total_n = max(1, len(df))
    by_brand = (
        df.groupby("brand", as_index=False)[target]
        .agg(count="count", avg_price_inr="mean", median_price_inr="median")
        .sort_values("avg_price_inr", ascending=False)
    )
    brand_stats = [
        {
            "brand": str(r["brand"]),
            "count": int(r["count"]),
            "share_pct": round(float(r["count"]) / total_n * 100.0, 2),
            "avg_price_inr": round(float(r["avg_price_inr"]), 2),
            "median_price_inr": round(float(r["median_price_inr"]), 2),
        }
        for _, r in by_brand.iterrows()
    ]

    # 3. Storage vs resale price
    by_storage = (
        df.groupby("storage_gb", as_index=False)[target]
        .agg(count="count", avg_price_inr="mean", median_price_inr="median")
        .sort_values("storage_gb")
    )
    storage_stats = [
        {
            "storage_gb": int(r["storage_gb"]),
            "count": int(r["count"]),
            "avg_price_inr": round(float(r["avg_price_inr"]), 2),
            "median_price_inr": round(float(r["median_price_inr"]), 2),
        }
        for _, r in by_storage.iterrows()
    ]

    # 4. Age vs resale price
    by_age = (
        df.groupby("age_years", as_index=False)[target]
        .agg(count="count", avg_price_inr="mean", median_price_inr="median")
        .sort_values("age_years")
    )
    age_stats = [
        {
            "age_years": float(r["age_years"]),
            "count": int(r["count"]),
            "avg_price_inr": round(float(r["avg_price_inr"]), 2),
            "median_price_inr": round(float(r["median_price_inr"]), 2),
        }
        for _, r in by_age.iterrows()
    ]

    # 5. Battery health buckets vs price
    battery_stats: list[dict[str, Any]] = []
    if "battery_health_pct" in df.columns:
        bins = [59, 70, 80, 90, 100]
        labels = ["60–70%", "71–80%", "81–90%", "91–100%"]
        tmp = df.assign(bat_bin=pd.cut(df["battery_health_pct"], bins=bins, labels=labels))
        gb = tmp.groupby("bat_bin", observed=False, as_index=False)[target].agg(
            count="count", avg_price_inr="mean", median_price_inr="median"
        )
        battery_stats = [
            {
                "bucket": str(r["bat_bin"]),
                "count": int(r["count"]),
                "avg_price_inr": round(float(r["avg_price_inr"]), 2) if pd.notna(r["avg_price_inr"]) else 0.0,
                "median_price_inr": round(float(r["median_price_inr"]), 2) if pd.notna(r["median_price_inr"]) else 0.0,
            }
            for _, r in gb.iterrows()
            if int(r["count"]) > 0
        ]

    # 6. Condition vs price
    condition_stats: list[dict[str, Any]] = []
    if "condition" in df.columns:
        gc = (
            df.groupby("condition", as_index=False)[target]
            .agg(count="count", avg_price_inr="mean", median_price_inr="median")
            .sort_values("avg_price_inr", ascending=False)
        )
        condition_stats = [
            {
                "condition": str(r["condition"]),
                "count": int(r["count"]),
                "share_pct": round(float(r["count"]) / total_n * 100.0, 2),
                "avg_price_inr": round(float(r["avg_price_inr"]), 2),
                "median_price_inr": round(float(r["median_price_inr"]), 2),
            }
            for _, r in gc.iterrows()
        ]

    # 7. City comparisons
    city_stats: list[dict[str, Any]] = []
    if "city" in df.columns:
        gcity = (
            df.groupby("city", as_index=False)[target]
            .agg(count="count", avg_price_inr="mean", median_price_inr="median")
            .sort_values("avg_price_inr", ascending=False)
        )
        city_stats = [
            {
                "city": str(r["city"]),
                "count": int(r["count"]),
                "avg_price_inr": round(float(r["avg_price_inr"]), 2),
                "median_price_inr": round(float(r["median_price_inr"]), 2),
            }
            for _, r in gcity.iterrows()
        ]

    # 8. RAM vs price
    ram_stats: list[dict[str, Any]] = []
    if "ram_gb" in df.columns:
        gram = (
            df.groupby("ram_gb", as_index=False)[target]
            .agg(count="count", avg_price_inr="mean", median_price_inr="median")
            .sort_values("ram_gb")
        )
        ram_stats = [
            {
                "ram_gb": int(r["ram_gb"]),
                "count": int(r["count"]),
                "avg_price_inr": round(float(r["avg_price_inr"]), 2),
                "median_price_inr": round(float(r["median_price_inr"]), 2),
            }
            for _, r in gram.iterrows()
        ]

    # 9. Price distribution histogram (10 bins)
    prices = df[target].to_numpy(dtype=float)
    n_bins = min(10, max(3, len(np.unique(prices))))
    counts, edges = np.histogram(prices, bins=n_bins)
    price_distribution = [
        {
            "range_label": f"₹{int(round(edges[i] / 1000))}k–₹{int(round(edges[i + 1] / 1000))}k",
            "min_inr": round(float(edges[i]), 2),
            "max_inr": round(float(edges[i + 1]), 2),
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]

    # Sampled scatter points (deterministic stride up to 140 points)
    stride = max(1, len(df) // 140)
    scatter_sample = [
        {
            "age_years": float(r["age_years"]),
            "storage_gb": int(r["storage_gb"]),
            "price_inr": float(r[target]),
            "brand": str(r["brand"]) if "brand" in df.columns else "",
            "model": str(r["model"]) if "model" in df.columns else "",
            "condition": str(r["condition"]) if "condition" in df.columns else "",
        }
        for _, r in df.iloc[::stride].head(140).iterrows()
    ]

    # OLS & GD reference curve evaluated at median storage of filtered subset
    ols_reference_curve: list[dict[str, float]] = []
    if registry.baseline_artifact is not None:
        med_storage = float(df["storage_gb"].median())
        ols_m = registry.baseline_artifact["ols_model"]
        gd_m = registry.baseline_artifact["gd_model"]
        for a in [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]:
            ols_reference_curve.append(
                {
                    "age_years": a,
                    "storage_gb": med_storage,
                    "ols_price_inr": round(float(ols_m.predict_single(a, med_storage)), 2),
                    "gd_price_inr": round(float(gd_m.predict_single(a, med_storage)), 2),
                }
            )

    insights: list[str] = []
    if len(df) < 10:
        insights.append(f"Limited sample warning: only {len(df)} record(s) match the active filter selection.")
    if brand_stats:
        top_b = brand_stats[0]
        low_b = brand_stats[-1]
        if len(brand_stats) > 1:
            insights.append(
                f"Highest mean resale price in selection: {top_b['brand']} (₹{top_b['avg_price_inr']:,.0f}, n={top_b['count']}); "
                f"lowest: {low_b['brand']} (₹{low_b['avg_price_inr']:,.0f}, n={low_b['count']})."
            )
        else:
            insights.append(
                f"Selected brand {top_b['brand']} averages ₹{top_b['avg_price_inr']:,.0f} (median ₹{top_b['median_price_inr']:,.0f}, n={top_b['count']})."
            )
    if len(age_stats) >= 2:
        y0, y_last = age_stats[0], age_stats[-1]
        insights.append(
            f"Mean resale price shifts from ₹{y0['avg_price_inr']:,.0f} at age {y0['age_years']:g} yrs "
            f"to ₹{y_last['avg_price_inr']:,.0f} at age {y_last['age_years']:g} yrs."
        )
    if condition_stats:
        insights.append(
            f"Condition '{condition_stats[0]['condition']}' averages ₹{condition_stats[0]['avg_price_inr']:,.0f} "
            f"vs '{condition_stats[-1]['condition']}' at ₹{condition_stats[-1]['avg_price_inr']:,.0f}."
        )

    return {
        "title": "Dataset Market Insights",
        "display_heading": "Dataset Intelligence",
        "source_label": "Synthetic Educational Indian Smartphone Dataset (KumarXAI / Hugging Face, Apache-2.0)",
        "is_synthetic": True,
        "empty": False,
        "limited_data": len(df) < 15,
        "available_filters": available_filters,
        "dataset_statistics": {
            "total_dataset_rows": int(len(full_df)),
            "row_count": int(len(df)),
            "mean_price_inr": round(float(np.mean(prices)), 2),
            "median_price_inr": round(float(np.median(prices)), 2),
            "std_price_inr": round(float(np.std(prices)), 2),
            "min_price_inr": round(float(np.min(prices)), 2),
            "max_price_inr": round(float(np.max(prices)), 2),
        },
        "by_brand": brand_stats,
        "by_storage": storage_stats,
        "by_age": age_stats,
        "by_battery_health": battery_stats,
        "by_condition": condition_stats,
        "by_city": city_stats,
        "by_ram": ram_stats,
        "price_distribution": price_distribution,
        "scatter_sample": scatter_sample,
        "ols_reference_curve": ols_reference_curve,
        "deterministic_insights": insights,
    }
