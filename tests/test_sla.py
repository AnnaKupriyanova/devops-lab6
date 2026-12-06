"""pytest: проверка SLA рекомендательной системы."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from metrics import load_report  # noqa: E402


def test_sla():
    """SLA: 99.5% доступности для рекомендательной системы."""
    availability = load_report()["availability"]
    assert availability >= 0.995, f"Доступность {availability:.4f} < 99.5%"


def test_latency():
    """Latency < 100 мс для инференса."""
    p95 = load_report()["p95_latency_ms"]
    assert p95 < 100, f"p95 latency {p95} мс >= 100 мс"


def test_data_drift_below_alert():
    """Drift (PSI) ниже порога критического алерта (0.2)."""
    assert load_report()["data_drift_score"] <= 0.2
