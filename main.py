from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
import os
import re
import threading
import time
from flask import Flask, jsonify
import requests
from requests.adapters import HTTPAdapter

app = Flask(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
TARGET_GROUPS_RAW = os.getenv("TARGET_GROUPS", os.getenv("TARGET_CHAT_ID", "")).strip()
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "").strip()

SWITCHFY_API_KEY = os.getenv("SWITCHFY_API_KEY", "").strip()
SWITCHFY_API_BASE = (
    os.getenv("SWITCHFY_API_BASE", "https://augestel.com/api/v1/iprn")
    .rstrip("/")
    .removesuffix("/messages")
)

API2_KEY = os.getenv("API2_KEY", os.getenv("SECOND_API_KEY", "")).strip()
API2_BASE = (
    os.getenv("API2_BASE", os.getenv("SECOND_API_BASE", ""))
    .rstrip("/")
    .removesuffix("/messages")
)

API3_KEY = os.getenv("API3_KEY", os.getenv("THIRD_API_KEY", "")).strip()
API3_BASE = (
    os.getenv("API3_BASE", os.getenv("THIRD_API_BASE", ""))
    .rstrip("/")
    .removesuffix("/messages")
)

OTP_GROUP_URL = os.getenv("OTP_GROUP_URL", "https://t.me/+js1I9WYaFAQ1YjQ9").strip()
ALL_FILES_URL = os.getenv("ALL_FILES_URL", "https://t.me/matchaappp").strip()
STOCK_NOTIFY_CHATS_RAW = os.getenv("STOCK_NOTIFY_CHATS", TARGET_GROUPS_RAW).strip()

REQUIRED_GROUP_ID_RAW = os.getenv("REQUIRED_GROUP_ID", "").strip()
REQUIRED_CHANNEL_ID_RAW = os.getenv("REQUIRED_CHANNEL_ID", "").strip()
REQUIRED_GROUP_URL = os.getenv("REQUIRED_GROUP_URL", OTP_GROUP_URL).strip()
REQUIRED_CHANNEL_URL = os.getenv("REQUIRED_CHANNEL_URL", ALL_FILES_URL).strip()

CATALOG_FILE = os.getenv("CATALOG_FILE", "catalog_data.json").strip()
POLL_INTERVAL = max(10.0, float(os.getenv("POLL_INTERVAL", "15.0")))
API2_INTERVAL = max(12.0, float(os.getenv("API2_INTERVAL", str(POLL_INTERVAL))))
API3_INTERVAL = max(12.0, float(os.getenv("API3_INTERVAL", str(max(POLL_INTERVAL, API2_INTERVAL)))))
NUMBERS_SHOWN = max(3, min(10, int(os.getenv("NUMBERS_SHOWN", "6"))))
OTP_BURN_AFTER = max(0, int(os.getenv("OTP_BURN_AFTER", "0")))
JOIN_CACHE_TTL = 10.0
PORT = int(os.getenv("PORT", "8080"))

WIB = timezone(timedelta(hours=7))

