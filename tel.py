import os
import tempfile
from pathlib import Path
import json
import telebot
from dotenv import load_dotenv
from main import run_turn, conversations

load_dotenv()

bot = telebot.TeleBot(token=os.environ["token"], threaded=False)

CALENDARS = json.loads(os.environ["ALLOWED_CAL_IDS"])

def get_calendar_id(message):
    return CALENDARS[str(message.from_user.id)]


def allowed(message):
    return message.chat.type == "private" and int(message.from_user.id) in CALENDARS

def send(chat_id, text):

    if text is None:
        text = "empty reply"

    bot.send_message(chat_id, text)


@bot.message_handler(commands=["start", "kettik"], func=allowed)
def start(message):

    send(message.chat.id, "Yo, I am your calendar assistant." \
    "I can create, check, update events in your calendar. Tell me which one do you need, kettik!")


@bot.message_handler(commands=["reset"], func=allowed)
def reset(message):

    if conversations.get(message.chat.id, None) is not None:
        conversations.pop(message.chat.id)

    send(message.chat.id, "Conversation cleared")


@bot.message_handler(content_types=["photo", "document"], func=allowed)
def file(message):

    CALENDAR_ID = get_calendar_id(message)

    if message.content_type == "photo":
        telegram_file_id = message.photo[-1].file_id
        suffix = ".jpg"
    else:
        telegram_file_id = message.document.file_id
        suffix = Path(message.document.file_name or "").suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf"}:
            send(message.chat.id, "Please upload a JPG, PNG, WEBP, GIF image, or PDF document.")
            return

    bot.send_chat_action(message.chat.id, "typing")
    telegram_file = bot.get_file(telegram_file_id)
    file_bytes = bot.download_file(telegram_file.file_path)

    with tempfile.TemporaryDirectory() as directory:
        file_path = Path(directory) / f"telegram_upload{suffix}"
        file_path.write_bytes(file_bytes)

        prompt = (
            f"{message.caption}\n\n" if message.caption else
            "Please read the uploaded file and extract its calendar events.\n\n"
        )
        prompt += f"Uploaded file path: {file_path}"
        send(message.chat.id, run_turn(CALENDAR_ID, message.chat.id, prompt))


@bot.message_handler(content_types=["text"], func=allowed)
def text(message):

    CALENDAR_ID = get_calendar_id(message)

    bot.send_chat_action(message.chat.id, "typing")
    send(message.chat.id, run_turn(CALENDAR_ID, message.chat.id, message.text))


@bot.message_handler(func= lambda m: m.chat.type == "private" and not allowed(m), content_types=["text", "photo", "document"])
def reject_user(message):

    bot.send_message(message.chat.id, f"Your telegram id is {message.from_user.id}, which is not among the allowed users. Please, contact the owner to have access!")



if __name__ == "__main__":

    print("Bot is running...")
    bot.remove_webhook()

    bot.infinity_polling(skip_pending=True)
