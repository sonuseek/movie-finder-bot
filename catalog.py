import os

import httpx
from dotenv import load_dotenv


def search_by_title(title: str) -> list:
    response = httpx.get(
        "https://kinopoiskapiunofficial.tech/api/v2.1/films/search-by-keyword",
        params={"keyword": title, "page": 1},
        headers={"X-API-KEY": os.environ["KINOPOISK_API_KEY"]},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["films"]


def lookup_movie(title: str, year: int) -> dict | None:
    for film in search_by_title(title):
        if film.get("nameRu") == title and film.get("year") == str(year):
            return film
    return None


if __name__ == "__main__":
    load_dotenv()
    print(lookup_movie("День сурка", 1900))
