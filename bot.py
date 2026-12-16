
import os
import json
import random
import telebot

TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(TOKEN)

FILE = "players.json"

def load():
    if os.path.exists(FILE):
        with open(FILE, "r") as f:
            return json.load(f)
    return {}

def save(data):
    with open(FILE, "w") as f:
        json.dump(data, f)

players = load()

def player(uid):
    uid = str(uid)
    if uid not in players:
        players[uid] = {"balance": 100, "history": []}
        save(players)
    return players[uid]

@bot.message_handler(commands=["start"])
def start(message):
    p = player(message.from_user.id)
    bot.reply_to(
        message,
        "🎮 GEL GAME\n\n"
        "💰 Sanal bakiye: %.2f GEL\n\n"
        "/balance - Bakiyem\n"
        "/dice - Zar oyunu\n"
        "/history - Geçmişim" % p["balance"]
    )

@bot.message_handler(commands=["balance"])
def balance(message):
    p = player(message.from_user.id)
    bot.reply_to(message, f"💰 Bakiyen: {p['balance']:.2f} sanal GEL")

@bot.message_handler(commands=["dice"])
def dice(message):
    p = player(message.from_user.id)
    if p["balance"] < 5:
        bot.reply_to(message, "Yeterli sanal bakiyen yok.")
        return

    result = random.randint(1, 6)
    if result >= 4:
        p["balance"] += 5
        outcome = "Kazandın! +5 sanal GEL"
    else:
        p["balance"] -= 5
        outcome = "Kaybettin! -5 sanal GEL"

    p["history"].append(outcome)
    save(players)

    bot.reply_to(
        message,
        f"🎲 Zar sonucu: {result}\n"
        f"{outcome}\n"
        f"💰 Yeni bakiye: {p['balance']} sanal GEL"
    )

@bot.message_handler(commands=["history"])
def history(message):
    p = player(message.from_user.id)
    records = p["history"][-10:]
    bot.reply_to(message, "\n".join(records) if records else "Henüz işlem yok.")

bot.infinity_polling()
