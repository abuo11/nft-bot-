import asyncpg

pool: asyncpg.Pool | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id BIGINT PRIMARY KEY, username TEXT, full_name TEXT, joined TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS emojis(key TEXT PRIMARY KEY, emoji_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS channels(
  id SERIAL PRIMARY KEY, chat_id TEXT NOT NULL, title TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS plans(
  id SERIAL PRIMARY KEY, months INT NOT NULL, price BIGINT NOT NULL, active BOOLEAN DEFAULT TRUE);
CREATE TABLE IF NOT EXISTS nfts(
  id SERIAL PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '',
  photo TEXT, price BIGINT NOT NULL, extra TEXT DEFAULT '',
  active BOOLEAN DEFAULT TRUE, sold BOOLEAN DEFAULT FALSE);
CREATE TABLE IF NOT EXISTS orders(
  id SERIAL PRIMARY KEY, user_id BIGINT NOT NULL, kind TEXT NOT NULL, item_id INT,
  title TEXT, target TEXT DEFAULT '', amount BIGINT NOT NULL, method TEXT DEFAULT '',
  receipt TEXT, status TEXT DEFAULT 'new', created TIMESTAMPTZ DEFAULT now());
ALTER TABLE nfts ADD COLUMN IF NOT EXISTS emoji_id TEXT;
ALTER TABLE nfts ADD COLUMN IF NOT EXISTS emoji_char TEXT;
"""

DEFAULT_SETTINGS = {
    "card_number": "8600 0000 0000 0000",
    "card_owner": "Ism Familiya",
    "click_info": "Click orqali: +998 90 000 00 00 (Ism Familiya)",
    "support": "@admin",
}


async def init(url: str):
    global pool
    # Alohida schema: boshqa botlar bilan umumiy bazada ham jadvallar to'qnashmaydi
    conn = await asyncpg.connect(url)
    await conn.execute("CREATE SCHEMA IF NOT EXISTS premium_nft")
    await conn.close()
    pool = await asyncpg.create_pool(
        url, min_size=1, max_size=5, server_settings={"search_path": "premium_nft"})
    async with pool.acquire() as c:
        await c.execute(SCHEMA)
        for k, v in DEFAULT_SETTINGS.items():
            await c.execute(
                "INSERT INTO settings(key,value) VALUES($1,$2) ON CONFLICT DO NOTHING", k, v)
        if not await c.fetchval("SELECT count(*) FROM plans"):
            # NAMUNA narxlar - admin paneldan o'zgartiring
            for months, price in ((3, 175000), (6, 235000), (12, 420000)):
                await c.execute("INSERT INTO plans(months,price) VALUES($1,$2)", months, price)


async def q(sql, *a):
    async with pool.acquire() as c:
        return await c.fetch(sql, *a)


async def q1(sql, *a):
    async with pool.acquire() as c:
        return await c.fetchrow(sql, *a)


async def qv(sql, *a):
    async with pool.acquire() as c:
        return await c.fetchval(sql, *a)


async def x(sql, *a):
    async with pool.acquire() as c:
        return await c.execute(sql, *a)


async def setting(key: str) -> str:
    return (await qv("SELECT value FROM settings WHERE key=$1", key)) or ""


async def set_setting(key: str, val: str):
    await x("INSERT INTO settings(key,value) VALUES($1,$2) "
            "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", key, val)
