from collections.abc import Callable

from dotenv import load_dotenv

from llm_client import LLMServiceError, ask_llm, verify_movie_match


def _mock_lookup_movie(title: str, year: int | None) -> dict | None:
    fake_db = {
        ("день сурка", 1993): {
            "title": "День сурка",
            "year": 1993,
            "url": "https://kinopoisk.ru",
            "description": (
                "Телевизионный комментатор Фил Коннорс приезжает в маленький городок "
                "Панксатони на празднование Дня сурка и попадает во временную петлю."
            ),
        },
        ("грань будущего", 2014): {
            "title": "Грань будущего",
            "year": 2014,
            "url": "https://kinopoisk.ru",
            "description": (
                "В недалёком будущем раса инопланетян вторгается на Землю. Майор Уильям Кейдж "
                "погибает в бою, но просыпается снова в начале того же дня."
            ),
        },
    }
    key = (title.lower().strip(), year)
    if key in fake_db:
        return fake_db[key]
    if year is None:
        for (db_title, _), card in fake_db.items():
            if db_title == title.lower().strip():
                return card
    return None


def search_movie(
    description: str,
    clarification: str | None = None,
    lookup_fn: Callable[[str, int | None], dict | None] = _mock_lookup_movie,
    enable_verification: bool = True,
) -> dict:
    try:
        llm_result = ask_llm(description, clarification)
    except LLMServiceError as exc:
        return {"status": "error", "message": str(exc)}

    full_query = (
        f"{description}. Уточнение: {clarification}" if clarification else description
    )

    has_doubts = False
    if llm_result.candidates:
        top = llm_result.candidates[0]
        if top.confidence == "low" or bool(top.mismatching_details):
            has_doubts = True

    if (
        (llm_result.need_clarification or has_doubts)
        and clarification is None
        and llm_result.clarifying_question
    ):
        return {"status": "clarify", "question": llm_result.clarifying_question}

    confirmed_movies: list[dict] = []
    for candidate in llm_result.candidates:
        try:
            card = lookup_fn(candidate.title, candidate.year)
        except Exception:  # noqa: BLE001
            return {
                "status": "error",
                "message": "Ошибка при обращении к каталогу фильмов. Попробуйте позже.",
            }

        if card is not None:
            if enable_verification and not verify_movie_match(
                full_query, card["title"], card.get("description")
            ):
                continue

            confirmed_movies.append(
                {
                    "title": card["title"],
                    "year": card["year"],
                    "url": card.get("url", ""),
                    "description": card.get("description"),
                    "reason": candidate.matching_details,
                    "confidence": candidate.confidence,
                }
            )

    if not confirmed_movies and llm_result.search_keywords:
        for keyword in llm_result.search_keywords:
            try:
                card = lookup_fn(keyword, None)
            except Exception:  # noqa: BLE001
                return {
                    "status": "error",
                    "message": "Ошибка при обращении к каталогу фильмов. Попробуйте позже.",
                }

            if card is not None:
                confirmed_movies.append(
                    {
                        "title": card["title"],
                        "year": card["year"],
                        "url": card.get("url", ""),
                        "description": card.get("description"),
                        "reason": f"Найдено по ключевому запросу: {keyword}",
                        "confidence": "medium",
                    }
                )

    if len(confirmed_movies) == 0:
        return {"status": "not_found"}

    if len(confirmed_movies) == 1:
        return {"status": "found", "movie": confirmed_movies[0]}

    return {"status": "multiple", "movies": confirmed_movies}


if __name__ == "__main__":
    load_dotenv()
    desc = "Мужчина снова и снова проживает один день"
    print("Запрос 1:", desc)
    res1 = search_movie(desc)
    print("Ответ 1:", res1)

    if res1["status"] == "clarify":
        ans = "Солдатом"
        print("\nУточнение:", ans)
        res2 = search_movie(desc, clarification=ans)
        print("Ответ 2:", res2)
