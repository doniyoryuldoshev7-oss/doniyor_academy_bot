"""Fan testlari uchun limit: o'quvchi to'lov cheki yuboradi, admin tasdiqlaydi.

Joylashuvi: app/handlers/limit.py  (mantiq: app/services/limit.py)

O'quvchi:  📚 Fanlar -> 🔒 fan -> «💳 Limit sotib olish» -> chek rasmi -> admin ✅ -> fan N kunga ochiladi.
Admin:     /limit -> yoqish/o'chirish, karta, narx, muddat, kutilayotgan cheklar.
           Foydalanuvchi kartasi -> «🎟 Limitlar» -> fan ochish (naqd to'lov) yoki limitni olib tashlash.
"""

from __future__ import annotations

import asyncio
import html
import logging

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from ..admin_roles import is_full_admin
from ..config import settings
from ..db import SessionLocal
from ..models import Subject, User
from ..services import limit as L
from ..tartib import skey
from ..tg_retry import retry as _tg_retry

log = logging.getLogger(__name__)
router = Router()


class LimitState(StatesGroup):
    receipt = State()
    card = State()
    price = State()
    days = State()


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d)] for t, d in rows])


async def _show(c: CallbackQuery, text: str, kb: InlineKeyboardMarkup) -> None:
    try:
        if c.message.photo or c.message.document:
            await c.message.delete()
            await c.message.answer(text, reply_markup=kb)
        else:
            await c.message.edit_text(text, reply_markup=kb)
    except Exception:
        await c.message.answer(text, reply_markup=kb)


# ===============================================================
#  O'quvchi tomoni
# ===============================================================
async def buy_view(tg_id: int, sid: int):
    """«Limit sotib olish» ekrani (matn, tugmalar)."""
    st = await L.settings_get()
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
        user = await s.scalar(select(User).where(User.telegram_id == tg_id))
    if sub is None or user is None:
        return "Fan topilmadi.", _kb([("⬅️ Orqaga", "subjects")])
    name = html.escape(sub.name)
    until = (await L.access_map(user.id)).get(sid)
    head = f"🔒 <b>{name}</b>\n\n"
    if until:
        head = f"✅ <b>{name}</b>\n\nLimitingiz faol: <b>{L.fmt_local(until)}</b> gacha.\nYana to'lasangiz, muddat shu sanadan keyin uzayadi.\n\n"
    else:
        head += "Bu fan testlaridan foydalanish uchun limit kerak.\n\n"
    if await L.pending_for(user.id, sid):
        return (
            head + "⏳ Chekingiz adminga yuborilgan va tekshirilmoqda. Tasdiqlangach, sizga xabar keladi.",
            _kb([("⬅️ Fanlar", "subjects"), ("🏠 Bosh menyu", "home")]),
        )
    if not st["card"]:
        return (
            head + "To'lov hali sozlanmagan. Iltimos, ustoz bilan bog'laning.",
            _kb([("⬅️ Fanlar", "subjects"), ("🏠 Bosh menyu", "home")]),
        )
    owner = f"\n👤 {html.escape(st['owner'])}" if st["owner"] else ""
    text = (
        head
        + f"💰 Narxi: <b>{L.money(st['price'])}</b> — <b>{st['days']} kun</b>\n\n"
        "<b>Qanday to'lanadi:</b>\n"
        f"1) Shu kartaga {L.money(st['price'])} o'tkazing:\n"
        f"💳 <code>{st['card']}</code>{owner}\n"
        "2) To'lov chekining rasmini (skrinshot) pastdagi tugma orqali yuboring.\n"
        "3) Admin tasdiqlagach, fan ochiladi va sizga xabar keladi."
    )
    return text, _kb([("📸 Chekni yuborish", f"lim:send:{sid}"), ("⬅️ Fanlar", "subjects"), ("🏠 Bosh menyu", "home")])


@router.callback_query(F.data.startswith("lim:buy:"))
async def buy(c: CallbackQuery, state: FSMContext):
    await state.clear()
    sid = int(c.data.split(":")[2])
    text, kb = await buy_view(c.from_user.id, sid)
    await _show(c, text, kb)
    await c.answer()


