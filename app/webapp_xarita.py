"""Veb-ilova: Xarita o'yini (xaritada joyni topish).

Xaritalar app/assets/xarita/*.json da (tools/xarita_build.py yasaydi, manba: Natural Earth).
Reyting: har o'quvchi faqat o'z o'rni va natijasini ko'radi.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from aiohttp import web
from sqlalchemy import and_, func, or_, select

from .db import SessionLocal
from .models import MapScore

log = logging.getLogger(__name__)
MAP_DIR = Path(__file__).parent / "assets" / "xarita"
MAPS = ("uzb", "dunyo", "tarix", "davlat")


def _err(message: str, status: int = 400):
    return web.json_response({"error": message}, status=status)


@lru_cache(maxsize=None)
def _raw(name: str) -> bytes:
    return (MAP_DIR / f"{name}.json").read_bytes()


@lru_cache(maxsize=None)
def set_sizes() -> dict[str, int]:
    out = {}
    for name in MAPS:
        for st in json.loads(_raw(name))["sets"]:
            out[st["key"]] = len(st["ids"])
    return out


async def api_x_map(request):
    name = request.match_info["name"]
    if name not in MAPS:
        return _err("Xarita topilmadi.", 404)
    resp = web.Response(body=_raw(name), content_type="application/json",
                        headers={"Cache-Control": "private, max-age=86400"})
    resp.enable_compression()
    return resp


def _best_subq(set_key: str):
    """Har o'quvchining eng yaxshi natijasi: avval foiz, keyin vaqt."""
    rn = func.row_number().over(partition_by=MapScore.user_id,
                                order_by=(MapScore.pct.desc(), MapScore.ms.asc())).label("rn")
    inner = select(MapScore.user_id, MapScore.pct, MapScore.ms, rn).where(MapScore.set_key == set_key).subquery()
    return select(inner.c.user_id, inner.c.pct, inner.c.ms).where(inner.c.rn == 1).subquery()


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
    return web.json_response({"best": {k: int(p) for k, p in rows}})


async def api_x_finish(request):
    try:
        body = await request.json()
    except Exception:
        return _err("Ma'lumot noto'g'ri.")
    key = str(body.get("set") or "")
    sizes = set_sizes()
    if key not in sizes:
        return _err("Xarita to'plami topilmadi.", 404)
    try:
        first = int(body.get("first_try"))
        ms = int(body.get("ms"))
    except (TypeError, ValueError):
        return _err("Ma'lumot noto'g'ri.")
    total = sizes[key]
    if not (0 <= first <= total) or ms < total * 200 or ms > 6 * 3600 * 1000:
        return _err("Natija qabul qilinmadi.")
    pct = round(first * 100 / total)
    uid = request["user_id"]
    async with SessionLocal() as s:
        prev, _ = await _standing(s, uid, key)
        s.add(MapScore(user_id=uid, set_key=key, total=total, first_try=first, pct=pct, ms=ms))
        await s.commit()
        best, players = await _standing(s, uid, key)
    record = prev is None or (pct, -ms) > (prev["pct"], -prev["ms"])
    return web.json_response({"pct": pct, "ms": ms, "record": record, "best": best, "players": players})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/x/map/{name:[a-z]+}", api_x_map)
    r.add_get("/api/x/best", api_x_best)
    r.add_post("/api/x/finish", api_x_finish)
