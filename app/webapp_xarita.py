"""Veb-ilova: Xarita o'yini (xaritada joyni topish).

Xaritalar app/assets/xarita/*.json da (tools/xarita_build.py yasaydi, manba: Natural Earth),
relyef fon rasmlari shu yerda *.jpg (/app/x/<nom>.jpg — ochiq, umumiy geografiya).
Reyting: har o'quvchi faqat o'z o'rni va natijasini ko'radi.
«Qiyin joylarim»: har o'quvchining adashgan joylari (map_weak) — faqat o'ziga ko'rinadi.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from aiohttp import web
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError

from .db import SessionLocal
from .models import MapScore, MapWeak

log = logging.getLogger(__name__)
MAP_DIR = Path(__file__).parent / "assets" / "xarita"
MAPS = ("uzb", "dunyo", "tarix", "davlat")


def _err(message: str, status: int = 400):
    return web.json_response({"error": message}, status=status)


@lru_cache(maxsize=None)
def _raw(name: str) -> bytes:
    return (MAP_DIR / f"{name}.json").read_bytes()


@lru_cache(maxsize=None)
def set_ids() -> dict[str, frozenset]:
    out = {}
    for name in MAPS:
        for st in json.loads(_raw(name))["sets"]:
            out[st["key"]] = frozenset(st["ids"])
    return out


@lru_cache(maxsize=None)
def map_versions() -> dict[str, str]:
    """Har xarita faylining qisqa xeshi: fayl o'zgarsa, telefon eski nusxani xotiradan olmaydi."""
    return {name: hashlib.md5(_raw(name)).hexdigest()[:10] for name in MAPS}


def set_sizes() -> dict[str, int]:
    return {k: len(v) for k, v in set_ids().items()}


async def api_x_map(request):
    name = request.match_info["name"]
    if name not in MAPS:
        return _err("Xarita topilmadi.", 404)
    # ?v=<xesh> bilan so'ralsa, uzoq saqlanadi (fayl o'zgarsa xesh ham o'zgaradi); xeshsiz — qisqa
    fresh = request.query.get("v") == map_versions()[name]
    resp = web.Response(body=_raw(name), content_type="application/json",
                        headers={"Cache-Control": "private, max-age=2592000" if fresh else "no-cache"})
    resp.enable_compression()
    return resp


def _best_subq(set_key: str):
    """Har o'quvchining eng yaxshi natijasi: avval foiz, keyin vaqt."""
    rn = func.row_number().over(partition_by=MapScore.user_id,
                                order_by=(MapScore.pct.desc(), MapScore.ms.asc())).label("rn")
    inner = select(MapScore.user_id, MapScore.pct, MapScore.ms, rn).where(MapScore.set_key == set_key).subquery()
    return select(inner.c.user_id, inner.c.pct, inner.c.ms).where(inner.c.rn == 1).subquery()


async def api_x_img(request):
    name = request.match_info["name"]
    f = MAP_DIR / f"{name}.jpg"
    if name not in MAPS or not f.is_file():
        return _err("Rasm topilmadi.", 404)
    return web.FileResponse(f, headers={"Cache-Control": "public, max-age=604800"})


WEAK_MAX = 6


async def _weak_list(s, uid: int, set_key: str | None = None) -> dict[str, list[str]]:
    """O'quvchining qiyin joylari: eng ko'p adashganlari oldinda."""
    q = select(MapWeak.set_key, MapWeak.place).where(MapWeak.user_id == uid, MapWeak.lvl > 0)
    if set_key:
        q = q.where(MapWeak.set_key == set_key)
    rows = (await s.execute(q.order_by(MapWeak.lvl.desc(), MapWeak.updated_at.desc()))).all()
    out: dict[str, list[str]] = {}
    for k, p in rows:
        out.setdefault(k, []).append(p)
    return out


async def _update_weak(s, uid: int, set_key: str, res: dict[str, int]) -> None:
    """res: joy -> urinishlar (0 — birinchi urinishda topdi, 1–2 — keyinroq, 3 — topa olmadi)."""
    if not res:
        return
    rows = {w.place: w for w in (await s.execute(select(MapWeak).where(
        MapWeak.user_id == uid, MapWeak.set_key == set_key, MapWeak.place.in_(list(res))))).scalars()}
    now = datetime.utcnow()
    for place, t in res.items():
        w = rows.get(place)
        lvl = w.lvl if w else 0
        new = min(WEAK_MAX, lvl + 2) if t >= 3 else min(WEAK_MAX, lvl + 1) if t > 0 else max(0, lvl - 1)
        if w:
            if new != w.lvl:
                w.lvl, w.updated_at = new, now
        elif new > 0:
            s.add(MapWeak(user_id=uid, set_key=set_key, place=place, lvl=new, updated_at=now))


