# Premium + NFT Telegram bot

aiogram 3 + PostgreSQL (asyncpg). Mini App yo'q, hammasi bot ichida.

## Bo'limlar
- Premium: 3/6/12 oy, o'ziga yoki boshqa @username'ga
- NFT: Telegram NFT sovg'alari, NFT usernamelar, TON NFT (hamyon manzili so'raladi)
- To'lov: Karta yoki Click (chek rasmini yuborish), admin tasdiqlaydi
- Admin panel: /admin (buyurtmalar, Premium narxlari, NFT, sozlamalar, premium emoji, majburiy obuna, statistika, xabar yuborish)

## Ishga tushirish
1. @BotFather'dan token oling.
2. Render'da New > Blueprint orqali repo'ni ulang (render.yaml tayyor) yoki qo'lda Web Service + PostgreSQL yarating.
3. Environment: BOT_TOKEN, ADMIN_IDS (vergul bilan), DATABASE_URL.
4. Botga /admin yozing va sozlang: karta raqami, Click ma'lumoti, support, narxlar, NFT'lar.

## Premium emoji
- /admin > Premium emoji > kerakli kalitni tanlang > premium emoji yuboring.
- Xabar va tugmalarda ishlashi uchun bot egasida Telegram Premium bo'lishi kerak
  (yoki bot Fragment'da qo'shimcha username sotib olgan bo'lishi kerak).
- ID qo'yilmasa, oddiy emoji ko'rinadi.

## Eslatmalar
- Boshlang'ich Premium narxlari NAMUNA, admin paneldan o'zgartiring.
- Click avtomatik tasdiqlash (merchant API) kiritilmagan: to'lov chek orqali qo'lda tasdiqlanadi.
- NFT/Premium yetkazib berish admin tomonidan qo'lda bajariladi, so'ng "Bajarildi" bosiladi.
- Render'ning bepul web servisi uxlab qoladi, polling to'xtamasligi uchun pullik reja tanlang.
