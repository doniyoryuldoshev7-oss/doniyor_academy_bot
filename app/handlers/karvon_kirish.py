"""Brauzerdagi «Karvon testi» sahifasiga kirish: /test buyrug'i va t.me/<bot>?start=kar_<kod>."""
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from ..admin_roles import is_superadmin
from ..db import SessionLocal
from ..models import User
from ..webapp_karvon import is_open, set_open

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
    from ..webapp_karvon import CLOSED, can_use

    if not await can_use(message.from_user.id):
        await message.answer(CLOSED)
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
    rows = [[InlineKeyboardButton(text="🐪 Brauzerda ochish", url=url)]]
    holat = ""
    if is_superadmin(message.from_user.id):
        on = await is_open()
        holat = "\n\n👥 Hozir hamma o'quvchilarga ochiq." if on else "\n\n🔒 Hozir faqat sizga ochiq, o'quvchilar ko'rmaydi."
        rows.append([InlineKeyboardButton(text="🔒 O'quvchilardan yopish" if on else "👥 O'quvchilarga ochish",
                                          callback_data=f"karvon:sora:{0 if on else 1}")])
    await message.answer(
        "🐪 <b>Karvon testi</b>\n\nTest brauzerda ochiladi: tarixiy xarita, moslashtirish, ketma-ketlik va 50/50 yordami bilan.\n"
        f"Kompyuterda ishlash uchun brauzerga yozing: {url.split('?')[0]}{holat}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.regexp(r"^karvon:(sora|ha|yoq):[01]$"))
async def karvon_ochish(call: CallbackQuery) -> None:
    """O'quvchilarga ochish/yopish: faqat bot egasi, tasdiqlash bilan."""
    from ..bot_commands import install_commands
    from ..config import settings

    if not is_superadmin(call.from_user.id):
        await call.answer("Bu tugma faqat bot egasi uchun.", show_alert=True)
        return
    _, step, val = call.data.split(":")
    on = val == "1"
    if step == "sora":
        await call.message.answer(
            "Karvon testi hamma o'quvchilarga ochilsinmi?" if on else "Karvon testi o'quvchilardan yopilsinmi? Natijalar saqlanib qoladi.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="✅ Ha", callback_data=f"karvon:ha:{val}"),
                InlineKeyboardButton(text="Yo'q", callback_data=f"karvon:yoq:{val}")]]))
    elif step == "yoq":
        await call.message.edit_text("Hech narsa o'zgarmadi.")
    else:
        await set_open(on)
        await call.message.edit_text("👥 Karvon testi hamma o'quvchilarga ochildi." if on else "🔒 Karvon testi yopildi, endi faqat sizga ko'rinadi.")
        await install_commands(call.bot, settings.admins)
    await call.answer()
