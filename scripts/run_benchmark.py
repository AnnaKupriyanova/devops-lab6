"""Реальный бенчмарк лабораторной (вариант 5: storage tiering -50%).

Что измеряется ПО-НАСТОЯЩЕМУ на этой машине:
  1. Размер сэмпла CSV и размер после конвертации в Parquet (snappy)
     -> реальный compression_ratio.
  2. Длительность ETL (построение фичей рекомендательной системы).
  3. Data drift (PSI по цене между двумя половинами потока событий).

Что моделируется на основе измеренного:
  * Стоимость хранения за год: baseline (всё на SSD) vs tiering hot/warm/cold.
  * Latency/availability берутся из results/latency_report.json (scripts/load_test.py).

Результат: results/cost_report.json
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.cost.cost_model import (
    baseline_storage_cost, optimized_storage_cost, savings_pct,
    tiering_only_savings, job_cost, cost_optimization_factor, gpu_cost_model,
)

# Факты о датасете Kaggle (размеры сырых CSV со страницы датасета)
DATASET_FACTS = {
    "2019-Oct.csv": 5.67,   # GB
    "2019-Nov.csv": 8.97,   # GB
}
CSV_GB_PER_MONTH = (DATASET_FACTS["2019-Oct.csv"] + DATASET_FACTS["2019-Nov.csv"]) / 2


def measure_parquet_compression(csv_path: str, parquet_path: str) -> dict:
    """Реальная конвертация CSV -> Parquet(snappy), реальный размер."""
    df = pd.read_csv(csv_path)
    df.to_parquet(parquet_path, compression="snappy", index=False)
    csv_bytes = os.path.getsize(csv_path)
    pq_bytes = os.path.getsize(parquet_path)
    return {
        "csv_bytes": csv_bytes,
        "parquet_bytes": pq_bytes,
        "compression_ratio": round(pq_bytes / csv_bytes, 4),
        "rows": len(df),
    }


def run_etl(csv_path: str, features_out: str) -> dict:
    """Реальный ETL (pandas-эквивалент Spark-джобы ecommerce_etl.py):
    top-N популярных товаров + история пользователя -> JSON для Feature Store.
    """
    t0 = time.time()
    df = pd.read_csv(csv_path, parse_dates=["event_time"])
    purchases = df[df["event_type"] == "purchase"]

    popular = (
        purchases.groupby("product_id")
        .agg(purchases=("product_id", "size"), avg_price=("price", "mean"))
        .sort_values("purchases", ascending=False)
        .head(500)
    )

    act = df[df["event_type"].isin(["purchase", "cart"])]
    act = act.sort_values("event_time").groupby("user_id").tail(20)
    history = act.groupby("user_id").agg(
        recent_products=("product_id", lambda s: [str(x) for x in s]),
        categories=("category_code", lambda s: sorted({str(x) for x in s})),
        events=("product_id", "size"),
    )

    features = {
        "popular": [str(p) for p in popular.index],
        "users": {str(u): row.to_dict() for u, row in history.iterrows()},
    }
    with open(features_out, "w") as f:
        json.dump(features, f)
    duration = time.time() - t0
    return {
        "duration_sec": round(duration, 2),
        "rows": len(df),
        "popular_items": len(features["popular"]),
        "users_with_history": len(features["users"]),
        "features_bytes": os.path.getsize(features_out),
    }


def compute_drift_psi(csv_path: str, column: str = "price", buckets: int = 10) -> float:
    """PSI (Population Stability Index) между первой и второй половиной потока."""
    df = pd.read_csv(csv_path, usecols=[column]).dropna()
    half = len(df) // 2
    ref, cur = df[column].iloc[:half], df[column].iloc[half:]
    edges = np.linspace(ref.min(), ref.max(), buckets + 1)
    r = np.histogram(ref, bins=edges)[0] / len(ref)
    c = np.histogram(cur, bins=edges)[0] / len(cur)
    r = np.clip(r, 1e-4, None)
    c = np.clip(c, 1e-4, None)
    return float(np.sum((r - c) * np.log(r / c)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="data/sample_events.csv")
    p.add_argument("--out", default="results/cost_report.json")
    args = p.parse_args()

    os.makedirs("results", exist_ok=True)

    print("1/4  Замер сжатия CSV -> Parquet ...")
    comp = measure_parquet_compression(args.input, "results/sample_events.parquet")
    print(f"     {comp['csv_bytes']/1e6:.1f} MB -> {comp['parquet_bytes']/1e6:.1f} MB "
          f"(ratio={comp['compression_ratio']})")

    print("2/4  Реальный ETL (фичи -> Feature Store) ...")
    etl = run_etl(args.input, "results/features.json")
    print(f"     {etl['rows']} строк за {etl['duration_sec']} c, "
          f"{etl['popular_items']} popular, {etl['users_with_history']} пользователей")

    print("3/4  Data drift (PSI по цене) ...")
    psi = compute_drift_psi(args.input)
    print(f"     PSI={psi:.4f}")

    print("4/4  Расчёт стоимости хранения (baseline vs tiering) ...")
    base = baseline_storage_cost(CSV_GB_PER_MONTH)
    opt = optimized_storage_cost(CSV_GB_PER_MONTH, comp["compression_ratio"])
    sav = savings_pct(base, opt)

    latency = {}
    if os.path.exists("results/latency_report.json"):
        latency = json.load(open("results/latency_report.json"))
    latency_peak = {}
    if os.path.exists("results/latency_report_peak.json"):
        latency_peak = json.load(open("results/latency_report_peak.json"))

    report = {
        "scenario": "recommender-system",
        "variant_digit": 5,
        "requirement": "Снизить затраты на хранение на 50% через tiering",
        "required_savings_pct": 50,
        "measured": {
            "compression": comp,
            "etl": etl,
            "data_drift_psi": round(psi, 4),
        },
        "storage": {
            "dataset_facts_gb": DATASET_FACTS,
            "csv_gb_per_month": CSV_GB_PER_MONTH,
            "baseline": {"config": "все 12 месяцев CSV на gp3 SSD ($0.08/GB-мес)",
                         "cost_usd_year": round(base, 2)},
            "optimized": {"config": "Parquet(snappy) + tiering: 2 мес hot, 2 мес warm S3, 8 мес Glacier",
                          "cost_usd_year": round(opt, 2)},
            "tiering_only_savings_pct": round(tiering_only_savings(), 2),
            "total_savings_pct": round(sav, 2),
        },
        "compute": {
            "cost_per_job_baseline": round(job_cost(0.75, 10, "c5.2xlarge", 0.0), 4),
            "cost_per_job_optimized": round(job_cost(0.6, 10, "c5.2xlarge", 0.5), 4),
        },
        "cost_optimization_factor": round(cost_optimization_factor(base, opt), 2),
        "gpu_cost_model": gpu_cost_model(gpu_hour_cost=0.0, query_seconds=45),
        # SLA замеряется на номинальной нагрузке (50 rps);
        # пик 2x без autoscaling'а документируется отдельно (см. README, Часть 6)
        "availability": latency.get("availability", None),
        "p95_latency_ms": latency.get("p95_ms", None),
        "latency_normal_load": latency or None,
        "latency_peak_load_2x": latency_peak or None,
        "data_drift_score": round(psi, 4),
    }
    with open(args.out, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nstorage: baseline=${base:.2f}/год optimized=${opt:.2f}/год")
    print(f"tiering-only savings = {tiering_only_savings():.2f}% (требуется >= 50%)")
    print(f"total savings (tiering + parquet) = {sav:.2f}%")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
