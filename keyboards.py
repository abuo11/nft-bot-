from aiogram.types import (InlineKeyboardButton as IB, KeyboardButton as KB,
                           ReplyKeyboardMarkup)
import emojis


def ib(text: str, key: str | None = None, **kw) -> IB:
    """Inline tugma: premium emoji bo'lsa ikonka, bo'lmasa oddiy emoji."""
    if key:
        i = emojis.eid(key)
        if i:
            return IB(text=text, icon_custom_emoji_id=i, **kw)
        return IB(text=f"{emojis.DEFAULTS[key]} {text}", **kw)
    return IB(text=text, **kw)


def kb(text: str, key: str) -> KB:
    i = emojis.eid(key)
    if i:
        return KB(text=text, icon_custom_emoji_id=i)
    return KB(text=f"{emojis.DEFAULTS[key]} {text}")


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[kb("Premium", "premium"), kb("NFT", "nft")],
                  [kb("Gift", "gift"), kb("Buyurtmalarim", "box")],
                  [kb("Aloqa", "phone")]],
        resize_keyboard=True)
