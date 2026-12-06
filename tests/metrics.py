"""Фиксированные метрики вывода (формат из задания: ## METRICS ##)."""
import json
import os

REQUIRED_COST_SAVINGS = 50  # вариант 5: снизить затраты на хранение на 50% через tiering
REPORT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "results", "cost_report.json")


def load_report(path: str = REPORT_PATH) -> dict:
    with open(path) as f:
        return json.load(f)


def print_metrics(report: dict | None = None):
    r = report or load_report()
    print("## METRICS ##")
    print(f"REQUIRED_COST_SAVINGS={r.get('required_savings_pct', REQUIRED_COST_SAVINGS)}")
    print(f"ACHIEVED_COST_SAVINGS={r['storage']['tiering_only_savings_pct']:.2f}")
    print(f"SYSTEM_AVAILABILITY={r['availability']:.4f}")
    print(f"COST_PER_JOB={r['compute']['cost_per_job_optimized']:.4f}")
    print(f"DATA_DRIFT_SCORE={r['data_drift_score']:.4f}")


if __name__ == "__main__":
    print_metrics()
