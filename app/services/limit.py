"""Fan testlari uchun pullik limit (har fan alohida, odatda 7 kun).

Joylashuvi: app/services/limit.py

Qoida:
- Limit tizimi admin yoqmaguncha O'CHIQ: hamma fanlar avvalgidek bepul.
- Yoqilgach, o'quvchi «📚 Fanlar» bo'limidagi testni faqat shu fan uchun
  faol limiti bo'lsa ishlay oladi. Bitta fan uchun to'lov boshqa fanga ta'sir qilmaydi.
- Adminlar, savol qo'shuvchilar va ustozlar limitsiz.
- Ustoz bergan topshiriq mavzusi (muddati o'tmagan) limitsiz ochiladi.
- To'lov: o'quvchi kartaga pul o'tkazib chek rasmini yuboradi, admin
  ✅ tasdiqlasa limit beriladi (faol limit bo'lsa, ustiga qo'shiladi).

Bot va veb-ilova bitta shu moduldan foydalanadi.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, update

from ..db import SessionLocal
from ..models import LimitPayment, Subject, SubjectAccess, Topic, User
from .kv import kv_get, kv_set

DEFAULT_PRICE = 10000
DEFAULT_DAYS = 7

K_ON = "limit:on"
K_CARD = "limit:card"
K_OWNER = "limit:owner"
K_PRICE = "limit:price"
K_DAYS = "limit:days"


# ---------------------------------------------------------------
#  Sozlamalar
# ---------------------------------------------------------------
async def settings_get() -> dict:
    def _int(v, d):
        try:
            x = int(str(v).strip())
            return x if x > 0 else d
        except (TypeError, ValueError):
            return d

    return {
        "on": (await kv_get(K_ON)) == "1",
        "card": (await kv_get(K_CARD)) or "",
        "owner": (await kv_get(K_OWNER)) or "",
        "price": _int(await kv_get(K_PRICE), DEFAULT_PRICE),
        "days": _int(await kv_get(K_DAYS), DEFAULT_DAYS),
    }


async def set_on(on: bool) -> None:
    await kv_set(K_ON, "1" if on else "0")


def clean_card(value: str) -> str | None:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) != 16:
        return None
    return " ".join(digits[i:i + 4] for i in range(0, 16, 4))


async def set_card(card: str, owner: str) -> None:
    await kv_set(K_CARD, card)
    await kv_set(K_OWNER, (owner or "").strip()[:80])


async def set_price(price: int) -> None:
    await kv_set(K_PRICE, str(int(price)))


async def set_days(days: int) -> None:
    await kv_set(K_DAYS, str(int(days)))


def money(x: int) -> str:
    return f"{int(x):,}".replace(",", " ") + " so'm"


# ---------------------------------------------------------------
#  Kim limitsiz
# ---------------------------------------------------------------
async def is_exempt(tg_id: int) -> bool:
    from ..admin_roles import can_add_questions, is_full_admin, is_teacher

    if is_full_admin(tg_id):
        return True
    try:
        if await can_add_questions(tg_id) or await is_teacher(tg_id):
            return True
    except Exception:
        pass
    return False


async def _user(session, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_id == tg_id))


async def access_map(user_id: int) -> dict[int, datetime]:
    """{subject_id: tugash vaqti (UTC)} — faqat hali tugamaganlari."""
    now = datetime.utcnow()
    async with SessionLocal() as s:
        rows = (
            await s.execute(
                select(SubjectAccess.subject_id, SubjectAccess.expires_at).where(
                    SubjectAccess.user_id == user_id,
                    SubjectAccess.expires_at > now,
                )
            )
        ).all()
    return {sid: exp for sid, exp in rows}


async def subject_state(tg_id: int) -> dict:
    """Fanlar ro'yxati uchun: {"on": bool, "free": bool, "until": {sid: datetime}}."""
    st = await settings_get()
    if not st["on"] or await is_exempt(tg_id):
        return {"on": st["on"], "free": True, "until": {}}
    async with SessionLocal() as s:
        u = await _user(s, tg_id)
    until = await access_map(u.id) if u else {}
    return {"on": True, "free": False, "until": until}


