import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

from .redis_client import RedisClient
from .repository import CodesExhausted, LinkRepository


class LinkCreate(BaseModel):
    url: HttpUrl


class LinkCreated(BaseModel):
    code: str
    short_url: HttpUrl


class LinkInfo(BaseModel):
    code: str
    url: HttpUrl


@asynccontextmanager
async def lifespan(app: FastAPI):
    base_url = HttpUrl(os.getenv("BASE_URL", "http://localhost:8080"))
    app.state.base_url = str(base_url).rstrip("/")
    client = RedisClient(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    app.state.links = LinkRepository(client)
    try:
        yield
    finally:
        await client.close()


app = FastAPI(title="Сокращение ссылок", lifespan=lifespan)


@app.post("/links", status_code=201, summary="Создать короткую ссылку",
          responses={503: {"description": "Все варианты кода заняты"}})
async def create_link(link: LinkCreate, request: Request) -> LinkCreated:
    try:
        code = await request.app.state.links.create(str(link.url))
    except CodesExhausted as error:
        raise HTTPException(503, "Не удалось подобрать свободный код") from error
    return LinkCreated(code=code, short_url=f"{request.app.state.base_url}/{code}")


async def find_url(request: Request, code: str) -> str:
    url = await request.app.state.links.find(code)
    if url is None:
        raise HTTPException(404, "Ссылка не найдена")
    return url


@app.get("/links/{code}", summary="Получить исходный URL",
         responses={404: {"description": "Ссылка не найдена"}})
async def get_link(code: str, request: Request) -> LinkInfo:
    return LinkInfo(code=code, url=await find_url(request, code))


@app.get("/{code}", response_class=RedirectResponse, status_code=307,
         summary="Перейти по короткой ссылке",
         responses={404: {"description": "Ссылка не найдена"}})
async def redirect(code: str, request: Request) -> RedirectResponse:
    return RedirectResponse(await find_url(request, code), status_code=307)
