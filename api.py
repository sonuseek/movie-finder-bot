"""FastAPI-сервер для обслуживания Telegram Mini App и обработки поисковых запросов."""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from catalog import lookup_catalog_movie
from search import search_movie

load_dotenv()

app = FastAPI(title="Movie Finder Mini App")
BASE_DIR = Path(__file__).resolve().parent


class SearchRequest(BaseModel):
    """Схема входящего JSON-запроса от фронтенда Mini App."""

    description: str
    clarification: str | None = None
    previous_candidates: list[str] | None = None


@app.get("/", response_model=None)
async def index() -> FileResponse | dict:
    """Возвращает главную HTML-страницу Telegram Mini App."""
    index_file = next(BASE_DIR.rglob("index.html"), None)
    if index_file is None:
        return {"error": "index.html not found"}
    return FileResponse(index_file)


@app.get("/styles.css", response_model=None)
async def styles() -> FileResponse | dict:
    """Возвращает файл стилей CSS для интерфейса Mini App."""
    css_file = next(BASE_DIR.rglob("styles.css"), None)
    if css_file is None:
        return {"error": "styles.css not found"}
    return FileResponse(css_file, media_type="text/css")


@app.post("/search")
async def search(payload: SearchRequest) -> dict:
    """Принимает описание фильма из Mini App и запускает поиск через search_movie."""
    description = payload.description.strip()
    if not description:
        return {"status": "error", "message": "Введите описание фильма."}

    return await asyncio.to_thread(
        search_movie,
        description,
        payload.clarification,
        lookup_fn=lookup_catalog_movie,
        previous_candidates=payload.previous_candidates,
    )
