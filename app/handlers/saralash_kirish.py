"""Kompyuter brauzeridagi Saralash sahifasiga kirish: t.me/<bot>?start=srl_<kod> (faqat to'liq adminlar).

Sahifa (<manzil>/saralash) kod beradi, admin botda «Start» bosadi — sahifa o'zi ochiladi.
"""
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router()


@router.message(CommandStart(deep_link=True, magic=F.args.startswith("srl_")))
async def saralash_kirish(message: Message, command) -> None:
    from ..admin_roles import is_full_admin
    from ..webapp_saralash import approve_login

    if message.chat.type != "private" or not message.from_user:
        return
    if not is_full_admin(message.from_user.id):
        await message.answer("Bu havola faqat adminlar uchun.")
        return
    if approve_login((command.args or "")[4:], message.from_user.id):
        await message.answer("✅ Kompyuterdagi Saralash sahifasiga kirdingiz. Brauzerga qayting — sahifa o'zi ochiladi.")
    else:
        await message.answer("⏳ Bu kirish havolasi eskirgan. Brauzerdagi sahifani yangilab, «Telegram orqali kirish»ni qayta bosing.")