async def can_open_subject(tg_id: int, subject_id: int) -> bool:
    st = await settings_get()
    if not st["on"] or await is_exempt(tg_id):
        return True
    async with SessionLocal() as s:
        u = await _user(s, tg_id)
    if u is None:
        return False
    return subject_id in await access_map(u.id)


async def _assigned_topic(session, user: User, topic_id: int) -> bool:
    from .assignments import active_assignments

    try:
        rows = await active_assignments(session, user=user)
    except Exception:
        return False
    return any(a.topic_id == topic_id for a, *_ in rows)


async def can_take_topic(tg_id: int, topic_id: int) -> bool:
    """Shu mavzu testini boshlash mumkinmi (fan limiti yoki ustoz topshirig'i)."""
    st = await settings_get()
    if not st["on"] or await is_exempt(tg_id):
        return True
    async with SessionLocal() as s:
        u = await _user(s, tg_id)
        topic = await s.get(Topic, topic_id)
        if u is None or topic is None:
            return False
        if await _assigned_topic(s, u, topic_id):
            return True
    return topic.subject_id in await access_map(u.id)


async def topic_subject(topic_id: int) -> int | None:
    async with SessionLocal() as s:
        t = await s.get(Topic, topic_id)
    return t.subject_id if t else None


# ---------------------------------------------------------------
#  Limit berish
# ---------------------------------------------------------------
async def grant(session, user_id: int, subject_id: int, days: int) -> datetime:
    """Limit beradi yoki uzaytiradi. Faol limit bo'lsa, ustiga qo'shiladi. session.commit chaqiruvchida."""
    now = datetime.utcnow()
    row = await session.scalar(
        select(SubjectAccess).where(
            SubjectAccess.user_id == user_id,
            SubjectAccess.subject_id == subject_id,
        ).with_for_update()
    )
    if row is None:
        row = SubjectAccess(user_id=user_id, subject_id=subject_id, expires_at=now + timedelta(days=days), updated_at=now)
        session.add(row)
    else:
        base = row.expires_at if row.expires_at and row.expires_at > now else now
        row.expires_at = base + timedelta(days=days)
        row.updated_at = now
        row.warned = False
    await session.flush()
    return row.expires_at


async def revoke(user_id: int, subject_id: int) -> None:
    async with SessionLocal() as s:
        row = await s.scalar(
            select(SubjectAccess).where(SubjectAccess.user_id == user_id, SubjectAccess.subject_id == subject_id)
        )
        if row is not None:
            await s.delete(row)
            await s.commit()


async def user_limits(user_id: int) -> list[tuple[str, datetime, bool]]:
    """O'quvchining barcha limitlari: [(fan nomi, tugash vaqti, faolmi)], faollari avval."""
    now = datetime.utcnow()
    async with SessionLocal() as s:
        rows = (
            await s.execute(
                select(Subject.name, SubjectAccess.expires_at, Subject.id)
                .join(Subject, Subject.id == SubjectAccess.subject_id)
                .where(SubjectAccess.user_id == user_id)
            )
        ).all()
    out = [(name, exp, exp > now, sid) for name, exp, sid in rows]
    out.sort(key=lambda x: (not x[2], -x[1].timestamp()))
    return out


# ---------------------------------------------------------------
#  To'lov so'rovlari
# ---------------------------------------------------------------
async def pending_for(user_id: int, subject_id: int) -> LimitPayment | None:
    async with SessionLocal() as s:
        return await s.scalar(
            select(LimitPayment).where(
                LimitPayment.user_id == user_id,
                LimitPayment.subject_id == subject_id,
                LimitPayment.status == "pending",
            )
        )


async def create_request(user_id: int, subject_id: int, amount: int, days: int, file_id: str | None, is_doc: bool) -> int:
    async with SessionLocal() as s:
        p = LimitPayment(
            user_id=user_id, subject_id=subject_id, amount=amount, days=days,
            file_id=file_id, is_document=is_doc, status="pending", created_at=datetime.utcnow(),
        )
        s.add(p)
        await s.commit()
        return p.id


