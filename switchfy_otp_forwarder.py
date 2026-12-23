import asyncio
import hashlib
import os
import re
import sqlite3
from datetime import datetime, timezone
import aiohttp
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from country_codes import detect_country

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", "0"))

SWITCHFY_URL = os.getenv(
    "SWITCHFY_URL",
    "https://augestel.com/api/v1/iprn/messages",
).strip()
API_KEY = os.getenv("SWITCHFY_API_KEY", "").strip()
SMS_TYPE = os.getenv("SWITCHFY_TYPE", "a2p").strip()  # a2p / p2p / kosongkan jika mau semua
PER_PAGE = os.getenv("SWITCHFY_PER_PAGE", "50").strip()
# Rate limit API: 5 req/menit -> aman di 13-15 detik
POLL_INTERVAL = max(13.0, float(os.getenv("POLL_INTERVAL", "15.0")))
DB_PATH = os.getenv("SWITCHFY_DB_PATH", "switchfy_dedup.db").strip()

if not BOT_TOKEN or not TARGET_CHAT_ID or not API_KEY:
    raise RuntimeError("Set BOT_TOKEN, TARGET_CHAT_ID, dan SWITCHFY_API_KEY dulu.")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def init_db() -> sqlite3.Connection:
    parent = os.path.dirname(DB_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_items (
            hash_key TEXT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


def mask_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) < 7:
        return raw or "-"
    return f"+{digits[:4]}SPDRMT{digits[-3:]}"


def extract_otp(text: str) -> str:
    m = re.search(r"\b(\d{4,8})\b", text or "")
    return m.group(1) if m else "-"


def item_hash(rec: dict) -> str:
    raw = "|".join(
        str(rec.get(k, ""))
        for k in ("source", "number", "message", "received_at", "type")
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def resolve_country_label(phone: str) -> str:
    info = detect_country(phone)
    if info["iso"] != "UNK":
        return f"{info['name']} ({info['iso']} {info['cc']})"
    return "Unknown"


async def poll_once(session: aiohttp.ClientSession, conn: sqlite3.Connection) -> float:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    params = {
        "start_date": today,
        "end_date": today,
        "per_page": PER_PAGE,
        "page": "1",
    }
    if SMS_TYPE:
        params["type"] = SMS_TYPE

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Accept": "application/json",
    }

    async with session.get(SWITCHFY_URL, headers=headers, params=params, timeout=20) as resp:
        data = await resp.json(content_type=None)

        if resp.status == 429 or (isinstance(data, dict) and data.get("error", {}).get("code") == "RATE_LIMIT_EXCEEDED"):
            retry_after = int(data.get("error", {}).get("retry_after", 45))
            print(f"[rate-limit] Nunggu {retry_after}s sesuai API...", flush=True)
            return float(retry_after + 2)

        resp.raise_for_status()

    if not isinstance(data, dict) or not data.get("success"):
        err = data.get("error", {}) if isinstance(data, dict) else data
        print(f"[switchfy-api-error] {err}", flush=True)
        return POLL_INTERVAL

    records = data.get("data", [])
    if not isinstance(records, list):
        return POLL_INTERVAL

    new_records = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        h = item_hash(rec)
        if conn.execute("SELECT 1 FROM seen_items WHERE hash_key = ?", (h,)).fetchone():
            continue
        conn.execute("INSERT OR IGNORE INTO seen_items (hash_key) VALUES (?)", (h,))
        new_records.append(rec)
    conn.commit()

    # Urutkan dari yang paling lama ke terbaru biar masuk ke Telegram berurutan
    for rec in reversed(new_records[:20]):
        phone = str(rec.get("number") or "")
        sender = str(rec.get("source") or "Switchfy")
        body = str(rec.get("message") or "").strip()
        otp = extract_otp(body)
        received_at = str(rec.get("received_at") or "-")
        country_label = resolve_country_label(phone)

        msg = (
            f"<b>⚡ SWITCHFY · {country_label}</b>\n"
            f"<blockquote>"
            f"Sender: <code>{sender[:40]}</code>\n"
            f"Nomor: <code>{mask_phone(phone)}</code>\n"
            f"Kode: <code>{otp}</code>"
            f"</blockquote>\n"
            f"<code>{body[:300]}</code>\n"
            f"<i>{received_at}</i>"
        )
        await bot.send_message(TARGET_CHAT_ID, msg)

    return POLL_INTERVAL


async def main() -> None:
    conn = init_db()
    async with aiohttp.ClientSession() as session:
        while True:
            wait_sec = POLL_INTERVAL
            try:
                wait_sec = await poll_once(session, conn)
            except Exception as e:
                print(f"[switchfy-poll-error] {type(e).__name__}: {e}", flush=True)
            await asyncio.sleep(wait_sec)


if __name__ == "__main__":
    asyncio.run(main())
