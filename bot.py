import os
import hmac
import logging
import random
import re
from contextlib import contextmanager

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
BASE_URL = os.getenv(
    "BASE_URL",
    "https://world-domination-ntlt.onrender.com"
).rstrip("/")

# شناسه مدیر اصلی + شناسه‌های اختیاری از متغیر محیطی
ADMIN_IDS = {"1827673817"}
ADMIN_IDS.update(
    x.strip()
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip()
)

MAX_MONEY = 9_000_000_000_000_000_000
HOURLY_INCOME_CAP = 500_000

API = f"https://tapi.bale.ai/bot{TOKEN}/"
app = Flask(__name__)

COUNTRIES = [
    "ایران", "ترکیه", "عراق", "افغانستان", "پاکستان",
    "هند", "چین", "ژاپن", "کره جنوبی", "روسیه",
    "اوکراین", "آلمان", "فرانسه", "بریتانیا", "ایتالیا",
    "اسپانیا", "مصر", "عربستان", "برزیل", "کانادا"
]

# تجهیزات کاملاً خیالی و امتیازی بازی
EQUIPMENT = [
    ("نیروهای زمینی", [
        ("واحد زمینی سبک", 4000, 8),
        ("واحد زمینی پیشرفته", 8000, 16),
        ("واحد پشتیبانی", 9000, 20),
        ("واحد امدادی", 7000, 12),
        ("واحد لجستیکی", 11000, 18)
    ]),
    ("نیروهای هوایی", [
        ("واحد هوایی گشتی", 15000, 25),
        ("واحد هوایی پیشرفته", 22000, 35),
        ("واحد ترابری", 18000, 22),
        ("واحد شناسایی خیالی", 19000, 28),
        ("واحد پشتیبانی هوایی", 20000, 30)
    ]),
    ("سامانه‌های دفاعی", [
        ("سامانه دفاعی سطح ۱", 12000, 12),
        ("سامانه دفاعی سطح ۲", 25000, 24),
        ("سامانه دفاعی سطح ۳", 40000, 38),
        ("سامانه دفاعی سطح ۴", 55000, 50),
        ("سپر امتیازی ویژه", 65000, 60)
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
    ("کارخانه مصالح", "مصالح", 10000, 9)
]

MINES = [
    ("معدن آهن", "سنگ آهن", 10000, 10),
    ("معدن مس", "مس", 13000, 8),
    ("معدن طلا", "طلا", 30000, 2),
    ("معدن نقره", "نقره", 22000, 3),
    ("معدن زغال‌سنگ", "زغال‌سنگ", 9000, 12),
    ("معدن بوکسیت", "بوکسیت", 12000, 8),
    ("معدن کانی ویژه", "کانی ویژه", 35000, 1),
    ("معدن نمک", "نمک", 7000, 14),
    ("معدن سرب", "سرب", 11000, 7),
    ("معدن روی", "روی", 11500, 7),
    ("معدن سنگ آهک", "سنگ آهک", 8000, 12),
    ("معدن گچ", "گچ", 7500, 12),
    ("معدن فسفات", "فسفات", 14000, 6),
    ("معدن لیتیوم", "لیتیوم", 26000, 3),
    ("معدن کبالت", "کبالت", 21000, 4),
    ("معدن منگنز", "منگنز", 12500, 7),
    ("معدن گوگرد", "گوگرد", 9000, 9),
    ("معدن مرمر", "مرمر", 15000, 5),
    ("معدن گرانیت", "گرانیت", 13500, 6),
    ("معدن سیلیس", "سیلیس", 12000, 8)
]

FARMS = [
    ("مزرعه گندم", "گندم", 5000, 12),
    ("مزرعه برنج", "برنج", 6500, 10),
    ("مزرعه ذرت", "ذرت", 5500, 11),
    ("باغ میوه", "میوه", 7000, 9),
    ("دامداری", "محصول دامی", 9000, 7),
    ("گلخانه", "سبزیجات", 8000, 10),
    ("مزرعه پنبه", "پنبه", 7500, 8),
    ("زنبورداری", "عسل", 6000, 6),
    ("شیلات", "ماهی", 8500, 8),
    ("مزرعه نیشکر", "نیشکر", 6500, 10),
    ("مزرعه چای", "چای", 7000, 8),
    ("باغ زیتون", "زیتون", 7500, 7),
    ("مزرعه سیب‌زمینی", "سیب‌زمینی", 5500, 11),
    ("مزرعه گوجه", "گوجه", 5000, 12),
    ("مزرعه پیاز", "پیاز", 4800, 12),
    ("مرغداری", "تخم‌مرغ", 8000, 9),
    ("گاوداری", "شیر", 9500, 8),
    ("باغ خرما", "خرما", 7000, 7),
    ("مزرعه سویا", "سویا", 6500, 9),
    ("مزرعه جو", "جو", 5200, 11)
]

MAIN_MENU = [
    ["👤 وضعیت کشور", "🏭 کارخانه‌ها"],
    ["⛏ معادن", "🌾 کشاورزی"],
    ["🛒 فروش منابع", "📦 مشاهده انبار"],
    ["🧰 خرید تجهیزات", "⚔️ جنگ"],
    ["🛡 ارتقای دفاع", "🤝 اتحادها"],
    ["🔄 تجارت", "📢 اعلامیه"],
    ["🏆 رتبه‌بندی", "📰 گزارش رویدادها"]
]

RESOURCE_VALUES = {
    "طلا": 500,
    "نقره": 250,
    "مس": 120,
    "لیتیوم": 300,
    "کبالت": 220,
    "قطعه الکترونیکی": 180,
    "ماشین‌آلات": 200,
    "خودرو": 180,
    "سوخت": 150,
    "دارو": 130,
    "مواد غذایی": 80,
    "محصول دامی": 90,
    "عسل": 100,
    "ماهی": 80,
    "میوه": 70,
    "پارچه": 80,
    "فولاد": 100,
    "سیمان": 60
}

# ============================================================
# DATABASE
# ============================================================

@contextmanager
def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL تنظیم نشده است.")

    conn = psycopg2.connect(
        DATABASE_URL,
        sslmode="require",
        cursor_factory=RealDictCursor
    )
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
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS players (
                    user_id BIGINT PRIMARY KEY,
                    chat_id BIGINT NOT NULL,
                    username TEXT,
                    country TEXT UNIQUE,
                    money BIGINT NOT NULL DEFAULT 100000,
                    attack BIGINT NOT NULL DEFAULT 0,
                    defense BIGINT NOT NULL DEFAULT 0,
                    alliance TEXT,
                    state TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    last_tick TIMESTAMPTZ DEFAULT NOW(),
                    damage INTEGER NOT NULL DEFAULT 0
                )
            """)

            migrations = [
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS username TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS country TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS money BIGINT NOT NULL DEFAULT 100000",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS attack BIGINT NOT NULL DEFAULT 0",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS defense BIGINT NOT NULL DEFAULT 0",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS alliance TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS state TEXT",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW()",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS last_tick TIMESTAMPTZ DEFAULT NOW()",
                "ALTER TABLE players ADD COLUMN IF NOT EXISTS damage INTEGER NOT NULL DEFAULT 0"
            ]
            for sql in migrations:
                cur.execute(sql)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS buildings (
                    id BIGSERIAL PRIMARY KEY,
                    user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                    kind TEXT NOT NULL,
                    name TEXT NOT NULL,
                    product TEXT NOT NULL,
                    cost BIGINT NOT NULL,
                    rate INTEGER NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 1
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS inventory (
                    user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                    item TEXT NOT NULL,
                    amount BIGINT NOT NULL DEFAULT 0,
                    PRIMARY KEY(user_id, item)
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS equipment (
                    user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                    item TEXT NOT NULL,
                    amount INTEGER NOT NULL DEFAULT 0,
                    points INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(user_id, item)
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS alliances (
                    name TEXT PRIMARY KEY,
                    leader_id BIGINT NOT NULL REFERENCES players(user_id),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id BIGSERIAL PRIMARY KEY,
                    message TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_events_created
                ON events(created_at DESC)
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS trade_requests (
                    id BIGSERIAL PRIMARY KEY,
                    sender_id BIGINT REFERENCES players(user_id),
                    receiver_id BIGINT REFERENCES players(user_id),
                    trade_type TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    item TEXT,
                    amount BIGINT NOT NULL DEFAULT 0
                )
            """)

            cur.execute("""
                ALTER TABLE trade_requests
                ADD COLUMN IF NOT EXISTS item TEXT
            """)
            cur.execute("""
                ALTER TABLE trade_requests
                ADD COLUMN IF NOT EXISTS amount BIGINT NOT NULL DEFAULT 0
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS battles (
                    id BIGSERIAL PRIMARY KEY,
                    attacker_id BIGINT REFERENCES players(user_id),
                    defender_id BIGINT REFERENCES players(user_id),
                    equipment TEXT NOT NULL,
                    damage INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)

            # انتخاب تجهیزات جنگ؛ داده‌های قبلی را دست نمی‌زند.
            cur.execute("""
                CREATE TABLE IF NOT EXISTS battle_selections (
                    user_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                    target_id BIGINT REFERENCES players(user_id) ON DELETE CASCADE,
                    item TEXT NOT NULL,
                    amount INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(user_id, item)
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_trade_receiver
                ON trade_requests(receiver_id, status)
            """)

    log.info("Database initialization completed.")


# ============================================================
# BALE API
# ============================================================

def bale(method, payload):
    if not TOKEN:
        log.error("BALE_BOT_TOKEN is missing.")
        return {}

    try:
        response = requests.post(
            API + method,
            json=payload,
            timeout=20
        )
        response.raise_for_status()
        data = response.json()

        if data.get("ok") is False:
            log.error("Bale API error: %s", data)

        return data

    except Exception:
        log.exception("Bale API request failed.")
        return {}


def is_admin(user_id):
    return str(user_id) in ADMIN_IDS


def main_menu_rows(user_id=None):
    rows = [row[:] for row in MAIN_MENU]
    if user_id is not None and is_admin(user_id):
        rows.append(["🛠 پنل مدیریت"])
    return rows


def keyboard(rows=None, user_id=None):
    if rows is None:
        rows = main_menu_rows(user_id)
    else:
        rows = [row[:] for row in rows]

    rows.append(["⬅️ برگشت به صفحه قبل", "🏠 منوی اصلی"])
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "is_persistent": True
    }


def send(chat_id, text, rows=None, user_id=None):
    return bale("sendMessage", {
        "chat_id": int(chat_id),
        "text": str(text),
        "reply_markup": keyboard(rows, user_id),
        "disable_web_page_preview": True
    })


def notify_channel(text):
    if not CHANNEL_ID:
        return False

    result = bale("sendMessage", {
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": True
    })
    return result.get("ok") is True or "result" in result


def register_webhook():
    if not TOKEN or not SECRET:
        return

    bale("setWebhook", {
        "url": f"{BASE_URL}/webhook/{SECRET}"
    })


# ============================================================
# PLAYER HELPERS
# ============================================================

def ensure_player(user_id, chat_id, username):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO players(user_id, chat_id, username)
                VALUES(%s, %s, %s)
                ON CONFLICT(user_id)
                DO UPDATE SET
                    chat_id = EXCLUDED.chat_id,
                    username = EXCLUDED.username
            """, (user_id, chat_id, username or ""))


def get_player(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM players WHERE user_id=%s",
                (user_id,)
            )
            return cur.fetchone()


def set_state(user_id, state):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE players SET state=%s WHERE user_id=%s",
                (state, user_id)
            )


def event(message):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO events(message) VALUES(%s)",
                (message,)
            )