COUNTRY_INFO = {
    # Amerika & Karibia (khusus di atas "1")
    "1876": ("🇯🇲", "Jamaica", "JM"),
    "1868": ("🇹🇹", "Trinidad & Tobago", "TT"),
    "1246": ("🇧🇧", "Barbados", "BB"),
    "1242": ("🇧🇸", "Bahamas", "BS"),
    "1787": ("🇵🇷", "Puerto Rico", "PR"),
    "1939": ("🇵🇷", "Puerto Rico", "PR"),
    "1809": ("🇩🇴", "Dominican Republic", "DO"),
    "1829": ("🇩🇴", "Dominican Republic", "DO"),
    "1849": ("🇩🇴", "Dominican Republic", "DO"),
    # Afrika
    "211": ("🇸🇸", "South Sudan", "SS"),
    "212": ("🇲🇦", "Morocco", "MA"),
    "213": ("🇩🇿", "Algeria", "DZ"),
    "216": ("🇹🇳", "Tunisia", "TN"),
    "218": ("🇱🇾", "Libya", "LY"),
    "220": ("🇬🇲", "Gambia", "GM"),
    "221": ("🇸🇳", "Senegal", "SN"),
    "222": ("🇲🇷", "Mauritania", "MR"),
    "223": ("🇲🇱", "Mali", "ML"),
    "224": ("🇬🇳", "Guinea", "GN"),
    "225": ("🇨🇮", "Cote d'Ivoire", "CI"),
    "226": ("🇧🇫", "Burkina Faso", "BF"),
    "227": ("🇳🇪", "Niger", "NE"),
    "228": ("🇹🇬", "Togo", "TG"),
    "229": ("🇧🇯", "Benin", "BJ"),
    "230": ("🇲🇺", "Mauritius", "MU"),
    "231": ("🇱🇷", "Liberia", "LR"),
    "232": ("🇸🇱", "Sierra Leone", "SL"),
    "233": ("🇬🇭", "Ghana", "GH"),
    "234": ("🇳🇬", "Nigeria", "NG"),
    "235": ("🇹🇩", "Chad", "TD"),
    "236": ("🇨🇫", "Central African Rep.", "CF"),
    "237": ("🇨🇲", "Cameroon", "CM"),
    "238": ("🇨🇻", "Cape Verde", "CV"),
    "239": ("🇸🇹", "Sao Tome & Principe", "ST"),
    "240": ("🇬🇶", "Equatorial Guinea", "GQ"),
    "241": ("🇬🇦", "Gabon", "GA"),
    "242": ("🇨🇬", "Congo", "CG"),
    "243": ("🇨🇩", "DR Congo", "CD"),
    "244": ("🇦🇴", "Angola", "AO"),
    "245": ("🇬🇼", "Guinea-Bissau", "GW"),
    "248": ("🇸🇨", "Seychelles", "SC"),
    "249": ("🇸🇩", "Sudan", "SD"),
    "250": ("🇷🇼", "Rwanda", "RW"),
    "251": ("🇪🇹", "Ethiopia", "ET"),
    "252": ("🇸🇴", "Somalia", "SO"),
    "253": ("🇩🇯", "Djibouti", "DJ"),
    "254": ("🇰🇪", "Kenya", "KE"),
    "255": ("🇹🇿", "Tanzania", "TZ"),
    "256": ("🇺🇬", "Uganda", "UG"),
    "257": ("🇧🇮", "Burundi", "BI"),
    "258": ("🇲🇿", "Mozambique", "MZ"),
    "260": ("🇿🇲", "Zambia", "ZM"),
    "261": ("🇲🇬", "Madagascar", "MG"),
    "262": ("🇷🇪", "Reunion", "RE"),
    "263": ("🇿🇼", "Zimbabwe", "ZW"),
    "264": ("🇳🇦", "Namibia", "NA"),
    "265": ("🇲🇼", "Malawi", "MW"),
    "266": ("🇱🇸", "Lesotho", "LS"),
    "267": ("🇧🇼", "Botswana", "BW"),
    "268": ("🇸🇿", "Eswatini", "SZ"),
    "269": ("🇰🇲", "Comoros", "KM"),
    "290": ("🇸🇭", "Saint Helena", "SH"),
    "291": ("🇪🇷", "Eritrea", "ER"),
    # Eropa
    "350": ("🇬🇮", "Gibraltar", "GI"),
    "351": ("🇵🇹", "Portugal", "PT"),
    "352": ("🇱🇺", "Luxembourg", "LU"),
    "353": ("🇮🇪", "Ireland", "IE"),
    "354": ("🇮🇸", "Iceland", "IS"),
    "355": ("🇦🇱", "Albania", "AL"),
    "356": ("🇲🇹", "Malta", "MT"),
    "357": ("🇨🇾", "Cyprus", "CY"),
    "358": ("🇫🇮", "Finland", "FI"),
    "359": ("🇧🇬", "Bulgaria", "BG"),
    "370": ("🇱🇹", "Lithuania", "LT"),
    "371": ("🇱🇻", "Latvia", "LV"),
    "372": ("🇪🇪", "Estonia", "EE"),
    "373": ("🇲🇩", "Moldova", "MD"),
    "374": ("🇦🇲", "Armenia", "AM"),
    "375": ("🇧🇾", "Belarus", "BY"),
    "376": ("🇦🇩", "Andorra", "AD"),
    "377": ("🇲🇨", "Monaco", "MC"),
    "378": ("🇸🇲", "San Marino", "SM"),
    "380": ("🇺🇦", "Ukraine", "UA"),
    "381": ("🇷🇸", "Serbia", "RS"),
    "382": ("🇲🇪", "Montenegro", "ME"),
    "383": ("🇽🇰", "Kosovo", "XK"),
    "385": ("🇭🇷", "Croatia", "HR"),
    "386": ("🇸🇮", "Slovenia", "SI"),
    "387": ("🇧🇦", "Bosnia & Herz.", "BA"),
    "389": ("🇲🇰", "North Macedonia", "MK"),
    "420": ("🇨🇿", "Czechia", "CZ"),
    "421": ("🇸🇰", "Slovakia", "SK"),
    "423": ("🇱🇮", "Liechtenstein", "LI"),
    # Amerika Latin & Karibia
    "500": ("🇫🇰", "Falkland Islands", "FK"),
    "501": ("🇧🇿", "Belize", "BZ"),
    "502": ("🇬🇹", "Guatemala", "GT"),
    "503": ("🇸🇻", "El Salvador", "SV"),
    "504": ("🇭🇳", "Honduras", "HN"),
    "505": ("🇳🇮", "Nicaragua", "NI"),
    "506": ("🇨🇷", "Costa Rica", "CR"),
    "507": ("🇵🇦", "Panama", "PA"),
    "509": ("🇭🇹", "Haiti", "HT"),
    "590": ("🇬🇵", "Guadeloupe", "GP"),
    "591": ("🇧🇴", "Bolivia", "BO"),
    "592": ("🇬🇾", "Guyana", "GY"),
    "593": ("🇪🇨", "Ecuador", "EC"),
    "594": ("🇬🇫", "French Guiana", "GF"),
    "595": ("🇵🇾", "Paraguay", "PY"),
    "596": ("🇲🇶", "Martinique", "MQ"),
    "597": ("🇸🇷", "Suriname", "SR"),
    "598": ("🇺🇾", "Uruguay", "UY"),
    "599": ("🇨🇼", "Curacao", "CW"),
    # Asia Pasifik & Timur Tengah
    "670": ("🇹🇱", "Timor-Leste", "TL"),
    "673": ("🇧🇳", "Brunei", "BN"),
    "674": ("🇳🇷", "Nauru", "NR"),
    "675": ("🇵🇬", "Papua New Guinea", "PG"),
    "676": ("🇹🇴", "Tonga", "TO"),
    "677": ("🇸🇧", "Solomon Islands", "SB"),
    "678": ("🇻🇺", "Vanuatu", "VU"),
    "679": ("🇫🇯", "Fiji", "FJ"),
    "680": ("🇵🇼", "Palau", "PW"),
    "682": ("🇨🇰", "Cook Islands", "CK"),
    "685": ("🇼🇸", "Samoa", "WS"),
    "687": ("🇳🇨", "New Caledonia", "NC"),
    "689": ("🇵🇫", "French Polynesia", "PF"),
    "691": ("🇫🇲", "Micronesia", "FM"),
    "692": ("🇲🇭", "Marshall Islands", "MH"),
    "850": ("🇰🇵", "North Korea", "KP"),
    "852": ("🇭🇰", "Hong Kong", "HK"),
    "853": ("🇲🇴", "Macau", "MO"),
    "855": ("🇰🇭", "Cambodia", "KH"),
    "856": ("🇱🇦", "Laos", "LA"),
    "880": ("🇧🇩", "Bangladesh", "BD"),
    "886": ("🇹🇼", "Taiwan", "TW"),
    "960": ("🇲🇻", "Maldives", "MV"),
    "961": ("🇱🇧", "Lebanon", "LB"),
    "962": ("🇯🇴", "Jordan", "JO"),
    "963": ("🇸🇾", "Syria", "SY"),
    "964": ("🇮🇶", "Iraq", "IQ"),
    "965": ("🇰🇼", "Kuwait", "KW"),
    "966": ("🇸🇦", "Saudi Arabia", "SA"),
    "967": ("🇾🇪", "Yemen", "YE"),
    "968": ("🇴🇲", "Oman", "OM"),
    "970": ("🇵🇸", "Palestine", "PS"),
    "971": ("🇦🇪", "UAE", "AE"),
    "972": ("🇮🇱", "Israel", "IL"),
    "973": ("🇧🇭", "Bahrain", "BH"),
    "974": ("🇶🇦", "Qatar", "QA"),
    "975": ("??🇹", "Bhutan", "BT"),
    "976": ("🇲🇳", "Mongolia", "MN"),
    "977": ("🇳🇵", "Nepal", "NP"),
    "992": ("🇹🇯", "Tajikistan", "TJ"),
    "993": ("🇹🇲", "Turkmenistan", "TM"),
    "994": ("🇦🇿", "Azerbaijan", "AZ"),
    "995": ("🇬🇪", "Georgia", "GE"),
    "996": ("🇰🇬", "Kyrgyzstan", "KG"),
    "998": ("🇺🇿", "Uzbekistan", "UZ"),
    # 1–2 Digit Utama
    "20": ("🇪🇬", "Egypt", "EG"),
    "27": ("🇿🇦", "South Africa", "ZA"),
    "30": ("🇬🇷", "Greece", "GR"),
    "31": ("🇳🇱", "Netherlands", "NL"),
    "32": ("🇧🇪", "Belgium", "BE"),
    "33": ("🇫🇷", "France", "FR"),
    "34": ("🇪🇸", "Spain", "ES"),
    "36": ("🇭🇺", "Hungary", "HU"),
    "39": ("🇮🇹", "Italy", "IT"),
    "40": ("🇷🇴", "Romania", "RO"),
    "41": ("🇨🇭", "Switzerland", "CH"),
    "43": ("🇦🇹", "Austria", "AT"),
    "44": ("🇬🇧", "United Kingdom", "GB"),
    "45": ("🇩🇰", "Denmark", "DK"),
    "46": ("🇸🇪", "Sweden", "SE"),
    "47": ("🇳🇴", "Norway", "NO"),
    "48": ("🇵🇱", "Poland", "PL"),
    "49": ("🇩🇪", "Germany", "DE"),
    "51": ("🇵🇪", "Peru", "PE"),
    "52": ("🇲🇽", "Mexico", "MX"),
    "53": ("🇨🇺", "Cuba", "CU"),
    "54": ("🇦🇷", "Argentina", "AR"),
    "55": ("🇧🇷", "Brazil", "BR"),
    "56": ("🇨🇱", "Chile", "CL"),
    "57": ("🇨🇴", "Colombia", "CO"),
    "58": ("🇻🇪", "Venezuela", "VE"),
    "60": ("🇲🇾", "Malaysia", "MY"),
    "61": ("🇦🇺", "Australia", "AU"),
    "62": ("🇮🇩", "Indonesia", "ID"),
    "63": ("🇵🇭", "Philippines", "PH"),
    "64": ("🇳🇿", "New Zealand", "NZ"),
    "65": ("🇸🇬", "Singapore", "SG"),
    "66": ("🇹🇭", "Thailand", "TH"),
    "81": ("🇯🇵", "Japan", "JP"),
    "82": ("🇰🇷", "South Korea", "KR"),
    "84": ("🇻🇳", "Vietnam", "VN"),
    "86": ("🇨🇳", "China", "CN"),
    "90": ("🇹🇷", "Turkey", "TR"),
    "91": ("🇮🇳", "India", "IN"),
    "92": ("🇵🇰", "Pakistan", "PK"),
    "93": ("🇦🇫", "Afghanistan", "AF"),
    "94": ("🇱🇰", "Sri Lanka", "LK"),
    "95": ("🇲🇲", "Myanmar", "MM"),
    "98": ("🇮🇷", "Iran", "IR"),
    "1": ("🇺🇸", "USA / Canada", "US"),
    "7": ("🇷🇺", "Russia / KZ", "RU"),
}

