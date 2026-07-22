import os
import sqlite3
import csv
import random
import time
import asyncio
from datetime import datetime
from telebot import TeleBot, types
from pyrogram import Client, filters
from pyrogram.enums import ReportReason
from pyrogram.errors import FloodWait, PhoneNumberInvalid

# ========== КОНФИГ ==========
BOT_TOKEN = "8901120783:AAHxSXhhpPk-BAsYRqiPAMKCdbICR9cCBzo"
ADMIN_IDS = [8562897889]  # Ваш Telegram ID
DB_FILE = "nuke.db"
LOG_FILE = "nuke_log.csv"

bot = TeleBot(BOT_TOKEN)

# ========== БАЗА ДАННЫХ ==========
conn = sqlite3.connect(DB_FILE, check_same_thread=False)
cur = conn.cursor()
cur.execute("""CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT,
    api_id TEXT,
    api_hash TEXT,
    session_string TEXT,
    status TEXT DEFAULT 'active'
)""")
cur.execute("""CREATE TABLE IF NOT EXISTS targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    user_id TEXT,
    added_by TEXT
)""")
conn.commit()

# ========== ГЛАВНОЕ МЕНЮ ==========
@bot.message_handler(commands=['start'])
def start(msg):
    if msg.chat.id not in ADMIN_IDS:
        bot.send_message(msg.chat.id, "🔒 Доступ запрещён. Только для админов.")
        return
    
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("➕ Добавить сессию", callback_data="add_session"),
        types.InlineKeyboardButton("📋 Список сессий", callback_data="list_sessions"),
        types.InlineKeyboardButton("🎯 Добавить цель", callback_data="add_target"),
        types.InlineKeyboardButton("💣 МАССОВЫЙ СНОС", callback_data="mass_nuke"),
        types.InlineKeyboardButton("🔥 СПАМ-ЖАЛОБЫ", callback_data="spam_report"),
        types.InlineKeyboardButton("🧹 Очистить сессии", callback_data="clear_sessions"),
        types.InlineKeyboardButton("📊 Логи", callback_data="logs"),
        types.InlineKeyboardButton("☢️ АТОМНЫЙ СНОС (все сессии)", callback_data="atomic_nuke")
    )
    bot.send_message(msg.chat.id, "🍋 *NUKE MACHINE v2.0*\nВыбери режим уничтожения:", reply_markup=kb, parse_mode="Markdown")

# ========== ДОБАВЛЕНИЕ СЕССИИ ==========
user_data = {}
@bot.callback_query_handler(func=lambda call: call.data == "add_session")
def add_session(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "📱 Введи номер телефона (+79991234567):")
    bot.register_next_step_handler(msg, get_phone)

def get_phone(msg):
    uid = msg.chat.id
    user_data[uid] = {"phone": msg.text.strip()}
    m = bot.send_message(uid, "🔑 Введи api_id (число):")
    bot.register_next_step_handler(m, get_api_id)

def get_api_id(msg):
    uid = msg.chat.id
    user_data[uid]["api_id"] = msg.text.strip()
    m = bot.send_message(uid, "🔐 Введи api_hash (строка):")
    bot.register_next_step_handler(m, save_session)

def save_session(msg):
    uid = msg.chat.id
    data = user_data[uid]
    data["api_hash"] = msg.text.strip()
    
    try:
        client = Client("temp", api_id=int(data["api_id"]), api_hash=data["api_hash"], phone_number=data["phone"])
        client.start()
        session_str = client.export_session_string()
        client.stop()
        
        cur.execute("INSERT INTO sessions (phone, api_id, api_hash, session_string) VALUES (?,?,?,?)",
                    (data["phone"], data["api_id"], data["api_hash"], session_str))
        conn.commit()
        bot.send_message(uid, f"✅ Сессия для *{data['phone']}* добавлена!", parse_mode="Markdown")
    except Exception as e:
        bot.send_message(uid, f"❌ Ошибка: `{str(e)}`", parse_mode="Markdown")
    finally:
        user_data.pop(uid, None)

