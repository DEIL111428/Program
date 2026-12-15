import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import requests

from fiv_openweather import OpenWeather, Weather, WeatherError
from fiv_openweather.cli import main


def sample():
    return {
        "name": "Москва",
        "weather": [{"description": "облачно"}],
        "main": {"temp": -3.2, "humidity": 84},
        "wind": {"speed": 2.5},
    }


class ClientTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"OPENWEATHER_API_KEY": "test-key"})
        env.start()
        self.addCleanup(env.stop)
        request = patch("fiv_openweather.client.requests.get")
        self.get = request.start()
        self.addCleanup(request.stop)
        self.response = self.get.return_value
        self.response.status_code = 200
        self.response.json.return_value = sample()

    def test_current(self):
        weather = OpenWeather(timeout=3).current(" Москва ")
        self.assertEqual(weather, Weather("Москва", "облачно", -3.2, 84, 2.5))
        self.get.assert_called_once_with(
            "https://api.openweathermap.org/data/2.5/weather",
            params={"q": "Москва", "appid": "test-key", "units": "metric", "lang": "ru"},
            timeout=3,
        )

    def test_explicit_key(self):
        OpenWeather("explicit").current("Paris,FR")
        self.assertEqual(self.get.call_args.kwargs["params"]["appid"], "explicit")

    def test_missing_key(self):
        del os.environ["OPENWEATHER_API_KEY"]
        with self.assertRaisesRegex(ValueError, "OPENWEATHER_API_KEY"):
            OpenWeather()
        self.get.assert_not_called()

    def test_empty_city(self):
        with self.assertRaises(ValueError):
            OpenWeather().current("   ")
        self.get.assert_not_called()

    def test_timeout_limit(self):
        for timeout in (0, -1, float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                OpenWeather(timeout=timeout)

    def test_http_errors(self):
        for status in (401, 404, 429, 503):
            self.response.status_code = status
            with self.subTest(status=status), self.assertRaisesRegex(WeatherError, str(status)):
                OpenWeather().current("Paris")

    def test_network_errors_hide_key(self):
        for exc in (requests.Timeout, requests.ConnectionError):
            self.get.side_effect = exc("appid=test-key")
            with self.subTest(exc=exc), self.assertRaises(WeatherError) as caught:
                OpenWeather().current("Paris")
            self.assertNotIn("test-key", str(caught.exception))

    def test_invalid_json(self):
        self.response.json.side_effect = ValueError()
        with self.assertRaises(WeatherError):
            OpenWeather().current("Paris")

    def test_invalid_fields(self):
        for change in ({"weather": []}, {"main": {"temp": 10, "humidity": 101}},
                       {"wind": {"speed": -1}}, {"name": None}, {"main": {}}):
            self.response.json.return_value = sample() | change
            with self.subTest(change=change), self.assertRaises(WeatherError):
                OpenWeather().current("Paris")

    def test_cli(self):
        output = io.StringIO()
        with patch("sys.argv", ["fiv-weather", "Москва"]), redirect_stdout(output):
            self.assertEqual(main(), 0)
        self.assertIn("Москва — облачно, -3.2 °C", output.getvalue())

    def test_cli_error(self):
        self.response.status_code = 404
        errors = io.StringIO()
        with patch("sys.argv", ["fiv-weather", "Unknown"]), redirect_stderr(errors):
            self.assertEqual(main(), 1)
        self.assertIn("Город не найден", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