APP_INFO = [
    (("spotify",), "💚", "SPOTIFY"),
    (("tiktok",), "🎵", "TT"),
    (("whatsapp", "wa"), "💬", "WA"),
    (("instagram", "ig"), "📸", "IG"),
    (("telegram", "tg"), "✈️", "TG"),
    (("facebook", "fb", "meta"), "📘", "FB"),
    (("google", "gmail", "youtube"), "🔴", "GOO"),
    (("twitter", "x.com"), "✖️", "X"),
    (("dana",), "💙", "DANA"),
    (("ovo",), "💜", "OVO"),
    (("gopay", "gojek"), "🟢", "GOPAY"),
    (("shopee",), "🧡", "SPX"),
]

_tg_session = requests.Session()
_tg_session.mount("https://", HTTPAdapter(pool_connections=16, pool_maxsize=32, max_retries=0))

_api_session = requests.Session()
_api_session.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=8, max_retries=0))

_bg_executor = ThreadPoolExecutor(max_workers=16)

_state_lock = threading.Lock()
_seen_messages = {}
_manual_catalog = {}
_admin_states = {}
_join_cache = {}
_user_sessions = {}
_user_langs = {}
_number_watchers = {}
_otp_hit_count = {}
_used_numbers = set()
_global_alloc_cursor = 0
_poller_started = False
_poller_guard = threading.Lock()
_tg_offset = 0
_bot_username_cache = ""


def _now_wib() -> str:
    return datetime.now(WIB).strftime("%H:%M:%S")


def _log(tag: str, msg: str):
    print(f"[{_now_wib()}][{tag}] {msg}", flush=True)


def _clean_digits(val: str) -> str:
    return re.sub(r"\D", "", str(val or ""))


def _admin_ids() -> set:
    out = set()
    for part in ADMIN_IDS_RAW.split(","):
        p = part.strip()
        if p.isdigit():
            out.add(int(p))
    return out


def _is_admin(user_id: int) -> bool:
    return bool(user_id and user_id in _admin_ids())


