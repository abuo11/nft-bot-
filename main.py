import asyncio
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

import db
import emojis
from config import BOT_TOKEN, DATABASE_URL, PORT, ADMIN_IDS
from middlewares import SubMW
from handlers import admin, user


async def health_server():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="ok"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()


async def main():
    logging.basicConfig(level=logging.INFO)
    if not BOT_TOKEN or not DATABASE_URL:
        raise SystemExit("BOT_TOKEN va DATABASE_URL kerak")
    if not ADMIN_IDS:
        logging.warning("ADMIN_IDS bo'sh - admin panel ishlamaydi")
    await db.init(DATABASE_URL)
    await emojis.load()

    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(SubMW())
    dp.callback_query.outer_middleware(SubMW())
    dp.include_router(admin.router)
    dp.include_router(user.router)

    await health_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
