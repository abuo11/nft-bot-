"""Premium emoji: ID lar bazada saqlanadi, admin paneldan o'zgaradi.
ID yo'q bo'lsa oddiy emoji ishlatiladi."""
import db

DEFAULTS = {
    "star": "⭐", "premium": "💎", "gift": "🎁", "nft": "🖼", "tag": "🏷", "wallet": "👛",
    "ok": "✅", "no": "❌", "money": "💰", "card": "💳", "click": "🔵", "box": "📦",
    "phone": "☎️", "user": "👤", "back": "⬅️", "warn": "⚠️", "fire": "🔥", "time": "⏳",
    "admin": "🛠", "stats": "📊", "send": "📢", "link": "🔗", "done": "🎉", "check": "🔎",
}
cache: dict[str, str] = {}


async def load():
    cache.clear()
    for r in await db.q("SELECT key, emoji_id FROM emojis"):
        cache[r["key"]] = r["emoji_id"]


def eid(key: str):
    return cache.get(key)


def e(key: str) -> str:
    """Xabar matni (HTML) uchun emoji."""
    fb = DEFAULTS.get(key, "•")
    i = cache.get(key)
    return f'<tg-emoji emoji-id="{i}">{fb}</tg-emoji>' if i else fb
