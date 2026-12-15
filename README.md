# Лабораторные по backend-разработке

- [Лабораторная 1 — HTTP-сервер на сокетах](lab1/README.md).
- [Лабораторная 2 — контракт API, схемы и валидация](lab2/README.md).
- [Лабораторная 3 — слои, зависимости и PostgreSQL](lab3/README.md).
- [Лабораторная 4 — транзакции, гонки и миграции](docs/lab-04-report.md).
- [Лабораторная 5 — аутентификация и контроль доступа](docs/lab-05-report.md).

## Запуск лабораторной 5

Из корня ветки `lab-05` запустите PostgreSQL и задайте ключ подписи. При повторном запуске используйте тот же ключ. Для новой базы Compose использует отдельный том и порт 5435.

```bash
CATALOG_PORT=5435 docker compose -p backend-lab05 up -d --wait
export DATABASE_URL=postgresql+asyncpg://catalog:catalog@127.0.0.1:5435/catalog
export JWT_SECRET="$(openssl rand -hex 32)"
uv sync --locked
uv run alembic upgrade head
uv run python -m scripts.create_admin admin
uv run uvicorn app.main:app
```

Скрипт запросит пароль администратора без отображения на экране. В [Swagger UI](http://127.0.0.1:8000/docs) откройте `POST /api/v1/auth/register` для регистрации или нажмите **Authorize**, чтобы войти с существующим логином и паролем.

## Доступ

```mermaid
flowchart LR
    guest["«actor» Гость"]
    user["«actor» Пользователь"]
    admin["«actor» Администратор"]
    subgraph catalog["Каталог товаров"]
        register(["Зарегистрироваться или войти"])
        browse(["Прочитать категории"])
        session(["Обновить токены или выйти"])
        own(["Создавать категории, вести свои товары и отзывы"])
        share(["Выдать или отозвать доступ к товару"])
        shared(["Прочитать или изменить выданный товар"])
        moderate(["Работать с чужими объектами"])
        manage(["Менять роли, править и удалять категории"])
    end
    guest --- register
    guest --- browse
    user --- session
    user --- own
    user --- share
    user --- shared
    admin --- share
    admin --- moderate
    admin --- manage
```

Категории доступны для чтения всем. Добавить категорию может любой вошедший пользователь, изменить или удалить — администратор. У пользователя в списке товаров видны свои товары и товары, которыми с ним поделились. Уровень `read` разрешает чтение, `edit` также разрешает менять товар. Выдавать права и удалять товар могут владелец и администратор. У администратора сохраняются возможности обычного пользователя.

При входе сервис выдаёт access на 60 минут и refresh на 30 дней. Сроки меняются через `ACCESS_TOKEN_TTL_MINUTES` и `REFRESH_TOKEN_TTL_DAYS`. Для обновления отправьте refresh на `POST /api/v1/auth/refresh` и сохраните оба новых токена. Выход через `POST /api/v1/auth/logout` завершает только текущую сессию.

## Лабораторная 7

Кешируем публичный список категорий. Каждый запрос выбирает и сортирует весь справочник, он одинаков для всех покупателей, а меняется при редактировании категорий. Поэтому одного ключа Redis достаточно для всех клиентов. [Отчёт](docs/lab-07-report.md).

Для первого запуска из корня ветки `lab-07` подготовьте окружение и базу:

```bash
uv sync --locked
test -f .env || sed "s/^JWT_SECRET=$/JWT_SECRET=$(openssl rand -hex 32)/" .env.example > .env
docker compose -p catalog-labs up -d --wait
uv run alembic upgrade head
```

Запустите API, воркер и один экземпляр Beat, каждую команду в отдельном терминале:

```bash
uv run uvicorn app.main:app
uv run celery -A app.tasks.queue:celery_app worker -l INFO -c 1
uv run celery -A app.tasks.queue:celery_app beat -l INFO
```

Swagger доступен на `http://127.0.0.1:8000/docs`, Mailpit — на `http://127.0.0.1:8025`, RabbitMQ Management — на `http://127.0.0.1:15672`.

## Лабораторная 8

В ветке `lab-08` Compose запускает API, воркер, Beat и Prometheus. Если процессы № 7 запущены в терминалах, завершите их перед запуском. [Отчёт](docs/lab-08-report.md).

```bash
test -f .env || sed "s/^JWT_SECRET=$/JWT_SECRET=$(openssl rand -hex 32)/" .env.example > .env
docker compose -p catalog-labs up -d --build
```

Статус целей Prometheus доступен на `http://127.0.0.1:9090/targets`. Для запуска тестов достаточно поднять PostgreSQL и установить зависимости для разработки:

```bash
docker compose -p catalog-labs up -d --wait postgres
uv sync --locked --group dev
uv run pytest -v
uv run pytest --cov=app --cov-report=term-missing
```
