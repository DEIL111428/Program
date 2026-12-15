from hashlib import sha256

from .redis_client import RedisClient

MAX_ATTEMPTS = 10


class CodesExhausted(Exception):
    """Все варианты кода заняты другими ссылками."""


class LinkRepository:
    def __init__(self, client: RedisClient):
        self.client = client

    async def create(self, url: str) -> str:
        base = sha256(url.encode("utf-8")).hexdigest()[:6]
        for attempt in range(MAX_ATTEMPTS):
            code = base if attempt == 0 else f"{base}-{attempt}"
            if await self.client.set_if_absent(f"link:{code}", url):
                return code
            if await self.find(code) == url:
                return code
        raise CodesExhausted

    async def find(self, code: str) -> str | None:
        return await self.client.get(f"link:{code}")
