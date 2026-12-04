import asyncio
import re
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import ADMIN_IDS
import db
import emojis
from emojis import e
from keyboards import ib
from services import money, esc, show, order_text, order_kb, send_order

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))

KINDS = {"gift": "Telegram NFT sovg'a", "username": "NFT username", "ton": "TON NFT",
         "tggift": "Gift (oddiy sovg'a, cheksiz)"}
EXTRA_HINT = {"tggift": "Qo'shimcha ma'lumot", "gift": "Sovg'a havolasi (t.me/nft/...)", "username": "Username (masalan @abu)",
              "ton": "NFT manzili yoki havolasi"}
SETTINGS = {"card_number": "Karta raqami", "card_owner": "Karta egasi",
            "click_info": "Click ma'lumoti", "support": "Aloqa (support)"}


class A(StatesGroup):
    plan_months = State()
    plan_price = State()
    plan_edit = State()
    nft_title = State()
    nft_emoji = State()
    nft_desc = State()
    nft_photo = State()
    nft_price = State()
    nft_extra = State()
    nft_edit = State()
    setv = State()
    emoji = State()
    chan = State()
    bc = State()


def num(t: str):
    d = re.sub(r"\D", "", t or "")
    return int(d) if d else None


def back_row(b, to="a:home"):
    b.row(ib("Orqaga", "back", callback_data=to))


def panel_kb():
    b = InlineKeyboardBuilder()
    b.row(ib("Buyurtmalar", "box", callback_data="a:orders"),
          ib("Statistika", "stats", callback_data="a:stats"))
    b.row(ib("Premium narxlari", "premium", callback_data="a:plans"),
          ib("NFT boshqaruv", "nft", callback_data="a:nfts"))
    b.row(ib("Sozlamalar", "admin", callback_data="a:set"),
          ib("Premium emoji", "star", callback_data="a:emoji"))
    b.row(ib("Majburiy obuna", "link", callback_data="a:chans"),
          ib("Xabar yuborish", "send", callback_data="a:bc"))
    return b.as_markup()


