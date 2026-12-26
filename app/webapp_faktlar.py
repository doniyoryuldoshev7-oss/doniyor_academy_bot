"""Veb-ilova: Saralash ichida «📖 Faktlar» — darslik faktlarini kitob beti yonida baholash (app/services/faktlar.py).

Hammasi /api/sr/ ostida: brauzerdagi /saralash sahifasidan ham ishlaydi. Faqat to'liq adminlar.
"""
from __future__ import annotations

import asyncio
import html
import json

from aiohttp import web
from sqlalchemy import func, select

from .db import SessionLocal
from .models import Fakt, FaktMavzu, FaktSavol
from .services import faktlar as F
from .services import tanlov as T


def _helpers():
    from .webapp import _err, _json

    return _err, _json


async def _admin(request):
    from .webapp_admin import _admin as check

    await check(request)


def _json_maydon(v, bosh):
    try:
        d = json.loads(v or "")
    except ValueError:
        return bosh
    return d if isinstance(d, type(bosh)) else bosh


async def _faktlar(s, mid: int) -> list[Fakt]:
    return list((await s.scalars(select(Fakt).where(Fakt.mavzu_id == mid).order_by(Fakt.tartib, Fakt.id))).all())


async def _holat(s, mid: int) -> dict | None:
    mv = await s.get(FaktMavzu, mid)
    if mv is None:
        return None
    rows = await _faktlar(s, mid)
    soni = await F.savol_soni(s, [f.id for f in rows])
    return {"id": mv.id, "kitob": mv.kitob, "kitob_nom": mv.kitob_nom, "nom": mv.nom, "faktlar": [
        {"id": f.id, "kod": f.kod, "bet": f.bet, "daraja": f.daraja, "matn": f.matn, "tuzatma": f.tuzatma, "izoh": f.izoh,
         "darslik": f.darslik, "eslatma": f.eslatma, "joy": _json_maydon(f.joy, {}), "imtihon": _json_maydon(f.imtihon, []),
         "baho": f.baho, "ozi": f.ozi, "tasdiq": bool(F.amaldagi(f)), "savol": soni.get(f.id, 0)} for f in rows]}


async def api_home(request):
    await _admin(request)
    async with SessionLocal() as s:
        rows = (await s.execute(
            select(FaktMavzu, func.count(Fakt.id), func.count(Fakt.id).filter(Fakt.baho == ""))
            .outerjoin(Fakt, Fakt.mavzu_id == FaktMavzu.id).group_by(FaktMavzu.id))).all()
        tanlov = await T.qisqa(s)
    rows.sort(key=lambda r: (int(r[0].kitob.split("-")[0]) if r[0].kitob.split("-")[0].isdigit() else 99, r[0].kitob, r[0].mavzu))
    kitoblar: dict[str, dict] = {}
    for mv, jami, qoldi in rows:
        k = kitoblar.setdefault(mv.kitob, {"nom": mv.kitob_nom, "mavzular": []})
        k["mavzular"].append({"id": mv.id, "nom": mv.nom, "jami": jami, "qoldi": qoldi, "tanlov": tanlov.get(mv.id)})
    return web.json_response({"kitoblar": list(kitoblar.values()), "qoldi": sum(r[2] for r in rows)})


async def api_mavzu(request):
    _err, _ = _helpers()
    await _admin(request)
    async with SessionLocal() as s:
        st = await _holat(s, int(request.match_info["id"]))
    return web.json_response(st) if st else _err("Mavzu topilmadi.", 404)


async def _fakt(s, body) -> Fakt | None:
    try:
        return await s.get(Fakt, int(body.get("id")))
    except (TypeError, ValueError):
        return None


async def api_baho(request):
    """{id, baho: q|t|o|"", matn, izoh}"""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    baho = body.get("baho")
    if baho not in ("q", "t", "o", ""):
        return _err("Noma'lum baho.")
    async with SessionLocal() as s:
        f = await _fakt(s, body)
        if f is None:
            return _err("Fakt topilmadi.", 404)
        matn, izoh = F.toza(body.get("matn")), F.toza(body.get("izoh"))
        if baho == "t" and (not matn or matn == f.matn) and not izoh:
            return _err("Matnni to'g'rilang yoki nima noto'g'riligini yozing.")
        qaytdi = await F.bahola(s, f, baho, matn, izoh)
        await s.commit()
        st = await _holat(s, f.mavzu_id)
    return web.json_response({**st, "qaytdi": qaytdi})


async def api_bet_qolsin(request):
    """Shu betdagi hali ko'rilmagan faktlarning hammasi — «qolsin»."""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    async with SessionLocal() as s:
        f = await _fakt(s, body)
        if f is None:
            return _err("Fakt topilmadi.", 404)
        n = 0
        for x in await _faktlar(s, f.mavzu_id):
            if x.bet == f.bet and not x.baho:
                await F.bahola(s, x, "q", x.matn, x.izoh)
                n += 1
        await s.commit()
        st = await _holat(s, f.mavzu_id)
    return web.json_response({**st, "belgilandi": n})


