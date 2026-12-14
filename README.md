# Code Audit: безопасный Flask API

Учебный проект по итогам урока «AI для кода». Исходные примеры с SQL-инъекциями, небезопасным хранением паролей, гонками потоков и неверными HTTP-статусами переработаны в модульный Flask-сервис.

Подробный список проблем и исправлений: [AUDIT.md](AUDIT.md).

## Стек

- Python 3.12;
- Flask 3.1;
- SQLite;
- Gunicorn;
- pytest;
- Docker;
- OpenAPI 3.1;
- GitHub Actions.

## Структура проекта

```text
app/
  __init__.py       # фабрика приложения и обработчики ошибок
  db.py             # жизненный цикл SQLite и схема БД
  routes.py         # HTTP-маршруты и потокобезопасный реестр
  security.py       # PBKDF2-хеширование и проверка паролей
tests/test_api.py  # автоматические тесты
wsgi.py            # точка входа
openapi.yaml       # спецификация OpenAPI 3.1
test_endpoints.py  # smoke-тест запущенного сервиса
pyproject.toml     # метаданные, зависимости и настройки pytest
Dockerfile
.github/workflows/docker-image.yml  # тесты и автосборка образа
```

## Локальный запуск

Требуется Python 3.12 или новее.

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python wsgi.py
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python wsgi.py
```

Сервис доступен по адресу `http://127.0.0.1:8080`. Проверка:

```bash
curl http://127.0.0.1:8080/health
```

Ожидаемый ответ:

```json
{"status":"ok"}
```

### Переменные окружения

| Переменная | Значение по умолчанию | Назначение |
|---|---|---|
| `PORT` | `8080` | Порт локального сервера |
| `DATABASE_PATH` | `instance/users.db` | Путь к SQLite-базе |
| `PASSWORDS_PATH` | `instance/passwords.txt` | Путь для демонстрационного хранилища хешей |
| `FLASK_DEBUG` | `0` | `1` включает debug-режим только для разработки |

## API

| Метод | Маршрут | Успешный статус | Описание |
|---|---|---:|---|
| `GET` | `/health` | 200 | Проверка сервиса и БД |
| `POST` | `/adduser` | 201 | Создание пользователя |
| `GET` | `/user/<id>` | 200 | Получение пользователя |
| `POST` | `/activate/<id>` | 200 | Добавление в активные |
| `GET` | `/activate/<id>` | 200 | Совместимость с примером урока |
| `GET` | `/slow` | 202 | Запуск фоновой задачи |
| `GET` | `/wrong` | 500 | Демонстрация обработанной ошибки |

Создание пользователя:

```bash
curl -X POST http://127.0.0.1:8080/adduser \
  -H "Content-Type: application/json" \
  -d '{"name":"Alice","tags":["student"]}'
```

Ответ `201 Created`:

```json
{"id":1,"name":"Alice","status":"ok","tags":["student","new"]}
```

Получение пользователя:

```bash
curl http://127.0.0.1:8080/user/1
```

`GET /activate/<id>` сохранён для соответствия уроку, но в новом коде следует использовать `POST`, поскольку операция изменяет состояние. Маршрут `/wrong` намеренно возвращает безопасно обработанную ошибку 500.

## Тесты

Автоматические тесты не требуют запущенного сервера:

```bash
pytest -q
```

Smoke-тест всех маршрутов выполняется в отдельном терминале при запущенном сервисе:

```bash
python test_endpoints.py
```

Для другого адреса задайте `BASE_URL`, например `http://localhost:8080`.

## Docker

Сборка образа:

```bash
docker build -t code-audit .
```

Запуск контейнера с сохранением базы в именованном томе:

```bash
docker run --rm --name code-audit -p 8080:8080 \
  -v code-audit-data:/data code-audit
```

Проверка в другом терминале:

```bash
python test_endpoints.py
```

Остановка:

```bash
docker stop code-audit
```

Внутри контейнера приложение запускается через Gunicorn от непривилегированного пользователя. `HEALTHCHECK` использует `/health`.

## CI/CD

Workflow [`.github/workflows/docker-image.yml`](.github/workflows/docker-image.yml) запускается при отправке изменений в `main`, для pull request и вручную через `workflow_dispatch`. Он устанавливает зависимости из `pyproject.toml`, запускает pytest и собирает Docker-образ `code-audit:ci` с кешированием слоёв. Публикация в registry не выполняется, поэтому секреты Docker Hub или GHCR не требуются.

## Результаты проверки

- `pytest -q`: **16 passed**;
- локальный запуск через `python wsgi.py`: smoke-тест всех маршрутов пройден;
- Docker: образ `code-audit:latest` успешно собран;
- контейнер `code-audit`: статус `healthy`, smoke-тест всех маршрутов пройден;
- процесс в контейнере запущен от непривилегированного пользователя `app` (`uid=999`).

## OpenAPI

Полная спецификация находится в [`openapi.yaml`](openapi.yaml). Её можно импортировать в Swagger UI, Postman или Insomnia.

## Ограничения учебного сервиса

В проекте нет регистрации, аутентификации и авторизации HTTP API. Для реального продакшена также потребуются управление секретами, миграции БД, централизованные логи, HTTPS и ограничение частоты запросов.
