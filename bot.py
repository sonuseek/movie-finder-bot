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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is not None:
        await message.reply_text("Привет! Опиши сцену из фильма, который хочешь найти.")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is not None and message.text is not None:
        if context.user_data is None:
            return
        if "description" not in context.user_data:
            context.user_data["description"] = message.text
            await message.reply_text("Герой был телеведущим или солдатом?")
            return
        await message.reply_text("Тестовый результат: Грань будущего (2014)")
        del context.user_data["description"]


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
