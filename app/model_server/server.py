"""ML Model Server: рекомендации в реальном времени (FastAPI + Redis).

SLA: latency < 100 мс, доступность 99.5 %.
Стратегия: персональные кандидаты из истории пользователя,
fallback — top-N популярных товаров.

Feature Store: Redis (production / docker-compose). Если Redis недоступен
(локальный запуск без Docker), сервер поднимает фичи из FEATURES_FILE
(results/features.json, который пишет scripts/run_benchmark.py).
"""
import json
import os
import random
import time

from fastapi import FastAPI
from prometheus_client import Counter, Histogram, Gauge, make_asgi_app

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
FEATURES_FILE = os.getenv("FEATURES_FILE", "results/features.json")

# ── Feature Store: Redis или локальный fallback ──────────────────────
_store = None
_mode = "redis"
try:
    import redis
    _store = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True,
                         socket_connect_timeout=2, socket_timeout=1)
    _store.ping()
except Exception:
    _mode = "local-fallback"
    _local = {"popular": [], "users": {}}
    if os.path.exists(FEATURES_FILE):
        with open(FEATURES_FILE) as f:
            _local = json.load(f)

    class _LocalStore:
        def ping(self):
            if not _local["popular"]:
                raise ConnectionError("features file is empty")
            return True

        def get(self, key):
            uid = key.rsplit(":", 1)[-1]
            v = _local["users"].get(uid)
            return json.dumps(v) if v else None

        def lrange(self, key, start, end):
            items = _local["popular"]
            end = None if end == -1 else end + 1
            return items[start:end]

    _store = _LocalStore()

app = FastAPI(title="E-commerce Recommender", version="1.0.0")

REQ_LATENCY = Histogram("recommendation_latency_seconds", "Latency of /recommend",
                        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25))
REQ_COUNT = Counter("recommendation_requests_total", "Requests", ["status"])
UPTIME = Gauge("model_server_up", "Model server availability")
START = time.time()
UPTIME.set(1)

app.mount("/metrics", make_asgi_app())


@app.get("/health")
def health():
    try:
        _store.ping()
        return {"status": "ok", "mode": _mode,
                "uptime_sec": round(time.time() - START, 1)}
    except Exception:
        return {"status": "degraded", "mode": _mode,
                "detail": "feature store unreachable"}


@app.get("/recommend")
def recommend(user_id: int, k: int = 10):
    t0 = time.time()
    status = "personal"
    try:
        raw = _store.get(f"rec:user:{user_id}")
        if raw:
            hist = json.loads(raw).get("recent_products", [])
            popular = _store.lrange("rec:popular", 0, 99)
            items = list(dict.fromkeys(
                random.sample(hist, min(len(hist), k)) + list(popular)))[:k]
        else:
            status = "fallback"
            items = _store.lrange("rec:popular", 0, k - 1)
        if not items:
            items = []
    except Exception:
        status = "degraded"
        items = []

    REQ_COUNT.labels(status=status).inc()
    REQ_LATENCY.observe(time.time() - t0)
    return {"user_id": user_id, "items": items, "source": status,
            "latency_ms": round((time.time() - t0) * 1000, 2)}
