"""Проверка метрик canary-релиза против порога (Часть 4.4 / deploy.yml).

Читает результаты проверок из results/cost_report.json (или CI-артефакта)
и возвращает exit 0, если все метрики в норме.
"""
import argparse
import json
import sys


def check(report_path: str, threshold: float) -> bool:
    with open(report_path) as f:
        r = json.load(f)
    checks = {
        "availability": r["availability"] >= threshold,
        "p95_latency_sla": r["p95_latency_ms"] < 100,
        "savings": r["achieved_savings_pct"] >= r["required_savings_pct"],
        "drift": r["data_drift_score"] <= 0.2,
    }
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    return all(checks.values())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=0.95)
    p.add_argument("--report", default="results/cost_report.json")
    args = p.parse_args()
    sys.exit(0 if check(args.report, args.threshold) else 1)
