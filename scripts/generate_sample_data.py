"""Генератор сэмпла событий в схеме Kaggle-датасета e-commerce behavior.

Схема: event_time,event_type,product_id,category_id,category_code,brand,price,user_id,user_session
"""
import argparse
import csv
import random
import uuid
from datetime import datetime, timedelta

EVENT_TYPES = ["view"] * 80 + ["cart"] * 15 + ["purchase"] * 5
CATEGORIES = ["electronics.smartphone", "apparel.shoes", "computers.notebook",
              "appliances.kitchen", "furniture.living_room"]
BRANDS = ["samsung", "apple", "nike", "bosch", "ikea", ""]


def generate(rows: int, out_path: str, seed: int = 42):
    random.seed(seed)
    start = datetime(2019, 10, 1)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["event_time", "event_type", "product_id", "category_id",
                    "category_code", "brand", "price", "user_id", "user_session"])
        for _ in range(rows):
            cat = random.choice(CATEGORIES)
            w.writerow([
                (start + timedelta(seconds=random.randint(0, 30 * 86400))).isoformat(sep=" "),
                random.choice(EVENT_TYPES),
                random.randint(1000001, 1050000),
                random.randint(20000001, 20010000),
                cat,
                random.choice(BRANDS),
                round(random.uniform(5, 2000), 2),
                random.randint(1, 50000),
                uuid.uuid4().hex[:16],
            ])
    print(f"written {rows} rows -> {out_path}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=2000)
    p.add_argument("--out", default="data/sample_events.csv")
    args = p.parse_args()
    generate(args.rows, args.out)
