"""Telegram-бот для поиска фильмов по описанию сюжета с поддержкой уточняющих вопросов."""

import asyncio
import html
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from catalog import lookup_catalog_movie
from search import search_movie


def _format_movie_card(movie: dict) -> str:
    """Форматирует карточку найденного фильма в HTML-сообщение для Telegram."""
    title = html.escape(movie["title"])

    if movie.get("year"):
        title += f" ({movie['year']})"

    lines = [f"🎬 <b>{title}</b>"]

    if movie.get("reason"):
        reason = html.escape(movie["reason"])
        lines.extend(
            [
                "",
                "<b>Почему подходит:</b>",
                reason,
            ]
        )

    if movie.get("description"):
        desc = movie["description"]

        if len(desc) > 350:
            desc = desc[:347] + "..."

        desc = html.escape(desc)

        lines.extend(
            [
                "",
                "📝 <b>Аннотация:</b>",
                desc,
            ]
        )

    if movie.get("url"):
        lines.extend(
            [
                "",
                f'🔗 <a href="{movie["url"]}">Открыть на Кинопоиске</a>',
            ]
        )

    return "\n".join(lines)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обрабатывает команду /start, сбрасывает состояние диалога и приветствует пользователя."""
    if context.user_data is not None:
        context.user_data.clear()

    message = update.effective_message

    if message is not None:
        await message.reply_text(
            "<b>Привет!</b>\n\n"
            "Опиши сцену, персонажей или сюжет фильма, который хочешь найти.\n\n"
            "Чтобы начать поиск заново — отправь <b>/cancel</b>",
            parse_mode=ParseMode.HTML,
        )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обрабатывает команду /cancel и очищает сохранённый контекст поиска."""
    if context.user_data is not None:
        context.user_data.clear()

    message = update.effective_message

    if message is not None:
        await message.reply_text(
            "<b>Поиск отменён</b>\n\nОпиши новый фильм!",
            parse_mode=ParseMode.HTML,
        )


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обрабатывает текстовые описания и ответы пользователя на уточняющие вопросы."""
    message = update.effective_message
    memory = context.user_data

    if message is None or message.text is None or memory is None:
        return

    text = message.text.strip()

    if not text:
        return

    await message.chat.send_action(ChatAction.TYPING)

    saved_description = memory.get("description")
    saved_question = memory.get("question")
    saved_candidates = memory.get("candidates")

    description = saved_description or text

    clarification = (
        f"Вопрос бота: {saved_question} Ответ пользователя: {text}"
        if saved_description
        else None
    )

    result = await asyncio.to_thread(
        search_movie,
        description,
        clarification,
        lookup_fn=lookup_catalog_movie,
        previous_candidates=saved_candidates,
    )

    status = result["status"]

    if status == "clarify":
        memory["description"] = description
        memory["question"] = result["question"]
        memory["candidates"] = result.get("candidates")

        await message.reply_text(
            f"<b>Нужно небольшое уточнение:</b>\n\n{html.escape(result['question'])}",
            parse_mode=ParseMode.HTML,
        )
        return

    memory.pop("description", None)
    memory.pop("question", None)
    memory.pop("candidates", None)

    if status == "error":
        await message.reply_text(
            "Не удалось выполнить поиск.\nПопробуй позже.",
            parse_mode=ParseMode.HTML,
        )
        return

    movies = [result["movie"]] if status == "found" else result.get("movies", [])

    if not movies:
        await message.reply_text(
            "😔 <b>Фильм не найден</b>\n\nПопробуй добавить больше деталей сюжета.",
            parse_mode=ParseMode.HTML,
        )
        return

    answer = "\n\n━━━━━━━━━━━━━━━━━━\n\n".join(
        _format_movie_card(movie) for movie in movies
    )

    await message.reply_text(
        answer,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=False,
    )


def main() -> None:
    """Точка входа для запуска Telegram-бота в режиме long polling."""
    load_dotenv()

    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    print("Запускаю бота")

    app.run_polling()


if __name__ == "__main__":
    main()
