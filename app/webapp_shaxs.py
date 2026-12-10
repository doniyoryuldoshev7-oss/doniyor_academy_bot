"""Veb-ilova: Shaxs/Davlat o'yini («Tarixiy shaxsni aniqlang», «Davlatni aniqlang» — sertifikatdagi shakl).

Kartalar app/assets/shaxs/<kitob>.json da (har darslik alohida). Har karta:
  {"id": "9U-s001", "tur": "shaxs"|"davlat", "nom": "...", "boshqa": [...], "toifa": "hukmdor", "davr": "...",
   "mavzu": "5", "belgi": [{"t": "...", "b": 17}, ...] (qiyinidan osoniga), "adash": ["..."]}
Faktlar faqat darslikdan, har belgida darslik beti. tools/shaxs_tekshir.py fayllarni tekshiradi.

Natija map_scores jadvaliga «sd:<tur>:<kitob>» kaliti bilan yoziladi (xarita o'yini bilan bir jadval,
kalitlar aralashmaydi), adashilgan kartalar map_weak ga («Qiyin kartalarim»).
Reyting: har o'quvchi faqat o'z o'rni va natijasini ko'radi.
"""
from __future__ import annotations

import hashlib
import json
import logging
from functools import lru_cache
from pathlib import Path

from aiohttp import web
from sqlalchemy import func, select

from .db import SessionLocal
from .models import MapScore
from .webapp_xarita import _parse_res, _save_weak, _standing, _weak_list

log = logging.getLogger(__name__)
DIR = Path(__file__).parent / "assets" / "shaxs"
TURLAR = ("shaxs", "davlat")
MAX_BALL = 5  # bitta karta uchun eng ko'p ball (1-belgida topsa)


def _err(message: str, status: int = 400):
    return web.json_response({"error": message}, status=status)


@lru_cache(maxsize=None)
def books() -> dict[str, dict]:
    """kitob kodi -> {"meta": ..., "raw": bytes, "ver": xesh, "ids": {tur: frozenset}}"""
    out = {}
    if not DIR.is_dir():
        return out
    for f in sorted(DIR.glob("*.json")):
        if f.name.startswith("_"):
            continue
        try:
            raw = f.read_bytes()
            d = json.loads(raw)
            code = d["kitob"]
            ids = {t: frozenset(c["id"] for c in d["kartalar"] if c["tur"] == t) for t in TURLAR}
            out[code] = {
                "meta": {"kitob": code, "nom": d["nom"], "sinf": d.get("sinf"), "tartib": d.get("tartib", 99),
                         "soni": {t: len(ids[t]) for t in TURLAR}},
                "raw": raw, "ver": hashlib.md5(raw).hexdigest()[:10], "ids": ids,
            }
        except Exception:
            log.exception("shaxs o'yini: %s fayli o'qilmadi", f.name)
    return out


@lru_cache(maxsize=None)
def xarita() -> tuple[bytes, str]:
    """Davlat kartalari xaritasi (tools/shaxs_xarita.py yasaydi): (fayl, xesh)."""
    f = DIR / "_xarita.json"
    if not f.is_file():
        return b"", ""
    raw = f.read_bytes()
    return raw, hashlib.md5(raw).hexdigest()[:10]


def _set_ids(key: str) -> frozenset | None:
    """«sd:<tur>:<kitob|all>» -> shu to'plamdagi karta id lari."""
    parts = key.split(":")
    if len(parts) != 3 or parts[0] != "sd" or parts[1] not in TURLAR:
        return None
    b = books()
    if parts[2] == "all":
        return frozenset().union(*(x["ids"][parts[1]] for x in b.values())) if b else None
    return b[parts[2]]["ids"][parts[1]] if parts[2] in b else None


async def api_sd_index(request):
    uid = request["user_id"]
    b = books()
    async with SessionLocal() as s:
        rows = (await s.execute(
            select(MapScore.set_key, func.max(MapScore.pct))
            .where(MapScore.user_id == uid, MapScore.set_key.like("sd:%")).group_by(MapScore.set_key)
        )).all()
        weak = {k: v for k, v in (await _weak_list(s, uid)).items() if k.startswith("sd:")}
    lst = sorted((x["meta"] for x in b.values()), key=lambda m: (m["tartib"], m["kitob"]))
    return web.json_response({"books": lst, "ver": {k: x["ver"] for k, x in b.items()}, "xver": xarita()[1],
                              "best": {k: int(p) for k, p in rows}, "weak": weak})


async def api_sd_book(request):
    code = request.match_info["code"]
    b = books().get(code)
    if not b:
        return _err("Darslik topilmadi.", 404)
    fresh = request.query.get("v") == b["ver"]
    resp = web.Response(body=b["raw"], content_type="application/json",
                        headers={"Cache-Control": "private, max-age=2592000" if fresh else "no-cache"})
    resp.enable_compression()
    return resp


async def api_sd_xarita(request):
    raw, ver = xarita()
    if not raw:
        return _err("Xarita yo'q.", 404)
    resp = web.Response(body=raw, content_type="application/json",
                        headers={"Cache-Control": "private, max-age=2592000" if request.query.get("v") == ver else "no-cache"})
    resp.enable_compression()
    return resp


async def api_sd_finish(request):
    try:
        body = await request.json()
    except Exception:
        return _err("Ma'lumot noto'g'ri.")
    if not isinstance(body, dict):
        return _err("Ma'lumot noto'g'ri.")
    key = str(body.get("set") or "")
    allowed = _set_ids(key)
    if not allowed:
        return _err("O'yin to'plami topilmadi.", 404)
    res = _parse_res(body.get("res"), allowed)
    if res is None or not res:
        return _err("Ma'lumot noto'g'ri.")
    uid = request["user_id"]
    if body.get("practice"):
        async with SessionLocal() as s:
            weak = await _save_weak(s, uid, key, res)
        return web.json_response({"practice": True, "weak": weak})
    try:
        ball = int(body.get("ball"))
        mx = int(body.get("max"))
        ms = int(body.get("ms"))
    except (TypeError, ValueError):
        return _err("Ma'lumot noto'g'ri.")
    if not (1 <= mx <= MAX_BALL * len(res)) or not (0 <= ball <= mx) or ms < len(res) * 1000 or ms > 6 * 3600 * 1000:
        return _err("Natija qabul qilinmadi.")
    pct = round(ball * 100 / mx)
    async with SessionLocal() as s:
        prev, _ = await _standing(s, uid, key)
        s.add(MapScore(user_id=uid, set_key=key, total=mx, first_try=ball, pct=pct, ms=ms))
        await s.commit()
        best, players = await _standing(s, uid, key)
        weak = await _save_weak(s, uid, key, res)
    record = prev is None or (pct, -ms) > (prev["pct"], -prev["ms"])
    return web.json_response({"pct": pct, "ms": ms, "record": record, "best": best, "players": players, "weak": weak})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/sd/index", api_sd_index)
    r.add_get("/api/sd/book/{code:[A-Za-z0-9_]+}", api_sd_book)
    r.add_get("/api/sd/xarita", api_sd_xarita)
    r.add_post("/api/sd/finish", api_sd_finish)