def clear_state(user_id):
    set_state(user_id, None)


def country_page(chat_id, page=0, user_id=None):
    start = page * 8
    chunk = COUNTRIES[start:start + 8]
    rows = [[country] for country in chunk]

    nav = []
    if page > 0:
        nav.append("⬅️ کشورهای قبلی")
    if start + 8 < len(COUNTRIES):
        nav.append("کشورهای بعدی ➡️")
    if nav:
        rows.append(nav)

    send(
        chat_id,
        "🌍 کشور خود را انتخاب کنید:\nهر بازیکن فقط یک کشور می‌تواند داشته باشد.",
        rows,
        user_id
    )


def status_text(user_id):
    player = get_player(user_id)

    if not player or not player["country"]:
        return "هنوز کشوری انتخاب نکرده‌اید."

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(SUM(quantity), 0) AS total
                FROM buildings WHERE user_id=%s
            """, (user_id,))
            buildings_count = cur.fetchone()["total"]

            cur.execute("""
                SELECT COALESCE(SUM(amount), 0) AS total
                FROM equipment WHERE user_id=%s
            """, (user_id,))
            equipment_count = cur.fetchone()["total"]

    alliance = player["alliance"] or "بدون اتحاد"

    return (
        f"🌍 کشور: {player['country']}\n"
        f"💰 پول: {player['money']:,}\n"
        f"🧰 تجهیزات: {equipment_count}\n"
        f"⚔️ امتیاز حمله: {player['attack']}\n"
        f"🛡 امتیاز دفاع: {player['defense']}\n"
        f"📊 درصد آسیب بازی: {player['damage']}٪\n"
        f"🤝 اتحاد: {alliance}\n"
        f"🏗 ساختمان‌ها: {buildings_count}"
    )


# ============================================================
# ECONOMY
# ============================================================

def accrue(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    EXTRACT(EPOCH FROM (NOW() - last_tick))/3600 AS hours
                FROM players
                WHERE user_id=%s
                FOR UPDATE
            """, (user_id,))
            row = cur.fetchone()

            if not row:
                return

            hours = max(0, min(int(row["hours"] or 0), 24 * 30))
            if hours < 1:
                return

            cur.execute("""
                SELECT product, SUM(rate * quantity) AS amount
                FROM buildings
                WHERE user_id=%s
                GROUP BY product
            """, (user_id,))

            resource_rows = cur.fetchall()
            total_hourly_income = 0

            for item in resource_rows:
                hourly_amount = int(item["amount"] or 0)
                amount = hourly_amount * hours

                if amount > 0:
                    cur.execute("""
                        INSERT INTO inventory(user_id, item, amount)
                        VALUES(%s, %s, %s)
                        ON CONFLICT(user_id, item)
                        DO UPDATE SET
                            amount = inventory.amount + EXCLUDED.amount
                    """, (user_id, item["product"], amount))

                unit_value = RESOURCE_VALUES.get(item["product"], 50)
                total_hourly_income += hourly_amount * unit_value

            total_hourly_income = min(
                total_hourly_income,
                HOURLY_INCOME_CAP
            )
            earned = total_hourly_income * hours

            if earned > 0:
                cur.execute("""
                    UPDATE players
                    SET money = LEAST(money + %s, %s)
                    WHERE user_id=%s
                """, (earned, MAX_MONEY, user_id))

            cur.execute("""
                UPDATE players
                SET last_tick = last_tick + (%s * INTERVAL '1 hour')
                WHERE user_id=%s
            """, (hours, user_id))


def buy_building(chat_id, user_id, kind, entry):
    name, product, cost, rate = entry

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT money FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if not player or player["money"] < cost:
                send(chat_id, f"❌ پول کافی نیست.\nقیمت: {cost:,}", user_id=user_id)
                return

            cur.execute("""
                UPDATE players SET money=money-%s
                WHERE user_id=%s
            """, (cost, user_id))

            cur.execute("""
                INSERT INTO buildings
                (user_id, kind, name, product, cost, rate)
                VALUES(%s, %s, %s, %s, %s, %s)
            """, (user_id, kind, name, product, cost, rate))

    player = get_player(user_id)
    event(f"یک ساختمان جدید در کشور {player['country']} ساخته شد.")
    send(
        chat_id,
        f"✅ {name} خریداری شد.\n"
        f"محصول: {product}\n"
        f"تولید: {rate} واحد در ساعت\n"
        f"درآمد پولی نیز بر اساس تولید ساختمان محاسبه می‌شود.",
        user_id=user_id
    )


