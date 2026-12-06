# Data Version Control (Часть 4.2)

Датасет с Kaggle (несколько ГБ) в Git не кладём — версионируем через DVC.

```bash
# однократно
pip install dvc
dvc init

# скачайте датасет с Kaggle в data/raw/, затем:
dvc add data/raw/2019-Oct.csv

git add .dvc/config .gitignore data/raw/2019-Oct.csv.dvc
git commit -m "Add raw e-commerce data"
git push

# remote-хранилище (пример S3; для локальной демонстрации — папка)
dvc remote add -d myremote s3://mybucket/dvc
# или локально: dvc remote add -d myremote /tmp/dvc-storage
dvc push
```

Восстановление данных на другой машине:

```bash
git clone <repo> && cd devops-lab6
dvc pull   # подтянет data/raw/*.csv по .dvc-файлам
```

Версионирование таблиц фичей — Delta Lake, см. `app/etl/delta_tables.py`
(`VERSION AS OF` / `TIMESTAMP AS OF` для time travel).
