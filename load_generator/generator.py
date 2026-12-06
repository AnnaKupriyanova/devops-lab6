"""Генератор нагрузки (Часть 6.1): поток событий e-commerce в Kafka
+ периодические запросы к model-server для замера latency.

Режимы нагрузки (для Части 6.2):
  RATE_PER_SEC=50    — нормальная нагрузка
  RATE_PER_SEC=100   — пиковая (2x)
"""
import json
import os
import random
import time
from datetime import datetime

import requests
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
MODEL_SERVER_URL = os.getenv("MODEL_SERVER_URL", "http://localhost:8000")
RATE = float(os.getenv("RATE_PER_SEC", "50"))

EVENT_TYPES = ["view"] * 80 + ["cart"] * 15 + ["purchase"] * 5
CATEGORIES = ["electronics.smartphone", "apparel.shoes", "computers.notebook",
              "appliances.kitchen", "furniture.living_room"]
BRANDS = ["samsung", "apple", "nike", "bosch", "ikea", None]


def make_event():
    return {
        "event_time": datetime.utcnow().isoformat(),
        "event_type": random.choice(EVENT_TYPES),
        "product_id": random.randint(1000001, 1050000),
        "category_code": random.choice(CATEGORIES),
        "brand": random.choice(BRANDS),
        "price": round(random.uniform(5, 2000), 2),
        "user_id": random.randint(1, 50000),
    }


def main():
    producer = None
    for _ in range(30):  # ждём kafka
        try:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BOOTSTRAP,
                value_serializer=lambda v: json.dumps(v).encode(),
            )
            break
        except NoBrokersAvailable:
            time.sleep(2)
    if producer is None:
        raise SystemExit("Kafka недоступна")

    print(f"load generator: {RATE} events/s -> {KAFKA_BOOTSTRAP}")
    sent = 0
    while True:
        t0 = time.time()
        producer.send("ecommerce-events", make_event())
        sent += 1
        # раз в 100 событий дёргаем инференс и логируем latency
        if sent % 100 == 0:
            try:
                resp = requests.get(f"{MODEL_SERVER_URL}/recommend",
                                    params={"user_id": random.randint(1, 50000), "k": 10},
                                    timeout=2)
                print(f"[{sent}] rec latency: {resp.json().get('latency_ms')} ms")
            except requests.RequestException as e:
                print(f"[{sent}] model-server error: {e}")
            producer.flush()
        time.sleep(max(0.0, 1.0 / RATE - (time.time() - t0)))


if __name__ == "__main__":
    main()
