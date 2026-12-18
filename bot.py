import asyncio
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from catalog import lookup_catalog_movie
from search import search_movie


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is not None:
        await message.reply_text("Привет! Опиши сцену из фильма, который хочешь найти.")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    memory = context.user_data
    if message is None or message.text is None or memory is None:
        return

    text = message.text.strip()
    if not text:
        return

    saved_description = memory.get("description")
    description = saved_description or text
    clarification = text if saved_description else None
    result = await asyncio.to_thread(
        search_movie,
        description,
        clarification,
        lookup_fn=lookup_catalog_movie,
    )

    status = result["status"]
    if status == "clarify":
        memory["description"] = description
        await message.reply_text(result["question"])
        return

    if status == "error":
        await message.reply_text("Не удалось выполнить поиск. Попробуй ещё раз.")
        return

    memory.pop("description", None)

    movies = [result["movie"]] if status == "found" else result.get("movies", [])
    titles = []
    for movie in movies:
        title = movie["title"]
        if movie.get("year"):
            title = f"{title} ({movie['year']})"
        if movie.get("url"):
            title = f"{title}\n{movie['url']}"
        titles.append(title)

    answer = "\n".join(titles) or "Фильм не найден. Попробуй добавить деталей."
    await message.reply_text(answer)


def main():
    load_dotenv()
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    print("Запускаю бота")
    app.run_polling()


if __name__ == "__main__":
    main()
