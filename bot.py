import asyncio
import json
import os
import random
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandObject
from aiogram.exceptions import TelegramBadRequest

# 👇 ВСТАВЬ СЮДА СВОЙ ТОКЕН ОТ @BotFather
BOT_TOKEN = "9230501743:AAFcnDDIZ619TfvUWqbwgOT1hwvY_gZBijk"

DB_FILE = "players.json"
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- Работа с базой данных (JSON) ---
def load_db() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

def save_db(data: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def format_player(user_data: dict, mention: bool = False) -> str:
    """Форматирует имя игрока. Если mention=True, делает кликабельную ссылку."""
    name = user_data["name"]
    username = user_data.get("username")
    user_id = user_data["id"]

    if mention:
        display = f'<a href="tg://user?id={user_id}">{name}</a>'
        return f"{display} (@{username})" if username else display
    else:
        return f"{name} (@{username})" if username else name

# --- Команда /reg (быстрая регистрация в рулетку) ---
@dp.message(Command("reg"), F.chat.type.in_({"group", "supergroup"}), F.from_user)
async def cmd_reg(message: types.Message):
    if message.from_user.is_bot:
        return

    db = load_db()
    chat_id = str(message.chat.id)
    user_id = str(message.from_user.id)

    db.setdefault(chat_id, {})[user_id] = {
        "id": message.from_user.id,
        "name": message.from_user.full_name,
        "username": message.from_user.username
    }
    save_db(db)
    await message.reply(f"✅ <b>{message.from_user.full_name}</b>, ты в списке рулетки!", parse_mode="HTML")

# --- Команда /roulette ---
@dp.message(Command("roulette"), F.chat.type.in_({"group", "supergroup"}))
async def cmd_roulette(message: types.Message, command: CommandObject):
    question = command.args
    if not question:
        await message.reply("Напишите вопрос после команды! Пример:\n<code>/roulette Кто жених?</code>", parse_mode="HTML")
        return

    db = load_db()
    chat_id = str(message.chat.id)
    players = list(db.get(chat_id, {}).values())

    if len(players) < 2:
        await message.reply("В базе этого чата пока слишком мало игроков (нужно минимум 2). Напишите /reg или пообщайтесь в чате!")
        return

    # Отправляем стартовое сообщение
    status_msg = await message.answer(f"🎰 <b>Вопрос:</b> {question}\n\n🎲 Запускаем рулетку...", parse_mode="HTML")

    # 5 шагов анимации с интервалом в 1 секунду
    last_text = ""
    for _ in range(5):
        await asyncio.sleep(1)
        random_player = random.choice(players)
        new_text = f"🎰 <b>Вопрос:</b> {question}\n\n🎲 Крутим... <b>{format_player(random_player)}</b>"
        
        if new_text != last_text:
            try:
                await status_msg.edit_text(new_text, parse_mode="HTML")
                last_text = new_text
            except TelegramBadRequest:
                pass

    # 6-й шаг — финальный выбор
    await asyncio.sleep(1)
    winner = random.choice(players)
    winner_text = format_player(winner, mention=True)
    final_caption = f"🎉 <b>{question}</b> — это {winner_text}!"

    # Пробуем получить актуальную аватарку победителя
    try:
        photos = await bot.get_user_profile_photos(user_id=winner["id"], limit=1)
        if photos.total_count > 0:
            photo_file_id = photos.photos[0][-1].file_id
            await message.answer_photo(photo=photo_file_id, caption=final_caption, parse_mode="HTML")
            await status_msg.delete()
            return
    except Exception:
        pass

    # Запасной вариант (если аватарка скрыта или её нет)
    await status_msg.edit_text(final_caption, parse_mode="HTML")

# --- Команда /players ---
@dp.message(Command("players"), F.chat.type.in_({"group", "supergroup"}))
async def cmd_players(message: types.Message):
    db = load_db()
    chat_id = str(message.chat.id)
    players = list(db.get(chat_id, {}).values())

    if not players:
        await message.reply("Список игроков пока пуст. Напишите /reg или отправьте любое сообщение в чат!")
        return

    lines = [f"{i}. {format_player(p)}" for i, p in enumerate(players, 1)]
    text = f"👥 <b>Участники рулетки ({len(players)}):</b>\n\n" + "\n".join(lines)
    await message.reply(text, parse_mode="HTML")

# --- Фоновый сбор участников (должен стоять в самом низу, после команд) ---
@dp.message(F.chat.type.in_({"group", "supergroup"}), F.from_user)
async def track_users(message: types.Message):
    if message.from_user.is_bot:
        return

    db = load_db()
    chat_id = str(message.chat.id)
    user_id = str(message.from_user.id)

    if chat_id not in db:
        db[chat_id] = {}

    user_data = {
        "id": message.from_user.id,
        "name": message.from_user.full_name,
        "username": message.from_user.username
    }

    if db[chat_id].get(user_id) != user_data:
        db[chat_id][user_id] = user_data
        save_db(db)

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
