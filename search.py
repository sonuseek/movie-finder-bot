"""Основная логика поиска фильма по описанию с уточнениями и верификацией по каталогу."""

from collections.abc import Callable

from catalog import lookup_catalog_movie
from llm_client import LLMServiceError, ask_llm, verify_movie_match


def search_movie(
    description: str,
    clarification: str | None = None,
    lookup_fn: Callable[[str, int | None], dict | None] = lookup_catalog_movie,
    enable_verification: bool = True,
    previous_candidates: list[str] | None = None,
) -> dict:
    """Выполняет поиск фильма по описанию и необязательному уточнению пользователя."""
    try:
        llm_result = ask_llm(description, clarification, previous_candidates)
    except LLMServiceError as exc:
        print(f"[DEBUG] Ошибка LLM: {exc}")
        return {"status": "error", "message": str(exc)}

    print(
        f"[DEBUG] LLM вернула кандидатов: {[(c.title, c.year, c.confidence) for c in llm_result.candidates]}"
    )
    print(
        f"[DEBUG] need_clarification={llm_result.need_clarification}, question={llm_result.clarifying_question!r}"
    )

    full_query = (
        f"{description}. Уточнение: {clarification}" if clarification else description
    )

    has_doubts = False
    if llm_result.candidates:
        top = llm_result.candidates[0]
        if top.confidence == "low" or bool(top.mismatching_details):
            has_doubts = True
            print(
                f"[DEBUG] Есть сомнения у топ-кандидата: confidence={top.confidence}, mismatch={top.mismatching_details!r}"
            )

    if (
        (llm_result.need_clarification or has_doubts)
        and clarification is None
        and llm_result.clarifying_question
    ):
        candidates_list = [
            f"{c.title} ({c.year})" if c.year else c.title
            for c in llm_result.candidates
        ]
        print(
            f"[DEBUG] Возвращаем уточняющий вопрос пользователю. Кандидаты: {candidates_list}"
        )
        return {
            "status": "clarify",
            "question": llm_result.clarifying_question,
            "candidates": candidates_list,
        }

    confirmed_movies: list[dict] = []
    seen_urls: set[str] = set()

    for candidate in llm_result.candidates:
        if clarification is not None and candidate.confidence == "low":
            print(
                f"[DEBUG] Отброшен слабый кандидат после уточнения: {candidate.title}"
            )
            continue

        try:
            card = lookup_fn(candidate.title, candidate.year)
        except Exception as exc:  # noqa: BLE001
            print(f"[DEBUG] Ошибка каталога при поиске '{candidate.title}': {exc}")
            return {
                "status": "error",
                "message": "Ошибка при обращении к каталогу фильмов. Попробуйте позже.",
            }

        if card is None:
            print(f"[DEBUG] Каталог НЕ нашёл: {candidate.title} ({candidate.year})")
            continue

        print(
            f"[DEBUG] Каталог нашёл: {card['title']} ({card['year']}) -> {card.get('url')}"
        )

        url = card.get("url", "")
        if url and url in seen_urls:
            print(f"[DEBUG] Пропущен дубликат по URL: {url}")
            continue

        if enable_verification and not verify_movie_match(
            full_query, card["title"], card.get("description")
        ):
            print(
                f"[DEBUG] Верификация ОТКЛОНИЛА: {card['title']} (аннотация: {card.get('description')!r})"
            )
            continue

        if url:
            seen_urls.add(url)

        confirmed_movies.append(
            {
                "title": card["title"],
                "year": card["year"],
                "url": url,
                "description": card.get("description"),
                "reason": candidate.matching_details,
                "confidence": candidate.confidence,
            }
        )

    if clarification is None and not confirmed_movies and llm_result.search_keywords:
        print(
            f"[DEBUG] Запускаем гибридный поиск по ключевым словам: {llm_result.search_keywords}"
        )
        for keyword in llm_result.search_keywords:
            try:
                card = lookup_fn(keyword, None)
            except Exception as exc:  # noqa: BLE001
                print(f"[DEBUG] Ошибка каталога по ключу '{keyword}': {exc}")
                return {
                    "status": "error",
                    "message": "Ошибка при обращении к каталогу фильмов. Попробуйте позже.",
                }

            if card is None:
                print(f"[DEBUG] Гибридный поиск не нашёл по ключу: {keyword}")
                continue

            if enable_verification and not verify_movie_match(
                full_query, card["title"], card.get("description")
            ):
                print(f"[DEBUG] Гибридный поиск: верификация отклонила {card['title']}")
                continue

            url = card.get("url", "")
            if url and url in seen_urls:
                continue
            if url:
                seen_urls.add(url)

            print(f"[DEBUG] Гибридный поиск НАШЁЛ: {card['title']} ({card['year']})")
            confirmed_movies.append(
                {
                    "title": card["title"],
                    "year": card["year"],
                    "url": url,
                    "description": card.get("description"),
                    "reason": f"Найдено по ключевому запросу: {keyword}",
                    "confidence": "medium",
                }
            )

    if len(confirmed_movies) == 0:
        print("[DEBUG] Итог: not_found")
        return {"status": "not_found"}

    if len(confirmed_movies) == 1:
        print(f"[DEBUG] Итог: found -> {confirmed_movies[0]['title']}")
        return {"status": "found", "movie": confirmed_movies[0]}

    print(f"[DEBUG] Итог: multiple -> {[m['title'] for m in confirmed_movies]}")
    return {"status": "multiple", "movies": confirmed_movies}
