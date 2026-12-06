"""Cost-модель (Часть 3 задания). Вариант 5:
«Снизить затраты на хранение на 50% через tiering».

Две модели:
1. storage_tiering — ОСНОВНАЯ для варианта 5: горячие/тёплые/холодные тиры.
2. job_cost — стоимость compute-запуска (вспомогательная, cost per job).

Коэффициент сжатия CSV -> Parquet (snappy) НЕ зашит константой:
его измеряет scripts/run_benchmark.py на реальных данных и передаёт сюда.
"""

# ── Цены хранилищ ($/GB-month), AWS us-east-1 ────────────────────────
STORAGE_PRICE = {
    "hot": 0.08,     # gp3 SSD — активные данные для Feature Store
    "warm": 0.023,   # S3 Standard — данные за последние месяцы
    "cold": 0.004,   # S3 Glacier — архив
}

# Политика tiering: сколько месяцев данные проводят в каждом тире (за год жизни)
TIERING_POLICY = {"hot": 2, "warm": 2, "cold": 8}   # сумма = 12 месяцев


def storage_cost_yearly(gb: float, months_in_tier: dict[str, int],
                        prices: dict[str, float] = STORAGE_PRICE) -> float:
    """Стоимость хранения `gb` гигабайт данных в течение года по тирам."""
    return gb * sum(months_in_tier[t] * prices[t] for t in months_in_tier)


def baseline_storage_cost(csv_gb_per_month: float, months: int = 12) -> float:
    """Baseline: весь годовой объём сырых CSV лежит на горячем SSD весь год."""
    total_gb = csv_gb_per_month * months
    return total_gb * STORAGE_PRICE["hot"] * 12


def optimized_storage_cost(csv_gb_per_month: float, compression_ratio: float,
                           months: int = 12) -> float:
    """Optimized: CSV -> Parquet (snappy) + tiering hot/warm/cold.

    compression_ratio — реально измеренный (parquet_bytes / csv_bytes).
    """
    parquet_gb_per_month = csv_gb_per_month * compression_ratio
    # каждый месяц данных живёт по политике: 2 мес hot, 2 мес warm, 8 мес cold
    per_data_month = storage_cost_yearly(parquet_gb_per_month, TIERING_POLICY)
    return per_data_month * months


def tiering_only_savings(months: int = 12) -> float:
    """Экономия ТОЛЬКО за счёт tiering (без сжатия) — то, что просит вариант 5."""
    base = storage_cost_yearly(1.0, {"hot": 12, "warm": 0, "cold": 0})
    opt = storage_cost_yearly(1.0, TIERING_POLICY)
    return (base - opt) / base * 100


def savings_pct(baseline: float, optimized: float) -> float:
    return (baseline - optimized) / baseline * 100


# ── Compute cost-модель (вспомогательная, cost per job) ─────────────
PRICE_ONDEMAND = {"c5.2xlarge": 0.384, "c5.4xlarge": 0.768, "r5.4xlarge": 1.152}
SPOT_DISCOUNT = 0.70
DRIVER_HOURS_OVERHEAD = 0.05


def job_cost(duration_hours: float, num_executors: int, instance: str,
             spot_share: float = 0.0) -> float:
    on_demand = num_executors * (1 - spot_share)
    spot = num_executors * spot_share
    executor_cost = duration_hours * PRICE_ONDEMAND[instance] * (
        on_demand + spot * (1 - SPOT_DISCOUNT))
    driver_cost = PRICE_ONDEMAND["c5.2xlarge"] * (duration_hours + DRIVER_HOURS_OVERHEAD)
    return executor_cost + driver_cost


def cost_optimization_factor(baseline: float, optimized: float) -> float:
    return baseline / optimized


def gpu_cost_model(gpu_hour_cost: float, query_seconds: float, init_seconds: float = 2.5) -> dict:
    """Cost-модель GPU-профиля (Часть 3.7): окупаемость от ~30 с на запрос."""
    utilization = query_seconds / (query_seconds + init_seconds)
    cost = gpu_hour_cost * (query_seconds + init_seconds) / 3600
    return {
        "cost_usd": round(cost, 4),
        "utilization": round(utilization, 3),
        "break_even": query_seconds >= 30,
    }


if __name__ == "__main__":
    csv_gb = 7.3        # средний объём CSV в месяц (2019-Oct: 5.7 ГБ, 2019-Nov: 9 ГБ)
    ratio = 0.25        # пример; реальное значение измеряет run_benchmark.py
    b = baseline_storage_cost(csv_gb)
    o = optimized_storage_cost(csv_gb, ratio)
    print(f"tiering-only savings: {tiering_only_savings():.2f}%")
    print(f"baseline=${b:.2f}/год optimized=${o:.2f}/год total savings={savings_pct(b, o):.2f}%")
