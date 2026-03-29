import os
import sqlite3
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

PHOTO_URL = "https://via.placeholder.com/800x400.png?text=Menu"

bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

conn = sqlite3.connect("bot.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    url TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY
)
""")

conn.commit()

class AdminStates(StatesGroup):
    add = State()
    edit_value = State()
    broadcast = State()

def user_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    cursor.execute("SELECT name, url FROM links")
    for name, url in cursor.fetchall():
        kb.inline_keyboard.append([InlineKeyboardButton(text=name, url=url)])
    return kb

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📱 Соцсети", callback_data="socials")],
        [InlineKeyboardButton(text="🌐 Сайт", url="https://example.com")]
    ])

def admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            ["➕ Добавить", "✏️ Редактировать"],
            ["❌ Удалить", "📢 Рассылка"],
            ["ℹ️ Подсказки"]
        ],
        resize_keyboard=True
    )

def links_inline_keyboard(action):
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    cursor.execute("SELECT id, name FROM links")
    for link_id, name in cursor.fetchall():
        kb.inline_keyboard.append([
            InlineKeyboardButton(text=name, callback_data=f"{action}:{link_id}")
        ])
    return kb

@dp.message(F.text == "/start")
async def start(message: types.Message):
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.from_user.id,))
    conn.commit()

    await bot.send_photo(
        chat_id=message.chat.id,
        photo=PHOTO_URL,
        caption="🔥 Добро пожаловать!\nВыберите раздел:",
        reply_markup=main_menu()
    )

@dp.callback_query(F.data == "socials")
async def socials(callback: types.CallbackQuery):
    await callback.message.edit_caption(
        caption="📱 Наши соцсети:",
        reply_markup=user_keyboard()
    )

@dp.message(F.text == "/admin")
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("Админ панель", reply_markup=admin_keyboard())

@dp.message(F.text == "➕ Добавить")
async def add_start(message: types.Message, state: FSMContext):
    await message.answer("Формат: Название | ссылка")
    await state.set_state(AdminStates.add)

@dp.message(AdminStates.add)
async def add_link(message: types.Message, state: FSMContext):
    try:
        name, url = message.text.split('|')
        cursor.execute("INSERT INTO links (name, url) VALUES (?, ?)", (name.strip(), url.strip()))
        conn.commit()
        await message.answer("Добавлено ✅")
    except:
        await message.answer("Ошибка ❌")
    await state.clear()

@dp.message(F.text == "❌ Удалить")
async def delete_start(message: types.Message):
    await message.answer("Выбери:", reply_markup=links_inline_keyboard("delete"))

@dp.callback_query(F.data.startswith("delete:"))
async def delete_link(callback: types.CallbackQuery):
    link_id = int(callback.data.split(":")[1])
    cursor.execute("DELETE FROM links WHERE id=?", (link_id,))
    conn.commit()
    await callback.message.edit_text("Удалено ✅")

@dp.message(F.text == "✏️ Редактировать")
async def edit_start(message: types.Message):
    await message.answer("Выбери:", reply_markup=links_inline_keyboard("edit"))

@dp.callback_query(F.data.startswith("edit:"))
async def edit_select(callback: types.CallbackQuery, state: FSMContext):
    link_id = int(callback.data.split(":")[1])
    await state.update_data(edit_id=link_id)
    await callback.message.answer("Новое: Название | ссылка")
    await state.set_state(AdminStates.edit_value)

@dp.message(AdminStates.edit_value)
async def edit_value(message: types.Message, state: FSMContext):
    data = await state.get_data()
    try:
        name, url = message.text.split('|')
        cursor.execute(
            "UPDATE links SET name=?, url=? WHERE id=?",
            (name.strip(), url.strip(), data['edit_id'])
        )
        conn.commit()
        await message.answer("Обновлено ✅")
    except:
        await message.answer("Ошибка ❌")
    await state.clear()

@dp.message(F.text == "📢 Рассылка")
async def broadcast_start(message: types.Message, state: FSMContext):
    await message.answer("Отправь сообщение")
    await state.set_state(AdminStates.broadcast)

@dp.message(AdminStates.broadcast)
async def broadcast_send(message: types.Message, state: FSMContext):
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    for u in users:
        try:
            await bot.send_message(u[0], message.text)
        except:
            pass
    await message.answer("Готово ✅")
    await state.clear()

@dp.message(F.text == "ℹ️ Подсказки")
async def help_menu(message: types.Message):
    await message.answer("📌 Подсказки:\n\nНазвание | ссылка")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
