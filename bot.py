import os
import sqlite3
import logging

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "7217169993"))
DB_PATH = os.getenv("DB_PATH", "mizhnamy.sqlite3")

# Тимчасово зберігаємо, який тип звернення обрала людина
user_states = {}
admin_reply_targets = {}

MENU = [
    ["📝 Розповісти свою історію"],
    ["💬 Запитати психолога"],
    ["🫂 Мені потрібна підтримка"],
    ["🤍 Про проєкт"],
]

keyboard = ReplyKeyboardMarkup(
    MENU,
    resize_keyboard=True
)


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def save_submission(user_id, kind, message):
    with sqlite3.connect(DB_PATH) as db:
        cursor = db.execute(
            "INSERT INTO submissions (user_id, kind, message) VALUES (?, ?, ?)",
            (user_id, kind, message)
        )
        return cursor.lastrowid


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_states.pop(update.effective_user.id, None)

    text = (
        "Привіт. Радий, що ти тут 🤍\n\n"
        "Іноді буває непросто розповісти комусь про те, "
        "що відбувається всередині. Тут можна говорити відверто, "
        "ставити запитання або просто поділитися тим, що наболіло.\n\n"
        "Без осуду. Твоє звернення не буде опубліковане "
        "без окремої згоди на конкретний текст.\n\n"
        "З чого хочеш почати?"
    )

    await update.message.reply_text(text, reply_markup=keyboard)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_states.pop(update.effective_user.id, None)
    await update.message.reply_text(
        "Добре, зупинили. Якщо захочеш повернутися — я тут 🤍",
        reply_markup=keyboard
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()

    # Якщо адміністратор натиснув «Відповісти»,
    # наступне його повідомлення піде відповідному користувачу.
    if user.id == ADMIN_ID and user.id in admin_reply_targets:
        target_id = admin_reply_targets.pop(user.id)
        try:
            await context.bot.send_message(
                chat_id=target_id,
                text="Відповідь від команди «Між нами» 🤍\n\n" + text
            )
            await update.message.reply_text("Відповідь надіслано.")
        except Exception:
            await update.message.reply_text(
                "Не вдалося надіслати відповідь. Можливо, людина заблокувала бота."
            )
        return

    if text == "🤍 Про проєкт":
        await update.message.reply_text(
            "«Між нами» — простір, де можна поділитися переживаннями, "
            "поставити запитання та почути підтримку.\n\n"
            "Ми бережно ставимося до звернень. Історії не публікуються "
            "без окремої згоди автора на остаточний текст.\n\n"
            "Бот не є службою екстреної допомоги. Якщо тобі або комусь "
            "поруч загрожує небезпека, звернися до екстрених служб "
            "або до людини, якій довіряєш.",
            reply_markup=keyboard
        )
        return

    choices = {
        "📝 Розповісти свою історію": (
            "історія",
            "Можеш написати свою історію своїми словами. Не поспішай.\n\n"
            "Твоє повідомлення побачить адміністратор проєкту. "
            "Ми не опублікуємо його без окремої згоди на конкретний "
            "відредагований текст.\n\n"
            "Надсилаючи повідомлення, ти погоджуєшся передати його "
            "адміністратору для розгляду."
        ),
        "💬 Запитати психолога": (
            "запитання",
            "Напиши своє запитання. Ми передамо його на розгляд "
            "і відповімо, щойно матимемо можливість.\n\n"
            "Будь ласка, не додавай адреси, паролі чи інші особисті дані."
        ),
        "🫂 Мені потрібна підтримка": (
            "підтримка",
            "Розкажи, що сталося і що зараз найбільше турбує. "
            "Ми уважно прочитаємо твоє повідомлення.\n\n"
            "Важливо: бот не працює як цілодобова кризова служба "
            "і відповідь може бути не миттєвою. Якщо ти зараз у "
            "небезпеці, звернися до екстрених служб або до близької людини."
        ),
    }

    if text in choices:
        kind, prompt = choices[text]
        user_states[user.id] = kind
        await update.message.reply_text(
            prompt + "\n\nЩоб скасувати, напиши /cancel."
        )
        return

    if user.id in user_states:
        kind = user_states.pop(user.id)
        submission_id = save_submission(user.id, kind, text)

        await update.message.reply_text(
            "Дякую, твоє повідомлення отримано 🤍\n"
            "Ми передали його адміністратору. Відповідь може зайняти час.",
            reply_markup=keyboard
        )

        buttons = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "↩️ Відповісти",
                callback_data=f"reply:{submission_id}"
            ),
            InlineKeyboardButton(
                "Закрити",
                callback_data=f"close:{submission_id}"
            )
        ]])

        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"Нове звернення №{submission_id}\n"
                    f"Тип: {kind}\n"
                    f"ID автора для відповіді: {user.id}\n\n"
                    f"Текст:\n{text}"
                ),
                reply_markup=buttons
            )
        except Exception:
            logging.exception("Не вдалося повідомити адміністратора")
        return

    await update.message.reply_text(
        "Обери, будь ласка, один із пунктів меню 🤍",
        reply_markup=keyboard
    )


async def admin_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("Ця дія доступна лише адміністратору.", show_alert=True)
        return

    action, submission_id = query.data.split(":")
    with sqlite3.connect(DB_PATH) as db:
        row = db.execute(
            "SELECT user_id FROM submissions WHERE id = ?",
            (int(submission_id),)
        ).fetchone()

    if not row:
        await query.message.reply_text("Звернення не знайдено.")
        return

    target_id = row[0]

    if action == "reply":
        admin_reply_targets[ADMIN_ID] = target_id
        await query.message.reply_text(
            "Напиши відповідь одним повідомленням. "
            "Я передам її автору звернення."
        )
    elif action == "close":
        await query.message.reply_text(
            f"Звернення №{submission_id} закрито."
        )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("Не задано змінну середовища BOT_TOKEN")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(admin_buttons))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    print("Бот «Між нами» запущено")
    app.run_polling()


if __name__ == "__main__":
    main()
