"""Telegram 'Menu' tugmasidagi buyruqlar ro'yxati (har safar yozib o'tirmaslik uchun)."""
import logging

from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

log = logging.getLogger(__name__)

# Hamma uchun
COMMON = [
    BotCommand(command="start", description="🏠 Bosh menyu"),
    BotCommand(command="topshiriqlar", description="📋 Topshiriqlar"),
]
# Karvon testi hali o'quvchilarga ochilmagan bo'lsa, buyruq faqat bot egasining menyusida turadi
KARVON = BotCommand(command="test", description="🐪 Karvon testi (brauzerda)")
# Faqat adminlar uchun (ularning shaxsiy chatida)
ADMIN = COMMON + [
    BotCommand(command="admin", description="⚙️ Admin panel"),
    BotCommand(command="natijalar", description="📊 O'quvchilar natijasi"),
    BotCommand(command="ustoz", description="👨‍🏫 Ustoz paneli"),
    BotCommand(command="savol_sifati", description="🔎 Savollar sifati"),
    BotCommand(command="guruhlar", description="👥 Guruhlar"),
    BotCommand(command="limit", description="💳 Fan limiti va to'lovlar"),
]


async def install_commands(bot: Bot, admin_ids) -> str:
    """Xato bo'lsa bot to'xtamaydi; natija matni log uchun."""
    from .admin_roles import is_superadmin
    from .webapp_karvon import is_open

    try:
        karvon = [KARVON] if await is_open() else []
    except Exception as e:  # noqa: BLE001
        log.warning("karvon holati o'qilmadi: %s", e)
        karvon = []
    try:
        await bot.set_my_commands(COMMON + karvon, scope=BotCommandScopeDefault())
    except Exception as e:  # noqa: BLE001
        return f"umumiy ro'yxat xato: {e}"
    ok = 0
    for uid in sorted(admin_ids):
        try:
            await bot.set_my_commands(ADMIN + (karvon or ([KARVON] if is_superadmin(uid) else [])), scope=BotCommandScopeChat(chat_id=uid))
            ok += 1
        except Exception as e:  # noqa: BLE001
            log.warning("admin %s buyruqlari o'rnatilmadi: %s", uid, e)
    return f"umumiy={len(COMMON) + len(karvon)}, admin chatlari={ok}/{len(admin_ids)}"
