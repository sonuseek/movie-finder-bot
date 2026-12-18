import json
import os

import httpx
from openai import APIError, APITimeoutError, OpenAI, OpenAIError
from pydantic import ValidationError

from schemas import LLMResponse

SYSTEM_PROMPT = """Ты — строгий эксперт по кино. Пользователь описывает сюжет, сцену или персонажа фильма.
Верни ответ СТРОГО в формате JSON по схеме:
{
  "candidates": [
    {
      "title": "Официальное название в российском прокате",
      "year": 2014,
      "confidence": "high",
      "matching_details": "Факты о фильме, совпадающие с описанием",
      "mismatching_details": "Что в запросе НЕ сходится с фильмом (или null)"
    }
  ],
  "search_keywords": ["Имя персонажа или актёра, если упомянуты"],
  "need_clarification": true,
  "clarifying_question": "Один конкретный вопрос для различения кандидатов (или null)"
}

ЖЁСТКИЕ ПРАВИЛА:
1. Пиши только ОФИЦИАЛЬНЫЕ названия фильмов в российском прокате (например, «День сурка», а не дословный перевод). ЗАПРЕЩЕНО придумывать названия и сюжет.
2. Если в запросе есть детали, которых нет в фильме, честно запиши их в mismatching_details и снизь confidence до "medium" или "low".
3. Если описание подходит под 2-3 известных фильма (например, временная петля) и уточнения ещё не было — обязательно укажи их все, поставь "need_clarification": true и задай 1 короткий вопрос про ключевую деталь сюжета, профессию героя или врагов (например: "Герой воюет с пришельцами, расследует теракт или застрял на празднике?"). Запрещено спрашивать про абстрактный жанр или сеттинг.
4. Если уточнение от пользователя УЖЕ получено — выбери и верни только ОДИН наиболее подходящий фильм в "candidates" и поставь "need_clarification": false.
5. Если не знаешь ни одного подходящего фильма — верни "candidates": [].
6. Не пиши никакого текста до или после JSON."""


class LLMServiceError(Exception):
    pass


def _get_client() -> tuple[OpenAI, str]:
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    model = os.getenv("LLM_MODEL", "qwen/qwen3.8-27b")

    if not api_key:
        raise LLMServiceError("Не задан LLM_API_KEY")

    return OpenAI(api_key=api_key, base_url=base_url, timeout=10.0), model


def ask_llm(description: str, clarification: str | None = None) -> LLMResponse:
    client, model = _get_client()

    user_message = f"{SYSTEM_PROMPT}\n\nОписание сюжета: {description}"
    if clarification:
        user_message += f"\nУточнение от пользователя: {clarification}"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": user_message}],
            temperature=0.1,
            max_tokens=700,
        )
        raw_content = response.choices[0].message.content or ""

        start_idx = raw_content.find("{")
        end_idx = raw_content.rfind("}")
        if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
            raise LLMServiceError(
                f"В ответе модели не найден JSON-объект (ответ: {raw_content[:150]!r})"
            )

        data = json.loads(raw_content[start_idx : end_idx + 1])
        return LLMResponse.model_validate(data)

    except (APIError, APITimeoutError) as exc:
        raise LLMServiceError(f"Ошибка сети или API модели: {exc}") from exc
    except (json.JSONDecodeError, ValidationError, KeyError, IndexError) as exc:
        raise LLMServiceError(f"Модель вернула некорректный формат: {exc}") from exc


def verify_movie_match(
    user_query: str, movie_title: str, catalog_description: str | None
) -> bool:
    if not catalog_description:
        return True

    client, model = _get_client()
    prompt = (
        f"Запрос пользователя: «{user_query}».\n"
        f"Найденный фильм: «{movie_title}».\n"
        f"Официальная аннотация: «{catalog_description}».\n"
        "Есть ли между запросом пользователя и фильмом ЯВНОЕ противоречие по жанру или сюжету? "
        "Если фильм подходит или может подходить — ответь YES. Ответь NO только при полном несовпадении. "
        "Ответь одним словом: YES или NO."
    )
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=20,
        )
        print(response)
        answer = (response.choices[0].message.content or "").strip().upper()
        return "NO" not in answer
    except (OpenAIError, httpx.HTTPError):
        return True
