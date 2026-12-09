from http.client import responses

from telegram import Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, ContextTypes, CommandHandler, MessageHandler
from telegram.ext import filters
from gpt import ChatGptService
from util import (load_message, send_text, send_image, show_main_menu,
                  default_callback_handler, load_prompt, send_text_buttons)

import credentials


chat_states = {}
gpt_services = {}
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    chat_states[update.effective_user.id] = "DEFAULT"
    context.user_data.pop("talk_service", None)
    context.user_data.pop("quiz", None)

    text = load_message('main')
    await send_image(update, context, 'main')
    await send_text(update, context, text)
    await show_main_menu(update, context, {
        'start': 'Головне меню',
        'random': 'Дізнатися випадковий цікавий факт 🧠',
        'gpt': 'Задати питання чату GPT 🤖',
        'talk': 'Поговорити з відомою особистістю 👤',
        'quiz': 'Взяти участь у квізі ❓'
        # Додати команду в меню можна так:
        # 'command': 'button text'

    })
async def random(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_states[update.effective_user.id] = "RANDOM"
    await send_image(update, context, 'random')
    text = load_message('random')
    await send_text(update, context, text)
    prompt = load_prompt('random')
    # chat_gpt.set_prompt(prompt)
    answer = await chat_gpt.send_question(prompt,"Дай факт")
    # await send_text(update, context, answer)
    await send_text_buttons(update, context, answer, {
        "random_end": "Закінчити",
        "random_more": "Хочу ще факт"
    })
async def random_buttons_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE,):
    state = chat_states[update.effective_user.id]
    if not update.callback_query:
        return
    if state != "RANDOM":
        return
    if update.callback_query.data == "random_end":
        await start(update, context)
    elif update.callback_query.data == "random_more":
        await random(update, context)

async def gpt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_states[update.effective_user.id] = "GPT"
    await send_image(update, context, "GPT")
    await send_text(update, context, load_message("gpt"))
    gpt_services[update.effective_user.id] = ChatGptService(credentials.ChatGPT_TOKEN)

TALK_PERSONALITIES = {
    "talk_cobain": ("Курт Кобейн", "talk_cobain"),
    "talk_hawking": ("Стівен Гокінг", "talk_hawking"),
    "talk_nietzsche": ("Фрідріх Ніцше", "talk_nietzsche"),
    "talk_queen": ("Королева Єлизавета II", "talk_queen"),
    "talk_tolkien": ("Дж.Р.Р. Толкін", "talk_tolkien"),
}

QUIZ_TOPICS = {
    "quiz_prog": "Програмування на Python",
    "quiz_math": "Математика",
    "quiz_biology": "Біологія",
}

QUIZ_RESULT_BUTTONS = {
    "quiz_more": "Ще питання",
    "quiz_change": "Змінити тему",
    "quiz_end": "Закінчити",
}

