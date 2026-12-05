"""Ism-familiya va guruhni keyinroq to'g'rilatish.

Joylashuvi: app/services/ism_tekshir.py

O'quvchi ro'yxatdan o'tishda xohlaganicha yozadi va botdan darhol
foydalanadi. Keyinroq, botdan foydalanayotgan paytida, bot unga
«Iltimos, ismingiz, familiyangiz va guruhingizni to'g'ri kiriting»
xabarini yuboradi. O'quvchi «Ha, to'g'ri» ni bossa (ma'lumoti qat'iy
tekshiruvdan o'tsa) yoki ma'lumotini qayta kiritsa, eslatma to'xtaydi.

Xabar test yoki boshqa jarayon o'rtasida chiqmaydi: faqat o'quvchi
hech qanday jarayonda bo'lmaganda, bot javob bergandan keyin chiqadi.

Sozlamalar (ixtiyoriy, Railway Variables):
  NAME_CHECK_ENABLED=1         0 qilinsa eslatma o'chadi
  NAME_CHECK_DELAY_HOURS=1     ro'yxatdan o'tgandan necha soat keyin birinchi marta
  NAME_CHECK_EVERY_HOURS=20    javob bermasa, necha soatda bir qayta eslatadi
  NAME_CHECK_MAX=14            bir o'quvchiga eng ko'pi bilan nechta eslatma

Bir martalik o'tish (bot ishga tushganda, OCHIQ_KEY belgisi bilan):
  * hozir tasdiqlangan o'quvchilar ismi ustoz tomonidan tekshirilgan deb
    belgilanadi (ularga eslatma bormaydi);
  * tasdiq kutayotgan / rad etilgan / bloklangan o'quvchilar ochiladi
    (to'liq foydalanadi) va ularga keyinroq eslatma boradi.
"""

from __future__ import annotations

import html
import json
import logging
import os
import time
from datetime import datetime, timedelta

from aiogram import BaseMiddleware, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select, text

from ..config import settings
from ..db import SessionLocal, engine
from ..models import User
from .kv import kv_get, kv_set

log = logging.getLogger(__name__)

router = Router()

OCHIQ_KEY = "ochiq_royxat_v1"

_table_ready = False
_confirmed: set[int] = set()          # telegram_id: eslatma kerak emas
_next_check: dict[int, float] = {}    # telegram_id -> monotonic vaqt


def _enabled() -> bool:
    return os.getenv("NAME_CHECK_ENABLED", "1").strip().lower() not in {"0", "false", "no"}


def _int_env(name: str, default: int, low: int, high: int) -> int:
    try:
        return min(high, max(low, int(os.getenv(name, str(default)))))
    except ValueError:
        return default


# ---------------------------------------------------------------
#  Jadval
# ---------------------------------------------------------------
async def _ensure_table() -> None:
    global _table_ready
    if _table_ready:
        return
    async with engine.begin() as conn:
        await conn.execute(text(
            "CREATE TABLE IF NOT EXISTS name_checks ("
            "telegram_id BIGINT PRIMARY KEY, "
            "confirmed INTEGER NOT NULL DEFAULT 0, "
            "prompts INTEGER NOT NULL DEFAULT 0, "
            "last_prompt TEXT)"
        ))
    _table_ready = True


async def _get(tid: int) -> tuple[int, int, datetime | None] | None:
    await _ensure_table()
    async with engine.connect() as conn:
        row = (await conn.execute(
            text("SELECT confirmed, prompts, last_prompt FROM name_checks WHERE telegram_id = :t"),
            {"t": int(tid)},
        )).fetchone()
    if row is None:
        return None
    try:
        last = datetime.fromisoformat(row[2]) if row[2] else None
    except ValueError:
        last = None
    return int(row[0]), int(row[1]), last


async def set_confirmed(tid: int, value: bool) -> None:
    """value=True: ma'lumoti to'g'ri, eslatma kerak emas.
    value=False: qaytadan so'ralsin (hisob noldan boshlanadi)."""
    await _ensure_table()
    async with engine.begin() as conn:
        await conn.execute(text(
            "INSERT INTO name_checks (telegram_id, confirmed, prompts, last_prompt) "
            "VALUES (:t, :c, 0, NULL) "
            "ON CONFLICT (telegram_id) DO UPDATE SET "
            "confirmed = excluded.confirmed, prompts = 0, last_prompt = NULL"
        ), {"t": int(tid), "c": 1 if value else 0})
    _next_check.pop(int(tid), None)
    if value:
        _confirmed.add(int(tid))
    else:
        _confirmed.discard(int(tid))


