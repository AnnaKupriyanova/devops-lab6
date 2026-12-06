"""Автоматические проверки требований лабораторной.

Запуск: python tests/check_requirements.py
Перед запуском:
  python scripts/run_benchmark.py      # реальные замеры (сжатие, ETL, drift)
  python scripts/load_test.py          # реальные latency/availability
"""
import sys

from metrics import REQUIRED_COST_SAVINGS, load_report, print_metrics


def test_cost_optimization(report) -> bool:
    """Вариант 5: снизить затраты на хранение на 50% через tiering."""
    savings = report["storage"]["tiering_only_savings_pct"]
    total = report["storage"]["total_savings_pct"]
    ok = savings >= REQUIRED_COST_SAVINGS
    print(f"[{'PASS' if ok else 'FAIL'}] storage: экономия за счёт tiering {savings:.2f}% "
          f"(требуется >= {REQUIRED_COST_SAVINGS}%), всего со сжатием {total:.2f}%")
    return ok


def test_sla(report) -> bool:
    """SLA рекомендательной системы: 99.5% доступности, p95 < 100 мс."""
    availability = report["availability"]
    latency_ok = report["p95_latency_ms"] < 100
    ok = availability >= 0.995 and latency_ok
    print(f"[{'PASS' if ok else 'FAIL'}] SLA: доступность {availability:.4f} "
          f"(>= 0.995), p95 latency {report['p95_latency_ms']} мс (< 100)")
    return ok


def test_drift(report) -> bool:
    """Data drift (PSI) в пределах порога алерта."""
    ok = report["data_drift_score"] <= 0.2
    print(f"[{'PASS' if ok else 'FAIL'}] drift: PSI={report['data_drift_score']:.4f} <= 0.2")
    return ok


def main() -> int:
    report = load_report()
    results = [test_cost_optimization(report), test_sla(report), test_drift(report)]
    print()
    print_metrics(report)
    print(f"\nИТОГ: {sum(results)}/{len(results)} проверок пройдено")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