async def talk(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_states[user_id] = "TALK_SELECT"
    context.user_data.pop("talk_service", None)

    await send_image(update, context, "talk")
    await send_text_buttons(update, context, "Оберіть особистість:", {
        callback_data: name
        for callback_data, (name, _) in TALK_PERSONALITIES.items()
    })


async def talk_buttons_query_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    state = chat_states.get(user_id)

    if query.data == "talk_end" and state == "TALK":
        await start(update, context)
        return

    if state != "TALK_SELECT":
        return

    personality = TALK_PERSONALITIES.get(query.data)
    if personality is None:
        return

    name, prompt_key = personality

    service = ChatGptService(credentials.ChatGPT_TOKEN)
    service.set_prompt(load_prompt(prompt_key))
    context.user_data["talk_service"] = service

    chat_states[user_id] = "TALK"

    await send_text_buttons(
        update,
        context,
        f"Ви обрали: {name}. Напишіть своє запитання.",
        {"talk_end": "Закінчити"},
    )

async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    service = ChatGptService(credentials.ChatGPT_TOKEN)
    service.set_prompt(load_prompt("quiz"))

    context.user_data["quiz"] = {
        "service": service,
        "score": 0,
        "answered": 0,
    }

    await send_image(update, context, "quiz")
    await show_quiz_topics(update, context)


async def show_quiz_topics(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    await send_text_buttons(
        update, context, "Оберіть тему квізу:", QUIZ_TOPICS
    )
    chat_states[update.effective_user.id] = "QUIZ_SELECT"


async def ask_quiz_question(
    update: Update, context: ContextTypes.DEFAULT_TYPE, action: str
):
    service = context.user_data["quiz"]["service"]
    question = (await service.add_message(action) or "").strip()

    if not question:
        await send_text_buttons(
            update,
            context,
            "Не вдалося отримати запитання. Спробуйте ще раз.",
            {action: "Спробувати ще раз", "quiz_end": "Закінчити"},
        )
        return

    await send_text_buttons(
        update, context, question, {"quiz_end": "Закінчити"}
    )
    chat_states[update.effective_user.id] = "QUIZ_ANSWER"


async def quiz_buttons_query_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    state = chat_states.get(update.effective_user.id)
    if state not in {"QUIZ_SELECT", "QUIZ_ANSWER", "QUIZ_RESULT"}:
        return

    if query.data == "quiz_end":
        await start(update, context)

    elif state == "QUIZ_SELECT" and query.data in QUIZ_TOPICS:
        await ask_quiz_question(update, context, query.data)

    elif state == "QUIZ_RESULT":
        if query.data == "quiz_more":
            await ask_quiz_question(update, context, "quiz_more")
        elif query.data == "quiz_change":
            await show_quiz_topics(update, context)


async def check_quiz_answer(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    quiz_data = context.user_data["quiz"]
    service = quiz_data["service"]

    # Сохраняем длину истории до отправки ответа.
    history_length = len(service.message_list)
    result = (await service.add_message(update.message.text) or "").strip()

    wrong_prefix = "Неправильно! Правильна відповідь - "
    if result == "Правильно!":
        correct = True
    elif result.startswith(wrong_prefix) and result[len(wrong_prefix):].strip():
        correct = False
    else:
        # Убираем из истории реплику и результат, чтобы повторить проверку.
        del service.message_list[history_length:]
        await send_text(
            update,
            context,
            "Не вдалося перевірити відповідь. Надішліть її ще раз.",
        )
        return

    score = quiz_data["score"] + int(correct)
    answered = quiz_data["answered"] + 1

    await send_text_buttons(
        update,
        context,
        f"{result}\n\nПравильних відповідей: {score} з {answered}",
        QUIZ_RESULT_BUTTONS,
    )

    quiz_data["score"] = score
    quiz_data["answered"] = answered
    chat_states[update.effective_user.id] = "QUIZ_RESULT"

async def plain_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = chat_states.get(user_id)

    if state == "GPT":
        response = await gpt_services[user_id].add_message(update.message.text)
        await send_text(update, context, response)

    elif state == "TALK":
        service = context.user_data["talk_service"]
        response = await service.add_message(update.message.text)

        await send_text_buttons(
            update,
            context,
            response,
            {"talk_end": "Закінчити"},
    )
    elif state == "QUIZ_ANSWER":
        await check_quiz_answer(update, context)


chat_gpt = ChatGptService(credentials.ChatGPT_TOKEN)
app = ApplicationBuilder().token(credentials.BOT_TOKEN).build()

# Зареєструвати обробник команди можна так:
# app.add_handler(CommandHandler('command', handler_func))
app.add_handler(CommandHandler('start', start))
app.add_handler(CommandHandler('random', random))
app.add_handler(CommandHandler('gpt', gpt))
app.add_handler(CommandHandler("talk", talk))
app.add_handler(CommandHandler("quiz", quiz))

app.add_handler(MessageHandler(filters.TEXT, plain_text_handler))


# Зареєструвати обробник колбеку можна так:
app.add_handler(CallbackQueryHandler(random_buttons_query_handler, pattern='^random_.*'))
app.add_handler(CallbackQueryHandler(talk_buttons_query_handler, pattern=r"^talk_"))
app.add_handler(CallbackQueryHandler(quiz_buttons_query_handler, pattern=r"^quiz_"))
# app.add_handler(CallbackQueryHandler(default_callback_handler))
app.run_polling()