async def _save_weak(s, uid: int, set_key: str, res: dict[str, int]) -> list[str]:
    """Qiyin joylarni yangilab saqlaydi (bir vaqtda ikki so'rov kelsa ham natija yo'qolmaydi) va ro'yxatni qaytaradi."""
    try:
        await _update_weak(s, uid, set_key, res)
        await s.commit()
    except IntegrityError:
        await s.rollback()
        log.warning("map_weak: bir vaqtdagi yozuv, o'tkazib yuborildi (user=%s, set=%s)", uid, set_key)
    return (await _weak_list(s, uid, set_key)).get(set_key, [])


def _parse_res(raw, allowed: frozenset) -> dict[str, int] | None:
    if raw is None:
        return {}
    if not isinstance(raw, dict) or len(raw) > len(allowed):
        return None
    out = {}
    for k, v in raw.items():
        if not isinstance(k, str) or k not in allowed or not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 3:
            return None
        out[k] = v
    return out


async def _standing(s, uid: int, set_key: str):
    best = _best_subq(set_key)
    me = (await s.execute(select(best.c.pct, best.c.ms).where(best.c.user_id == uid))).first()
    total = int(await s.scalar(select(func.count()).select_from(best)) or 0)
    if not me:
        return None, total
    ahead = int(await s.scalar(select(func.count()).select_from(best).where(
        or_(best.c.pct > me.pct, and_(best.c.pct == me.pct, best.c.ms < me.ms)))) or 0)
    return {"pct": me.pct, "ms": me.ms, "rank": ahead + 1}, total


async def api_x_best(request):
    """Har bir to'plam bo'yicha o'z eng yaxshi natijasi."""
    uid = request["user_id"]
    async with SessionLocal() as s:
        rows = (await s.execute(
            select(MapScore.set_key, func.max(MapScore.pct)).where(MapScore.user_id == uid).group_by(MapScore.set_key)
        )).all()
        weak = await _weak_list(s, uid)
    return web.json_response({"best": {k: int(p) for k, p in rows}, "weak": weak, "ver": map_versions()})


async def api_x_finish(request):
    try:
        body = await request.json()
    except Exception:
        return _err("Ma'lumot noto'g'ri.")
    if not isinstance(body, dict):
        return _err("Ma'lumot noto'g'ri.")
    key = str(body.get("set") or "")
    sizes = set_sizes()
    if key not in sizes:
        return _err("Xarita to'plami topilmadi.", 404)
    res = _parse_res(body.get("res"), set_ids()[key])
    if res is None:
        return _err("Ma'lumot noto'g'ri.")
    uid = request["user_id"]
    if body.get("practice"):
        # «Qiyin joylarim» / «Xatolar ustida ishlash»: reytingga kirmaydi, faqat qiyin joylar yangilanadi
        async with SessionLocal() as s:
            weak = await _save_weak(s, uid, key, res)
        return web.json_response({"practice": True, "weak": weak})
    try:
        first = int(body.get("first_try"))
        ms = int(body.get("ms"))
    except (TypeError, ValueError):
        return _err("Ma'lumot noto'g'ri.")
    total = sizes[key]
    if not (0 <= first <= total) or ms < total * 200 or ms > 6 * 3600 * 1000:
        return _err("Natija qabul qilinmadi.")
    pct = round(first * 100 / total)
    async with SessionLocal() as s:
        prev, _ = await _standing(s, uid, key)
        s.add(MapScore(user_id=uid, set_key=key, total=total, first_try=first, pct=pct, ms=ms))
        await s.commit()
        best, players = await _standing(s, uid, key)
        weak = await _save_weak(s, uid, key, res)
    record = prev is None or (pct, -ms) > (prev["pct"], -prev["ms"])
    return web.json_response({"pct": pct, "ms": ms, "record": record, "best": best, "players": players, "weak": weak})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/x/map/{name:[a-z]+}", api_x_map)
    r.add_get("/api/x/best", api_x_best)
    r.add_post("/api/x/finish", api_x_finish)
    r.add_get("/app/x/{name:[a-z]+}.jpg", api_x_img)