@router.message(Command("admin"))
async def admin(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(f"{e('admin')} <b>Admin panel</b>", reply_markup=panel_kb())


@router.message(Command("cancel"))
async def cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(f"{e('no')} Bekor qilindi. /admin")


@router.callback_query(F.data == "a:home")
async def home(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(c, f"{e('admin')} <b>Admin panel</b>", panel_kb())
    await c.answer()


# ---------- Buyurtmalar ----------
@router.callback_query(F.data == "a:orders")
async def orders(c: CallbackQuery, bot: Bot):
    rows = await db.q("SELECT id FROM orders WHERE status IN ('checking','paid') "
                      "ORDER BY id LIMIT 10")
    if not rows:
        return await c.answer("Kutilayotgan buyurtma yo'q", show_alert=True)
    await c.answer()
    for r in rows:
        await send_order(bot, c.from_user.id, r["id"])


@router.callback_query(F.data.startswith("ao:"))
async def order_action(c: CallbackQuery, bot: Bot):
    _, oid, act = c.data.split(":")
    oid = int(oid)
    o = await db.q1("SELECT * FROM orders WHERE id=$1", oid)
    if not o:
        return await c.answer("Topilmadi", show_alert=True)
    st = o["status"]
    if act == "paid" and st == "checking":
        new, msg = "paid", (f"{e('ok')} <b>Buyurtma #{oid}: to'lov tasdiqlandi!</b>\n"
                            f"Tez orada yetkazib beramiz.")
    elif act == "done" and st in ("checking", "paid"):
        new, msg = "done", f"{e('done')} <b>Buyurtma #{oid} bajarildi!</b> Xaridingiz uchun rahmat."
    elif act == "no" and st in ("checking", "paid"):
        new, msg = "rejected", (f"{e('no')} <b>Buyurtma #{oid} rad etildi.</b>\n"
                                f"Savollar uchun: {esc(await db.setting('support'))}")
    else:
        return await c.answer("Bu buyurtma allaqachon ishlangan", show_alert=True)
    await db.x("UPDATE orders SET status=$1 WHERE id=$2", new, oid)
    if new == "done" and o["kind"] == "nft":
        await db.x("UPDATE nfts SET sold=TRUE WHERE id=$1 AND kind<>'tggift'", o["item_id"])
    o = await db.q1("SELECT * FROM orders WHERE id=$1", oid)
    u = await db.q1("SELECT * FROM users WHERE id=$1", o["user_id"])
    try:
        if c.message.text:
            await c.message.edit_text(order_text(o, u), reply_markup=order_kb(o))
        else:
            await c.message.edit_caption(caption=order_text(o, u), reply_markup=order_kb(o))
    except Exception:
        pass
    try:
        await bot.send_message(o["user_id"], msg)
    except Exception:
        pass
    await c.answer("Bajarildi")


# ---------- Statistika ----------
@router.callback_query(F.data == "a:stats")
async def stats(c: CallbackQuery):
    users = await db.qv("SELECT count(*) FROM users")
    rows = await db.q("SELECT status, count(*) n, coalesce(sum(amount),0) s FROM orders GROUP BY status")
    text = f"{e('stats')} <b>Statistika</b>\n\n{e('user')} Foydalanuvchilar: <b>{users}</b>\n\n"
    for r in rows:
        text += f"{r['status']}: <b>{r['n']}</b> ta ({money(r['s'])})\n"
    b = InlineKeyboardBuilder()
    back_row(b)
    await show(c, text, b.as_markup())
    await c.answer()


# ---------- Premium narxlari ----------
@router.callback_query(F.data == "a:plans")
async def plans(c: CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    for p in await db.q("SELECT * FROM plans ORDER BY months"):
        b.row(ib(f"{p['months']} oy - {money(p['price'])}", "premium", callback_data=f"ap:{p['id']}"))
    b.row(ib("Reja qo'shish", "ok", callback_data="ap_add"))
    back_row(b)
    await show(c, f"{e('premium')} <b>Premium rejalari</b>", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("ap:"))
async def plan_view(c: CallbackQuery):
    pid = int(c.data[3:])
    p = await db.q1("SELECT * FROM plans WHERE id=$1", pid)
    if not p:
        return await c.answer("Topilmadi", show_alert=True)
    b = InlineKeyboardBuilder()
    b.row(ib("Narxni o'zgartirish", "money", callback_data=f"ape:{pid}"),
          ib("O'chirish", "no", callback_data=f"apd:{pid}"))
    back_row(b, "a:plans")
    await show(c, f"{e('premium')} {p['months']} oy - <b>{money(p['price'])}</b>", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("apd:"))
async def plan_del(c: CallbackQuery, state: FSMContext):
    await db.x("DELETE FROM plans WHERE id=$1", int(c.data[4:]))
    await plans(c, state)


@router.callback_query(F.data.startswith("ape:"))
async def plan_edit(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.plan_edit)
    await state.update_data(pid=int(c.data[4:]))
    await c.message.answer("Yangi narxni yozing (so'mda). Bekor qilish: /cancel")
    await c.answer()


@router.callback_query(F.data == "ap_add")
async def plan_add(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.plan_months)
    await c.message.answer("Necha oylik? (masalan 3). Bekor qilish: /cancel")
    await c.answer()


# ---------- NFT boshqaruv ----------
@router.callback_query(F.data == "a:nfts")
async def nfts(c: CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    for n in await db.q("SELECT * FROM nfts ORDER BY id DESC LIMIT 30"):
        mark = "SOTILGAN " if n["sold"] else ("" if n["active"] else "OFF ")
        b.row(ib(f"{mark}[{n['kind']}] {n['title']} - {money(n['price'])}", "nft",
                 callback_data=f"an:{n['id']}"))
    b.row(ib("NFT qo'shish", "ok", callback_data="an_add"))
    back_row(b)
    await show(c, f"{e('nft')} <b>NFT boshqaruv</b>", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("an:"))
async def nft_view(c: CallbackQuery):
    nid = int(c.data[3:])
    n = await db.q1("SELECT * FROM nfts WHERE id=$1", nid)
    if not n:
        return await c.answer("Topilmadi", show_alert=True)
    b = InlineKeyboardBuilder()
    b.row(ib("Narxi", "money", callback_data=f"ane:{nid}"),
          ib("Yoqish/o'chirish", "check", callback_data=f"ant:{nid}"))
    b.row(ib("Sotilgan/sotilmagan", "done", callback_data=f"ans:{nid}"),
          ib("Butunlay o'chirish", "no", callback_data=f"and:{nid}"))
    back_row(b, "a:nfts")
    text = (f"{e('nft')} <b>{esc(n['title'])}</b> ({n['kind']})\n{n['description'] or ''}\n"
            f"{n['extra'] or ''}\n{money(n['price'])}\n"
            f"Faol: {n['active']} | Sotilgan: {n['sold']}")
    await show(c, text, b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith(("ant:", "ans:", "and:")))
async def nft_toggle(c: CallbackQuery, state: FSMContext):
    act, nid = c.data[:3], int(c.data[4:])
    if act == "ant":
        await db.x("UPDATE nfts SET active = NOT active WHERE id=$1", nid)
    elif act == "ans":
        await db.x("UPDATE nfts SET sold = NOT sold WHERE id=$1", nid)
    else:
        await db.x("DELETE FROM nfts WHERE id=$1", nid)
    await nfts(c, state)


@router.callback_query(F.data.startswith("ane:"))
async def nft_edit(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.nft_edit)
    await state.update_data(nid=int(c.data[4:]))
    await c.message.answer("Yangi narxni yozing (so'mda). Bekor qilish: /cancel")
    await c.answer()


@router.callback_query(F.data == "an_add")
async def nft_add(c: CallbackQuery):
    b = InlineKeyboardBuilder()
    for k, name in KINDS.items():
        b.row(ib(name, "nft", callback_data=f"ank:{k}"))
    back_row(b, "a:nfts")
    await show(c, "NFT turini tanlang:", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("ank:"))
async def nft_kind(c: CallbackQuery, state: FSMContext):
    await state.set_data({"kind": c.data[4:]})
    await state.set_state(A.nft_title)
    await c.message.answer("NFT nomini yozing. Bekor qilish: /cancel")
    await c.answer()


# ---------- Sozlamalar ----------
@router.callback_query(F.data == "a:set")
async def settings(c: CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    text = f"{e('admin')} <b>Sozlamalar</b>\n\n"
    for k, label in SETTINGS.items():
        text += f"<b>{label}:</b> {esc(await db.setting(k))}\n"
        b.row(ib(label, "admin", callback_data=f"as:{k}"))
    back_row(b)
    await show(c, text, b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("as:"))
async def set_pick(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.setv)
    await state.update_data(key=c.data[3:])
    await c.message.answer(f"<b>{SETTINGS[c.data[3:]]}</b> uchun yangi qiymatni yozing. /cancel")
    await c.answer()


# ---------- Premium emoji ----------
@router.callback_query(F.data == "a:emoji")
async def emoji_menu(c: CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    row = []
    for k, fb in emojis.DEFAULTS.items():
        mark = "✔" if emojis.eid(k) else ""
        row.append(ib(f"{fb} {k}{mark}", callback_data=f"ae:{k}"))
        if len(row) == 3:
            b.row(*row)
            row = []
    if row:
        b.row(*row)
    back_row(b)
    await show(c, f"{e('star')} <b>Premium emoji</b>\n\nO'zgartirmoqchi bo'lgan emojini tanlang. "
                  f"Keyin shu emoji o'rniga <b>premium emoji</b> yuboring (yoki uning ID sini). "
                  f"O'chirish uchun: <code>-</code>", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("ae:"))
async def emoji_pick(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.emoji)
    await state.update_data(key=c.data[3:])
    await c.message.answer(f"<b>{c.data[3:]}</b> uchun premium emoji yuboring. /cancel")
    await c.answer()


# ---------- Majburiy obuna ----------
@router.callback_query(F.data == "a:chans")
async def chans(c: CallbackQuery, state: FSMContext):
    await state.clear()
    b = InlineKeyboardBuilder()
    for ch in await db.q("SELECT * FROM channels ORDER BY id"):
        b.row(ib(f"O'chirish: {ch['chat_id']}", "no", callback_data=f"acd:{ch['id']}"))
    b.row(ib("Kanal qo'shish", "ok", callback_data="a:chan_add"))
    back_row(b)
    await show(c, f"{e('link')} <b>Majburiy obuna kanallari</b>\n"
                  f"Bot kanalda admin bo'lishi kerak.", b.as_markup())
    await c.answer()


@router.callback_query(F.data.startswith("acd:"))
async def chan_del(c: CallbackQuery, state: FSMContext):
    await db.x("DELETE FROM channels WHERE id=$1", int(c.data[4:]))
    await chans(c, state)


@router.callback_query(F.data == "a:chan_add")
async def chan_add(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.chan)
    await c.message.answer("Kanal @username ini yuboring (masalan @kanalim). /cancel")
    await c.answer()


# ---------- Xabar yuborish ----------
@router.callback_query(F.data == "a:bc")
async def bc_start(c: CallbackQuery, state: FSMContext):
    await state.set_state(A.bc)
    await c.message.answer("Hammaga yuboriladigan xabarni yuboring (matn/rasm/video). /cancel")
    await c.answer()


# ================= State handlerlar (komandalardan keyin) =================
@router.message(A.plan_months)
async def s_plan_months(m: Message, state: FSMContext):
    n = num(m.text)
    if not n:
        return await m.answer("Raqam yozing")
    await state.update_data(months=n)
    await state.set_state(A.plan_price)
    await m.answer("Narxini yozing (so'mda):")


@router.message(A.plan_price)
async def s_plan_price(m: Message, state: FSMContext):
    n, d = num(m.text), await state.get_data()
    if not n:
        return await m.answer("Raqam yozing")
    await db.x("INSERT INTO plans(months,price) VALUES($1,$2)", d["months"], n)
    await state.clear()
    await m.answer(f"{e('ok')} Qo'shildi. /admin")


@router.message(A.plan_edit)
async def s_plan_edit(m: Message, state: FSMContext):
    n, d = num(m.text), await state.get_data()
    if not n:
        return await m.answer("Raqam yozing")
    await db.x("UPDATE plans SET price=$1 WHERE id=$2", n, d["pid"])
    await state.clear()
    await m.answer(f"{e('ok')} Narx yangilandi. /admin")


async def add_nft(d: dict, extra: str):
    await db.x(
        "INSERT INTO nfts(kind,title,description,photo,price,extra,emoji_id,emoji_char) "
        "VALUES($1,$2,$3,$4,$5,$6,$7,$8)",
        d["kind"], d["title"], d.get("desc", ""), d.get("photo"), d["price"], extra,
        d.get("emoji_id"), d.get("emoji_char"))


@router.message(A.nft_title)
async def s_nft_title(m: Message, state: FSMContext):
    await state.update_data(title=(m.text or "").strip())
    d = await state.get_data()
    if d["kind"] == "tggift":
        await state.set_state(A.nft_emoji)
        return await m.answer("Gift emojisini yuboring (premium emoji bo'lsa premium ko'rinadi):")
    await state.set_state(A.nft_desc)
    await m.answer("Tavsif yozing (yoki <code>-</code>). Premium emoji ishlatsangiz bo'ladi:")


@router.message(A.nft_emoji)
async def s_nft_emoji(m: Message, state: FSMContext):
    ent = next((en for en in (m.entities or []) if en.type == "custom_emoji"), None)
    if ent:
        eid, ch = ent.custom_emoji_id, ent.extract_from(m.text)
    else:
        eid, ch = None, (m.text or "").strip()[:8]
    if not ch:
        return await m.answer("Emoji yuboring")
    await state.update_data(emoji_id=eid, emoji_char=ch, desc="", photo=None)
    await state.set_state(A.nft_price)
    await m.answer("Narxini yozing (so'mda):")


@router.message(A.nft_desc)
async def s_nft_desc(m: Message, state: FSMContext):
    t = (m.html_text or "").strip()
    await state.update_data(desc="" if t == "-" else t)
    await state.set_state(A.nft_photo)
    await m.answer("Rasm yuboring (yoki <code>-</code>):")


@router.message(A.nft_photo)
async def s_nft_photo(m: Message, state: FSMContext):
    if m.photo:
        await state.update_data(photo=m.photo[-1].file_id)
    elif (m.text or "").strip() == "-":
        await state.update_data(photo=None)
    else:
        return await m.answer("Rasm yuboring yoki - yozing")
    await state.set_state(A.nft_price)
    await m.answer("Narxini yozing (so'mda):")


@router.message(A.nft_price)
async def s_nft_price(m: Message, state: FSMContext):
    n = num(m.text)
    if not n:
        return await m.answer("Raqam yozing")
    await state.update_data(price=n)
    d = await state.get_data()
    if d["kind"] == "tggift":
        await add_nft(d, "")
        await state.clear()
        return await m.answer(f"{e('ok')} Gift qo'shildi. /admin")
    await state.set_state(A.nft_extra)
    await m.answer(f"{EXTRA_HINT[d['kind']]} yuboring (yoki <code>-</code>):")


@router.message(A.nft_extra)
async def s_nft_extra(m: Message, state: FSMContext):
    d, t = await state.get_data(), (m.html_text or "").strip()
    await add_nft(d, "" if t == "-" else t)
    await state.clear()
    await m.answer(f"{e('ok')} NFT qo'shildi. /admin")


@router.message(A.nft_edit)
async def s_nft_edit(m: Message, state: FSMContext):
    n, d = num(m.text), await state.get_data()
    if not n:
        return await m.answer("Raqam yozing")
    await db.x("UPDATE nfts SET price=$1 WHERE id=$2", n, d["nid"])
    await state.clear()
    await m.answer(f"{e('ok')} Narx yangilandi. /admin")


@router.message(A.setv)
async def s_setv(m: Message, state: FSMContext):
    d = await state.get_data()
    await db.set_setting(d["key"], (m.text or "").strip())
    await state.clear()
    await m.answer(f"{e('ok')} Saqlandi. /admin")


@router.message(A.emoji)
async def s_emoji(m: Message, state: FSMContext):
    d = await state.get_data()
    key, t = d["key"], (m.text or "").strip()
    if t == "-":
        await db.x("DELETE FROM emojis WHERE key=$1", key)
    else:
        i = next((en.custom_emoji_id for en in (m.entities or []) if en.type == "custom_emoji"), None)
        if not i and t.isdigit():
            i = t
        if not i:
            return await m.answer("Premium emoji yuboring (yoki raqamli ID). /cancel")
        await db.x("INSERT INTO emojis(key,emoji_id) VALUES($1,$2) "
                   "ON CONFLICT (key) DO UPDATE SET emoji_id=EXCLUDED.emoji_id", key, i)
    await emojis.load()
    await state.clear()
    await m.answer(f"{e('ok')} Saqlandi. /admin")


@router.message(A.chan)
async def s_chan(m: Message, state: FSMContext, bot: Bot):
    t = (m.text or "").strip()
    if not re.fullmatch(r"@[A-Za-z0-9_]{4,32}", t):
        return await m.answer("Format: @kanalim")
    try:
        chat = await bot.get_chat(t)
        title = chat.title or t
    except Exception:
        return await m.answer("Kanal topilmadi yoki bot u yerda admin emas.")
    await db.x("INSERT INTO channels(chat_id,title,url) VALUES($1,$2,$3)",
               t, title, f"https://t.me/{t[1:]}")
    await state.clear()
    await m.answer(f"{e('ok')} Qo'shildi. /admin")


@router.message(A.bc)
async def s_bc(m: Message, state: FSMContext, bot: Bot):
    await state.clear()
    ok = fail = 0
    for r in await db.q("SELECT id FROM users"):
        try:
            await bot.copy_message(r["id"], m.chat.id, m.message_id)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await m.answer(f"{e('send')} Yuborildi: {ok}, xato: {fail}")
