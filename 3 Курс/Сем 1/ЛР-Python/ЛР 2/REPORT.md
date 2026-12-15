# Лабораторная работа № 2. Подготовка пакета Python к публикации в TestPyPI

**Опубликованный пакет** — [fiv-openweather 0.1.0 на TestPyPI](https://test.pypi.org/project/fiv-openweather/0.1.0/).

## Формулировка задания

Изучить устройство пакетов PyPI, подготовить клиент погодного API, собрать дистрибутивы и опубликовать их в TestPyPI. В описании пакета указать ссылку на исходный код в GitHub.

## Исследование пакетов

Сравнил два погодных клиента по документации и исходникам. Ещё у трёх установленных пакетов проверил версии, структуру файлов, требования к Python и ссылки через `importlib.metadata`.

| Пакет | Что обнаружил | Как применил в проекте |
|---|---|---|
| [yandex-weather-api 0.2.4](https://pypi.org/project/yandex-weather-api/0.2.4/) | Библиотека принимает ключ API и предоставляет доступ к полям ответа погодного сервиса. Среди зависимостей есть `aiohttp` и `python-box` | Для одного запроса по городу использовал синхронный клиент и объект `Weather` с пятью типизированными полями |
| [python-open-weather](https://github.com/pmk456/python-open-weather/blob/HEAD/setup.cfg) | В `setup.cfg` настроены поиск пакетов в `src`, описание из README и ссылка на GitHub. Метод `fetch_weather` возвращает словарь | Разместил код в `src`, а описание, ссылки и зависимости указал в `pyproject.toml`. Единицы измерения зафиксировал в документации |
| [requests 2.32.5](https://pypi.org/project/requests/2.32.5/) | Публичные функции находятся в `api.py`, модели в `models.py`, исключения в `exceptions.py`. В метаданных указаны документация и исходный код | Разделил библиотеку и консольный интерфейс. Экспортировал клиент, результат и исключение из `__init__.py` |
| [urllib3 2.5.0](https://pypi.org/project/urllib3/2.5.0/) | Минимальная версия Python 3.9. Есть маркер `py.typed`, ссылки на код, журнал изменений и задачи | Указал `requires-python`, добавил аннотации типов, `py.typed` и ссылки на GitHub |
| [idna 3.11](https://pypi.org/project/idna/3.11/) | Основные функции размещены в `core.py`, данные вынесены в отдельные модули. Поддержка Python начинается с 3.8 | Оставил в клиенте логику запроса и разбора ответа. Форматирование для пользователя выполняет `cli.py` |

Пример проверки установленных пакетов

```python
from importlib.metadata import distribution

for name in ("requests", "urllib3", "idna"):
    package = distribution(name)
    print(name, package.version, package.metadata["Requires-Python"])
    print(package.metadata.get_all("Project-URL"))
    print([str(path) for path in package.files if str(path).endswith(".py")])
```

## Структура проекта

Клиент создан с нуля. Имя дистрибутива — `fiv-openweather`, имя пакета для импорта — `fiv_openweather`. Версия 0.1.0.

```text
ЛР 2/
├── pyproject.toml          # Метаданные, зависимости и параметры сборки
├── README.md               # Описание для страницы TestPyPI
├── REPORT.md               # Отчёт о лабораторной работе
├── publish_testpypi.py     # Загрузка релиза в тестовый индекс
├── src/fiv_openweather/
│   ├── __init__.py         # Публичные имена
│   ├── __main__.py         # Запуск через python -m
│   ├── client.py           # OpenWeather, Weather, WeatherError
│   ├── cli.py              # Команда fiv-weather
│   └── py.typed            # Маркер типизированного пакета
└── tests/test_client.py    # Проверки библиотеки и консольной команды
```

В [pyproject.toml](pyproject.toml) указал сборщик `uv_build`, требование Python 3.11 и выше и зависимость `requests>=2.32,<3`. В [README.md](README.md) добавил ссылку на каталог исходников, команды установки и примеры вызовов.

## Работа с OpenWeather

Метод `OpenWeather.current` передаёт в запросе город, ключ, единицы измерения `metric` и язык `ru`. Из JSON-ответа формирует объект `Weather`. Пример использования при заданной переменной `OPENWEATHER_API_KEY`

```python
from fiv_openweather import OpenWeather

weather = OpenWeather().current("Москва")
print(weather.city, weather.temperature, weather.description)
```

В тестах подменил `requests.get` через `unittest.mock`. Это позволяет воспроизводить ответы API без сетевых запросов и без хранения ключа в проекте. Пример вывода команды на тестовых данных

```text
Москва — облачно, -3.2 °C
Влажность 84 %, ветер 2.5 м/с
```

## Сборка и тестирование

Все команды выполняются в PowerShell из каталога `ЛР 2`. Для сборки использовал `uv` 0.11.3. При необходимости его можно установить командой `python -m pip install uv`.

```powershell
uv build
uv venv --python 3.13 .venv313
uv pip install --python .venv313 .\dist\fiv_openweather-0.1.0-py3-none-any.whl
.\.venv313\Scripts\python.exe -m unittest discover -s tests -v
.\.venv313\Scripts\fiv-weather.exe --version
uv pip check --python .venv313
```

По [рекомендациям статьи на Хабре](https://habr.com/ru/articles/483512/) проверил совместимость в отдельных окружениях. Для каждой версии Python установил wheel и запустил один и тот же набор тестов. На Python 3.12 дополнительно проверил установку из исходного архива.

| Версия Python | Тесты | Версия CLI | Проверка зависимостей |
|---|---:|---|---|
| 3.11.15 | 11 из 11 | 0.1.0 | Конфликтов нет |
| 3.12.13 | 11 из 11 | 0.1.0 | Конфликтов нет |
| 3.13.7 | 11 из 11 | 0.1.0 | Конфликтов нет |
| 3.14.0 | 11 из 11 | 0.1.0 | Конфликтов нет |

[Тесты](tests/test_client.py) проверяют параметры запроса, чтение ключа, пустой город, таймаут, ответы HTTP 401, 404, 429 и 503, недоступность сервера, некорректный JSON, ошибки полей и вывод CLI.

При сборке получил два файла.

- `fiv_openweather-0.1.0.tar.gz` содержит исходный код, метаданные, README и тесты.
- `fiv_openweather-0.1.0-py3-none-any.whl` содержит устанавливаемый пакет, описание команды и метаданные. Тесты и виртуальные окружения в wheel не входят.

## Публикация в TestPyPI

Последовательность подготовки релиза взял из [руководства Proglib](https://proglib.io/p/kak-opublikovat-svoyu-python-biblioteku-na-pypi-2020-01-28). Для сборки использовал `uv build`, для загрузки выбрал [тестовый индекс](https://packaging.python.org/en/latest/guides/using-testpypi/). Оба файла прошли строгую проверку описания.

```powershell
uvx twine check --strict dist/*.whl dist/*.tar.gz
```

```text
Checking dist\fiv_openweather-0.1.0-py3-none-any.whl: PASSED
Checking dist\fiv_openweather-0.1.0.tar.gz: PASSED
```

Перед загрузкой нужно проверить доступность [исходного кода на GitHub](https://github.com/DEIL111428/Program/tree/main/3%20%D0%9A%D1%83%D1%80%D1%81/%D0%A1%D0%B5%D0%BC%201/%D0%9B%D0%A0-Python/%D0%9B%D0%A0%202) и убедиться, что имя проекта свободно или принадлежит владельцу токена.

1. Зарегистрироваться в [TestPyPI](https://test.pypi.org/account/register/), подтвердить почту и настроить двухфакторную аутентификацию.
2. В [настройках учётной записи](https://test.pypi.org/manage/account/) создать API-токен. Для первого релиза нового проекта нужна область действия `Entire account`.
3. Выполнить приведённые ниже команды и вставить токен в скрытое приглашение. Скрипт передаёт его процессу `uv publish` через переменную окружения. В файлы проекта токен не записывается.
4. После первого релиза заменить общий токен отдельным токеном проекта и отозвать временный общий токен.

```powershell
uv build
python publish_testpypi.py
```

## Проверка опубликованной версии

15 декабря 2026 года опубликовал [версию 0.1.0](https://test.pypi.org/project/fiv-openweather/0.1.0/). Проверил ссылку на GitHub в описании и поле Repository в [метаданных релиза](https://test.pypi.org/pypi/fiv-openweather/0.1.0/json). Обе ссылки ведут в каталог ЛР 2. Контрольные суммы SHA-256 опубликованных wheel и исходного архива совпали с локальными.

В отдельном окружении Python 3.14.0 установил зависимости из основного индекса, а сам пакет скачал из TestPyPI без использования кэша.

```powershell
uv venv --python 3.14 .venv-check
$py = ".\.venv-check\Scripts\python.exe"
uv pip install --python $py "requests>=2.32,<3"
uv pip install --python $py --no-cache --no-deps --index-url https://test.pypi.org/simple/ fiv-openweather==0.1.0
& $py -m fiv_openweather --version
& $py -m unittest discover -s tests
uv pip check --python $py
```

Фрагмент вывода после установки

```text
0.1.0
...........
----------------------------------------------------------------------
Ran 11 tests in 0.058s

OK
All installed packages are compatible
```

## Вывод

Собрал библиотеку и консольное приложение из одного проекта. Проверил установку wheel на четырёх версиях Python. После установки из TestPyPI консольная команда показала версию 0.1.0, все 11 тестов прошли. Ответы OpenWeather в тестах подменялись, поэтому ключ сервиса не требовался.

## Информация о студенте

Иванов Федор Владиславович, 3 курс, ИВТ-1.2