def building_menu(chat_id, kind, items, user_id=None):
    rows = [
        [f"{entry[0]} | {entry[2]:,}"]
        for entry in items
    ]
    send(chat_id, f"برای خرید {kind} یکی از گزینه‌ها را انتخاب کنید:", rows, user_id)


def inventory_text(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT item, amount
                FROM inventory
                WHERE user_id=%s AND amount>0
                ORDER BY item
            """, (user_id,))
            rows = cur.fetchall()

    if not rows:
        return "📦 انبار شما فعلاً خالی است."

    return "📦 موجودی انبار:\n" + "\n".join(
        f"• {row['item']}: {row['amount']:,}"
        for row in rows
    )


def sell_resource(chat_id, user_id, item_name, amount):
    price = 100

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT amount FROM inventory
                WHERE user_id=%s AND item=%s
                FOR UPDATE
            """, (user_id, item_name))
            row = cur.fetchone()

            if not row or row["amount"] < amount:
                send(chat_id, "❌ موجودی کافی نیست.", user_id=user_id)
                return False

            cur.execute("""
                UPDATE inventory
                SET amount=amount-%s
                WHERE user_id=%s AND item=%s
            """, (amount, user_id, item_name))

            cur.execute("""
                UPDATE players
                SET money=LEAST(money+%s, %s), state=NULL
                WHERE user_id=%s
            """, (amount * price, MAX_MONEY, user_id))

    send(
        chat_id,
        f"✅ فروش انجام شد.\n"
        f"محصول: {item_name}\n"
        f"تعداد: {amount:,}\n"
        f"دریافتی: {amount * price:,}",
        user_id=user_id
    )
    return True


# ============================================================
# EQUIPMENT AND DEFENSE
# ============================================================

def equipment_menu(chat_id, user_id=None):
    send(
        chat_id,
        "🧰 دسته تجهیزات را انتخاب کنید:",
        [[category] for category, items in EQUIPMENT],
        user_id
    )


def equipment_category_menu(chat_id, category, user_id=None):
    for cat, items in EQUIPMENT:
        if cat == category:
            rows = [
                [f"{name} | {cost:,}"]
                for name, cost, points in items
            ]
            send(chat_id, f"🧰 {category}:", rows, user_id)
            return


def purchase_equipment(chat_id, user_id, name, cost, points):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT money FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if not player or player["money"] < cost:
                send(chat_id, "❌ پول کشور کافی نیست.", user_id=user_id)
                return

            cur.execute("""
                INSERT INTO equipment(user_id, item, amount, points)
                VALUES(%s, %s, 1, %s)
                ON CONFLICT(user_id, item)
                DO UPDATE SET amount=equipment.amount+1
            """, (user_id, name, points))

            cur.execute("""
                UPDATE players
                SET money=money-%s, attack=attack+%s
                WHERE user_id=%s
            """, (cost, points, user_id))

    send(
        chat_id,
        f"✅ {name} خریداری شد.\n"
        f"امتیاز افزوده‌شده: {points}",
        user_id=user_id
    )


def upgrade_defense(chat_id, user_id):
    cost = 10000
    points = 10

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT money FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if not player or player["money"] < cost:
                send(chat_id, f"❌ پول کافی نیست. هزینه ارتقا: {cost:,}", user_id=user_id)
                return

            cur.execute("""
                UPDATE players
                SET money=money-%s, defense=defense+%s
                WHERE user_id=%s
            """, (cost, points, user_id))

    player = get_player(user_id)
    event(f"کشور {player['country']} دفاع خود را ارتقا داد.")
    send(
        chat_id,
        f"🛡 دفاع کشور ارتقا یافت.\n"
        f"امتیاز دفاعی افزوده‌شده: {points}\n"
        f"هزینه: {cost:,}",
        user_id=user_id
    )


# ============================================================
# WAR SYSTEM - ABSTRACT GAME SCORES
# ============================================================

def get_owned_equipment(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT item, amount, points
                FROM equipment
                WHERE user_id=%s AND amount>0
                ORDER BY item
            """, (user_id,))
            return cur.fetchall()


def clear_battle_selection(user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM battle_selections WHERE user_id=%s",
                (user_id,)
            )


def show_war_equipment(chat_id, user_id, target_id):
    owned = get_owned_equipment(user_id)

    if not owned:
        send(
            chat_id,
            "❌ هنوز تجهیزاتی ندارید.\nابتدا از بخش خرید تجهیزات، تجهیزات تهیه کنید.",
            user_id=user_id
        )
        clear_state(user_id)
        return

    rows = []
    for item in owned:
        rows.append([f"{item['item']} | موجودی: {item['amount']}"])

    rows.append(["⚔️ اجرای عملیات"])
    rows.append(["❌ لغو جنگ"])

    send(
        chat_id,
        "🧰 تجهیزات موردنظر را انتخاب کنید.\n"
        "برای هر مورد، تعداد دلخواه را وارد کنید؛ سپس اجرای عملیات را بزنید.",
        rows,
        user_id
    )


def save_war_item(chat_id, user_id, target_id, item_name, amount):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT amount FROM equipment
                WHERE user_id=%s AND item=%s
                FOR UPDATE
            """, (user_id, item_name))
            owned = cur.fetchone()

            if not owned or amount < 1 or amount > owned["amount"]:
                send(chat_id, "❌ تعداد واردشده بیشتر از موجودی شماست.", user_id=user_id)
                return False

            cur.execute("""
                INSERT INTO battle_selections(user_id, target_id, item, amount)
                VALUES(%s, %s, %s, %s)
                ON CONFLICT(user_id, item)
                DO UPDATE SET
                    target_id=EXCLUDED.target_id,
                    amount=EXCLUDED.amount
            """, (user_id, target_id, item_name, amount))

    send(chat_id, f"✅ تعداد {amount} عدد «{item_name}» برای این جنگ انتخاب شد.", user_id=user_id)
    return True


def execute_war(chat_id, user_id, target_id):
    own = get_player(user_id)
    opponent = get_player(target_id)

    if not own or not opponent or not opponent["country"]:
        send(chat_id, "❌ کشور هدف پیدا نشد.", user_id=user_id)
        clear_state(user_id)
        clear_battle_selection(user_id)
        return

    if user_id == target_id:
        send(chat_id, "نمی‌توانید کشور خودتان را انتخاب کنید.", user_id=user_id)
        return

    with db() as conn:
        with conn.cursor() as cur:
            # قفل‌کردن بازیکنان برای جلوگیری از مصرف هم‌زمان موجودی
            ids = sorted([int(user_id), int(target_id)])
            cur.execute("""
                SELECT user_id, attack, defense, damage, country, chat_id
                FROM players
                WHERE user_id = ANY(%s)
                ORDER BY user_id
                FOR UPDATE
            """, (ids,))
            locked_players = {row["user_id"]: row for row in cur.fetchall()}

            attacker = locked_players.get(int(user_id))
            defender = locked_players.get(int(target_id))

            if not attacker or not defender:
                send(chat_id, "اطلاعات یکی از کشورها پیدا نشد.", user_id=user_id)
                return

            cur.execute("""
                SELECT item, amount
                FROM battle_selections
                WHERE user_id=%s AND target_id=%s AND amount>0
                FOR UPDATE
            """, (user_id, target_id))
            selections = cur.fetchall()

            if not selections:
                send(chat_id, "❌ هنوز هیچ تجهیزی برای جنگ انتخاب نکرده‌اید.", user_id=user_id)
                return

            selected_names = []
            selected_points = 0

            for selection in selections:
                cur.execute("""
                    SELECT amount, points
                    FROM equipment
                    WHERE user_id=%s AND item=%s
                    FOR UPDATE
                """, (user_id, selection["item"]))
                stock = cur.fetchone()

                if not stock or stock["amount"] < selection["amount"]:
                    send(
                        chat_id,
                        f"❌ موجودی «{selection['item']}» کافی نیست. دوباره انتخاب کنید.",
                        user_id=user_id
                    )
                    return

                selected_points += stock["points"] * selection["amount"]
                selected_names.append(
                    f"{selection['item']} × {selection['amount']}"
                )

            # تجهیزات انتخاب‌شده مصرف می‌شوند و امتیاز خریداری‌شده از حمله کم می‌شود.
            for selection in selections:
                cur.execute("""
                    UPDATE equipment
                    SET amount=amount-%s
                    WHERE user_id=%s AND item=%s
                """, (
                    selection["amount"],
                    user_id,
                    selection["item"]
                ))

            cur.execute("""
                UPDATE players
                SET attack=GREATEST(0, attack-%s)
                WHERE user_id=%s
            """, (selected_points, user_id))

            attack_score = int(attacker["attack"]) + random.randint(0, 20)
            defense_score = int(defender["defense"]) + random.randint(0, 20)

            damage = 0
            reward = 0

            if attack_score > defense_score:
                damage = min(20, max(1, attack_score - defense_score))
                new_damage = min(100, int(defender["damage"]) + damage)

                cur.execute("""
                    UPDATE players SET damage=%s
                    WHERE user_id=%s
                """, (new_damage, target_id))

                attacker_report = (
                    f"🏆 نتیجه جنگ با {defender['country']}: پیروزی!\n"
                    f"امتیاز کشور شما: {attack_score}\n"
                    f"امتیاز دفاعی رقیب: {defense_score}\n"
                    f"آسیب امتیازی ثبت‌شده: {damage}٪\n"
                    f"مجموع آسیب بازی رقیب: {new_damage}٪"
                )

                defender_report = (
                    f"⚠️ گزارش جنگ\n"
                    f"کشور {attacker['country']} با شما رقابت کرد.\n"
                    f"نتیجه این مرحله به سود کشور مقابل بود.\n"
                    f"آسیب امتیازی این مرحله: {damage}٪\n"
                    f"مجموع آسیب بازی کشور شما: {new_damage}٪"
                )

                if new_damage >= 100:
                    reward = 5000
                    cur.execute("""
                        UPDATE players
                        SET money=LEAST(money+%s, %s)
                        WHERE user_id=%s
                    """, (reward, MAX_MONEY, user_id))

                    cur.execute("""
                        UPDATE players SET damage=0
                        WHERE user_id=%s
                    """, (target_id,))

                    attacker_report += (
                        f"\n🎁 پاداش تکمیل رقابت: {reward:,} پول بازی"
                    )
                    defender_report += (
                        "\n📊 شاخص آسیب بازی به پایان رسید و دوباره از صفر محاسبه می‌شود."
                    )
            else:
                attacker_report = (
                    f"🛡 نتیجه جنگ با {defender['country']}: عدم پیروزی\n"
                    f"امتیاز کشور شما: {attack_score}\n"
                    f"امتیاز دفاعی رقیب: {defense_score}\n"
                    "این مرحله به سود کشور هدف تمام شد."
                )
                defender_report = (
                    f"🏆 کشور شما در رقابت با {attacker['country']} پیروز شد.\n"
                    f"امتیاز دفاعی کشور شما: {defense_score}\n"
                    f"امتیاز کشور رقیب: {attack_score}\n"
                    "در این مرحله آسیبی برای کشور شما ثبت نشد."
                )

            cur.execute("""
                INSERT INTO battles(attacker_id, defender_id, equipment, damage)
                VALUES(%s, %s, %s, %s)
            """, (
                user_id,
                target_id,
                "، ".join(selected_names),
                damage
            ))

            cur.execute("""
                DELETE FROM battle_selections
                WHERE user_id=%s
            """, (user_id,))

            cur.execute("""
                UPDATE players SET state=NULL
                WHERE user_id=%s
            """, (user_id,))

    event(
        f"رقابت جنگی میان {own['country']} و {opponent['country']} انجام شد."
    )

    send(
        chat_id,
        attacker_report + "\n\n🧰 تجهیزات مصرف‌شده:\n" + "، ".join(selected_names),
        user_id=user_id
    )

    # گزارش مستقل برای بازیکن هدف
    send(
        opponent["chat_id"],
        defender_report,
        user_id=target_id
    )

    notify_channel(
        f"⚔️ گزارش جنگ بازی\n"
        f"{own['country']} در برابر {opponent['country']}\n"
        f"{attacker_report}"
    )


# ============================================================
# RANKING AND EVENTS
# ============================================================

def show_rank(chat_id, user_id=None):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT country, money, attack, defense
                FROM players
                WHERE country IS NOT NULL
                ORDER BY (money + attack*100 + defense*100) DESC
                LIMIT 10
            """)
            rows = cur.fetchall()

    if not rows:
        send(chat_id, "هنوز رتبه‌بندی‌ای وجود ندارد.", user_id=user_id)
        return

    result = ["🏆 رتبه‌بندی کشورها"]

    for i, row in enumerate(rows, 1):
        score = row["attack"] + row["defense"]
        result.append(
            f"{i}. {row['country']} | "
            f"پول: {row['money']:,} | امتیاز: {score:,}"
        )

    send(chat_id, "\n".join(result), user_id=user_id)


def show_events(chat_id, user_id=None):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT message, created_at
                FROM events
                ORDER BY id DESC
                LIMIT 10
            """)
            rows = cur.fetchall()

    if not rows:
        send(chat_id, "📰 هنوز رویدادی ثبت نشده است.", user_id=user_id)
        return

    lines = ["📰 آخرین رویدادها"]
    for row in rows:
        created = row["created_at"]
        lines.append(
            f"• {row['message']} ({created.strftime('%Y-%m-%d %H:%M')})"
        )

    send(chat_id, "\n".join(lines), user_id=user_id)


# ============================================================
# ALLIANCES
# ============================================================

def alliance_menu(chat_id, user_id=None):
    send(
        chat_id,
        "🤝 بخش اتحادها:",
        [
            ["➕ ساخت اتحاد", "🔎 پیوستن به اتحاد"],
            ["🚪 خروج از اتحاد", "📋 فهرست اتحادها"]
        ],
        user_id
    )


def create_alliance(chat_id, user_id, name):
    name = name.strip()[:40]

    if len(name) < 2:
        send(chat_id, "نام اتحاد باید حداقل دو حرف داشته باشد.", user_id=user_id)
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT alliance FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if not player or player["alliance"]:
                send(chat_id, "شما از قبل عضو یک اتحاد هستید.", user_id=user_id)
                return

            cur.execute("""
                INSERT INTO alliances(name, leader_id)
                VALUES(%s, %s)
                ON CONFLICT(name) DO NOTHING
            """, (name, user_id))

            if cur.rowcount == 0:
                send(chat_id, "❌ این نام اتحاد قبلاً ثبت شده است.", user_id=user_id)
                return

            cur.execute("""
                UPDATE players SET alliance=%s, state=NULL
                WHERE user_id=%s
            """, (name, user_id))

    event(f"اتحاد جدیدی به نام {name} ساخته شد.")
    send(chat_id, f"✅ اتحاد «{name}» ساخته شد.", user_id=user_id)


def join_alliance(chat_id, user_id, name):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT alliance FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if not player or player["alliance"]:
                send(chat_id, "شما عضو یک اتحاد هستید. ابتدا خارج شوید.", user_id=user_id)
                return

            cur.execute(
                "SELECT name FROM alliances WHERE name=%s",
                (name.strip(),)
            )
            alliance = cur.fetchone()

            if not alliance:
                send(chat_id, "❌ چنین اتحادی پیدا نشد.", user_id=user_id)
                return

            cur.execute("""
                UPDATE players SET alliance=%s, state=NULL
                WHERE user_id=%s
            """, (name.strip(), user_id))

    event(f"یک کشور به اتحاد {name} پیوست.")
    send(chat_id, f"✅ به اتحاد «{name}» پیوستید.", user_id=user_id)


def leave_alliance(chat_id, user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE players SET alliance=NULL
                WHERE user_id=%s
            """, (user_id,))

    send(chat_id, "از اتحاد خارج شدید.", user_id=user_id)


def list_alliances(chat_id, user_id=None):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT name FROM alliances ORDER BY name LIMIT 30
            """)
            rows = cur.fetchall()

    names = [row["name"] for row in rows]
    send(
        chat_id,
        "🤝 فهرست اتحادها:\n" +
        ("\n".join(names) if names else "هنوز اتحادی ساخته نشده است."),
        user_id=user_id
    )


# ============================================================
# COUNTRY LOOKUP
# ============================================================

def find_country(name):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT user_id, country, chat_id
                FROM players
                WHERE country=%s
            """, (name.strip(),))
            return cur.fetchone()


def country_choices(chat_id, exclude_country=None, user_id=None):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT country FROM players
                WHERE country IS NOT NULL
                ORDER BY country
            """)
            countries = [
                row["country"]
                for row in cur.fetchall()
                if row["country"] != exclude_country
            ]

    if not countries:
        send(chat_id, "هنوز کشور دیگری برای انتخاب وجود ندارد.", user_id=user_id)
        return

    rows = [[country] for country in countries]
    send(chat_id, "کشور موردنظر را انتخاب کنید:", rows, user_id)


# ============================================================
# LEGACY COMPETITION FUNCTION
# ============================================================

def run_competition(chat_id, user_id, target_country):
    opponent = find_country(target_country)
    own = get_player(user_id)

    if not opponent or opponent["user_id"] == user_id:
        send(chat_id, "❌ کشور معتبر نیست.", user_id=user_id)
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT attack, defense, damage
                FROM players WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            attacker = cur.fetchone()

            cur.execute("""
                SELECT attack, defense, damage
                FROM players WHERE user_id=%s FOR UPDATE
            """, (opponent["user_id"],))
            defender = cur.fetchone()

            if not attacker or not defender:
                send(chat_id, "اطلاعات یکی از کشورها پیدا نشد.", user_id=user_id)
                return

            attack_score = attacker["attack"] + random.randint(0, 20)
            defense_score = defender["defense"] + random.randint(0, 20)
            damage = 0

            if attack_score > defense_score:
                damage = min(20, max(1, attack_score - defense_score))
                new_damage = min(100, defender["damage"] + damage)

                cur.execute("""
                    UPDATE players SET damage=%s
                    WHERE user_id=%s
                """, (new_damage, opponent["user_id"]))

                result = (
                    f"🏆 رقابت را بردید!\n"
                    f"کشور {target_country}، {damage}٪ آسیب امتیازی دریافت کرد.\n"
                    f"مجموع آسیب: {new_damage}٪"
                )

                if new_damage >= 100:
                    reward = 5000
                    cur.execute("""
                        UPDATE players
                        SET money=LEAST(money+%s, %s)
                        WHERE user_id=%s
                    """, (reward, MAX_MONEY, user_id))

                    cur.execute("""
                        UPDATE players SET damage=0
                        WHERE user_id=%s
                    """, (opponent["user_id"],))

                    result += f"\n🎁 پاداش تکمیل رقابت: {reward:,} پول بازی"
            else:
                result = (
                    f"🛡 کشور {target_country} در رقابت امتیازی پیروز شد.\n"
                    "این بار امتیاز دفاعی رقیب بیشتر بود."
                )

            cur.execute("""
                UPDATE players SET state=NULL
                WHERE user_id=%s
            """, (user_id,))

            cur.execute("""
                INSERT INTO battles(attacker_id, defender_id, equipment, damage)
                VALUES(%s, %s, %s, %s)
            """, (
                user_id,
                opponent["user_id"],
                "رقابت امتیازی",
                damage
            ))

    event(
        f"رقابت امتیازی میان {own['country']} و {target_country} انجام شد."
    )
    send(chat_id, result, user_id=user_id)
    send(opponent["chat_id"], f"📩 گزارش رقابت با {own['country']}:\n{result}", user_id=opponent["user_id"])
    notify_channel(
        f"🏆 رقابت امتیازی\n{own['country']} در برابر {target_country}\n{result}"
    )


# ============================================================
# TRADE SYSTEM
# ============================================================

def start_trade(chat_id, user_id):
    set_state(user_id, "trade_target")
    country_choices(chat_id, get_player(user_id)["country"], user_id)


def create_trade(chat_id, user_id, target_country, trade_type, item, amount):
    receiver = find_country(target_country)
    sender = get_player(user_id)

    if not receiver or receiver["user_id"] == user_id:
        send(chat_id, "❌ کشور مقصد معتبر نیست.", user_id=user_id)
        return

    if amount < 1:
        send(chat_id, "مقدار باید بیشتر از صفر باشد.", user_id=user_id)
        return

    if trade_type == "money":
        if sender["money"] < amount:
            send(chat_id, "❌ پول کافی ندارید.", user_id=user_id)
            return
    elif trade_type == "resource":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT amount FROM inventory
                    WHERE user_id=%s AND item=%s
                """, (user_id, item))
                row = cur.fetchone()

        if not row or row["amount"] < amount:
            send(chat_id, "❌ موجودی این منبع کافی نیست.", user_id=user_id)
            return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO trade_requests
                (sender_id, receiver_id, trade_type, status, item, amount)
                VALUES(%s, %s, %s, 'pending', %s, %s)
                RETURNING id
            """, (user_id, receiver["user_id"], trade_type, item, amount))
            trade_id = cur.fetchone()["id"]

            cur.execute("""
                UPDATE players SET state=NULL
                WHERE user_id=%s
            """, (user_id,))

    sender_country = sender["country"]
    send(
        chat_id,
        f"✅ درخواست تجارت شماره {trade_id} برای {target_country} ارسال شد.",
        user_id=user_id
    )

    description = (
        f"{amount:,} پول بازی"
        if trade_type == "money"
        else f"{amount:,} واحد {item}"
    )

    send(
        receiver["chat_id"],
        f"📩 درخواست تجارت جدید\n"
        f"کشور فرستنده: {sender_country}\n"
        f"پیشنهاد: {description}\n"
        f"شماره درخواست: {trade_id}",
        [
            [f"✅ تأیید تجارت {trade_id}"],
            [f"❌ رد تجارت {trade_id}"]
        ],
        receiver["user_id"]
    )


def handle_trade_response(chat_id, user_id, text):
    match = re.fullmatch(r"(?:✅ تأیید تجارت|❌ رد تجارت) (\d+)", text)
    if not match:
        return False

    trade_id = int(match.group(1))
    accepted = text.startswith("✅")
    sender_chat = None
    sender_country = ""
    receiver_country = ""

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM trade_requests
                WHERE id=%s AND receiver_id=%s AND status='pending'
                FOR UPDATE
            """, (trade_id, user_id))
            trade = cur.fetchone()

            if not trade:
                send(chat_id, "❌ این درخواست وجود ندارد یا قبلاً بررسی شده است.", user_id=user_id)
                return True

            cur.execute("""
                SELECT user_id, chat_id, country, money
                FROM players
                WHERE user_id=%s
                FOR UPDATE
            """, (trade["sender_id"],))
            sender = cur.fetchone()

            cur.execute("""
                SELECT user_id, chat_id, country, money
                FROM players
                WHERE user_id=%s
                FOR UPDATE
            """, (trade["receiver_id"],))
            receiver = cur.fetchone()

            if not sender or not receiver:
                send(chat_id, "اطلاعات یکی از کشورها پیدا نشد.", user_id=user_id)
                return True

            sender_chat = sender["chat_id"]
            sender_country = sender["country"]
            receiver_country = receiver["country"]

            if not accepted:
                cur.execute("""
                    UPDATE trade_requests SET status='rejected'
                    WHERE id=%s
                """, (trade_id,))
            else:
                if trade["trade_type"] == "money":
                    if sender["money"] < trade["amount"]:
                        cur.execute("""
                            UPDATE trade_requests SET status='cancelled'
                            WHERE id=%s
                        """, (trade_id,))
                        send(chat_id, "❌ پول فرستنده دیگر کافی نیست.", user_id=user_id)
                        return True

                    cur.execute("""
                        UPDATE players SET money=money-%s
                        WHERE user_id=%s
                    """, (trade["amount"], sender["user_id"]))

                    cur.execute("""
                        UPDATE players
                        SET money=LEAST(money+%s, %s)
                        WHERE user_id=%s
                    """, (trade["amount"], MAX_MONEY, receiver["user_id"]))

                elif trade["trade_type"] == "resource":
                    cur.execute("""
                        SELECT amount FROM inventory
                        WHERE user_id=%s AND item=%s
                        FOR UPDATE
                    """, (sender["user_id"], trade["item"]))
                    resource = cur.fetchone()

                    if not resource or resource["amount"] < trade["amount"]:
                        cur.execute("""
                            UPDATE trade_requests SET status='cancelled'
                            WHERE id=%s
                        """, (trade_id,))
                        send(chat_id, "❌ موجودی منبع فرستنده کافی نیست.", user_id=user_id)
                        return True

                    cur.execute("""
                        UPDATE inventory SET amount=amount-%s
                        WHERE user_id=%s AND item=%s
                    """, (trade["amount"], sender["user_id"], trade["item"]))

                    cur.execute("""
                        INSERT INTO inventory(user_id, item, amount)
                        VALUES(%s, %s, %s)
                        ON CONFLICT(user_id, item)
                        DO UPDATE SET
                            amount=inventory.amount+EXCLUDED.amount
                    """, (receiver["user_id"], trade["item"], trade["amount"]))

                cur.execute("""
                    UPDATE trade_requests SET status='accepted'
                    WHERE id=%s
                """, (trade_id,))

    if accepted:
        send(chat_id, f"✅ تجارت شماره {trade_id} تأیید شد.", user_id=user_id)
        send(sender_chat, f"✅ درخواست تجارت شماره {trade_id} تأیید شد.")
        event(f"تجارت میان {sender_country} و {receiver_country} انجام شد.")
        notify_channel(f"🔄 تجارت انجام شد:\n{sender_country} و {receiver_country}")
    else:
        send(chat_id, f"درخواست تجارت شماره {trade_id} رد شد.", user_id=user_id)
        send(sender_chat, f"❌ درخواست تجارت شماره {trade_id} رد شد.")

    return True


# ============================================================
# ADMIN PANEL
# ============================================================

def admin_panel(chat_id, user_id):
    if not is_admin(user_id):
        send(chat_id, "⛔ شما دسترسی مدیریت ندارید.")
        return

    send(
        chat_id,
        "🛠 پنل مدیریت\n"
        "از این بخش می‌توانید به بازیکن مشخص یا همه بازیکنان پول اضافه کنید.",
        [
            ["💰 افزایش پول بازیکن"],
            ["💸 افزایش پول همه بازیکنان"],
            ["📊 آمار بازیکنان"]
        ],
        user_id
    )


def admin_give_to_player(chat_id, admin_id, target_id, amount):
    if not is_admin(admin_id):
        send(chat_id, "⛔ دسترسی غیرمجاز.")
        return

    if amount < 1 or amount > MAX_MONEY:
        send(chat_id, "❌ مبلغ معتبر نیست.")
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT user_id, country, money
                FROM players
                WHERE user_id=%s
                FOR UPDATE
            """, (target_id,))
            target = cur.fetchone()

            if not target:
                send(chat_id, "❌ بازیکنی با این شناسه پیدا نشد.", user_id=admin_id)
                return

            cur.execute("""
                UPDATE players
                SET money=LEAST(money+%s, %s)
                WHERE user_id=%s
                RETURNING money
            """, (amount, MAX_MONEY, target_id))
            new_money = cur.fetchone()["money"]

    event(f"مدیر به بازیکن {target_id} مبلغ {amount} پول بازی اضافه کرد.")
    send(
        chat_id,
        f"✅ مبلغ به بازیکن اضافه شد.\n"
        f"شناسه: {target_id}\n"
        f"کشور: {target['country'] or 'بدون کشور'}\n"
        f"مبلغ افزوده‌شده: {amount:,}\n"
        f"موجودی جدید: {new_money:,}",
        user_id=admin_id
    )

    target_player = get_player(target_id)
    if target_player:
        send(
            target_player["chat_id"],
            f"🎁 مدیر بازی {amount:,} پول به حساب کشور شما اضافه کرد.",
            user_id=target_id
        )


def admin_give_all(chat_id, admin_id, amount):
    if not is_admin(admin_id):
        send(chat_id, "⛔ دسترسی غیرمجاز.")
        return

    if amount < 1 or amount > MAX_MONEY:
        send(chat_id, "❌ مبلغ معتبر نیست.")
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE players
                SET money=LEAST(money+%s, %s)
            """, (amount, MAX_MONEY))
            count = cur.rowcount

    event(f"مدیر به همه بازیکنان مبلغ {amount} پول بازی اضافه کرد.")
    send(
        chat_id,
        f"✅ عملیات انجام شد.\n"
        f"تعداد بازیکنان: {count}\n"
        f"مبلغ افزوده‌شده به هر بازیکن: {amount:,}",
        user_id=admin_id
    )


def admin_stats(chat_id, admin_id):
    if not is_admin(admin_id):
        send(chat_id, "⛔ دسترسی غیرمجاز.")
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    COUNT(*) AS players,
                    COUNT(country) AS countries,
                    COALESCE(SUM(money), 0) AS total_money
                FROM players
            """)
            row = cur.fetchone()

    send(
        chat_id,
        f"📊 آمار بازی\n"
        f"👥 تعداد بازیکنان: {row['players']}\n"
        f"🌍 کشورهای انتخاب‌شده: {row['countries']}\n"
        f"💰 مجموع پول بازیکنان: {row['total_money']:,}",
        user_id=admin_id
    )


# ============================================================
# MESSAGE PROCESSING
# ============================================================

