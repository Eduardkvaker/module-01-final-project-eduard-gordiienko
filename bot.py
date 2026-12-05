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
    if update.callback_query.date == "random_end":
        await start(update, context)
    elif update.callback_query.date == "random_more":
        await random(update, context)

async def gpt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_states[update.effective_user.id] = "GPT"
    await send_image(update, context, "GPT")
    await send_text(update, context, load_message("gpt"))
    gpt_services[update.effective_user.id] = ChatGptService(credentials.ChatGPT_TOKEN)

async def plain_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if chat_states[update.effective_user.id] == "GPT":
        response = await gpt_services[update.effective_user.id].add_message(update.message.text)
        await send_text(update, context, response)



chat_gpt = ChatGptService(credentials.ChatGPT_TOKEN)
app = ApplicationBuilder().token(credentials.BOT_TOKEN).build()

# Зареєструвати обробник команди можна так:
# app.add_handler(CommandHandler('command', handler_func))
app.add_handler(CommandHandler('start', start))
app.add_handler(CommandHandler('random', random))
app.add_handler(CommandHandler('gpt', gpt))

app.add_handler(MessageHandler(filters.TEXT, plain_text_handler))


# Зареєструвати обробник колбеку можна так:
app.add_handler(CallbackQueryHandler(random_buttons_query_handler, pattern='^random_.*'))
# app.add_handler(CallbackQueryHandler(default_callback_handler))
app.run_polling()
