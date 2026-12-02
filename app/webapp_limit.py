"""Veb-ilova: fan testlari limiti (botdagi app/handlers/limit.py bilan bir xil qoidalar).

O'quvchi: fan uchun limit ma'lumoti va chek rasmini yuborish (chek adminlarga botdan boradi).
Admin:    sozlamalar (yoqish, karta, narx, muddat), tekshirilmagan cheklar, o'quvchi limitlari.
Mantiq:   app/services/limit.py
"""
from __future__ import annotations

import json
import logging

from aiohttp import web
from sqlalchemy import select

from .db import SessionLocal
from .models import Subject, User
from .services import limit as L
from .tartib import skey

log = logging.getLogger(__name__)

MAX_RECEIPT = 8 * 1024 * 1024


def _helpers():
    from .webapp import _err, _json

    return _err, _json


def _ms(dt):
    return int(dt.timestamp() * 1000) if dt else None


async def _admin(request):
    from .admin_roles import is_full_admin

    if not is_full_admin(request["tg_id"]):
        raise web.HTTPForbidden(text=json.dumps({"error": "Bu bo'lim faqat adminlar uchun."}), content_type="application/json")


class _Bot:
    async def __aenter__(self):
        from aiogram import Bot
        from aiogram.client.default import DefaultBotProperties
        from aiogram.enums import ParseMode

        from .config import settings

        self.bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        return self.bot

    async def __aexit__(self, *a):
        try:
            await self.bot.session.close()
        except Exception:
            pass


# ---------------------------------------------------------------
#  O'quvchi
# ---------------------------------------------------------------
async def api_info(request):
    _err, _ = _helpers()
    sid = int(request.match_info["id"])
    st = await L.settings_get()
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
    if sub is None:
        return _err("Fan topilmadi.", 404)
    until = (await L.access_map(request["user_id"])).get(sid)
    return web.json_response({
        "id": sub.id, "name": sub.name, "on": st["on"],
        "free": not st["on"] or await L.is_exempt(request["tg_id"]),
        "price": st["price"], "price_text": L.money(st["price"]), "days": st["days"],
        "card": st["card"], "owner": st["owner"],
        "until": _ms(until), "until_text": L.fmt_local(until) if until else "",
        "pending": bool(await L.pending_for(request["user_id"], sid)),
    })


async def api_pay(request):
    """Chek rasmi (multipart: file) -> so'rov yaratiladi, adminlarga botdan yuboriladi."""
    _err, _ = _helpers()
    from aiogram.types import BufferedInputFile

    sid = int(request.match_info["id"])
    st = await L.settings_get()
    if not st["card"]:
        return _err("To'lov hali sozlanmagan. Ustoz bilan bog'laning.")
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
    if sub is None:
        return _err("Fan topilmadi.", 404)
    if await L.pending_for(request["user_id"], sid):
        return _err("Bu fan uchun chekingiz allaqachon tekshirilmoqda.")
    try:
        form = await request.post()
    except Exception:
        return _err("Fayl juda katta yoki noto'g'ri.")
    f = form.get("file")
    if f is None or not hasattr(f, "file"):
        return _err("Chek rasmini tanlang.")
    data = f.file.read(MAX_RECEIPT + 1)
    if not data or len(data) > MAX_RECEIPT:
        return _err("Rasm 8 MB dan oshmasin.")
    ctype = (getattr(f, "content_type", "") or "").lower()
    is_doc = not ctype.startswith("image/") or ctype in ("image/heic", "image/heif", "image/gif")
    if is_doc and ctype != "application/pdf" and not ctype.startswith("image/"):
        return _err("Faqat rasm yoki PDF yuboring.")
    name = (getattr(f, "filename", "") or "chek").rsplit("/", 1)[-1][:60] or "chek"

    pid = await L.create_request(request["user_id"], sid, st["price"], st["days"], None, is_doc)
    from .config import settings
    from .handlers.limit import _decide_kb

    p, user, sub = await L.get_request(pid)
    caption = L.admin_card_text(p, user, sub)
    file_id, sent = None, 0
    async with _Bot() as bot:
        for aid in sorted(settings.admins):
            try:
                src = file_id or BufferedInputFile(data, filename=name)
                if is_doc:
                    msg = await bot.send_document(aid, src, caption=caption, reply_markup=_decide_kb(pid))
                    file_id = file_id or msg.document.file_id
                else:
                    msg = await bot.send_photo(aid, src, caption=caption, reply_markup=_decide_kb(pid))
                    file_id = file_id or msg.photo[-1].file_id
                sent += 1
            except Exception:
                log.exception("limit(web): chek adminga yuborilmadi (%s)", aid)
    if file_id:
        await L.set_file(pid, file_id, is_doc)
    if not sent:
        log.warning("limit(web): chek #%s hech bir adminga yetmadi", pid)
    return web.json_response({"ok": True, "days": st["days"]})


