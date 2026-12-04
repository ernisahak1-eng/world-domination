import os
import hmac
import logging
import random
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone

import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, abort

# ============================================================
# WORLD DOMINATION - BALE BOT
# Render Start Command: gunicorn bot:app
# ============================================================

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("world-domination")

TOKEN = os.getenv("BALE_BOT_TOKEN", "").strip()
SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
CHANNEL_ID = os.getenv("BALE_CHANNEL_ID", "").strip()
REQUIRED_CHANNEL = "@iranianworldwar1"
BASE_URL = os.getenv("BASE_URL", "https://world-domination-ntlt.onrender.com").rstrip("/")
BOT_USERNAME = os.getenv("BALE_BOT_USERNAME", "").strip().lstrip("@")

ADMIN_IDS = {"1827673817"}
ADMIN_IDS.update(x.strip() for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip())

MAX_MONEY = 9_000_000_000_000_000_000
HOURLY_INCOME_CAP = 500_000
URANIUM_PRICE = 25
INVITE_REWARD = 150_000
API = f"https://tapi.bale.ai/bot{TOKEN}/"
app = Flask(__name__)

COUNTRIES = [
    "ایران", "ترکیه", "عراق", "افغانستان", "پاکستان", "هند", "چین",
    "ژاپن", "کره جنوبی", "روسیه", "اوکراین", "آلمان", "فرانسه",
    "بریتانیا", "ایتالیا", "اسپانیا", "مصر", "عربستان", "برزیل", "کانادا"
]

GROUND_EQUIPMENT = [
    ("واحد زمینی سبک", 4000, 8000, 30000),
    ("واحد زمینی پیشرفته", 8000, 16000, 45000),
    ("واحد پشتیبانی", 9000, 12000, 50000),
    ("واحد امدادی", 7000, 5000, 40000),
    ("واحد لجستیکی", 11000, 10000, 55000)
]
AIR_EQUIPMENT = [
    ("B-2", 2000000, 600000, 800000), ("F-35", 1500000, 500000, 700000),
    ("F-22", 1400000, 480000, 680000), ("Su-57", 1300000, 450000, 650000),
    ("Rafale", 1100000, 400000, 600000),
    ("Eurofighter Typhoon", 1000000, 380000, 580000),
    ("F-15", 850000, 340000, 550000), ("F-16", 700000, 300000, 500000),
    ("Su-35", 650000, 280000, 480000), ("MiG-29", 500000, 230000, 430000),
    ("Gripen", 400000, 200000, 400000), ("Mirage 2000", 300000, 160000, 350000),
    ("Tornado", 200000, 120000, 300000), ("A-10", 100000, 80000, 250000),
    ("واحد هوایی سبک", 50000, 50000, 200000)
]
DEFENSE_EQUIPMENT = [
    ("Patriot", 900000, 600000, 1000000), ("S-400", 850000, 550000, 950000),
    ("THAAD", 800000, 500000, 900000), ("S-300", 650000, 450000, 850000),
    ("David's Sling", 500000, 350000, 750000), ("Iron Dome", 400000, 300000, 700000),
    ("NASAMS", 300000, 220000, 600000), ("Buk", 220000, 150000, 500000),
    ("Tor", 120000, 80000, 400000), ("سامانه دفاعی سبک", 50000, 30000, 300000)
]
EQUIPMENT_CATEGORIES = {
    "نیروهای زمینی": GROUND_EQUIPMENT,
    "نیروهای هوایی": AIR_EQUIPMENT,
    "سامانه‌های پدافندی": DEFENSE_EQUIPMENT
}
FACTORIES = [
    ("کارخانه فولاد", "فولاد", 12000, 8), ("کارخانه سیمان", "سیمان", 10000, 7),
    ("کارخانه خودرو", "خودرو", 18000, 5), ("کارخانه دارو", "دارو", 15000, 6),
    ("کارخانه پوشاک", "پارچه", 9000, 9), ("کارخانه شیشه", "شیشه", 11000, 7),
    ("کارخانه پلاستیک", "پلاستیک", 13000, 8), ("کارخانه کاغذ", "کاغذ", 9500, 8),
    ("کارخانه الکترونیک", "قطعه الکترونیکی", 22000, 4),
    ("کارخانه غذایی", "مواد غذایی", 8000, 12), ("کارخانه ابزار", "ابزار", 14000, 6),
    ("کارخانه باتری", "باتری", 17000, 5), ("کارخانه مبلمان", "مبلمان", 12500, 6),
    ("کارخانه سرامیک", "سرامیک", 10500, 7), ("کارخانه لاستیک", "لاستیک", 16000, 5),
    ("کارخانه ماشین‌آلات", "ماشین‌آلات", 24000, 3),
    ("کارخانه بسته‌بندی", "بسته‌بندی", 8500, 10), ("کارخانه نساجی", "پارچه", 11500, 8),
    ("کارخانه پالایش", "سوخت", 25000, 4), ("کارخانه مصالح", "مصالح", 10000, 9)
]
MINES = [
    ("معدن آهن", "سنگ آهن", 10000, 10), ("معدن مس", "مس", 13000, 8),
    ("معدن طلا", "طلا", 30000, 2), ("معدن نقره", "نقره", 22000, 3),
    ("معدن زغال‌سنگ", "زغال‌سنگ", 9000, 12), ("معدن بوکسیت", "بوکسیت", 12000, 8),
    ("معدن کانی ویژه", "کانی ویژه", 35000, 1), ("معدن نمک", "نمک", 7000, 14),
    ("معدن سرب", "سرب", 11000, 7), ("معدن روی", "روی", 11500, 7),
    ("معدن سنگ آهک", "سنگ آهک", 8000, 12), ("معدن گچ", "گچ", 7500, 12),
    ("معدن فسفات", "فسفات", 14000, 6), ("معدن لیتیوم", "لیتیوم", 26000, 3),
    ("معدن کبالت", "کبالت", 21000, 4), ("معدن منگنز", "منگنز", 12500, 7),
    ("معدن گوگرد", "گوگرد", 9000, 9), ("معدن مرمر", "مرمر", 15000, 5),
    ("معدن گرانیت", "گرانیت", 13500, 6), ("معدن سیلیس", "سیلیس", 12000, 8),
    ("معدن اورانیوم", "اورانیوم", 3000000, 1)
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
    ("مزرعه سویا", "سویا", 6500, 9), ("مزرعه جو", "جو", 5200, 11)
]
RESOURCE_VALUES = {
    "طلا": 500, "نقره": 250, "مس": 120, "لیتیوم": 300, "کبالت": 220,
    "قطعه الکترونیکی": 180, "ماشین‌آلات": 200, "خودرو": 180, "سوخت": 150,
    "دارو": 130, "مواد غذایی": 80, "محصول دامی": 90, "عسل": 100,
    "ماهی": 80, "میوه": 70, "پارچه": 80, "فولاد": 100, "سیمان": 60,
    "اورانیوم": URANIUM_PRICE
}

MAIN_MENU = [
    ["👤 وضعیت کشور", "🏭 کارخانه‌ها"],
    ["⛏ معادن", "🌾 کشاورزی"],
    ["🛒 فروش منابع", "📦 مشاهده انبار"],
    ["🧰 خرید تجهیزات", "⚔️ جنگ"],
    ["🛡 ارتقای دفاع", "🛡 خرید سپر"],
    ["🤝 اتحادها", "🔄 تجارت"],
    ["📦 انتقال دارایی", "🎁 دعوت دوستان"],
    ["📢 اعلامیه", "🏆 رتبه‌بندی"],
    ["📰 گزارش رویدادها", "📖 راهنما"],
    ["🚪 خروج از بازی"]
]