async def _mark_prompted(tid: int, prompts: int) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(
            "INSERT INTO name_checks (telegram_id, confirmed, prompts, last_prompt) "
            "VALUES (:t, 0, :p, :l) "
            "ON CONFLICT (telegram_id) DO UPDATE SET "
            "prompts = excluded.prompts, last_prompt = excluded.last_prompt"
        ), {"t": int(tid), "p": prompts, "l": datetime.utcnow().isoformat()})


# ---------------------------------------------------------------
#  Bir martalik: cheklangan o'quvchilarni ochish
# ---------------------------------------------------------------
async def open_all_once(bot) -> dict | None:
    """Faqat bir marta ishlaydi (OCHIQ_KEY). Natija adminlarga yuboriladi."""
    try:
        if await kv_get(OCHIQ_KEY):
            return None
    except Exception:
        log.exception("Ochiq ro'yxat belgisi o'qilmadi")
        return None

    await _ensure_table()
    admins = set(settings.admins)

    async with SessionLocal() as s:
        users = (await s.scalars(select(User))).all()
        approved, opened, unblocked = [], [], []
        for u in users:
            if u.telegram_id in admins:
                continue
            if u.registration_status == "approved" and not u.is_blocked:
                approved.append(u.telegram_id)
                continue
            if u.registration_status != "approved":
                opened.append((u.telegram_id, u.registration_status))
                u.registration_status = "approved"
            if u.is_blocked:
                unblocked.append(u.telegram_id)
                u.is_blocked = False
        await s.commit()

    # Ustoz oldin tasdiqlaganlar: ismi tekshirilgan
    async with engine.begin() as conn:
        for tid in approved:
            await conn.execute(text(
                "INSERT INTO name_checks (telegram_id, confirmed, prompts, last_prompt) "
                "VALUES (:t, 1, 0, NULL) ON CONFLICT (telegram_id) DO NOTHING"
            ), {"t": int(tid)})

    # Kim ochilgani yozib qo'yiladi (kerak bo'lsa qayta bloklash uchun)
    await kv_set(OCHIQ_KEY + "_log", json.dumps(
        {"opened": opened, "unblocked": unblocked, "at": datetime.utcnow().isoformat()}
    )[:20000])
    await kv_set(OCHIQ_KEY, datetime.utcnow().isoformat())

    result = {"approved": len(approved), "opened": len(opened), "unblocked": len(unblocked)}
    log.info("Ochiq ro'yxat: %s", result)

    if opened or unblocked:
        try:
            from .admin_ogoh import notify_admins
            await notify_admins(
                bot,
                "🔓 <b>Cheklovlar olib tashlandi</b>\n\n"
                f"Tasdiq kutayotgan / rad etilgan o'quvchilar ochildi: <b>{len(opened)}</b>\n"
                f"Blokdan chiqarilganlar: <b>{len(unblocked)}</b>\n\n"
                "Endi ular botdan to'liq foydalanadi. Keyinroq bot ulardan ism, familiya "
                "va guruhini to'g'ri kiritishni so'raydi.",
                "ochiq_royxat",
                cooldown=0,
            )
        except Exception:
            pass
    return result


# ---------------------------------------------------------------
#  Eslatma xabari
# ---------------------------------------------------------------
def fix_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✏️ Ism, familiya, guruhni kiritish", callback_data="rgc:fix"),
    ]])


def _prompt_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Ism, familiya, guruhni kiritish", callback_data="rgc:fix")],
        [InlineKeyboardButton(text="✅ Hammasi to'g'ri", callback_data="rgc:ok")],
    ])


def _prompt_text(user) -> str:
    e = html.escape
    return (
        "📝 <b>Iltimos, ismingizni to'g'ri kiriting.</b>\n\n"
        "Ismingizni, familiyangizni va guruhingizni kiriting: ustoz sizni tanib olishi "
        "uchun ular to'g'ri yozilgan bo'lishi kerak.\n\n"
        "Hozir botda shunday yozilgan:\n"
        f"👤 Ism-familiya: <b>{e(user.full_name or '-')}</b>\n"
        f"👥 Guruh: <b>{e(user.group_name or '-')}</b>\n\n"
        "🔒 Ismingiz va natijalaringizni reytingda boshqa o'quvchilar ko'ra olmaydi."
    )


