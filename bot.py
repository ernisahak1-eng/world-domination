import os
import time
import hmac
import logging
import random
from contextlib import contextmanager
from datetime import datetime, timezone
import os
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, abort

# ------------------------------------------------------------
# World Domination - Bale chat bot
# Render start command: gunicorn bot:app
# Required env: BALE_BOT_TOKEN, WEBHOOK_SECRET, DATABASE_URL
# Optional env: BALE_CHANNEL_ID, BASE_URL, ADMIN_IDS
# ------------------------------------------------------------

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("world-domination")

TOKEN = os.getenv("BALE_BOT_TOKEN", "").strip()
SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
CHANNEL_ID = os.getenv("BALE_CHANNEL_ID", "").strip()
BASE_URL = os.getenv("BASE_URL", "https://world-domination-ntlt.onrender.com").rstrip("/")
ADMIN_IDS = {x.strip() for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}

if not TOKEN or not SECRET or not DATABASE_URL:
    log.warning("Missing one or more required environment variables.")

API = f"https://tapi.bale.ai/bot{TOKEN}/"
app = Flask(__name__)

COUNTRIES = [
    "ایران", "ترکیه", "عراق", "افغانستان", "پاکستان",
    "هند", "چین", "ژاپن", "کره جنوبی", "روسیه",
    "اوکراین", "آلمان", "فرانسه", "بریتانیا", "ایتالیا",
    "اسپانیا", "مصر", "عربستان", "برزیل", "کانادا"
]

# نام‌ها صرفاً آیتم‌های نمایشی بازی‌اند؛ نبردها فقط امتیازی و خیالی‌اند.
EQUIPMENT = [
    ("تجهیزات زمینی", [
        ("خودروی زرهی", 4000, 8), ("تانک سبک", 5500, 12),
        ("تانک سنگین", 8000, 18), ("توپخانه بازی", 6500, 14),
        ("سامانه پشتیبانی", 9000, 20)
    ]),
    ("تجهیزات هوایی", [
        ("هواپیمای گشتی", 15000, 25), ("جنگنده بازی", 22000, 35),
        ("هواپیمای ترابری", 18000, 22), ("بالگرد امدادی", 16000, 20),
        ("پهپاد شناسایی بازی", 17000, 24)
    ]),
    ("پدافند", [
        ("S-300", 40000, 30), ("S-400", 55000, 42),
        ("Patriot", 50000, 38), ("THAAD", 65000, 48),
        ("Iron Dome", 42000, 32), ("سامانه دفاعی A", 47000, 35),
        ("سامانه دفاعی B", 52000, 40), ("سامانه دفاعی C", 58000, 44),
        ("سامانه دفاعی D", 62000, 46), ("سامانه دفاعی E", 70000, 52)
    ])
]

FACTORIES = [
    ("کارخانه فولاد", "فولاد", 12000, 8),
    ("کارخانه سیمان", "سیمان", 10000, 7),
    ("کارخانه خودرو", "خودرو", 18000, 5),
    ("کارخانه دارو", "دارو", 15000, 6),
    ("کارخانه پوشاک", "پارچه", 9000, 9),
    ("کارخانه شیشه", "شیشه", 11000, 7),
    ("کارخانه پلاستیک", "پلاستیک", 13000, 8),
    ("کارخانه کاغذ", "کاغذ", 9500, 8),
    ("کارخانه الکترونیک", "قطعه الکترونیکی", 22000, 4),
    ("کارخانه غذایی", "مواد غذایی", 8000, 12),
    ("کارخانه ابزار", "ابزار", 14000, 6),
    ("کارخانه باتری", "باتری", 17000, 5),
    ("کارخانه مبلمان", "مبلمان", 12500, 6),
    ("کارخانه سرامیک", "سرامیک", 10500, 7),
    ("کارخانه لاستیک", "لاستیک", 16000, 5),
    ("کارخانه ماشین‌آلات", "ماشین‌آلات", 24000, 3),
    ("کارخانه بسته‌بندی", "بسته‌بندی", 8500, 10),
    ("کارخانه نساجی", "پارچه", 11500, 8),
    ("کارخانه پالایش", "سوخت", 25000, 4),
    ("کارخانه مصالح", "مصالح", 10000, 9),
]

