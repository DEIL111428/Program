from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from url_shortener.app import app
from url_shortener.repository import MAX_ATTEMPTS

TEST_REDIS = "redis://localhost:6380/15"
URL = "https://example.org/"
CODE = sha256(URL.encode()).hexdigest()[:6]


@pytest.fixture
def db():
    with Redis.from_url(TEST_REDIS, decode_responses=True) as redis:
        redis.flushdb()
        yield redis


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("REDIS_URL", TEST_REDIS)
    monkeypatch.setenv("BASE_URL", "http://localhost:8080/")
    with TestClient(app, follow_redirects=False) as client:
        yield client


def test_create_and_lookup(client, db):
    response = client.post("/links", json={"url": "https://example.org"})
    assert response.status_code == 201
    assert response.json() == {"code": CODE, "short_url": f"http://localhost:8080/{CODE}"}
    assert db.get(f"link:{CODE}") == URL
    found = client.get(f"/links/{CODE}")
    assert found.status_code == 200
    assert found.json() == {"code": CODE, "url": URL}


def test_redirect(client):
    url = "https://example.org/path?a=1&b=2#section"
    code = client.post("/links", json={"url": url}).json()["code"]
    response = client.get(f"/{code}")
    assert response.status_code == 307
    assert response.headers["location"] == url


@pytest.mark.parametrize("body", [{}, {"url": "example"}, {"url": "ftp://example.org/"}])
def test_invalid_url(client, db, body):
    assert client.post("/links", json=body).status_code == 422
    assert db.dbsize() == 0


@pytest.mark.parametrize("path", ["/links/missing", "/missing"])
def test_missing_code(client, path):
    assert client.get(path).status_code == 404


def test_repeat(client, db):
    for _ in range(2):
        response = client.post("/links", json={"url": URL})
        assert response.status_code == 201
        assert response.json()["code"] == CODE
    assert db.dbsize() == 1


@pytest.mark.parametrize("occupied", [1, 2])
def test_collision(client, db, occupied):
    old = {f"link:{CODE}": "https://example.com/"}
    if occupied == 2:
        old[f"link:{CODE}-1"] = "https://example.net/"
    db.mset(old)
    expected = f"{CODE}-{occupied}"
    for _ in range(2):
        response = client.post("/links", json={"url": URL})
        assert response.status_code == 201
        assert response.json()["code"] == expected
    assert client.get(f"/links/{expected}").json() == {"code": expected, "url": URL}
    for key, original in old.items():
        assert db.get(key) == original


def test_exhausted(client, db):
    for index in range(MAX_ATTEMPTS):
        code = CODE if index == 0 else f"{CODE}-{index}"
        db.set(f"link:{code}", "https://example.net/")
    assert client.post("/links", json={"url": URL}).status_code == 503
    assert db.dbsize() == MAX_ATTEMPTS


def test_docs(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/links", "/links/{code}", "/{code}"}
