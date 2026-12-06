# Лабораторная работа №6. DevOps для Big Data - развертка, мониторинг и управление ресурсами

## Вариант

| Параметр | Значение |
|---|---|
| Датасет (из ЛР-1) | [E-commerce behavior data from multi-category store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store) |
| Последняя цифра зачётной книжки | **5** |
| Бизнес-сценарий | **Рекомендательная система** (персонализированные рекомендации в реальном времени) |
| SLA | 99.5 % доступности, latency < 100 мс для инференса |
| Уникальное требование (цифра 5) | **Снизить затраты на хранение на 50 % через tiering** |

## Результаты реального прогона

### Хранение (уникальное требование варианта 5)

| Метрика | Значение | Как измерено |
|---|---|---|
| Сжатие CSV → Parquet (snappy) | 19.6 MB → 8.1 MB, ratio **0.416** | `scripts/run_benchmark.py`, реальная конвертация сэмпла |
| Baseline: 12 мес × 7.32 GB CSV на gp3 SSD ($0.08/GB-мес) | **$84.33/год** | `app/cost/cost_model.py` |
| Optimized: Parquet + tiering (2 мес hot → 2 мес S3 → 8 мес Glacier) | **$8.70/год** | то же |
| Экономия **только за счёт tiering** | **75.21 %** (требуется ≥ 50 %) | функция `tiering_only_savings()` |
| Экономия tiering + сжатие | 89.68 % | — |

Размеры сырых CSV датасета — факты со страницы Kaggle: `2019-Oct.csv` = 5.67 GB,
`2019-Nov.csv` = 8.97 GB → среднее 7.32 GB/мес.

### Производительность и SLA

| Метрика | Номинал (50 rps) | Пик 2x (100 rps) | SLA |
|---|---|---|---|
| Запросов / успешных | 1463 / 1463 | 2847 / 2847 | — |
| Доступность | **100 %** | **100 %** | ≥ 99.5 % ✅ |
| p50 latency | 21.7 мс | 21.9 мс | — |
| **p95 latency** | **44.9 мс** | **45.9 мс** | < 100 мс ✅ |
| p99 latency | 54.2 мс | 56.6 мс | — |

Замер: `scripts/load_test.py` против поднятого model-server (окно 30 с).

### ETL и данные

| Метрика | Значение |
|---|---|
| ETL 200 000 событий локально (pandas) | **1.31 с** |
| ETL тех же данных **в Docker** (Spark standalone, master+worker) | **9.7 с**, exit 0, 500 popular items → Redis |
| Ответ `/recommend` из контейнерного model-server | `{"source":"personal","latency_ms":0.46}` |
| Prometheus targets | `model-server: up` |
| Data drift (PSI по цене между половинами потока) | **0.0001** (порог алерта 0.2) |

Стек проверен сквозным прогоном: `docker compose up --build` → Spark ETL →
фичи в Redis → рекомендации из model-server → метрики в Prometheus/Grafana.

## Архитектура

```
load_generator ──► Kafka ──► Spark (ETL/фичи) ──► Redis (Feature Store)
                                                    │
                                             Model Server (FastAPI)
                                                    │
Prometheus ◄── метрики (инфра / приложение / данные) ┘
     │
  Grafana (3 дашборда) + алерты
```

Хранение данных по тирам: свежий месяц — Parquet на SSD (горячий слой Feature Store),
2–3 месяца — S3 Standard, старше — S3 Glacier. Политика — `TIERING_POLICY`
в `app/cost/cost_model.py`, реализация жизненного цикла — S3 Lifecycle rules
(см. `kubernetes/manifests/` и вывод ниже).

## Запуск

### Docker (весь стек одной командой)

```bash
docker compose up --build   # поднять весь стек
docker compose down         # остановить
```

| Сервис | URL |
|---|---|
| Grafana (admin/admin) | http://localhost:13000 |
| Prometheus | http://localhost:19090 |
| Spark Master UI | http://localhost:18080 |
| Model Server (docs) | http://localhost:18000/docs |

## Структура репозитория

```
devops-lab6/
├── README.md
├── docker-compose.yml          # весь стек одной командой
├── docker/                     # multi-stage Dockerfile (Spark, model-server)
├── app/                        # ETL, model server, drift-мониторинг, cost-модель
├── kubernetes/                 # Operators, манифесты, YARN, KEDA, GPU-профиль
├── monitoring/                 # Prometheus + алерты + 3 дашборда Grafana
├── cicd/.github/workflows/     # Data CI/CD + canary-деплой с откатом
├── load_generator/             # генератор потока событий в Kafka
├── scripts/                    # бенчмарк, нагрузочные тесты, smoke
├── tests/                      # автоматические проверки (cost, SLA, drift)
├── dvc/                        # Data Version Control
├── data/                       # сэмпл 200k событий + инструкция по Kaggle
└── results/                    # cost_report.json, latency_report*.json (реальные замеры)
```