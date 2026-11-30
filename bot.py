
import os
import time
import requests

TOKEN = os.getenv("BALE_BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("Bot token is not configured")

API = f"https://tapi.bale.ai/bot{TOKEN}/"

def send_message(chat_id, text):
    requests.post(
        API + "sendMessage",
        json={
            "chat_id": chat_id,
            "text": text
        },
        timeout=30
    )

def handle_message(message):
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()

    commands = {
        "/start": "🌍 به بازی جنگ جهانی ایرانیان خوش آمدی!\nبرای انتخاب کشور /country را بزن.",
        "/country": "🏳️ بخش انتخاب کشور",
        "/profile": "👤 پروفایل بازیکن",
        "/economy": "🏭 اقتصاد کشور",
        "/factory": "🏗 کارخانه‌ها",
        "/mine": "⛏ معادن",
        "/treasury": "💰 خزانه کشور",
        "/power": "⚡ نیروگاه‌ها",
        "/trade": "🚢 تجارت جهانی",
        "/diplomacy": "🤝 دیپلماسی",
        "/alliance": "🤝 اتحادها",
        "/army": "🛡 نیروهای بازی",
        "/equipment": "⚙️ تجهیزات بازی",
        "/war": "🌍 رقابت‌های بازی",
    }

    answer = commands.get(
        text,
        "فرمان را نمی‌شناسم. برای شروع /start را بفرست."
    )

    send_message(chat_id, answer)

def main():
    offset = None

    while True:
        try:
            params = {"timeout": 25}
            if offset is not None:
                params["offset"] = offset

            response = requests.get(
                API + "getUpdates",
                params=params,
                timeout=35
            )

            data = response.json()

            if not data.get("ok"):
                time.sleep(5)
                continue

            for update in data.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message")

                if message:
                    handle_message(message)

        except Exception as error:
            print("Error:", error)
            time.sleep(5)

if __name__ == "__main__":
    main()
