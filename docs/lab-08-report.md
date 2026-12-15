# Лабораторная 8. Ошибки, журнал, тесты и метрики

Работа продолжает ветку `lab-07`. В основу легли обработчики ошибок, `ContextVar`, тестовая БД и подмены из лекции № 12 и ветки `lec-12-real` учебного сервиса.

## Ошибки и журнал

Сценарии выбрасывают обычные Python-исключения с кодами, например `duplicate_product` и `stock_limit_exceeded`. Обработчик выбирает HTTP-статус, а функция `error_response` собирает тело. При валидации в ответе есть поле и правило, при ошибке 500 — общее сообщение. Заголовки `Allow`, `WWW-Authenticate` и `Retry-After` сохранены.

Проверка работающего контейнера:

```http
GET /unknown-path
X-Request-ID: catalog-check-08

HTTP/1.1 404 Not Found
X-Request-ID: catalog-check-08

{"error":{"code":"route_not_found","message":"Not Found","request_id":"catalog-check-08"}}
```

Сервис принимает ID из латинских букв, цифр и дефисов длиной 8–64 символа. Для отсутствующего или некорректного ID генерируется UUID. Конфигурация журнала применяется при старте приложения. В каждой JSON-строке есть время, уровень, модуль, событие и ID запроса. Для журнала доступа берётся шаблон маршрута. Строка запроса, email, заголовок авторизации и тело запроса туда не записываются.

При регистрации с почтой записи API и воркера связались одним ID. Выборка полей из реального журнала:

| Модуль | Событие | request_id | Результат |
|---|---|---|---|
| `uvicorn.access` | `http_request` | `worker-check-66142fc4` | POST /api/v1/auth/register, 201 |
| `app.tasks.logging` | `task_started` | `worker-check-66142fc4` | catalog.welcome |
| `app.tasks.logging` | `task_finished` | `worker-check-66142fc4` | SUCCESS |

## Тесты на отдельной БД

Каждый прогон создаёт новую БД со случайным суффиксом и применяет Alembic. Каждый тест работает внутри внешней транзакции. В конце теста выполняется откат. Запросы идут через `httpx.AsyncClient` и `ASGITransport`. Внутри тестов Redis заменён на FakeRedis, публикация в Celery — на локальную функцию.

| Команда и состояние стенда | Итоговая строка вывода |
|---|---|
| `uv run pytest -v`, все сервисы запущены | `45 passed in 5.88s` |
| `docker compose stop redis rabbitmq`, затем `uv run pytest -v` | `45 passed in 6.69s` |
| `uv run pytest --cov=app --cov-report=term-missing` | `TOTAL 1472 329 78%`, `45 passed in 6.48s` |

Проверены весь цикл товара, граница допустимого остатка, цены, длины и формат UUID. Тесты сверяют HTTP-ответы с состоянием БД, включая неизменность объекта после отказа в доступе. Проверены чужие товары, отзывы, выгрузки и права доступа, действия администратора, блокировка входа, неверные и просроченные токены, отключённая учётная запись и запрет серверных полей при регистрации. В `tests/test_regressions.py` закреплены три исправления из № 6: доступ к чужому товару, смена роли и состав ответа регистрации.

Вне покрытия остались, в частности, реальный SMTP и часть доставки Celery, обработка недоступного Redis, альтернативное хранилище в памяти и часть веток refresh-токена. Тестам API нужна изоляция от внешних процессов. Доставку и поведение при отключении зависимостей проверяли на живом стенде в № 7. Полная матрица ротации refresh-токенов в набор не входит.

<details>
<summary>Вывод pytest -v при запущенных сервисах</summary>

