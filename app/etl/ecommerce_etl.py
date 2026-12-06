"""ETL-джоба Spark: события e-commerce -> фичи для рекомендательной системы.

Вход: CSV событий (event_time, event_type, product_id, category_code, brand, price, user_id)
Выход: Redis (top-N popular items, история пользователя) + метрики стоимости job.
"""
import argparse
import json
import time

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window


def build_features(spark, input_path: str):
    df = (
        spark.read.option("header", True)
        .csv(input_path)
        .withColumn("price", F.col("price").cast("double"))
        .withColumn("event_time", F.to_timestamp("event_time"))
    )

    # «Дешёвый» код: repartition перед groupBy уменьшает shuffle-трафик
    # (в лекции: 50 ГБ по сети -> 5 ГБ, $1.50 -> $0.15 за запуск)
    purchases = df.filter(F.col("event_type") == "purchase").repartition(64, "product_id")

    # Top-N популярных товаров (fallback-рекомендации)
    popular = (
        purchases.groupBy("product_id")
        .agg(F.count("*").alias("purchases"), F.avg("price").alias("avg_price"))
        .orderBy(F.desc("purchases"))
        .limit(500)
    )

    # История пользователя: последние купленные категории/бренды
    w = Window.partitionBy("user_id").orderBy(F.desc("event_time"))
    user_history = (
        df.filter(F.col("event_type").isin("purchase", "cart"))
        .withColumn("rn", F.row_number().over(w))
        .filter(F.col("rn") <= 20)
        .groupBy("user_id")
        .agg(
            F.collect_list("product_id").alias("recent_products"),
            F.collect_set("category_code").alias("categories"),
            F.count("*").alias("events"),
        )
    )
    return popular, user_history


def write_to_redis(popular, user_history, redis_url: str):
    import redis

    host = redis_url.replace("redis://", "").split(":")[0]
    r = redis.Redis(host=host, port=6379, decode_responses=True)

    top = [str(row["product_id"]) for row in popular.collect()]
    r.delete("rec:popular")
    if top:
        r.rpush("rec:popular", *top)

    pipe = r.pipeline()
    for row in user_history.toLocalIterator():
        key = f"rec:user:{row['user_id']}"
        pipe.set(key, json.dumps({"recent_products": row["recent_products"],
                                  "categories": row["categories"]}), ex=7 * 24 * 3600)
        if len(pipe.command_stack) >= 1000:
            pipe.execute()
    pipe.execute()
    return len(top)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/sample_events.csv")
    parser.add_argument("--redis", default="redis://localhost:6379")
    parser.add_argument("--report", default=None, help="путь для метрик job (JSON)")
    args = parser.parse_args()

    spark = (
        SparkSession.builder.appName("ecommerce-etl")
        .config("spark.memory.fraction", "0.6")
        .config("spark.memory.storageFraction", "0.5")
        .config("spark.sql.shuffle.partitions", "64")
        .getOrCreate()
    )

    start = time.time()
    popular, user_history = build_features(spark, args.input)
    n_popular = write_to_redis(popular, user_history, args.redis)
    duration = time.time() - start

    metrics = {
        "job": "ecommerce-etl",
        "duration_sec": round(duration, 2),
        "popular_items": n_popular,
        "shuffle_partitions": 64,
    }
    print(f"ETL done in {duration:.1f}s, {n_popular} popular items -> Redis")
    if args.report:
        # cost_report.json допишет run_benchmark.py; здесь — сырые метрики job
        with open(args.report.replace(".json", "_job_metrics.json"), "w") as f:
            json.dump(metrics, f, indent=2)
    spark.stop()


if __name__ == "__main__":
    main()