def _slugify_cat_id(label: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", (label or "").strip().lower()).strip("_")
    if not base:
        base = f"cat_{int(time.time())}"
    return base[:28]


def _guess_flag_from_label_or_numbers(label: str, numbers: list) -> str:
    low = (label or "").lower()
    for _, (flag, cname, rcode) in COUNTRY_INFO.items():
        if cname.lower() in low or re.search(rf"\b{re.escape(rcode.lower())}\b", low):
            return flag
    if numbers:
        flag, _, _ = detect_country_meta(numbers[0])
        if flag != "🌐":
            return flag
    return "📱"


def _save_catalog_locked():
    try:
        parent = os.path.dirname(CATALOG_FILE)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(CATALOG_FILE, "w", encoding="utf-8") as f:
            json.dump(_manual_catalog, f, ensure_ascii=False, indent=2)
    except Exception as e:
        _log("CAT-SAVE-ERR", f"{e}")


def _load_catalog():
    global _manual_catalog
    if not os.path.exists(CATALOG_FILE):
        return
    try:
        with open(CATALOG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cleaned = {}
            for cid, item in data.items():
                if not isinstance(item, dict):
                    continue
                nums = []
                for n in item.get("numbers") or []:
                    d = _clean_digits(n)
                    if d and d not in nums:
                        nums.append(d)
                cleaned[str(cid)] = {
                    "id": str(cid),
                    "label": str(item.get("label") or cid).strip(),
                    "flag": str(item.get("flag") or "📱").strip(),
                    "numbers": nums,
                }
            with _state_lock:
                _manual_catalog = cleaned
            _log("CAT", f"Loaded {len(cleaned)} categories from {CATALOG_FILE}")
    except Exception as e:
        _log("CAT-LOAD-ERR", f"{e}")


def _set_user_lang(user_id: int, lang_code: str):
    if not user_id:
        return
    lc = str(lang_code or "").strip().lower()
    mapped = "id" if lc.startswith("id") else "en"
    with _state_lock:
        _user_langs[user_id] = mapped


def _get_user_lang(user_id: int) -> str:
    with _state_lock:
        return _user_langs.get(user_id, "id")


def _t(user_id: int, key: str, **kw) -> str:
    lang = _get_user_lang(user_id)
    id_map = {
        "lock_title": "🔒 <b>Akses Terkunci</b>\n",
        "lock_desc": "Join grup & channel dulu untuk pakai bot:",
        "join_group": "👥 Join OTP Group",
        "join_channel": "📢 Join Channel",
        "check_join": "✅ Sudah Join, Cek Lagi",
        "not_joined_toast": "Belum join grup/channel!",
        "force_join_toast": "Wajib join grup & channel dulu!",
        "no_numbers": "⚠️ <b>Nomor di kategori ini sedang habis</b>",
        "assigned_header": (
            "📱 <b>Nomor WhatsApp Berhasil Didapatkan</b>\n\n"
            "🌍 <b>Negara:</b> {country} {flag}\n"
            "✅ <b>Pengiriman OTP:</b> Otomatis\n\n"
            "🔔 <b>Menunggu OTP...</b> Kode akan langsung dikirim ke chat ini setelah diterima."
        ),
        "copy_all": "📋 Copy All Numbers",
        "change_num": "🔄 Change Number",
        "change_country": "🌍 Change Country",
        "otp_group": "👥 OTP Group",
        "refresh": "🔄 Refresh",
        "start_msg": "🕷️ <b>SpiderAi.V2</b>\n\n📊 Stok: <b>{total}</b>\n🏷️ Kategori: <b>{countries}</b>\n\nPilih negara / layanan di bawah:",
        "empty_stock": "🕷️ <b>SpiderAi.V2</b>\n\n⚠️ Stok nomor belum ditambahkan oleh Admin.",
    }
    en_map = {
        "lock_title": "🔒 <b>Access Locked</b>\n",
        "lock_desc": "Join the group & channel first to use the bot:",
        "join_group": "👥 Join OTP Group",
        "join_channel": "📢 Join Channel",
        "check_join": "✅ Joined, Check Again",
        "not_joined_toast": "Not joined yet!",
        "force_join_toast": "Join group & channel first!",
        "no_numbers": "⚠️ <b>No numbers left in this category</b>",
        "assigned_header": (
            "📱 <b>WhatsApp Number Assigned</b>\n\n"
            "🌍 <b>Country:</b> {country} {flag}\n"
            "✅ <b>OTP Delivery:</b> Automatic\n\n"
            "🔔 <b>Waiting for OTP...</b> Codes will be sent directly to this chat once received."
        ),
        "copy_all": "📋 Copy All Numbers",
        "change_num": "🔄 Change Number",
        "change_country": "🌍 Change Country",
        "otp_group": "👥 OTP Group",
        "refresh": "🔄 Refresh",
        "start_msg": "🕷️ <b>SpiderAi.V2</b>\n\n📊 Stock: <b>{total}</b>\n🏷️ Categories: <b>{countries}</b>\n\nSelect a country / service below:",
        "empty_stock": "🕷️ <b>SpiderAi.V2</b>\n\n⚠️ No numbers have been added by Admin yet.",
    }
    tpl = (id_map if lang == "id" else en_map).get(key, key)
    return tpl.format(**kw) if kw else tpl
def _parse_chat_target(raw: str):
    val = (raw or "").strip()
    if not val:
        return None
    if val.startswith("https://t.me/") or val.startswith("http://t.me/"):
        slug = val.split("t.me/", 1)[1].split("?", 1)[0].strip("/")
        if slug and not slug.startswith("+") and not slug.startswith("joinchat"):
            return f"@{slug}"
        return None
    try:
        return int(val)
    except ValueError:
        return val if val.startswith("@") else f"@{val}"


def list_groups():
    groups = []
    for item in TARGET_GROUPS_RAW.split(","):
        val = item.strip()
        if not val:
            continue
        parsed = _parse_chat_target(val) or val
        if parsed not in groups:
            groups.append(parsed)
    return groups


def _list_stock_notify_chats() -> list:
    targets = list_groups()
    for part in STOCK_NOTIFY_CHATS_RAW.split(","):
        val = part.strip()
        if not val:
            continue
        parsed = _parse_chat_target(val) or val
        if parsed not in targets:
            targets.append(parsed)
    return targets


def _required_group_chat():
    return _parse_chat_target(REQUIRED_GROUP_ID_RAW) if REQUIRED_GROUP_ID_RAW else None


def _required_channel_chat():
    return _parse_chat_target(REQUIRED_CHANNEL_ID_RAW) if REQUIRED_CHANNEL_ID_RAW else None


def extract_otp(text: str) -> str:
    if not text:
        return "-"
    match_g = re.search(r"\bG-(\d{4,8})\b", text, re.IGNORECASE)
    if match_g:
        return match_g.group(1)
    match_dash = re.search(r"\b(\d{3}-\d{3})\b", text)
    if match_dash:
        return match_dash.group(1)
    match_code_label = re.search(
        r"(?:code|otp|pin|codigo)[^\d]{0,15}(\d{3}[-\s]?\d{3}|\d{4,8})",
        text,
        re.IGNORECASE,
    )
    if match_code_label:
        return match_code_label.group(1)
    match_digits = re.search(r"\b(\d{4,8})\b", text)
    if match_digits:
        return match_digits.group(1)
    return "-"


def detect_country_meta(num_str: str):
    digits = _clean_digits(num_str)
    for code in sorted(COUNTRY_INFO.keys(), key=len, reverse=True):
        if digits.startswith(code):
            return COUNTRY_INFO[code]
    return ("🌐", "Unknown", "INTL")


def detect_app_meta(sms_text: str, sender: str = ""):
    bracket_match = re.search(r"\[([^\[\]]{2,25})\]", sms_text or "")
    haystack = f"{bracket_match.group(1) if bracket_match else ''} {sender} {sms_text}".lower()
    for keywords, icon, tag in APP_INFO:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", haystack) for kw in keywords):
            return icon, tag
    if bracket_match:
        raw_tag = re.sub(r"[^A-Za-z0-9]", "", bracket_match.group(1)).upper()[:6]
        if raw_tag:
            return "📱", raw_tag
    if sender:
        clean_sender = re.sub(r"[^A-Za-z0-9]", "", sender).upper()[:6]
        if clean_sender:
            return "📩", clean_sender
    return "📩", "SMS"


def build_otp_message(otp: str, svc: dict, flag: str, country: str, region_code: str, masked_num: str, sms_text: str = "") -> str:
    raw_num = _clean_digits(masked_num)
    phone_formatted = f"<b>{raw_num[:4]}•🕷️•{raw_num[-4:]}</b>" if len(raw_num) >= 8 else f"<b>{raw_num}</b>"
    prefix = raw_num[:6] if len(raw_num) >= 6 else raw_num
    clean_sms = html.escape((sms_text or "").replace("<#>", "").strip())
    return (
        f"¤ {html.escape(flag)} <b>{html.escape(region_code)}</b> ¤ {phone_formatted} ¤\n"
        f"<b>Prefix:</b> <tg-spoiler>{html.escape(prefix)}</tg-spoiler>\n"
        f"<blockquote>{clean_sms}</blockquote>"
    )


def build_bot_simple_otp_message(otp: str, sender: str, flag: str, region_code: str, num_str: str, sms_text: str) -> str:
    raw_num = _clean_digits(num_str)
    clean_sms = (sms_text or "").replace("<#>", "").strip()
    app_icon, _ = detect_app_meta(clean_sms, sender)
    return (
        f"{app_icon} #{html.escape(region_code)} {html.escape(flag)} <code>{raw_num}</code>\n"
        f"🔑 OTP: <code>{html.escape(otp)}</code>"
    )


def _strip_markup_styles(markup):
    if not isinstance(markup, dict):
        return markup
    rows = markup.get("inline_keyboard")
    if not isinstance(rows, list):
        return markup
    cleaned_rows = []
    for row in rows:
        if not isinstance(row, list):
            continue
        cleaned_row = []
        for btn in row:
            if not isinstance(btn, dict):
                continue
            b = dict(btn)
            b.pop("style", None)
            cleaned_row.append(b)
        cleaned_rows.append(cleaned_row)
    out = dict(markup)
    out["inline_keyboard"] = cleaned_rows
    return out


def _has_button_style(markup) -> bool:
    if not isinstance(markup, dict):
        return False
    for row in markup.get("inline_keyboard") or []:
        if not isinstance(row, list):
            continue
        for btn in row:
            if isinstance(btn, dict) and "style" in btn:
                return True
    return False


def _tg_call(method: str, payload: dict, timeout: int = 5):
    if not BOT_TOKEN:
        return None
    try:
        r = _tg_session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", json=payload, timeout=timeout)
        data = r.json()
        if data.get("ok"):
            return data.get("result")
        desc = str(data.get("description") or "?")
        if r.status_code == 429:
            wait = min(float(data.get("parameters", {}).get("retry_after", 1.0)), 1.5)
            time.sleep(wait)
        elif "reply_markup" in payload and _has_button_style(payload.get("reply_markup")):
            retry_payload = dict(payload)
            retry_payload["reply_markup"] = _strip_markup_styles(payload["reply_markup"])
            r2 = _tg_session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", json=retry_payload, timeout=timeout)
            data2 = r2.json()
            if data2.get("ok"):
                return data2.get("result")
            _log("TG-ERR", f"{method}: {data2.get('description', desc)}")
        else:
            _log("TG-ERR", f"{method}: {desc}")
    except Exception as e:
        _log("TG-ERR", f"{method}: {e}")
    return None


def _get_bot_username() -> str:
    global _bot_username_cache
    if _bot_username_cache:
        return _bot_username_cache
    me = _tg_call("getMe", {}, timeout=4)
    if isinstance(me, dict):
        uname = str(me.get("username") or "").strip()
        if uname:
            _bot_username_cache = uname
    return _bot_username_cache


def send_tg_message(chat_id, text: str, reply_markup=None, edit_message_id=None):
    if edit_message_id:
        payload = {
            "chat_id": chat_id,
            "message_id": edit_message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = _tg_call("editMessageText", payload)
        if res is not None:
            return res

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return _tg_call("sendMessage", payload)


def answer_callback(callback_id: str, text: str = ""):
    if not callback_id:
        return
    _tg_call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:180], "show_alert": False}, timeout=4)


def _extract_service_label(label: str) -> str:
    m = re.search(r"\(([^()]+)\)\s*$", str(label or ""))
    if m:
        return m.group(1).strip().lower()
    return "whatsapp"


def _build_stock_added_message(flag: str, label: str, total_numbers: int) -> str:
    safe_flag = html.escape(str(flag or "🌍"))
    clean_country = re.sub(r"\s*\([^()]+\)\s*$", "", str(label or "")).strip()
    safe_country = html.escape(clean_country or str(label or "Unknown"))
    service = html.escape(_extract_service_label(label))
    return (
        "🆕 <b>New Stock Added</b>\n\n"
        f"{safe_flag} <b>{safe_country}</b> | 💬 <b>{service}</b>\n"
        f"📦 <b>TOTALL :</b> <code>{int(total_numbers)} Numbers</code>"
    )