MINES = [
    ("معدن آهن", "سنگ آهن", 10000, 10), ("معدن مس", "مس", 13000, 8),
    ("معدن طلا", "طلا", 30000, 2), ("معدن نقره", "نقره", 22000, 3),
    ("معدن زغال‌سنگ", "زغال‌سنگ", 9000, 12), ("معدن بوکسیت", "بوکسیت", 12000, 8),
    ("معدن اورانیوم بازی", "کانی ویژه", 35000, 1), ("معدن نمک", "نمک", 7000, 14),
    ("معدن سرب", "سرب", 11000, 7), ("معدن روی", "روی", 11500, 7),
    ("معدن سنگ آهک", "سنگ آهک", 8000, 12), ("معدن گچ", "گچ", 7500, 12),
    ("معدن فسفات", "فسفات", 14000, 6), ("معدن لیتیوم", "لیتیوم", 26000, 3),
    ("معدن کبالت", "کبالت", 21000, 4), ("معدن منگنز", "منگنز", 12500, 7),
    ("معدن گوگرد", "گوگرد", 9000, 9), ("معدن مرمر", "مرمر", 15000, 5),
    ("معدن گرانیت", "گرانیت", 13500, 6), ("معدن سیلیس", "سیلیس", 12000, 8),
]

FARMS = [
    ("مزرعه گندم", "گندم", 5000, 12), ("مزرعه برنج", "برنج", 6500, 10),
    ("مزرعه ذرت", "ذرت", 5500, 11), ("باغ میوه", "میوه", 7000, 9),
    ("دامداری", "محصول دامی", 9000, 7), ("گلخانه", "سبزیجات", 8000, 10),
    ("مزرعه پنبه", "پنبه", 7500, 8), ("زنبورداری", "عسل", 6000, 6),
    ("شیلات", "ماهی", 8500, 8), ("مزرعه نیشکر", "نیشکر", 6500, 10),
    ("مزرعه چای", "چای", 7000, 8), ("باغ زیتون", "زیتون", 7500, 7),
    ("مزرعه سیب‌زمینی", "سیب‌زمینی", 5500, 11), ("مزرعه گوجه", "گوجه", 5000, 12),
    ("مزرعه پیاز", "پیاز", 4800, 12), ("مرغداری", "تخم‌مرغ", 8000, 9),
    ("گاوداری", "شیر", 9500, 8), ("باغ خرما", "خرما", 7000, 7),
    ("مزرعه سویا", "سویا", 6500, 9), ("مزرعه جو", "جو", 5200, 11),
]

MAIN_MENU = [
    ["👤 وضعیت کشور", "🏭 کارخانه‌ها"],
    ["⛏ معادن", "🌾 کشاورزی"],
    ["🛒 فروش منابع", "🧰 خرید تجهیزات"],
    ["⚔️ رقابت امتیازی", "🛡 دفاع کشور"],
    ["🤝 اتحادها", "💸 انتقال پول"],
    ["📢 اعلامیه", "🏆 رتبه‌بندی"],
    ["📊 آمار کشور", "📰 گزارش رویدادها"],
]

