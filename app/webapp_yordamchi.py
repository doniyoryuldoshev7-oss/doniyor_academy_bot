"""Veb-ilova: «🛠 Yordamchi» (faqat bosh admin) va Instagram/YouTube uchun ochiq manzillar.

/oauth/<platforma>/callback — ulashdan qaytish; /media/<token> — Instagram joylash paytida videoni oladi.
Video fayli botga yuboriladi (Telegram o'zi saqlaydi), qolgan hammasi shu yerda ham bor.
"""
from __future__ import annotations

import html
import logging

from aiohttp import web

from .admin_roles import is_superadmin
from .services import ijtimoiy, yordamchi as y

log = logging.getLogger(__name__)
BOT = web.AppKey("yor_bot", object)


def _err(m, status=400):
    from .webapp import _err as e

    return e(m, status)


def _owner(handler):
    async def inner(request):
        if not is_superadmin(request["tg_id"]):
            return _err("Bu bo'lim faqat bosh admin uchun.", 403)
        return await handler(request)
    return inner


async def _json(request) -> dict:
    from .webapp import _json as j

    return await j(request)


def _bot(request):
    """Veb so'rovlar uchun bot (webhook bilan bir jarayonda, alohida sessiya)."""
    from aiogram import Bot
    from aiogram.client.default import DefaultBotProperties

    from .config import settings

    box = request.app[BOT]
    if not box:
        box.append(Bot(settings.bot_token, default=DefaultBotProperties(parse_mode="HTML")))
    return box[0]


async def _close(app):
    for b in app[BOT]:
        await b.session.close()


@_owner
async def api_home(request):
    acc = await ijtimoiy.accounts()
    return web.json_response({
        "accounts": [{"id": p, "name": n, "account": acc.get(p), "ready": ijtimoiy.configured(p)}
                     for p, n in ijtimoiy.NAMES.items()],
        "channels": [{"id": str(c.chat_id), "title": c.title} for c in await y.kanallar()],
        "busy": {"video": y.band("video"), "quiz": y.band("viktorina")},
        "bot": (await _bot(request).me()).username,
    })


@_owner
async def api_login(request):
    p = (await _json(request)).get("platform")
    if p not in ijtimoiy.NAMES or not ijtimoiy.configured(p):
        return _err("Bu xizmat hali sozlanmagan.")
    return web.json_response({"url": ijtimoiy.login_url(p, request["tg_id"])})


@_owner
async def api_off(request):
    d = await _json(request)
    if d.get("platform") in ijtimoiy.NAMES:
        await ijtimoiy.disconnect(d["platform"])
    elif d.get("channel"):
        await y.kanal_olib_tashla(int(d["channel"]))
    return web.json_response({"ok": True})


@_owner
async def api_fanlar(request):
    return web.json_response({"items": await y.fanlar(int(request.match_info["ch"]))})


@_owner
async def api_mavzular(request):
    return web.json_response({"items": await y.mavzular(int(request.match_info["ch"]), int(request.match_info["sid"]))})


@_owner
async def api_qoralama(request):
    d = await _json(request)
    try:  # {channel, picks: [{topic, count}]} yoki {channel, subject, count} — butun fan aralash
        ch, sid = int(d["channel"]), int(d.get("subject") or 0)
        tanlov = [(0, int(d["count"]))] if sid else [(int(p["topic"]), int(p["count"])) for p in d["picks"][:y.JAMI]]
    except (KeyError, TypeError, ValueError):
        return _err("So'rov noto'g'ri.")
    if not sid and any(t <= 0 for t, _ in tanlov):
        return _err("So'rov noto'g'ri.")
    r = await y.qoralama(request["tg_id"], ch, tanlov, sid)
    if r is None:
        return _err("Savol qolmagan yoki kanal o'chirilgan.")
    return web.json_response({"key": r["key"], "channel": r["channel"], "count": len(r["ids"]),
                              "groups": [{k: g[k] for k in ("subject", "topic", "texts")} for g in r["groups"]]})


@_owner
async def api_chiqar(request):
    if y.band("viktorina"):
        return _err("Oldingi viktorina hali chiqmoqda.")
    d = y.qoralama_ol(str((await _json(request)).get("key", "")), request["tg_id"])
    if d is None:
        return _err("Bu ro'yxat eskirgan. Mavzuni qaytadan tanlang.")
    y.viktorina_chiqar(_bot(request), request["tg_id"], d)
    return web.json_response({"ok": True, "count": len(d["ids"])})


# ---------------------------------------------------------------
#  Ochiq manzillar
# ---------------------------------------------------------------
def _page(text: str):
    return web.Response(content_type="text/html", headers={"Referrer-Policy": "no-referrer"}, text=(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<body style='font:18px sans-serif;padding:40px 20px;text-align:center'>{html.escape(text)}"
        "<p>Endi Telegram'ga qayting.</p>"))


async def oauth_callback(request):
    p = request.match_info["platform"]
    uid = ijtimoiy.take_state(p, request.query.get("state", ""))
    if uid is None or not is_superadmin(uid):
        return _page("Havola eskirgan. Botda «Ulanishlar» ni qaytadan oching.")
    name, code = ijtimoiy.NAMES[p], request.query.get("code")
    if not code:
        text = f"⚠️ {name} ulanmadi: kirish bekor qilindi."
    else:
        try:
            text = f"✅ {name} ulandi: {await ijtimoiy.finish_login(p, code)}"
        except ijtimoiy.IjtimoiyXato as e:
            text = f"⚠️ {name} ulanmadi: {e}"
        except Exception as e:  # noqa: BLE001 — xato matnida kalit bo'lishi mumkin: faqat turi yoziladi
            log.error("oauth %s: %s", p, type(e).__name__)
            text = f"⚠️ {name} ulanmadi: aloqa uzildi. Qayta urining."
    try:
        await _bot(request).send_message(uid, html.escape(text))
    except Exception:  # noqa: BLE001
        log.warning("oauth natijasi botga yuborilmadi")
    return _page(text)


async def media(request):
    path = ijtimoiy.MEDIA.get(request.match_info["token"])
    if path is None or not path.is_file():
        raise web.HTTPNotFound()
    return web.FileResponse(path, headers={"Content-Type": "video/mp4", "Cache-Control": "no-store"})


def setup(app: web.Application) -> None:
    app[BOT] = []
    app.on_cleanup.append(_close)
    r = app.router
    r.add_get("/api/yor/home", api_home)
    r.add_post("/api/yor/login", api_login)
    r.add_post("/api/yor/off", api_off)
    r.add_get("/api/yor/subjects/{ch:-?\\d+}", api_fanlar)
    r.add_get("/api/yor/topics/{ch:-?\\d+}/{sid:\\d+}", api_mavzular)
    r.add_post("/api/yor/draft", api_qoralama)
    r.add_post("/api/yor/send", api_chiqar)
    r.add_get("/oauth/{platform:youtube|instagram}/callback", oauth_callback)
    r.add_get("/media/{token}", media)
