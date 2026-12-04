import html
import re
from aiogram import Router, F, Bot
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

import db
from emojis import e
from keyboards import ib, main_menu
from services import (money, esc, show, status_label, missing_channels, sub_markup,
                      notify_admins)

router = Router()

KIND_NAME = {"gift": "Telegram NFT sovg'alari", "username": "NFT username", "ton": "TON NFT",
             "tggift": "Gift"}
KIND_EMO = {"gift": "gift", "username": "tag", "ton": "wallet", "tggift": "gift"}
NFT_KINDS = ("gift", "username", "ton")


class Buy(StatesGroup):
    target = State()
    receipt = State()


def btn(label: str):
    return F.text.func(lambda t: t.strip().endswith(label))


def self_target(u) -> str:
    return f"@{u.username}" if u.username else f"id:{u.id}"


def summary(d: dict) -> str:
    s = f"{e('box')} <b>{esc(d['title'])}</b>\n{e('money')} Narxi: <b>{money(d['amount'])}</b>"
    if d.get("target"):
        label = "TON hamyon" if d.get("flow") == "wallet" else "Qabul qiluvchi"
        s += f"\n{e('user')} {label}: <code>{esc(d['target'])}</code>"
    return s


async def reply(ev, text, kb=None):
    if isinstance(ev, CallbackQuery):
        await show(ev, text, kb)
        await ev.answer()
    else:
        await ev.answer(text, reply_markup=kb)


async def ask_who(ev, d):
    b = InlineKeyboardBuilder()
    b.row(ib("O'zimga", "user", callback_data="who:self"),
          ib("Boshqa akkauntga", "send", callback_data="who:other"))
    b.row(ib("Bekor qilish", "no", callback_data="oc:0"))
    await reply(ev, f"{summary(d)}\n\nKimga olmoqchisiz?", b.as_markup())


async def ask_method(ev, state: FSMContext):
    d = await state.get_data()
    b = InlineKeyboardBuilder()
    b.row(ib("Karta orqali", "card", callback_data="pm:card"),
          ib("Click orqali", "click", callback_data="pm:click"))
    b.row(ib("Bekor qilish", "no", callback_data="oc:0"))
    await reply(ev, f"{summary(d)}\n\nTo'lov usulini tanlang:", b.as_markup())


# ---------------- Boshlash / menyu ----------------
@router.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(
        f"{e('star')} <b>Xush kelibsiz, {html.escape(m.from_user.full_name)}!</b>\n\n"
        f"{e('premium')} Telegram Premium sotib oling\n"
        f"{e('nft')} NFT sovg'alar, NFT usernamelar va TON NFT\n\n"
        f"Quyidagi menyudan tanlang {e('fire')}",
        reply_markup=main_menu())


@router.callback_query(F.data == "chk")
async def check_sub(c: CallbackQuery, bot: Bot):
    miss = await missing_channels(bot, c.from_user.id)
    if miss:
        return await c.answer("Hali hamma kanalga obuna bo'lmadingiz", show_alert=True)
    try:
        await c.message.delete()
    except Exception:
        pass
    await c.message.answer(f"{e('ok')} Rahmat! Endi botdan foydalanishingiz mumkin.",
                           reply_markup=main_menu())
    await c.answer()


