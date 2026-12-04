from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery
from config import ADMIN_IDS
import db
from emojis import e
from services import missing_channels, sub_markup


class SubMW(BaseMiddleware):
    """Foydalanuvchini bazaga yozadi va majburiy obunani tekshiradi."""

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)
        await db.x(
            "INSERT INTO users(id,username,full_name) VALUES($1,$2,$3) "
            "ON CONFLICT (id) DO UPDATE SET username=EXCLUDED.username, full_name=EXCLUDED.full_name",
            user.id, user.username, user.full_name)
        if user.id in ADMIN_IDS:
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and event.data == "chk":
            return await handler(event, data)
        miss = await missing_channels(data["bot"], user.id)
        if not miss:
            return await handler(event, data)
        text = f"{e('warn')} <b>Botdan foydalanish uchun kanallarga obuna bo'ling:</b>"
        if isinstance(event, CallbackQuery):
            await event.message.answer(text, reply_markup=sub_markup(miss))
            await event.answer()
        else:
            await event.answer(text, reply_markup=sub_markup(miss))
