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
      "title": "Точное название на русском",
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
1. ЗАПРЕЩЕНО придумывать сюжет или подгонять факты фильма под запрос пользователя. Пиши в matching_details только то, что реально есть в фильме.
2. Если в запросе есть детали, которых нет в фильме, честно запиши их в mismatching_details и снизь confidence до "medium" или "low".
3. Если описание подходит под 2-3 фильма и уточнения ещё не было — укажи их, поставь "need_clarification": true и задай 1 короткий бытовой вопрос, который различит главных героев или ключевую деталь (например: "Герой был телеведущим или солдатом?", "Это мультфильм или игровое кино?"). Не спрашивай сухо про "жанр" или "сеттинг".
4. Если не знаешь ни одного подходящего фильма — верни "candidates": [].
5. Не пиши никакого текста до или после JSON."""


class LLMServiceError(Exception):
    pass


def _get_client() -> tuple[OpenAI, str]:
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL", "https://foundation-models.api.cloud.ru/v1")
    model = os.getenv("LLM_MODEL", "GigaChat/GigaChat-4-708B-A41")

    if not api_key:
        raise LLMServiceError("Не задан LLM_API_KEY")

    return OpenAI(api_key=api_key, base_url=base_url, timeout=20.0), model


def ask_llm(description: str, clarification: str | None = None) -> LLMResponse:
    client, model = _get_client()

    user_message = f"Описание сюжета: {description}"
    if clarification:
        user_message += f"\nУточнение от пользователя: {clarification}"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.1,
        )
        raw_content = response.choices[0].message.content or ""

        start_idx = raw_content.find("{")
        end_idx = raw_content.rfind("}")
        if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
            raise LLMServiceError("В ответе модели не найден JSON-объект")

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
        "Может ли этот фильм быть тем, что ищет пользователь (нет ли явного противоречия по жанру или сюжету)? "
        "Ответь одним словом: YES или NO."
    )
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=10,
        )
        answer = (response.choices[0].message.content or "").strip().upper()
        return "NO" not in answer
    except (OpenAIError, httpx.HTTPError):
        return True
