"""Модуль поиска и получения карточек фильмов через Kinopoisk Unofficial API."""

import os

import httpx

API_BASE_URL = "https://kinopoiskapiunofficial.tech"
SEARCH_ENDPOINT = f"{API_BASE_URL}/api/v2.1/films/search-by-keyword"
KP_FILM_BASE = "https://www.kinopoisk.ru"


def _normalize(text: str) -> str:
    """Приводит строку к нижнему регистру и заменяет «ё» на «е» для точного сравнения."""
    return text.strip().casefold().replace("ё", "е")


def search_by_title(title: str) -> list:
    """Выполняет поисковый запрос в API Кинопоиска по ключевому слову."""
    response = httpx.get(
        SEARCH_ENDPOINT,
        params={"keyword": title, "page": 1},
        headers={"X-API-KEY": os.environ["KINOPOISK_API_KEY"]},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["films"]


def lookup_movie(title: str, year: int | None) -> dict | None:
    """Ищет сырую карточку фильма в каталоге с учётом названия и допуска по году (±1 год)."""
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
    """Возвращает стандартизированную карточку фильма (название, год, ссылка, описание)."""
    film = lookup_movie(title, year)
    if film is None:
        return None

    film_id = str(film.get("filmId", ""))
    catalog_year = str(film.get("year", ""))

    return {
        "title": film.get("nameRu") or film.get("nameEn") or title,
        "year": int(catalog_year) if catalog_year.isdecimal() else year,
        "url": f"{KP_FILM_BASE}/film/{film_id}/" if film_id.isdecimal() else "",
        "description": film.get("description"),
    }
