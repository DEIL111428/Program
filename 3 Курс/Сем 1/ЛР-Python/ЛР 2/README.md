# fiv-openweather

Клиент [OpenWeather](https://openweathermap.org/current) для Python 3.11 и выше. По названию города возвращает описание погоды на русском языке, температуру в °C, влажность в процентах и скорость ветра в м/с.

[Исходный код на GitHub](https://github.com/DEIL111428/Program/tree/main/3%20%D0%9A%D1%83%D1%80%D1%81/%D0%A1%D0%B5%D0%BC%201/%D0%9B%D0%A0-Python/%D0%9B%D0%A0%202) · [Сообщить об ошибке](https://github.com/DEIL111428/Program/issues)

## Установка

Из каталога проекта с `pyproject.toml` выполните

```shell
python -m pip install .
```

Для установки опубликованной версии из TestPyPI сначала установите зависимость из основного индекса. Вторая команда загружает из тестового индекса только клиент.

```shell
python -m pip install "requests>=2.32,<3"
python -m pip install --no-deps --index-url https://test.pypi.org/simple/ fiv-openweather==0.1.0
```

## Первый запрос

Получите [ключ OpenWeather](https://home.openweathermap.org/api_keys). В PowerShell задайте его для текущего сеанса через скрытый ввод.

```powershell
$env:OPENWEATHER_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "OpenWeather API key" -AsSecureString)).Password
fiv-weather "Москва"
```

Вместо `fiv-weather` можно выполнить `python -m fiv_openweather "Paris,FR"`. Код страны помогает различать одноимённые города. Для просмотра версии или справки ключ не нужен.

```shell
fiv-weather --version
fiv-weather --help
```

Пример вывода на тестовых данных

```text
Москва — облачно, -3.2 °C
Влажность 84 %, ветер 2.5 м/с
```

## Использование в Python

```python
from fiv_openweather import OpenWeather, WeatherError

try:
    weather = OpenWeather(timeout=5).current("Москва")
except (ValueError, WeatherError) as error:
    print(error)
else:
    print(weather.city, weather.temperature, weather.description)
    print(weather.humidity, weather.wind_speed)
```

Ключ можно передать аргументом `api_key` при создании клиента. Он имеет приоритет над `OPENWEATHER_API_KEY`. Не храните ключ в исходных файлах.

Метод `current` возвращает неизменяемый объект `Weather`. Если ключ или город пусты либо таймаут неположительный, клиент выдаёт `ValueError` до отправки запроса. Для сетевых ошибок, некорректного ответа и ошибок HTTP используется `WeatherError`.

| Код HTTP | Что проверить |
|---|---|
| 401 | Правильность ключа и его активацию |
| 404 | Название города и код страны |
| 429 | Доступный лимит запросов |

## Разработка

Из корня проекта установите пакет и запустите тесты. Они подменяют HTTP-ответы и не требуют ключа.

```shell
python -m pip install -e .
python -m unittest discover -s tests -v
```

Для сборки исходного архива и wheel выполните `uv build`.