# ========== СПИСОК СЕССИЙ ==========
@bot.callback_query_handler(func=lambda call: call.data == "list_sessions")
def list_sessions(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    cur.execute("SELECT id, phone, status FROM sessions")
    rows = cur.fetchall()
    if not rows:
        bot.send_message(call.message.chat.id, "📭 Нет сессий")
        return
    text = "📋 *Активные сессии:*\n" + "\n".join(f"`{id}` — {phone} [{status}]" for id, phone, status in rows)
    bot.send_message(call.message.chat.id, text, parse_mode="Markdown")

# ========== ДОБАВЛЕНИЕ ЦЕЛИ ==========
@bot.callback_query_handler(func=lambda call: call.data == "add_target")
def add_target(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "🎯 Введи username или ID цели (например @target или 123456789):")
    bot.register_next_step_handler(msg, save_target)

def save_target(msg):
    target = msg.text.strip()
    cur.execute("INSERT INTO targets (username, added_by) VALUES (?,?)", (target, str(msg.chat.id)))
    conn.commit()
    bot.send_message(msg.chat.id, f"✅ Цель *{target}* добавлена!", parse_mode="Markdown")

# ========== МАССОВЫЙ СНОС ==========
@bot.callback_query_handler(func=lambda call: call.data == "mass_nuke")
def mass_nuke(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    
    # Получаем все сессии
    cur.execute("SELECT id, session_string, phone FROM sessions WHERE status='active'")
    sessions = cur.fetchall()
    if not sessions:
        bot.send_message(call.message.chat.id, "❌ Нет активных сессий!")
        return
    
    # Получаем цели
    cur.execute("SELECT username FROM targets")
    targets = cur.fetchall()
    if not targets:
        bot.send_message(call.message.chat.id, "❌ Нет целей! Добавь сначала.")
        return
    
    bot.send_message(call.message.chat.id, f"💣 *Запущен массовый снос*\nСессий: {len(sessions)}\nЦелей: {len(targets)}", parse_mode="Markdown")
    
    # Асинхронный снос
    asyncio.run(run_nuke(sessions, targets, call.message.chat.id))

async def run_nuke(sessions, targets, chat_id):
    for session_id, session_str, phone in sessions:
        try:
            client = Client(f"nuke_{session_id}", session_string=session_str)
            await client.start()
            
            for target in targets:
                target_username = target[0]
                try:
                    # Метод 1: Отправка жалобы
                    await client.report(target_username, reason=ReportReason.SPAM)
                    time.sleep(0.5)
                    
                    # Метод 2: Блокировка (если есть в контактах)
                    try:
                        user = await client.get_users(target_username)
                        await client.block_user(user.id)
                    except:
                        pass
                    
                    # Логируем
                    with open(LOG_FILE, 'a', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f)
                        writer.writerow([datetime.now(), phone, target_username, "NUKED"])
                    
                except FloodWait as e:
                    time.sleep(e.value + 1)
                except Exception as e:
                    await bot.send_message(chat_id, f"⚠️ {phone} → {target_username}: {str(e)[:50]}")
            
            await client.stop()
            await bot.send_message(chat_id, f"✅ Сессия {phone} отработала")
            
        except Exception as e:
            await bot.send_message(chat_id, f"❌ Сессия {phone} упала: {str(e)[:50]}")

# ========== СПАМ-ЖАЛОБЫ ==========
@bot.callback_query_handler(func=lambda call: call.data == "spam_report")
def spam_report(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "🎯 Введи username цели для массовых жалоб:")
    bot.register_next_step_handler(msg, start_spam_report)

def start_spam_report(msg):
    target = msg.text.strip()
    chat_id = msg.chat.id
    
    cur.execute("SELECT session_string, phone FROM sessions WHERE status='active'")
    sessions = cur.fetchall()
    
    if not sessions:
        bot.send_message(chat_id, "❌ Нет сессий!")
        return
    
    bot.send_message(chat_id, f"🔥 *Запущен спам-жалоб на {target}*\nСессий: {len(sessions)}", parse_mode="Markdown")
    
    for session_str, phone in sessions:
        try:
            client = Client("report", session_string=session_str)
            client.start()
            for _ in range(3):  # 3 жалобы с каждой сессии
                try:
                    client.report(target, reason=ReportReason.SPAM)
                    time.sleep(1)
                except:
                    pass
            client.stop()
            bot.send_message(chat_id, f"✅ {phone} отправил жалобы")
        except Exception as e:
            bot.send_message(chat_id, f"❌ {phone} ошибка: {str(e)[:50]}")

# ========== АТОМНЫЙ СНОС (самоуничтожение акков) ==========
@bot.callback_query_handler(func=lambda call: call.data == "atomic_nuke")
def atomic_nuke(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("☢️ ПОДТВЕРДИТЬ АТОМНЫЙ СНОС", callback_data="confirm_atomic"))
    bot.send_message(call.message.chat.id, "⚠️ *АТОМНЫЙ РЕЖИМ:* все аккаунты в сессиях будут УНИЧТОЖЕНЫ (безвозвратно).\nТочно?", parse_mode="Markdown", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data == "confirm_atomic")
def confirm_atomic(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    bot.edit_message_text("💥 НАЧИНАЮ АТОМНУЮ БОМБАРДИРОВКУ...", call.message.chat.id, call.message.message_id)
    
    cur.execute("SELECT session_string, phone FROM sessions WHERE status='active'")
    sessions = cur.fetchall()
    
    for session_str, phone in sessions:
        try:
            client = Client("atomic", session_string=session_str)
            client.start()
            client.delete_account("NUKE BY LEMON BOT")
            client.stop()
            bot.send_message(call.message.chat.id, f"☢️ {phone} — УНИЧТОЖЕН")
            cur.execute("UPDATE sessions SET status='nuked' WHERE phone=?", (phone,))
            conn.commit()
        except Exception as e:
            bot.send_message(call.message.chat.id, f"❌ {phone} ошибка: {str(e)[:50]}")

# ========== ЛОГИ ==========
@bot.callback_query_handler(func=lambda call: call.data == "logs")
def send_logs(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'rb') as f:
            bot.send_document(call.message.chat.id, f, caption="📊 Логи сноса")
    else:
        bot.send_message(call.message.chat.id, "📭 Логов пока нет")

# ========== ОЧИСТИТЬ СЕССИИ ==========
@bot.callback_query_handler(func=lambda call: call.data == "clear_sessions")
def clear_sessions(call):
    if call.message.chat.id not in ADMIN_IDS:
        return
    bot.answer_callback_query(call.id)
    cur.execute("DELETE FROM sessions")
    conn.commit()
    bot.send_message(call.message.chat.id, "🧹 Все сессии удалены")

# ========== ЗАПУСК ==========
if __name__ == "__main__":
    print("🍋 NUKE MACHINE ACTIVATED")
    print("💀 Готов к уничтожению")
    bot.polling(none_stop=True)
