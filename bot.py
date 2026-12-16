
import os
import json
import random
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])
bot = telebot.TeleBot(TOKEN)

FILE = "players.json"
players = {}
requests = {}

def load():
    global players, requests
    if os.path.exists(FILE):
        with open(FILE) as f:
            data = json.load(f)
            players = data.get("players", {})
            requests = data.get("requests", {})

def save():
    with open(FILE, "w") as f:
        json.dump({"players": players, "requests": requests}, f)

def get_player(uid):
    uid = str(uid)
    if uid not in players:
        players[uid] = {"balance": 100, "history": []}
        save()
    return players[uid]

def main_menu():
    k = ReplyKeyboardMarkup(resize_keyboard=True)
    k.row("🎮 START GAME", "💰 BAKİYEM")
    k.row("➕ PARA YATIR", "💸 PARA ÇEK")
    k.row("📜 GEÇMİŞ")
    return k

def admin_request(uid, amount, kind):
    p = get_player(uid)
    rid = str(len(requests) + 1)
    requests[rid] = {
        "uid": str(uid),
        "amount": amount,
        "kind": kind,
        "status": "pending"
    }
    save()

    k = InlineKeyboardMarkup()
    k.add(
        InlineKeyboardButton("✅ ONAYLA", callback_data=f"approve_{rid}"),
        InlineKeyboardButton("❌ REDDET", callback_data=f"reject_{rid}")
    )

    bot.send_message(
        ADMIN_ID,
        f"Yeni {kind} talebi\n"
        f"Kullanıcı ID: {uid}\n"
        f"Miktar: {amount} sanal GEL",
        reply_markup=k
    )

def start(message):
    get_player(message.from_user.id)
    bot.send_message(
        message.chat.id,
        "🎮 GEL GAME\nHoş geldin!",
        reply_markup=main_menu()
    )

@bot.message_handler(commands=["start"])
def start_command(message):
    start(message)

@bot.message_handler(func=lambda m: m.text == "🎮 START GAME")
def game(message):
    k = InlineKeyboardMarkup()
    for amount in [5, 10, 25, 50, 100, 300]:
        k.add(InlineKeyboardButton(
            f"🎲 {amount} GEL",
            callback_data=f"bet_{amount}"
        ))
    bot.send_message(message.chat.id, "Bahis miktarını seç:", reply_markup=k)

@bot.callback_query_handler(func=lambda c: c.data.startswith("bet_"))
def play(call):
    amount = int(call.data.split("_")[1])
    p = get_player(call.from_user.id)

    if not 5 <= amount <= 300:
        bot.answer_callback_query(call.id, "Geçersiz miktar")
        return

    if p["balance"] < amount:
        bot.answer_callback_query(call.id, "Yetersiz bakiye")
        return

    p["balance"] -= amount
    roll = random.randint(1, 1000)

    if roll <= 200:
        prize = amount * 2
    elif roll <= 300:
        prize = amount * 5
    elif roll == 301:
        prize = amount * 60
    else:
        prize = 0

    p["balance"] += prize
    result = f"Zar sonucu: {roll}\nÖdül: {prize} sanal GEL"
    p["history"].append(result)
    save()

    bot.send_message(
        call.message.chat.id,
        f"{result}\nYeni bakiye: {p['balance']} sanal GEL"
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text == "💰 BAKİYEM")
def balance(message):
    p = get_player(message.from_user.id)
    bot.reply_to(message, f"Bakiyen: {p['balance']} sanal GEL")

@bot.message_handler(func=lambda m: m.text == "➕ PARA YATIR")
def deposit(message):
    msg = bot.send_message(message.chat.id, "Yüklenecek sanal GEL miktarını yaz:")
    bot.register_next_step_handler(msg, deposit_amount)

def deposit_amount(message):
    try:
        amount = float(message.text)
        if amount <= 0:
            raise ValueError()
        admin_request(message.from_user.id, amount, "YATIRMA")
        bot.reply_to(message, "Talebin yöneticiye gönderildi.", reply_markup=main_menu())
    except:
        bot.reply_to(message, "Geçerli bir miktar yaz.")

@bot.message_handler(func=lambda m: m.text == "💸 PARA ÇEK")
def withdraw(message):
    p = get_player(message.from_user.id)
    msg = bot.send_message(
        message.chat.id,
        f"Bakiyen: {p['balance']} sanal GEL\nÇekilecek miktarı yaz:"
    )
    bot.register_next_step_handler(msg, withdraw_amount)

def withdraw_amount(message):
    try:
        amount = float(message.text)
        p = get_player(message.from_user.id)
        if amount <= 0 or amount > p["balance"]:
            raise ValueError()
        p["balance"] -= amount
        admin_request(message.from_user.id, amount, "ÇEKİM")
        bot.reply_to(message, "Çekim talebin alındı.", reply_markup=main_menu())
        save()
    except:
        bot.reply_to(message, "Geçersiz miktar veya yetersiz bakiye.")

@bot.callback_query_handler(func=lambda c: c.data.startswith(("approve_", "reject_")))
def admin_action(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Yetkin yok.")
        return

    action, rid = call.data.split("_")
    r = requests.get(rid)

    if not r or r["status"] != "pending":
        bot.answer_callback_query(call.id, "Talep zaten işlenmiş.")
        return

    p = get_player(r["uid"])

    if action == "approve":
        if r["kind"] == "YATIRMA":
            p["balance"] += r["amount"]
        r["status"] = "approved"
    else:
        if r["kind"] == "ÇEKİM":
            p["balance"] += r["amount"]
        r["status"] = "rejected"

    save()
    bot.send_message(
        int(r["uid"]),
        f"Talebin {r['status']}.\nBakiyen: {p['balance']} sanal GEL"
    )
    bot.edit_message_text(
        f"Talep {r['status']}. Kullanıcı: {r['uid']}",
        call.message.chat.id,
        call.message.message_id
    )
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text == "📜 GEÇMİŞ")
def history(message):
    p = get_player(message.from_user.id)
    records = p["history"][-10:]
    bot.reply_to(message, "\n".join(records) if records else "Henüz oyun yok.")

load()
bot.infinity_polling()
