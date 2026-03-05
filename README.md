# Нагрузочное тестирование — Locust

## Структура проекта

```
.
├── Dockerfile
├── docker-compose.yaml
├── locustfile.py
├── requirements.txt
├── .env                        # создаётся вручную, не коммитить
│
├── load_tests/
│   ├── data/
│   │   ├── users.json          # пул пользователей
│   │   └── created_wp.json     # созданные WP (генерируется в ходе теста)
│   ├── shapes/
│   │   └── stages.py           # профиль нагрузки (users, spawn_rate, duration)
│   └── users/
│       ├── base_auth_user.py
│       └── created_wp.py
│
├── perfomance/
│   ├── config.py               # SLA-правила, BASE_HOST
│   ├── error_collector.py
│   ├── report_builder.py
│   └── sla_validator.py
│
└── reports/                    # генерируется автоматически после теста
```

---

## Установка

### 1. Клонировать репозиторий

```bash
cd your-repo
git clone https://github.com/nikismol/locust_test_cicd.git
```

### 2. Создать и активировать виртуальное окружение

```bash
python3 -m venv env
```

macOS / Linux:
```bash
source env/bin/activate
```

Windows:
```bash
env\Scripts\activate
```

### 3. Установить зависимости

```bash
pip install -r requirements.txt
```

### 4. Создать `.env` файл

```bash
cp .env.example .env
```

Открыть `.env` и заполнить:

```env
BASE_HOST=https://your-app.example.com
AUTH_USERNAME=loadtest_user
AUTH_PASSWORD=secret
```

### 5. Собрать Docker-образ

```bash
docker build -t locust-load-tests:latest .
```


---

## Режимы запуска

### Интерактивный режим (Web UI)

Поднимает master + 2 воркера. Тест запускается вручную через браузер.

```bash
docker compose up -d
```

Открыть: [http://localhost:8089](http://localhost:8089)

В UI указать количество пользователей и spawn rate, хост подтянется из `.env` автоматически. Остановить:

```bash
docker compose down
```

---

### Headless-режим (без UI)

Тест запускается, прогоняется и завершается сам. Подходит для запуска по расписанию или вручную без браузера.

```bash
docker compose --profile headless up locust-headless
```

Параметры нагрузки (количество пользователей, скорость, длительность) задаются в `load_tests/shapes/stages.py` через `StagesShape` — именно там их и нужно менять.

Код выхода:
- `0` — все SLA выполнены
- `1` — есть нарушения SLA

---

## CI/CD

Для автоматизации используй **headless-режим** — он единственный завершается сам и возвращает код выхода.

| | Интерактивный | Headless |
|---|---|---|
| Завершается сам | ❌ | ✅ |
| Код выхода по SLA | ❌ | ✅ |
| Подходит для CI/CD | ❌ | ✅ |

Команда для пайплайна:

```bash
docker compose --profile headless up locust-headless --exit-code-from locust-headless
```

Флаг `--exit-code-from` пробрасывает код выхода контейнера — если SLA нарушены, шаг упадёт и билд не пройдёт. Параметры нагрузки меняй в `stages.py`, через env передавай только хост и креды:

```bash
BASE_HOST=https://staging.example.com \
  docker compose --profile headless up locust-headless --exit-code-from locust-headless
```

---

## Отчёты

После завершения теста отчёты появляются в `./reports/`:

```
reports/
├── CreatedWP_20260305_020000_report.md    # детальный отчёт по сценарию
└── SUMMARY_20260305_020000_report.md      # сводный отчёт
```

Папка монтируется из контейнера на хост — файлы доступны сразу после остановки.

---

## SLA

Пороги настраиваются в `perfomance/config.py`:

```python
SCENARIO_RULES = {
    "CreatedWP": {
        "p95_ms": 4000,      # P95 не более 4 секунд
        "avg_ms": 3000,      # среднее не более 3 секунд
        "fail_ratio": 0.02,  # не более 2% ошибок
    },
}

GLOBAL_RULES = {
    "max_fail_ratio": 0.02,
    "max_p95_ms": 7000,
}
```

---

## Добавить новый сценарий

1. Создать класс пользователя в `load_tests/users/your_scenario.py`
2. Добавить импорт в `locustfile.py`
3. Добавить сценарий в `load_tests/shapes/stages.py`
4. Добавить SLA-правила в `perfomance/config.py`

---