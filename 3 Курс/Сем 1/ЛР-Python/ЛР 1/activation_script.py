"""Демонстрация импорта двух модулей с локального HTTP-сервера."""
import socket
import sys

import requests

from url_hook import url_hook


SERVER_URL = "http://127.0.0.1:8001"


def check_unavailable_host():
    # Порт занят нашим сокетом, но не принимает соединений.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        try:
            url_hook(url)
        except ImportError as error:
            if not isinstance(error.__cause__, requests.ConnectionError):
                raise
            print("Недоступный хост: ConnectionError -> ImportError")
        else:
            raise AssertionError("Ожидалась ошибка соединения")


def run_tests(server_url=SERVER_URL):
    print("url_hook в sys.path_hooks:", url_hook in sys.path_hooks)
    try:
        import myremotemodule
    except ModuleNotFoundError as error:
        if error.name != "myremotemodule":
            raise
        print("До добавления URL:", error)
    else:
        raise AssertionError("Модуль уже доступен. Запустите скрипт в новом процессе.")

    sys.path.append(server_url)
    print("Добавлен путь:", server_url)
    import myremotemodule
    import helloworld

    for module in (myremotemodule, helloworld):
        origin = module.__spec__.origin
        if origin != f"{server_url}/{module.__name__}.py":
            raise AssertionError(f"Неожиданный источник модуля: {origin}")
        print("Загружен:", origin)

    myremotemodule.myfoo()
    helloworld.hello()
    check_unavailable_host()


if __name__ == "__main__":
    run_tests()
