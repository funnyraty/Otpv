import asyncio
import hashlib
import json
import os
import re
import sqlite3
import aiohttp
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from country_codes import detect_country

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", "0"))

SWITCHFY_URL = os.getenv(
    "SWITCHFY_URL",
    "https://augestel.com/Switchfy/client/sms-statistics",
).strip()
API_KEY = os.getenv("SWITCHFY_API_KEY", "").strip()
AUTH_HEADER = os.getenv("SWITCHFY_AUTH_HEADER", "Authorization").strip()
AUTH_PREFIX = os.getenv("SWITCHFY_AUTH_PREFIX", "Bearer ").strip()
COOKIE_HEADER = os.getenv("SWITCHFY_COOKIE", "").strip()
POLL_INTERVAL = max(3.0, float(os.getenv("POLL_INTERVAL", "6.0")))
DB_PATH = os.getenv("SWITCHFY_DB_PATH", "switchfy_dedup.db").strip()

if not BOT_TOKEN or not TARGET_CHAT_ID:
    raise RuntimeError("Set BOT_TOKEN dan TARGET_CHAT_ID dulu.")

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


def build_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SwitchfyPoller/1.0",
    }
    if API_KEY:
        headers[AUTH_HEADER] = f"{AUTH_PREFIX}{API_KEY}" if AUTH_PREFIX else API_KEY
    if COOKIE_HEADER:
        headers["Cookie"] = COOKIE_HEADER
    return headers


def parse_html_rows(html: str) -> list[dict]:
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        cells = [
            re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", td)).strip()
            for td in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)
        ]
        cells = [c for c in cells if c]
        if len(cells) >= 2:
            joined = " | ".join(cells)
            phone_m = re.search(r"\+?\d{7,15}", joined)
            rows.append(
                {
                    "phone": phone_m.group(0) if phone_m else "",
                    "sender": cells[0][:40],
                    "message": joined[:400],
                    "country_hint": cells[1][:40] if len(cells) > 1 else "",
                }
            )
    return rows


def extract_records(payload: object, raw_text: str) -> list[dict]:
    if isinstance(payload, dict):
        for key in ("data", "records", "statistics", "stats", "sms", "messages", "items", "rows"):
            val = payload.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
            if isinstance(val, dict):
                for sub in ("data", "items", "rows", "list"):
                    if isinstance(val.get(sub), list):
                        return [x for x in val[sub] if isinstance(x, dict)]
        return []
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    return parse_html_rows(raw_text)


def item_hash(rec: dict) -> str:
    raw = "|".join(
        str(rec.get(k, ""))
        for k in (
            "id", "uuid", "phone", "number", "msisdn", "country",
            "country_code", "sender", "otp", "code", "message",
            "text", "timestamp", "created_at",
        )
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def resolve_country_label(rec: dict, phone: str) -> str:
    info = detect_country(phone)
    if info["iso"] != "UNK":
        return f"{info['name']} ({info['iso']} {info['cc']})"

    hint = str(
        rec.get("country")
        or rec.get("country_name")
        or rec.get("country_code")
        or rec.get("country_hint")
        or ""
    ).strip()
    if hint:
        by_code = detect_country(hint)
        if by_code["iso"] != "UNK":
            return f"{by_code['name']} ({by_code['iso']} {by_code['cc']})"
        return hint
    return "Unknown"


async def poll_once(session: aiohttp.ClientSession, conn: sqlite3.Connection) -> None:
    async with session.get(SWITCHFY_URL, headers=build_headers(), timeout=20) as resp:
        resp.raise_for_status()
        raw_text = await resp.text()

    try:
        payload = json.loads(raw_text)
    except Exception:
        payload = None

    records = extract_records(payload, raw_text)
    new_records = []
    for rec in records:
        h = item_hash(rec)
        if conn.execute("SELECT 1 FROM seen_items WHERE hash_key = ?", (h,)).fetchone():
            continue
        conn.execute("INSERT OR IGNORE INTO seen_items (hash_key) VALUES (?)", (h,))
        new_records.append(rec)
    conn.commit()

    for rec in new_records[-20:]:
        phone = str(rec.get("phone") or rec.get("number") or rec.get("msisdn") or rec.get("did") or "")
        sender = str(rec.get("sender") or rec.get("service") or rec.get("range") or "Switchfy")
        body = str(rec.get("message") or rec.get("text") or rec.get("sms") or rec.get("content") or "").strip()
        otp = str(rec.get("otp") or rec.get("code") or extract_otp(body))
        country_label = resolve_country_label(rec, phone)

        msg = (
            f"<b>⚡ SWITCHFY · {country_label}</b>\n"
            f"<blockquote>"
            f"Sender: <code>{sender[:40]}</code>\n"
            f"Nomor: <code>{mask_phone(phone)}</code>\n"
            f"Kode: <code>{otp}</code>"
            f"</blockquote>\n"
            f"<code>{body[:300]}</code>"
        )
        await bot.send_message(TARGET_CHAT_ID, msg)


async def main() -> None:
    conn = init_db()
    async with aiohttp.ClientSession() as session:
        while True:
            try:
                await poll_once(session, conn)
            except Exception as e:
                print(f"[switchfy-poll-error] {type(e).__name__}: {e}", flush=True)
            await asyncio.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    asyncio.run(main())
