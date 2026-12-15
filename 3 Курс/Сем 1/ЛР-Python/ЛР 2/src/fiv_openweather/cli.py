"""Команда fiv-weather."""

import argparse
import sys
from importlib.metadata import version

from .client import OpenWeather, WeatherError


def main() -> int:
    parser = argparse.ArgumentParser(description="Текущая погода по данным OpenWeather")
    parser.add_argument("city", help='название города, например "Санкт-Петербург" или Paris,FR')
    parser.add_argument("--version", action="version", version=version("fiv-openweather"))
    args = parser.parse_args()
    try:
        weather = OpenWeather().current(args.city)
    except (ValueError, WeatherError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{weather.city} — {weather.description}, {weather.temperature:.1f} °C")
    print(f"Влажность {weather.humidity} %, ветер {weather.wind_speed:.1f} м/с")
    return 0