def _notify_new_stock(cat_id: str, added_count: int):
    if added_count <= 0:
        return
    with _state_lock:
        c = _manual_catalog.get(cat_id)
        if not c:
            return
        flag = c.get("flag", "🌍")
        label = c.get("label", cat_id)
        total_nums = len(c.get("numbers") or [])

    text = _build_stock_added_message(flag, label, total_nums)
    bot_username = _get_bot_username()
    kb = None
    if bot_username:
        kb = {
            "inline_keyboard": [
                [
                    {
                        "text": "📞 Get Number",
                        "url": f"https://t.me/{bot_username}?start=cat_{cat_id}",
                        "style": "success",
                    }
                ]
            ]
        }

    for chat_target in _list_stock_notify_chats():
        _bg_executor.submit(send_tg_message, chat_target, text, kb)


def _is_member_of_chat(chat_target, user_id: int) -> bool:
    if not chat_target or not user_id:
        return True
    res = _tg_call("getChatMember", {"chat_id": chat_target, "user_id": int(user_id)}, timeout=5)
    if not isinstance(res, dict):
        return True
    status = str(res.get("status") or "").lower()
    if status in ("creator", "administrator", "member"):
        return True
    if status == "restricted":
        return bool(res.get("is_member", False))
    return False


def _check_force_join(user_id: int, bypass_cache: bool = False):
    if _is_admin(user_id):
        return True, "", None
    grp_chat = _required_group_chat()
    chn_chat = _required_channel_chat()
    if not grp_chat and not chn_chat:
        return True, "", None

    now = time.monotonic()
    if not bypass_cache:
        with _state_lock:
            cached = _join_cache.get(user_id)
            if cached and (now - cached[0]) < JOIN_CACHE_TTL and cached[1] is True:
                return True, "", None

    missing_group = bool(grp_chat) and not _is_member_of_chat(grp_chat, user_id)
    missing_channel = bool(chn_chat) and not _is_member_of_chat(chn_chat, user_id)
    ok = (not missing_group) and (not missing_channel)
    with _state_lock:
        _join_cache[user_id] = (now, ok)

    if ok:
        return True, "", None

    lines = [_t(user_id, "lock_title"), _t(user_id, "lock_desc")]
    rows = []
    if missing_group:
        lines.append("• <b>Group</b>")
        if REQUIRED_GROUP_URL:
            rows.append([{"text": _t(user_id, "join_group"), "url": REQUIRED_GROUP_URL, "style": "primary"}])
    if missing_channel:
        lines.append("• <b>Channel</b>")
        if REQUIRED_CHANNEL_URL:
            rows.append([{"text": _t(user_id, "join_channel"), "url": REQUIRED_CHANNEL_URL, "style": "success"}])
    rows.append([{"text": _t(user_id, "check_join"), "callback_data": "check_join", "style": "primary"}])
    return False, "\n".join(lines), {"inline_keyboard": rows}


def _get_active_catalog() -> dict:
    with _state_lock:
        out = {}
        for cid, item in _manual_catalog.items():
            avail = [n for n in item.get("numbers", []) if n not in _used_numbers]
            if avail:
                out[cid] = {
                    "id": cid,
                    "label": item["label"],
                    "flag": item["flag"],
                    "numbers": avail,
                }
        return out


def _record_otp_and_burn_if_needed(recipient: str):
    if OTP_BURN_AFTER <= 0:
        return
    clean_num = _clean_digits(recipient)
    if not clean_num:
        return
    with _state_lock:
        hits = _otp_hit_count.get(clean_num, 0) + 1
        _otp_hit_count[clean_num] = hits
        if hits >= OTP_BURN_AFTER and clean_num not in _used_numbers:
            _used_numbers.add(clean_num)
            _number_watchers.pop(clean_num, None)
            _log("BURN", f"Burned +{clean_num} after {hits} OTP(s)")


def _assign_fresh_batch(user_id: int, cat_id: str, nums: list, rotate: bool = False):
    global _global_alloc_cursor
    avail = [n for n in nums if n not in _used_numbers]
    if not avail:
        return []

    with _state_lock:
        sess = _user_sessions.setdefault(
            user_id,
            {"cat_id": cat_id, "batch": [], "seen_by_user": set()},
        )
        sess["cat_id"] = cat_id
        seen = sess.setdefault("seen_by_user", set())

        if not rotate:
            current_batch = [n for n in (sess.get("batch") or []) if n not in _used_numbers and n in avail]
            if current_batch:
                return current_batch

        fresh_pool = [n for n in avail if n not in seen]
        source_pool = fresh_pool if fresh_pool else avail

        start_idx = _global_alloc_cursor % len(source_pool)
        take = min(NUMBERS_SHOWN, len(source_pool))
        chosen = [source_pool[(start_idx + i) % len(source_pool)] for i in range(take)]
        _global_alloc_cursor = (_global_alloc_cursor + take) % max(1, len(source_pool))

        for n in chosen:
            seen.add(n)
            _number_watchers.setdefault(n, set()).add(user_id)

        sess["batch"] = chosen
        return chosen


def _main_menu_markup(user_id: int, catalog: dict) -> dict:
    rows = []
    current_row = []
    styles = ("primary", "success")
    idx = 0
    for cid, meta in sorted(catalog.items(), key=lambda x: x[1]["label"].lower()):
        label = f"{meta['flag']} {meta['label']} ({len(meta['numbers'])})"
        current_row.append({
            "text": label,
            "callback_data": f"cat:{cid}",
            "style": styles[idx % len(styles)],
        })
        idx += 1
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)
    if _is_admin(user_id):
        rows.append([{"text": "⚙️ Admin Panel (Add / Edit)", "callback_data": "adm:menu", "style": "danger"}])
    if OTP_GROUP_URL:
        rows.append([{"text": _t(user_id, "otp_group"), "url": OTP_GROUP_URL, "style": "primary"}])
    return {"inline_keyboard": rows}


def _numbers_view(user_id: int, cat_id: str, rotate: bool = True):
    catalog = _get_active_catalog()
    meta = catalog.get(cat_id)
    if not meta or not meta["numbers"]:
        kb_rows = [[{"text": _t(user_id, "change_country"), "callback_data": "home", "style": "danger"}]]
        if OTP_GROUP_URL:
            kb_rows.append([{"text": _t(user_id, "otp_group"), "url": OTP_GROUP_URL, "style": "primary"}])
        return _t(user_id, "no_numbers"), {"inline_keyboard": kb_rows}

    picked = _assign_fresh_batch(user_id, cat_id, meta["numbers"], rotate=rotate)
    if not picked:
        kb_rows = [[{"text": _t(user_id, "change_country"), "callback_data": "home", "style": "danger"}]]
        return _t(user_id, "no_numbers"), {"inline_keyboard": kb_rows}

    text = _t(user_id, "assigned_header", flag=html.escape(meta["flag"]), country=html.escape(meta["label"]))
    kb_rows = []
    for n in picked:
        kb_rows.append([{
            "text": f"📋 +{n}",
            "copy_text": {"text": f"+{n}"},
            "style": "primary",
        }])

    all_nums_text = "\n".join(f"+{n}" for n in picked)
    kb_rows.append([{"text": _t(user_id, "copy_all"), "copy_text": {"text": all_nums_text}, "style": "primary"}])
    kb_rows.append([{"text": _t(user_id, "change_num"), "callback_data": f"chgnum:{cat_id}", "style": "success"}])
    kb_rows.append([{"text": _t(user_id, "change_country"), "callback_data": "home", "style": "danger"}])
    if OTP_GROUP_URL:
        kb_rows.append([{"text": _t(user_id, "otp_group"), "url": OTP_GROUP_URL, "style": "primary"}])
    return text, {"inline_keyboard": kb_rows}


