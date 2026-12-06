"""Нагрузочное тестирование model-server (Часть 6.2).

Замеряет РЕАЛЬНЫЕ latency (p50/p95/p99) и доступность за окно теста.
Запуск: python scripts/load_test.py --url http://localhost:8000 --seconds 30 --rps 50
Результат: results/latency_report.json
"""
import argparse
import concurrent.futures as cf
import json
import random
import time

import numpy as np
import requests


def one_request(url: str, timeout: float = 2.0):
    t0 = time.perf_counter()
    try:
        r = requests.get(f"{url}/recommend",
                         params={"user_id": random.randint(1, 50000), "k": 10},
                         timeout=timeout)
        dt = (time.perf_counter() - t0) * 1000
        return dt, r.status_code == 200
    except requests.RequestException:
        return (time.perf_counter() - t0) * 1000, False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--rps", type=float, default=50, help="нормальная нагрузка; пиковая = 2x")
    p.add_argument("--out", default="results/latency_report.json")
    args = p.parse_args()

    lat, ok, total = [], 0, 0
    deadline = time.time() + args.seconds
    with cf.ThreadPoolExecutor(max_workers=int(args.rps) + 5) as pool:
        futures = set()
        while time.time() < deadline:
            t0 = time.time()
            futures.add(pool.submit(one_request, args.url))
            done = {f for f in futures if f.done()}
            for f in done:
                d, success = f.result()
                lat.append(d)
                ok += success
                total += 1
                futures.discard(f)
            time.sleep(max(0.0, 1.0 / args.rps - (time.time() - t0)))
        for f in cf.as_completed(futures):
            d, success = f.result()
            lat.append(d)
            ok += success
            total += 1

    arr = np.array(lat)
    report = {
        "requests_total": total,
        "requests_ok": ok,
        "availability": round(ok / total, 4) if total else 0.0,
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "p99_ms": round(float(np.percentile(arr, 99)), 2),
        "mean_ms": round(float(arr.mean()), 2),
        "rps_target": args.rps,
        "window_sec": args.seconds,
    }
    with open(args.out, "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
