from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from catalog import lookup_catalog_movie
from search import search_movie

load_dotenv()

MINI_APP_DIR = Path(__file__).parent / "miniapp"
app = FastAPI()


class SearchRequest(BaseModel):
    description: str
    clarification: str | None = None


@app.post("/search")
def search(request: SearchRequest):
    description = request.description.strip()
    if not description:
        raise HTTPException(status_code=422, detail="Добавь описание сцены.")

    clarification = (request.clarification or "").strip() or None
    return search_movie(
        description,
        clarification,
        lookup_fn=lookup_catalog_movie,
    )


@app.get("/")
def mini_app():
    return FileResponse(MINI_APP_DIR / "index.html")


@app.get("/styles.css", include_in_schema=False)
def mini_app_styles():
    return FileResponse(MINI_APP_DIR / "styles.css", media_type="text/css")
