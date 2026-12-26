"""Veb-ilova: «📖 Faktlar» ichida interaktiv qolip va test tanlash (app/services/tanlov.py, webui/tanlov.js).

Hammasi /api/sr/ ostida: brauzerdagi /saralash sahifasidan ham ishlaydi. Faqat to'liq adminlar.
Interaktiv namunasi haqiqiy Karvon sahifasida o'ynaladi: savol va tekshiruv shu yerdan, natija hech qayerga yozilmaydi.
"""
from __future__ import annotations

import json
from pathlib import Path

from aiohttp import web

from .db import SessionLocal
from .services import faktlar as F
from .services import karvon_savol as ks
from .services import tanlov as T
from .webapp_faktlar import _admin, _helpers

RASM = Path(__file__).resolve().parent / "assets" / "qolip"


async def _tana(request) -> tuple[dict, int]:
    _, _json = _helpers()
    await _admin(request)
    b = await _json(request)
    return b, b.get("mavzu") if type(b.get("mavzu")) is int else 0


async def api_mavzu(request):
    _err, _ = _helpers()
    await _admin(request)
    mid = int(request.match_info["id"])
    async with SessionLocal() as s:
        d = await T.yukla(s, mid)
    if d is None:
        return _err("Bu mavzuga tanlash fayli yuklanmagan.", 404)
    mv, r, p, w, fakt = d
    faktlar = []
    for f in p["faktlar"]:
        x = fakt[f["kod"]]
        faktlar.append({"kod": f["kod"], "bet": x.bet, "matn": F.amaldagi(x), "ozgargan": F.toza(f["matn"]) != F.amaldagi(x), "z": f.get("z") or "",
                        "q": [{"kalit": q["kalit"], "k": q["savol"]["k"], "t": q["savol"]["t"], "s": q.get("s") or "", "birga": q.get("birga") or []} for q in f["q"]],
                        "t": [{k: t[k] for k in ("id", "s", "v", "c")} for t in f["t"]]})
    return web.json_response({
        "id": mid, "nom": mv.nom, "kitob_nom": mv.kitob_nom, "faktlar": faktlar, "tur": T.TUR, "qolip": T.QOLIP, "tanlov": w,
        "bog": [{**{k: t[k] for k in ("s", "v", "c")}, "z": t.get("z") or "", "f": t.get("f") or []} for t in p["bog"]],
        "joylangan": r.joylangan_at is not None, "paketsiz": len(fakt) - len(faktlar)})


async def api_tanla(request):
    """{mavzu, kod: fakt kodi yoki "bog", w}"""
    _err, _ = _helpers()
    b, mid = await _tana(request)
    async with SessionLocal() as s:
        if not await T.tanla(s, mid, str(b.get("kod")), b.get("w")):
            return _err("Tanlov saqlanmadi. Sahifani yangilang.", 404)
    return web.json_response({"ok": True})


async def api_joyla(request):
    _err, _ = _helpers()
    _, mid = await _tana(request)
    async with SessionLocal() as s:
        try:
            return web.json_response(await T.joyla(s, mid))
        except ValueError as exc:
            return _err(str(exc))


async def api_namuna(request):
    """{mavzu, kod, q, a: start | step | answer | half | clue, v, step} — holat sahifada, server faqat tekshiradi."""
    _err, _ = _helpers()
    b, mid = await _tana(request)
    async with SessionLocal() as s:
        d = await T.yukla(s, mid)
    q = d and next((q["savol"] for f in d[2]["faktlar"] if f["kod"] == b.get("kod") for q in f["q"] if q["kalit"] == b.get("q")), None)
    if not q:
        return _err("Namuna topilmadi.", 404)
    it = ks.build({**q, "id": 1, "manba": d[2]["manba"]})
    a, v = b.get("a"), b.get("v")
    if a == "start":
        out = {"savol": {**it["v"], "clue": it["cl"], "half": ks.half(it) is not None}}
        if q["k"] in ("place", "nom"):
            x = json.loads((ks.PAPKA.parent / "xarita" / "tarix.json").read_bytes())
            out["map"] = {"rivers": x["rivers"], "dots": x["dots"]}
        return web.json_response(out)
    if a == "half":
        return web.json_response({"v": ks.half(it)})
    if a == "clue":
        return web.json_response({"v": it["s"].get("clue") or ""})
    if a == "step":
        st = b.get("step")
        if q["k"] != "suhbat" or type(st) is not int or not 0 <= st < q["n"] or type(v) is not int or not 0 <= v < len(q["steps"][st]["o"]):
            return _err("Javob noto'g'ri.")
        return web.json_response(ks.qadam(it, st, v))
    v = ks.clean(it, v)
    if a != "answer" or v is None:
        return _err("Javob to'liq emas.")
    ok, each = ks.judge(it, v)
    return web.json_response({"ok": ok, "each": each, "v": v, "c": it["c"], "e": it["s"]["e"]})


async def rasm(request):
    f = RASM / f"{request.match_info['k']}.jpg"
    if not f.is_file():
        return web.Response(status=404)
    return web.FileResponse(f, headers={"Cache-Control": "public, max-age=604800"})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/sr/t/mavzu/{id:\\d{1,9}}", api_mavzu)
    r.add_post("/api/sr/t/tanla", api_tanla)
    r.add_post("/api/sr/t/joyla", api_joyla)
    r.add_post("/api/sr/t/namuna", api_namuna)
    r.add_get("/app/qolip/{k:[a-z]{2,20}}.jpg", rasm)
