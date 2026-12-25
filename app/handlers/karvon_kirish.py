"""Brauzerdagi «Karvon testi» sahifasiga kirish: /test buyrug'i va t.me/<bot>?start=kar_<kod>."""
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from ..db import SessionLocal
from ..models import User

router = Router()


async def _allowed(message: Message) -> bool:
    if message.chat.type != "private" or not message.from_user:
        return False
    async with SessionLocal() as s:
        u = await s.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if u is None or u.registration_status != "approved":
        await message.answer("Avval ro'yxatdan o'ting: /start bosing. Keyin sahifadagi tugmani qayta bosasiz.")
        return False
    if u.is_blocked:
        await message.answer("Sizga kirish cheklangan.")
        return False
    return True


@router.message(CommandStart(deep_link=True, magic=F.args.startswith("kar_")))
async def karvon_kirish(message: Message, command) -> None:
    from ..webapp_karvon import approve_login

    if not await _allowed(message):
        return
    if approve_login((command.args or "")[4:], message.from_user.id):
        await message.answer("✅ Karvon testi sahifasiga kirdingiz. Brauzerga qayting, sahifa o'zi ochiladi.")
    else:
        await message.answer("⏳ Bu kirish havolasi eskirgan. Brauzerdagi sahifada «Telegram orqali kirish»ni qayta bosing.")


@router.message(Command("test"))
async def karvon_havola(message: Message) -> None:
    from ..webapp_karvon import page_url

    if not await _allowed(message):
        return
    url = page_url(message.from_user.id)
    if not url or not url.startswith("https://"):
        await message.answer("Sahifa manzili sozlanmagan.")
        return
    await message.answer(
        "🐪 <b>Karvon testi</b>\n\nTest brauzerda ochiladi: tarixiy xarita, moslashtirish, ketma-ketlik va 50/50 yordami bilan.\n"
        f"Kompyuterda ishlash uchun brauzerga yozing: {url.split('?')[0]}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐪 Brauzerda ochish", url=url)]]),
    )
