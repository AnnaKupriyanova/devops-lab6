# Данные

## Источник (ЛР-1)

[E-commerce behavior data from multi-category store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store)

Скачайте `2019-Oct.csv` (и при желании `2019-Nov.csv`) и положите в `data/raw/`.
Папка `data/raw/` в `.gitignore` — сырые данные версионируются через DVC (см. `dvc/README.md`).

## Демо-данные без Kaggle

`sample_events.csv` — закоммиченный сэмпл (2000 событий) в схеме датасета:

```
event_time,event_type,product_id,category_id,category_code,brand,price,user_id,user_session
```

Сгенерировать больший сэмпл:

```bash
python scripts/generate_sample_data.py --rows 50000
```
