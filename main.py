import asyncio
import sqlite3
import logging
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, KeyboardButton, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

# --- SOZLAMALAR ---
API_TOKEN = '7752496700:AAGeDWZf65Yi5T9XRBy7t9_r1grDtgaZ6DA' 
ADMIN_ID = 8320643359 
ADMIN_CHANNEL_ID = -1004343145305 
KARTA_RAQAM = "8600 0000 0000 0000" 
KARTA_EGASI = "SHERBEK NIZOMIDDINOV"

logging.basicConfig(level=logging.INFO)

GENRES = [
    "🚗 Car Games", "🔫 Action Games", "🧟 Horror Games", 
    "⚽ Sports Games", "🌍 Open World", "🧩 Offline Games", 
    "🌐 Online Games", "💎 MOD APK"
]

# --- MA'LUMOTLAR BAZASI ---
def init_db():
    conn = sqlite3.connect('games_bot.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS games 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, genre TEXT, name TEXT, description TEXT, photo_id TEXT, file_id TEXT)''')
    conn.commit()
    conn.close()

# --- HOLATLAR ---
class AddGame(StatesGroup):
    waiting_for_genre = State()
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_photo = State()
    waiting_for_file = State()

class OrderGame(StatesGroup):
    waiting_for_order_text = State()

class AdminReply(StatesGroup):
    waiting_for_text = State()

