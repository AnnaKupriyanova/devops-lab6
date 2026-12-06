"""Smoke-тесты перед production-деплоем (Часть 4.4)."""
import argparse
import sys
import time

import requests


def smoke(endpoint: str, k: int = 10) -> bool:
    ok = True
    # 1. health
    try:
        h = requests.get(f"{endpoint}/health", timeout=5).json()
        assert h["status"] == "ok", h
        print("PASS health")
    except Exception as e:
        print(f"FAIL health: {e}")
        ok = False
    # 2. рекомендации отвечают в SLA (<100 мс серверное время)
    try:
        t0 = time.time()
        r = requests.get(f"{endpoint}/recommend", params={"user_id": 1, "k": k}, timeout=5)
        body = r.json()
        assert r.status_code == 200 and "items" in body
        assert body.get("latency_ms", 1e9) < 100, f"latency {body.get('latency_ms')} ms"
        print(f"PASS /recommend ({(time.time()-t0)*1000:.0f} ms e2e)")
    except Exception as e:
        print(f"FAIL /recommend: {e}")
        ok = False
    return ok


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--endpoint", default="http://localhost:8000")
    args = p.parse_args()
    sys.exit(0 if smoke(args.endpoint) else 1)
