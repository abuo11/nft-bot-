import html
import logging
from aiogram import Bot
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from config import ADMIN_IDS
import db
from emojis import e
from keyboards import ib


def money(n) -> str:
    return f"{int(n):,}".replace(",", " ") + " so'm"


def esc(s) -> str:
    return html.escape(str(s or ""))


def status_label(s: str) -> str:
    return {
        "new": f"{e('time')} To'lov kutilmoqda",
        "checking": f"{e('check')} Tekshirilmoqda",
        "paid": f"{e('ok')} To'lov tasdiqlandi",
        "done": f"{e('done')} Bajarildi",
        "rejected": f"{e('no')} Rad etildi",
        "cancelled": f"{e('no')} Bekor qilindi",
    }.get(s, s)


async def show(c: CallbackQuery, text: str, kb=None):
    """Xabarni tahrirlaydi; rasmli xabar bo'lsa o'chirib qayta yuboradi."""
    try:
        if c.message.photo or c.message.document:
            raise ValueError
        await c.message.edit_text(text, reply_markup=kb)
    except Exception:
        try:
            await c.message.delete()
        except Exception:
            pass
        await c.message.answer(text, reply_markup=kb)


async def missing_channels(bot: Bot, uid: int):
    miss = []
    for ch in await db.q("SELECT * FROM channels ORDER BY id"):
        try:
            m = await bot.get_chat_member(ch["chat_id"], uid)
            if m.status in ("left", "kicked"):
                miss.append(ch)
        except Exception:
            pass  # bot kanalda admin emas - o'tkazib yuboramiz
    return miss


def sub_markup(miss):
    b = InlineKeyboardBuilder()
    for ch in miss:
        b.row(ib(ch["title"] or ch["chat_id"], "link", url=ch["url"]))
    b.row(ib("Tekshirish", "ok", callback_data="chk"))
    return b.as_markup()


def order_text(o, u) -> str:
    name = esc(u["full_name"]) if u else str(o["user_id"])
    uname = f" (@{esc(u['username'])})" if u and u["username"] else ""
    return (
        f"{e('box')} <b>Buyurtma #{o['id']}</b>\n"
        f"{e('user')} <a href=\"tg://user?id={o['user_id']}\">{name}</a>{uname} | <code>{o['user_id']}</code>\n"
        f"{e('premium')} {esc(o['title'])}\n"
        f"{e('send')} Qabul qiluvchi: <code>{esc(o['target'])}</code>\n"
        f"{e('money')} Summa: <b>{money(o['amount'])}</b>\n"
        f"{e('card')} Usul: {esc(o['method'])}\n"
        f"Holat: {status_label(o['status'])}")


def order_kb(o):
    b = InlineKeyboardBuilder()
    if o["status"] == "checking":
        b.row(ib("To'lov keldi", "ok", callback_data=f"ao:{o['id']}:paid"),
              ib("Rad etish", "no", callback_data=f"ao:{o['id']}:no"))
        b.row(ib("Darhol bajarildi", "done", callback_data=f"ao:{o['id']}:done"))
    elif o["status"] == "paid":
        b.row(ib("Bajarildi", "done", callback_data=f"ao:{o['id']}:done"),
              ib("Rad etish", "no", callback_data=f"ao:{o['id']}:no"))
    return b.as_markup() if o["status"] in ("checking", "paid") else None


async def send_order(bot: Bot, chat_id: int, oid: int):
    o = await db.q1("SELECT * FROM orders WHERE id=$1", oid)
    u = await db.q1("SELECT * FROM users WHERE id=$1", o["user_id"])
    text, kb = order_text(o, u), order_kb(o)
    if o["receipt"]:
        t, fid = o["receipt"].split(":", 1)
        if t == "photo":
            return await bot.send_photo(chat_id, fid, caption=text, reply_markup=kb)
        return await bot.send_document(chat_id, fid, caption=text, reply_markup=kb)
    await bot.send_message(chat_id, text, reply_markup=kb)


async def notify_admins(bot: Bot, oid: int):
    for a in ADMIN_IDS:
        try:
            await send_order(bot, a, oid)
        except Exception as ex:
            logging.warning("admin %s ga yuborilmadi: %s", a, ex)
