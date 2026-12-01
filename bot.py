import os
import requests
from flask import Flask, request

app = Flask(__name__)

TOKEN = os.getenv("BALE_BOT_TOKEN")
SECRET = os.getenv("WEBHOOK_SECRET")

API = f"https://tapi.bale.ai/bot{TOKEN}/"

MAIN_MENU = {
    "keyboard": [
        ["🌍 انتخاب کشور", "👤 پروفایل"],
        ["💰 خزانه", "🏭 کارخانه‌ها و معادن"],
        ["🌾 کشاورزی", "🛒 فروشگاه منابع"],
        ["⚙️ تجهیزات", "🚚 انتقال"],
        ["🤝 تجارت", "🏛 اتحادها"],
        ["📢 اعلامیه", "🌐 رقابت کشورها"],
        ["🏆 رتبه‌بندی", "📜 گزارش رویدادها"]
    ],
    "resize_keyboard": True
}

def send_message(chat_id, text, keyboard=None):
    data = {"chat_id": chat_id, "text": text}
    if keyboard:
        data["reply_markup"] = keyboard
    requests.post(API + "sendMessage", json=data, timeout=20)

@app.route("/", methods=["GET"])
def home():
    return "Bot is running"

@app.route("/webhook/" + str(SECRET), methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}
    message = data.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "").strip()

    if not chat_id:
        return {"ok": True}

    if text in ["/start", "شروع"]:
        send_message(
            chat_id,
            "🌍 به بازی جنگ جهانی ایرانیان خوش آمدی!\nاز منوی زیر یک بخش را انتخاب کن:",
            MAIN_MENU
        )
    else:
        answers = {
            "🌍 انتخاب کشور": "🏳️ بخش انتخاب کشور به‌زودی آماده می‌شود.",
            "👤 پروفایل": "👤 پروفایل بازیکن",
            "💰 خزانه": "💰 موجودی خزانه کشور",
            "🏭 کارخانه‌ها و معادن": "🏭 بخش کارخانه‌ها و معادن",
            "🌾 کشاورزی": "🌾 بخش کشاورزی",
            "🛒 فروشگاه منابع": "🛒 فروشگاه منابع",
            "⚙️ تجهیزات": "⚙️ فروشگاه تجهیزات بازی",
            "🚚 انتقال": "🚚 انتقال منابع و پول",
            "🤝 تجارت": "🤝 تجارت با کشورهای دیگر",
            "🏛 اتحادها": "🏛 بخش اتحادها",
            "📢 اعلامیه": "📢 بخش اعلامیه‌ها",
            "🌐 رقابت کشورها": "🌐 بخش رقابت کشورها",
            "🏆 رتبه‌بندی": "🏆 رتبه‌بندی کشورها",
            "📜 گزارش رویدادها": "📜 گزارش رویدادهای بازی"
        }

        answer = answers.get(text, "لطفاً از دکمه‌های منو استفاده کن.")
        send_message(chat_id, answer, MAIN_MENU)

    return {"ok": True}
iranworld2026secret
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
