"""Pydantic-схемы для валидации структурированных ответов от LLM."""

from typing import Literal

from pydantic import BaseModel, Field


class MovieCandidate(BaseModel):
    """Модель одного фильма-кандидата, предложенного языковой моделью."""

    title: str = Field(description="Точное название фильма на русском языке")
    year: int | None = Field(
        default=None, description="Год выхода фильма, если известен"
    )
    confidence: Literal["high", "medium", "low"] = Field(
        description="high — точное совпадение, medium — подходит частично, low — слабая догадка"
    )
    matching_details: str = Field(
        description="Только реальные факты о фильме, которые совпадают с запросом"
    )
    mismatching_details: str | None = Field(
        default=None,
        description="Детали из запроса пользователя, которые противоречат этому фильму или вызывают сомнения",
    )


class LLMResponse(BaseModel):
    """Полная структура ответа LLM со списком кандидатов и уточняющим вопросом."""

    candidates: list[MovieCandidate] = Field(
        default_factory=list,
        description="От 1 до 3 наиболее вероятных фильмов-кандидатов",
    )
    search_keywords: list[str] = Field(
        default_factory=list,
        description="Имена персонажей, актёров или редкие слова из запроса для прямого поиска в каталоге",
    )
    need_clarification: bool = Field(
        description="True, если описание подходит под несколько фильмов или есть сомнения"
    )
    clarifying_question: str | None = Field(
        default=None,
        description="Один конкретный вопрос, помогающий различить кандидатов",
    )
