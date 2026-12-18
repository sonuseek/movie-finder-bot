import os

import httpx

API_BASE_URL = "https://kinopoiskapiunofficial.tech"
SEARCH_ENDPOINT = f"{API_BASE_URL}/api/v2.1/films/search-by-keyword"
KP_FILM_BASE = "https://kinopoisk.ru"


def search_by_title(title: str) -> list:
    response = httpx.get(
        SEARCH_ENDPOINT,
        params={"keyword": title, "page": 1},
        headers={"X-API-KEY": os.environ["KINOPOISK_API_KEY"]},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["films"]


def _normalize(text: str) -> str:
    return text.strip().casefold().replace("ё", "е")


def lookup_movie(title: str, year: int | None) -> dict | None:
    films = search_by_title(title)
    if not films:
        return None

    query = _normalize(title)

    if year is not None:
        for film in films:
            film_year_str = str(film.get("year", ""))
            if film_year_str.isdigit() and abs(int(film_year_str) - year) <= 1:
                names = (film.get("nameRu"), film.get("nameEn"))
                if any(
                    isinstance(name, str) and _normalize(name) == query
                    for name in names
                ):
                    return film

    for film in films:
        names = (film.get("nameRu"), film.get("nameEn"))
        if any(isinstance(name, str) and _normalize(name) == query for name in names):
            return film

    if year is not None:
        for film in films:
            film_year_str = str(film.get("year", ""))
            if film_year_str.isdigit() and abs(int(film_year_str) - year) <= 1:
                names = (film.get("nameRu"), film.get("nameEn"))
                if any(
                    isinstance(name, str)
                    and (query in _normalize(name) or _normalize(name) in query)
                    for name in names
                ):
                    return film

    if year is None:
        return films[0]

    return None


def lookup_catalog_movie(title: str, year: int | None) -> dict | None:
    film = lookup_movie(title, year)
    if film is None:
        return None

    film_id = str(film.get("filmId", ""))
    catalog_year = str(film.get("year", ""))

    print(film)
    return {
        "title": film.get("nameRu") or film.get("nameEn") or title,
        "year": int(catalog_year) if catalog_year.isdecimal() else year,
        "url": f"https://www.kinopoisk.ru/film/{film_id}"
        if film_id.isdecimal()
        else "",
        "description": film.get("description"),
    }
