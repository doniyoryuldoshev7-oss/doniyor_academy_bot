"""Veb-ilovadagi mavzu testi seansi (serverda saqlanadi).

Joylashuvi: app/services/web_test.py

Test boshlanganda qaysi savollar berilgani bazaga yoziladi. Javobni tekshirish
va yakuniy natija faqat shu savollar uchun, faqat birinchi tanlangan javob
bo'yicha hisoblanadi. Shu sababli:
  * o'quvchi boshqa savollarning to'g'ri javobini so'rab ololmaydi;
  * javobni ko'rgandan keyin uni o'zgartirib bo'lmaydi;
  * bitta test natijasi faqat bir marta saqlanadi (reytingni sun'iy ko'tarib bo'lmaydi).
Seans bazada turadi: bot qayta ishga tushsa ham o'quvchi testni davom ettiradi.
"""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta

from sqlalchemy import text

from ..db import engine

TTL = timedelta(hours=26)   # mijoz testni 24 soat saqlaydi

_ready = False


async def _ensure() -> None:
    global _ready
    if _ready:
        return
    async with engine.begin() as conn:
        await conn.execute(text(
            "CREATE TABLE IF NOT EXISTS web_tests ("
            "sid VARCHAR(40) PRIMARY KEY, "
            "user_id INTEGER NOT NULL, "
            "topic_id INTEGER NOT NULL, "
            "qids TEXT NOT NULL, "
            "picks TEXT NOT NULL DEFAULT '{}', "
            "created_at TIMESTAMP NOT NULL)"
        ))
    _ready = True


async def create(user_id: int, topic_id: int, qids: list[int]) -> str:
    await _ensure()
    sid = secrets.token_urlsafe(18)
    now = datetime.utcnow()
    async with engine.begin() as conn:
        # eskirgan seanslar tozalanadi
        await conn.execute(text("DELETE FROM web_tests WHERE created_at < :old"), {"old": now - TTL})
        await conn.execute(text(
            "INSERT INTO web_tests (sid, user_id, topic_id, qids, picks, created_at) "
            "VALUES (:sid, :u, :t, :q, '{}', :now)"
        ), {"sid": sid, "u": int(user_id), "t": int(topic_id), "q": json.dumps([int(x) for x in qids]), "now": now})
    return sid


async def pick(sid: str, user_id: int, qid: int, sel: str) -> tuple[bool, str | None]:
    """Javobni yozadi. Qaytaradi: (seans_bor, yozilgan_harf).
    Savol seansda bo'lmasa: (True, None). Avval javob berilgan bo'lsa, avvalgi harf qaytadi."""
    await _ensure()
    async with engine.begin() as conn:
        row = (await conn.execute(text(
            "SELECT qids, picks, created_at FROM web_tests WHERE sid = :sid AND user_id = :u FOR UPDATE"
        ), {"sid": str(sid or ""), "u": int(user_id)})).fetchone()
        if row is None or row[2] < datetime.utcnow() - TTL:
            return False, None
        if int(qid) not in json.loads(row[0]):
            return True, None
        picks = json.loads(row[1] or "{}")
        key = str(int(qid))
        if key not in picks:
            picks[key] = sel
            await conn.execute(text("UPDATE web_tests SET picks = :p WHERE sid = :sid"),
                               {"p": json.dumps(picks), "sid": sid})
        return True, picks[key]


async def close(sid: str, user_id: int) -> dict | None:
    """Seansni yopadi (faqat bir marta). Qaytaradi: {topic_id, qids, picks} yoki None."""
    await _ensure()
    async with engine.begin() as conn:
        row = (await conn.execute(text(
            "DELETE FROM web_tests WHERE sid = :sid AND user_id = :u RETURNING topic_id, qids, picks, created_at"
        ), {"sid": str(sid or ""), "u": int(user_id)})).fetchone()
    if row is None or row[3] < datetime.utcnow() - TTL:
        return None
    return {"topic_id": int(row[0]), "qids": json.loads(row[1]),
            "picks": {int(k): v for k, v in json.loads(row[2] or "{}").items()}}
