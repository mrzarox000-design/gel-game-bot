
import os
import json
import uuid
import random
import telebot
from telebot.types import (
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])

bot = telebot.TeleBot(TOKEN)
FILE = "players.json"

players = {}
requests = {}
waiting = {}

def load():
    global players, requests
    if os.path.exists(FILE):
        try:
            with open(FILE, "r") as f:
                data = json.load(f)
                players = data.get("players", {})
                requests = data.get("requests", {})
        except Exception:
            players, requests = {}, {}

def save():
    with open(FILE, "w") as f:
        json.dump({
            "players": players,
            "requests": requests
        }, f)

def get_player(uid):
    uid = str(uid)
    if uid not in players:
        players[uid] = {
            "balance": 100,
            "history": []
        }
        save()
    return players[uid]

def menu():
    k = ReplyKeyboardMarkup(resize_keyboard=True)
    k.row("🎮 START GAME")
    k.row("💰 BAKİYEM", "📜 GEÇMİŞ")
    k.row("➕ SANAL BAKİYE", "💸 SANAL ÇEKİM")
    return k

def home(message, text="🎮 GEL GAME"):
    get_player(message.from_user.id)
    bot.send_message(
        message.chat.id,
        text,
        reply_markup=menu()
    )

@bot.message_handler(commands=["start"])
def start(message):
    home(message, "🎮 GEL GAME\nHoş geldin!")

@bot.message_handler(func=lambda m: m.text == "🎮 START GAME")
def game(message):
    p = get_player(message.from_user.id)

    k = InlineKeyboardMarkup(row_width=2)
    amounts = [5, 10, 25, 50, 100, 300]

    buttons = [
        InlineKeyboardButton(
            f"🎲 {a} GEL",
            callback_data=f"bet_{a}"
        )
        for a in amounts
    ]
    k.add(*buttons)

    bot.send_message(
        message.chat.id,
        f"🎰 ŞANS OYUNU\n\n"
        f"Bakiyen: {p['balance']} sanal GEL\n"
        f"Bahis miktarını seç:",
        reply_markup=k
    )

@bot.callback_query_handler(func=lambda c: c.data.startswith("bet_"))
def play(call):
    amount = int(call.data.split("_")[1])
    p = get_player(call.from_user.id)

    if amount < 5 or amount > 300:
        bot.answer_callback_query(call.id, "Geçersiz bahis!")
        return

    if p["balance"] < amount:
        bot.answer_callback_query(
            call.id, "Yetersiz bakiye!"
        )
        return

    p["balance"] -= amount

    # Şeffaf ve bağımsız sanal oyun sonuçları
    roll = random.randint(1, 10000)

    if roll <= 5000:
        prize = 0
    elif roll <= 7500:
        prize = amount
    elif roll <= 9000:
        prize = amount * 2
    elif roll <= 9700:
        prize = amount * 5
    elif roll <= 9950:
        prize = amount * 10
    elif roll <= 9990:
        prize = min(300, amount * 20)
    else:
        prize = 300

    p["balance"] += prize

    result = (
        f"🎲 OYUN SONUCU\n\n"
        f"Bahis: {amount} sanal GEL\n"
        f"Ödül: {prize} sanal GEL\n"
        f"Yeni bakiye: {p['balance']} sanal GEL"
    )

    p["history"].append(result)
    p["history"] = p["history"][-30:]
    save()

    bot.answer_callback_query(call.id, "Oyun tamamlandı!")
    bot.send_message(call.message.chat.id, result)

@bot.message_handler(func=lambda m: m.text == "💰 BAKİYEM")
def balance(message):
    p = get_player(message.from_user.id)
    bot.reply_to(
        message,
        f"💰 Bakiyen: {p['balance']} sanal GEL"
    )

