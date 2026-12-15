"""Локальный запуск Greeter и двух микросервисов с проверкой ответов."""
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import grpc
import requests

from generate import generate

MS = Path("microservices")
URL = "http://127.0.0.1:8000"
API = URL + "/api/v1/recommendations"


@contextmanager
def process(folder, *args):
    child = subprocess.Popen([sys.executable, *args], cwd=folder, env={
        **os.environ, "RECOMMENDATIONS_HOST": "127.0.0.1",
        "RECOMMENDATIONS_PORT": "50051", "PORT": "50051", "MARKETPLACE_URL": URL,
    })
    try:
        if args[0] == "-m":
            for _ in range(50):
                if child.poll() is not None:
                    raise RuntimeError("Marketplace не запустился")
                try:
                    requests.get(URL + "/openapi.json", timeout=1).raise_for_status()
                    break
                except requests.ConnectionError:
                    time.sleep(0.2)
            else:
                raise TimeoutError(URL)
        else:
            with grpc.insecure_channel("127.0.0.1:50051") as channel:
                grpc.channel_ready_future(channel).result(timeout=10)
        if child.poll() is not None:
            raise RuntimeError(args)
        yield child
    finally:
        if child.poll() is None:
            child.terminate()
        child.wait()


def marketplace(folder):
    return process(folder, "-m", "uvicorn", "marketplace:app", "--port", "8000")


def check_api():
    params = dict(user_id=1, category="science_fiction", max_results=2)
    response = requests.get(API, params=params, timeout=5)
    print(response.status_code, response.json())
    assert response.status_code == 200 and len(response.json()) == 2


def run():
    for folder in ("basic", "."):
        with process(folder, "greeter_server.py"):
            subprocess.run([sys.executable, "greeter_client.py"], cwd=folder, check=True)
            if folder == ".":
                subprocess.run([sys.executable, "wrong_type_client.py"], check=True)

    with process(MS / "recommendations", "recommendations.py") as server:
        # Изолируем клиент со старой схемой от новых модулей protobuf.
        with TemporaryDirectory() as tmp:
            shutil.copy(MS / "marketplace/marketplace.py", tmp)
            shutil.copytree(MS / "legacy", Path(tmp, "protos"))
            generate(tmp)
            with marketplace(tmp):
                print("Marketplace без поля exclude_ids")
                check_api()

        with marketplace(MS / "marketplace"):
            check_api()
            bad = requests.get(API, params={"user_id": 1, "max_results": 50}, timeout=5)
            print(bad.status_code, bad.json()["detail"][0]["msg"])
            assert bad.status_code == 422
            print(requests.get(URL, timeout=5).text)
            for service in ("recommendations", "marketplace"):
                subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=MS / service,
                               env={**os.environ, "MARKETPLACE_URL": URL}, check=True)
            server.terminate()
            server.wait()
            unavailable = requests.get(API, params={"user_id": 1}, timeout=5)
            print(unavailable.status_code, unavailable.json())
            assert unavailable.status_code == 503


if __name__ == "__main__":
    run()