async def api_qosh(request):
    """Tushib qolgan fakt: {id: qaysi faktdan keyin, matn}. Admin yozgani darrov tasdiqlangan."""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    matn = F.toza(body.get("matn"))
    if len(matn) < 5:
        return _err("Fakt matnini yozing.")
    async with SessionLocal() as s:
        f = await _fakt(s, body)
        if f is None:
            return _err("Fakt topilmadi.", 404)
        rows = await _faktlar(s, f.mavzu_id)
        if any(" ".join((x.tuzatma or x.matn).casefold().split()) == matn.casefold() for x in rows):
            return _err("Bu fakt ro'yxatda bor.")
        i = next(i for i, x in enumerate(rows) if x.id == f.id)
        keyin = rows[i + 1].tartib if i + 1 < len(rows) else f.tartib + 1
        raqam = max([int(x.kod[1:]) for x in rows if x.kod.startswith("a") and x.kod[1:].isdigit()] or [0]) + 1
        yangi = Fakt(mavzu_id=f.mavzu_id, kod=f"a{raqam}", tartib=(f.tartib + keyin) / 2, bet=f.bet, daraja="A", matn=matn,
                     joy=f.joy, baho="", ozi=True)
        s.add(yangi)
        await s.flush()
        await F.bahola(s, yangi, "q", matn, "")
        await s.commit()
        st = await _holat(s, f.mavzu_id)
    return web.json_response({**st, "yangi_id": yangi.id})


async def api_ochir(request):
    """Admin o'zi qo'shgan (va savol tuzilmagan) faktni butunlay o'chirish."""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    async with SessionLocal() as s:
        f = await _fakt(s, body)
        if f is None or not f.ozi:
            return _err("Faqat o'zingiz qo'shgan fakt o'chiriladi.")
        if await s.scalar(select(FaktSavol.savol_id).where(FaktSavol.fakt_id == f.id).limit(1)):
            return _err("Bu faktdan savol tuzilgan. O'chirish o'rniga «Olib tashlansin»ni bosing.")
        mid = f.mavzu_id
        await s.delete(f)
        await s.commit()
        st = await _holat(s, mid)
    return web.json_response(st)


async def api_yukla(request):
    """Fakt to'plami va/yoki tanlash to'plami (ZIP): so'rov tanasi — faylning o'zi."""
    _err, _ = _helpers()
    await _admin(request)
    data = await request.read()
    try:
        tanlov = await asyncio.to_thread(T.paket_oqish, data)
        fakt = await asyncio.to_thread(F.toplam_oqish, data) if tanlov is None or F.fakt_bor(data) else None
        async with SessionLocal() as s:
            out = await F.toplam_saqlash(s, *fakt) if fakt else {"yangi": 0, "yangilandi": 0, "qayta": 0, "mavzular": 0}
            out["tanlov"] = await T.paket_saqlash(s, tanlov) if tanlov else 0
    except ValueError as exc:
        return _err(str(exc))
    return web.json_response(out)


async def api_bet(request):
    _err, _ = _helpers()
    await _admin(request)
    p = F.bet_yoli(request.match_info["kitob"], int(request.match_info["bet"]))
    if p is None:
        return _err("Bet rasmi yo'q.", 404)
    return web.FileResponse(p, headers={"Cache-Control": "private, max-age=3600", "Content-Type": "image/webp"})


async def api_eksport(request):
    """Baholangan faktlar ro'yxatini bot adminga fayl qilib yuboradi."""
    from aiogram.types import BufferedInputFile

    from .webapp_elon import _Bot

    _err, _ = _helpers()
    await _admin(request)
    async with SessionLocal() as s:
        mv = await s.get(FaktMavzu, int(request.match_info["id"]))
        if mv is None:
            return _err("Mavzu topilmadi.", 404)
        rows = await _faktlar(s, mv.id)
        matn = F.eksport_matni(mv, rows)
        t = await T.yukla(s, mv.id)
        if t:
            matn += T.eksport_matni(t[2], t[3])
    try:
        async with _Bot() as bot:
            await bot.send_document(
                request["tg_id"], BufferedInputFile(matn.encode("utf-8"), filename=f"faktlar_{mv.kitob}_{mv.mavzu}-mavzu.txt"),
                caption=f"📖 {html.escape(mv.nom)}\nTasdiqlangan faktlar: {sum(1 for f in rows if F.amaldagi(f))} ta")
    except Exception:  # noqa: BLE001
        return _err("Bot faylni yubora olmadi. Botga /start yozib, qayta urining.", 502)
    return web.json_response({"ok": True})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/sr/f/home", api_home)
    r.add_get("/api/sr/f/mavzu/{id:\\d{1,9}}", api_mavzu)
    r.add_post("/api/sr/f/baho", api_baho)
    r.add_post("/api/sr/f/bet_qolsin", api_bet_qolsin)
    r.add_post("/api/sr/f/qosh", api_qosh)
    r.add_post("/api/sr/f/ochir", api_ochir)
    r.add_post("/api/sr/f/yukla", api_yukla)
    r.add_get("/api/sr/f/bet/{kitob:[a-z0-9-]{2,30}}/{bet:\\d{1,4}}", api_bet)
    r.add_post("/api/sr/f/eksport/{id:\\d{1,9}}", api_eksport)