def _admin_menu_view():
    with _state_lock:
        cats = list(_manual_catalog.values())
    total_nums = sum(len(c.get("numbers", [])) for c in cats)
    lines = [
        "⚙️ <b>Admin Panel — Kelola Nomor & Kategori</b>\n",
        f"📦 Total Kategori: <b>{len(cats)}</b>",
        f"📱 Total Nomor Tersimpan: <b>{total_nums}</b>\n",
        "Pilih aksi atau pilih kategori untuk di-edit:",
    ]
    rows = [
        [{"text": "➕ Tambah Kategori / Nomor Baru", "callback_data": "adm:new_cat", "style": "success"}],
    ]
    for c in sorted(cats, key=lambda x: x["label"].lower()):
        rows.append([
            {
                "text": f"✏️ {c['flag']} {c['label']} ({len(c.get('numbers', []))})",
                "callback_data": f"adm:cat:{c['id']}",
                "style": "primary",
            }
        ])
    if cats:
        rows.append([{"text": "🗑️ Hapus Semua Stok", "callback_data": "adm:clear_all_ask", "style": "danger"}])
    rows.append([{"text": "🏠 Kembali ke Menu Utama", "callback_data": "home", "style": "primary"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def _admin_cat_detail_view(cat_id: str):
    with _state_lock:
        c = _manual_catalog.get(cat_id)
    if not c:
        return _admin_menu_view()
    nums = c.get("numbers", [])
    preview = "\n".join(f"• <code>+{n}</code>" for n in nums[:15])
    if len(nums) > 15:
        preview += f"\n<i>...dan {len(nums) - 15} nomor lainnya</i>"
    if not preview:
        preview = "<i>(Kosong)</i>"

    text = (
        f"✏️ <b>Edit Kategori</b>\n\n"
        f"🏷️ <b>Nama:</b> {html.escape(c['flag'])} {html.escape(c['label'])}\n"
        f"📊 <b>Jumlah Nomor:</b> {len(nums)}\n\n"
        f"<b>Daftar Nomor:</b>\n{preview}"
    )
    rows = [
        [{"text": "➕ Tambah Nomor ke Kategori Ini", "callback_data": f"adm:add_nums:{cat_id}", "style": "success"}],
        [{"text": "🏷️ Ganti Nama / Label Kategori", "callback_data": f"adm:rename:{cat_id}", "style": "primary"}],
        [{"text": "➖ Hapus Nomor Tertentu", "callback_data": f"adm:del_nums:{cat_id}", "style": "primary"}],
        [{"text": "🗑️ Hapus Kategori Ini", "callback_data": f"adm:del_cat:{cat_id}", "style": "danger"}],
        [{"text": "⬅️ Kembali ke Admin Panel", "callback_data": "adm:menu", "style": "primary"}],
    ]
    return text, {"inline_keyboard": rows}


def _extract_numbers_from_text(raw_text: str) -> list:
    found = []
    for token in re.split(r"[\s,;]+", raw_text or ""):
        digits = _clean_digits(token)
        if 7 <= len(digits) <= 16 and digits not in found:
            found.append(digits)
    return found


def _handle_admin_text_input(chat_id: int, user_id: int, text: str) -> bool:
    if not _is_admin(user_id):
        return False
    with _state_lock:
        st = _admin_states.get(user_id)
    if not st:
        return False

    if text.lower() in ("/cancel", "batal", "cancel"):
        with _state_lock:
            _admin_states.pop(user_id, None)
        t, kb = _admin_menu_view()
        send_tg_message(chat_id, "❌ Dibatalkan.\n\n" + t, reply_markup=kb)
        return True

    action = st.get("action")

    if action == "await_new_cat_label":
        label = text.strip()
        if not label:
            send_tg_message(chat_id, "⚠️ Nama kategori tidak boleh kosong. Ketik ulang atau /cancel:")
            return True
        flag = _guess_flag_from_label_or_numbers(label, [])
        cid = _slugify_cat_id(label)
        with _state_lock:
            if cid in _manual_catalog:
                cid = f"{cid}_{int(time.time()) % 1000}"
            _admin_states[user_id] = {
                "action": "await_new_cat_numbers",
                "cat_id": cid,
                "label": label,
                "flag": flag,
            }
        send_tg_message(
            chat_id,
            f"✅ Kategori: <b>{html.escape(flag)} {html.escape(label)}</b>\n\n"
            f"Sekarang kirim/paste daftar nomornya (pisahkan dengan baris baru, spasi, atau koma).\n"
            f"Ketik /cancel untuk batal.",
        )
        return True

    if action == "await_new_cat_numbers":
        nums = _extract_numbers_from_text(text)
        if not nums:
            send_tg_message(chat_id, "⚠️ Tidak ada nomor valid terbaca. Paste nomornya (minimal 7 digit) atau ketik /cancel:")
            return True
        cid = st["cat_id"]
        label = st["label"]
        flag = st["flag"]
        if flag == "📱":
            flag = _guess_flag_from_label_or_numbers(label, nums)
        with _state_lock:
            _manual_catalog[cid] = {
                "id": cid,
                "label": label,
                "flag": flag,
                "numbers": nums,
            }
            for n in nums:
                _used_numbers.discard(n)
                _otp_hit_count.pop(n, None)
            _admin_states.pop(user_id, None)
            _save_catalog_locked()
        _bg_executor.submit(_notify_new_stock, cid, len(nums))
        t, kb = _admin_cat_detail_view(cid)
        send_tg_message(chat_id, f"✅ Berhasil menambah <b>{len(nums)}</b> nomor!\n\n" + t, reply_markup=kb)
        return True

    if action == "await_add_nums":
        cid = st["cat_id"]
        nums = _extract_numbers_from_text(text)
        if not nums:
            send_tg_message(chat_id, "⚠️ Tidak ada nomor valid terbaca. Paste nomornya atau ketik /cancel:")
            return True
        added = 0
        with _state_lock:
            c = _manual_catalog.get(cid)
            if c:
                for n in nums:
                    if n not in c["numbers"]:
                        c["numbers"].append(n)
                        added += 1
                    _used_numbers.discard(n)
                    _otp_hit_count.pop(n, None)
                if c.get("flag") == "📱":
                    c["flag"] = _guess_flag_from_label_or_numbers(c["label"], c["numbers"])
                _save_catalog_locked()
            _admin_states.pop(user_id, None)
        if added > 0:
            _bg_executor.submit(_notify_new_stock, cid, added)
        t, kb = _admin_cat_detail_view(cid)
        send_tg_message(chat_id, f"✅ Ditambahkan <b>{added}</b> nomor baru!\n\n" + t, reply_markup=kb)
        return True

    if action == "await_rename":
        cid = st["cat_id"]
        new_label = text.strip()
        if not new_label:
            send_tg_message(chat_id, "⚠️ Nama tidak boleh kosong. Ketik ulang atau /cancel:")
            return True
        with _state_lock:
            c = _manual_catalog.get(cid)
            if c:
                c["label"] = new_label
                c["flag"] = _guess_flag_from_label_or_numbers(new_label, c.get("numbers", []))
                _save_catalog_locked()
            _admin_states.pop(user_id, None)
        t, kb = _admin_cat_detail_view(cid)
        send_tg_message(chat_id, f"✅ Nama kategori diubah ke <b>{html.escape(new_label)}</b>!\n\n" + t, reply_markup=kb)
        return True

    if action == "await_del_nums":
        cid = st["cat_id"]
        nums = set(_extract_numbers_from_text(text))
        if not nums:
            send_tg_message(chat_id, "⚠️ Paste nomor yang mau dihapus atau ketik /cancel:")
            return True
        removed = 0
        with _state_lock:
            c = _manual_catalog.get(cid)
            if c:
                before = len(c["numbers"])
                c["numbers"] = [n for n in c["numbers"] if n not in nums]
                removed = before - len(c["numbers"])
                _save_catalog_locked()
            _admin_states.pop(user_id, None)
        t, kb = _admin_cat_detail_view(cid)
        send_tg_message(chat_id, f"🗑️ Berhasil menghapus <b>{removed}</b> nomor.\n\n" + t, reply_markup=kb)
        return True

    return False
def _handle_command_start(chat_id: int, user_id: int, start_param: str = "", edit_msg_id=None, bypass_join_cache: bool = False):
    ok, lock_text, lock_kb = _check_force_join(user_id, bypass_cache=bypass_join_cache)
    if not ok:
        send_tg_message(chat_id, lock_text, reply_markup=lock_kb, edit_message_id=edit_msg_id)
        return

    param = (start_param or "").strip()
    if param.startswith("cat_"):
        cid = param[4:].strip()
        if cid:
            text, kb = _numbers_view(user_id, cid, rotate=True)
            send_tg_message(chat_id, text, reply_markup=kb, edit_message_id=edit_msg_id)
            return

    catalog = _get_active_catalog()
    total_nums = sum(len(v["numbers"]) for v in catalog.values())
    if total_nums == 0:
        text = _t(user_id, "empty_stock")
    else:
        text = _t(user_id, "start_msg", total=total_nums, countries=len(catalog))
    markup = _main_menu_markup(user_id, catalog)
    send_tg_message(chat_id, text, reply_markup=markup, edit_message_id=edit_msg_id)


def _handle_callback(cb: dict):
    cb_id = cb.get("id", "")
    user = cb.get("from") or {}
    user_id = int(user.get("id") or 0)
    _set_user_lang(user_id, user.get("language_code", ""))
    msg = cb.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = int(chat.get("id") or user_id)
    msg_id = msg.get("message_id")
    data = str(cb.get("data") or "")

    if data == "check_join":
        answer_callback(cb_id)
        ok, lock_text, lock_kb = _check_force_join(user_id, bypass_cache=True)
        if not ok:
            send_tg_message(chat_id, lock_text, reply_markup=lock_kb, edit_message_id=msg_id)
            return
        _handle_command_start(chat_id, user_id, edit_msg_id=msg_id, bypass_join_cache=True)
        return

    ok, lock_text, lock_kb = _check_force_join(user_id)
    if not ok:
        answer_callback(cb_id, _t(user_id, "force_join_toast"))
        send_tg_message(chat_id, lock_text, reply_markup=lock_kb, edit_message_id=msg_id)
        return

    answer_callback(cb_id)

    if data == "home":
        with _state_lock:
            _admin_states.pop(user_id, None)
        catalog = _get_active_catalog()
        total_nums = sum(len(v["numbers"]) for v in catalog.values())
        text = _t(user_id, "empty_stock") if total_nums == 0 else _t(user_id, "start_msg", total=total_nums, countries=len(catalog))
        markup = _main_menu_markup(user_id, catalog)
        edited = send_tg_message(chat_id, text, reply_markup=markup, edit_message_id=msg_id)
        if edited is None:
            send_tg_message(chat_id, text, reply_markup=markup, edit_message_id=None)
        return

    if data.startswith("cat:"):
        cid = data.split(":", 1)[1]
        text, kb = _numbers_view(user_id, cid, rotate=True)
        send_tg_message(chat_id, text, reply_markup=kb, edit_message_id=msg_id)
        return

    if data.startswith("chgnum:"):
        cid = data.split(":", 1)[1]
        text, kb = _numbers_view(user_id, cid, rotate=True)
        send_tg_message(chat_id, text, reply_markup=kb, edit_message_id=msg_id)
        return

    if data.startswith("adm:"):
        if not _is_admin(user_id):
            return
        sub = data[4:]
        if sub == "menu":
            with _state_lock:
                _admin_states.pop(user_id, None)
            t, kb = _admin_menu_view()
            send_tg_message(chat_id, t, reply_markup=kb, edit_message_id=msg_id)
            return

        if sub == "new_cat":
            with _state_lock:
                _admin_states[user_id] = {"action": "await_new_cat_label"}
            send_tg_message(
                chat_id,
                "➕ <b>Buat Kategori Baru</b>\n\n"
                "Ketik nama kategori & layanan yang diinginkan.\n"
                "Contoh: <code>Indonesia (WhatsApp)</code> atau <code>Bolivia (WhatsApp)</code>\n\n"
                "Ketik /cancel untuk batal.",
                edit_message_id=msg_id,
            )
            return

        if sub.startswith("cat:"):
            cid = sub.split(":", 1)[1]
            t, kb = _admin_cat_detail_view(cid)
            send_tg_message(chat_id, t, reply_markup=kb, edit_message_id=msg_id)
            return

        if sub.startswith("add_nums:"):
            cid = sub.split(":", 1)[1]
            with _state_lock:
                _admin_states[user_id] = {"action": "await_add_nums", "cat_id": cid}
            send_tg_message(
                chat_id,
                "➕ <b>Tambah Nomor</b>\n\nPaste daftar nomor yang mau ditambahkan (pisahkan dengan enter/spasi/koma), atau ketik /cancel:",
                edit_message_id=msg_id,
            )
            return

        if sub.startswith("rename:"):
            cid = sub.split(":", 1)[1]
            with _state_lock:
                _admin_states[user_id] = {"action": "await_rename", "cat_id": cid}
            send_tg_message(
                chat_id,
                "🏷️ <b>Ganti Nama Kategori</b>\n\nKetik nama/label baru (contoh: <code>Laos (WhatsApp)</code>), atau ketik /cancel:",
                edit_message_id=msg_id,
            )
            return

        if sub.startswith("del_nums:"):
            cid = sub.split(":", 1)[1]
            with _state_lock:
                _admin_states[user_id] = {"action": "await_del_nums", "cat_id": cid}
            send_tg_message(
                chat_id,
                "➖ <b>Hapus Nomor Tertentu</b>\n\nPaste nomor-nomor yang mau dihapus, atau ketik /cancel:",
                edit_message_id=msg_id,
            )
            return

        if sub.startswith("del_cat:"):
            cid = sub.split(":", 1)[1]
            with _state_lock:
                _manual_catalog.pop(cid, None)
                _save_catalog_locked()
            t, kb = _admin_menu_view()
            send_tg_message(chat_id, "🗑️ Kategori dihapus.\n\n" + t, reply_markup=kb, edit_message_id=msg_id)
            return

        if sub == "clear_all_ask":
            kb = {
                "inline_keyboard": [
                    [{"text": "✅ Ya, Hapus Semua", "callback_data": "adm:clear_all_yes", "style": "danger"}],
                    [{"text": "❌ Batal", "callback_data": "adm:menu", "style": "primary"}],
                ]
            }
            send_tg_message(chat_id, "⚠️ Yakin mau menghapus <b>SEMUA</b> kategori & nomor?", reply_markup=kb, edit_message_id=msg_id)
            return

        if sub == "clear_all_yes":
            with _state_lock:
                _manual_catalog.clear()
                _used_numbers.clear()
                _otp_hit_count.clear()
                _save_catalog_locked()
            t, kb = _admin_menu_view()
            send_tg_message(chat_id, "🗑️ Semua stok berhasil dikosongkan.\n\n" + t, reply_markup=kb, edit_message_id=msg_id)
            return


def _process_update(upd: dict):
    if "callback_query" in upd:
        _handle_callback(upd["callback_query"])
        return

    msg = upd.get("message") or {}
    text = str(msg.get("text") or "").strip()
    chat = msg.get("chat") or {}
    user = msg.get("from") or {}
    chat_id = int(chat.get("id") or 0)
    user_id = int(user.get("id") or chat_id)
    _set_user_lang(user_id, user.get("language_code", ""))

    if chat.get("type") != "private":
        return

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        start_param = parts[1].strip() if len(parts) > 1 else ""
        with _state_lock:
            _admin_states.pop(user_id, None)
        _handle_command_start(chat_id, user_id, start_param=start_param, bypass_join_cache=True)
        return

    if text.startswith("/admin") and _is_admin(user_id):
        with _state_lock:
            _admin_states.pop(user_id, None)
        t, kb = _admin_menu_view()
        send_tg_message(chat_id, t, reply_markup=kb)
        return

    if _handle_admin_text_input(chat_id, user_id, text):
        return


def _route_otp_to_targets(otp: str, sender: str, flag: str, region_code: str, recipient: str, sms_text: str):
    clean_num = _clean_digits(recipient)
    _, country, _ = detect_country_meta(clean_num)
    app_icon, app_tag = detect_app_meta(sms_text, sender)
    svc = {"icon": app_icon, "tag": app_tag, "sender": sender}

    has_otp = bool(otp and str(otp).strip() and str(otp).strip() != "-")
    copy_payload_text = str(otp).strip() if has_otp else (f"+{clean_num}" if clean_num else "-")
    otp_btn_label = f"📩 {otp}" if has_otp else f"📋 +{clean_num}"

    group_msg_body = build_otp_message(otp, svc, flag, country, region_code, recipient, sms_text)
    bot_msg_body = build_bot_simple_otp_message(otp, sender, flag, region_code, recipient, sms_text)

    group_rows = [
        [
            {
                "text": otp_btn_label,
                "copy_text": {"text": copy_payload_text},
                "style": "primary",
            }
        ]
    ]
    if ALL_FILES_URL:
        group_rows.append(
            [
                {
                    "text": "📁 All Files",
                    "url": ALL_FILES_URL,
                    "style": "success",
                }
            ]
        )
    group_kb = {"inline_keyboard": group_rows}

    bot_kb = {
        "inline_keyboard": [
            [
                {
                    "text": otp_btn_label,
                    "copy_text": {"text": copy_payload_text},
                    "style": "primary",
                }
            ]
        ]
    }

    with _state_lock:
        watchers = list(_number_watchers.get(clean_num) or set())

    group_ids = list_groups()
    for gid in group_ids:
        _bg_executor.submit(send_tg_message, gid, group_msg_body, group_kb)

    group_set = set(group_ids)
    for uid in watchers:
        if uid not in group_set:
            _bg_executor.submit(send_tg_message, uid, bot_msg_body, bot_kb)

    _record_otp_and_burn_if_needed(clean_num)


def _api_fingerprint(source_id: str, m: dict) -> str:
    raw = (
        f"{source_id}|"
        f"{m.get('received_at', '')}|"
        f"{m.get('number', '')}|"
        f"{m.get('source', '')}|"
        f"{m.get('message', '')}"
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _mark_and_check_seen(fp: str, now_ts: float) -> bool:
    with _state_lock:
        if fp in _seen_messages:
            return True
        _seen_messages[fp] = now_ts
        if len(_seen_messages) > 6000:
            cutoff = now_ts - (2 * 86400)
            for k, ts in [item for item in _seen_messages.items() if item[1] < cutoff]:
                del _seen_messages[k]
        return False


def _get_api_sources() -> list[dict]:
    sources = []
    if SWITCHFY_API_KEY and SWITCHFY_API_BASE:
        sources.append({
            "id": "api1",
            "base": SWITCHFY_API_BASE,
            "key": SWITCHFY_API_KEY,
            "interval": POLL_INTERVAL,
            "delay": 0.0,
        })
    if API2_KEY and API2_BASE:
        sources.append({
            "id": "api2",
            "base": API2_BASE,
            "key": API2_KEY,
            "interval": API2_INTERVAL,
            "delay": min(7.0, API2_INTERVAL / 2),
        })
    return sources
    if API3_KEY and API3_BASE:
        sources.append({
            "id": "api3",
            "base": API3_BASE,
            "key": API3_KEY,
            "interval": API3_INTERVAL,
            "delay": min(10.0, (API3_INTERVAL / 3) * 2),
        })


def _fetch_api_source(src: dict, rate_limits: dict) -> list[dict]:
    sid = src["id"]
    now = time.monotonic()
    if now < rate_limits.get(sid, 0.0):
        return []

    start_date = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    r = _api_session.get(
        f"{src['base']}/messages",
        headers={"Authorization": f"Bearer {src['key']}", "Accept": "application/json"},
        params={"per_page": 200, "start_date": start_date},
        timeout=15,
    )
    if r.status_code == 429:
        retry_after = 15.0
        try:
            body = r.json()
            retry_after = float(
                body.get("retry_after")
                or body.get("error", {}).get("retry_after")
                or r.headers.get("Retry-After")
                or 15.0
            )
        except Exception:
            pass
        pause = min(max(retry_after, 15.0), 60.0)
        rate_limits[sid] = time.monotonic() + pause
        _log("API-429", f"[{sid}] Rate limit, pause {pause:.1f}s")
        return []
    r.raise_for_status()
    payload = r.json()
    if not isinstance(payload, dict) or not payload.get("success"):
        return []
    data = payload.get("data")
    return data if isinstance(data, list) else []


def _tg_updates_loop():
    global _tg_offset
    while True:
        if not BOT_TOKEN:
            time.sleep(5)
            continue
        try:
            r = _tg_session.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates",
                params={"offset": _tg_offset, "timeout": 20, "allowed_updates": '["message","callback_query"]'},
                timeout=26,
            )
            data = r.json()
            if data.get("ok"):
                for upd in data.get("result") or []:
                    _tg_offset = int(upd["update_id"]) + 1
                    _bg_executor.submit(_process_update, upd)
        except Exception as e:
            _log("TG-UPD-ERR", f"{e}")
            time.sleep(3)


def _api_poll_loop(src: dict, seed_existing: bool = True):
    sid = src["id"]
    interval = src["interval"]
    rate_limits = {}
    first_run = seed_existing
    _log("POLL", f"Started [{sid}] poller (interval={interval}s)")

    if src.get("delay", 0.0) > 0:
        time.sleep(src["delay"])

    while True:
        sleep_for = interval
        t0 = time.monotonic()
        try:
            items = _fetch_api_source(src, rate_limits)
            now_ts = time.time()
            if first_run:
                seeded = 0
                for m in items:
                    if isinstance(m, dict) and not _mark_and_check_seen(_api_fingerprint(sid, m), now_ts):
                        seeded += 1
                _log("POLL", f"[{sid}] Seeded {seeded} messages")
                first_run = False
            else:
                for m in reversed(items):
                    if not isinstance(m, dict):
                        continue
                    fp = _api_fingerprint(sid, m)
                    if _mark_and_check_seen(fp, now_ts):
                        continue
                    sender = str(m.get("source") or "-").strip()
                    recipient = str(m.get("number") or "-").strip()
                    sms_text = str(m.get("message") or "").strip()
                    otp = extract_otp(sms_text)
                    flag, _, region_code = detect_country_meta(recipient)
                    _log("OTP-IN", f"[{sid}] num={recipient} code={region_code} otp={otp}")
                    _route_otp_to_targets(otp, sender, flag, region_code, recipient, sms_text)
        except Exception as e:
            _log("POLL-ERR", f"[{sid}] {e}")
            sleep_for = max(interval, 15.0)

        elapsed = time.monotonic() - t0
        time.sleep(max(0.5, sleep_for - elapsed))


def ensure_workers_started():
    global _poller_started
    with _poller_guard:
        if not _poller_started:
            _load_catalog()
            sources = _get_api_sources()
            if not sources:
                _log("API-WARN", "Tidak ada API aktif (SWITCHFY_API_KEY / API2_KEY belum di-set)")
            for src in sources:
                threading.Thread(
                    target=_api_poll_loop,
                    args=(src,),
                    kwargs={"seed_existing": True},
                    daemon=True,
                ).start()
            threading.Thread(target=_tg_updates_loop, daemon=True).start()
            _poller_started = True


ensure_workers_started()


@app.route("/", methods=["GET"])
def index():
    ensure_workers_started()
    return jsonify({"status": "ok", "service": "SpiderAi.V2", "mode": "multi_api_manual_catalog"}), 200


if __name__ == "__main__":
    ensure_workers_started()
    app.run(host="0.0.0.0", port=PORT, debug=False)
