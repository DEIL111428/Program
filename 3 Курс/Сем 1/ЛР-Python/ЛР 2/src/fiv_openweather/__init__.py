"""Данные о текущей погоде из OpenWeather."""

from .client import OpenWeather, Weather, WeatherError

__all__ = ["OpenWeather", "Weather", "WeatherError"]
