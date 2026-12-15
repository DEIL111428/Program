"""Генерация модулей protobuf для всех частей работы."""
import subprocess
import sys
from pathlib import Path


def generate(folder, source="protos"):
    files = sorted(Path(folder, source).rglob("*.proto"))
    command = [sys.executable, "-m", "grpc_tools.protoc", "-I", source,
               "--python_out=.", "--pyi_out=.", "--grpc_python_out=."]
    subprocess.run(command + [str(p.relative_to(folder)) for p in files], cwd=folder, check=True)


if __name__ == "__main__":
    generate(".")
    generate("basic")
    generate("microservices/recommendations", "../protos")
    generate("microservices/marketplace", "../protos")
    print("Код protobuf и gRPC сгенерирован")