@bot.message_handler(func=lambda m: m.text == "📜 GEÇMİŞ")
def history(message):
    p = get_player(message.from_user.id)
    records = p["history"][-10:]

    bot.reply_to(
        message,
        "\n\n".join(records) if records
        else "Henüz oyun geçmişin yok."
    )

def create_request(uid, amount, kind):
    rid = uuid.uuid4().hex[:10]

    requests[rid] = {
        "uid": str(uid),
        "amount": amount,
        "kind": kind,
        "status": "pending"
    }
    save()

    k = InlineKeyboardMarkup()
    k.row(
        InlineKeyboardButton(
            "✅ ONAYLA",
            callback_data=f"approve_{rid}"
        ),
        InlineKeyboardButton(
            "❌ REDDET",
            callback_data=f"reject_{rid}"
        )
    )

    bot.send_message(
        ADMIN_ID,
        f"📩 YENİ SANAL İŞLEM\n\n"
        f"İşlem: {kind}\n"
        f"Kullanıcı ID: {uid}\n"
        f"Miktar: {amount} sanal GEL",
        reply_markup=k
    )

@bot.message_handler(func=lambda m: m.text == "➕ SANAL BAKİYE")
def deposit(message):
    waiting[message.from_user.id] = "deposit"
    bot.reply_to(
        message,
        "Yüklenecek sanal GEL miktarını yaz (5-300):"
    )

@bot.message_handler(func=lambda m: m.text == "💸 SANAL ÇEKİM")
def withdraw(message):
    waiting[message.from_user.id] = "withdraw"
    p = get_player(message.from_user.id)

    bot.reply_to(
        message,
        f"Bakiyen: {p['balance']} sanal GEL\n"
        "Çekmek istediğin miktarı yaz:"
    )

@bot.message_handler(
    func=lambda m: m.from_user.id in waiting
)
def process_amount(message):
    uid = message.from_user.id
    action = waiting.pop(uid)

    try:
        amount = float(message.text.replace(",", "."))

        if amount <= 0 or amount > 300:
            raise ValueError()

        p = get_player(uid)

        if action == "deposit":
            create_request(uid, amount, "SANAL YÜKLEME")
            bot.reply_to(
                message,
                "Talebin yöneticiye gönderildi.",
                reply_markup=menu()
            )

        elif action == "withdraw":
            if amount > p["balance"]:
                bot.reply_to(
                    message,
                    "Yetersiz bakiye!",
                    reply_markup=menu()
                )
                return

            p["balance"] -= amount
            create_request(uid, amount, "SANAL ÇEKİM")
            save()

            bot.reply_to(
                message,
                "Sanal çekim talebin alındı.",
                reply_markup=menu()
            )

    except ValueError:
        bot.reply_to(
            message,
            "Geçerli bir miktar gir.",
            reply_markup=menu()
        )

@bot.callback_query_handler(
    func=lambda c: c.data.startswith(("approve_", "reject_"))
)
def admin_action(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Yetkin yok!")
        return

    action, rid = call.data.split("_", 1)
    r = requests.get(rid)

    if not r or r["status"] != "pending":
        bot.answer_callback_query(call.id, "Talep işlenmiş.")
        return

    p = get_player(r["uid"])

    if action == "approve":
        if r["kind"] == "SANAL YÜKLEME":
            p["balance"] += r["amount"]
        r["status"] = "approved"

    else:
        if r["kind"] == "SANAL ÇEKİM":
            p["balance"] += r["amount"]
        r["status"] = "rejected"

    save()

    bot.send_message(
        int(r["uid"]),
        f"İşlem durumu: {r['status']}\n"
        f"Sanal bakiyen: {p['balance']} GEL"
    )

    bot.edit_message_text(
        f"İşlem {r['status']}\n"
        f"Kullanıcı: {r['uid']}",
        call.message.chat.id,
        call.message.message_id
    )

    bot.answer_callback_query(call.id, "İşlem tamamlandı!")

load()
bot.infinity_polling(skip_pending=True)