```text
tests/test_access.py::test_private_review[GET] PASSED                    [  2%]
tests/test_access.py::test_private_review[PUT] PASSED                    [  4%]
tests/test_access.py::test_private_review[PATCH] PASSED                  [  6%]
tests/test_access.py::test_private_review[DELETE] PASSED                 [  8%]
tests/test_access.py::test_grants_require_owner[PUT] PASSED              [ 11%]
tests/test_access.py::test_grants_require_owner[DELETE] PASSED           [ 13%]
tests/test_access.py::test_private_export[] PASSED                       [ 15%]
tests/test_access.py::test_private_export[/file] PASSED                  [ 17%]
tests/test_access.py::test_category_changes_require_admin[PUT] PASSED    [ 20%]
tests/test_access.py::test_category_changes_require_admin[PATCH] PASSED  [ 22%]
tests/test_access.py::test_category_changes_require_admin[DELETE] PASSED [ 24%]
tests/test_access.py::test_admin_permissions PASSED                      [ 26%]
tests/test_auth.py::test_server_owned_fields[role-admin] PASSED          [ 28%]
tests/test_auth.py::test_server_owned_fields[is_active-False] PASSED     [ 31%]
tests/test_auth.py::test_token_rejected[missing] PASSED                  [ 33%]
tests/test_auth.py::test_token_rejected[expired] PASSED                  [ 35%]
tests/test_auth.py::test_token_rejected[other_key] PASSED                [ 37%]
tests/test_auth.py::test_token_rejected[disabled] PASSED                 [ 40%]
tests/test_auth.py::test_login_lockout PASSED                            [ 42%]
tests/test_errors.py::test_framework_errors[GET-/unknown-404-route_not_found] PASSED [ 44%]
tests/test_errors.py::test_framework_errors[POST-/health-405-method_not_allowed] PASSED [ 46%]
tests/test_errors.py::test_validation_without_values PASSED              [ 48%]
tests/test_errors.py::test_generic_500 PASSED                            [ 51%]
tests/test_errors.py::test_sentry_event_excludes_personal_data PASSED    [ 53%]
tests/test_monitoring.py::test_metric_route_labels PASSED                [ 55%]
tests/test_monitoring.py::test_access_log_discards_request_data PASSED   [ 57%]
tests/test_products.py::test_product_lifecycle PASSED                    [ 60%]
tests/test_products.py::test_stock_boundary[0-201-None] PASSED           [ 62%]
tests/test_products.py::test_stock_boundary[1000-201-None] PASSED        [ 64%]
tests/test_products.py::test_stock_boundary[1001-409-stock_limit_exceeded] PASSED [ 66%]
tests/test_products.py::test_stock_boundary[-1-422-validation_error] PASSED [ 68%]
tests/test_products.py::test_product_fields[fields0-201] PASSED          [ 71%]
tests/test_products.py::test_product_fields[fields1-422] PASSED          [ 73%]
tests/test_products.py::test_product_fields[fields2-422] PASSED          [ 75%]
tests/test_products.py::test_product_fields[fields3-422] PASSED          [ 77%]
tests/test_products.py::test_product_fields[fields4-201] PASSED          [ 80%]
tests/test_products.py::test_product_fields[fields5-422] PASSED          [ 82%]
tests/test_products.py::test_product_fields[fields6-422] PASSED          [ 84%]
tests/test_products.py::test_product_fields[fields7-201] PASSED          [ 86%]
tests/test_products.py::test_product_fields[fields8-422] PASSED          [ 88%]
tests/test_regressions.py::test_private_product[GET] PASSED              [ 91%]
tests/test_regressions.py::test_private_product[PUT] PASSED              [ 93%]
tests/test_regressions.py::test_private_product[DELETE] PASSED           [ 95%]
tests/test_regressions.py::test_role_change_requires_admin PASSED        [ 97%]
tests/test_regressions.py::test_registration_public_fields PASSED        [100%]

============================== 45 passed in 5.88s ==============================
```

</details>

<details>
<summary>Вывод pytest -v при остановленных Redis и RabbitMQ</summary>

