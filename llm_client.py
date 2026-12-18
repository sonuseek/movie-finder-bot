"""Клиент для взаимодействия с языковой моделью (LLM) и верификации совпадений."""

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
3. Если описание КОРОТКОЕ и ОБЩЕЕ (например, «человек проживает один день снова и снова», «герой застрял во времени», «человек просыпается в прошлом») — это НЕ повод сразу возвращать один фильм. Под такие описания подходят как минимум 3-4 фильма (например, «День сурка», «Грань будущего», «50 первых поцелуев», «Исходный код»). Обязательно перечисли ВСЕХ подходящих кандидатов, поставь "need_clarification": true и задай вопрос, различающий их по ключевой детали: война/пришельцы, профессия героя, романтическая линия, место действия.
4. Если описание содержит УНИКАЛЬНУЮ деталь (имя персонажа, актёра, конкретное место, оружие, врагов) — можно вернуть один фильм с need_clarification: false.
5. Если не знаешь ни одного подходящего фильма — верни "candidates": [].
6. Не пиши никакого текста до или после JSON.
7. Не своди описание к одному жанровому шаблону. Перечисли ВСЕ уникальные детали запроса (оружие, враги, профессия, место действия, имена) и проверь, что кандидат совпадает хотя бы с большинством из них. Фильм, совпадающий только по общей идее (например, «петля времени»), но не по деталям, — не кандидат или кандидат с confidence "low".
8. Не называй при уточняющем вопросе название предположительного фильма. Спрашивай только детали, чтобы ТОЧНО отсеить других кандидатов.
9. Возвращай не более двух самых подходящих кандидатов."""


class LLMServiceError(Exception):
    """Исключение при сбое API языковой модели или невалидном формате её ответа."""


def _get_client() -> tuple[OpenAI, str]:
    """Инициализирует OpenAI-совместимый клиент и возвращает его вместе с именем модели."""
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL", "https://groq.com")
    model = os.getenv("LLM_MODEL", "qwen/qwen3.8-27b")

    if not api_key:
        raise LLMServiceError("Не задан LLM_API_KEY")

    return OpenAI(api_key=api_key, base_url=base_url, timeout=10.0), model


def ask_llm(
    description: str,
    clarification: str | None = None,
    previous_candidates: list[str] | None = None,
) -> LLMResponse:
    """Отправляет описание сюжета в LLM и возвращает провалидированный список кандидатов."""
    client, model = _get_client()

    user_message = f"{SYSTEM_PROMPT}\n\nОписание сюжета: {description}"
    if previous_candidates:
        candidates_str = ", ".join(previous_candidates)
        user_message += (
            f"\nРанее предложенные кандидаты: {candidates_str}. "
            "Выбери наиболее подходящий фильм СТРОГО из этого списка на основе ответа пользователя, не придумывай новые названия!"
        )
    if clarification:
        user_message += f"\nУточнение от пользователя: {clarification}"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": user_message}],
            temperature=0.1,
            max_tokens=1200,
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
    """Проверяет отсутствие явного противоречия между запросом и аннотацией из каталога."""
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
            max_tokens=100,
        )
        answer = (response.choices[0].message.content or "").strip().upper()
        return "NO" not in answer
    except (OpenAIError, httpx.HTTPError):
        return True