@router.callback_query(F.data.startswith("lim:send:"))
async def send_ask(c: CallbackQuery, state: FSMContext):
    sid = int(c.data.split(":")[2])
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
    if sub is None:
        await c.answer("Fan topilmadi.", show_alert=True)
        return
    await state.set_state(LimitState.receipt)
    await state.update_data(lim_sid=sid)
    await _show(
        c,
        f"📸 <b>{html.escape(sub.name)}</b>\n\nTo'lov chekining rasmini (skrinshot) shu yerga yuboring.",
        _kb([("❌ Bekor qilish", f"lim:buy:{sid}")]),
    )
    await c.answer()


@router.message(StateFilter(LimitState.receipt), F.photo | F.document)
async def got_receipt(m: Message, state: FSMContext):
    data = await state.get_data()
    sid = data.get("lim_sid")
    if m.document and not (
        (m.document.mime_type or "").startswith("image/") or m.document.mime_type == "application/pdf"
    ):
        await m.answer("Iltimos, chekning rasmini yoki PDF faylini yuboring.")
        return
    await state.clear()
    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == m.from_user.id))
        sub = await s.get(Subject, sid) if sid else None
    if user is None or sub is None:
        await m.answer("Xatolik: fan topilmadi. /start bosing.")
        return
    if await L.pending_for(user.id, sub.id):
        await m.answer("Bu fan uchun chekingiz allaqachon tekshirilmoqda. Admin javobini kuting.")
        return
    st = await L.settings_get()
    is_doc = m.photo is None or not m.photo
    file_id = m.document.file_id if is_doc else m.photo[-1].file_id
    pid = await L.create_request(user.id, sub.id, st["price"], st["days"], file_id, is_doc)
    sent = await send_to_admins(m.bot, pid)
    await m.answer(
        "✅ Chekingiz adminga yuborildi.\n\nTasdiqlangach, <b>"
        + html.escape(sub.name)
        + f"</b> fani {st['days']} kunga ochiladi va sizga xabar keladi.",
        reply_markup=_kb([("📚 Fanlar", "subjects"), ("🏠 Bosh menyu", "home")]),
    )
    if not sent:
        log.warning("limit: chek #%s hech bir adminga yetmadi", pid)


@router.message(StateFilter(LimitState.receipt))
async def receipt_other(m: Message, state: FSMContext):
    if m.text and m.text.startswith("/"):
        await state.clear()
        return  # buyruq: holatdan chiqadi (keyingi bosishda odatdagidek ishlaydi)
    data = await state.get_data()
    sid = data.get("lim_sid")
    await m.answer(
        "Iltimos, to'lov chekining <b>rasmini</b> yuboring.",
        reply_markup=_kb([("❌ Bekor qilish", f"lim:buy:{sid}")]),
    )


# ===============================================================
#  Admin: chekni tasdiqlash
# ===============================================================
def _decide_kb(pid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"lim:ok:{pid}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"lim:no:{pid}"),
    ]])


async def send_to_admins(bot, pid: int, only: int | None = None) -> int:
    """Chekni adminlarga (yoki faqat `only` ga) tugmalar bilan yuboradi. Qaytaradi: nechta adminga yetdi."""
    p, user, sub = await L.get_request(pid)
    if p is None or user is None or sub is None:
        return 0
    caption = L.admin_card_text(p, user, sub)
    kb = _decide_kb(pid)
    ok = 0
    for aid in ([only] if only else sorted(settings.admins)):
        try:
            if p.file_id and p.is_document:
                await _tg_retry(lambda: bot.send_document(aid, p.file_id, caption=caption, reply_markup=kb), tries=3)
            elif p.file_id:
                await _tg_retry(lambda: bot.send_photo(aid, p.file_id, caption=caption, reply_markup=kb), tries=3)
            else:
                await _tg_retry(lambda: bot.send_message(aid, caption, reply_markup=kb), tries=3)
            ok += 1
        except Exception:
            log.exception("limit: chek adminga yuborilmadi (%s)", aid)
    return ok


