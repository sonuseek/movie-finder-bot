from pydantic import BaseModel, Field


class MovieCandidate(BaseModel):
    title: str = Field(description="Точное название фильма на русском языке")
    year: int | None = Field(
        default=None, description="Год выхода фильма, если известен"
    )
    reason: str = Field(
        description="Короткая деталь (1 предложение), связывающая фильм с описанием"
    )


class LLMResponse(BaseModel):
    candidates: list[MovieCandidate] = Field(
        default_factory=list,
        description="Список от 1 до 3 наиболее вероятных фильмов-кандидатов",
    )
    need_clarification: bool = Field(
        description="True, если описание подходит под несколько разных фильмов и нужно задать вопрос"
    )
    clarifying_question: str | None = Field(
        default=None,
        description="Один конкретный вопрос, помогающий различить кандидатов (если need_clarification=True)",
    )