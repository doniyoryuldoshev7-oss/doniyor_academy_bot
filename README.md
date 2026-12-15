# Doniyor Academy bot

Tarix fanidan test, imtihon va takrorlash uchun Telegram bot va veb-ilova (Telegram Mini App).
Bot va veb-ilova bitta jarayonda ishlaydi: Python, aiogram 3, aiohttp, SQLAlchemy 2 (async), PostgreSQL.

Batafsil qoidalar va arxitektura: [CLAUDE.md](CLAUDE.md).

## Ishga tushirish (Railway)

- Loyiha `unique-cooperation`, servis `doniyor_academy_bot`, start buyrug'i `python -u -m app`.
- `master` tarmog'iga push bo'lsa, Railway o'zi deploy qiladi.
- Sozlamalar faqat Railway Variables'da: `BOT_TOKEN`, `DATABASE_URL`, `ADMIN_IDS`, `WEB_APP_URL`,
  ixtiyoriy `SUPERADMIN_IDS`, `ARCHIVE_CHAT_ID`, `SMART_REVIEW_ENABLED`, `GEMINI_API_KEY`, `BACKUP_*`.
  Token va kalitlar kodga yozilmaydi.
- Bot webhook orqali ishlaydi (`/telegram/webhook`), veb-ilova `/app`, holat tekshiruvi `/health`.

## Zaxira

Har kuni 03:00 da (Toshkent) butun baza adminlarga Telegram orqali yuboriladi; qo'lda: `/zaxira`.
Tiklash: `tools/db_tiklash.py`.

## Tekshiruv

```bash
pip install -r requirements.txt pytest
python -m pytest -q tests          # bazali testlar uchun TEST_DATABASE_URL kerak
```

GitHub'da har PR va `master` ga push avtomatik tekshiriladi (`.github/workflows/tekshiruv.yml`).
