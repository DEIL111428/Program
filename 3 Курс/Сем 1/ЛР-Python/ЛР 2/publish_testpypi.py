"""Загрузка двух файлов релиза только в TestPyPI. Запускать из терминала."""

import getpass
import os
import subprocess
import sys
import tomllib
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    name, version = project["name"], project["version"]
    prefix = f"{name.replace('-', '_')}-{version}"
    files = [root / "dist" / (prefix + ext) for ext in (".tar.gz", "-py3-none-any.whl")]
    if not all(path.is_file() for path in files):
        sys.exit("Сначала выполните uv build.")
    print(f"TestPyPI — {name} {version}")
    token = os.environ.pop("TESTPYPI_TOKEN", None)
    if token is None:
        if not sys.stdin.isatty():
            sys.exit("Для скрытого ввода токена запустите скрипт в терминале.")
        token = getpass.getpass("Токен TestPyPI (ввод скрыт): ")
    token = token.strip().strip("'\"").strip()
    if not token or token == "\x16":
        sys.exit("Токен не вставился. Повторите запуск и вставьте его правой кнопкой мыши.")
    if not token.startswith("pypi-"):
        sys.exit("Скопируйте значение API-токена TestPyPI целиком, начиная с pypi-.")
    if not token.isascii() or not token.isprintable() or " " in token:
        sys.exit("В токене есть посторонние символы. Скопируйте только значение токена.")
    env = {k: v for k, v in os.environ.items() if not k.startswith("UV_PUBLISH_")}
    env["UV_PUBLISH_TOKEN"] = token
    subprocess.run(
        ["uv", "publish", "--publish-url", "https://test.pypi.org/legacy/",
         "--trusted-publishing", "never", *files],
        cwd=root, env=env, check=True,
    )
    print(f"https://test.pypi.org/project/{name}/{version}/")


if __name__ == "__main__":
    main()