async def set_file(pid: int, file_id: str, is_doc: bool) -> None:
    async with SessionLocal() as s:
        p = await s.get(LimitPayment, pid)
        if p is not None:
            p.file_id = file_id
            p.is_document = is_doc
            await s.commit()


async def decide(pid: int, approve: bool, admin_tg: int):
    """So'rovni tasdiqlaydi/rad etadi. Bir marta ishlaydi (ikki admin bir vaqtda bossa ham).
    Qaytaradi: (holat, User, Subject, tugash vaqti|None). holat: ok | done | missing."""
    async with SessionLocal() as s:
        p = await s.get(LimitPayment, pid)
        if p is None:
            return "missing", None, None, None
        res = await s.execute(
            update(LimitPayment)
            .where(LimitPayment.id == pid, LimitPayment.status == "pending")
            .values(
                status="approved" if approve else "rejected",
                decided_at=datetime.utcnow(),
                decided_by=admin_tg,
            )
        )
        if not res.rowcount:
            await s.rollback()
            await s.refresh(p)
            return "done", None, None, p.status
        user = await s.get(User, p.user_id)
        sub = await s.get(Subject, p.subject_id)
        exp = None
        if approve and user is not None and sub is not None:
            exp = await grant(s, user.id, sub.id, p.days or DEFAULT_DAYS)
        await s.commit()
        return "ok", user, sub, exp


async def pending_list(limit: int = 30):
    async with SessionLocal() as s:
        rows = (
            await s.execute(
                select(LimitPayment, User, Subject)
                .join(User, User.id == LimitPayment.user_id)
                .join(Subject, Subject.id == LimitPayment.subject_id)
                .where(LimitPayment.status == "pending")
                .order_by(LimitPayment.created_at.asc())
                .limit(limit)
            )
        ).all()
    return rows


async def get_request(pid: int):
    async with SessionLocal() as s:
        p = await s.get(LimitPayment, pid)
        if p is None:
            return None, None, None
        return p, await s.get(User, p.user_id), await s.get(Subject, p.subject_id)


# ---------------------------------------------------------------
#  Matnlar (bot va veb uchun bitta)
# ---------------------------------------------------------------
def fmt_local(dt: datetime | None) -> str:
    from .assignments import fmt

    return fmt(dt)


def admin_card_text(p: LimitPayment, user: User, sub: Subject) -> str:
    import html

    return (
        "💳 <b>Limit uchun to'lov</b>\n\n"
        f"👤 {html.escape(user.full_name or 'Nomsiz')}"
        + (f" (@{html.escape(user.username)})" if user.username else "")
        + f"\n👥 Guruh: {html.escape(user.group_name or '-')}\n"
        f"📚 Fan: <b>{html.escape(sub.name)}</b>\n"
        f"💰 Summa: <b>{money(p.amount)}</b> · {p.days} kun\n"
        f"🕒 {fmt_local(p.created_at)}\n\n"
        "Chekni tekshiring: pul kartangizga tushgan bo'lsa ✅ bosing."
    )


async def expiring_soon(hours: int = 24):
    """Tugashiga `hours` soatdan kam qolgan va hali ogohlantirilmagan limitlar."""
    now = datetime.utcnow()
    async with SessionLocal() as s:
        rows = (
            await s.execute(
                select(SubjectAccess, User, Subject)
                .join(User, User.id == SubjectAccess.user_id)
                .join(Subject, Subject.id == SubjectAccess.subject_id)
                .where(
                    SubjectAccess.expires_at > now,
                    SubjectAccess.expires_at <= now + timedelta(hours=hours),
                    SubjectAccess.warned.is_(False),
                )
            )
        ).all()
    return rows


async def mark_warned(access_id: int) -> None:
    async with SessionLocal() as s:
        await s.execute(update(SubjectAccess).where(SubjectAccess.id == access_id).values(warned=True))
        await s.commit()