# Botni va Dispatcher'ni xotira bilan (Storage) ishga tushiramiz
bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- KLAVIATURALAR ---
def get_genres_kb():
    builder = ReplyKeyboardBuilder()
    for genre in GENRES: builder.add(KeyboardButton(text=genre))
    builder.add(KeyboardButton(text="🎁 O'yin zakas berish"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_games_by_genre_kb(genre_name):
    conn = sqlite3.connect('games_bot.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM games WHERE genre=?", (genre_name,))
    games = cursor.fetchall()
    conn.close()
    if not games: return None
    builder = ReplyKeyboardBuilder()
    for game in games: builder.add(KeyboardButton(text=game[0]))
    builder.add(KeyboardButton(text="⬅️ Orqaga"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_user_pay_kb(game_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="💵 Naxt orqali", callback_data=f"upay_cash_{game_id}")
    builder.button(text="💳 Karta orqali", callback_data=f"upay_card_{game_id}")
    builder.adjust(2)
    return builder.as_markup()

def get_admin_action_kb(user_id, game_id="0"):
    builder = InlineKeyboardBuilder()
    if game_id != "0": 
        builder.button(text="✅ Tasdiqlash", callback_data=f"adm_conf_{user_id}_{game_id}")
    else: 
        builder.button(text="✅ O'yin tayyor", callback_data=f"adm_ready_{user_id}")
    builder.button(text="💬 Fikr bildirish", callback_data=f"adm_msg_{user_id}")
    builder.adjust(1)
    return builder.as_markup()

# --- 1. ADMIN O'YIN QO'SHISH (TUZATILDI) ---

@dp.message(Command("add"), F.chat.type == "private", F.from_user.id == ADMIN_ID)
async def add_start(message: Message, state: FSMContext):
    await message.answer("📁 Qaysi janrga o'yin qo'shmoqchisiz?", reply_markup=get_genres_kb())
    await state.set_state(AddGame.waiting_for_genre)

@dp.message(AddGame.waiting_for_genre, F.text.in_(GENRES))
async def add_process_genre(message: Message, state: FSMContext):
    await state.update_data(genre=message.text)
    await message.answer(f"📝 {message.text} uchun o'yin nomini yuboring:", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(AddGame.waiting_for_name)

@dp.message(AddGame.waiting_for_name)
async def add_process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("📄 O'yin haqida izoh yozing:")
    await state.set_state(AddGame.waiting_for_description)

@dp.message(AddGame.waiting_for_description)
async def add_process_desc(message: Message, state: FSMContext):
    await state.update_data(desc=message.text)
    await message.answer("📸 O'yin rasmini yuboring:")
    await state.set_state(AddGame.waiting_for_photo)

@dp.message(AddGame.waiting_for_photo, F.photo)
async def add_process_photo(message: Message, state: FSMContext):
    await state.update_data(photo=message.photo[-1].file_id)
    await message.answer("📁 Endi o'yin faylini (.zip, .iso, .apk) yuboring:")
    await state.set_state(AddGame.waiting_for_file)

@dp.message(AddGame.waiting_for_file, F.document)
async def add_process_file(message: Message, state: FSMContext):
    data = await state.get_data()
    conn = sqlite3.connect('games_bot.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO games (genre, name, description, photo_id, file_id) VALUES (?, ?, ?, ?, ?)", 
                   (data['genre'], data['name'], data['desc'], data['photo'], message.document.file_id))
    conn.commit()
    conn.close()
    await message.answer(f"✅ '{data['name']}' muvaffaqiyatli qo'shildi!", reply_markup=get_genres_kb())
    await state.clear()

# --- 2. ADMIN GURUHDA JAVOB YOZISH ---

@dp.message(F.chat.id == ADMIN_CHANNEL_ID)
async def admin_group_handler(message: Message, state: FSMContext):
    cur_state = await state.get_state()
    if cur_state == AdminReply.waiting_for_text:
        data = await state.get_data()
        try:
            await bot.send_message(data['target_id'], f"👨‍💻 Admin: {message.text}")
            await message.reply("✅ Xabar foydalanuvchiga yuborildi.")
        except: await message.reply("❌ Xato.")
        await state.clear()
        return

    if message.reply_to_message and message.reply_to_message.from_user.id == bot.id:
        text = message.reply_to_message.text or message.reply_to_message.caption or ""
        match = re.search(r"ID: (\d+)", text)
        if match:
            user_id = match.group(1)
            try:
                await bot.send_message(user_id, f"👨‍💻 Admin: {message.text}")
                await message.reply("✅ Yuborildi.")
            except: await message.reply("❌ Xato.")

# --- 3. FOYDALANUVCHI AMALLARI ---

@dp.message(Command("start"), F.chat.type == "private")
@dp.message(F.text == "⬅️ Orqaga", F.chat.type == "private")
async def start_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("📁 Janrni tanlang yoki buyurtma bering:", reply_markup=get_genres_kb())

@dp.message(F.text.in_(GENRES), F.chat.type == "private")
async def show_genre_games(message: Message):
    kb = get_games_by_genre_kb(message.text)
    if kb: await message.answer(f"✅ {message.text} o'yinlari:", reply_markup=kb)
    else: await message.answer("⚠️ O'yin yo'q.")

@dp.message(F.text == "🎁 O'yin zakas berish", F.chat.type == "private")
async def order_start(message: Message, state: FSMContext):
    await message.answer("📝 O'yin nomini yozing:")
    await state.set_state(OrderGame.waiting_for_order_text)

@dp.message(OrderGame.waiting_for_order_text, F.chat.type == "private")
async def order_received(message: Message, state: FSMContext):
    user = message.from_user
    text = f"🎁 Yangi Buyurtma!\n\n👤 @{user.username}\n🆔 ID: {user.id}\n📩 Fikr: {message.text}"
    await bot.send_message(ADMIN_CHANNEL_ID, text, reply_markup=get_admin_action_kb(user.id))
    await message.answer("✅ Adminga yuborildi!")
    await state.clear()

@dp.message(F.text, F.chat.type == "private", StateFilter(None))
async def handle_game_selection(message: Message):
    conn = sqlite3.connect('games_bot.db'); cursor = conn.cursor()
    cursor.execute("SELECT id FROM games WHERE name=?", (message.text,))
    game = cursor.fetchone(); conn.close()
    if game:
        await message.answer("Yuklab olish uchun 5,000 so'm to'lov qiling 😁", reply_markup=get_user_pay_kb(game[0]))

# --- CALLBACKLAR ---

@dp.callback_query(F.data.startswith("adm_msg_"))
async def adm_msg_call(callback: CallbackQuery, state: FSMContext):
    user_id = callback.data.split("_")[2]
    await state.update_data(target_id=user_id)
    await state.set_state(AdminReply.waiting_for_text)
    await callback.message.reply(f"💬 ID: {user_id} uchun javob yozing:")
    await callback.answer()

@dp.callback_query(F.data.startswith("adm_ready_"))
async def adm_ready_call(callback: CallbackQuery):
    uid = callback.data.split("_")[2]
    await bot.send_message(uid, "🎮 O'yin tayyor! To'lov qiling:", reply_markup=get_user_pay_kb(0))
    await callback.message.edit_text(callback.message.text + "\n\n✅ Javob berildi")
    await callback.answer()

@dp.callback_query(F.data.startswith("adm_conf_"))
async def adm_conf_call(callback: CallbackQuery):
    uid, gid = callback.data.split("_")[2], callback.data.split("_")[3]
    conn = sqlite3.connect('games_bot.db'); cursor = conn.cursor()
    cursor.execute("SELECT name, description, photo_id, file_id FROM games WHERE id=?", (gid,))
    g = cursor.fetchone(); conn.close()
    if g:
        await bot.send_photo(uid, photo=g[2], caption=f"✅ Tasdiqlandi!\n\n{g[0]}\n{g[1]}")
        await bot.send_document(uid, document=g[3])
        await callback.message.edit_text(callback.message.text + "\n\n✅ YUBORILDI")
    await callback.answer()

@dp.callback_query(F.data.startswith("upay_cash_"))
async def u_cash_call(c: CallbackQuery):
    gid = c.data.split("_")[2]
    await bot.send_message(ADMIN_CHANNEL_ID, f"💵 Naqd!\n🆔 ID: {c.from_user.id}\n🎮 ID: {gid}", reply_markup=get_admin_action_kb(c.from_user.id, gid))
    await c.message.answer("Admin javobini kuting.")
    await c.answer()

@dp.callback_query(F.data.startswith("upay_card_"))
async def u_card_callback(c: CallbackQuery):
    gid = c.data.split("_")[2]
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ To'lov qildim", callback_data=f"upay_done_{gid}")
    await c.message.answer(f"💳 Karta: `{KARTA_RAQAM}`\n👤 Ega: {KARTA_EGASI}", reply_markup=kb.as_markup(), parse_mode="Markdown")
    await c.answer()

@dp.callback_query(F.data.startswith("upay_done_"))
async def u_done_callback(c: CallbackQuery):
    gid = c.data.split("_")[2]
    await bot.send_message(ADMIN_CHANNEL_ID, f"💳 Karta!\n🆔 ID: {c.from_user.id}\n🎮 ID: {gid}", reply_markup=get_admin_action_kb(c.from_user.id, gid))
    await c.message.answer("Tekshirilmoqda...")
    await c.answer()

async def main():
    init_db()
    print("Bot muvaffaqiyatli ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass