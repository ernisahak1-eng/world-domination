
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

ADMIN_IDS = {
    x.strip()
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip()
}

API = f"https://tapi.bale.ai/bot{TOKEN}/"
app = Flask(__name__)

COUNTRIES = [
    "ایران", "ترکیه", "عراق", "افغانستان", "پاکستان",
    "هند", "چین", "ژاپن", "کره جنوبی", "روسیه",
    "اوکراین", "آلمان", "فرانسه", "بریتانیا", "ایتالیا",
    "اسپانیا", "مصر", "عربستان", "برزیل", "کانادا"
]

# تجهیزات کاملاً امتیازی و خیالی بازی
EQUIPMENT = [
    ("نیروهای زمینی", [
        ("واحد زمینی سبک", 4000, 8),
        ("واحد زمینی پیشرفته", 8000, 16),
        ("واحد پشتیبانی", 9000, 20)
    ]),
    ("نیروهای هوایی", [
        ("واحد هوایی گشتی", 15000, 25),
        ("واحد هوایی پیشرفته", 22000, 35),
        ("واحد ترابری", 18000, 22)
    ]),
    ("سامانه‌های دفاعی", [
        ("سامانه دفاعی سطح ۱", 12000, 12),
        ("سامانه دفاعی سطح ۲", 25000, 24),
        ("سامانه دفاعی سطح ۳", 40000, 38),
        ("سامانه دفاعی سطح ۴", 55000, 50)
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
    ["🧰 خرید تجهیزات", "⚔️ رقابت امتیازی"],
    ["🛡 ارتقای دفاع", "🤝 اتحادها"],
    ["🔄 تجارت", "📢 اعلامیه"],
    ["🏆 رتبه‌بندی", "📰 گزارش رویدادها"]
]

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

            # Additive migrations: existing player data is preserved.
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS username TEXT
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS country TEXT
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS money BIGINT NOT NULL DEFAULT 100000
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS attack BIGINT NOT NULL DEFAULT 0
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS defense BIGINT NOT NULL DEFAULT 0
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS alliance TEXT
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS state TEXT
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW()
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS last_tick TIMESTAMPTZ DEFAULT NOW()
            """)
            cur.execute("""
                ALTER TABLE players
                ADD COLUMN IF NOT EXISTS damage INTEGER NOT NULL DEFAULT 0
            """)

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


def keyboard(rows=None):
    rows = rows if rows is not None else MAIN_MENU
    rows = rows + [
        ["⬅️ برگشت به صفحه قبل", "🏠 منوی اصلی"]
    ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "is_persistent": True
    }


def send(chat_id, text, rows=None):
    return bale("sendMessage", {
        "chat_id": int(chat_id),
        "text": str(text),
        "reply_markup": keyboard(rows),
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


def country_page(chat_id, page=0):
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
        rows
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

            hours = max(
                0,
                min(int(row["hours"] or 0), 24 * 30)
            )

            if hours < 1:
                return

            cur.execute("""
                SELECT product, SUM(rate * quantity) AS amount
                FROM buildings
                WHERE user_id=%s
                GROUP BY product
            """, (user_id,))

            for item in cur.fetchall():
                amount = int(item["amount"] * hours)

                if amount <= 0:
                    continue

                cur.execute("""
                    INSERT INTO inventory(user_id, item, amount)
                    VALUES(%s, %s, %s)
                    ON CONFLICT(user_id, item)
                    DO UPDATE SET
                        amount = inventory.amount + EXCLUDED.amount
                """, (user_id, item["product"], amount))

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
                send(chat_id, f"❌ پول کافی نیست.\nقیمت: {cost:,}")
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

    event(f"یک ساختمان جدید در کشور {get_player(user_id)['country']} ساخته شد.")
    send(
        chat_id,
        f"✅ {name} خریداری شد.\n"
        f"محصول: {product}\n"
        f"تولید: {rate} واحد در ساعت"
    )


def building_menu(chat_id, kind, items):
    rows = [
        [f"{entry[0]} | {entry[2]:,}"]
        for entry in items
    ]
    send(chat_id, f"برای خرید {kind} یکی از گزینه‌ها را انتخاب کنید:", rows)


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
                send(chat_id, "❌ موجودی کافی نیست.")
                return False

            cur.execute("""
                UPDATE inventory
                SET amount=amount-%s
                WHERE user_id=%s AND item=%s
            """, (amount, user_id, item_name))

            cur.execute("""
                UPDATE players
                SET money=money+%s, state=NULL
                WHERE user_id=%s
            """, (amount * price, user_id))

    send(
        chat_id,
        f"✅ فروش انجام شد.\n"
        f"محصول: {item_name}\n"
        f"تعداد: {amount:,}\n"
        f"دریافتی: {amount * price:,}"
    )
    return True


# ============================================================
# EQUIPMENT AND DEFENSE
# ============================================================

def equipment_menu(chat_id):
    send(
        chat_id,
        "🧰 دسته تجهیزات را انتخاب کنید:",
        [[category] for category, items in EQUIPMENT]
    )


def equipment_category_menu(chat_id, category):
    for cat, items in EQUIPMENT:
        if cat == category:
            rows = [
                [f"{name} | {cost:,}"]
                for name, cost, points in items
            ]
            send(chat_id, f"🧰 {category}:", rows)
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
                send(chat_id, "❌ پول کشور کافی نیست.")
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
        f"امتیاز افزوده‌شده: {points}"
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
                send(chat_id, f"❌ پول کافی نیست. هزینه ارتقا: {cost:,}")
                return

            cur.execute("""
                UPDATE players
                SET money=money-%s, defense=defense+%s
                WHERE user_id=%s
            """, (cost, points, user_id))

    event(f"کشور {get_player(user_id)['country']} دفاع خود را ارتقا داد.")
    send(
        chat_id,
        f"🛡 دفاع کشور ارتقا یافت.\n"
        f"امتیاز دفاعی افزوده‌شده: {points}\n"
        f"هزینه: {cost:,}"
    )


# ============================================================
# RANKING AND EVENTS
# ============================================================

def show_rank(chat_id):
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
        send(chat_id, "هنوز رتبه‌بندی‌ای وجود ندارد.")
        return

    result = ["🏆 رتبه‌بندی کشورها"]

    for i, row in enumerate(rows, 1):
        score = row["attack"] + row["defense"]
        result.append(
            f"{i}. {row['country']} | "
            f"پول: {row['money']:,} | امتیاز: {score:,}"
        )

    send(chat_id, "\n".join(result))


def show_events(chat_id):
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
        send(chat_id, "📰 هنوز رویدادی ثبت نشده است.")
        return

    lines = ["📰 آخرین رویدادها"]

    for row in rows:
        created = row["created_at"]
        lines.append(
            f"• {row['message']} ({created.strftime('%Y-%m-%d %H:%M')})"
        )

    send(chat_id, "\n".join(lines))


# ============================================================
# ALLIANCES
# ============================================================

def alliance_menu(chat_id):
    send(
        chat_id,
        "🤝 بخش اتحادها:",
        [
            ["➕ ساخت اتحاد", "🔎 پیوستن به اتحاد"],
            ["🚪 خروج از اتحاد", "📋 فهرست اتحادها"]
        ]
    )


def create_alliance(chat_id, user_id, name):
    name = name.strip()[:40]

    if len(name) < 2:
        send(chat_id, "نام اتحاد باید حداقل دو حرف داشته باشد.")
        return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT alliance FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if player["alliance"]:
                send(chat_id, "شما از قبل عضو یک اتحاد هستید.")
                return

            cur.execute("""
                INSERT INTO alliances(name, leader_id)
                VALUES(%s, %s)
                ON CONFLICT(name) DO NOTHING
            """, (name, user_id))

            if cur.rowcount == 0:
                send(chat_id, "❌ این نام اتحاد قبلاً ثبت شده است.")
                return

            cur.execute("""
                UPDATE players SET alliance=%s, state=NULL
                WHERE user_id=%s
            """, (name, user_id))

    event(f"اتحاد جدیدی به نام {name} ساخته شد.")
    send(chat_id, f"✅ اتحاد «{name}» ساخته شد.")


def join_alliance(chat_id, user_id, name):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT alliance FROM players
                WHERE user_id=%s FOR UPDATE
            """, (user_id,))
            player = cur.fetchone()

            if player["alliance"]:
                send(chat_id, "شما عضو یک اتحاد هستید. ابتدا خارج شوید.")
                return

            cur.execute(
                "SELECT name FROM alliances WHERE name=%s",
                (name.strip(),)
            )
            alliance = cur.fetchone()

            if not alliance:
                send(chat_id, "❌ چنین اتحادی پیدا نشد.")
                return

            cur.execute("""
                UPDATE players SET alliance=%s, state=NULL
                WHERE user_id=%s
            """, (name.strip(), user_id))

    event(f"یک کشور به اتحاد {name} پیوست.")
    send(chat_id, f"✅ به اتحاد «{name}» پیوستید.")


def leave_alliance(chat_id, user_id):
    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE players SET alliance=NULL
                WHERE user_id=%s
            """, (user_id,))

    send(chat_id, "از اتحاد خارج شدید.")


def list_alliances(chat_id):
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
        ("\n".join(names) if names else "هنوز اتحادی ساخته نشده است.")
    )


# ============================================================
# COUNTRY LOOKUP AND COMPETITION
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


def country_choices(chat_id, exclude_country=None):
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
        send(chat_id, "هنوز کشور دیگری برای انتخاب وجود ندارد.")
        return

    rows = [[country] for country in countries]
    send(chat_id, "کشور موردنظر را انتخاب کنید:", rows)


def run_competition(chat_id, user_id, target_country):
    opponent = find_country(target_country)
    own = get_player(user_id)

    if not opponent or opponent["user_id"] == user_id:
        send(chat_id, "❌ کشور معتبر نیست.")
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
                send(chat_id, "اطلاعات یکی از کشورها پیدا نشد.")
                return

            attack_score = attacker["attack"] + random.randint(0, 20)
            defense_score = defender["defense"] + random.randint(0, 20)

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
                        SET money=money+%s
                        WHERE user_id=%s
                    """, (reward, user_id))

                    cur.execute("""
                        UPDATE players SET damage=0
                        WHERE user_id=%s
                    """, (opponent["user_id"],))

                    result += (
                        f"\n🎁 پاداش تکمیل رقابت: {reward:,} پول بازی"
                    )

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
                damage if attack_score > defense_score else 0
            ))

    event(
        f"رقابت امتیازی میان {own['country']} و {target_country} انجام شد."
    )

    send(chat_id, result)

    notify_channel(
        f"🏆 رقابت امتیازی\n"
        f"{own['country']} در برابر {target_country}\n"
        f"{result}"
    )


# ============================================================
# TRADE SYSTEM
# ============================================================

def start_trade(chat_id, user_id):
    set_state(user_id, "trade_target")
    country_choices(chat_id, get_player(user_id)["country"])


def create_trade(chat_id, user_id, target_country, trade_type, item, amount):
    receiver = find_country(target_country)
    sender = get_player(user_id)

    if not receiver or receiver["user_id"] == user_id:
        send(chat_id, "❌ کشور مقصد معتبر نیست.")
        return

    if amount < 1:
        send(chat_id, "مقدار باید بیشتر از صفر باشد.")
        return

    if trade_type == "money":
        if sender["money"] < amount:
            send(chat_id, "❌ پول کافی ندارید.")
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
            send(chat_id, "❌ موجودی این منبع کافی نیست.")
            return

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO trade_requests
                (sender_id, receiver_id, trade_type, status, item, amount)
                VALUES(%s, %s, %s, 'pending', %s, %s)
                RETURNING id
            """, (
                user_id,
                receiver["user_id"],
                trade_type,
                item,
                amount
            ))
            trade_id = cur.fetchone()["id"]

            cur.execute("""
                UPDATE players SET state=NULL
                WHERE user_id=%s
            """, (user_id,))

    sender_country = sender["country"]

    send(
        chat_id,
        f"✅ درخواست تجارت شماره {trade_id} برای {target_country} ارسال شد."
    )

    if trade_type == "money":
        description = f"{amount:,} پول بازی"
    else:
        description = f"{amount:,} واحد {item}"

    send(
        receiver["chat_id"],
        f"📩 درخواست تجارت جدید\n"
        f"کشور فرستنده: {sender_country}\n"
        f"پیشنهاد: {description}\n"
        f"شماره درخواست: {trade_id}",
        [
            [f"✅ تأیید تجارت {trade_id}"],
            [f"❌ رد تجارت {trade_id}"]
        ]
    )


def handle_trade_response(chat_id, user_id, text):
    match = re.fullmatch(r"(?:✅ تأیید تجارت|❌ رد تجارت) (\d+)", text)

    if not match:
        return False

    trade_id = int(match.group(1))
    accepted = text.startswith("✅")

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM trade_requests
                WHERE id=%s AND receiver_id=%s AND status='pending'
                FOR UPDATE
            """, (trade_id, user_id))
            trade = cur.fetchone()

            if not trade:
                send(chat_id, "❌ این درخواست وجود ندارد یا قبلاً بررسی شده است.")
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
                send(chat_id, "اطلاعات یکی از کشورها پیدا نشد.")
                return True

            if not accepted:
                cur.execute("""
                    UPDATE trade_requests SET status='rejected'
                    WHERE id=%s
                """, (trade_id,))
                sender_chat = sender["chat_id"]

            else:
                if trade["trade_type"] == "money":
                    if sender["money"] < trade["amount"]:
                        cur.execute("""
                            UPDATE trade_requests SET status='cancelled'
                            WHERE id=%s
                        """, (trade_id,))
                        send(chat_id, "❌ پول فرستنده دیگر کافی نیست.")
                        return True

                    cur.execute("""
                        UPDATE players SET money=money-%s
                        WHERE user_id=%s
                    """, (trade["amount"], sender["user_id"]))

                    cur.execute("""
                        UPDATE players SET money=money+%s
                        WHERE user_id=%s
                    """, (trade["amount"], receiver["user_id"]))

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
                        send(chat_id, "❌ موجودی منبع فرستنده کافی نیست.")
                        return True

                    cur.execute("""
                        UPDATE inventory SET amount=amount-%s
                        WHERE user_id=%s AND item=%s
                    """, (
                        trade["amount"],
                        sender["user_id"],
                        trade["item"]
                    ))

                    cur.execute("""
                        INSERT INTO inventory(user_id, item, amount)
                        VALUES(%s, %s, %s)
                        ON CONFLICT(user_id, item)
                        DO UPDATE SET
                            amount=inventory.amount+EXCLUDED.amount
                    """, (
                        receiver["user_id"],
                        trade["item"],
                        trade["amount"]
                    ))

                cur.execute("""
                    UPDATE trade_requests SET status='accepted'
                    WHERE id=%s
                """, (trade_id,))

                sender_chat = sender["chat_id"]

    if accepted:
        send(chat_id, f"✅ تجارت شماره {trade_id} تأیید شد.")
        send(sender_chat, f"✅ درخواست تجارت شماره {trade_id} تأیید شد.")
        event(f"تجارت میان {sender['country']} و {receiver['country']} انجام شد.")
        notify_channel(
            f"🔄 تجارت انجام شد:\n"
            f"{sender['country']} و {receiver['country']}"
        )
    else:
        send(chat_id, f"درخواست تجارت شماره {trade_id} رد شد.")
        send(sender_chat, f"❌ درخواست تجارت شماره {trade_id} رد شد.")

    return True


# ============================================================
# MESSAGE PROCESSING
# ============================================================

def process_text(chat_id, user_id, text, username=""):
    player = get_player(user_id)

    if not player:
        send(chat_id, "برای شروع /start را بزنید.")
        return

    if not player["country"]:
        if text == "/start":
            country_page(chat_id)
            return

        if text == "کشورهای بعدی ➡️":
            country_page(chat_id, 1)
            return

        if text == "⬅️ کشورهای قبلی":
            country_page(chat_id, 0)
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
                    f"✅ کشور {text} برای شما ثبت شد.\n\n"
                    f"{status_text(user_id)}"
                )
            else:
                send(chat_id, "❌ این کشور قبلاً انتخاب شده است.")
                country_page(chat_id)

            return

        send(chat_id, "برای شروع /start را بزنید.")
        return

    accrue(user_id)
    player = get_player(user_id)
    state = player["state"]

    # Trade response buttons
    if handle_trade_response(chat_id, user_id, text):
        return

    # Cancel and navigation
    if text in (
        "/start",
        "🏠 منوی اصلی",
        "⬅️ برگشت به صفحه قبل"
    ):
        clear_state(user_id)
        send(chat_id, status_text(user_id))
        return

    if text == "لغو":
        clear_state(user_id)
        send(chat_id, "عملیات لغو شد.")
        return

    # State: announcement
    if state == "announcement":
        if len(text.strip()) < 2:
            send(chat_id, "متن اعلامیه خیلی کوتاه است.")
            return

        message = (
            f"📢 اعلامیه کشور {player['country']}\n\n"
            f"{text.strip()}"
        )

        if notify_channel(message):
            event(f"اعلامیه کشور {player['country']} منتشر شد.")
            send(chat_id, "✅ اعلامیه در کانال منتشر شد.")
        else:
            send(
                chat_id,
                "❌ ارسال نشد. شناسه کانال و دسترسی ربات را بررسی کنید."
            )

        clear_state(user_id)
        return

    # State: sell resource
    if state == "sell_item":
        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT amount FROM inventory
                    WHERE user_id=%s AND item=%s
                """, (user_id, text))
                item = cur.fetchone()

        if not item or item["amount"] <= 0:
            send(chat_id, "این محصول در انبار شما نیست.")
            return

        set_state(user_id, "sell_amount:" + text)
        send(chat_id, f"چه تعداد از «{text}» را می‌فروشید؟")
        return

    if state and state.startswith("sell_amount:"):
        item_name = state.split(":", 1)[1]

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید.")
            return

        sell_resource(chat_id, user_id, item_name, int(text))
        return

    # State: competition
    if state == "contest_target":
        run_competition(chat_id, user_id, text)
        return

    # State: alliance
    if state == "alliance_create":
        create_alliance(chat_id, user_id, text)
        return

    if state == "alliance_join":
        join_alliance(chat_id, user_id, text)
        return

    # States: trade
    if state == "trade_target":
        target = find_country(text)

        if not target or target["user_id"] == user_id:
            send(chat_id, "کشور مقصد معتبر نیست.")
            return

        set_state(user_id, "trade_type:" + str(target["user_id"]))
        send(
            chat_id,
            f"نوع تجارت با {text} را انتخاب کنید:",
            [["💰 تجارت پول"], ["📦 تجارت منابع"]]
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
            send(chat_id, "کشور مقصد پیدا نشد.")
            return

        if text == "💰 تجارت پول":
            set_state(user_id, f"trade_money:{target_id}")
            send(chat_id, "مبلغ پول را وارد کنید:")
            return

        if text == "📦 تجارت منابع":
            set_state(user_id, f"trade_resource:{target_id}")
            send(chat_id, inventory_text(user_id) + "\n\nنام منبع را دقیق وارد کنید:")
            return

        send(chat_id, "یکی از گزینه‌های تجارت را انتخاب کنید.")
        return

    if state and state.startswith("trade_money:"):
        target_id = int(state.split(":", 1)[1])

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "مبلغ معتبر وارد کنید.")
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
            send(chat_id, "کشور مقصد پیدا نشد.")
            return

        create_trade(
            chat_id,
            user_id,
            target["country"],
            "money",
            "پول",
            int(text)
        )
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
            send(chat_id, "کشور مقصد پیدا نشد.")
            return

        with db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT amount FROM inventory
                    WHERE user_id=%s AND item=%s
                """, (user_id, text))
                resource = cur.fetchone()

        if not resource or resource["amount"] <= 0:
            send(chat_id, "این منبع در انبار شما نیست.")
            return

        set_state(user_id, f"trade_resource_amount:{target_id}:{text}")
        send(chat_id, f"چه تعداد از {text} را می‌خواهید پیشنهاد دهید؟")
        return

    if state and state.startswith("trade_resource_amount:"):
        parts = state.split(":", 2)
        target_id = int(parts[1])
        item_name = parts[2]

        if not text.isdigit() or int(text) < 1:
            send(chat_id, "تعداد معتبر وارد کنید.")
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
            send(chat_id, "کشور مقصد پیدا نشد.")
            return

        create_trade(
            chat_id,
            user_id,
            target["country"],
            "resource",
            item_name,
            int(text)
        )
        return

    # Main menu
    if text == "👤 وضعیت کشور":
        send(chat_id, status_text(user_id))
        return

    if text == "🏭 کارخانه‌ها":
        building_menu(chat_id, "کارخانه", FACTORIES)
        return

    if text == "⛏ معادن":
        building_menu(chat_id, "معدن", MINES)
        return

    if text == "🌾 کشاورزی":
        building_menu(chat_id, "مزرعه", FARMS)
        return

    if text == "🛒 فروش منابع":
        send(
            chat_id,
            inventory_text(user_id),
            [["💰 فروش محصول"], ["📦 مشاهده انبار"]]
        )
        return

    if text == "📦 مشاهده انبار":
        send(chat_id, inventory_text(user_id))
        return

    if text == "💰 فروش محصول":
        set_state(user_id, "sell_item")
        send(
            chat_id,
            inventory_text(user_id) +
            "\n\nنام محصول موردنظر را دقیق وارد کنید:"
        )
        return

    if text == "🧰 خرید تجهیزات":
        equipment_menu(chat_id)
        return

    for category, items in EQUIPMENT:
        if text == category:
            equipment_category_menu(chat_id, category)
            return

        for name, cost, points in items:
            if text == f"{name} | {cost:,}":
                purchase_equipment(
                    chat_id,
                    user_id,
                    name,
                    cost,
                    points
                )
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

    if text == "⚔️ رقابت امتیازی":
        set_state(user_id, "contest_target")
        country_choices(chat_id, player["country"])
        return

    if text == "🛡 ارتقای دفاع":
        upgrade_defense(chat_id, user_id)
        return

    if text == "🤝 اتحادها":
        alliance_menu(chat_id)
        return

    if text == "➕ ساخت اتحاد":
        set_state(user_id, "alliance_create")
        send(chat_id, "نام اتحاد جدید را بنویسید:")
        return

    if text == "🔎 پیوستن به اتحاد":
        set_state(user_id, "alliance_join")
        list_alliances(chat_id)
        send(chat_id, "نام اتحاد موردنظر را دقیق بنویسید:")
        return

    if text == "🚪 خروج از اتحاد":
        leave_alliance(chat_id, user_id)
        return

    if text == "📋 فهرست اتحادها":
        list_alliances(chat_id)
        return

    if text == "🔄 تجارت":
        start_trade(chat_id, user_id)
        return

    if text == "📢 اعلامیه":
        set_state(user_id, "announcement")
        send(chat_id, "متن اعلامیه خود را بنویسید:")
        return

    if text == "🏆 رتبه‌بندی":
        show_rank(chat_id)
        return

    if text == "📊 آمار کشور":
        send(
            chat_id,
            status_text(user_id) + "\n\n" + inventory_text(user_id)
        )
        return

    if text == "📰 گزارش رویدادها":
        show_events(chat_id)
        return

    send(chat_id, "این گزینه شناخته نشد. از دکمه‌های منو استفاده کنید.")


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
            "⚠️ خطایی رخ داد. لطفاً دوباره تلاش کنید."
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
