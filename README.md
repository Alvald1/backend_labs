# Лабораторные по backend-разработке

- [Лабораторная 1 — HTTP-сервер на сокетах](lab1/README.md).
- [Лабораторная 2 — контракт API, схемы и валидация](lab2/README.md).
- [Лабораторная 3 — слои, зависимости и PostgreSQL](lab3/README.md).
- [Лабораторная 4 — транзакции, гонки и миграции](docs/lab-04-report.md).

## Лабораторная 4

Команды выполняются из корня ветки `lab-04`. Для этой работы Compose создаёт отдельный том PostgreSQL и использует порт 5434.

### Миграции

```bash
CATALOG_PORT=5434 docker compose -p backend-lab04 up -d --wait
uv sync --locked
uv run alembic upgrade head
uv run alembic check
```

### Запуск и проверка

```bash
uv run uvicorn app.main:app
```

Swagger доступен по адресу <http://127.0.0.1:8000/docs>. Для проверки уникальности при работающем API выполните во втором терминале:

```bash
uv run python -m scripts.check_unique
```

Скрипт создаёт отдельную категорию для десяти одинаковых запросов и удаляет свои данные после проверки.