@contextmanager
def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL تنظیم نشده است.")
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
    with db() as conn:
        with conn.cursor() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS players(
                user_id BIGINT PRIMARY KEY, chat_id BIGINT NOT NULL, username TEXT,
                country TEXT UNIQUE, money BIGINT NOT NULL DEFAULT 100000,
                attack BIGINT NOT NULL DEFAULT 0, defense BIGINT NOT NULL DEFAULT 0,
                alliance TEXT, state TEXT, created_at TIMESTAMPTZ DEFAULT NOW(),
                last_tick TIMESTAMPTZ DEFAULT NOW(), damage INTEGER NOT NULL DEFAULT 0)""")
            migrations = [
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS username TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS country TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS shield_expires_at TIMESTAMPTZ",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS last_activity TIMESTAMPTZ DEFAULT NOW()",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS invite_code TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS invited_by BIGINT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS invite_paid BOOLEAN NOT NULL DEFAULT FALSE"
            ]
            for q in migrations: c.execute(q)
            c.execute("""CREATE TABLE IF NOT EXISTS buildings(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                kind TEXT NOT NULL, name TEXT NOT NULL, product TEXT NOT NULL,
                cost BIGINT NOT NULL, rate INTEGER NOT NULL, quantity INTEGER NOT NULL DEFAULT 1)""")
            c.execute("""CREATE TABLE IF NOT EXISTS inventory(
                user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                item TEXT NOT NULL, amount BIGINT NOT NULL DEFAULT 0,
                PRIMARY KEY(user_id,item))""")
            c.execute("""CREATE TABLE IF NOT EXISTS equipment(
                user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                item TEXT NOT NULL, amount INTEGER NOT NULL DEFAULT 0,
                points INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'attack',
                PRIMARY KEY(user_id,item))""")
            c.execute("""CREATE TABLE IF NOT EXISTS equipment_units(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                item TEXT NOT NULL, hp INTEGER NOT NULL DEFAULT 1000,
                max_hp INTEGER NOT NULL DEFAULT 1000, created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS equipment_catalog(
                item TEXT PRIMARY KEY, category TEXT NOT NULL, price BIGINT NOT NULL,
                points INTEGER NOT NULL, hp INTEGER NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS alliances(
                name TEXT PRIMARY KEY, leader_id BIGINT NOT NULL REFERENCES players(user_id),
                created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS events(
                id BIGSERIAL PRIMARY KEY, message TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS trade_requests(
                id BIGSERIAL PRIMARY KEY, sender_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                receiver_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                trade_type TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ DEFAULT NOW(), item TEXT, amount BIGINT NOT NULL DEFAULT 0)""")
            c.execute("""CREATE TABLE IF NOT EXISTS battles(
                id BIGSERIAL PRIMARY KEY, attacker_id BIGINT REFERENCES players(user_id) ON DELETE SET NULL,
                defender_id BIGINT REFERENCES players(user_id) ON DELETE SET NULL,
                equipment TEXT NOT NULL, damage INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS battle_selections(
                user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                target_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                item TEXT NOT NULL, amount INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(user_id,item))""")
            c.execute("""CREATE TABLE IF NOT EXISTS app_settings(
                key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS admin_audit(
                id BIGSERIAL PRIMARY KEY, admin_id BIGINT, action TEXT NOT NULL,
                details TEXT, created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS shield_requests(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                hours INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ DEFAULT NOW())""")
            c.execute("""CREATE TABLE IF NOT EXISTS invite_claims(
                invited_id BIGINT PRIMARY KEY REFERENCES players(user_id) ON DELETE CASCADE,
                inviter_id BIGINT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE,
                paid BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMPTZ DEFAULT NOW())""")
            for category, items in EQUIPMENT_CATEGORIES.items():
                for name, price, points, hp in items:
                    c.execute("""INSERT INTO equipment_catalog(item,category,price,points,hp)
                        VALUES(%s,%s,%s,%s,%s) ON CONFLICT(item) DO NOTHING""",
                        (name, category, price, points, hp))
            c.execute("""INSERT INTO app_settings(key,value) VALUES('attacks_enabled','true')
                ON CONFLICT(key) DO NOTHING""")
            c.execute("""UPDATE equipment SET kind='defense'
                WHERE item LIKE 'سامانه دفاعی%' OR item='سپر امتیازی ویژه'""")
            c.execute("""INSERT INTO equipment_units(user_id,item,hp,max_hp)
                SELECT e.user_id,e.item,1000,1000 FROM equipment e
                CROSS JOIN LATERAL generate_series(1,GREATEST(e.amount-
                  (SELECT COUNT(*) FROM equipment_units u WHERE u.user_id=e.user_id AND u.item=e.item),0)) n
                WHERE e.amount>0""")
            c.execute("""UPDATE equipment e SET amount=(SELECT COUNT(*) FROM equipment_units u
                WHERE u.user_id=e.user_id AND u.item=e.item)
                WHERE EXISTS(SELECT 1 FROM equipment_units u WHERE u.user_id=e.user_id AND u.item=e.item)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at DESC)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_trade_receiver ON trade_requests(receiver_id,status)")

def bale(method, payload):
    if not TOKEN: return {}
    try:
        r = requests.post(API + method, json=payload, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception:
        log.exception("Bale API request failed")
        return {}

def is_admin(uid): return str(uid) in ADMIN_IDS

def inline_markup(rows):
    buttons = []
    for row in rows:
        buttons.append([{"text": str(x["text"]), "callback_data": str(x["data"])}
                        for x in row])
    return {"inline_keyboard": buttons}

def btn(text, data=None):
    return {"text": text, "data": data or text}

def main_rows(uid):
    rows = [[btn("👤 وضعیت کشور", "👤 وضعیت کشور"), btn("🏭 کارخانه‌ها", "🏭 کارخانه‌ها")],
            [btn("⛏ معادن", "⛏ معادن"), btn("🌾 کشاورزی", "🌾 کشاورزی")],
            [btn("🛒 فروش منابع", "🛒 فروش منابع"), btn("📦 مشاهده انبار", "📦 مشاهده انبار")],
            [btn("🧰 خرید تجهیزات", "🧰 خرید تجهیزات"), btn("⚔️ جنگ", "⚔️ جنگ")],
            [btn("🛡 ارتقای دفاع", "🛡 ارتقای دفاع"), btn("🛡 خرید سپر", "🛡 خرید سپر")],
            [btn("🤝 اتحادها", "🤝 اتحادها"), btn("🔄 تجارت", "🔄 تجارت")],
            [btn("📦 انتقال دارایی", "📦 انتقال دارایی"), btn("🎁 دعوت دوستان", "🎁 دعوت دوستان")],
            [btn("📢 اعلامیه", "📢 اعلامیه"), btn("🏆 رتبه‌بندی", "🏆 رتبه‌بندی")],
            [btn("📰 گزارش رویدادها", "📰 گزارش رویدادها"), btn("📖 راهنما", "📖 راهنما")],
            [btn("🚪 خروج از بازی", "🚪 خروج از بازی")]]
    if is_admin(uid): rows.append([btn("🛠 پنل مدیریت", "🛠 پنل مدیریت")])
    return rows

def send(chat_id, text, rows=None, user_id=None):
    if not chat_id: return {}
    if rows is None:
        rows = main_rows(user_id) if user_id is not None else [[btn("🏠 منوی اصلی")]]
    normalized = []
    for row in rows:
        normalized.append([x if isinstance(x, dict) else btn(x) for x in row])
    if not any(x["data"] == "🏠 منوی اصلی" for row in normalized for x in row):
        normalized.append([btn("⬅️ برگشت", "⬅️ برگشت"), btn("🏠 منوی اصلی", "🏠 منوی اصلی")])
    return bale("sendMessage", {"chat_id": int(chat_id), "text": str(text),
                                "reply_markup": inline_markup(normalized),
                                "disable_web_page_preview": True})

def edit_message(chat_id, message_id, text, rows, user_id):
    normalized = [[x if isinstance(x, dict) else btn(x) for x in row] for row in rows]
    if not any(x["data"] == "🏠 منوی اصلی" for row in normalized for x in row):
        normalized.append([btn("⬅️ برگشت", "⬅️ برگشت"), btn("🏠 منوی اصلی", "🏠 منوی اصلی")])
    return bale("editMessageText", {"chat_id": int(chat_id), "message_id": int(message_id),
                                    "text": str(text), "reply_markup": inline_markup(normalized)})

def answer_callback(callback_id, text=""):
    bale("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})

def notify_channel(text):
    if not CHANNEL_ID: return False
    result = bale("sendMessage", {"chat_id": CHANNEL_ID, "text": str(text),
                                  "disable_web_page_preview": True})
    return result.get("ok") is True or "result" in result

def register_webhook():
    if TOKEN and SECRET:
        bale("setWebhook", {"url": f"{BASE_URL}/webhook/{SECRET}"})

def audit(admin_id, action, details=""):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("INSERT INTO admin_audit(admin_id,action,details) VALUES(%s,%s,%s)",
                      (admin_id, action, details))

def event(message, announce=False):
    with db() as conn:
        with conn.cursor() as c: c.execute("INSERT INTO events(message) VALUES(%s)", (message,))
    if announce: notify_channel("📰 خبر اتحادها\n\n" + message)

def ensure_player(uid, chat_id, username, start_arg=None):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("""INSERT INTO players(user_id,chat_id,username,invite_code)
                VALUES(%s,%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET
                chat_id=EXCLUDED.chat_id,username=EXCLUDED.username,last_activity=NOW()""",
                (uid, chat_id, username or "", secrets.token_urlsafe(7)))
            c.execute("SELECT invited_by FROM players WHERE user_id=%s", (uid,))
            p = c.fetchone()
            if start_arg and not p["invited_by"]:
                c.execute("SELECT user_id FROM players WHERE invite_code=%s", (start_arg,))
                inviter = c.fetchone()
                if inviter and inviter["user_id"] != uid:
                    c.execute("UPDATE players SET invited_by=%s WHERE user_id=%s",
                              (inviter["user_id"], uid))

def get_player(uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT * FROM players WHERE user_id=%s", (uid,))
            return c.fetchone()

def set_state(uid, state):
    with db() as conn:
        with conn.cursor() as c: c.execute("UPDATE players SET state=%s WHERE user_id=%s", (state, uid))

def clear_state(uid): set_state(uid, None)

def membership_ok(uid):
    if is_admin(uid): return True
    result = bale("getChatMember", {"chat_id": REQUIRED_CHANNEL, "user_id": int(uid)})
    member = result.get("result") or {}
    return result.get("ok") is True and member.get("status") in ("member", "administrator", "creator")

def membership_prompt(chat_id, uid):
    send(chat_id, f"برای ورود به بازی ابتدا عضو کانال {REQUIRED_CHANNEL} شوید و سپس عضویت را بررسی کنید.",
         [[btn("📢 عضویت در کانال", "join_channel")],
          [btn("✅ بررسی عضویت", "check_membership")]], uid)

def country_page(chat_id, page, uid):
    chunk = COUNTRIES[page*8:page*8+8]
    rows = [[btn(x, "country:" + x)] for x in chunk]
    nav = []
    if page: nav.append(btn("⬅️ کشورهای قبلی", "country_page:0"))
    if (page+1)*8 < len(COUNTRIES): nav.append(btn("کشورهای بعدی ➡️", "country_page:1"))
    if nav: rows.append(nav)
    send(chat_id, "🌍 کشور خود را انتخاب کنید:", rows, uid)

def find_country(name):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT user_id,country,chat_id FROM players WHERE country=%s", (name.strip(),))
            return c.fetchone()

def status_text(uid):
    p = get_player(uid)
    if not p or not p["country"]: return "هنوز کشوری انتخاب نکرده‌اید."
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT COALESCE(SUM(quantity),0) total FROM buildings WHERE user_id=%s", (uid,))
            buildings = c.fetchone()["total"]
            c.execute("""SELECT COALESCE(SUM(amount),0) total,
                COALESCE(SUM(amount) FILTER(WHERE kind='attack'),0) attacks,
                COALESCE(SUM(amount) FILTER(WHERE kind='defense'),0) defenses
                FROM equipment WHERE user_id=%s""", (uid,))
            eq = c.fetchone()
            c.execute("SELECT COALESCE(SUM(hp),0) hp FROM equipment_units WHERE user_id=%s", (uid,))
            hp = c.fetchone()["hp"]
            c.execute("SELECT value FROM app_settings WHERE key='attacks_enabled'")
            setting = c.fetchone()
    shield = p["shield_expires_at"]
    shield_text = "فعال نیست"
    if shield and shield > datetime.now(timezone.utc):
        left = shield - datetime.now(timezone.utc)
        shield_text = f"فعال؛ حدود {int(left.total_seconds()//60)} دقیقه باقی‌مانده"
    attacks_text = "⚔️ حمله امکان‌پذیر است." if setting and setting["value"] == "true" else "🚫 حمله امکان‌پذیر نیست؛ حمله‌ها توسط مدیریت بسته شده‌اند."
    return (f"🌍 کشور: {p['country']}\n💰 پول: {p['money']:,}\n"
            f"🧰 مجموع تجهیزات: {eq['total']}\n⚔️ تجهیزات تهاجمی: {eq['attacks']}\n"
            f"🛡 تجهیزات پدافندی: {eq['defenses']}\n❤️ مجموع جان تجهیزات: {hp:,}\n"
            f"⚔️ امتیاز حمله: {p['attack']:,}\n🛡 امتیاز دفاع پایه: {p['defense']:,}\n"
            f"📊 آسیب بازی: {p['damage']}٪\n🤝 اتحاد: {p['alliance'] or 'بدون اتحاد'}\n"
            f"🏗 ساختمان‌ها: {buildings}\n🛡 سپر: {shield_text}\n{attacks_text}\nنسخه ربات")

def accrue(uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT EXTRACT(EPOCH FROM (NOW()-last_tick))/3600 hours FROM players WHERE user_id=%s FOR UPDATE", (uid,))
            row = c.fetchone()
            if not row: return
            hours = max(0, min(int(row["hours"] or 0), 720))
            if not hours: return
            c.execute("SELECT product,SUM(rate*quantity) amount FROM buildings WHERE user_id=%s GROUP BY product", (uid,))
            total_income = 0
            for r in c.fetchall():
                amount = int(r["amount"] or 0) * hours
                c.execute("""INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s)
                    ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount""",
                    (uid, r["product"], amount))
                total_income += int(r["amount"] or 0) * RESOURCE_VALUES.get(r["product"], 50)
            earned = min(total_income, HOURLY_INCOME_CAP) * hours
            c.execute("UPDATE players SET money=LEAST(money+%s,%s),last_tick=last_tick+(%s*INTERVAL '1 hour') WHERE user_id=%s",
                      (earned, MAX_MONEY, hours, uid))

def building_menu(chat, kind, entries, uid):
    rows = [[btn(f"{e[0]} | {e[2]:,}", f"build:{kind}:{i}")] for i,e in enumerate(entries)]
    send(chat, f"برای خرید {kind} انتخاب کنید:", rows, uid)

def buy_building(chat, uid, kind, entry):
    name, product, cost, rate = entry
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT money FROM players WHERE user_id=%s FOR UPDATE", (uid,))
            p = c.fetchone()
            if not p or p["money"] < cost:
                send(chat, f"❌ پول کافی نیست. قیمت: {cost:,}", user_id=uid); return
            c.execute("UPDATE players SET money=money-%s WHERE user_id=%s", (cost,uid))
            c.execute("""INSERT INTO buildings(user_id,kind,name,product,cost,rate)
                VALUES(%s,%s,%s,%s,%s,%s)""", (uid,kind,name,product,cost,rate))
    send(chat, f"✅ {name} خریداری شد.\nمحصول: {product}\nتولید: {rate} واحد در ساعت", user_id=uid)

def inventory_text(uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT item,amount FROM inventory WHERE user_id=%s AND amount>0 ORDER BY item", (uid,))
            rows = c.fetchall()
    return "📦 انبار خالی است." if not rows else "📦 موجودی انبار:\n" + "\n".join(f"• {r['item']}: {r['amount']:,}" for r in rows)

def sell_resource(chat, uid, item, amount):
    price = RESOURCE_VALUES.get(item, 100)
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT amount FROM inventory WHERE user_id=%s AND item=%s FOR UPDATE", (uid,item))
            r = c.fetchone()
            if not r or r["amount"] < amount:
                send(chat, "❌ موجودی کافی نیست.", user_id=uid); return
            c.execute("UPDATE inventory SET amount=amount-%s WHERE user_id=%s AND item=%s", (amount,uid,item))
            c.execute("UPDATE players SET money=LEAST(money+%s,%s),state=NULL WHERE user_id=%s",
                      (amount*price,MAX_MONEY,uid))
    send(chat, f"✅ فروش انجام شد.\nمحصول: {item}\nتعداد: {amount:,}\nقیمت واحد: {price:,}\nدریافتی: {amount*price:,}", user_id=uid)

def equipment_menu(chat, uid):
    send(chat, "🧰 دسته تجهیزات را انتخاب کنید:", [[btn(x, "equipcat:"+x)] for x in EQUIPMENT_CATEGORIES], uid)

def equipment_category(chat, uid, category):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT item,price,points,hp FROM equipment_catalog WHERE category=%s ORDER BY price", (category,))
            rows = c.fetchall()
    buttons = []
    for r in rows:
        desc = f"{r['item']} | قیمت: {r['price']:,} | امتیاز: {r['points']:,} | جان: {r['hp']:,}"
        buttons.append([btn(desc, "buyeq:"+r["item"])])
    send(chat, f"🧰 {category}", buttons, uid)

def purchase_equipment(chat, uid, name):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT * FROM equipment_catalog WHERE item=%s", (name,))
            item = c.fetchone()
            if not item: send(chat, "تجهیز پیدا نشد.", user_id=uid); return
            kind = "defense" if item["category"] == "سامانه‌های پدافندی" else "attack"
            c.execute("SELECT money FROM players WHERE user_id=%s FOR UPDATE", (uid,))
            p = c.fetchone()
            if not p or p["money"] < item["price"]:
                send(chat, f"❌ پول کافی نیست. قیمت: {item['price']:,}", user_id=uid); return
            c.execute("UPDATE players SET money=money-%s,attack=attack+%s WHERE user_id=%s" if kind=="attack"
                      else "UPDATE players SET money=money-%s,defense=defense+%s WHERE user_id=%s",
                      (item["price"],item["points"],uid))
            c.execute("""INSERT INTO equipment(user_id,item,amount,points,kind) VALUES(%s,%s,1,%s,%s)
                ON CONFLICT(user_id,item) DO UPDATE SET amount=equipment.amount+1,points=EXCLUDED.points,kind=EXCLUDED.kind""",
                (uid,name,item["points"],kind))
            c.execute("INSERT INTO equipment_units(user_id,item,hp,max_hp) VALUES(%s,%s,%s,%s)",
                      (uid,name,item["hp"],item["hp"]))
    send(chat, f"✅ {name} خریداری شد.\n💰 قیمت: {item['price']:,}\nامتیاز بازی: {item['points']:,}\nجان: {item['hp']:,}", user_id=uid)

def upgrade_defense(chat, uid):
    cost, points = 10000, 10
    with db() as conn:
        with conn.cursor() as c:
            c.execute("UPDATE players SET money=money-%s,defense=defense+%s WHERE user_id=%s AND money>=%s RETURNING money",
                      (cost,points,uid,cost))
            if not c.fetchone(): send(chat, f"پول کافی نیست؛ هزینه {cost:,}.", user_id=uid); return
    send(chat, f"🛡 دفاع پایه {points} امتیاز افزایش یافت. هزینه: {cost:,}", user_id=uid)

def start_sell(chat, uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT item,amount FROM inventory WHERE user_id=%s AND amount>0 ORDER BY item", (uid,))
            rows = c.fetchall()
    if not rows: send(chat, "انبار شما خالی است.", user_id=uid); return
    send(chat, "محصول موردنظر برای فروش را انتخاب کنید:", [[btn(f"{r['item']} ({r['amount']:,})", "sellitem:"+r["item"])] for r in rows], uid)

def admin_panel(chat, uid):
    if not is_admin(uid): return
    send(chat, "🛠 پنل مدیریت", [
        [btn("💰 افزایش پول کشور","adm:give"),btn("💸 افزایش پول همه","adm:giveall")],
        [btn("💵 برداشت پول کشور","adm:take"),btn("🧹 صفرکردن پول کشور","adm:clear_money")],
        [btn("📊 فهرست کشورها و تجهیزات","adm:report"),btn("📈 آمار کامل ربات","adm:stats")],
        [btn("🚫 بستن/فعال‌کردن حمله‌ها","adm:attacks")],
        [btn("🛡 مدیریت سپر","adm:shield"),btn("🧰 ویرایش قیمت و قدرت تجهیزات","adm:catalog")],
        [btn("🔁 انتقال دارایی کشورها","adm:transfer"),btn("🎁 افزودن دارایی","adm:addasset")],
        [btn("♻️ شروع مجدد کشور","adm:reset"),btn("🗑 حذف کامل بازیکن","adm:delete")],
        [btn("🗑️ پاک‌کردن گزارش‌ها","adm:logs")]
    ], uid)

def admin_country_select(chat, uid, state):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT user_id,country FROM players WHERE country IS NOT NULL ORDER BY country")
            rows = c.fetchall()
    if not rows: send(chat, "کشور ثبت‌شده‌ای نیست.", user_id=uid); return
    send(chat, "کشور موردنظر را انتخاب کنید:", [[btn(f"{r['country']} | شناسه {r['user_id']}", f"{state}:{r['user_id']}")] for r in rows], uid)

def admin_stats(chat, uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("""SELECT COUNT(*) users,COUNT(country) countries,
                COUNT(*) FILTER(WHERE last_activity>NOW()-INTERVAL '24 hours') active24,
                COUNT(*) FILTER(WHERE last_activity>NOW()-INTERVAL '7 days') active7,
                COUNT(*) FILTER(WHERE created_at::date=CURRENT_DATE) newtoday,
                COALESCE(SUM(money),0) money FROM players""")
            r=c.fetchone()
            c.execute("SELECT COUNT(*) n FROM invite_claims WHERE paid=true")
            invites=c.fetchone()["n"]
    send(chat, f"📊 آمار کامل ربات\n👥 کاربران: {r['users']}\n🌍 کشورهای اشغال‌شده: {r['countries']}\n🟢 فعال ۲۴ ساعت: {r['active24']}\n🟢 فعال ۷ روز: {r['active7']}\n🆕 ثبت‌نام امروز: {r['newtoday']}\n🎁 دعوت موفق: {invites}\n💰 مجموع پول بازی: {r['money']:,}", user_id=uid)

def admin_audit_list(chat, uid):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT id,action,details,created_at FROM admin_audit ORDER BY id DESC LIMIT 20")
            rows=c.fetchall()
    text="🧾 گزارش‌های خصوصی مدیریت\n"+("\n".join(f"#{r['id']} {r['action']} | {r['details'] or ''}" for r in rows) if rows else "گزارشی وجود ندارد.")
    send(chat,text,[[btn("🗑 پاک‌کردن همه گزارش‌ها","adm:clearlogs_confirm")]],uid)

def do_reset(chat, uid, target_id):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT country FROM players WHERE user_id=%s FOR UPDATE",(target_id,))
            p=c.fetchone()
            if not p: send(chat,"بازیکن پیدا نشد.",user_id=uid); return
            c.execute("DELETE FROM buildings WHERE user_id=%s",(target_id,))
            c.execute("DELETE FROM inventory WHERE user_id=%s",(target_id,))
            c.execute("DELETE FROM equipment WHERE user_id=%s",(target_id,))
            c.execute("DELETE FROM equipment_units WHERE user_id=%s",(target_id,))
            c.execute("DELETE FROM battle_selections WHERE user_id=%s OR target_id=%s",(target_id,target_id))
            c.execute("UPDATE players SET country=NULL,money=100000,attack=0,defense=0,damage=0,alliance=NULL,state=NULL,shield_expires_at=NULL,last_tick=NOW() WHERE user_id=%s",(target_id,))
            c.execute("UPDATE players SET alliance=NULL WHERE alliance IS NOT NULL AND alliance NOT IN (SELECT name FROM alliances)")
            c.execute("DELETE FROM alliances WHERE leader_id=%s",(target_id,))
    audit(uid,"reset_player",f"user={target_id}, country={p['country']}")
    send(chat,f"✅ کشور {p['country']} بازنشانی شد؛ حساب بازیکن باقی ماند و کشور آزاد شد.",user_id=uid)

def do_delete(chat, uid, target_id):
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT country FROM players WHERE user_id=%s",(target_id,))
            p=c.fetchone()
            if not p: send(chat,"بازیکن پیدا نشد.",user_id=uid); return
            c.execute("UPDATE players SET alliance=NULL WHERE alliance IN (SELECT name FROM alliances WHERE leader_id=%s)",(target_id,))
            c.execute("DELETE FROM alliances WHERE leader_id=%s",(target_id,))
            c.execute("DELETE FROM players WHERE user_id=%s",(target_id,))
    audit(uid,"delete_player",f"user={target_id}, country={p['country']}")
    send(chat,f"✅ حساب بازیکن {target_id} حذف شد و کشور آزاد شد.",user_id=uid)

def execute_game_attack(chat, uid, target_id):
    # نبرد صرفاً یک محاسبه امتیازی در بازی است.
    with db() as conn:
        with conn.cursor() as c:
            c.execute("SELECT value FROM app_settings WHERE key='attacks_enabled' FOR UPDATE")
            setting=c.fetchone()
            if not setting or setting["value"]!="true":
                send(chat,"🚫 حمله‌ها توسط مدیریت بسته شده‌اند.",user_id=uid); return
            ids=sorted([int(uid),int(target_id)])
            c.execute("SELECT * FROM players WHERE user_id=ANY(%s) ORDER BY user_id FOR UPDATE",(ids,))
            players={x["user_id"]:x for x in c.fetchall()}
            a,d=players.get(int(uid)),players.get(int(target_id))
            if not a or not d or not d["country"] or a["country"]==d["country"]:
                send(chat,"کشور هدف معتبر نیست.",user_id=uid); return
            if d["shield_expires_at"] and d["shield_expires_at"]>datetime.now(timezone.utc):
                send(chat,"🛡 کشور هدف سپر فعال دارد؛ عملیات بازی انجام نشد.",user_id=uid); return
            c.execute("SELECT item,amount,points FROM equipment WHERE user_id=%s AND kind='attack' AND amount>0",(uid,))
            eq=c.fetchall()
            if not eq: send(chat,"تجهیزات تهاجمی بازی ندارید.",user_id=uid); return
            power=sum(int(x["amount"])*int(x["points"]) for x in eq)
            c.execute("SELECT COALESCE(SUM(points*amount),0) p FROM equipment WHERE user_id=%s AND kind='defense'",(target_id,))
            defense=int(c.fetchone()["p"] or 0)+int(d["defense"])
            damage=max(1,min(20,power//100000))
            if defense>=power:
                damage=0
            new_damage=min(100,int(d["damage"])+damage)
            c.execute("UPDATE players SET damage=%s WHERE user_id=%s",(0 if new_damage>=100 else new_damage,target_id))
            c.execute("INSERT INTO battles(attacker_id,defender_id,equipment,damage) VALUES(%s,%s,%s,%s)",
                      (uid,target_id,"نبرد امتیازی",damage))
            c.execute("UPDATE players SET state=NULL WHERE user_id=%s",(uid,))
    if damage:
        send(chat,f"🏆 نتیجه بازی ثبت شد. امتیاز آسیب بازی: {damage}٪",user_id=uid)
        send(d["chat_id"],f"⚠️ یک رقابت امتیازی از سوی {a['country']} ثبت شد. آسیب بازی: {damage}٪",user_id=target_id)
    else:
        send(chat,"🛡 امتیاز دفاعی کشور هدف مانع ثبت آسیب بازی شد.",user_id=uid)

def process_text(chat, uid, text, username="", callback_message=None):
    p=get_player(uid)
    if not p: send(chat,"برای شروع /start را بزنید.",user_id=uid); return
    if text=="/id": send(chat,f"🆔 شناسه عددی شما: {uid}",user_id=uid); return
    if text.startswith("/start"):
        arg=text.split(maxsplit=1)[1] if len(text.split())>1 else None
        if arg: ensure_player(uid,chat,username,arg)
        if not membership_ok(uid): membership_prompt(chat,uid); return
        p=get_player(uid)
        if not p["country"]: country_page(chat,0,uid)
        else: send(chat,"🌍 به بازی World Domination خوش آمدید.\n\n"+status_text(uid),user_id=uid)
        return
    if text=="check_membership":
        if membership_ok(uid):
            p=get_player(uid)
            if not p["country"]: country_page(chat,0,uid)
            else: send(chat,"عضویت تأیید شد.\n\n"+status_text(uid),user_id=uid)
        else: membership_prompt(chat,uid)
        return
    if not membership_ok(uid): membership_prompt(chat,uid); return
    p=get_player(uid)
    if not p["country"] and not is_admin(uid):
        if text.startswith("country:"):
            country=text.split(":",1)[1]
            with db() as conn:
                with conn.cursor() as c:
                    c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(country,))
                    c.execute("SELECT 1 FROM players WHERE country=%s",(country,))
                    exists=c.fetchone()
                    if not exists:
                        c.execute("UPDATE players SET country=%s,state=NULL WHERE user_id=%s AND country IS NULL",(country,uid))
                        ok=c.rowcount==1
                    else: ok=False
            if ok:
                event(f"کشور {country} وارد بازی شد.")
                # پرداخت دعوت فقط پس از انتخاب کشور و عضویت تأییدشده
                with db() as conn:
                    with conn.cursor() as c:
                        c.execute("SELECT invited_by FROM players WHERE user_id=%s",(uid,))
                        inv=c.fetchone()
                        if inv and inv["invited_by"]:
                            c.execute("""INSERT INTO invite_claims(invited_id,inviter_id,paid)
                                VALUES(%s,%s,false) ON CONFLICT DO NOTHING""",(uid,inv["invited_by"]))
                            c.execute("SELECT paid FROM invite_claims WHERE invited_id=%s",(uid,))
                            claim=c.fetchone()
                            if claim and not claim["paid"]:
                                c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(INVITE_REWARD,MAX_MONEY,inv["invited_by"]))
                                c.execute("UPDATE invite_claims SET paid=true WHERE invited_id=%s",(uid,))
                                c.execute("UPDATE players SET invite_paid=true WHERE user_id=%s",(uid,))
                send(chat,f"✅ کشور {country} ثبت شد.\n\n"+status_text(uid),user_id=uid)
            else: send(chat,"این کشور قبلاً انتخاب شده است.",user_id=uid); country_page(chat,0,uid)
        elif text.startswith("country_page:"):
            country_page(chat,int(text.split(":")[1]),uid)
        else: send(chat,"ابتدا یک کشور انتخاب کنید.",user_id=uid)
        return

    accrue(uid)
    p=get_player(uid)
    state=p["state"]
    if text in ("🏠 منوی اصلی","/menu"):
        clear_state(uid); send(chat,"🏠 منوی اصلی\n\n"+status_text(uid),user_id=uid); return
    if text=="⬅️ برگشت":
        clear_state(uid); send(chat,"به منوی اصلی برگشتید.",user_id=uid); return
    if text=="🛠 پنل مدیریت":
        admin_panel(chat,uid); return

    # callbackهای تجارت که به همین تابع هدایت می‌شوند
    if text.startswith("tradecountry:"):
        target=find_country(text.split(":",1)[1])
        if not target or target["user_id"]==uid:
            send(chat,"کشور مقصد معتبر نیست.",user_id=uid); return
        set_state(uid,f"trade_type|{target['user_id']}")
        send(chat,"نوع پیشنهاد را انتخاب کنید:",[[btn("💰 پول","trade_money"),btn("📦 منابع","trade_resource")]],uid); return
    if text in ("trade_money","trade_resource"):
        if not state or not state.startswith("trade_type|"):
            send(chat,"ابتدا کشور مقصد را انتخاب کنید.",user_id=uid); return
        target_id=state.split("|",1)[1]
        if text=="trade_money": set_state(uid,f"trade_money|{target_id}")
        else: set_state(uid,f"trade_resource|{target_id}")
        if text=="trade_resource":
            with db() as conn:
                with conn.cursor() as c:
                    c.execute("SELECT item,amount FROM inventory WHERE user_id=%s AND amount>0 ORDER BY item",(uid,))
                    owned=c.fetchall()
            if not owned:
                clear_state(uid); send(chat,"منبعی برای انتقال ندارید.",user_id=uid); return
            send(chat,"منبع موردنظر را انتخاب کنید:",[[btn(f"{x['item']} ({x['amount']:,})",f"traderes:{x['item']}")] for x in owned],uid)
        else:
            send(chat,"مبلغ پیشنهادی را به عدد وارد کنید:",user_id=uid)
        return
    if text.startswith("traderes:"):
        if not state or not state.startswith("trade_resource|"):
            send(chat,"ابتدا نوع تجارت را انتخاب کنید.",user_id=uid); return
        target_id=state.split("|",1)[1]
        item=text.split(":",1)[1]
        set_state(uid,f"trade_resource_amount|{target_id}|{item}")
        send(chat,f"چه تعداد از «{item}»؟",user_id=uid); return

    # حالت‌های ورودی متنی
    if state and state.startswith("sell_amount|"):
        item=state.split("|",1)[1]
        if text.isdigit() and int(text)>0: sell_resource(chat,uid,item,int(text))
        else: send(chat,"تعداد معتبر وارد کنید.",user_id=uid)
        clear_state(uid); return
    if state and state.startswith("war_target") and not text.startswith("war:"):
        target=find_country(text)
        if not target: send(chat,"نام کشور مقصد را دقیق وارد کنید.",user_id=uid); return
        execute_game_attack(chat,uid,target["user_id"]); clear_state(uid); return
    if state=="announcement":
        if len(text.strip())<2: send(chat,"متن اعلامیه کوتاه است.",user_id=uid); return
        if notify_channel(f"📢 اعلامیه کشور {p['country']}\n\n{text.strip()}"):
            event(f"اعلامیه کشور {p['country']} منتشر شد.")
            send(chat,"✅ اعلامیه در کانال منتشر شد.",user_id=uid)
        else: send(chat,"ارسال اعلامیه ناموفق بود؛ تنظیمات کانال را بررسی کنید.",user_id=uid)
        clear_state(uid); return
    if state=="trade_target":
        target=find_country(text.split(":",1)[1] if text.startswith("tradecountry:") else text)
        if not target or target["user_id"]==uid: send(chat,"کشور مقصد معتبر نیست.",user_id=uid); return
        set_state(uid,f"trade_type|{target['user_id']}")
        send(chat,"نوع پیشنهاد را انتخاب کنید:",[[btn("💰 پول","trade_money"),btn("📦 منابع","trade_resource")]],uid); return
    if state and state.startswith("trade_money|"):
        target_id=int(state.split("|")[1])
        if not text.isdigit() or int(text)<1: send(chat,"مبلغ معتبر وارد کنید.",user_id=uid); return
        amount=int(text)
        with db() as conn:
            with conn.cursor() as c:
                c.execute("INSERT INTO trade_requests(sender_id,receiver_id,trade_type,item,amount) VALUES(%s,%s,'money','پول',%s) RETURNING id",(uid,target_id,amount))
                tid=c.fetchone()["id"]
                c.execute("SELECT chat_id,country FROM players WHERE user_id=%s",(target_id,))
                rec=c.fetchone()
        send(chat,f"درخواست تجارت #{tid} برای {rec['country']} ارسال شد.",user_id=uid)
        send(rec["chat_id"],f"درخواست دریافت {amount:,} پول از کشور {p['country']}؛ برای پاسخ از پنل درخواست‌ها استفاده کنید.",[[btn("📩 درخواست‌های تجارت","trade_inbox")]],target_id)
        clear_state(uid); return
    if state and state.startswith("trade_resource|"):
        target_id=int(state.split("|")[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT amount FROM inventory WHERE user_id=%s AND item=%s",(uid,text))
                r=c.fetchone()
        if not r or r["amount"]<=0: send(chat,"این منبع را ندارید.",user_id=uid); return
        set_state(uid,f"trade_resource_amount|{target_id}|{text}")
        send(chat,"تعداد موردنظر را وارد کنید:",user_id=uid); return
    if state and state.startswith("trade_resource_amount|"):
        _,target_id,item=state.split("|",2)
        if not text.isdigit() or int(text)<1: send(chat,"تعداد معتبر وارد کنید.",user_id=uid); return
        amount=int(text)
        with db() as conn:
            with conn.cursor() as c:
                c.execute("INSERT INTO trade_requests(sender_id,receiver_id,trade_type,item,amount) VALUES(%s,%s,'resource',%s,%s) RETURNING id",(uid,int(target_id),item,amount))
                tid=c.fetchone()["id"]
                c.execute("SELECT chat_id,country FROM players WHERE user_id=%s",(int(target_id),))
                rec=c.fetchone()
        send(chat,f"درخواست تجارت #{tid} ارسال شد.",user_id=uid)
        send(rec["chat_id"],f"درخواست {amount:,} واحد {item} از کشور {p['country']}؛ از بخش درخواست‌ها بررسی کنید.",[[btn("📩 درخواست‌های تجارت","trade_inbox")]],int(target_id))
        clear_state(uid); return
    if state and state.startswith("admin_") and not is_admin(uid):
        clear_state(uid)
        return

    # منوی اصلی
    if text=="👤 وضعیت کشور": send(chat,status_text(uid),user_id=uid); return
    if text=="📖 راهنما":
        send(chat,"📖 راهنما\nکارخانه، معدن و مزرعه منابع تولید می‌کنند. منابع را بفروشید، تجهیزات امتیازی بخرید، اتحاد تشکیل دهید و با دیگر کشورها تجارت کنید. همه نبردها فقط محاسبات امتیازی داخل بازی هستند.",user_id=uid); return
    if text=="🏭 کارخانه‌ها": building_menu(chat,"کارخانه",FACTORIES,uid); return
    if text=="⛏ معادن": building_menu(chat,"معدن",MINES,uid); return
    if text=="🌾 کشاورزی": building_menu(chat,"مزرعه",FARMS,uid); return
    if text=="🛒 فروش منابع": start_sell(chat,uid); return
    if text=="📦 مشاهده انبار": send(chat,inventory_text(uid),user_id=uid); return
    if text=="🧰 خرید تجهیزات": equipment_menu(chat,uid); return
    if text=="⚔️ جنگ":
        set_state(uid,"war_target")
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT country FROM players WHERE country IS NOT NULL AND user_id<>%s ORDER BY country",(uid,))
                opts=c.fetchall()
        send(chat,"کشور هدف را انتخاب کنید:",[[btn(x["country"],"war:"+x["country"])] for x in opts],uid); return
    if text=="🛡 ارتقای دفاع": upgrade_defense(chat,uid); return
    if text=="🛡 خرید سپر":
        send(chat,"🛡 خرید سپر کشور\n۱ ساعت: ۳۰۰۰ تومان\n۲ ساعت: ۶۰۰۰ تومان\n۴ ساعت: ۸۰۰۰ تومان\n\nفعال‌سازی فقط پس از تأیید مدیریت انجام می‌شود.\nبرای هماهنگی پرداخت: @gamer239",
             [[btn("درخواست سپر ۱ ساعته","shieldreq:1"),btn("درخواست سپر ۲ ساعته","shieldreq:2")],[btn("درخواست سپر ۴ ساعته","shieldreq:4")]],uid); return
    if text=="🤝 اتحادها":
        send(chat,"🤝 اتحادها",[[btn("➕ ساخت اتحاد","alliance_create"),btn("🔎 فهرست اتحادها","alliance_list")]],uid); return
    if text=="🔄 تجارت":
        set_state(uid,"trade_target")
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT country FROM players WHERE country IS NOT NULL AND user_id<>%s ORDER BY country",(uid,))
                rows=c.fetchall()
        send(chat,"کشور مقصد را انتخاب کنید:",[[btn(r["country"],"tradecountry:"+r["country"])] for r in rows],uid); return
    if text=="📦 انتقال دارایی":
        send(chat,"برای انتقال دارایی، از بخش تجارت کشور مقصد را انتخاب کنید. انتقال پس از تأیید گیرنده انجام می‌شود.",[[btn("🔄 رفتن به تجارت","🔄 تجارت")]],uid); return
    if text=="🎁 دعوت دوستان":
        p=get_player(uid)
        link=f"https://bale.ai/{BOT_USERNAME}?start={p['invite_code']}" if BOT_USERNAME else f"کد دعوت شما: {p['invite_code']}\nبرای ساخت لینک عمومی، BALE_BOT_USERNAME را در تنظیمات Render قرار دهید."
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT COUNT(*) n FROM invite_claims WHERE inviter_id=%s AND paid=true",(uid,))
                n=c.fetchone()["n"]
        send(chat,f"🎁 دعوت دوستان\n{link}\n\nپاداش هر دعوت موفق: {INVITE_REWARD:,} پول بازی\nدعوت‌های موفق شما: {n}",user_id=uid); return
    if text=="📢 اعلامیه":
        set_state(uid,"announcement"); send(chat,"متن اعلامیه را بنویسید:",user_id=uid); return
    if text=="🏆 رتبه‌بندی":
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT country,money,attack,defense FROM players WHERE country IS NOT NULL ORDER BY money+attack*100+defense*100 DESC LIMIT 10")
                rows=c.fetchall()
        send(chat,"🏆 رتبه‌بندی\n"+"\n".join(f"{i}. {r['country']} | پول {r['money']:,} | امتیاز {r['attack']+r['defense']:,}" for i,r in enumerate(rows,1)),user_id=uid); return
    if text=="📰 گزارش رویدادها":
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT message FROM events ORDER BY id DESC LIMIT 10")
                rows=c.fetchall()
        send(chat,"📰 رویدادها\n"+"\n".join("• "+r["message"] for r in rows) if rows else "رویدادی نیست.",user_id=uid); return
    if text=="🚪 خروج از بازی":
        send(chat,"با خروج، کشور آزاد و پیشرفت بازی پاک می‌شود؛ حساب شما باقی می‌ماند. مطمئن هستید؟",
             [[btn("✅ بله، خروج از بازی","exit_confirm"),btn("❌ انصراف","exit_cancel")]],uid); return

    # callback dataهای ساختاری
    if text.startswith("build:"):
        _,kind,index=text.split(":")
        entries={"کارخانه":FACTORIES,"معدن":MINES,"مزرعه":FARMS}[kind]
        buy_building(chat,uid,kind,entries[int(index)]); return
    if text.startswith("equipcat:"): equipment_category(chat,uid,text.split(":",1)[1]); return
    if text.startswith("buyeq:"): purchase_equipment(chat,uid,text.split(":",1)[1]); return
    if text.startswith("sellitem:"):
        item=text.split(":",1)[1]; set_state(uid,"sell_amount|"+item)
        send(chat,f"چه تعداد «{item}» را می‌فروشید؟",user_id=uid); return
    if text.startswith("war:"):
        target=find_country(text.split(":",1)[1])
        if target: execute_game_attack(chat,uid,target["user_id"])
        return
    if text.startswith("shieldreq:"):
        hours=int(text.split(":")[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("INSERT INTO shield_requests(user_id,hours) VALUES(%s,%s)",(uid,hours))
        send(chat,"درخواست شما ثبت شد. پس از بررسی مدیریت، سپر فعال می‌شود.",user_id=uid)
        return
    if text=="exit_cancel": send(chat,"خروج لغو شد.",user_id=uid); return
    if text=="exit_confirm":
        with db() as conn:
            with conn.cursor() as c:
                c.execute("DELETE FROM buildings WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM inventory WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM equipment WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM equipment_units WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM battle_selections WHERE user_id=%s OR target_id=%s",(uid,uid))
                c.execute("UPDATE players SET country=NULL,money=100000,attack=0,defense=0,damage=0,alliance=NULL,state=NULL,shield_expires_at=NULL,last_tick=NOW() WHERE user_id=%s",(uid,))
        send(chat,"از بازی خارج شدید. حساب شما باقی است و کشور آزاد شد.",user_id=uid); return

    # مدیریت
    if text.startswith("adm:"):
        if not is_admin(uid): send(chat,"دسترسی غیرمجاز.",user_id=uid); return
        action=text.split(":",1)[1]
        if action=="stats": admin_stats(chat,uid); return
        if action=="report": admin_country_select(chat,uid,"admreport"); return
        if action=="logs": admin_audit_list(chat,uid); return
        if action=="clearlogs_confirm":
            send(chat,"همه گزارش‌های خصوصی مدیریت پاک شوند؟",[[btn("بله، پاک شود","adm:clearlogs_yes"),btn("انصراف","🛠 پنل مدیریت")]],uid); return
        if action=="clearlogs_yes":
            with db() as conn:
                with conn.cursor() as c: c.execute("DELETE FROM admin_audit")
            send(chat,"گزارش‌های خصوصی مدیریت پاک شدند.",user_id=uid); return
        if action=="attacks":
            with db() as conn:
                with conn.cursor() as c:
                    c.execute("SELECT value FROM app_settings WHERE key='attacks_enabled' FOR UPDATE")
                    current=c.fetchone()["value"]
                    new="false" if current=="true" else "true"
                    c.execute("UPDATE app_settings SET value=%s WHERE key='attacks_enabled'",(new,))
            audit(uid,"toggle_attacks",new)
            send(chat,"حمله‌ها فعال شدند." if new=="true" else "حمله‌ها بسته شدند.",user_id=uid); return
        if action in ("give","take","clear_money","reset","delete","shield","catalog","transfer","addasset","giveall"):
            if action=="giveall":
                set_state(uid,"admin_giveall")
                send(chat,"مبلغ را وارد کنید:",user_id=uid); return
            if action=="catalog":
                with db() as conn:
                    with conn.cursor() as c: c.execute("SELECT item,price,points FROM equipment_catalog ORDER BY item"); rows=c.fetchall()
                send(chat,"برای ویرایش، مورد را انتخاب کنید:",[[btn(f"{r['item']} | {r['price']:,} | {r['points']:,}","catalogitem:"+r["item"])] for r in rows],uid); return
            if action=="shield":
                with db() as conn:
                    with conn.cursor() as c:
                        c.execute("SELECT id,user_id,hours,status FROM shield_requests WHERE status='pending' ORDER BY id")
                        rows=c.fetchall()
                send(chat,"درخواست‌های سپر:",[[btn(f"#{r['id']} | کاربر {r['user_id']} | {r['hours']} ساعت","shieldapprove:"+str(r["id"]))] for r in rows],uid); return
            admin_country_select(chat,uid,"adm"+action); return
        return
    if text.startswith("admreport:"):
        target_id=int(text.split(":")[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT * FROM players WHERE user_id=%s",(target_id,)); target=c.fetchone()
                c.execute("SELECT item,amount,kind FROM equipment WHERE user_id=%s",(target_id,)); eq=c.fetchall()
        if target:
            send(chat,f"🌍 {target['country']} | ID {target_id}\n💰 {target['money']:,}\n⚔️ {target['attack']:,} | 🛡 {target['defense']:,}\n"+("\n".join(f"{x['item']}: {x['amount']} ({x['kind']})" for x in eq)),user_id=uid)
        return
    if text.startswith(("admgive:","admtake:","admclear_money:","admreset:","admdelete:")):
        action,target_id=text.split(":")
        target_id=int(target_id)
        if action=="admreset":
            send(chat,f"پیشرفت بازیکن {target_id} بازنشانی شود؟",[[btn("تأیید","resetyes:"+str(target_id)),btn("لغو","🛠 پنل مدیریت")]],uid); return
        if action=="admdelete":
            send(chat,f"حساب بازیکن {target_id} کاملاً حذف شود؟",[[btn("حذف کامل","deleteyes:"+str(target_id)),btn("لغو","🛠 پنل مدیریت")]],uid); return
        if action=="admclear_money":
            with db() as conn:
                with conn.cursor() as c: c.execute("UPDATE players SET money=0 WHERE user_id=%s",(target_id,))
            audit(uid,"clear_money",str(target_id)); send(chat,"موجودی پول صفر شد.",user_id=uid); return
        set_state(uid,f"admin_amount|{action}|{target_id}")
        send(chat,"مبلغ را وارد کنید:",user_id=uid); return
    if text.startswith("resetyes:"): do_reset(chat,uid,int(text.split(":")[1])); return
    if text.startswith("deleteyes:"): do_delete(chat,uid,int(text.split(":")[1])); return
    if text.startswith("shieldapprove:"):
        rid=int(text.split(":")[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT user_id,hours FROM shield_requests WHERE id=%s AND status='pending' FOR UPDATE",(rid,))
                r=c.fetchone()
                if not r: send(chat,"درخواست پیدا نشد.",user_id=uid); return
                c.execute("""UPDATE players SET shield_expires_at=GREATEST(COALESCE(shield_expires_at,NOW()),NOW())+(%s*INTERVAL '1 hour') WHERE user_id=%s""",(r["hours"],r["user_id"]))
                c.execute("UPDATE shield_requests SET status='approved' WHERE id=%s",(rid,))
                c.execute("SELECT chat_id FROM players WHERE user_id=%s",(r["user_id"],)); target=c.fetchone()
        audit(uid,"approve_shield",f"request={rid}")
        send(chat,"درخواست سپر تأیید شد.",user_id=uid)
        if target: send(target["chat_id"],f"🛡 سپر {r['hours']} ساعته کشور شما فعال شد.",user_id=r["user_id"])
        return
    if text.startswith("catalogitem:"):
        item=text.split(":",1)[1]
        set_state(uid,"catalog_edit|"+item)
        send(chat,"مقادیر را به شکل «قیمت,قدرت,جان» وارد کنید؛ مثال: 50000,1000,2000",user_id=uid); return
    if state and state.startswith("catalog_edit|"):
        item=state.split("|",1)[1]
        parts=[x.strip() for x in text.split(",")]
        if len(parts)!=3 or not all(x.isdigit() for x in parts):
            send(chat,"فرمت نادرست است. سه عدد با ویرگول وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c:
                c.execute("UPDATE equipment_catalog SET price=%s,points=%s,hp=%s WHERE item=%s",
                          (int(parts[0]),int(parts[1]),int(parts[2]),item))
        audit(uid,"edit_catalog",f"{item}:{text}")
        clear_state(uid); send(chat,"مشخصات بازی به‌روزرسانی شد.",user_id=uid); return
    if state and state.startswith("admin_amount|"):
        _,action,target_id=state.split("|")
        if not text.isdigit() or int(text)<1: send(chat,"مبلغ معتبر وارد کنید.",user_id=uid); return
        amount=int(text)
        with db() as conn:
            with conn.cursor() as c:
                if action=="admgive":
                    c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(amount,MAX_MONEY,int(target_id)))
                else:
                    c.execute("UPDATE players SET money=GREATEST(0,money-%s) WHERE user_id=%s",(amount,int(target_id)))
        audit(uid,action,f"user={target_id}, amount={amount}")
        clear_state(uid); send(chat,"عملیات مدیریت انجام شد.",user_id=uid); return
    if state=="admin_giveall":
        if not text.isdigit() or int(text)<1: send(chat,"مبلغ معتبر وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c: c.execute("UPDATE players SET money=LEAST(money+%s,%s)",(int(text),MAX_MONEY))
        audit(uid,"give_all",text); clear_state(uid); send(chat,"پول به همه بازیکنان اضافه شد.",user_id=uid); return

    # ساخت اتحاد و خبر کانال فقط برای ایجاد/انحلال اتحاد
    if text=="alliance_create":
        set_state(uid,"alliance_create"); send(chat,"نام اتحاد را بنویسید:",user_id=uid); return
    if state=="alliance_create":
        name=text.strip()[:40]
        with db() as conn:
            with conn.cursor() as c:
                c.execute("INSERT INTO alliances(name,leader_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",(name,uid))
                if c.rowcount:
                    c.execute("UPDATE players SET alliance=%s,state=NULL WHERE user_id=%s",(name,uid))
                else: send(chat,"این نام اتحاد قبلاً استفاده شده است.",user_id=uid); return
        event(f"اتحاد «{name}» به رهبری کشور {p['country']} تشکیل شد.",True)
        send(chat,f"اتحاد «{name}» ساخته شد.",user_id=uid); return
    if text=="alliance_list":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT name FROM alliances ORDER BY name"); rows=c.fetchall()
        send(chat,"اتحادها:\n"+("\n".join(r["name"] for r in rows) if rows else "اتحادی وجود ندارد."),user_id=uid); return

    send(chat,"این گزینه شناخته نشد. از دکمه‌های منو استفاده کنید.",user_id=uid)

def callback_process(callback):
    data=callback.get("data","")
    message=callback.get("message") or {}
    chat=(message.get("chat") or {}).get("id")
    mid=message.get("message_id")
    sender=callback.get("from") or {}
    uid=int(sender.get("id",0))
    if not chat or not uid: return
    answer_callback(callback.get("id",""))
    if data=="join_channel":
        membership_prompt(chat,uid)
        return
    # callbackها با همان مسیر پردازش پیام متنی اجرا می‌شوند.
    if data.startswith("country:") or data.startswith("country_page:"):
        process_text(chat,uid,data,sender.get("username","")); return
    if data.startswith("adm") or data.startswith("resetyes:") or data.startswith("deleteyes:") or data.startswith("shieldapprove:") or data.startswith("catalogitem:"):
        process_text(chat,uid,data,sender.get("username","")); return
    if data.startswith(("build:","equipcat:","buyeq:","sellitem:","war:","shieldreq:","tradecountry:","traderes:")):
        process_text(chat,uid,data,sender.get("username","")); return
    if data in ("exit_confirm","exit_cancel","check_membership","alliance_create","alliance_list","trade_money","trade_resource"):
        process_text(chat,uid,data,sender.get("username","")); return
    if data=="trade_inbox":
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT id,sender_id,trade_type,item,amount FROM trade_requests WHERE receiver_id=%s AND status='pending' ORDER BY id",(uid,))
                rows=c.fetchall()
        if not rows: send(chat,"درخواست تجارت در انتظار ندارید.",user_id=uid); return
        for r in rows:
            send(chat,f"درخواست #{r['id']} از شناسه {r['sender_id']}\nنوع: {r['trade_type']} | {r['item']} | مقدار {r['amount']}",
                 [[btn("✅ تأیید","tradeaccept:"+str(r["id"])),btn("❌ رد","tradereject:"+str(r["id"]))]],uid)
        return
    if data.startswith(("tradeaccept:","tradereject:")):
        tid=int(data.split(":")[1]); accept=data.startswith("tradeaccept:")
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT * FROM trade_requests WHERE id=%s AND receiver_id=%s AND status='pending' FOR UPDATE",(tid,uid))
                t=c.fetchone()
                if not t: send(chat,"درخواست پیدا نشد.",user_id=uid); return
                c.execute("SELECT * FROM players WHERE user_id=%s FOR UPDATE",(t["sender_id"],)); s=c.fetchone()
                c.execute("SELECT * FROM players WHERE user_id=%s FOR UPDATE",(uid,)); r=c.fetchone()
                if not accept:
                    c.execute("UPDATE trade_requests SET status='rejected' WHERE id=%s",(tid,))
                elif t["trade_type"]=="money":
                    if s["money"]<t["amount"]: c.execute("UPDATE trade_requests SET status='cancelled' WHERE id=%s",(tid,)); send(chat,"موجودی فرستنده کافی نیست.",user_id=uid); return
                    c.execute("UPDATE players SET money=money-%s WHERE user_id=%s",(t["amount"],s["user_id"]))
                    c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(t["amount"],MAX_MONEY,uid))
                    c.execute("UPDATE trade_requests SET status='accepted' WHERE id=%s",(tid,))
                else:
                    c.execute("SELECT amount FROM inventory WHERE user_id=%s AND item=%s FOR UPDATE",(s["user_id"],t["item"]))
                    have=c.fetchone()
                    if not have or have["amount"]<t["amount"]:
                        c.execute("UPDATE trade_requests SET status='cancelled' WHERE id=%s",(tid,)); send(chat,"موجودی منبع فرستنده کافی نیست.",user_id=uid); return
                    c.execute("UPDATE inventory SET amount=amount-%s WHERE user_id=%s AND item=%s",(t["amount"],s["user_id"],t["item"]))
                    c.execute("""INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s)
                        ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount""",(uid,t["item"],t["amount"]))
                    c.execute("UPDATE trade_requests SET status='accepted' WHERE id=%s",(tid,))
                sender_chat=s["chat_id"]
        send(chat,"درخواست تجارت تأیید شد." if accept else "درخواست تجارت رد شد.",user_id=uid)
        send(sender_chat,"درخواست تجارت شما تأیید شد." if accept else "درخواست تجارت شما رد شد.")
        return
    process_text(chat,uid,data,sender.get("username",""))

@app.route("/",methods=["GET"])
def home(): return "World Domination Bale bot is running.",200

@app.route("/health",methods=["GET"])
def health(): return {"status":"ok"},200

@app.route("/webhook/<secret>",methods=["POST"])
def webhook(secret):
    if not SECRET or not hmac.compare_digest(secret,SECRET): abort(403)
    update=request.get_json(silent=True) or {}
    if update.get("callback_query"):
        try: callback_process(update["callback_query"])
        except Exception: log.exception("Callback processing failed")
        return {"ok":True}
    # پیام‌های کانال و گروه نباید وارد پردازش منوی خصوصی شوند.
    if update.get("channel_post") or update.get("edited_channel_post"):
        return {"ok":True}
    message=update.get("message") or update.get("edited_message")
    if not message: return {"ok":True}
    chat=message.get("chat") or {}
    if chat.get("type") not in ("private",None):
        return {"ok":True}
    sender=message.get("from") or {}
    text=(message.get("text") or "").strip()
    if not chat.get("id") or not sender.get("id") or not text: return {"ok":True}
    uid=int(sender["id"]); chat_id=int(chat["id"])
    try:
        start_arg=None
        if text.startswith("/start") and len(text.split())>1: start_arg=text.split(maxsplit=1)[1]
        ensure_player(uid,chat_id,sender.get("username",""),start_arg)
        with db() as conn:
            with conn.cursor() as c:
                c.execute("UPDATE players SET last_activity=NOW() WHERE user_id=%s",(uid,))
        process_text(chat_id,uid,text,sender.get("username",""))
    except Exception:
        log.exception("Update processing failed")
        send(chat_id,"⚠️ خطایی رخ داد. لطفاً دوباره تلاش کنید.",user_id=uid)
    return {"ok":True}


# ============================================================
# PATCHED GAME FLOW (complete callback/state handling)
# ============================================================

def _player_choices(exclude=None):
    with db() as conn:
        with conn.cursor() as c:
            if exclude is None:
                c.execute("SELECT user_id,country,chat_id FROM players WHERE country IS NOT NULL ORDER BY country")
            else:
                c.execute("SELECT user_id,country,chat_id FROM players WHERE country IS NOT NULL AND user_id<>%s ORDER BY country", (exclude,))
            return c.fetchall()

def _admin_asset_menu(chat, uid, target_id, mode):
    rows=[[btn("💰 پول",f"assetkind:{mode}:{target_id}:money"),btn("📦 منبع",f"assetkind:{mode}:{target_id}:resource")],
          [btn("🧰 تجهیزات بازی",f"assetkind:{mode}:{target_id}:equipment")]]
    send(chat,"نوع دارایی را انتخاب کنید:",rows,uid)

def _safe_int(value, minimum=1, maximum=MAX_MONEY):
    if not str(value).isdigit(): return None
    n=int(value)
    return n if minimum <= n <= maximum else None

def process_text(chat, uid, text, username="", callback_message=None):
    p=get_player(uid)
    if not p:
        send(chat,"برای شروع /start را بزنید.",user_id=uid); return
    if text=="/id": send(chat,f"🆔 شناسه عددی شما: {uid}",user_id=uid); return
    if text.startswith("/start"):
        parts=text.split(maxsplit=1); arg=parts[1] if len(parts)>1 else None
        if arg: ensure_player(uid,chat,username,arg)
        if not membership_ok(uid): membership_prompt(chat,uid); return
        p=get_player(uid)
        if not p["country"]: country_page(chat,0,uid)
        else: send(chat,"🌍 به بازی World Domination خوش آمدید.\n\n"+status_text(uid),user_id=uid)
        return
    if text in ("join_channel","check_membership"):
        if membership_ok(uid):
            p=get_player(uid)
            if not p["country"]: country_page(chat,0,uid)
            else: send(chat,"عضویت تأیید شد.\n\n"+status_text(uid),user_id=uid)
        else: membership_prompt(chat,uid)
        return
    if not membership_ok(uid): membership_prompt(chat,uid); return
    p=get_player(uid)
    if text in ("🏠 منوی اصلی","/menu"):
        clear_state(uid); send(chat,"🏠 منوی اصلی\n\n"+status_text(uid),user_id=uid); return
    if text=="⬅️ برگشت":
        clear_state(uid); send(chat,"به منوی اصلی برگشتید.",user_id=uid); return
    if not p["country"] and not is_admin(uid):
        if text.startswith("country_page:"):
            page=_safe_int(text.split(":",1)[1],0,10); country_page(chat,page or 0,uid); return
        if text.startswith("country:"):
            country=text.split(":",1)[1]
            if country not in COUNTRIES: send(chat,"کشور معتبر نیست.",user_id=uid); return
            with db() as conn:
                with conn.cursor() as c:
                    c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(country,))
                    c.execute("UPDATE players SET country=%s,state=NULL WHERE user_id=%s AND country IS NULL AND NOT EXISTS(SELECT 1 FROM players WHERE country=%s)",(country,uid,country))
                    ok=c.rowcount==1
                    if ok:
                        c.execute("SELECT invited_by FROM players WHERE user_id=%s",(uid,)); inv=c.fetchone()
                        if inv and inv["invited_by"]:
                            c.execute("INSERT INTO invite_claims(invited_id,inviter_id,paid) VALUES(%s,%s,false) ON CONFLICT DO NOTHING",(uid,inv["invited_by"]))
                            c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s AND EXISTS(SELECT 1 FROM invite_claims WHERE invited_id=%s AND paid=false)",(INVITE_REWARD,MAX_MONEY,inv["invited_by"],uid))
                            c.execute("UPDATE invite_claims SET paid=true WHERE invited_id=%s AND paid=false",(uid,))
                            c.execute("UPDATE players SET invite_paid=true WHERE user_id=%s",(uid,))
            if ok: event(f"کشور {country} وارد بازی شد."); send(chat,"✅ کشور شما ثبت شد.\n\n"+status_text(uid),user_id=uid)
            else: send(chat,"این کشور قبلاً انتخاب شده است.",user_id=uid); country_page(chat,0,uid)
            return
        send(chat,"ابتدا یک کشور انتخاب کنید.",user_id=uid); return
    accrue(uid); p=get_player(uid); state=p["state"]

    # Input states
    if state and state.startswith("sell_amount|"):
        n=_safe_int(text)
        if n is None: send(chat,"تعداد معتبر وارد کنید.",user_id=uid); return
        sell_resource(chat,uid,state.split("|",1)[1],n); clear_state(uid); return
    if state=="war_target":
        target=find_country(text)
        if not target: send(chat,"نام کشور مقصد را دقیق وارد کنید.",user_id=uid); return
        execute_game_attack(chat,uid,target["user_id"]); clear_state(uid); return
    if state=="announcement":
        if len(text.strip())<2: send(chat,"متن اعلامیه کوتاه است.",user_id=uid); return
        if notify_channel(f"📢 اعلامیه کشور {p['country']}\n\n{text.strip()}"):
            event(f"اعلامیه کشور {p['country']} منتشر شد."); send(chat,"✅ اعلامیه در کانال منتشر شد.",user_id=uid)
        else: send(chat,"ارسال اعلامیه ناموفق بود؛ تنظیمات کانال را بررسی کنید.",user_id=uid)
        clear_state(uid); return
    if state=="trade_target":
        target=find_country(text.split(":",1)[1] if text.startswith("tradecountry:") else text)
        if not target or target["user_id"]==uid: send(chat,"کشور مقصد معتبر نیست.",user_id=uid); return
        set_state(uid,f"trade_type|{target['user_id']}")
        send(chat,"نوع دارایی را انتخاب کنید:",[[btn("💰 پول","tradekind:money"),btn("📦 منبع","tradekind:resource")],[btn("🧰 تجهیزات","tradekind:equipment")]],uid); return
    if state and state.startswith("trade_amount|"):
        _,target_id,kind,item=state.split("|",3); n=_safe_int(text)
        if n is None: send(chat,"مقدار معتبر وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c:
                if kind=="money": c.execute("SELECT money FROM players WHERE user_id=%s",(uid,)); have=c.fetchone();
                else:
                    table="inventory" if kind=="resource" else "equipment"
                    c.execute(f"SELECT amount FROM {table} WHERE user_id=%s AND item=%s",(uid,item)); have=c.fetchone()
                if not have or have["money"]<n if kind=="money" and have else (not have or have["amount"]<n):
                    send(chat,"موجودی شما کافی نیست.",user_id=uid); return
                c.execute("INSERT INTO trade_requests(sender_id,receiver_id,trade_type,item,amount) VALUES(%s,%s,%s,%s,%s) RETURNING id",(uid,int(target_id),kind,item,n)); tid=c.fetchone()["id"]
                c.execute("SELECT chat_id,country FROM players WHERE user_id=%s",(int(target_id),)); rec=c.fetchone()
        clear_state(uid); send(chat,f"درخواست انتقال #{tid} ارسال شد.",user_id=uid)
        if rec: send(rec["chat_id"],f"درخواست انتقال {n:,} از نوع {kind} ({item}) از کشور {p['country']} دریافت شد.",[[btn("📩 بررسی درخواست‌ها","trade_inbox")]],int(target_id))
        return
    if state and state.startswith("alliance_create"):
        name=text.strip()[:40]
        if len(name)<3: send(chat,"نام اتحاد باید حداقل ۳ نویسه باشد.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c:
                c.execute("INSERT INTO alliances(name,leader_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",(name,uid))
                ok=c.rowcount==1
                if ok: c.execute("UPDATE players SET alliance=%s,state=NULL WHERE user_id=%s",(name,uid))
        if ok: event(f"اتحاد «{name}» به رهبری کشور {p['country']} تشکیل شد.",True); send(chat,f"اتحاد «{name}» ساخته شد.",user_id=uid)
        else: send(chat,"این نام اتحاد قبلاً استفاده شده است.",user_id=uid)
        clear_state(uid); return
    if state and state.startswith("admin_amount|"):
        if not is_admin(uid): clear_state(uid); return
        _,action,target_id=state.split("|",2); n=_safe_int(text)
        if n is None: send(chat,"مبلغ معتبر وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c:
                if action=="admgive": c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(n,MAX_MONEY,int(target_id)))
                else: c.execute("UPDATE players SET money=GREATEST(0,money-%s) WHERE user_id=%s",(n,int(target_id)))
        audit(uid,action,f"user={target_id}, amount={n}"); clear_state(uid); send(chat,"عملیات مدیریت انجام شد.",user_id=uid); return
    if state=="admin_giveall":
        if not is_admin(uid): clear_state(uid); return
        n=_safe_int(text)
        if n is None: send(chat,"مبلغ معتبر وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c: c.execute("UPDATE players SET money=LEAST(money+%s,%s)",(n,MAX_MONEY))
        audit(uid,"give_all",str(n)); clear_state(uid); send(chat,"پول به همه بازیکنان اضافه شد.",user_id=uid); return
    if state and state.startswith("catalog_edit|"):
        if not is_admin(uid): clear_state(uid); return
        item=state.split("|",1)[1]; parts=[x.strip() for x in text.split(",")]
        if len(parts)!=3 or not all(x.isdigit() for x in parts): send(chat,"فرمت: قیمت,قدرت,جان",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c: c.execute("UPDATE equipment_catalog SET price=%s,points=%s,hp=%s WHERE item=%s",(*map(int,parts),item))
        audit(uid,"edit_catalog",f"{item}:{text}"); clear_state(uid); send(chat,"مشخصات بازی تغییر کرد.",user_id=uid); return
    if state and state.startswith("admin_transfer_amount|"):
        if not is_admin(uid): clear_state(uid); return
        _,source_id,dest_id,kind,item=state.split("|",4); n=_safe_int(text)
        if n is None: send(chat,"مقدار معتبر وارد کنید.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c:
                if kind=="money":
                    c.execute("UPDATE players SET money=money-%s WHERE user_id=%s AND money>=%s",(n,int(source_id),n))
                    if c.rowcount!=1: send(chat,"موجودی پول کشور مبدأ کافی نیست.",user_id=uid); return
                    c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(n,MAX_MONEY,int(dest_id)))
                else:
                    table="inventory" if kind=="resource" else "equipment"
                    c.execute(f"UPDATE {table} SET amount=amount-%s WHERE user_id=%s AND item=%s AND amount>=%s",(n,int(source_id),item,n))
                    if c.rowcount!=1: send(chat,"موجودی کشور مبدأ کافی نیست.",user_id=uid); return
                    if kind=="resource":
                        c.execute("INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount",(int(dest_id),item,n))
                    else:
                        c.execute("SELECT points,kind FROM equipment WHERE user_id=%s AND item=%s",(int(source_id),item)); meta=c.fetchone()
                        c.execute("INSERT INTO equipment(user_id,item,amount,points,kind) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=equipment.amount+EXCLUDED.amount",(int(dest_id),item,n,meta["points"],meta["kind"]))
                        c.execute("WITH moved AS (SELECT id FROM equipment_units WHERE user_id=%s AND item=%s ORDER BY id LIMIT %s) UPDATE equipment_units SET user_id=%s WHERE id IN (SELECT id FROM moved)",(int(source_id),item,n,int(dest_id)))
        audit(uid,"admin_transfer",f"{source_id}->{dest_id} {kind}:{item} x{n}"); clear_state(uid); send(chat,"انتقال دارایی انجام شد.",user_id=uid); return
    if state and state.startswith("asset_amount|"):
        if not is_admin(uid): clear_state(uid); return
        _,mode,target_id,kind,item=state.split("|",4); n=_safe_int(text)
        if n is None: send(chat,"مقدار معتبر وارد کنید.",user_id=uid); return
        ids=[]
        if target_id=="all":
            with db() as conn:
                with conn.cursor() as c: c.execute("SELECT user_id FROM players WHERE country IS NOT NULL"); ids=[r["user_id"] for r in c.fetchall()]
        else: ids=[int(target_id)]
        with db() as conn:
            with conn.cursor() as c:
                for tid in ids:
                    if kind=="money": c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(n,MAX_MONEY,tid))
                    elif kind=="resource": c.execute("INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount",(tid,item,n))
                    else:
                        c.execute("SELECT points,category FROM equipment_catalog WHERE item=%s",(item,)); cat=c.fetchone()
                        if cat:
                            ek="defense" if cat["category"]=="سامانه‌های پدافندی" else "attack"
                            c.execute("INSERT INTO equipment(user_id,item,amount,points,kind) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=equipment.amount+EXCLUDED.amount",(tid,item,n,cat["points"],ek))
                            c.execute("INSERT INTO equipment_units(user_id,item,hp,max_hp) SELECT %s,%s,hp,hp FROM equipment_catalog WHERE item=%s",(tid,item,item))
        audit(uid,"asset_add" if mode=="add" else "asset_transfer",f"{target_id}:{kind}:{item}:{n}"); clear_state(uid); send(chat,"دارایی ثبت شد.",user_id=uid); return

    # Menus and callback actions
    if text=="🛠 پنل مدیریت": admin_panel(chat,uid); return
    if text=="👤 وضعیت کشور": send(chat,status_text(uid),user_id=uid); return
    if text=="🏭 کارخانه‌ها": building_menu(chat,"کارخانه",FACTORIES,uid); return
    if text=="⛏ معادن": building_menu(chat,"معدن",MINES,uid); return
    if text=="🌾 کشاورزی": building_menu(chat,"مزرعه",FARMS,uid); return
    if text=="🛒 فروش منابع": start_sell(chat,uid); return
    if text=="📦 مشاهده انبار": send(chat,inventory_text(uid),user_id=uid); return
    if text=="🧰 خرید تجهیزات": equipment_menu(chat,uid); return
    if text=="🛡 ارتقای دفاع": upgrade_defense(chat,uid); return
    if text=="🛡 خرید سپر": send(chat,"🛡 خرید سپر\n۱ ساعت: ۳۰۰۰ تومان\n۲ ساعت: ۶۰۰۰ تومان\n۴ ساعت: ۸۰۰۰ تومان\nفعال‌سازی فقط پس از تأیید مدیریت.\nهماهنگی: @gamer239",[[btn("۱ ساعت","shieldreq:1"),btn("۲ ساعت","shieldreq:2")],[btn("۴ ساعت","shieldreq:4")]],uid); return
    if text=="⚔️ جنگ":
        opts=_player_choices(uid); send(chat,"کشور هدف را انتخاب کنید:",[[btn(r["country"],"war:"+r["country"])] for r in opts],uid); return
    if text=="🤝 اتحادها": send(chat,"مدیریت اتحادها:",[[btn("➕ ساخت اتحاد","alliance_create"),btn("🔎 فهرست اتحادها","alliance_list")],[btn("🤝 عضویت در اتحاد","alliance_join"),btn("🚪 ترک اتحاد","alliance_leave")],[btn("🗑 انحلال اتحاد","alliance_disband")]],uid); return
    if text=="🔄 تجارت" or text=="📦 انتقال دارایی":
        set_state(uid,"trade_target"); opts=_player_choices(uid); send(chat,"کشور مقصد را انتخاب کنید:",[[btn(r["country"],"tradecountry:"+r["country"])] for r in opts],uid); return
    if text=="🎁 دعوت دوستان":
        link=f"https://bale.ai/{BOT_USERNAME}?start={p['invite_code']}" if BOT_USERNAME else f"کد دعوت شما: {p['invite_code']}\nتنظیم BALE_BOT_USERNAME در Render برای نمایش لینک لازم است."
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT COUNT(*) n FROM invite_claims WHERE inviter_id=%s AND paid=true",(uid,)); n=c.fetchone()["n"]
        send(chat,f"🎁 دعوت دوستان\n{link}\nپاداش دعوت موفق: {INVITE_REWARD:,} پول بازی\nدعوت‌های موفق: {n}",user_id=uid); return
    if text=="📢 اعلامیه":
        if not is_admin(uid): send(chat,"ارسال اعلامیه کانال فقط برای مدیر ربات فعال است.",user_id=uid); return
        set_state(uid,"announcement"); send(chat,"متن اعلامیه را بنویسید:",user_id=uid); return
    if text=="🏆 رتبه‌بندی":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT country,money,attack,defense FROM players WHERE country IS NOT NULL ORDER BY money+attack*100+defense*100 DESC LIMIT 10"); rows=c.fetchall()
        send(chat,"🏆 رتبه‌بندی\n"+("\n".join(f"{i}. {r['country']} | پول {r['money']:,} | امتیاز {r['attack']+r['defense']:,}" for i,r in enumerate(rows,1)) if rows else "هنوز کشوری ثبت نشده."),user_id=uid); return
    if text=="📰 گزارش رویدادها":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT message FROM events ORDER BY id DESC LIMIT 10"); rows=c.fetchall()
        send(chat,"📰 رویدادها\n"+("\n".join("• "+r["message"] for r in rows) if rows else "رویدادی نیست."),user_id=uid); return
    if text=="📖 راهنما": send(chat,"📖 راهنما\nکارخانه، معدن و مزرعه منابع تولید می‌کنند. منابع را بفروشید، تجهیزات امتیازی بازی بخرید، اتحاد تشکیل دهید و تجارت کنید. رقابت‌ها صرفاً محاسبات امتیازی داخل بازی هستند.",user_id=uid); return
    if text=="🚪 خروج از بازی": send(chat,"با خروج، کشور آزاد و پیشرفت بازی پاک می‌شود؛ حساب باقی می‌ماند. مطمئن هستید؟",[[btn("تأیید خروج","exit_confirm"),btn("انصراف","exit_cancel")]],uid); return
    if text=="exit_cancel": send(chat,"خروج لغو شد.",user_id=uid); return
    if text=="exit_confirm":
        with db() as conn:
            with conn.cursor() as c:
                c.execute("DELETE FROM buildings WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM inventory WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM equipment WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM equipment_units WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM battle_selections WHERE user_id=%s OR target_id=%s",(uid,uid))
                c.execute("UPDATE players SET country=NULL,money=100000,attack=0,defense=0,damage=0,alliance=NULL,state=NULL,shield_expires_at=NULL,last_tick=NOW() WHERE user_id=%s",(uid,))
        send(chat,"از بازی خارج شدید. حساب شما باقی است و کشور آزاد شد.",user_id=uid); return

    if text.startswith("build:"):
        try: _,kind,index=text.split(":"); buy_building(chat,uid,kind,{"کارخانه":FACTORIES,"معدن":MINES,"مزرعه":FARMS}[kind][int(index)])
        except Exception: send(chat,"گزینه ساخت معتبر نیست.",user_id=uid)
        return
    if text.startswith("equipcat:"): equipment_category(chat,uid,text.split(":",1)[1]); return
    if text.startswith("buyeq:"): purchase_equipment(chat,uid,text.split(":",1)[1]); return
    if text.startswith("sellitem:"):
        item=text.split(":",1)[1]; set_state(uid,"sell_amount|"+item); send(chat,f"چه تعداد «{item}» می‌فروشید؟",user_id=uid); return
    if text.startswith("war:"):
        target=find_country(text.split(":",1)[1])
        if target: execute_game_attack(chat,uid,target["user_id"])
        else: send(chat,"کشور هدف پیدا نشد.",user_id=uid)
        return
    if text.startswith("shieldreq:"):
        hours=_safe_int(text.split(":",1)[1],1,4)
        if hours not in (1,2,4): send(chat,"مدت سپر معتبر نیست.",user_id=uid); return
        with db() as conn:
            with conn.cursor() as c: c.execute("INSERT INTO shield_requests(user_id,hours) VALUES(%s,%s)",(uid,hours))
        send(chat,"درخواست شما ثبت شد؛ پس از تأیید مدیریت فعال می‌شود.",user_id=uid); return
    if text=="alliance_create": set_state(uid,"alliance_create"); send(chat,"نام اتحاد را بنویسید:",user_id=uid); return
    if text=="alliance_list":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT a.name,p.country FROM alliances a JOIN players p ON p.user_id=a.leader_id ORDER BY a.name"); rows=c.fetchall()
        send(chat,"🤝 اتحادها\n"+("\n".join(f"{r['name']} — رهبر: {r['country']}" for r in rows) if rows else "اتحادی وجود ندارد."),user_id=uid); return
    if text=="alliance_join":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT name FROM alliances ORDER BY name"); rows=c.fetchall()
        send(chat,"اتحاد موردنظر را انتخاب کنید:",[[btn(r["name"],"alliancejoin:"+r["name"])] for r in rows],uid); return
    if text.startswith("alliancejoin:"):
        name=text.split(":",1)[1]
        with db() as conn:
            with conn.cursor() as c: c.execute("UPDATE players SET alliance=%s WHERE user_id=%s AND EXISTS(SELECT 1 FROM alliances WHERE name=%s)",(name,uid,name)); ok=c.rowcount==1
        send(chat,"عضویت در اتحاد انجام شد." if ok else "اتحاد پیدا نشد.",user_id=uid); return
    if text=="alliance_leave":
        with db() as conn:
            with conn.cursor() as c: c.execute("UPDATE players SET alliance=NULL WHERE user_id=%s RETURNING country",(uid,)); row=c.fetchone()
        send(chat,"از اتحاد خارج شدید." if row else "شما عضو اتحادی نیستید.",user_id=uid); return
    if text=="alliance_disband":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT name FROM alliances WHERE leader_id=%s",(uid,)); a=c.fetchone()
            if a:
                with conn.cursor() as c: c.execute("UPDATE players SET alliance=NULL WHERE alliance=%s",(a["name"],)); c.execute("DELETE FROM alliances WHERE name=%s",(a["name"],))
        if a: event(f"اتحاد «{a['name']}» منحل شد.",True); send(chat,"اتحاد منحل شد.",user_id=uid)
        else: send(chat,"فقط رهبر اتحاد می‌تواند آن را منحل کند.",user_id=uid)
        return
    if text=="trade_inbox":
        with db() as conn:
            with conn.cursor() as c: c.execute("SELECT id,sender_id,trade_type,item,amount FROM trade_requests WHERE receiver_id=%s AND status='pending' ORDER BY id",(uid,)); rows=c.fetchall()
        for r in rows: send(chat,f"درخواست #{r['id']} از شناسه {r['sender_id']}\n{r['trade_type']} | {r['item']} | {r['amount']:,}",[[btn("✅ تأیید",f"tradeaccept:{r['id']}"),btn("❌ رد",f"tradereject:{r['id']}")]],uid)
        if not rows: send(chat,"درخواست در انتظار ندارید.",user_id=uid)
        return
    if text.startswith("tradecountry:"):
        target=find_country(text.split(":",1)[1])
        if not target or target["user_id"]==uid: send(chat,"کشور مقصد معتبر نیست.",user_id=uid); return
        set_state(uid,f"trade_type|{target['user_id']}"); send(chat,"نوع دارایی را انتخاب کنید:",[[btn("پول","tradekind:money"),btn("منبع","tradekind:resource")],[btn("تجهیزات","tradekind:equipment")]],uid); return
    if text.startswith("tradekind:"):
        if not state or not state.startswith("trade_type|"): send(chat,"ابتدا کشور مقصد را انتخاب کنید.",user_id=uid); return
        kind=text.split(":",1)[1]; target_id=state.split("|",1)[1]
        if kind=="money": set_state(uid,f"trade_amount|{target_id}|money|پول"); send(chat,"مبلغ را وارد کنید:",user_id=uid); return
        table="inventory" if kind=="resource" else "equipment"
        with db() as conn:
            with conn.cursor() as c: c.execute(f"SELECT item,amount FROM {table} WHERE user_id=%s AND amount>0 ORDER BY item",(uid,)); rows=c.fetchall()
        send(chat,"مورد را انتخاب کنید:",[[btn(f"{r['item']} ({r['amount']})",f"tradeitem:{kind}:{target_id}:{r['item']}")] for r in rows],uid); return
    if text.startswith("tradeitem:"):
        _,kind,target_id,item=text.split(":",3); set_state(uid,f"trade_amount|{target_id}|{kind}|{item}"); send(chat,"مقدار را وارد کنید:",user_id=uid); return
    if text.startswith("tradeaccept:") or text.startswith("tradereject:"):
        tid=int(text.split(":",1)[1]); accept=text.startswith("tradeaccept:")
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT * FROM trade_requests WHERE id=%s AND receiver_id=%s AND status='pending' FOR UPDATE",(tid,uid)); t=c.fetchone()
                if not t: send(chat,"درخواست پیدا نشد.",user_id=uid); return
                c.execute("SELECT * FROM players WHERE user_id=%s FOR UPDATE",(t["sender_id"],)); src=c.fetchone()
                if not accept: c.execute("UPDATE trade_requests SET status='rejected' WHERE id=%s",(tid,))
                elif t["trade_type"]=="money":
                    if src["money"]<t["amount"]: c.execute("UPDATE trade_requests SET status='cancelled' WHERE id=%s",(tid,)); send(chat,"پول فرستنده کافی نیست.",user_id=uid); return
                    c.execute("UPDATE players SET money=money-%s WHERE user_id=%s",(t["amount"],src["user_id"]))
                    c.execute("UPDATE players SET money=LEAST(money+%s,%s) WHERE user_id=%s",(t["amount"],MAX_MONEY,uid)); c.execute("UPDATE trade_requests SET status='accepted' WHERE id=%s",(tid,))
                else:
                    table="inventory" if t["trade_type"]=="resource" else "equipment"
                    c.execute(f"SELECT amount FROM {table} WHERE user_id=%s AND item=%s FOR UPDATE",(src["user_id"],t["item"])); have=c.fetchone()
                    if not have or have["amount"]<t["amount"]: c.execute("UPDATE trade_requests SET status='cancelled' WHERE id=%s",(tid,)); send(chat,"موجودی فرستنده کافی نیست.",user_id=uid); return
                    c.execute(f"UPDATE {table} SET amount=amount-%s WHERE user_id=%s AND item=%s",(t["amount"],src["user_id"],t["item"]))
                    if t["trade_type"]=="resource": c.execute("INSERT INTO inventory(user_id,item,amount) VALUES(%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=inventory.amount+EXCLUDED.amount",(uid,t["item"],t["amount"]))
                    else:
                        c.execute("SELECT points,kind FROM equipment WHERE user_id=%s AND item=%s",(src["user_id"],t["item"])); meta=c.fetchone()
                        c.execute("INSERT INTO equipment(user_id,item,amount,points,kind) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(user_id,item) DO UPDATE SET amount=equipment.amount+EXCLUDED.amount",(uid,t["item"],t["amount"],meta["points"],meta["kind"]))
                        c.execute("WITH moved AS (SELECT id FROM equipment_units WHERE user_id=%s AND item=%s ORDER BY id LIMIT %s) UPDATE equipment_units SET user_id=%s WHERE id IN (SELECT id FROM moved)",(src["user_id"],t["item"],t["amount"],uid))
                    c.execute("UPDATE trade_requests SET status='accepted' WHERE id=%s",(tid,))
                src_chat=src["chat_id"]
        send(chat,"درخواست تأیید شد." if accept else "درخواست رد شد.",user_id=uid); send(src_chat,"درخواست انتقال شما تأیید شد." if accept else "درخواست انتقال شما رد شد."); return

    # Admin panel
    if text.startswith("adm:"):
        if not is_admin(uid): send(chat,"دسترسی غیرمجاز.",user_id=uid); return
        act=text.split(":",1)[1]
        if act=="stats": admin_stats(chat,uid); return
        if act=="logs": admin_audit_list(chat,uid); return
        if act=="clearlogs_confirm": send(chat,"گزارش‌های مدیریت پاک شوند؟",[[btn("تأیید","adm:clearlogs_yes"),btn("لغو","🛠 پنل مدیریت")]],uid); return
        if act=="clearlogs_yes":
            with db() as conn:
                with conn.cursor() as c: c.execute("DELETE FROM admin_audit")
            send(chat,"گزارش‌ها پاک شدند.",user_id=uid); return
        if act=="attacks":
            with db() as conn:
                with conn.cursor() as c: c.execute("UPDATE app_settings SET value=CASE WHEN value='true' THEN 'false' ELSE 'true' END WHERE key='attacks_enabled' RETURNING value"); val=c.fetchone()["value"]
            audit(uid,"toggle_attacks",val); send(chat,"حمله‌ها فعال شدند." if val=="true" else "حمله‌ها بسته شدند.",user_id=uid); return
        if act=="giveall": set_state(uid,"admin_giveall"); send(chat,"مبلغ را وارد کنید:",user_id=uid); return
        if act=="report": admin_country_select(chat,uid,"admreport"); return
        if act=="shield":
            with db() as conn:
                with conn.cursor() as c: c.execute("SELECT id,user_id,hours FROM shield_requests WHERE status='pending' ORDER BY id"); rows=c.fetchall()
            send(chat,"درخواست‌های سپر:",[[btn(f"#{r['id']} | کاربر {r['user_id']} | {r['hours']} ساعت",f"shieldapprove:{r['id']}")] for r in rows],uid); return
        if act=="catalog":
            with db() as conn:
                with conn.cursor() as c: c.execute("SELECT item,price,points FROM equipment_catalog ORDER BY item"); rows=c.fetchall()
            send(chat,"مورد را برای ویرایش انتخاب کنید:",[[btn(f"{r['item']} | {r['price']:,} | {r['points']:,}","catalogitem:"+r["item"])] for r in rows],uid); return
        if act in ("give","take","clear_money","reset","delete"):
            admin_country_select(chat,uid,"adm"+act); return
        if act in ("transfer","addasset"):
            rows=[[btn(r["country"]+f" | {r['user_id']}",f"assettarget:{act}:{r['user_id']}")] for r in _player_choices()]
            if act=="addasset": rows.insert(0,[btn("همه کشورها","assetall:add")])
            send(chat,"کشور مقصد را انتخاب کنید:",rows,uid); return
        return
    if text.startswith("admreport:"):
        if not is_admin(uid): return
        tid=int(text.split(":")[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT * FROM players WHERE user_id=%s",(tid,)); t=c.fetchone()
                c.execute("SELECT item,amount,kind FROM equipment WHERE user_id=%s",(tid,)); eq=c.fetchall()
                c.execute("SELECT item,amount FROM inventory WHERE user_id=%s",(tid,)); inv=c.fetchall()
        if t: send(chat,f"🌍 {t['country']} | ID {tid}\n💰 {t['money']:,}\n⚔️ {t['attack']:,} | 🛡 {t['defense']:,}\nتجهیزات:\n"+"\n".join(f"{x['item']}: {x['amount']} ({x['kind']})" for x in eq)+"\nمنابع:\n"+"\n".join(f"{x['item']}: {x['amount']}" for x in inv),user_id=uid)
        return
    if text.startswith(("admgive:","admtake:","admclear_money:","admreset:","admdelete:")):
        if not is_admin(uid): return
        action,target=text.split(":",1); tid=int(target)
        if action=="admclear_money":
            with db() as conn:
                with conn.cursor() as c: c.execute("UPDATE players SET money=0 WHERE user_id=%s",(tid,))
            audit(uid,"clear_money",str(tid)); send(chat,"پول کشور صفر شد.",user_id=uid); return
        if action=="admreset": send(chat,"بازنشانی کشور تأیید شود؟",[[btn("تأیید",f"resetyes:{tid}"),btn("لغو","🛠 پنل مدیریت")]],uid); return
        if action=="admdelete": send(chat,"حذف کامل حساب تأیید شود؟",[[btn("حذف",f"deleteyes:{tid}"),btn("لغو","🛠 پنل مدیریت")]],uid); return
        set_state(uid,f"admin_amount|{action}|{tid}"); send(chat,"مبلغ را وارد کنید:",user_id=uid); return
    if text.startswith("resetyes:"):
        if is_admin(uid): do_reset(chat,uid,int(text.split(":")[1]))
        return
    if text.startswith("deleteyes:"):
        if is_admin(uid): do_delete(chat,uid,int(text.split(":")[1]))
        return
    if text.startswith("assetall:"):
        if not is_admin(uid): return
        _admin_asset_menu(chat,uid,"all",text.split(":",1)[1]); return
    if text.startswith("assettarget:"):
        if not is_admin(uid): return
        _,mode,tid=text.split(":",2)
        if mode=="transfer":
            set_state(uid,f"admin_transfer_dest|{tid}")
            rows=[[btn(r["country"]+f" | {r['user_id']}",f"transferdest:{tid}:{r['user_id']}")] for r in _player_choices() if str(r["user_id"])!=tid]
            send(chat,"کشور مقصد انتقال را انتخاب کنید:",rows,uid); return
        _admin_asset_menu(chat,uid,tid,mode); return
    if text.startswith("transferdest:"):
        if not is_admin(uid): return
        _,source_id,dest_id=text.split(":",2)
        set_state(uid,f"admin_transfer_kind|{source_id}|{dest_id}")
        send(chat,"نوع دارایی برای انتقال:",[[btn("💰 پول",f"transferkind:{source_id}:{dest_id}:money"),btn("📦 منبع",f"transferkind:{source_id}:{dest_id}:resource")],[btn("🧰 تجهیزات",f"transferkind:{source_id}:{dest_id}:equipment")]],uid); return
    if text.startswith("transferkind:"):
        if not is_admin(uid): return
        _,source_id,dest_id,kind=text.split(":",3)
        if kind=="money": set_state(uid,f"admin_transfer_amount|{source_id}|{dest_id}|money|پول"); send(chat,"مبلغ انتقال را وارد کنید:",user_id=uid); return
        table="inventory" if kind=="resource" else "equipment"
        with db() as conn:
            with conn.cursor() as c: c.execute(f"SELECT item,amount FROM {table} WHERE user_id=%s AND amount>0 ORDER BY item",(int(source_id),)); rows=c.fetchall()
        send(chat,"مورد را انتخاب کنید:",[[btn(f"{r['item']} ({r['amount']})",f"transferitem:{source_id}:{dest_id}:{kind}:{r['item']}")] for r in rows],uid); return
    if text.startswith("transferitem:"):
        if not is_admin(uid): return
        _,source_id,dest_id,kind,item=text.split(":",4)
        set_state(uid,f"admin_transfer_amount|{source_id}|{dest_id}|{kind}|{item}"); send(chat,"مقدار انتقال را وارد کنید:",user_id=uid); return
    if text.startswith("assetkind:"):
        if not is_admin(uid): return
        _,mode,tid,kind=text.split(":",3)
        if kind=="money": set_state(uid,f"asset_amount|{mode}|{tid}|money|پول"); send(chat,"مقدار پول را وارد کنید:",user_id=uid); return
        if kind=="resource":
            items=sorted(RESOURCE_VALUES)
        else:
            with db() as conn:
                with conn.cursor() as c: c.execute("SELECT item FROM equipment_catalog ORDER BY item"); items=[r["item"] for r in c.fetchall()]
        send(chat,"مورد را انتخاب کنید:",[[btn(x,f"assetitem:{mode}:{tid}:{kind}:{x}")] for x in items],uid); return
    if text.startswith("assetitem:"):
        if not is_admin(uid): return
        _,mode,tid,kind,item=text.split(":",4); set_state(uid,f"asset_amount|{mode}|{tid}|{kind}|{item}"); send(chat,"مقدار را وارد کنید:",user_id=uid); return
    if text.startswith("catalogitem:"):
        if not is_admin(uid): return
        item=text.split(":",1)[1]; set_state(uid,"catalog_edit|"+item); send(chat,"قیمت,قدرت,جان را با ویرگول وارد کنید:",user_id=uid); return
    if text.startswith("shieldapprove:"):
        if not is_admin(uid): return
        rid=int(text.split(":",1)[1])
        with db() as conn:
            with conn.cursor() as c:
                c.execute("SELECT user_id,hours FROM shield_requests WHERE id=%s AND status='pending' FOR UPDATE",(rid,)); r=c.fetchone()
                if not r: send(chat,"درخواست پیدا نشد.",user_id=uid); return
                c.execute("UPDATE players SET shield_expires_at=GREATEST(COALESCE(shield_expires_at,NOW()),NOW())+(%s*INTERVAL '1 hour') WHERE user_id=%s",(r["hours"],r["user_id"]))
                c.execute("UPDATE shield_requests SET status='approved' WHERE id=%s",(rid,)); c.execute("SELECT chat_id FROM players WHERE user_id=%s",(r["user_id"],)); dest=c.fetchone()
        audit(uid,"approve_shield",str(rid)); send(chat,"سپر فعال شد.",user_id=uid)
        if dest: send(dest["chat_id"],f"🛡 سپر {r['hours']} ساعته فعال شد.",user_id=r["user_id"])
        return
    send(chat,"این گزینه شناخته نشد. از دکمه‌های منو استفاده کنید.",user_id=uid)

def callback_process(callback):
    data=callback.get("data",""); message=callback.get("message") or {}; chat=(message.get("chat") or {}).get("id")
    sender=callback.get("from") or {}; uid=int(sender.get("id",0))
    if not chat or not uid: return
    answer_callback(callback.get("id",""))
    process_text(chat,uid,data,sender.get("username",""))


try:
    if DATABASE_URL: init_db()
    else: log.error("DATABASE_URL is not configured.")
    if TOKEN and SECRET: register_webhook()
    else: log.warning("Bot token or webhook secret is missing.")
except Exception:
    log.exception("Startup initialization failed")

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.getenv("PORT","10000")))
