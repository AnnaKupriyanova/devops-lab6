"""Delta Lake: версионирование таблиц фичей (Часть 4.3 задания).

Запуск: spark-submit --packages io.delta:delta-core_2.12:2.3.0 app/etl/delta_tables.py
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder.appName("delta-versioning")
    .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
    .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
    .getOrCreate()
)

# Создание таблицы с версионированием
spark.sql("CREATE DATABASE IF NOT EXISTS features")
spark.sql("""
    CREATE TABLE IF NOT EXISTS features.user_history (
        user_id STRING, recent_products ARRAY<STRING>, events BIGINT
    ) USING DELTA LOCATION '/data/delta/user_history'
""")

# Запись новой порции (INSERT -> новая версия таблицы)
new_batch = spark.read.option("header", True).csv("data/sample_events.csv") \
    .filter(F.col("event_type") == "purchase") \
    .groupBy("user_id") \
    .agg(F.collect_list("product_id").alias("recent_products"), F.count("*").alias("events"))
new_batch.write.format("delta").mode("append").save("/data/delta/user_history")

# Time travel: читаем предыдущую версию (например, для отката фичей)
v0 = spark.sql("SELECT * FROM features.user_history VERSION AS OF 0")
print("version 0 rows:", v0.count())
# SELECT * FROM features.user_history TIMESTAMP AS OF '2026-01-01 00:00:00'

spark.stop()