```text
tests/test_access.py::test_private_review[GET] PASSED                    [  2%]
tests/test_access.py::test_private_review[PUT] PASSED                    [  4%]
tests/test_access.py::test_private_review[PATCH] PASSED                  [  6%]
tests/test_access.py::test_private_review[DELETE] PASSED                 [  8%]
tests/test_access.py::test_grants_require_owner[PUT] PASSED              [ 11%]
tests/test_access.py::test_grants_require_owner[DELETE] PASSED           [ 13%]
tests/test_access.py::test_private_export[] PASSED                       [ 15%]
tests/test_access.py::test_private_export[/file] PASSED                  [ 17%]
tests/test_access.py::test_category_changes_require_admin[PUT] PASSED    [ 20%]
tests/test_access.py::test_category_changes_require_admin[PATCH] PASSED  [ 22%]
tests/test_access.py::test_category_changes_require_admin[DELETE] PASSED [ 24%]
tests/test_access.py::test_admin_permissions PASSED                      [ 26%]
tests/test_auth.py::test_server_owned_fields[role-admin] PASSED          [ 28%]
tests/test_auth.py::test_server_owned_fields[is_active-False] PASSED     [ 31%]
tests/test_auth.py::test_token_rejected[missing] PASSED                  [ 33%]
tests/test_auth.py::test_token_rejected[expired] PASSED                  [ 35%]
tests/test_auth.py::test_token_rejected[other_key] PASSED                [ 37%]
tests/test_auth.py::test_token_rejected[disabled] PASSED                 [ 40%]
tests/test_auth.py::test_login_lockout PASSED                            [ 42%]
tests/test_errors.py::test_framework_errors[GET-/unknown-404-route_not_found] PASSED [ 44%]
tests/test_errors.py::test_framework_errors[POST-/health-405-method_not_allowed] PASSED [ 46%]
tests/test_errors.py::test_validation_without_values PASSED              [ 48%]
tests/test_errors.py::test_generic_500 PASSED                            [ 51%]
tests/test_errors.py::test_sentry_event_excludes_personal_data PASSED    [ 53%]
tests/test_monitoring.py::test_metric_route_labels PASSED                [ 55%]
tests/test_monitoring.py::test_access_log_discards_request_data PASSED   [ 57%]
tests/test_products.py::test_product_lifecycle PASSED                    [ 60%]
tests/test_products.py::test_stock_boundary[0-201-None] PASSED           [ 62%]
tests/test_products.py::test_stock_boundary[1000-201-None] PASSED        [ 64%]
tests/test_products.py::test_stock_boundary[1001-409-stock_limit_exceeded] PASSED [ 66%]
tests/test_products.py::test_stock_boundary[-1-422-validation_error] PASSED [ 68%]
tests/test_products.py::test_product_fields[fields0-201] PASSED          [ 71%]
tests/test_products.py::test_product_fields[fields1-422] PASSED          [ 73%]
tests/test_products.py::test_product_fields[fields2-422] PASSED          [ 75%]
tests/test_products.py::test_product_fields[fields3-422] PASSED          [ 77%]
tests/test_products.py::test_product_fields[fields4-201] PASSED          [ 80%]
tests/test_products.py::test_product_fields[fields5-422] PASSED          [ 82%]
tests/test_products.py::test_product_fields[fields6-422] PASSED          [ 84%]
tests/test_products.py::test_product_fields[fields7-201] PASSED          [ 86%]
tests/test_products.py::test_product_fields[fields8-422] PASSED          [ 88%]
tests/test_regressions.py::test_private_product[GET] PASSED              [ 91%]
tests/test_regressions.py::test_private_product[PUT] PASSED              [ 93%]
tests/test_regressions.py::test_private_product[DELETE] PASSED           [ 95%]
tests/test_regressions.py::test_role_change_requires_admin PASSED        [ 97%]
tests/test_regressions.py::test_registration_public_fields PASSED        [100%]

============================== 45 passed in 6.69s ==============================
```

</details>

<details>
<summary>Построчное покрытие приложения</summary>