@contextmanager
def db():
    conn = psycopg2.connect(DATABASE_URL, sslmode="require", cursor_factory=RealDictCursor)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    if not DATABASE_URL:
        return
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
            CREATE TABLE IF NOT EXISTS players(
              user_id BIGINT PRIMARY KEY, chat_id BIGINT NOT NULL,
              username TEXT, country TEXT UNIQUE, money BIGINT NOT NULL DEFAULT 100000,
              attack BIGINT NOT NULL DEFAULT 0, defense BIGINT NOT NULL DEFAULT 0,
              alliance TEXT, state TEXT, created_at TIMESTAMPTZ DEFAULT NOW(),
              last_tick TIMESTAMPTZ DEFAULT NOW()
            )""")
            cur.execute("""
            CREATE TABLE IF NOT EXISTS buildings(
              id BIGSERIAL PRIMARY KEY, user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
              kind TEXT NOT NULL, name TEXT NOT NULL, product TEXT NOT NULL,
              cost BIGINT NOT NULL, rate INTEGER NOT NULL, quantity INTEGER NOT NULL DEFAULT 1
            )""")
            cur.execute("""
            CREATE TABLE IF NOT EXISTS inventory(
              user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
              item TEXT NOT NULL, amount BIGINT NOT NULL DEFAULT 0,
              PRIMARY KEY(user_id,item)
            )""")
            cur.execute("""
            CREATE TABLE IF NOT EXISTS alliances(
              name TEXT PRIMARY KEY, leader_id BIGINT NOT NULL REFERENCES players(user_id),
              created_at TIMESTAMPTZ DEFAULT NOW()
            )""")
            cur.execute("""
            CREATE TABLE IF NOT EXISTS events(
              id BIGSERIAL PRIMARY KEY, message TEXT NOT NULL,
              created_at TIMESTAMPTZ DEFAULT NOW()
            )""")
            cur.execute("""
            CREATE TABLE IF NOT EXISTS equipment(
              user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
              item TEXT NOT NULL, amount INTEGER NOT NULL DEFAULT 0,
              points INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,item)
            )""")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at DESC)")            cur.execute("""
            CREATE TABLE IF NOT EXISTS trade_requests(
                id BIGSERIAL PRIMARY KEY,
                sender_id BIGINT REFERENCES players(user_id),
                receiver_id BIGINT REFERENCES players(user_id),
                trade_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS battles(
                id BIGSERIAL PRIMARY KEY,
                attacker_id BIGINT REFERENCES players(user_id),
                defender_id BIGINT REFERENCES players(user_id),
                equipment TEXT NOT NULL,
                damage INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
            """)

            cur.execute("""
            ALTER TABLE players
            ADD COLUMN IF NOT EXISTS damage INTEGER NOT NULL DEFAULT 0
            """)
        conn.commit()

def bale(method, payload):
    if not TOKEN:
        log.error("BALE_BOT_TOKEN is missing")
        return {}
    try:
        r = requests.post(API + method, json=payload, timeout=20)
        r.raise_for_status()
        data = r.json()
        if data.get("ok") is False:
            log.error("Bale API error: %s", data)
        return data
    except Exception:
        log.exception("Bale API request failed")
        return {}

def keyboard(rows=None):
    rows = rows or MAIN_MENU
    rows = rows + [["⬅️ برگشت به صفحهٔ قبل", "🏠 منوی اصلی"]]
    return {"keyboard": rows, "resize_keyboard": True, "is_persistent": True}

def send(chat_id, text, rows=None):
    return bale("sendMessage", {
        "chat_id": int(chat_id), "text": text,
        "reply_markup": keyboard(rows),
        "disable_web_page_preview": True
    })

def set_state(user_id, state):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE players SET state=%s WHERE user_id=%s", (state, user_id))

def get_player(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM players WHERE user_id=%s", (user_id,))
            return cur.fetchone()

def event(message):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO events(message) VALUES(%s)", (message,))

def register_webhook():
    if not TOKEN or not SECRET:
        return
    url = f"{BASE_URL}/webhook/{SECRET}"
    bale("setWebhook", {"url": url})

def ensure_player(user_id, chat_id, username):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
              INSERT INTO players(user_id,chat_id,username)
              VALUES(%s,%s,%s)
              ON CONFLICT(user_id) DO UPDATE SET chat_id=EXCLUDED.chat_id, username=EXCLUDED.username
            """, (user_id, chat_id, username or ""))

def country_page(chat_id, page=0):
    start = page * 8
    chunk = COUNTRIES[start:start+8]
    rows = [[c] for c in chunk]
    nav = []
    if page > 0: nav.append("⬅️ کشورهای قبلی")
    if start + 8 < len(COUNTRIES): nav.append("کشورهای بعدی ➡️")
    if nav: rows.append(nav)
    send(chat_id, "🌍 کشور خود را انتخاب کنید:\nهر بازیکن فقط می‌تواند یک کشور انتخاب کند.", rows)

def status_text(user_id):
    p = get_player(user_id)
    if not p or not p["country"]:
        return "هنوز کشوری انتخاب نکرده‌اید."
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COALESCE(SUM(quantity),0) AS n FROM buildings WHERE user_id=%s", (user_id,))
            buildings_count = cur.fetchone()["n"]
            cur.execute("SELECT COALESCE(SUM(amount),0) AS n FROM equipment WHERE user_id=%s", (user_id,))
            equip_count = cur.fetchone()["n"]
    alliance = p["alliance"] or "بدون اتحاد"
    return (f"🌍 کشور شما: {p['country']}\n"
            f"💰 پول کشور: {p['money']:,}\n"
            f"🧰 تعداد تجهیزات: {equip_count}\n"
            f"⚔️ قدرت حمله: {p['attack']}\n"
            f"🛡 قدرت دفاع: {p['defense']}\n"
            f"🤝 اتحاد: {alliance}\n"
            f"🏗 تعداد ساختمان‌ها: {buildings_count}")

def accrue(user_id):
    # تولید ساعتی حتی در زمان آفلاین بودن؛ محاسبه هنگام ورود/تعامل بعدی انجام می‌شود.
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT EXTRACT(EPOCH FROM (NOW()-last_tick))/3600 AS hours FROM players WHERE user_id=%s FOR UPDATE", (user_id,))
            row = cur.fetchone()
            if not row: return
            hours = max(0, min(int(row["hours"] or 0), 24*30))
            if hours < 1: return
            cur.execute("SELECT product, SUM(rate*quantity) AS amount FROM buildings WHERE user_id=%s GROUP BY product", (user_id,))
            for r in cur.fetchall():
                amount = int(r["amount"] * hours)
                if amount:
                    cur.execute("""
                      INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s)
                      ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount
                    """, (user_id, r["product"], amount))
            cur.execute("UPDATE players SET last_tick=last_tick + (%s * INTERVAL '1 hour') WHERE user_id=%s", (hours, user_id))

def buy_building(chat_id, user_id, kind, entry):
    name, product, cost, rate = entry
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT money FROM players WHERE user_id=%s FOR UPDATE", (user_id,))
            p = cur.fetchone()
            if not p or p["money"] < cost:
                send(chat_id, f"❌ پول کشور کافی نیست.\nقیمت: {cost:,}")
                return
            cur.execute("UPDATE players SET money=money-%s WHERE user_id=%s", (cost, user_id))
            cur.execute("""
              INSERT INTO buildings(user_id,kind,name,product,cost,rate)
              VALUES(%s,%s,%s,%s,%s,%s)
            """, (user_id, kind, name, product, cost, rate))
        conn.commit()
    event(f"{name} برای یک کشور خریداری شد.")
    send(chat_id, f"✅ {name} خریداری شد.\nتولید: {rate} واحد در ساعت\nمحصول: {product}")

def building_menu(chat_id, kind, items):
    rows = [[f"{x[0]} | {x[2]:,}"] for x in items]
    send(chat_id, f"برای خرید {kind} یکی از گزینه‌ها را انتخاب کنید:", rows)

def buy_equipment(chat_id, user_id, category):
    for cat, items in EQUIPMENT:
        if cat == category:
            rows = [[f"{name} | {cost:,}"] for name,cost,pts in items]
            send(chat_id, f"🧰 {category}\nیک مورد را انتخاب کنید:", rows)
            return

def inventory_text(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT item,amount FROM inventory WHERE user_id=%s AND amount>0 ORDER BY item", (user_id,))
            rows = cur.fetchall()
    if not rows: return "انبار شما فعلاً خالی است."
    return "📦 موجودی انبار:\n" + "\n".join(f"• {r['item']}: {r['amount']:,}" for r in rows)

def show_rank(chat_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT country,money,attack,defense FROM players WHERE country IS NOT NULL ORDER BY (money+attack*100+defense*100) DESC LIMIT 10")
            rows = cur.fetchall()
    if not rows: return send(chat_id, "هنوز رتبه‌بندی‌ای وجود ندارد.")
    text = "🏆 رتبه‌بندی کشورها\n" + "\n".join(
        f"{i}. {r['country']} | پول: {r['money']:,} | امتیاز: {r['attack']+r['defense']}"
        for i,r in enumerate(rows,1))
    send(chat_id, text)

def alliance_menu(chat_id):
    send(chat_id, "🤝 بخش اتحادها:", [
        ["➕ ساخت اتحاد", "🔎 پیوستن به اتحاد"],
        ["🚪 خروج از اتحاد", "📋 فهرست اتحادها"]
    ])

def process_text(chat_id, user_id, text, username=""):
    p = get_player(user_id)
    if not p or not p["country"]:
        if text == "/start":
            country_page(chat_id)
        elif text in COUNTRIES:
            with db() as conn:
                with conn.cursor() as cur:
                    # Serialize selection for the same country, then enforce one-country-per-player.
                    cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (text,))
                    cur.execute("SELECT 1 FROM players WHERE country=%s", (text,))
                    occupied = cur.fetchone()
                    cur.execute("UPDATE players SET country=%s WHERE user_id=%s AND country IS NULL",
                                (text,user_id)) if not occupied else None
                    ok = (not occupied) and cur.rowcount == 1
            if ok:
                event(f"کشور {text} به یک بازیکن واگذار شد.")
                send(chat_id, f"✅ کشور {text} برای شما ثبت شد.\n\n{status_text(user_id)}")
            else:
                send(chat_id, "❌ این کشور قبلاً انتخاب شده یا شما قبلاً کشور دارید.")
                country_page(chat_id)
        elif text == "کشورهای بعدی ➡️":
            country_page(chat_id, 1)
        elif text == "⬅️ کشورهای قبلی":
            country_page(chat_id, 0)
        else:
            send(chat_id, "برای شروع /start را بزنید.")
        return

    accrue(user_id)
    p = get_player(user_id)
    state = p["state"]

    if state == "announcement":
        if len(text.strip()) < 2:
            send(chat_id, "متن اعلامیه خیلی کوتاه است. دوباره بنویسید:")
            return
        if not CHANNEL_ID:
            send(chat_id, "❌ شناسه کانال در تنظیمات Render ثبت نشده است. متغیر BALE_CHANNEL_ID را اضافه کنید.")
            set_state(user_id, None)
            return
        channel_message = f"📢 اعلامیه کشور {p['country']}\n\n{text.strip()}\n\n— منتشرشده از طرف {p['country']}"
        result = bale("sendMessage", {"chat_id": CHANNEL_ID, "text": channel_message, "disable_web_page_preview": True})
        if result.get("ok") is True or "result" in result:
            event(f"اعلامیه کشور {p['country']} منتشر شد.")
            send(chat_id, "✅ اعلامیه شما با نام کشورتان در کانال منتشر شد.")
        else:
            send(chat_id, "❌ ارسال اعلامیه انجام نشد. بررسی کنید ربات در کانال مدیر و دارای اجازه ارسال پیام باشد و شناسه کانال درست باشد.")
        set_state(user_id, None)
        return

    if state == "transfer_target":
        if not text.isdigit():
            send(chat_id, "شناسه عددی بازیکن را بفرستید:")
            return
        set_state(user_id, "transfer_amount:" + text)
        send(chat_id, "مبلغ انتقال را به عدد بفرستید:")
        return
    if state and state.startswith("transfer_amount:"):
        target = int(state.split(":",1)[1])
        if not text.isdigit() or int(text) < 1:
            send(chat_id, "مبلغ معتبر وارد کنید:")
            return
        amount = int(text)
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT money FROM players WHERE user_id=%s FOR UPDATE", (user_id,))
                sender = cur.fetchone()
                cur.execute("SELECT user_id FROM players WHERE user_id=%s", (target,))
                receiver = cur.fetchone()
                if not receiver or not sender or sender["money"] < amount:
                    send(chat_id, "❌ بازیکن پیدا نشد یا پول کشور کافی نیست.")
                    set_state(user_id, None)
                    return
                cur.execute("UPDATE players SET money=money-%s WHERE user_id=%s", (amount,user_id))
                cur.execute("UPDATE players SET money=money+%s WHERE user_id=%s", (amount,target))
                cur.execute("UPDATE players SET state=NULL WHERE user_id=%s", (user_id,))
            conn.commit()
        send(chat_id, f"✅ مبلغ {amount:,} منتقل شد.")
        return
    if state == "alliance_create":
        name = text.strip()[:40]
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT alliance FROM players WHERE user_id=%s", (user_id,))
                if cur.fetchone()["alliance"]:
                    send(chat_id, "شما از قبل عضو یک اتحاد هستید.")
                    return
                cur.execute("INSERT INTO alliances(name,leader_id) VALUES(%s,%s) ON CONFLICT DO NOTHING", (name,user_id))
                if cur.rowcount:
                    cur.execute("UPDATE players SET alliance=%s,state=NULL WHERE user_id=%s", (name,user_id))
                    ok = True
                else: ok = False
            conn.commit()
        send(chat_id, "✅ اتحاد ساخته شد." if ok else "❌ این نام اتحاد قبلاً ثبت شده است.")
        return
    if state == "alliance_join":
        name = text.strip()
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM alliances WHERE name=%s", (name,))
                exists = cur.fetchone()
                cur.execute("SELECT alliance FROM players WHERE user_id=%s", (user_id,))
                current = cur.fetchone()["alliance"]
                if exists and not current:
                    cur.execute("UPDATE players SET alliance=%s,state=NULL WHERE user_id=%s", (name,user_id))
                    ok = True
                else: ok = False
            conn.commit()
        send(chat_id, "✅ به اتحاد پیوستید." if ok else "❌ اتحاد پیدا نشد یا شما عضو اتحاد دیگری هستید.")
        return

    # Navigation and main menu
    if text in ("/start", "🏠 منوی اصلی", "⬅️ برگشت به صفحهٔ قبل"):
        set_state(user_id, None)
        send(chat_id, status_text(user_id))
        return
    if text == "👤 وضعیت کشور":
        send(chat_id, status_text(user_id)); return
    if text == "🏭 کارخانه‌ها":
        building_menu(chat_id, "کارخانه", FACTORIES); return
    if text == "⛏ معادن":
        building_menu(chat_id, "معدن", MINES); return
    if text == "🌾 کشاورزی":
        building_menu(chat_id, "مزرعه", FARMS); return
    if text == "🛒 فروش منابع":
        send(chat_id, inventory_text(user_id), [["💰 فروش محصول"],["📦 مشاهده انبار"]]); return
    if text == "📦 مشاهده انبار":
        send(chat_id, inventory_text(user_id)); return
    if text == "💰 فروش محصول":
        set_state(user_id, "sell_item")
        send(chat_id, inventory_text(user_id) + "\n\nنام محصولی را که می‌خواهید بفروشید بفرستید:")
        return
    if state == "sell_item":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT amount FROM inventory WHERE user_id=%s AND item=%s", (user_id,text))
                item = cur.fetchone()
        if not item or item["amount"] <= 0:
            send(chat_id, "این محصول در انبار شما نیست. نام محصول را دقیقاً از فهرست بفرستید:")
            return
        set_state(user_id, "sell_amount:" + text)
        send(chat_id, f"چه تعداد از «{text}» را می‌فروشید؟")
        return
    if state and state.startswith("sell_amount:"):
        item_name = state.split(":",1)[1]
        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید:")
            return
        amount = int(text)
        price = 100
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT amount FROM inventory WHERE user_id=%s AND item=%s FOR UPDATE", (user_id,item_name))
                row = cur.fetchone()
                if not row or row["amount"] < amount:
                    send(chat_id, "❌ موجودی کافی نیست.")
                    return
                cur.execute("UPDATE inventory SET amount=amount-%s WHERE user_id=%s AND item=%s", (amount,user_id,item_name))
                cur.execute("UPDATE players SET money=money+%s,state=NULL WHERE user_id=%s", (amount*price,user_id))
            conn.commit()
        send(chat_id, f"✅ فروش انجام شد.\nمحصول: {item_name}\nتعداد: {amount:,}\nدریافتی: {amount*price:,}", [["🛒 بازگشت به فروش منابع"],["🏠 منوی اصلی"]])
        return
    if text == "🛒 بازگشت به فروش منابع":
        send(chat_id, inventory_text(user_id), [["💰 فروش محصول"],["📦 مشاهده انبار"]]); return
    if text == "🧰 خرید تجهیزات":
        send(chat_id, "نوع تجهیزات را انتخاب کنید:", [[x[0]] for x in EQUIPMENT]); return
    for cat, items in EQUIPMENT:
        if text == cat:
            buy_equipment(chat_id,user_id,cat); return
        for name,cost,pts in items:
            if text == f"{name} | {cost:,}":
                with db() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT money FROM players WHERE user_id=%s FOR UPDATE",(user_id,))
                        money = cur.fetchone()["money"]
                        if money < cost:
                            send(chat_id, "❌ پول کشور کافی نیست."); return
                        cur.execute("""
                          INSERT INTO equipment(user_id,item,amount,points) VALUES(%s,%s,1,%s)
                          ON CONFLICT(user_id,item) DO UPDATE SET amount=equipment.amount+1
                        """,(user_id,name,pts))
                        cur.execute("UPDATE players SET money=money-%s,attack=attack+%s WHERE user_id=%s",(cost,pts,user_id))
                    conn.commit()
                send(chat_id,f"✅ {name} خریداری شد. امتیاز بازی: {pts}"); return
    # Building choice matching
    for kind, items in [("کارخانه",FACTORIES),("معدن",MINES),("مزرعه",FARMS)]:
        for entry in items:
            if text == f"{entry[0]} | {entry[2]:,}":
                buy_building(chat_id,user_id,kind,entry); return
    if text == "⚔️ رقابت امتیازی":
        set_state(user_id, "contest_target")
        send(chat_id, "شناسه عددی بازیکن رقیب را بفرستید. نتیجه فقط بر اساس امتیازهای خیالی بازی محاسبه می‌شود:")
        return
    if state == "contest_target":
        if not text.isdigit():
            send(chat_id, "شناسه عددی بازیکن را بفرستید:"); return
        target = int(text)
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT country,attack,defense FROM players WHERE user_id=%s",(target,))
                opponent=cur.fetchone()
                cur.execute("SELECT attack,defense FROM players WHERE user_id=%s",(user_id,))
                own=cur.fetchone()
                if not opponent or target == user_id:
                    send(chat_id,"بازیکن معتبر نیست."); return
                myscore = own["attack"] + random.randint(0,20)
                theirscore = opponent["defense"] + random.randint(0,20)
                result = "🏆 در رقابت امتیازی برنده شدید!" if myscore >= theirscore else "این بار رقیب امتیاز بیشتری گرفت."
                cur.execute("UPDATE players SET state=NULL WHERE user_id=%s",(user_id,))
            conn.commit()
        event(f"رقابت امتیازی میان دو کشور انجام شد.")
        send(chat_id,f"{result}\nامتیاز شما: {myscore}\nامتیاز رقیب: {theirscore}")
        return
    if text == "🛡 دفاع کشور":
        send(chat_id, "دفاع کشور بر اساس امتیاز دفاعی شما محاسبه می‌شود.\n" + status_text(user_id)); return
    if text == "🤝 اتحادها":
        alliance_menu(chat_id); return
    if text == "➕ ساخت اتحاد":
        set_state(user_id,"alliance_create"); send(chat_id,"نام اتحاد جدید را بنویسید:"); return
    if text == "🔎 پیوستن به اتحاد":
        set_state(user_id,"alliance_join"); send(chat_id,"نام اتحاد موردنظر را دقیق بنویسید:"); return
    if text == "🚪 خروج از اتحاد":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE players SET alliance=NULL WHERE user_id=%s",(user_id,))
            conn.commit()
        send(chat_id,"از اتحاد خارج شدید."); return
    if text == "📋 فهرست اتحادها":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name FROM alliances ORDER BY name LIMIT 30")
                names=[r["name"] for r in cur.fetchall()]
        send(chat_id,"اتحادها:\n" + ("\n".join(names) if names else "هنوز اتحادی ساخته نشده است.")); return
    if text == "💸 انتقال پول":
        set_state(user_id,"transfer_target")
        send(chat_id,"شناسه عددی بازیکنی را که می‌خواهید به او پول بدهید ارسال کنید:"); return
    if text == "📢 اعلامیه":
        set_state(user_id,"announcement")
        send(chat_id,"📢 اعلامیهٔ خود را بنویسید:")
        return
    if text == "🏆 رتبه‌بندی":
        show_rank(chat_id); return
    if text == "📊 آمار کشور":
        send(chat_id,status_text(user_id) + "\n\n" + inventory_text(user_id)); return
    if text == "📰 گزارش رویدادها":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT message,created_at FROM events ORDER BY id DESC LIMIT 10")
                rows=cur.fetchall()
        out = "\n".join(f"• {r['message']} ({r['created_at'].strftime('%Y-%m-%d %H:%M')})" for r in rows)
        send(chat_id,"📰 آخرین رویدادها:\n" + (out or "هنوز رویدادی ثبت نشده است.")); return

    send(chat_id, "این گزینه شناخته نشد. از دکمه‌های منو استفاده کنید.")

@app.route("/", methods=["GET"])
def home():
    return "World Domination Bale bot is running.", 200

@app.route("/health", methods=["GET"])
def health():
    return {"status":"ok"}, 200

@app.route("/webhook/<secret>", methods=["POST"])
def webhook(secret):
    if not SECRET or not hmac.compare_digest(secret, SECRET):
        abort(403)
    update = request.get_json(silent=True) or {}
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return {"ok": True}
    chat = msg.get("chat") or {}
    sender = msg.get("from") or {}
    text = (msg.get("text") or "").strip()
    if not chat.get("id") or not sender.get("id") or not text:
        return {"ok": True}
    user_id = int(sender["id"])
    chat_id = int(chat["id"])
    try:
        ensure_player(user_id, chat_id, sender.get("username",""))
        process_text(chat_id,user_id,text,sender.get("username",""))
    except Exception:
        log.exception("Update processing failed")
        send(chat_id,"⚠️ خطایی رخ داد. لطفاً دوباره تلاش کنید.")
    return {"ok": True}

try:
    init_db()
    register_webhook()
except Exception:
    log.exception("Startup initialization failed")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT","10000")))
