"""Клиент OpenWeather Current Weather Data."""

import math
import os
from dataclasses import dataclass

import requests


class WeatherError(Exception):
    """Ошибка сети, ответ API с ошибкой или некорректные данные."""


@dataclass(frozen=True)
class Weather:
    """Погода в городе. Температура в °C, влажность в %, скорость ветра в м/с."""

    city: str
    description: str
    temperature: float
    humidity: int
    wind_speed: float


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError
    return value.strip()


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError
    return float(value)


class OpenWeather:
    """Клиент с явным ключом API либо ключом из OPENWEATHER_API_KEY."""

    def __init__(self, api_key: str | None = None, *, timeout: float = 10.0):
        if api_key is None:
            api_key = os.getenv("OPENWEATHER_API_KEY", "")
        self._key = api_key.strip()
        if not self._key:
            raise ValueError("Укажите ключ API в OPENWEATHER_API_KEY или аргументе api_key.")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Таймаут должен быть положительным числом.")
        self._timeout = timeout

    def current(self, city: str) -> Weather:
        """Получить погоду по названию города, например Moscow или Paris,FR."""
        if not city.strip():
            raise ValueError("Укажите название города.")
        try:
            response = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": city.strip(), "appid": self._key, "units": "metric", "lang": "ru"},
                timeout=self._timeout,
            )
        except requests.Timeout:
            raise WeatherError("Истекло время ожидания ответа OpenWeather.") from None
        except requests.RequestException:
            # В тексте сетевого исключения может быть URL с ключом.
            raise WeatherError("Не удалось подключиться к OpenWeather.") from None

        if response.status_code != 200:
            messages = {
                401: "Проверьте ключ OpenWeather и его активацию.",
                404: "Город не найден.",
                429: "Превышен лимит запросов OpenWeather.",
            }
            detail = messages.get(response.status_code, "Ошибка OpenWeather.")
            raise WeatherError(f"HTTP {response.status_code}. {detail}")

        try:
            data = response.json()
            humidity = data["main"]["humidity"]
            wind_speed = _number(data["wind"]["speed"])
            if type(humidity) is not int or not 0 <= humidity <= 100 or wind_speed < 0:
                raise ValueError
            return Weather(
                city=_text(data["name"]),
                description=_text(data["weather"][0]["description"]),
                temperature=_number(data["main"]["temp"]),
                humidity=humidity,
                wind_speed=wind_speed,
            )
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            raise WeatherError("Некорректный ответ OpenWeather.") from None
