"""Модульные тесты для логики поиска фильмов search_movie с подставными ответами API."""

from unittest.mock import patch

from llm_client import LLMServiceError
from schemas import LLMResponse, MovieCandidate
from search import search_movie


def _fake_catalog(title: str, year: int | None) -> dict | None:
    """Имитирует поиск карточки фильма в локальном тестовом каталоге.

    Args:
        title: Название фильма для поиска.
        year: Ожидаемый год выхода фильма или None.

    Returns:
        Словарь с данными карточки фильма (title, year, url, description)
        или None, если совпадение не найдено.
    """
    db = {
        ("грань будущего", 2014): {
            "title": "Грань будущего",
            "year": 2014,
            "url": "https://www.kinopoisk.ru/film/505851",
            "description": "Солдат сражается с пришельцами и попадает во временную петлю.",
        },
        ("день сурка", 1993): {
            "title": "День сурка",
            "year": 1993,
            "url": "https://www.kinopoisk.ru/film/527",
            "description": "Телеведущий застрял в одном дне в маленьком городке.",
        },
    }
    if year is not None:
        return db.get((title.lower(), year))
    for (db_title, _), card in db.items():
        if db_title == title.lower():
            return card
    return None


@patch("search.verify_movie_match", return_value=True)
@patch("search.ask_llm")
def test_search_movie_found_immediately(mock_ask_llm, mock_verify) -> None:
    """Проверяет мгновенное нахождение одного фильма при высокой уверенности модели.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.
        mock_verify: Мок-объект функции верификации совпадения аннотации.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="Грань будущего",
                year=2014,
                confidence="high",
                matching_details="Солдат переживает один и тот же день боя с пришельцами.",
                mismatching_details=None,
            )
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question=None,
    )

    result = search_movie(
        "Солдат умирает в бою и снова просыпается", lookup_fn=_fake_catalog
    )

    assert result["status"] == "found"
    assert result["movie"]["title"] == "Грань будущего"
    assert result["movie"]["year"] == 2014
    mock_verify.assert_called_once()


@patch("search.ask_llm")
def test_search_movie_clarification_needed_due_to_doubts(mock_ask_llm) -> None:
    """Проверяет запрос уточнения у пользователя при низкой уверенности или несовпадениях.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="День сурка",
                year=1993,
                confidence="low",
                matching_details="Герой проживает один день.",
                mismatching_details="В запросе не указана профессия героя.",
            )
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question="Герой был телеведущим или солдатом?",
    )

    result = search_movie(
        "Мужчина снова и снова проживает один день", lookup_fn=_fake_catalog
    )

    assert result["status"] == "clarify"
    assert result["question"] == "Герой был телеведущим или солдатом?"


@patch("search.verify_movie_match", return_value=True)
@patch("search.ask_llm")
def test_search_movie_found_after_clarification(mock_ask_llm, mock_verify) -> None:
    """Проверяет успешный поиск фильма после получения ответа пользователя на уточнение.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.
        mock_verify: Мок-объект функции верификации совпадения аннотации.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="Грань будущего",
                year=2014,
                confidence="high",
                matching_details="Главный герой — солдат, попавший во временную петлю.",
                mismatching_details=None,
            )
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question=None,
    )

    result = search_movie(
        "Мужчина снова и снова проживает один день",
        clarification="Солдатом",
        lookup_fn=_fake_catalog,
    )

    assert result["status"] == "found"
    assert result["movie"]["title"] == "Грань будущего"
    mock_ask_llm.assert_called_once_with(
        "Мужчина снова и снова проживает один день", "Солдатом", None
    )
    mock_verify.assert_called_once()


@patch("search.verify_movie_match", return_value=True)
@patch("search.ask_llm")
def test_search_movie_multiple_confirmed(mock_ask_llm, mock_verify) -> None:
    """Проверяет возврат списка фильмов при подтверждении нескольких вариантов.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.
        mock_verify: Мок-объект функции верификации совпадения аннотации.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="День сурка",
                year=1993,
                confidence="medium",
                matching_details="Временная петля.",
                mismatching_details=None,
            ),
            MovieCandidate(
                title="Грань будущего",
                year=2014,
                confidence="medium",
                matching_details="Временная петля.",
                mismatching_details=None,
            ),
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question=None,
    )

    result = search_movie(
        "Фильм про временную петлю",
        clarification="Не помню профессию",
        lookup_fn=_fake_catalog,
    )

    assert result["status"] == "multiple"
    assert len(result["movies"]) == 2
    assert mock_verify.call_count == 2


@patch("search.verify_movie_match", return_value=False)
@patch("search.ask_llm")
def test_search_movie_rejected_by_verification(mock_ask_llm, mock_verify) -> None:
    """Проверяет отклонение кандидата при несоответствии аннотации из каталога.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.
        mock_verify: Мок-объект функции верификации совпадения аннотации.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="День сурка",
                year=1993,
                confidence="high",
                matching_details="Временная петля.",
                mismatching_details=None,
            )
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question=None,
    )

    result = search_movie("Космический хоррор про пришельцев", lookup_fn=_fake_catalog)

    assert result["status"] == "not_found"
    mock_verify.assert_called_once()


@patch("search.ask_llm")
def test_search_movie_hybrid_keyword_fallback(mock_ask_llm) -> None:
    """Проверяет срабатывание гибридного поиска по ключевым словам при пустом списке кандидатов.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[],
        search_keywords=["Грань будущего"],
        need_clarification=False,
        clarifying_question=None,
    )

    result = search_movie(
        "Фильм с Томом Крузом про петлю времени",
        lookup_fn=_fake_catalog,
        enable_verification=False,
    )

    assert result["status"] == "found"
    assert result["movie"]["title"] == "Грань будущего"


@patch("search.ask_llm", side_effect=LLMServiceError("Таймаут соединения"))
def test_search_movie_llm_error(mock_ask_llm) -> None:
    """Проверяет возврат статуса ошибки при сбое сервиса языковой модели.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.

    Returns:
        None.
    """
    result = search_movie("Любое описание", lookup_fn=_fake_catalog)

    assert result["status"] == "error"
    assert "Таймаут соединения" in result["message"]


@patch("search.ask_llm")
def test_search_movie_catalog_error(mock_ask_llm) -> None:
    """Проверяет обработку исключения при недоступности внешнего каталога фильмов.

    Args:
        mock_ask_llm: Мок-объект функции обращения к языковой модели.

    Returns:
        None.
    """
    mock_ask_llm.return_value = LLMResponse(
        candidates=[
            MovieCandidate(
                title="Грань будущего",
                year=2014,
                confidence="high",
                matching_details="Совпадает",
                mismatching_details=None,
            )
        ],
        search_keywords=[],
        need_clarification=False,
        clarifying_question=None,
    )

    def broken_catalog(title: str, year: int | None) -> dict | None:
        """Имитирует сбой внешнего API каталога фильмов.

        Args:
            title: Название фильма.
            year: Год выхода фильма.

        Returns:
            None.

        Raises:
            RuntimeError: Всегда выбрасывает ошибку для проверки обработки сбоев.
        """
        raise RuntimeError("API Кинопоиска упал")

    result = search_movie("Описание", lookup_fn=broken_catalog)

    assert result["status"] == "error"
    assert "Ошибка при обращении к каталогу фильмов" in result["message"]
