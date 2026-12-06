# syntax=docker/dockerfile:1
# ── Stage 1: сборка Python-зависимостей ──────────────────────────────
FROM python:3.10-slim AS build
WORKDIR /app
COPY docker/spark/requirements-spark.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-spark.txt

# ── Stage 2: финальный образ ─────────────────────────────────────────
FROM eclipse-temurin:11-jre-jammy

# native-библиотеки для сжатия (snappy, zlib, gomp для BLAS)
RUN apt-get update \
 && apt-get install -y --no-install-recommends libsnappy1v5 libgomp1 zlib1g wget ca-certificates python3 python3-distutils \
 && rm -rf /var/lib/apt/lists/* && apt-get clean

# Spark 3.3.0
ENV SPARK_VERSION=3.3.0
RUN wget -q https://archive.apache.org/dist/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz \
 && tar xzf spark-${SPARK_VERSION}-bin-hadoop3.tgz -C /opt/ \
 && ln -s /opt/spark-${SPARK_VERSION}-bin-hadoop3 /opt/spark \
 && rm spark-${SPARK_VERSION}-bin-hadoop3.tgz

# Python-зависимости из stage 1
COPY --from=build /install /usr/local

ENV JAVA_HOME=/opt/java/openjdk \
    SPARK_HOME=/opt/spark \
    PATH=$PATH:/opt/spark/bin \
    # Python-пакеты из stage 1 лежат в site-packages python:3.10-slim
    PYTHONPATH=/usr/local/lib/python3.10/site-packages \
    # JVM учитывает лимиты контейнера (cgroups), иначе OOMKill
    JAVA_OPTS="-XX:+UseContainerSupport -XX:MaxRAMPercentage=75.0" \
    SPARK_LOCAL_DIRS=/tmp/spark-local

COPY app/etl /opt/spark/work-dir/etl
WORKDIR /opt/spark/work-dir

ENTRYPOINT ["/opt/spark/bin/spark-submit"]
CMD ["--master", "local[2]", "etl/ecommerce_etl.py", "--input", "data/sample_events.csv", "--output", "/tmp/features"]
