"""Мониторинг уровня данных: data drift через Evidently (Часть 5.1).

Сравнивает эталонное распределение (обучающая выборка) с текущим
production-батчем; пишет HTML-отчёт и скалярный drift-score для алертов.
"""
import argparse
import json

import pandas as pd
from evidently.report import Report
from evidently.metrics import DataDriftTable, DatasetDriftMetric


def compute_drift(reference_path: str, current_path: str, out_html: str = "results/drift_report.html"):
    ref = pd.read_csv(reference_path)
    cur = pd.read_csv(current_path)
    cols = [c for c in ("price", "product_id") if c in ref.columns]
    report = Report(metrics=[DatasetDriftMetric(), DataDriftTable()])
    report.run(reference_data=ref[cols], current_data=cur[cols])
    report.save_html(out_html)
    result = report.as_dict()
    score = result["metrics"][0]["result"]["drift_score"] \
        if "drift_score" in result["metrics"][0]["result"] \
        else result["metrics"][0]["result"]["share_of_drifted_columns"]
    return float(score)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", default="data/sample_events.csv")
    p.add_argument("--current", default="data/sample_events.csv")
    p.add_argument("--out", default="results/drift_report.html")
    args = p.parse_args()
    score = compute_drift(args.reference, args.current, args.out)
    print(f"data_drift_score={score:.4f}")
    with open("results/drift.json", "w") as f:
        json.dump({"data_drift_score": score}, f)
