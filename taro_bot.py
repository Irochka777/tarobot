import logging
import json
import os
from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.dispatcher import FSMContext
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup

# ========= НАСТРОЙКИ =========
API_TOKEN = "YOUR_API_TOKEN"
ADMIN_ID = 691836593
PROMO_CODE = "RASKLAD0125"

CARD_INFO = (
    "💳 Реквизиты для оплаты:\n\n"
    "2202 2069 4070 7081\n"
    "Сбербанк\n"
    "Ирина Николаевна Г.\n\n"
    "После оплаты, пожалуйста, отправьте сюда скрин/чек."
)

TEXTS_PATH = os.getenv("TEXTS_PATH", "texts.json")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())

class Promo(StatesGroup):
    waiting_code = State()

class ClientData(StatesGroup):
    waiting = State()

def load_texts():
    with open(TEXTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

texts = load_texts()

spread_key_by_title = {}
for key, cfg in texts["spreads"].items():
    spread_key_by_title[cfg["title"]] = key

def main_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("🔮 Расклады"), KeyboardButton("📚 Обучение Таро"))
    return kb

def spreads_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    order = ["lines_of_fate", "celtic_cross", "crossroads", "love", "custom", "career", "therapy"]
    for k in order:
        if k in texts["spreads"]:
            kb.add(KeyboardButton(texts["spreads"][k]["title"]))
    kb.add(KeyboardButton("⬅️ Назад"))
    return kb

def spread_action_kb(spread_key: str):
    cfg = texts["spreads"][spread_key]
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    if cfg.get("promo"):
        kb.add(KeyboardButton("🎁 Ввести промокод (0₽)"))
        kb.add(KeyboardButton(f"💳 Оплатить {cfg['price']}"))
    else:
        if cfg.get("pay_buttons"):
            for label in cfg["pay_buttons"]:
                kb.add(KeyboardButton(f"💳 {label}"))
        elif cfg.get("price") and "индивидуально" not in cfg["price"]:
            kb.add(KeyboardButton(f"💳 Оплатить {cfg['price']}"))
        if cfg.get("contact_button"):
            kb.add(KeyboardButton("👩‍🏫 Связаться с преподавателем"))
    kb.add(KeyboardButton("⬅️ Назад"))
    return kb

def course_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("📖 Программа курса"))
    kb.add(KeyboardButton("💳 Полная оплата 12000₽"), KeyboardButton("💳 Рассрочка 2×7000₽"))
    kb.add(KeyboardButton("👩‍🏫 Связаться с преподавателем"), KeyboardButton("⬅️ Назад"))
    return kb

@dp.message_handler(commands=['start'])
async def send_welcome(message: types.Message):
    await message.answer(
        "Привет, дорогая душа! 🌙 Добро пожаловать в SecretRoomTaro_bot!",
        reply_markup=main_kb()
    )

@dp.message_handler(lambda m: m.text == "⬅️ Назад")
async def go_back(message: types.Message, state: FSMContext):
    await state.finish()
    await send_welcome(message)

@dp.message_handler(lambda m: m.text == "🔮 Расклады")
async def show_spreads(message: types.Message):
    await message.answer("✨ Варианты магических раскладов:", reply_markup=spreads_kb())

@dp.message_handler(lambda m: m.text in spread_key_by_title)
async def show_spread_detail(message: types.Message):
    key = spread_key_by_title[message.text]
    cfg = texts["spreads"][key]
    await message.answer(f"{cfg['title']}\n\n{cfg['text']}", reply_markup=spread_action_kb(key))

@dp.message_handler(lambda m: m.text == "🎁 Ввести промокод (0₽)")
async def ask_promo(message: types.Message, state: FSMContext):
    ensure_user(message.from_user.id)
    if has_used_promo(message.from_user.id):
        await message.reply("🧧 Промокод уже использован.")
        return
    await Promo.waiting_code.set()
    await message.reply("Введи промокод:")

@dp.message_handler(state=Promo.waiting_code)
async def check_promo(message: types.Message, state: FSMContext):
    code = (message.text or "").strip()
    if code.upper() == PROMO_CODE and not has_used_promo(message.from_user.id):
        mark_promo_used(message.from_user.id)
        await state.finish()
        await message.reply("✅ Промокод принят! Теперь пришли данные.")
        await ClientData.waiting.set()
    else:
        await state.finish()
        await message.reply("🚫 Неверный промокод.")

@dp.message_handler(lambda m: m.text == "📚 Обучение Таро")
async def course_info(message: types.Message):
    await message.answer(texts["course"]["faq"], reply_markup=course_kb())

@dp.message_handler(lambda m: m.text == "📖 Программа курса")
async def course_program(message: types.Message):
    await message.answer(texts["course"]["program"])

@dp.message_handler(lambda m: m.text == "👩‍🏫 Связаться с преподавателем")
async def contact_teacher(message: types.Message):
    await message.answer("Связаться с преподавателем: https://t.me/ira_gombalevskaya")

async def send_payment_info(message: types.Message, amount_label: str):
    await message.answer(f"Вы выбрали: {amount_label}\n\n{CARD_INFO}")

@dp.message_handler(lambda m: m.text.startswith("💳"))
async def handle_payment_buttons(message: types.Message):
    label = message.text.replace("💳 ", "").strip()
    await send_payment_info(message, label)

@dp.message_handler(content_types=['photo', 'document'])
async def handle_payment_proof(message: types.Message, state: FSMContext):
    await message.answer("✨ Спасибо за оплату! Пришлите данные.")
    await ClientData.waiting.set()
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, "❗ Пришёл чек:")
        await message.copy_to(ADMIN_ID)

@dp.message_handler(state=ClientData.waiting, content_types=types.ContentTypes.TEXT)
async def receive_client_data(message: types.Message, state: FSMContext):
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, "🗂 Данные клиента:\n" + message.text)
    await state.finish()
    await message.answer("🌙 Благодарю! Расклад будет готов в течение 3–5 дней.", reply_markup=main_kb())

@dp.message_handler(content_types=types.ContentTypes.ANY, state="*")
async def fallback_handler(message: types.Message, state: FSMContext):
    current = await state.get_state()
    if current == ClientData.waiting.state:
        return
    await message.reply("✨ Сообщение получено, Ирина свяжется с вами.")
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, f"💌 Сообщение от @{message.from_user.username}:")
        await message.copy_to(ADMIN_ID)

import sqlite3
def get_db():
    conn = sqlite3.connect("bot.db")
    conn.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, promo_used INTEGER DEFAULT 0)")
    return conn

def ensure_user(user_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO users(user_id, promo_used) VALUES (?, 0)", (user_id,))
    conn.commit()
    conn.close()

def has_used_promo(user_id: int) -> bool:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT promo_used FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return (row and row[0] == 1)

def mark_promo_used(user_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET promo_used=1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