async def notify_student(bot, user: User, sub: Subject, approved: bool, until=None) -> None:
    if approved:
        text = (
            f"✅ To'lovingiz tasdiqlandi!\n\n📚 <b>{html.escape(sub.name)}</b> fani testlari "
            f"<b>{L.fmt_local(until)}</b> gacha ochiq."
        )
        kb = _kb([(f"📚 {sub.name}"[:60], f"sub:{sub.id}")])
    else:
        text = (
            f"❌ <b>{html.escape(sub.name)}</b> fani uchun yuborgan chekingiz tasdiqlanmadi.\n\n"
            "Pul kartaga tushmagan yoki chek noaniq bo'lishi mumkin. Chekni qayta yuboring yoki ustoz bilan bog'laning."
        )
        kb = _kb([("💳 Qayta yuborish", f"lim:buy:{sub.id}")])
    try:
        await _tg_retry(lambda: bot.send_message(user.telegram_id, text, reply_markup=kb), tries=3)
    except Exception:
        log.exception("limit: o'quvchiga xabar yetmadi (%s)", user.telegram_id)


@router.callback_query(F.data.regexp(r"^lim:(ok|no):\d+$"))
async def decide(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        await c.answer("Bu faqat adminlar uchun.", show_alert=True)
        return
    _, act, pid = c.data.split(":")
    approve = act == "ok"
    status, user, sub, until = await L.decide(int(pid), approve, c.from_user.id)
    if status == "missing":
        await c.answer("Chek topilmadi.", show_alert=True)
        return
    if status == "done":
        word = "tasdiqlangan" if until == "approved" else "rad etilgan"
        await c.answer(f"Bu chek allaqachon {word}.", show_alert=True)
        try:
            await c.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        return
    if user is not None and sub is not None:
        await notify_student(c.bot, user, sub, approve, until)
    who = html.escape(c.from_user.full_name or "admin")
    tail = (
        f"\n\n✅ <b>Tasdiqlandi</b> ({who}). Limit: {L.fmt_local(until)} gacha."
        if approve else f"\n\n❌ <b>Rad etildi</b> ({who})."
    )
    try:
        base = c.message.html_text or c.message.caption or ""
        if c.message.photo or c.message.document:
            await c.message.edit_caption(caption=(base + tail)[:1024], reply_markup=None)
        else:
            await c.message.edit_text(base + tail, reply_markup=None)
    except Exception:
        pass
    await c.answer("Tasdiqlandi ✅" if approve else "Rad etildi")


# ===============================================================
#  Admin: /limit sozlamalari
# ===============================================================
async def panel_view():
    st = await L.settings_get()
    pend = len(await L.pending_list(100))
    owner = f" ({html.escape(st['owner'])})" if st["owner"] else ""
    text = (
        "💳 <b>Fan testlari limiti</b>\n\n"
        f"Holat: <b>{'🟢 Yoqilgan' if st['on'] else '⚪️ O‘chiq (hamma fanlar bepul)'}</b>\n"
        f"Karta: <code>{st['card'] or 'kiritilmagan'}</code>{owner}\n"
        f"Narx: <b>{L.money(st['price'])}</b>\n"
        f"Muddat: <b>{st['days']} kun</b>\n"
        f"Tekshirilmagan cheklar: <b>{pend}</b>\n\n"
        "Har bir fan alohida to'lanadi. Adminlar, savol qo'shuvchilar va ustozlar limitsiz. "
        "Ustoz bergan topshiriq mavzusi limitsiz ochiladi."
    )
    rows = [
        ("⚪️ O'chirish" if st["on"] else "🟢 Yoqish", "lim:a:toggle"),
        ("💳 Karta raqami", "lim:a:card"),
        ("💰 Narx", "lim:a:price"),
        ("📅 Muddat (kun)", "lim:a:days"),
        (f"📥 Tekshirilmagan cheklar ({pend})", "lim:a:pending"),
        ("⚙️ Admin panel", "admin"),
    ]
    return text, _kb(rows)


@router.message(Command("limit"))
async def limit_cmd(m: Message, state: FSMContext):
    if not is_full_admin(m.from_user.id):
        return
    await state.clear()
    text, kb = await panel_view()
    await m.answer(text, reply_markup=kb)


@router.callback_query(F.data == "lim:a:home")
async def panel_cb(c: CallbackQuery, state: FSMContext):
    if not is_full_admin(c.from_user.id):
        return
    await state.clear()
    text, kb = await panel_view()
    await _show(c, text, kb)
    await c.answer()


@router.callback_query(F.data == "lim:a:toggle")
async def toggle(c: CallbackQuery, state: FSMContext):
    if not is_full_admin(c.from_user.id):
        return
    st = await L.settings_get()
    if not st["on"] and not st["card"]:
        await c.answer("Avval karta raqamini kiriting: o'quvchilar qayerga to'lashni bilishi kerak.", show_alert=True)
        return
    await L.set_on(not st["on"])
    await c.answer("Limit yoqildi: endi fan testlari pullik." if not st["on"] else "Limit o'chirildi: hamma fanlar bepul.", show_alert=True)
    text, kb = await panel_view()
    await _show(c, text, kb)


_ASK = {
    "card": (LimitState.card, "💳 Karta raqami va egasining ismini yozing.\n\nMasalan:\n<code>8600 1234 5678 9012 Doniyor Yo'ldoshev</code>"),
    "price": (LimitState.price, "💰 Bitta fan limitining narxini so'mda yozing. Masalan: <code>10000</code>"),
    "days": (LimitState.days, "📅 Limit necha kun amal qilsin? Masalan: <code>7</code>"),
}


@router.callback_query(F.data.in_({"lim:a:card", "lim:a:price", "lim:a:days"}))
async def ask_setting(c: CallbackQuery, state: FSMContext):
    if not is_full_admin(c.from_user.id):
        return
    st_, text = _ASK[c.data.split(":")[2]]
    await state.set_state(st_)
    await _show(c, text, _kb([("❌ Bekor qilish", "lim:a:home")]))
    await c.answer()


@router.message(StateFilter(LimitState.card), F.text)
async def set_card(m: Message, state: FSMContext):
    if not is_full_admin(m.from_user.id):
        return
    raw = m.text.strip()
    digits, rest = "", []
    for part in raw.split():
        if len(digits) < 16 and part.isdigit():
            digits += part
        else:
            rest.append(part)
    card = L.clean_card(digits)
    if card is None:
        await m.answer("Karta raqami 16 ta raqamdan iborat bo'lishi kerak. Qayta yozing.", reply_markup=_kb([("❌ Bekor qilish", "lim:a:home")]))
        return
    await L.set_card(card, " ".join(rest))
    await state.clear()
    text, kb = await panel_view()
    await m.answer("✅ Karta saqlandi.\n\n" + text, reply_markup=kb)


async def _set_number(m: Message, state: FSMContext, lo: int, hi: int, saver, label: str):
    if not is_full_admin(m.from_user.id):
        return
    raw = (m.text or "").replace(" ", "").replace("so'm", "").replace("som", "")
    if not raw.isdigit() or not lo <= int(raw) <= hi:
        await m.answer(f"{label}: {lo} dan {hi} gacha butun son yozing.", reply_markup=_kb([("❌ Bekor qilish", "lim:a:home")]))
        return
    await saver(int(raw))
    await state.clear()
    text, kb = await panel_view()
    await m.answer("✅ Saqlandi.\n\n" + text, reply_markup=kb)


@router.message(StateFilter(LimitState.price), F.text)
async def set_price(m: Message, state: FSMContext):
    await _set_number(m, state, 1000, 10_000_000, L.set_price, "Narx")


@router.message(StateFilter(LimitState.days), F.text)
async def set_days(m: Message, state: FSMContext):
    await _set_number(m, state, 1, 365, L.set_days, "Muddat")


@router.callback_query(F.data == "lim:a:pending")
async def pending(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        return
    rows = await L.pending_list(30)
    if not rows:
        await c.answer("Tekshirilmagan chek yo'q.", show_alert=True)
        return
    await c.answer(f"{len(rows)} ta chek yuborilmoqda…")
    for p, _u, _s in rows:
        await send_to_admins(c.bot, p.id, only=c.from_user.id)
        await asyncio.sleep(0.05)


# ===============================================================
#  Admin: foydalanuvchi kartasidan limitlar
# ===============================================================
async def user_limits_view(tg_id: int):
    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == tg_id))
    if user is None:
        return "Foydalanuvchi topilmadi.", _kb([("👥 Foydalanuvchilar", "adm:users")])
    lims = await L.user_limits(user.id)
    lines = [f"🎟 <b>Limitlar: {html.escape(user.full_name or 'Nomsiz')}</b>\n"]
    if not lims:
        lines.append("Hali birorta fan uchun limit yo'q.")
    for name, exp, active, _sid in lims:
        lines.append(f"{'✅' if active else '⌛️'} {html.escape(name)} — {'' if active else 'tugagan: '}{L.fmt_local(exp)}{' gacha' if active else ''}")
    rows = [("➕ Fan ochish (naqd to'lov)", f"lim:u:add:{tg_id}")]
    for name, _exp, active, sid in lims:
        if active:
            rows.append((f"➖ Olib tashlash: {name}"[:60], f"lim:u:del:{tg_id}:{sid}"))
    rows += [("⬅️ Foydalanuvchi", f"adm:user:{tg_id}")]
    return "\n".join(lines), _kb(rows)