```text
Name                               Stmts   Miss  Cover   Missing
----------------------------------------------------------------
app/__init__.py                        0      0   100%
app/core/__init__.py                   0      0   100%
app/core/config.py                    44      0   100%
app/core/database.py                   9      0   100%
app/core/logging.py                   41     18    56%   37-44, 46-47, 55-72
app/core/monitoring.py                62      2    97%   44, 99
app/core/permissions.py                4      0   100%
app/core/security.py                  32      1    97%   66
app/dependencies/__init__.py           0      0   100%
app/dependencies/auth.py              24      0   100%
app/dependencies/database.py          16      6    62%   22-28
app/dependencies/limits.py            13      0   100%
app/dependencies/repositories.py      27      3    89%   32, 38, 44
app/dependencies/services.py          22      0   100%
app/exceptions/__init__.py             0      0   100%
app/exceptions/domain.py              40      0   100%
app/exceptions/handlers.py            39      5    87%   87-94
app/main.py                           46     11    76%   30-40, 84
app/models/__init__.py                 7      0   100%
app/models/category.py                13      0   100%
app/models/export.py                  14      0   100%
app/models/product.py                 32      0   100%
app/models/product_event.py            9      0   100%
app/models/review.py                  15      0   100%
app/models/user.py                    23      0   100%
app/repositories/__init__.py           0      0   100%
app/repositories/categories.py         4      0   100%
app/repositories/memory.py            64     31    52%   11, 14, 17, 20, 23, 31, 34, 37, 40, 43, 46, 56-62, 65, 68, 71, 74, 77, 80, 83-88, 91
app/repositories/products.py           4      0   100%
app/repositories/reviews.py            4      0   100%
app/repositories/sqlalchemy.py        71     15    79%   16-19, 32-33, 50, 57, 71, 83, 87, 92, 102, 113, 123, 126-127
app/repositories/users.py             42      9    79%   53, 63, 66, 69-72, 75, 78
app/routers/__init__.py                0      0   100%
app/routers/v1/__init__.py             0      0   100%
app/routers/v1/auth.py                42     12    71%   30, 32, 49-50, 60-65, 75-77
app/routers/v1/categories.py          34      7    79%   28, 43-44, 56, 71, 86, 100
app/routers/v1/exports.py             50     13    74%   31, 39, 44-45, 56-58, 66-68, 74-76
app/routers/v1/products.py            39      8    79%   49, 72-73, 85, 101, 114, 131, 144
app/routers/v1/reviews.py             35      7    80%   29, 48-49, 61, 76, 92, 106
app/schemas/__init__.py                0      0   100%
app/schemas/auth.py                   32      1    97%   11
app/schemas/category.py               30      2    93%   17, 36
app/schemas/error.py                  12      0   100%
app/schemas/product.py                52      0   100%
app/schemas/review.py                 21      0   100%
app/services/__init__.py               0      0   100%
app/services/redis.py                 63     20    68%   19-20, 35-41, 44-47, 52-53, 73-75, 82-83
app/tasks/__init__.py                  0      0   100%
app/tasks/jobs.py                     65     37    43%   34, 38-64, 69, 73-95, 99-100, 111, 115-118
app/tasks/logging.py                  26     10    62%   14-15, 20-21, 26-28, 33, 38-39
app/tasks/queue.py                    17      6    65%   35-40
app/use_cases/__init__.py              0      0   100%
app/use_cases/auth.py                 60     24    60%   33-34, 41-44, 54, 60-70, 73-78, 82, 88-91
app/use_cases/categories.py           62     27    56%   27-32, 40-42, 52-53, 57-62, 67-71, 75-79
app/use_cases/products.py             69     36    48%   38-43, 45, 51-59, 65-67, 71, 77-86, 90-97, 101-106, 110
app/use_cases/reviews.py              42     18    57%   22-26, 30-32, 36-40, 44-49, 53
----------------------------------------------------------------
TOTAL                               1472    329    78%
============================== 45 passed in 6.48s ==============================
```

</details>

## Sentry

Пустой `SENTRY_DSN` выключает отправку. При заданном DSN SDK получает окружение, версию и тег `request_id`. Отключён сбор локальных переменных. `EventScrubber` расширен полями каталога, а `before_send` убирает содержимое запроса, контекст исходного кода и текст исключения, в том числе адрес почты внутри текста.

Проверка SDK прошла с локальным HTTP-приёмником протокола Sentry. Приёмник получил событие с `environment=local`, `release=catalog-lab08`, `request_id=local-sentry-check` и значением исключения `[Filtered]`. Исходного адреса почты в пакете не было. Для появления события в облачной панели нужен DSN проекта.

## Prometheus и запуск

Compose собирает один образ и запускает из него миграции, API, воркер и Beat. PostgreSQL, Redis, RabbitMQ, Mailpit и Prometheus работают в той же сети. Метрики API доступны Prometheus на внутреннем порту 9100, порт не опубликован на хосте. Запрос к `/metrics` на публичном порту API вернул 404.

![Статус UP у API и RabbitMQ](images/lab-08-targets.png)

| Что измеряем | Что увидел Prometheus на стенде |
|---|---|
| Трафик и ошибки | `catalog_requests_total{route="/health",status="200"} = 1` |
| Длительность | У гистограммы `catalog_request_seconds` для `/health` одно наблюдение |
| Запросы в работе | `catalog_requests_in_progress = 0` в момент опроса |
| Пул PostgreSQL | `catalog_db_checked_out = 0`, `catalog_db_pool_size = 5` |
| Очередь RabbitMQ | `rabbitmq_queue_messages = 0` после выполнения задачи |

Метки содержат шаблоны маршрутов, например `/api/v1/products/{product_id}`. Для всех неизвестных путей используется `unmatched`.
