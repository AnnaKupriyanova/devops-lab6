"""pytest: проверка уникального требования по cost optimization (вариант 5)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from metrics import REQUIRED_COST_SAVINGS, load_report  # noqa: E402
from app.cost.cost_model import (  # noqa: E402
    baseline_storage_cost, optimized_storage_cost, savings_pct,
    tiering_only_savings, cost_optimization_factor, gpu_cost_model,
)


def test_cost_optimization():
    """Вариант 5: снизить затраты на хранение на 50% через tiering."""
    report = load_report()
    savings = report["storage"]["tiering_only_savings_pct"]
    assert savings >= REQUIRED_COST_SAVINGS, \
        f"Экономия на хранении {savings:.2f}% < {REQUIRED_COST_SAVINGS}%"


def test_tiering_model_consistency():
    """Tiering-модель самосогласована: optimized дешевле baseline."""
    csv_gb, ratio = 7.32, 0.25
    b = baseline_storage_cost(csv_gb)
    o = optimized_storage_cost(csv_gb, ratio)
    assert o < b
    assert tiering_only_savings() >= REQUIRED_COST_SAVINGS
    assert cost_optimization_factor(b, o) > 2.0


def test_compression_was_measured():
    """Коэффициент сжатия — реально измеренный, в разумных пределах."""
    report = load_report()
    ratio = report["measured"]["compression"]["compression_ratio"]
    assert 0.05 < ratio < 1.0, f"подозрительный compression_ratio={ratio}"


def test_gpu_cost_model():
    """GPU-профиль: окупаемость от ~30 с, флаг break_even корректен."""
    assert gpu_cost_model(0.0, 45)["break_even"] is True
    assert gpu_cost_model(0.0, 10)["break_even"] is False
    assert 0.9 < gpu_cost_model(0.0, 45)["utilization"] < 1.0
