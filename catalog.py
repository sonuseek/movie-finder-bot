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


def lookup_movie(title: str, year: int | None) -> dict | None:
    query = title.strip().casefold()

    for film in search_by_title(title):
        if year is not None and str(film.get("year")) != str(year):
            continue

        names = (film.get("nameRu"), film.get("nameEn"))
        if any(
            isinstance(name, str) and name.strip().casefold() == query for name in names
        ):
            return film

    return None


def lookup_catalog_movie(title: str, year: int | None) -> dict | None:
    film = lookup_movie(title, year)
    if film is None:
        return None

    film_id = str(film.get("filmId", ""))
    catalog_year = str(film.get("year", ""))

    return {
        "title": film.get("nameRu") or film.get("nameEn") or title,
        "year": int(catalog_year) if catalog_year.isdecimal() else year,
        "url": f"https://www.kinopoisk.ru/film/{film_id}/"
        if film_id.isdecimal()
        else "",
        "description": film.get("description"),
    }


if __name__ == "__main__":
    load_dotenv()
    print(lookup_movie("День сурка", 1900))
