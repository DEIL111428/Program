# Лабораторная работа № 3. Protocol Buffers и gRPC на практике

## Формулировка задания

Выполнить задания из [ноутбука](https://drive.google.com/file/d/1Jm3R78LdC6KRbwZVnBy9fzYP8_r6RchC/view?usp=sharing) на локальном компьютере. Изучить сериализацию данных, реализовать gRPC-сервисы и проверить взаимодействие двух микросервисов при обычном запуске и в Docker Compose.

## Описание работы

Веб-приложение Marketplace принимает HTTP-запрос с номером пользователя, категорией и количеством книг. Оно вызывает метод `Recommend` по gRPC и возвращает список книг в JSON. На главной странице тот же список выводится в HTML.

```text
Браузер ── HTTP :8000 ──> Marketplace (FastAPI) ── gRPC :50051 ──> Recommendations
```

## Структура проекта

| Файл или каталог | Назначение |
|---|---|
| [protos](protos/) и [generate.py](generate.py) | Схемы сообщений, описание методов и генерация модулей Python |
| [protobuf_demo.py](protobuf_demo.py) | Сериализация, разбор байтов и сравнение версий схемы |
| [basic](basic/), [greeter_server.py](greeter_server.py), [greeter_client.py](greeter_client.py) | Исходный и расширенный варианты Greeter |
| [stats_server.py](stats_server.py) и [streams_demo.py](streams_demo.py) | Три вида потоковых вызовов |
| [library_server.py](library_server.py) и [library_demo.py](library_demo.py) | Каталог книг, метаданные, дедлайны и асинхронный клиент |
| [microservices](microservices/) | Два приложения, контракты, тесты, Dockerfile и Compose |
| [services_demo.py](services_demo.py) | Последовательный запуск Greeter и микросервисов, проверка совместимости и отказа сервиса |

## Инструкция по запуску и тестированию

Работа выполнена в Windows с Python 3.13 и PowerShell. Вместо `%pip` используется `python -m pip`, а содержимое ячеек `%%writefile` сохранено в отдельных файлах. Переменная `$py` указывает на интерпретатор виртуального окружения.

```powershell
py -3.13 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
& $py -m pip install -r requirements.txt
& $py generate.py
```

[Скрипт генерации](generate.py) вызывает `grpc_tools.protoc`. Для сервиса Greeter соответствующая команда выглядит так

```powershell
& $py -m grpc_tools.protoc -I protos --python_out=. --pyi_out=. --grpc_python_out=. protos/helloworld.proto
```

В `helloworld_pb2.py` находятся классы сообщений, в `helloworld_pb2.pyi` — описания типов, в `helloworld_pb2_grpc.py` — клиентская заглушка и базовый класс сервера. После изменения схемы нужно повторно выполнить `generate.py` и перезапустить сервисы.

Для воспроизведения всех локальных примеров нужны свободные порты 50051–50053 и 8000.

```powershell
& $py protobuf_demo.py
& $py streams_demo.py
& $py library_demo.py
& $py -u services_demo.py
```

Скрипты сами останавливают запущенные ими серверы. Для работы с сайтом вручную приведены отдельные команды в разделе 6.

## Результаты работы

### 1. Сериализация данных

В [схеме библиотеки](protos/library/v1/library.proto) описал книгу, автора и каталог. Создал книгу «Solaris», записал её в байты методом `SerializeToString()` и восстановил через `FromString()`. Сравнение объектов вернуло `True`. Книга заняла 100 байт в Protobuf и 243 байта в JSON.

Для каталога из 1000 книг измерил среднее время одной операции за 200 повторений. Для JSON на вход сериализации подавался уже подготовленный словарь.

| Формат | Размер, байт | Сериализация, мс | Разбор, мс |
|---|---:|---:|---:|
| Protobuf | 49 566 | 0,490 | 1,053 |
| JSON | 152 597 | 5,759 | 4,479 |

Пустая книга заняла 0 байт. У необязательного поля `birth_year` после присваивания нуля `HasField` вернул `True`. У полей группы `oneof` одновременно сохраняется только одно значение. После записи `ebook_url` поле `isbn` очистилось.

### 2. Двоичный формат и совместимость схем

Первые байты книги — `08 01 12 07 53 6f 6c 61 72 69 73`. Ключ `08` обозначает поле № 1 типа VARINT, значение `01` — идентификатор книги. Ключ `12` обозначает поле № 2, за ним идут длина `07` и семь байт строки `Solaris`.

Для `Demo(a=300)` вручную получил **3 байта**. Число 300 равно 2 × 128 + 44. В младшей группе к `0x2c` добавляется бит продолжения, получается `0xac`. Следующая группа равна `0x02`. Вместе с ключом поля результат совпал с выводом программы.

```text
a = 300                   3 байт: 08 ac 02
negative = -1 (int32)    11 байт: 18 ff ff ff ff ff ff ff ff ff 01
zigzag = -1 (sint32)      2 байт: 20 01
nums = [1, 2, 300]        6 байт: 2a 04 01 02 ac 02
```

В [версии v2](protos/evolution/v2/user.proto) зарезервировал имя `nickname` и номер 3, а для `email` выделил номер 4. После чтения и повторной записи через [v1](protos/evolution/v1/user.proto) поле `email` сохранилось. При замене типа поля `name` со строки на `int32` программа прочитала 0 вместо имени Eve и не выдала ошибку.

### 3. Сервис Greeter

Сначала запустил сервер с методами `SayHello` и `SayHelloAgain`. Затем добавил `SayMyName` и `SayGoodbye` с отдельными сообщениями запроса и ответа. Фрагмент вывода клиента после повторной генерации кода

```text
Greeter client received: Hello, you!
Greeter client received: Hello again, you!
— You're Heisenberg.
— You're goddamn right.
Goodbye, you!
```

[Клиент с ошибкой](wrong_type_client.py) передал `MyNameReply` вместо `MyNameRequest`. Сервер всё равно прочитал имя, поскольку в обоих сообщениях строка записана под номером 1.

### 4. Потоковые вызовы

| Метод | Что отправил клиент | Что вернул сервер |
|---|---|---|
| Countdown | Начальное значение 5 | Поток значений 5, 4, 3, 2, 1, 0 |
| Sum | Поток чисел 1, 2, 3.5, 10 | Один ответ с суммой 16.5 и количеством 4 |
| RunningAverage | По очереди 10, 20, 30, 40 | После каждого числа среднее 10, 15, 20, 25 |

При втором отсчёте клиент получил 20, 19, 18, 17 и отменил вызов. Статус изменился на `CANCELLED`. При старте с −1 сервер вернул `INVALID_ARGUMENT`.

### 5. Сервис библиотеки

При запросе первой книги сервер вернул «Solaris» и метаданные `x-request-id=req-42`, `x-served-by=library-1`. Фильтр по жанру художественной литературы оставил «Solaris» и «Roadside Picnic».

| Проверка | Результат |
|---|---|
| GetBook с id 999 и 0 | `NOT_FOUND` и `INVALID_ARGUMENT` соответственно |
| BuildReport без токена | `UNAUTHENTICATED` |
| Работа длится 2 с, дедлайн 0,5 с | `DEADLINE_EXCEEDED`, сервер прекратил вычисление |
| С токеном и дедлайном 5 с | Отчёт по 4 книгам за 1 с |
| Параллельные запросы через grpc.aio | Получены книги 1–4, для номера 42 пришёл `NOT_FOUND` |

В [LibraryService](protos/library/v1/library_service.proto) добавил метод `rpc AddBooks (stream Book) returns (Report)`. Передал «Dune» и «Foundation» одним потоком. Сервер вернул `total_books=2` и `GENRE_FICTION=2`. Затем клиент запросил обе книги по идентификаторам и сравнил с исходными объектами.

### 6. Локальный запуск Recommendations и Marketplace

Для ручного запуска нужны два терминала в папке работы. В первом запускается [Recommendations](microservices/recommendations/recommendations.py).

```powershell
.\.venv\Scripts\python.exe microservices\recommendations\recommendations.py
```

Во втором запускается [Marketplace](microservices/marketplace/marketplace.py).

```powershell
.\.venv\Scripts\python.exe -m uvicorn marketplace:app --app-dir microservices\marketplace --host 127.0.0.1 --port 8000
```

В браузере доступны [главная страница](http://127.0.0.1:8000/), [книги по саморазвитию](http://127.0.0.1:8000/?category=self_help) и [Swagger UI](http://127.0.0.1:8000/docs). Пример запроса в PowerShell

```powershell
curl.exe "http://127.0.0.1:8000/api/v1/recommendations?user_id=1&category=science_fiction&max_results=2"
```

Сервис случайно выбирает книги в пределах категории. При локальной проверке получил HTTP 200 и две книги.

```json
[
  {"id": 6, "title": "Ender's Game"},
  {"id": 5, "title": "The Hitchhiker's Guide to the Galaxy"}
]
```

В [новый контракт](microservices/protos/recommendations.proto) добавил поле `repeated int32 exclude_ids = 4;`. В тесте исключил книги 1 и 3 из четырёх детективов и получил только 2 и 4. Для проверки совместимости скрипт запустил отдельный экземпляр Marketplace с модулями, созданными из [старой схемы](microservices/legacy/recommendations.proto). Запрос завершился с HTTP 200. Для нового сервера отсутствующий список исключений оказался пустым.

| Условие | HTTP | Где обработан запрос |
|---|---|---|
| `user_id=0` | 400 | Recommendations вернул `INVALID_ARGUMENT`, Marketplace передал сообщение `user_id must be positive` |
| `max_results=50` | 422 | FastAPI отклонил значение больше 10 до вызова gRPC |
| Recommendations остановлен | 503 | Marketplace вернул `{"detail":"Recommendations service is unavailable"}` |


### 7. Запуск в Docker Compose

В [compose.yaml](microservices/compose.yaml) указал для Marketplace имя узла `recommendations`. Сервисы обмениваются запросами внутри сети Compose. На хост опубликован только порт 8000.

```powershell
Set-Location microservices
docker compose build
docker compose up -d
docker compose ps
docker compose exec -T recommendations python -m pytest -q
docker compose exec -T marketplace python -m pytest -q
curl.exe "http://127.0.0.1:8000/api/v1/recommendations?user_id=1&category=science_fiction&max_results=2"
docker compose logs --tail 8 marketplace
docker compose down
```

Состояние контейнеров после запуска и ответ на запрос с хоста

```text
NAME                            STATUS   PORTS
python-lab3-marketplace-1       Up       127.0.0.1:8000->8000/tcp
python-lab3-recommendations-1   Up       50051/tcp

[{"id":8,"title":"Solaris"},{"id":7,"title":"Dune"}]
```

### 8. Проверка сервиса в браузере

После запуска контейнеров открыл [главную страницу](http://127.0.0.1:8000/). По умолчанию Marketplace показывает три детектива.

![Главная страница с тремя детективами](screenshots/homepage.jpg)

Затем передал в адресной строке [`category=science_fiction`](http://127.0.0.1:8000/?category=science_fiction). Заголовок и список книг изменились. В подборку вошли «Solaris», «The Hitchhiker's Guide to the Galaxy» и «Dune».

![Подборка научной фантастики](screenshots/science-fiction.jpg)

В [Swagger UI](http://127.0.0.1:8000/docs) выполнил запрос `GET /api/v1/recommendations` для пользователя № 1 с той же категорией и ограничением `max_results=2`. Сервер вернул HTTP 200 и две книги в формате JSON. При каждом запросе сервис выбирает книги случайно, поэтому состав подборки может измениться.

![Swagger UI с адресом запроса, статусом 200 и двумя книгами в ответе](screenshots/swagger.jpg)

## Тестирование

| Набор тестов | Локально | Docker |
|---|---:|---:|
| [Recommendations](microservices/recommendations/test_recommendations.py) | 6 passed | 6 passed |
| [Marketplace](microservices/marketplace/test_marketplace_integration.py) | 4 passed | 4 passed |

В журнале Marketplace видны запросы к главной странице с выбранной категорией и к API с некорректным идентификатором.

```text
GET /?category=self_help HTTP/1.1                     200 OK
GET /api/v1/recommendations?user_id=0 HTTP/1.1         400 Bad Request
```

## Вывод

Для каталога из 1000 книг JSON занял в 3,1 раза больше места, чем Protobuf. Проверка двух версий схемы показала, почему при расширении сервиса важно сохранять номера и типы полей. После добавления `exclude_ids` старый клиент продолжил получать рекомендации. При остановке gRPC-сервиса веб-приложение осталось доступным и вернуло HTTP 503.

## Информация о студенте

Иванов Федор Владиславович, 3 курс, ИВТ-1.2