# ---------------------------------------------------------------
#  Admin
# ---------------------------------------------------------------
async def api_admin(request):
    await _admin(request)
    st = await L.settings_get()
    rows = await L.pending_list(50)
    return web.json_response({
        **st, "price_text": L.money(st["price"]),
        "pending": [{
            "id": p.id, "name": u.full_name or "Nomsiz", "username": u.username or "", "group": u.group_name or "",
            "tg": u.telegram_id, "subject": sub.name, "amount": L.money(p.amount), "days": p.days,
            "created": L.fmt_local(p.created_at), "doc": bool(p.is_document), "has_file": bool(p.file_id),
        } for p, u, sub in rows],
    })


async def api_settings(request):
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    if "card" in body:
        card = L.clean_card(body.get("card"))
        if card is None:
            return _err("Karta raqami 16 ta raqamdan iborat bo'lishi kerak.")
        await L.set_card(card, str(body.get("owner") or ""))
    for key, lo, hi, saver in (("price", 1000, 10_000_000, L.set_price), ("days", 1, 365, L.set_days)):
        if key in body:
            try:
                v = int(str(body.get(key)).replace(" ", ""))
            except (TypeError, ValueError):
                return _err("Son noto'g'ri.")
            if not lo <= v <= hi:
                return _err(f"{lo} dan {hi} gacha son yozing.")
            await saver(v)
    if "on" in body:
        if body.get("on") and not (await L.settings_get())["card"]:
            return _err("Avval karta raqamini kiriting.")
        await L.set_on(bool(body.get("on")))
    return web.json_response({"ok": True})


async def api_receipt(request):
    await _admin(request)
    p, _u, _s = await L.get_request(int(request.match_info["id"]))
    if p is None or not p.file_id or p.is_document:
        return web.Response(status=404)
    import io

    async with _Bot() as bot:
        buf = io.BytesIO()
        f = await bot.get_file(p.file_id)
        await bot.download_file(f.file_path, buf)
    return web.Response(body=buf.getvalue(), content_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


async def api_decide(request):
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    try:
        pid = int(body.get("id"))
    except (TypeError, ValueError):
        return _err("Chek topilmadi.")
    approve = bool(body.get("ok"))
    status, user, sub, until = await L.decide(pid, approve, request["tg_id"])
    if status == "missing":
        return _err("Chek topilmadi.", 404)
    if status == "done":
        return _err("Bu chek allaqachon " + ("tasdiqlangan." if until == "approved" else "rad etilgan."))
    if user is not None and sub is not None:
        from .handlers.limit import notify_student

        async with _Bot() as bot:
            await notify_student(bot, user, sub, approve, until)
    return web.json_response({"ok": True, "until": L.fmt_local(until) if until else ""})


async def _user_by_tg(tg: int):
    async with SessionLocal() as s:
        return await s.scalar(select(User).where(User.telegram_id == tg))


async def api_user(request):
    _err, _ = _helpers()
    await _admin(request)
    u = await _user_by_tg(int(request.match_info["tg"]))
    if u is None:
        return _err("Foydalanuvchi topilmadi.", 404)
    lims = await L.user_limits(u.id)
    async with SessionLocal() as s:
        subs = sorted((await s.scalars(select(Subject).where(Subject.is_active.is_(True)))).all(), key=skey)
    st = await L.settings_get()
    return web.json_response({
        "name": u.full_name or "Nomsiz", "days": st["days"],
        "limits": [{"sid": sid, "subject": name, "until": L.fmt_local(exp), "active": active} for name, exp, active, sid in lims],
        "subjects": [{"id": x.id, "name": x.name} for x in subs],
    })


async def api_user_give(request):
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    u = await _user_by_tg(int(request.match_info["tg"]))
    try:
        sid = int(body.get("sid"))
    except (TypeError, ValueError):
        return _err("Fan tanlanmadi.")
    st = await L.settings_get()
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
        if u is None or sub is None:
            return _err("Topilmadi.", 404)
        until = await L.grant(s, u.id, sid, st["days"])
        await s.commit()
    from .handlers.limit import notify_student

    async with _Bot() as bot:
        await notify_student(bot, u, sub, True, until)
    return web.json_response({"ok": True, "until": L.fmt_local(until)})


async def api_user_del(request):
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    u = await _user_by_tg(int(request.match_info["tg"]))
    try:
        sid = int(body.get("sid"))
    except (TypeError, ValueError):
        return _err("Fan tanlanmadi.")
    if u is None:
        return _err("Foydalanuvchi topilmadi.", 404)
    await L.revoke(u.id, sid)
    return web.json_response({"ok": True})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/lim/subject/{id:\\d+}", api_info)
    r.add_post("/api/lim/pay/{id:\\d+}", api_pay)
    r.add_get("/api/lim/admin", api_admin)
    r.add_post("/api/lim/settings", api_settings)
    r.add_get("/api/lim/receipt/{id:\\d+}", api_receipt)
    r.add_post("/api/lim/decide", api_decide)
    r.add_get("/api/lim/user/{tg:\\d+}", api_user)
    r.add_post("/api/lim/user/{tg:\\d+}/give", api_user_give)
    r.add_post("/api/lim/user/{tg:\\d+}/del", api_user_del)
