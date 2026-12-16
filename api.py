from fastapi import FastAPI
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