def process_text(chat_id, user_id, text, username=""):
    player = get_player(user_id)

    if not player:
        send(chat_id, "برای شروع /start را بزنید.")
        return

    # این دستور باید حتی قبل از انتخاب کشور هم کار کند.
    if text == "/id":
        send(
            chat_id,
            f"🆔 شناسه عددی شما:\n{user_id}",
            user_id=user_id
        )
        return

    if text == "/start":
        if not player["country"]:
            country_page(chat_id, 0, user_id)
        else:
            clear_state(user_id)
            send(
                chat_id,
                "🌍 به بازی World Domination خوش آمدید.\n\n" + status_text(user_id),
                user_id=user_id
            )
        return

    # بازیکنی که هنوز کشور ندارد فقط می‌تواند کشور انتخاب کند.
    if not player["country"]:
        if text == "کشورهای بعدی ➡️":
            country_page(chat_id, 1, user_id)
            return

        if text == "⬅️ کشورهای قبلی":
            country_page(chat_id, 0, user_id)
            return

        if text in COUNTRIES:
            with db() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s))",
                        (text,)
                    )
                    cur.execute(
                        "SELECT 1 FROM players WHERE country=%s",
                        (text,)
                    )
                    occupied = cur.fetchone()

                    if occupied:
                        ok = False
                    else:
                        cur.execute("""
                            UPDATE players
                            SET country=%s, state=NULL
                            WHERE user_id=%s AND country IS NULL
                        """, (text, user_id))
                        ok = cur.rowcount == 1

            if ok:
                event(f"کشور {text} انتخاب شد.")
                send(
                    chat_id,
                    f"✅ کشور {text} برای شما ثبت شد.\n\n{status_text(user_id)}",
                    user_id=user_id
                )
            else:
                send(chat_id, "❌ این کشور قبلاً انتخاب شده است.", user_id=user_id)
                country_page(chat_id, 0, user_id)
            return

        send(chat_id, "برای شروع /start را بزنید.")
        return

    accrue(user_id)
    player = get_player(user_id)
    state = player["state"]

    if handle_trade_response(chat_id, user_id, text):
        return

    # ناوبری اصلی
    if text == "🏠 منوی اصلی":
        clear_state(user_id)
        send(chat_id, "🏠 منوی اصلی بازی\n\n" + status_text(user_id), user_id=user_id)
        return

    if text == "⬅️ برگشت به صفحه قبل":
        clear_state(user_id)
        send(chat_id, "به منوی اصلی برگشتید.", user_id=user_id)
        return

    if text in ("لغو", "❌ لغو جنگ"):
        clear_state(user_id)
        clear_battle_selection(user_id)
        send(chat_id, "عملیات لغو شد.", user_id=user_id)
        return

    # ---------------- ADMIN STATES ----------------

    if state == "admin_give_target":
        if not is_admin(user_id):
            clear_state(user_id)
            send(chat_id, "⛔ دسترسی غیرمجاز.")
            return

        if not text.isdigit():
            send(chat_id, "شناسه عددی بازیکن را وارد کنید.", user_id=user_id)
            return

        target_id = int(text)
        target = get_player(target_id)

        if not target:
            send(chat_id, "❌ بازیکنی با این شناسه پیدا نشد. دوباره وارد کنید.", user_id=user_id)
            return

        set_state(user_id, f"admin_give_amount:{target_id}")
        send(
            chat_id,
            f"بازیکن پیدا شد: {target['country'] or 'بدون کشور'}\n"
            f"شناسه: {target_id}\n"
            f"مبلغی که باید اضافه شود را وارد کنید:",
            user_id=user_id
        )
        return

    if state and state.startswith("admin_give_amount:"):
        if not is_admin(user_id):
            clear_state(user_id)
            send(chat_id, "⛔ دسترسی غیرمجاز.")
            return

        target_id = int(state.split(":", 1)[1])

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "مبلغ معتبر و بزرگ‌تر از صفر وارد کنید.", user_id=user_id)
            return

        amount = int(text)
        admin_give_to_player(chat_id, user_id, target_id, amount)
        clear_state(user_id)
        return

    if state == "admin_all_amount":
        if not is_admin(user_id):
            clear_state(user_id)
            send(chat_id, "⛔ دسترسی غیرمجاز.")
            return

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "مبلغ معتبر و بزرگ‌تر از صفر وارد کنید.", user_id=user_id)
            return

        admin_give_all(chat_id, user_id, int(text))
        clear_state(user_id)
        return

    # ---------------- ANNOUNCEMENT ----------------

    if state == "announcement":
        if len(text.strip()) < 2:
            send(chat_id, "متن اعلامیه خیلی کوتاه است.", user_id=user_id)
            return

        message = (
            f"📢 اعلامیه کشور {player['country']}\n\n"
            f"{text.strip()}"
        )

        if notify_channel(message):
            event(f"اعلامیه کشور {player['country']} منتشر شد.")
            send(chat_id, "✅ اعلامیه در کانال منتشر شد.", user_id=user_id)
        else:
            send(
                chat_id,
                "❌ ارسال نشد. شناسه کانال و دسترسی ربات را بررسی کنید.",
                user_id=user_id
            )

        clear_state(user_id)
        return

    # ---------------- SELL RESOURCE ----------------

    if state == "sell_item":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT amount FROM inventory
                    WHERE user_id=%s AND item=%s
                """, (user_id, text))
                item = cur.fetchone()

        if not item or item["amount"] <= 0:
            send(chat_id, "این محصول در انبار شما نیست.", user_id=user_id)
            return

        set_state(user_id, "sell_amount:" + text)
        send(chat_id, f"چه تعداد از «{text}» را می‌فروشید؟", user_id=user_id)
        return

    if state and state.startswith("sell_amount:"):
        item_name = state.split(":", 1)[1]

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید.", user_id=user_id)
            return

        sell_resource(chat_id, user_id, item_name, int(text))
        return

    # ---------------- WAR STATES ----------------

    if state == "war_target":
        opponent = find_country(text)

        if not opponent or opponent["user_id"] == user_id:
            send(chat_id, "❌ کشور هدف معتبر نیست.", user_id=user_id)
            return

        clear_battle_selection(user_id)
        set_state(user_id, f"war_select:{opponent['user_id']}")
        show_war_equipment(chat_id, user_id, opponent["user_id"])
        return

    if state and state.startswith("war_select:"):
        target_id = int(state.split(":", 1)[1])

        if text == "⚔️ اجرای عملیات":
            execute_war(chat_id, user_id, target_id)
            return

        match = re.fullmatch(r"(.+) \| موجودی: (\d+)", text)
        if match:
            item_name = match.group(1)
            owned_amount = int(match.group(2))

            owned = get_owned_equipment(user_id)
            valid = next((x for x in owned if x["item"] == item_name), None)

            if not valid or valid["amount"] != owned_amount:
                send(chat_id, "موجودی تجهیزات تغییر کرده است. دوباره انتخاب کنید.", user_id=user_id)
                show_war_equipment(chat_id, user_id, target_id)
                return

            set_state(user_id, f"war_quantity:{target_id}:{item_name}")
            send(
                chat_id,
                f"چه تعداد «{item_name}» برای این جنگ انتخاب می‌کنید؟\n"
                f"موجودی شما: {owned_amount}",
                user_id=user_id
            )
            return

        send(chat_id, "یکی از تجهیزات یا دکمه اجرای عملیات را انتخاب کنید.", user_id=user_id)
        return

    if state and state.startswith("war_quantity:"):
        parts = state.split(":", 2)
        target_id = int(parts[1])
        item_name = parts[2]

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید.", user_id=user_id)
            return

        if save_war_item(chat_id, user_id, target_id, item_name, int(text)):
            set_state(user_id, f"war_select:{target_id}")
            show_war_equipment(chat_id, user_id, target_id)
        return

    # ---------------- ALLIANCE STATES ----------------

    if state == "alliance_create":
        create_alliance(chat_id, user_id, text)
        return

    if state == "alliance_join":
        join_alliance(chat_id, user_id, text)
        return

    # ---------------- TRADE STATES ----------------

    if state == "trade_target":
        target = find_country(text)

        if not target or target["user_id"] == user_id:
            send(chat_id, "کشور مقصد معتبر نیست.", user_id=user_id)
            return

        set_state(user_id, "trade_type:" + str(target["user_id"]))
        send(
            chat_id,
            f"نوع تجارت با {text} را انتخاب کنید:",
            [["💰 تجارت پول"], ["📦 تجارت منابع"]],
            user_id
        )
        return

    if state and state.startswith("trade_type:"):
        target_id = int(state.split(":", 1)[1])

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT country FROM players WHERE user_id=%s",
                    (target_id,)
                )
                target = cur.fetchone()

        if not target:
            clear_state(user_id)
            send(chat_id, "کشور مقصد پیدا نشد.", user_id=user_id)
            return

        if text == "💰 تجارت پول":
            set_state(user_id, f"trade_money:{target_id}")
            send(chat_id, "مبلغ پول را وارد کنید:", user_id=user_id)
            return

        if text == "📦 تجارت منابع":
            set_state(user_id, f"trade_resource:{target_id}")
            send(
                chat_id,
                inventory_text(user_id) + "\n\nنام منبع را دقیق وارد کنید:",
                user_id=user_id
            )
            return

        send(chat_id, "یکی از گزینه‌های تجارت را انتخاب کنید.", user_id=user_id)
        return

    if state and state.startswith("trade_money:"):
        target_id = int(state.split(":", 1)[1])

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "مبلغ معتبر وارد کنید.", user_id=user_id)
            return

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT country FROM players WHERE user_id=%s",
                    (target_id,)
                )
                target = cur.fetchone()

        if not target:
            clear_state(user_id)
            send(chat_id, "کشور مقصد پیدا نشد.", user_id=user_id)
            return

        create_trade(chat_id, user_id, target["country"], "money", "پول", int(text))
        return

    if state and state.startswith("trade_resource:"):
        target_id = int(state.split(":", 1)[1])

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT country FROM players WHERE user_id=%s",
                    (target_id,)
                )
                target = cur.fetchone()

        if not target:
            clear_state(user_id)
            send(chat_id, "کشور مقصد پیدا نشد.", user_id=user_id)
            return

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT amount FROM inventory
                    WHERE user_id=%s AND item=%s
                """, (user_id, text))
                resource = cur.fetchone()

        if not resource or resource["amount"] <= 0:
            send(chat_id, "این منبع در انبار شما نیست.", user_id=user_id)
            return

        set_state(user_id, f"trade_resource_amount:{target_id}:{text}")
        send(chat_id, f"چه تعداد از {text} را می‌خواهید پیشنهاد دهید؟", user_id=user_id)
        return

    if state and state.startswith("trade_resource_amount:"):
        parts = state.split(":", 2)
        target_id = int(parts[1])
        item_name = parts[2]

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید.", user_id=user_id)
            return

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT country FROM players WHERE user_id=%s",
                    (target_id,)
                )
                target = cur.fetchone()

        if not target:
            clear_state(user_id)
            send(chat_id, "کشور مقصد پیدا نشد.", user_id=user_id)
            return

        create_trade(
            chat_id, user_id, target["country"],
            "resource", item_name, int(text)
        )
        return

    # ========================================================
    # MAIN MENU ACTIONS
    # ========================================================

    if text == "👤 وضعیت کشور":
        send(chat_id, status_text(user_id), user_id=user_id)
        return

    if text == "🏭 کارخانه‌ها":
        building_menu(chat_id, "کارخانه", FACTORIES, user_id)
        return

    if text == "⛏ معادن":
        building_menu(chat_id, "معدن", MINES, user_id)
        return

    if text == "🌾 کشاورزی":
        building_menu(chat_id, "مزرعه", FARMS, user_id)
        return

    if text == "🛒 فروش منابع":
        send(
            chat_id,
            inventory_text(user_id),
            [["💰 فروش محصول"], ["📦 مشاهده انبار"]],
            user_id
        )
        return

    if text == "📦 مشاهده انبار":
        send(chat_id, inventory_text(user_id), user_id=user_id)
        return

    if text == "💰 فروش محصول":
        set_state(user_id, "sell_item")
        send(
            chat_id,
            inventory_text(user_id) + "\n\nنام محصول موردنظر را دقیق وارد کنید:",
            user_id=user_id
        )
        return

    if text == "🧰 خرید تجهیزات":
        equipment_menu(chat_id, user_id)
        return

    for category, items in EQUIPMENT:
        if text == category:
            equipment_category_menu(chat_id, category, user_id)
            return

        for name, cost, points in items:
            if text == f"{name} | {cost:,}":
                purchase_equipment(chat_id, user_id, name, cost, points)
                return

    for kind, items in (
        ("کارخانه", FACTORIES),
        ("معدن", MINES),
        ("مزرعه", FARMS)
    ):
        for entry in items:
            if text == f"{entry[0]} | {entry[2]:,}":
                buy_building(chat_id, user_id, kind, entry)
                return

    if text == "⚔️ جنگ":
        set_state(user_id, "war_target")
        country_choices(chat_id, player["country"], user_id)
        return

    if text == "🛡 ارتقای دفاع":
        upgrade_defense(chat_id, user_id)
        return

    if text == "🤝 اتحادها":
        alliance_menu(chat_id, user_id)
        return

    if text == "➕ ساخت اتحاد":
        set_state(user_id, "alliance_create")
        send(chat_id, "نام اتحاد جدید را بنویسید:", user_id=user_id)
        return

    if text == "🔎 پیوستن به اتحاد":
        set_state(user_id, "alliance_join")
        list_alliances(chat_id, user_id)
        send(chat_id, "نام اتحاد موردنظر را دقیق بنویسید:", user_id=user_id)
        return

    if text == "🚪 خروج از اتحاد":
        leave_alliance(chat_id, user_id)
        return

    if text == "📋 فهرست اتحادها":
        list_alliances(chat_id, user_id)
        return

    if text == "🔄 تجارت":
        start_trade(chat_id, user_id)
        return

    if text == "📢 اعلامیه":
        set_state(user_id, "announcement")
        send(chat_id, "متن اعلامیه خود را بنویسید:", user_id=user_id)
        return

    if text == "🏆 رتبه‌بندی":
        show_rank(chat_id, user_id)
        return

    if text == "📊 آمار کشور":
        send(
            chat_id,
            status_text(user_id) + "\n\n" + inventory_text(user_id),
            user_id=user_id
        )
        return

    if text == "📰 گزارش رویدادها":
        show_events(chat_id, user_id)
        return

    # ---------------- ADMIN MENU ----------------

    if text == "🛠 پنل مدیریت":
        if not is_admin(user_id):
            send(chat_id, "⛔ شما دسترسی مدیریت ندارید.", user_id=user_id)
            return
        admin_panel(chat_id, user_id)
        return

    if text == "💰 افزایش پول بازیکن":
        if not is_admin(user_id):
            send(chat_id, "⛔ دسترسی غیرمجاز.")
            return
        set_state(user_id, "admin_give_target")
        send(chat_id, "شناسه عددی بازیکنی که می‌خواهید به او پول بدهید را وارد کنید:", user_id=user_id)
        return

    if text == "💸 افزایش پول همه بازیکنان":
        if not is_admin(user_id):
            send(chat_id, "⛔ دسترسی غیرمجاز.")
            return
        set_state(user_id, "admin_all_amount")
        send(chat_id, "مقداری که باید به حساب هر بازیکن اضافه شود را وارد کنید:", user_id=user_id)
        return

    if text == "📊 آمار بازیکنان":
        admin_stats(chat_id, user_id)
        return

    send(
        chat_id,
        "این گزینه شناخته نشد. از دکمه‌های منو استفاده کنید.",
        user_id=user_id
    )


