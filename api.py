from fastapi import FastAPI
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import BaseModel

MINI_APP_DIR = Path(__file__).parent / "miniapp"

app = FastAPI()


class SearchRequest(BaseModel):
    description: str


@app.post("/search")
def search(request: SearchRequest):
    return {
        "description": request.description,
        "title": "Грань будущего",
        "year": 2014,
    }

@app.get("/")
def mini_app():
    return FileResponse(MINI_APP_DIR / "index.html")


@app.get("/styles.css", include_in_schema=False)
def mini_app_styles():
    return FileResponse(MINI_APP_DIR / "styles.css", media_type="text/css")