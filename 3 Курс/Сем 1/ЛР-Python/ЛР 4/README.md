# Лабораторная работа № 4. Сервис сокращения ссылок на FastAPI и Redis

## Формулировка задания

Разработать асинхронный сервис, который создаёт короткую ссылку, сохраняет соответствие в Redis и перенаправляет пользователя на исходную страницу. При повторном запросе одного адреса сервис должен вернуть прежний код. Если код занят другим адресом, обе ссылки должны остаться рабочими.

[Задание](https://gist.github.com/nzhukov/d3ad560182a0719f07a89375a212670a) · [Вебинар «Redis python based cluster»](https://www.youtube.com/watch?v=VevV9Mr9oEA)

## Запуск через Docker Compose

Команды выполняются в PowerShell из папки `ЛР 4` при запущенном Docker Desktop.

```powershell
docker compose up --build -d
docker compose ps
```

После запуска открыть [Swagger UI](http://localhost:8080/docs). Для создания ссылки раскрыть `POST /links`, нажать **Try it out**, ввести `{"url":"https://example.org/"}` и нажать **Execute**.

![Три операции сервиса в Swagger UI](screenshots/swagger.jpg)

В [Dockerfile](Dockerfile) использовал Python 3.11 и uv 0.11.3. Команда `uv sync --locked --no-dev` устанавливает зависимости из [uv.lock](uv.lock) без инструментов тестирования. В [compose.yaml](compose.yaml) приложение ждёт успешного ответа на `redis-cli ping`. Снаружи доступен только порт приложения на локальном компьютере.

| Переменная | Локальный запуск | Docker Compose |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` |
| `BASE_URL` | `http://localhost:8080` | `http://localhost:8080` |

`BASE_URL` задаёт адрес, из которого формируется `short_url`. В сети Compose имя `redis` указывает на контейнер с базой данных.

## Устройство программы

| Файл | Назначение |
|---|---|
| [app.py](url_shortener/app.py) | Модели Pydantic, обработчики HTTP и управление подключением к Redis |
| [repository.py](url_shortener/repository.py) | Вычисление кода, обработка коллизий и поиск ссылки |
| [redis_client.py](url_shortener/redis_client.py) | Асинхронные операции чтения и записи через `redis.asyncio` |
| [tests/test_links.py](tests/test_links.py) | Проверки API с отдельным экземпляром Redis |
| [pyproject.toml](pyproject.toml) | Зависимости приложения, тестов и настройки pytest |

На старте приложения `lifespan` создаёт один клиент Redis на процесс. Обработчики переиспользуют его пул соединений. При завершении работы приложение вызывает `aclose()`. С параметром `decode_responses=True` клиент возвращает строки.

В вебинаре разобраны [проверка коллизий](https://www.youtube.com/watch?v=VevV9Mr9oEA&t=2876s), [разделение репозитория и клиента](https://www.youtube.com/watch?v=VevV9Mr9oEA&t=3197s) и [переиспользование соединений](https://www.youtube.com/watch?v=VevV9Mr9oEA&t=4275s). В этой работе используется один Redis. Логику выбора хранилища можно изменить в клиенте, сохранив маршруты API.

### Как формируется код

1. Pydantic проверяет адрес через `HttpUrl`. Например, `https://example.org` преобразуется в `https://example.org/`.
2. Репозиторий вычисляет SHA-256 от строки в UTF-8 и берёт первые шесть шестнадцатеричных символов. Для примера получается `8198d1`.
3. Команда `SET link:8198d1 https://example.org/ NX` записывает значение только при отсутствии ключа. Проверка и запись выполняются одной командой Redis.
4. Если запись отклонена, репозиторий читает сохранённое значение. При совпадении URL возвращает тот же код, при несовпадении пробует суффиксы от `-1` до `-9`. Если все десять вариантов заняты другими ссылками, клиент получает HTTP 503.

При отдельной проверке клиента первая запись вернула `True`, повторная с другим значением — `False`. После обеих попыток чтение вернуло исходную строку `first`.

## Проверка API

### 1. Создание ссылки

```powershell
$api = "http://localhost:8080"
$body = '{"url":"https://example.org/"}'
$link = Invoke-RestMethod "$api/links" -Method Post -ContentType "application/json" -Body $body
$link | ConvertTo-Json
```

Сервер ответил `201 Created`. При повторной отправке того же адреса код остался прежним.

```json
{"code":"8198d1","short_url":"http://localhost:8080/8198d1"}
```

![Запрос POST в Swagger и ответ 201 с короткой ссылкой](screenshots/created.jpg)

### 2. Поиск и перенаправление

```powershell
curl.exe -i "$api/links/8198d1"
curl.exe -i "$api/8198d1"
docker compose exec -T redis redis-cli GET link:8198d1
```

Первый запрос вернул `200 OK` и JSON с исходным адресом.

```json
{"code":"8198d1","url":"https://example.org/"}
```

Второй запрос вернул перенаправление. Команда `curl.exe` без параметра `-L` позволяет увидеть заголовок до перехода на сайт.

```http
HTTP/1.1 307 Temporary Redirect
location: https://example.org/
```

Команда `GET` в Redis вернула `https://example.org/`. Перезапустил только приложение и после его готовности повторил запрос.

```powershell
docker compose restart app
curl.exe -i "$api/8198d1"
```

Сервер снова вернул `307` с тем же адресом. Данные сохранились в работающем контейнере Redis.

### 3. Обработка ошибок

| Запрос | Результат |
|---|---|
| `GET /links/missing` | 404, ссылка не найдена |
| `GET /missing` | 404, ссылка не найдена |
| `POST /links` с `{}`, `{"url":"example"}` или FTP-адресом | 422, запись в Redis не создаётся |
| `POST /links` при занятом коде и всех девяти суффиксах | 503, прежние записи сохранены |

### 4. Воспроизведение коллизии

Для адреса `https://example.org/collision` начальный код равен `d5b9cd`. Проверить расчёт можно внутри контейнера приложения.

```powershell
docker compose exec -T app python -c "from hashlib import sha256; print(sha256(b'https://example.org/collision').hexdigest()[:6])"
```

Заранее занял этот код другим адресом. Параметр `NX` защищает уже существующую запись. Для проверки на новом стенде первая команда должна вернуть `OK`.

```powershell
docker compose exec -T redis redis-cli SET link:d5b9cd https://example.com/ NX
$api = "http://localhost:8080"
$body = '{"url":"https://example.org/collision"}'
Invoke-RestMethod "$api/links" -Method Post -ContentType "application/json" -Body $body
Invoke-RestMethod "$api/links/d5b9cd"
Invoke-RestMethod "$api/links/d5b9cd-1"
```

Сервис выдал код `d5b9cd-1`. Оба запроса поиска вернули свои адреса.

| Код | Исходный адрес |
|---|---|
| `d5b9cd` | `https://example.com/` |
| `d5b9cd-1` | `https://example.org/collision` |

## Запуск приложения без Docker Compose

Если стенд Compose уже запущен, сначала остановить его командой `docker compose down`, чтобы освободить порт 8080. Для разработки запускал только Redis в контейнере, а FastAPI — локально.

```powershell
uv sync --locked
uv run --locked python --version
docker run --rm -d --name shortener-redis -p 127.0.0.1:6379:6379 redis:7-alpine
docker exec shortener-redis redis-cli PING
uv run --locked uvicorn url_shortener.app:app --reload --port 8080
```

Для остановки нажать Ctrl+C и выполнить `docker stop shortener-redis`.

## Автоматические тесты

Проверки выполняются на Python 3.11.15. Тестовый Redis слушает порт 6380. Перед каждым тестом фикстура очищает только базу № 15 по адресу `redis://localhost:6380/15`. Приложение получает этот адрес до запуска `lifespan`. Тестовый клиент не переходит по перенаправлениям автоматически.

```powershell
uv sync --locked
docker run --rm -d --name shortener-test-redis -p 127.0.0.1:6380:6379 redis:7-alpine
docker exec shortener-test-redis redis-cli PING
uv run --locked pytest -q
docker stop shortener-test-redis
```

Проверил создание и поиск ссылки, точный заголовок `Location`, три варианта некорректного ввода, оба маршрута для неизвестного кода, повторную отправку, коллизии с одним и двумя занятыми кодами, исчерпание попыток и доступность документации.

```text
............                                                             [100%]
12 passed in 42.42s
```

## Вывод

Сервис выдаёт одинаковый код для повторных запросов и сохраняет старую запись при коллизии. Перезапуск FastAPI не повлиял на созданную ссылку, поскольку соответствие между кодом и URL хранится в Redis.

## Информация о студенте

Иванов Федор Владиславович, 3 курс, ИВТ-1.2