# ============================================================
# FLASK ROUTES
# ============================================================

@app.route("/", methods=["GET"])
def home():
    return "World Domination Bale bot is running.", 200


@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok"}, 200


@app.route("/webhook/<secret>", methods=["POST"])
def webhook(secret):
    if not SECRET or not hmac.compare_digest(secret, SECRET):
        abort(403)

    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message")

    if not message:
        return {"ok": True}

    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    text = (message.get("text") or "").strip()

    if not chat.get("id") or not sender.get("id") or not text:
        return {"ok": True}

    user_id = int(sender["id"])
    chat_id = int(chat["id"])

    try:
        ensure_player(
            user_id,
            chat_id,
            sender.get("username", "")
        )
        process_text(
            chat_id,
            user_id,
            text,
            sender.get("username", "")
        )

    except Exception:
        log.exception("Update processing failed")
        send(
            chat_id,
            "⚠️ خطایی رخ داد. لطفاً دوباره تلاش کنید.",
            user_id=user_id
        )

    return {"ok": True}


# ============================================================
# STARTUP
# ============================================================

try:
    if DATABASE_URL:
        init_db()
    else:
        log.error("DATABASE_URL is not configured.")

    if TOKEN and SECRET:
        register_webhook()
    else:
        log.warning("Bot token or webhook secret is missing.")

except Exception:
    log.exception("Startup initialization failed")


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "10000"))
)        