@router.callback_query(F.data.regexp(r"^lim:u:\d+$"))
async def user_limits(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        return
    text, kb = await user_limits_view(int(c.data.split(":")[2]))
    await _show(c, text, kb)
    await c.answer()


@router.callback_query(F.data.regexp(r"^lim:u:add:\d+$"))
async def user_add_pick(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        return
    tg_id = int(c.data.split(":")[3])
    st = await L.settings_get()
    async with SessionLocal() as s:
        subs = (await s.scalars(select(Subject).where(Subject.is_active.is_(True)))).all()
    subs = sorted(subs, key=skey)
    rows = [(f"📚 {x.name}"[:60], f"lim:u:give:{tg_id}:{x.id}") for x in subs]
    rows.append(("⬅️ Orqaga", f"lim:u:{tg_id}"))
    await _show(c, f"Qaysi fanni {st['days']} kunga ochamiz? (Faol limit bo'lsa, ustiga qo'shiladi.)", _kb(rows))
    await c.answer()


@router.callback_query(F.data.regexp(r"^lim:u:give:\d+:\d+$"))
async def user_give(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        return
    _, _, _, tg_id, sid = c.data.split(":")
    tg_id, sid = int(tg_id), int(sid)
    st = await L.settings_get()
    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == tg_id))
        sub = await s.get(Subject, sid)
        if user is None or sub is None:
            await c.answer("Topilmadi.", show_alert=True)
            return
        until = await L.grant(s, user.id, sid, st["days"])
        await s.commit()
    await notify_student(c.bot, user, sub, True, until)
    await c.answer(f"Ochildi: {L.fmt_local(until)} gacha", show_alert=True)
    text, kb = await user_limits_view(tg_id)
    await _show(c, text, kb)


@router.callback_query(F.data.regexp(r"^lim:u:del:\d+:\d+$"))
async def user_del(c: CallbackQuery):
    if not is_full_admin(c.from_user.id):
        return
    _, _, _, tg_id, sid = c.data.split(":")
    async with SessionLocal() as s:
        user = await s.scalar(select(User).where(User.telegram_id == int(tg_id)))
    if user is not None:
        await L.revoke(user.id, int(sid))
    await c.answer("Limit olib tashlandi.")
    text, kb = await user_limits_view(int(tg_id))
    await _show(c, text, kb)


# ===============================================================
#  Muddat tugashidan 1 kun oldin eslatma
# ===============================================================
async def expiry_warn_loop(bot, interval: int = 600) -> None:
    while True:
        try:
            if (await L.settings_get())["on"]:
                for acc, user, sub in await L.expiring_soon(24):
                    try:
                        await _tg_retry(lambda: bot.send_message(
                            user.telegram_id,
                            f"⏰ <b>{html.escape(sub.name)}</b> fani limiti <b>{L.fmt_local(acc.expires_at)}</b> da tugaydi.\n\n"
                            "Testlardan uzluksiz foydalanish uchun limitni oldindan yangilashingiz mumkin.",
                            reply_markup=_kb([("💳 Limitni yangilash", f"lim:buy:{sub.id}")]),
                        ), tries=2)
                    except Exception:
                        pass
                    await L.mark_warned(acc.id)
                    await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("limit: eslatma siklida xato")
        await asyncio.sleep(interval)
