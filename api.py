from fastapi import FastAPI
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import BaseModel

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
    page = Path(__file__).parent / "miniapp" / "index.html"
    return FileResponse(page)