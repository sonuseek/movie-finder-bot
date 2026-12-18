import asyncio
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from catalog import lookup_catalog_movie
from search import search_movie

load_dotenv()

app = FastAPI(title="Movie Finder Mini App")
BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = next(BASE_DIR.rglob("index.html"), BASE_DIR / "index.html")
STATIC_DIR = INDEX_PATH.parent
SESSIONS: dict[str, dict] = {}


class SearchRequest(BaseModel):
    query: str
    session_id: str | None = None
    is_clarification: bool = False


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(INDEX_PATH)


@app.post("/api/search")
async def api_search(payload: SearchRequest) -> dict:
    text = payload.query.strip()
    if not text:
        return {"status": "error", "message": "Введите описание фильма."}

    session_id = payload.session_id or str(uuid.uuid4())
    session = SESSIONS.get(session_id)

    if payload.is_clarification and session is not None:
        description = session["description"]
        saved_question = session.get("question")
        clarification = f"Вопрос бота: {saved_question} Ответ пользователя: {text}"
        previous_candidates = session.get("candidates")
    else:
        description = text
        clarification = None
        previous_candidates = None

    result = await asyncio.to_thread(
        search_movie,
        description,
        clarification,
        lookup_fn=lookup_catalog_movie,
        previous_candidates=previous_candidates,
    )

    status = result.get("status")
    if status == "clarify":
        SESSIONS[session_id] = {
            "description": description,
            "question": result["question"],
            "candidates": result.get("candidates"),
        }
        return {
            "status": "clarify",
            "session_id": session_id,
            "question": result["question"],
        }

    SESSIONS.pop(session_id, None)
    return {**result, "session_id": session_id}


if (STATIC_DIR / "styles.css").exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