def _chat_is_private(event) -> bool:
    msg = event if isinstance(event, Message) else getattr(event, "message", None)
    chat = getattr(msg, "chat", None)
    return chat is not None and chat.type == "private"


async def _maybe_prompt(event, data) -> None:
    if not _enabled():
        return
    tg = getattr(event, "from_user", None)
    if tg is None or tg.id in settings.admins or tg.id in _confirmed:
        return
    if not _chat_is_private(event):
        return
    if isinstance(event, CallbackQuery) and (event.data or "").startswith(("rgc:", "rg:", "profil:", "start:")):
        return

    now_m = time.monotonic()
    if _next_check.get(tg.id, 0) > now_m:
        return

    # O'quvchi biror jarayonda (test, ro'yxatdan o'tish...) bo'lsa, xalaqit bermaymiz
    state: FSMContext | None = data.get("state")
    if state is not None and await state.get_state():
        _next_check[tg.id] = now_m + 60
        return

    # Bazaga har bosishda bormaslik uchun: keyingi tekshiruv 10 daqiqadan keyin
    _next_check[tg.id] = now_m + 600

    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == tg.id))
    if user is None or user.is_blocked or user.registration_status != "approved":
        return

    from ..handlers.start import registration_complete
    if not registration_complete(user):
        return  # to'liq bo'lmagan profillarga profil_eslatma o'zi yozadi

    row = await _get(tg.id)
    confirmed, prompts, last = row if row else (0, 0, None)
    if confirmed:
        _confirmed.add(tg.id)
        return

    now = datetime.utcnow()
    delay = timedelta(hours=_int_env("NAME_CHECK_DELAY_HOURS", 1, 0, 720))
    if user.created_at and now - user.created_at < delay:
        return
    if prompts >= _int_env("NAME_CHECK_MAX", 14, 1, 200):
        return
    if last is not None and now - last < timedelta(hours=_int_env("NAME_CHECK_EVERY_HOURS", 20, 1, 720)):
        return

    bot = data.get("bot") or getattr(event, "bot", None)
    await bot.send_message(tg.id, _prompt_text(user), reply_markup=_prompt_kb())
    await _mark_prompted(tg.id, prompts + 1)


class NameCheckMiddleware(BaseMiddleware):
    """Bot javob bergandan keyin, kerak bo'lsa, eslatma yuboradi."""

    async def __call__(self, handler, event, data):
        result = await handler(event, data)
        try:
            await _maybe_prompt(event, data)
        except Exception:
            log.exception("Ism tekshiruvi eslatmasi yuborilmadi")
        return result


# ---------------------------------------------------------------
#  Tugmalar
# ---------------------------------------------------------------
@router.callback_query(F.data == "rgc:ok")
async def on_ok(c: CallbackQuery, state: FSMContext):
    from ..handlers.royxat import begin, stored_ok

    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
    if user is None:
        await c.answer("Avval /start ni bosing.", show_alert=True)
        return

    if not stored_ok(user):
        await c.answer(
            "Ismingiz, familiyangiz yoki guruhingizda xato bor. Iltimos, to'g'ri kiriting.",
            show_alert=True,
        )
        if not await state.get_state():
            try:
                await c.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass
            await begin(c.message, state, strict=True)
        return

    await set_confirmed(c.from_user.id, True)
    await c.answer("Rahmat! ✅")
    try:
        await c.message.edit_text(
            "✅ <b>Rahmat!</b> Ma'lumotlaringiz tasdiqlandi:\n"
            f"👤 {html.escape(user.full_name or '-')}\n"
            f"👥 {html.escape(user.group_name or '-')}"
        )
    except Exception:
        pass


@router.callback_query(F.data == "rgc:fix")
async def on_fix(c: CallbackQuery, state: FSMContext):
    from ..handlers.royxat import begin

    current = await state.get_state()
    # Boshqa jarayon (masalan, test) yo'qolib ketmasin
    if current and not str(current).startswith(("RegistrationState", "Royxat")):
        await c.answer("Avval joriy amalni tugating, so'ng shu tugmani qayta bosing.", show_alert=True)
        return

    await c.answer()
    try:
        await c.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await begin(c.message, state, strict=True)