@router.message(btn("Aloqa"))
async def contact(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(f"{e('phone')} Savollar uchun: {esc(await db.setting('support'))}")


@router.message(btn("Buyurtmalarim"))
async def my_orders(m: Message, state: FSMContext):
    await state.clear()
    rows = await db.q("SELECT * FROM orders WHERE user_id=$1 ORDER BY id DESC LIMIT 10",
                      m.from_user.id)
    if not rows:
        return await m.answer(f"{e('box')} Hozircha buyurtmalaringiz yo'q.")
    text = f"{e('box')} <b>So'nggi buyurtmalaringiz</b>\n\n"
    for o in rows:
        text += f"<b>#{o['id']}</b> {esc(o['title'])}\n{money(o['amount'])} | {status_label(o['status'])}\n\n"
    await m.answer(text)


# ---------------- Premium ----------------
@router.message(btn("Premium"))
async def premium(m: Message, state: FSMContext):
    await state.clear()
    plans = await db.q("SELECT * FROM plans WHERE active ORDER BY months")
    if not plans:
        return await m.answer(f"{e('warn')} Hozircha Premium rejalari mavjud emas.")
    b = InlineKeyboardBuilder()
    for p in plans:
        b.row(ib(f"{p['months']} oy - {money(p['price'])}", "premium",
                 callback_data=f"prem:{p['id']}"))
    await m.answer(f"{e('premium')} <b>Telegram Premium</b>\n\nMuddatni tanlang:",
                   reply_markup=b.as_markup())


@router.callback_query(F.data.startswith("prem:"))
async def prem_pick(c: CallbackQuery, state: FSMContext):
    p = await db.q1("SELECT * FROM plans WHERE id=$1 AND active", int(c.data[5:]))
    if not p:
        return await c.answer("Reja topilmadi", show_alert=True)
    d = {"kind": "premium", "item_id": p["id"], "amount": p["price"],
         "title": f"Telegram Premium - {p['months']} oy"}
    await state.set_data(d)
    await ask_who(c, d)


@router.callback_query(F.data == "who:self")
async def who_self(c: CallbackQuery, state: FSMContext):
    await state.update_data(target=self_target(c.from_user), flow="user")
    await ask_method(c, state)


@router.callback_query(F.data == "who:other")
async def who_other(c: CallbackQuery, state: FSMContext):
    await state.update_data(flow="user")
    await state.set_state(Buy.target)
    await reply(c, f"{e('send')} Qabul qiluvchining <b>@username</b> ini yuboring:")


# ---------------- NFT ----------------
@router.message(btn("NFT"))
async def nft_menu(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(f"{e('nft')} <b>NFT bo'limi</b>\n\nTurini tanlang:", reply_markup=nft_kinds())


def nft_kinds():
    b = InlineKeyboardBuilder()
    for k in NFT_KINDS:
        b.row(ib(KIND_NAME[k], KIND_EMO[k], callback_data=f"nk:{k}"))
    return b.as_markup()


@router.callback_query(F.data == "nk:home")
async def nft_home(c: CallbackQuery):
    await reply(c, f"{e('nft')} <b>NFT bo'limi</b>\n\nTurini tanlang:", nft_kinds())


async def kind_list(kind: str):
    items = await db.q("SELECT * FROM nfts WHERE kind=$1 AND active AND NOT sold "
                       "ORDER BY id DESC LIMIT 30", kind)
    b = InlineKeyboardBuilder()
    for n in items:
        label = f"{n['title']} - {money(n['price'])}"
        if n["emoji_id"]:
            b.row(InlineKeyboardButton(text=label, icon_custom_emoji_id=n["emoji_id"],
                                       callback_data=f"ni:{n['id']}"))
        elif n["emoji_char"]:
            b.row(InlineKeyboardButton(text=f"{n['emoji_char']} {label}",
                                       callback_data=f"ni:{n['id']}"))
        else:
            b.row(ib(label, KIND_EMO[kind], callback_data=f"ni:{n['id']}"))
    if kind != "tggift":
        b.row(ib("Orqaga", "back", callback_data="nk:home"))
    text = f"{e(KIND_EMO[kind])} <b>{KIND_NAME[kind]}</b>\n\n" + (
        "Birini tanlang:" if items else "Hozircha mavjud emas.")
    return text, b.as_markup()


@router.message(btn("Gift"))
async def gift_menu(m: Message, state: FSMContext):
    await state.clear()
    text, kb = await kind_list("tggift")
    await m.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("nk:"))
async def nft_list(c: CallbackQuery):
    text, kb = await kind_list(c.data[3:])
    await reply(c, text, kb)


@router.callback_query(F.data.startswith("ni:"))
async def nft_card(c: CallbackQuery):
    n = await db.q1("SELECT * FROM nfts WHERE id=$1 AND active AND NOT sold", int(c.data[3:]))
    if not n:
        return await c.answer("Bu NFT endi mavjud emas", show_alert=True)
    if n["emoji_id"]:
        icon = f'<tg-emoji emoji-id="{n["emoji_id"]}">{esc(n["emoji_char"] or "🎁")}</tg-emoji>'
    elif n["emoji_char"]:
        icon = esc(n["emoji_char"])
    else:
        icon = e(KIND_EMO[n["kind"]])
    cap = f"{icon} <b>{esc(n['title'])}</b>\n"
    if n["description"]:
        cap += f"\n{n['description']}\n"
    if n["extra"]:
        cap += f"\n{e('link')} {n['extra']}\n"
    cap += f"\n{e('money')} Narxi: <b>{money(n['price'])}</b>"
    b = InlineKeyboardBuilder()
    b.row(ib("Sotib olish", "money", callback_data=f"nb:{n['id']}"))
    b.row(ib("Orqaga", "back", callback_data=f"nk:{n['kind']}"))
    if n["photo"]:
        try:
            await c.message.delete()
        except Exception:
            pass
        await c.message.answer_photo(n["photo"], caption=cap, reply_markup=b.as_markup())
        await c.answer()
    else:
        await reply(c, cap, b.as_markup())


@router.callback_query(F.data.startswith("nb:"))
async def nft_buy(c: CallbackQuery, state: FSMContext):
    n = await db.q1("SELECT * FROM nfts WHERE id=$1 AND active AND NOT sold", int(c.data[3:]))
    if not n:
        return await c.answer("Bu NFT endi mavjud emas", show_alert=True)
    d = {"kind": "nft", "nft_kind": n["kind"], "item_id": n["id"], "amount": n["price"],
         "title": f"{KIND_NAME[n['kind']]}: {n['title']}"}
    await state.set_data(d)
    if n["kind"] in ("gift", "tggift"):
        await ask_who(c, d)
    elif n["kind"] == "username":
        await state.update_data(target=self_target(c.from_user), flow="user")
        await ask_method(c, state)
    else:  # ton
        await state.update_data(flow="wallet")
        await state.set_state(Buy.target)
        await reply(c, f"{e('wallet')} NFT yuboriladigan <b>TON hamyon manzilingizni</b> yuboring:")


# ---------------- To'lov ----------------
@router.callback_query(F.data.startswith("oc:"))
async def cancel_order(c: CallbackQuery, state: FSMContext):
    oid = int(c.data[3:])
    if oid:
        await db.x("UPDATE orders SET status='cancelled' WHERE id=$1 AND user_id=$2 "
                   "AND status='new'", oid, c.from_user.id)
    await state.clear()
    await reply(c, f"{e('no')} Bekor qilindi.")


@router.callback_query(F.data.in_({"pm:card", "pm:click"}))
async def pay(c: CallbackQuery, state: FSMContext):
    if await state.get_state() == Buy.receipt.state:
        return await c.answer("Avval chekni yuboring", show_alert=True)
    d = await state.get_data()
    if not d.get("title") or not d.get("target"):
        return await c.answer("Seans tugadi, qaytadan boshlang", show_alert=True)
    method = "Karta" if c.data == "pm:card" else "Click"
    oid = await db.qv(
        "INSERT INTO orders(user_id,kind,item_id,title,target,amount,method) "
        "VALUES($1,$2,$3,$4,$5,$6,$7) RETURNING id",
        c.from_user.id, d["kind"], d["item_id"], d["title"], d["target"], d["amount"], method)
    await state.update_data(order_id=oid)
    await state.set_state(Buy.receipt)
    if method == "Karta":
        info = (f"{e('card')} Karta: <code>{esc(await db.setting('card_number'))}</code>\n"
                f"{e('user')} Egasi: {esc(await db.setting('card_owner'))}")
    else:
        info = f"{e('click')} {esc(await db.setting('click_info'))}"
    b = InlineKeyboardBuilder()
    b.row(ib("Bekor qilish", "no", callback_data=f"oc:{oid}"))
    await reply(
        c,
        f"{e('ok')} <b>Buyurtma #{oid} yaratildi</b>\n\n{summary(d)}\n\n{info}\n\n"
        f"{e('money')} <b>{money(d['amount'])}</b> to'lang va <b>chek (skrinshot) rasmini</b> shu yerga yuboring.",
        b.as_markup())


# State bilan ishlaydigan handlerlar menyu tugmalaridan KEYIN turishi shart
@router.message(Buy.target, F.text)
async def got_target(m: Message, state: FSMContext):
    d = await state.get_data()
    t = m.text.strip()
    if d.get("flow") == "wallet":
        if not re.fullmatch(r"[A-Za-z0-9_\-]{40,70}", t):
            return await m.answer(f"{e('warn')} TON manzil noto'g'ri. Qaytadan yuboring:")
        target = t
    else:
        if not re.fullmatch(r"@?[A-Za-z0-9_]{5,32}", t):
            return await m.answer(f"{e('warn')} Username noto'g'ri. Masalan: @username")
        target = "@" + t.lstrip("@")
    await state.update_data(target=target)
    await state.set_state(None)
    await ask_method(m, state)


@router.message(Buy.receipt, F.photo | F.document)
async def got_receipt(m: Message, state: FSMContext, bot: Bot):
    d = await state.get_data()
    rec = f"photo:{m.photo[-1].file_id}" if m.photo else f"doc:{m.document.file_id}"
    n = await db.qv(
        "UPDATE orders SET receipt=$1, status='checking' WHERE id=$2 AND user_id=$3 "
        "AND status='new' RETURNING id", rec, d.get("order_id"), m.from_user.id)
    await state.clear()
    if not n:
        return await m.answer(f"{e('warn')} Buyurtma topilmadi yoki bekor qilingan.",
                              reply_markup=main_menu())
    await m.answer(f"{e('check')} <b>Chek qabul qilindi!</b>\nBuyurtma #{n} tekshirilmoqda. "
                   f"Natija haqida xabar beramiz.", reply_markup=main_menu())
    await notify_admins(bot, n)


@router.message(Buy.receipt)
async def receipt_bad(m: Message):
    await m.answer(f"{e('warn')} Iltimos, to'lov chekining <b>rasmini</b> yuboring.")
