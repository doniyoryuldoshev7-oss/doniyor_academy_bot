"""«Karvon testi»: brauzerda ochiladigan alohida test sahifasi (<manzil>/test) — kompyuter va telefon uchun.

Mavzu ichida ikkita bo'lim bor: «Interaktiv» — maxsus tuzilgan savollar (services/karvon_savol.py), natijasi
karvon_results va karvon_javob jadvallarida; «Test» — bazadagi A–D savollar; imtihon shaklida yozilganlari (moslashtirish, ketma-ketlik, hukmlar)
services/savol_shakl.py orqali interaktiv ko'rinadi. To'g'ri javob, yordamlar va ball faqat serverda:
mijozga javob berilgandan keyingina yuboriladi, imtihon rejimida esa test tugagach.

Hisob qoidasi: statistika va reytingga BIRINCHI javob yoziladi («Yana bir imkon» bilan topilgani xato
hisoblanadi va «Mening xatolarim»ga tushadi). O'yin bali alohida, karvon_results jadvalida.

Kirish: Telegram orqali bir bosishda (t.me/<bot>?start=kar_<kod>) yoki Mini App'dagi tugmadan.
Kalit (X-Kv-Token) faqat KV_PATHS dagi manzillarga kiradi; bloklangan o'quvchi har so'rovda tekshiriladi.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import random
import secrets
import time
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from aiohttp import web
from sqlalchemy import func, select, text, update

from . import qtrans as _qt
from .db import SessionLocal, engine
from .models import AnswerLog, Question, Subject, TestAttempt, Topic, User
from .numfmt import pct_1
from .services import karvon_savol as ks
from .services import savol_shakl as shakl

log = logging.getLogger(__name__)

KV_PATHS = ("/api/kv/", "/api/s/qimg/", "/api/s/subjects", "/api/s/topics/", "/api/x/map/tarix")
KV_DAYS = 30
SIZES = (10, 15, 20)
TTL = timedelta(hours=26)
EXAM_SEC = 120            # imtihon rejimi: har savolga 2 daqiqa (sertifikatdagidek: 45 savol, 90 daqiqa)
EXAM_GRACE = 15
HELPS = {"half": 3, "clue": 3, "again": 2}
UI = Path(__file__).resolve().parent / "webui" / "karvon.html"


def _err(message: str, status: int = 400):
    return web.json_response({"error": message}, status=status)


async def _json(request) -> dict:
    try:
        d = await request.json()
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------
#  Kirish kaliti va bir martalik kodlar
# ---------------------------------------------------------------
def _sig(body: str, token: str) -> str:
    key = hmac.new(b"KarvonLink", token.encode(), hashlib.sha256).digest()
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()[:32]


def make_kv_token(tg_id: int, token: str, now: float | None = None) -> str:
    body = f"{int(tg_id)}.{int((now or time.time()) + KV_DAYS * 86400)}"
    return f"{body}.{_sig(body, token)}"


def verify_kv_token(value: str, token: str, now: float | None = None) -> dict | None:
    parts = str(value or "").split(".")
    if len(parts) != 3 or not token or not parts[0].isdigit() or not parts[1].isdigit():
        return None
    if not hmac.compare_digest(parts[2].encode(), _sig(f"{parts[0]}.{parts[1]}", token).encode()):
        return None
    if int(parts[1]) < (now or time.time()):
        return None
    return {"id": int(parts[0])}


_LOGINS: dict[str, dict] = {}
_LOGIN_TTL = 600


def _purge() -> None:
    now = time.time()
    for k in [k for k, v in _LOGINS.items() if now - v["t"] > _LOGIN_TTL]:
        _LOGINS.pop(k, None)


def new_code(tg_id: int | None = None) -> str:
    _purge()
    code = secrets.token_urlsafe(18)
    _LOGINS[code] = {"t": time.time(), "tg": tg_id}
    return code


def approve_login(code: str, tg_id: int) -> bool:
    _purge()
    rec = _LOGINS.get(code or "")
    if rec is None or rec["tg"] is not None:
        return False
    rec["tg"] = int(tg_id)
    return True


# ---------------------------------------------------------------
#  Kimga ochiq: avval faqat bot egasiga (SUPERADMIN_IDS), u /test dagi tugma bilan o'quvchilarga ochadi
# ---------------------------------------------------------------
KV_OPEN = "karvon_ochiq"


async def is_open() -> bool:
    from .services.kv import kv_get

    return await kv_get(KV_OPEN) == "1"


async def set_open(on: bool) -> None:
    from .services.kv import kv_set

    await kv_set(KV_OPEN, "1" if on else "0")


async def can_use(tg_id: int) -> bool:
    from .admin_roles import is_superadmin

    return is_superadmin(tg_id) or await is_open()


CLOSED = "Karvon testi hali ochilmagan. Hozircha testlarni bot yoki ilovada ishlang."


def _gate(handler):
    async def wrapped(request):
        if not await can_use(request["tg_id"]):
            return _err(CLOSED, 403)
        return await handler(request)
    return wrapped


async def api_kv_ready(request):
    """Mini App mavzu ekranida «Brauzerda ishlash» tugmasi chiqsinmi."""
    return web.json_response({"on": await can_use(request["tg_id"])})


def page_url(tg_id: int, request=None) -> str | None:
    """Kirilgan holda ochiladigan 10 daqiqalik havola."""
    from .web_crop import public_base_url

    base = public_base_url() or (f"https://{request.host}" if request is not None else "")
    return f"{base.rstrip('/')}/test?n={new_code(tg_id)}" if base else None


async def kvl_new(request):
    from .webapp_saralash import _bot_username

    _purge()
    if sum(1 for v in _LOGINS.values() if v["tg"] is None) > 500:
        return _err("Hozir juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", 429)
    try:
        user = await _bot_username()
    except Exception:  # noqa: BLE001
        return _err("Bot bilan bog'lanib bo'lmadi. Qayta urinib ko'ring.", 503)
    code = new_code()
    return web.json_response({"code": code, "url": f"https://t.me/{user}?start=kar_{code}"})


async def kvl_check(request):
    from .config import settings

    _purge()
    code = request.query.get("n", "")
    rec = _LOGINS.get(code)
    if rec is None:
        return web.json_response({"expired": True})
    if rec["tg"] is None:
        return web.json_response({"wait": True})
    _LOGINS.pop(code, None)
    return web.json_response({"token": make_kv_token(rec["tg"], settings.bot_token)})


async def api_kv_link(request):
    if not request.headers.get("X-Init-Data"):
        return _err("Havolani Telegram ichidagi veb-ilovadan oling.", 403)
    return web.json_response({"url": page_url(request["tg_id"], request)})


async def test_page(request):
    return web.FileResponse(UI, headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff",
                                         "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})


# ---------------------------------------------------------------
#  Seans (bazada: qurilma almashsa yoki bot qayta ishga tushsa ham davom etadi)
# ---------------------------------------------------------------
_ready = False


async def _ensure() -> None:
    global _ready
    if _ready:
        return
    pk = "SERIAL PRIMARY KEY" if engine.dialect.name == "postgresql" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    async with engine.begin() as conn:
        await conn.execute(text(
            "CREATE TABLE IF NOT EXISTS karvon_tests (user_id INTEGER PRIMARY KEY, sid VARCHAR(40) NOT NULL, "
            "st TEXT NOT NULL, created_at TIMESTAMP NOT NULL)"))
        await conn.execute(text(
            f"CREATE TABLE IF NOT EXISTS karvon_results (id {pk}, user_id INTEGER NOT NULL, attempt_id INTEGER, "
            "topic_id INTEGER NOT NULL, mode VARCHAR(10) NOT NULL, total INTEGER NOT NULL, correct INTEGER NOT NULL, "
            "points INTEGER NOT NULL, helped INTEGER NOT NULL, sure_ok INTEGER NOT NULL, sure_bad INTEGER NOT NULL, "
            "secs INTEGER NOT NULL, created_at TIMESTAMP NOT NULL)"))
        # interaktiv savollarga javoblar (savol_id — assets/karvon dagi doimiy raqam)
        await conn.execute(text(
            f"CREATE TABLE IF NOT EXISTS karvon_javob (id {pk}, result_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
            "savol_id INTEGER NOT NULL, ok BOOLEAN NOT NULL, first_ok BOOLEAN NOT NULL, created_at TIMESTAMP NOT NULL)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_karvon_javob_user ON karvon_javob (user_id, savol_id)"))
    _ready = True


async def _save_new(user_id: int, st: dict) -> str:
    await _ensure()
    sid, now = secrets.token_urlsafe(18), datetime.utcnow()
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM karvon_tests WHERE user_id = :u OR created_at < :old"),
                           {"u": user_id, "old": now - TTL})
        await conn.execute(text("INSERT INTO karvon_tests (user_id, sid, st, created_at) VALUES (:u, :s, :st, :n)"),
                           {"u": user_id, "s": sid, "st": json.dumps(st, ensure_ascii=False), "n": now})
    return sid


async def _load(conn, user_id: int, sid: str | None, lock: bool = False):
    sql = "SELECT sid, st, created_at FROM karvon_tests WHERE user_id = :u"
    if lock and engine.dialect.name == "postgresql":
        sql += " FOR UPDATE"
    row = (await conn.execute(text(sql), {"u": user_id})).fetchone()
    if row is None or (sid is not None and row[0] != str(sid)):
        return None, None
    created = row[2] if isinstance(row[2], datetime) else datetime.fromisoformat(str(row[2]))
    if created < datetime.utcnow() - TTL:
        return None, None
    return row[0], json.loads(row[1])


async def _store(conn, user_id: int, st: dict) -> None:
    await conn.execute(text("UPDATE karvon_tests SET st = :st WHERE user_id = :u"),
                       {"st": json.dumps(st, ensure_ascii=False), "u": user_id})


# ---------------------------------------------------------------
#  Sof mantiq
# ---------------------------------------------------------------
@lru_cache(maxsize=1)
def _dots() -> dict:
    raw = json.loads((Path(__file__).parent / "assets" / "xarita" / "tarix.json").read_bytes())
    return {d["name"]: [d["x"], d["y"]] for d in raw["dots"]}


def _opts(q) -> dict:
    return {"A": q.option_a or "", "B": q.option_b or "", "C": q.option_c or "", "D": q.option_d or ""}


def build(q, tr=None) -> dict:
    """Savol -> {"v": mijoz ko'radigan qism, "c": to'g'ri javob, "m": {harf: javob} yoki None, "cl": dalil bormi}."""
    right = (q.correct_option or "").strip().upper()
    base = {"t": q.text or "", "o": _opts(q)}
    shape = shakl.parse(base["t"], base["o"], right, bool(q.image_path))
    view = {"t": base["t"], "o": dict(base["o"])}
    if tr is not None:
        _qt._apply(view, tr)
        if shape:
            loc = shakl.parse(view["t"], view["o"], right, bool(q.image_path))
            same = loc and loc["k"] == shape["k"] and loc["map"] == shape["map"] and len(loc["items"]) == len(shape["items"])
            shape = loc if same else None
    if shape:
        v = {"id": q.id, "k": shape["k"], "t": shape["t"], "items": shape["items"], "img": False}
        if shape["k"] == "match":
            v["right"] = shape["right"]
        return {"v": v, "c": shape["c"], "m": shape["map"], "cl": False}
    v = {"id": q.id, "k": "one", "t": view["t"], "o": view["o"], "img": bool(q.image_path)}
    if not q.image_path:
        p = shakl.pins(base["o"], _dots())
        if p:
            v["pins"] = p
    # dalil faqat o'zbekcha izohdan yasaladi (boshqa tilda javob so'zi yashirinmay qolishi mumkin)
    return {"v": v, "c": right, "m": None, "cl": tr is None and bool(shakl.clue(q.explanation, base["o"].get(right)))}


def clean_answer(it: dict, value):
    """Mijoz javobini tekshirib, bir xil shaklga keltiradi; noto'g'ri bo'lsa None."""
    if "s" in it:
        return ks.clean(it, value)
    k = it["v"]["k"]
    if k == "one":
        v = str(value or "").strip().upper()
        return v if v in ("A", "B", "C", "D") else None
    if not isinstance(value, list) or any(type(x) is not int for x in value) or len(set(value)) != len(value):
        return None
    n = len(it["v"]["items"])
    top = len(it["v"]["right"]) if k == "match" else n
    if not value or any(not 0 <= x < top for x in value):
        return None
    if k == "multi":
        return sorted(value)
    return value if len(value) == n else None


def letter(it: dict, v) -> str:
    if "s" in it:
        return "?"
    return v if it["v"]["k"] == "one" else shakl.letter_of({"map": it["m"]}, v)


def half_of(it: dict, rnd=random) -> dict | None:
    """50/50: savol turiga qarab nimani yengillashtirish. Foydasi bo'lmasa None."""
    if "s" in it:
        return ks.half(it, rnd)
    k, c = it["v"]["k"], it["c"]
    if k == "one":
        return {"cut": sorted(rnd.sample([x for x in "ABCD" if x != c], 2))}
    n = len(it["v"]["items"])
    if k == "multi":
        wrong = [i for i in range(n) if i not in c]
        return {"cut": sorted(rnd.sample(wrong, (len(wrong) + 1) // 2))} if wrong else None
    return {"lock": c[: n // 2]} if n >= 3 else None


def judge(it: dict, v) -> tuple[bool, list | None]:
    return ks.judge(it, v) if "s" in it else (v == it["c"], None)


def points(ok: bool, used: int, sure: bool) -> int:
    return (max(25, 100 - 25 * used) + (50 if sure else 0)) if ok else (-50 if sure else 0)


def pick_mix(items: list[dict], size: int, rnd=random) -> list[dict]:
    """items muhimligi bo'yicha tartiblangan (avval ishlanmaganlari). Yarmigacha interaktiv savol olinadi."""
    pool = items[: size * 3]
    fun = [x for x in pool if x["v"]["k"] != "one" or x["v"].get("pins")][: size // 2]
    ids = {x["v"]["id"] for x in fun}
    out = fun + [x for x in pool if x["v"]["id"] not in ids][: size - len(fun)]
    rnd.shuffle(out)
    return out


def _find(st: dict, qid) -> dict | None:
    return next((x for x in st["q"] if type(qid) is int and x["v"]["id"] == qid), None)


def _late(st: dict, grace: int = EXAM_GRACE) -> bool:
    return bool(st.get("end")) and time.time() > st["end"] + grace


def _public(sid: str, st: dict) -> dict:
    exam = st["mode"] == "imtihon"
    a = {}
    for qid, r in st["a"].items():
        a[qid] = {"v": r["v"]} if exam else {k: r[k] for k in ("v", "ok", "pt")}
    suhbat = {k: ks.suhbat_holati(it, d) for k, d in (st.get("d") or {}).items() if k not in st["a"] and (it := _find(st, int(k)))}
    return {"sid": sid, "mode": st["mode"], "topic": st["topic"], "retry": bool(st.get("retry")), "bolim": st.get("bolim", "test"), "d": suhbat,
            "questions": [{**x["v"], "clue": x["cl"], "half": half_of(x) is not None} for x in st["q"]],
            "a": a, "h": {} if exam else {k: {x: y for x, y in v.items() if x != "first"} for k, v in st["h"].items()},
            "left": st["left"], "pts": None if exam else st["pts"],
            "sec": max(0, int(st["end"] - time.time())) if st.get("end") else None}


# ---------------------------------------------------------------
#  API
# ---------------------------------------------------------------
GONE = "Bu test tugagan yoki boshqa oynada yangi test boshlangan."


async def api_kv_me(request):
    async with SessionLocal() as s:
        u = await s.get(User, request["user_id"])
    await _ensure()
    async with engine.connect() as conn:
        sid, st = await _load(conn, request["user_id"], None)
    active = None
    if st:
        active = {"topic": st["topic"]["name"], "done": len(st["a"]), "total": len(st["q"]), "mode": st["mode"]}
    return web.json_response({"name": u.full_name, "active": active, "sizes": SIZES})


async def api_kv_topic(request):
    """Mini App yoki botdan tanlangan mavzu bilan kelganda: nomi va savollar soni."""
    from .services.limit import can_take_topic
    from .webapp_oquvchi import _closed

    tid = int(request.match_info["id"])
    if not await can_take_topic(request["tg_id"], tid):
        return web.json_response({"error": "Bu fan uchun limit kerak. Limitni botdagi «📚 Fanlar» bo'limidan olasiz.", "limit": True}, status=402)
    async with SessionLocal() as s:
        topic = await s.get(Topic, tid)
        n = int(await s.scalar(select(func.count(Question.id)).where(Question.topic_id == tid, *_closed())) or 0)
        sub = await s.get(Subject, topic.subject_id) if topic else None
        await ks.bazani_oqi(s)
    inter = len(ks.mavzu_savollari(sub.name, topic.name)) if sub else 0
    if topic is None or not (n or inter):
        return _err("Bu mavzuda hozircha test yo'q.", 404)
    return web.json_response({"id": tid, "name": topic.name, "count": n, "inter": inter})


async def api_kv_topics(request):
    """Fan mavzulari: oddiy ro'yxatning o'zi, har mavzuda interaktiv savollar soni bilan."""
    from .webapp_oquvchi import api_s_topics

    r = await api_s_topics(request)
    if r.status != 200:
        return r
    d = json.loads(r.text)
    async with SessionLocal() as s:
        await ks.bazani_oqi(s)
    for t in d["topics"]:
        t["inter"] = len(ks.mavzu_savollari(d["subject"]["name"], t["name"]))
    return web.json_response(d)


async def _inter_items(user_id: int, tid: int, topic, size, retry) -> list[dict]:
    """Avval ishlanmaganlari, keyin xato qilinganlari, oxirida topilganlari. retry — shu natijadagi xatolar."""
    async with SessionLocal() as s:
        sub = await s.get(Subject, topic.subject_id)
        await ks.bazani_oqi(s)
    rows = ks.mavzu_savollari(sub.name, topic.name) if sub else []
    await _ensure()
    async with engine.connect() as conn:
        old = (await conn.execute(text(
            "SELECT savol_id, first_ok, result_id FROM karvon_javob WHERE user_id = :u ORDER BY id"), {"u": user_id})).fetchall()
    if retry is not None:
        bad = {r[0] for r in old if r[2] == retry and not r[1]}
        rows = [q for q in rows if q["id"] in bad]
    last = {r[0]: r[1] for r in old}
    random.shuffle(rows)
    rows.sort(key=lambda q: 0 if q["id"] not in last else 1 if not last[q["id"]] else 2)
    rows = rows[: SIZES[-1] if retry is not None else size]
    random.shuffle(rows)
    return [ks.build(q) for q in rows]


async def api_kv_state(request):
    await _ensure()
    async with engine.connect() as conn:
        sid, st = await _load(conn, request["user_id"], None)
    return web.json_response(_public(sid, st)) if st else _err(GONE, 410)


async def _status(s, user_id: int, tid: int) -> tuple[set, set]:
    """(ishlangan savollar, hali tuzatilmagan xatolar) — shu mavzu bo'yicha."""
    rows = (await s.execute(
        select(AnswerLog.question_id, AnswerLog.is_correct, AnswerLog.resolved)
        .join(TestAttempt, AnswerLog.attempt_id == TestAttempt.id)
        .join(Question, Question.id == AnswerLog.question_id)
        .where(TestAttempt.user_id == user_id, Question.topic_id == tid))).all()
    return {r[0] for r in rows}, {r[0] for r in rows if not r[1] and not r[2]}


async def api_kv_start(request):
    from .services.limit import can_take_topic
    from .webapp_oquvchi import _closed

    body = await _json(request)
    mode = "imtihon" if body.get("mode") == "imtihon" else "mashq"
    retry, retry_i = body.get("retry"), body.get("retry_i")
    uid = request["user_id"]
    if retry_i is not None:
        await _ensure()
    async with SessionLocal() as s:
        if retry_i is not None:
            tid = await s.scalar(text("SELECT topic_id FROM karvon_results WHERE id = :i AND user_id = :u"),
                                 {"i": retry_i, "u": uid}) if type(retry_i) is int else None
            if tid is None:
                return _err("Test topilmadi.", 404)
            mode = "mashq"
        elif retry is not None:
            att = await s.get(TestAttempt, retry) if type(retry) is int else None
            if att is None or att.user_id != uid:
                return _err("Test topilmadi.", 404)
            tid, mode = att.topic_id, "mashq"
        else:
            tid = body.get("topic_id")
        topic = await s.get(Topic, tid) if type(tid) is int else None
    if topic is None:
        return _err("Mavzu topilmadi.", 404)
    if not await can_take_topic(request["tg_id"], tid):
        return web.json_response({"error": "Bu fan uchun limit kerak. Limitni botdagi «📚 Fanlar» bo'limidan olasiz.", "limit": True}, status=402)
    size = body.get("size") if body.get("size") in SIZES else SIZES[0]
    if retry_i is not None or body.get("bolim") == "inter":
        items = await _inter_items(uid, tid, topic, size, retry_i)
        if not items:
            return _err("Bu mavzuda hozircha interaktiv savol yo'q.")
        return await _boshla(uid, topic, items, mode, "inter", retry_i is not None)
    async with SessionLocal() as s:
        cond = [Question.topic_id == tid, *_closed()]
        if retry is not None:
            cond.append(Question.id.in_(select(AnswerLog.question_id).where(
                AnswerLog.attempt_id == retry, AnswerLog.is_correct.is_(False))))
        qs = list((await s.scalars(select(Question).where(*cond))).all())
        seen, wrong = await _status(s, uid, tid)
        user = await s.get(User, uid)
        lang = (user.lang or "uz").strip().lower()[:2]
        trs = await _qt.load(s, [q.id for q in qs], lang)
    if not qs:
        return _err("Bu mavzuda hozircha test yo'q.")
    random.shuffle(qs)
    qs.sort(key=lambda q: 0 if q.id not in seen else 1 if q.id in wrong else 2)
    built = [build(q, trs.get(q.id)) for q in qs[: SIZES[-1] * 3]]
    items = pick_mix(built, min(size, len(built)) if retry is None else min(SIZES[-1], len(built)))
    return await _boshla(uid, topic, items, mode, "test", retry is not None)


async def _boshla(uid: int, topic, items: list[dict], mode: str, bolim: str, retry: bool):
    now = time.time()
    st = {"mode": mode, "bolim": bolim, "topic": {"id": topic.id, "name": topic.name}, "q": items, "a": {}, "h": {}, "pts": 0,
          "left": dict(HELPS) if mode == "mashq" else {k: 0 for k in HELPS}, "t0": now, "ts": now, "retry": retry}
    if mode == "imtihon":
        st["end"] = now + EXAM_SEC * len(items)
    sid = await _save_new(uid, st)
    return web.json_response(_public(sid, st))


async def api_kv_help(request):
    body = await _json(request)
    what, qid = body.get("what"), body.get("qid")
    if what not in HELPS:
        return _err("Yordam turi noto'g'ri.")
    clue = None
    async with SessionLocal() as s:
        q = await s.get(Question, qid) if what == "clue" and type(qid) is int and qid > 0 else None
        if q is not None:
            clue = shakl.clue(q.explanation, _opts(q).get((q.correct_option or "").strip().upper()))
    await _ensure()
    async with engine.begin() as conn:
        sid, st = await _load(conn, request["user_id"], body.get("sid") or "", lock=True)
        if st is None:
            return _err(GONE, 410)
        it = _find(st, qid)
        if it is None or st["mode"] != "mashq" or str(qid) in st["a"] or it["v"]["k"] == "suhbat":
            return _err("Bu savolda yordam olib bo'lmaydi.")
        h = st["h"].setdefault(str(qid), {})
        if what not in h:
            if st["left"][what] <= 0:
                return _err("Bu yordam tugagan.")
            val = {"half": lambda: half_of(it), "clue": lambda: (it["s"]["clue"] if "s" in it else clue) if it["cl"] else None, "again": lambda: "on"}[what]()
            if not val:
                return _err("Bu savolda bu yordam yo'q.")
            h[what] = val
            st["left"][what] -= 1
            await _store(conn, request["user_id"], st)
    return web.json_response({"h": {k: v for k, v in h.items() if k != "first"}, "left": st["left"]})


async def api_kv_step(request):
    """Suhbat sahnasi: bitta javob. Berilgan javob o'zgarmaydi; qaytgan gap uning to'g'riligini bildiradi."""
    body = await _json(request)
    await _ensure()
    async with engine.begin() as conn:
        sid, st = await _load(conn, request["user_id"], body.get("sid") or "", lock=True)
        if st is None:
            return _err(GONE, 410)
        it = _find(st, body.get("qid"))
        if it is None or it["v"]["k"] != "suhbat":
            return _err("Savol topilmadi.", 404)
        if _late(st):
            return web.json_response({"late": True})
        key = str(it["v"]["id"])
        d = st.setdefault("d", {}).setdefault(key, [])
        step, v = body.get("step"), body.get("v")
        if type(step) is not int or not 0 <= step <= len(d) or step >= it["v"]["n"]:
            return _err("Suhbat boshqa oynada davom etgan. Sahifani yangilang.")
        if step == len(d):
            if type(v) is not int or not 0 <= v < len(it["s"]["steps"][step]["o"]):
                return _err("Javob noto'g'ri.")
            d.append(v)
            await _store(conn, request["user_id"], st)
    return web.json_response({"v": d[step], **ks.qadam(it, step, d[step])})


async def _why(request_uid: int, qid: int) -> str:
    async with SessionLocal() as s:
        q, u = await s.get(Question, qid), await s.get(User, request_uid)
    return (await _qt.explanation(qid, (u.lang or "uz"), q.explanation) if q else "") or ""


async def api_kv_answer(request):
    body = await _json(request)
    uid = request["user_id"]
    await _ensure()
    async with engine.begin() as conn:
        sid, st = await _load(conn, uid, body.get("sid") or "", lock=True)
        if st is None:
            return _err(GONE, 410)
        it = _find(st, body.get("qid"))
        if it is None:
            return _err("Savol topilmadi.", 404)
        if _late(st):
            return web.json_response({"late": True})
        key = str(it["v"]["id"])
        exam = st["mode"] == "imtihon"
        if key not in st["a"]:
            # suhbatda javoblar qadam-baqadam yozilgan, oxirgi so'rovdagisi hisobga olinmaydi
            v = clean_answer(it, (st.get("d") or {}).get(key) if it["v"]["k"] == "suhbat" else body.get("v"))
            if v is None:
                return _err("Javob to'liq emas.")
            ok, each = judge(it, v)
            h, sure, now = st["h"].get(key, {}), body.get("sure") is True, time.time()
            if not ok and h.get("again") == "on":
                h.update(again="used", first=letter(it, v))
                await _store(conn, uid, st)
                return web.json_response({"again": True, "h": {k: x for k, x in h.items() if k != "first"}})
            used = sum(1 for k in HELPS if k in h)
            pt = points(ok, used, sure)
            st["pts"] = max(0, st["pts"] + pt)
            st["a"][key] = {"v": v, "ok": ok, "l": letter(it, v), "sure": sure, "used": used, "pt": pt,
                            "s": min(3600, int(now - st["ts"]))}
            st["ts"] = now
            await _store(conn, uid, st)
        r = st["a"][key]
    if exam:
        return web.json_response({"saved": True})
    return web.json_response({"ok": r["ok"], "v": r["v"], "c": it["c"], "pt": r["pt"], "pts": st["pts"],
                              "each": judge(it, r["v"])[1], "e": it["s"]["e"] if "s" in it else await _why(uid, it["v"]["id"])})


async def _finish_inter(conn, uid: int, st: dict) -> dict:
    """Interaktiv bo'lim natijasi faqat Karvon jadvallariga yoziladi: bankdagi testlar statistikasi va reytingga aralashmaydi."""
    from .webapp_oquvchi import grade_of

    out, now = [], datetime.utcnow()
    for x in st["q"]:
        key = str(x["v"]["id"])
        r = st["a"].get(key)
        first = st["h"].get(key, {}).get("first")
        out.append({"id": x["v"]["id"], "ok": bool(r and r["ok"]), "clean": bool(r and r["ok"] and not first), "v": r["v"] if r else None,
                    "c": x["c"], "sure": bool(r and r["sure"]), "used": r["used"] if r else 0, "s": r["s"] if r else 0, "e": x["s"]["e"]})
    total, correct, ans = len(out), sum(x["clean"] for x in out), list(st["a"].values())
    mode = "i_xato" if st.get("retry") else "i_" + st["mode"]
    rid = await conn.scalar(text(
        "INSERT INTO karvon_results (user_id, attempt_id, topic_id, mode, total, correct, points, helped, sure_ok, sure_bad, secs, created_at) "
        "VALUES (:u, NULL, :t, :m, :n, :c, :p, :h, :so, :sb, :s, :now) RETURNING id"),
        {"u": uid, "t": st["topic"]["id"], "m": mode, "n": total, "c": correct, "p": st["pts"],
         "h": sum(1 for r in ans if r["used"]), "so": sum(1 for r in ans if r["ok"] and r["sure"]),
         "sb": sum(1 for r in ans if not r["ok"] and r["sure"]), "s": min(86400, int(time.time() - st["t0"])), "now": now})
    await conn.execute(text(
        "INSERT INTO karvon_javob (result_id, user_id, savol_id, ok, first_ok, created_at) VALUES (:r, :u, :q, :ok, :f, :now)"),
        [{"r": rid, "u": uid, "q": -x["id"], "ok": x["ok"], "f": x["clean"], "now": now} for x in out if x["v"] is not None])
    best = None if st.get("retry") else await conn.scalar(text(
        "SELECT MAX(points) FROM karvon_results WHERE user_id = :u AND topic_id = :t AND mode = :m"), {"u": uid, "t": st["topic"]["id"], "m": mode})
    return {"attempt": None, "result": rid, "bolim": "inter", "total": total, "correct": correct, "pct": pct_1(correct, total),
            "grade": grade_of(correct / total * 100), "pts": st["pts"], "best": best, "items": out, "retry": bool(st.get("retry"))}


async def api_kv_finish(request):
    from .webapp_oquvchi import grade_of

    body = await _json(request)
    uid = request["user_id"]
    await _ensure()
    async with SessionLocal() as s:
        conn = await s.connection()
        sid, st = await _load(conn, uid, body.get("sid") or "", lock=True)
        if st is None:
            return _err(GONE, 410)
        await conn.execute(text("DELETE FROM karvon_tests WHERE user_id = :u"), {"u": uid})
        if not st["a"]:
            await s.commit()
            return web.json_response({"empty": True})
        if st.get("bolim") == "inter":
            res = await _finish_inter(conn, uid, st)
            await s.commit()
            return web.json_response(res)
        ids = [x["v"]["id"] for x in st["q"]]
        user = await s.get(User, uid)
        qs = {q.id: q for q in (await s.scalars(select(Question).where(Question.id.in_(ids)))).all()}
        trs = await _qt.load(s, ids, (user.lang or "uz").strip().lower()[:2])
        tid = st["topic"]["id"]
        rows, out = [], []
        for x in st["q"]:
            qid = x["v"]["id"]
            q, r = qs.get(qid), st["a"].get(str(qid))
            if q is None:
                continue
            first = st["h"].get(str(qid), {}).get("first")
            clean = bool(r and r["ok"] and not first)     # birinchi javobning o'zi to'g'ri
            if r:
                rows.append((qid, first or r["l"], clean))
            view = {"t": "", "o": {}, "e": q.explanation}
            if qid in trs:
                _qt._apply(view, trs[qid])
            out.append({"id": qid, "ok": bool(r and r["ok"]), "clean": clean, "v": r["v"] if r else None, "c": x["c"],
                        "sure": bool(r and r["sure"]), "used": r["used"] if r else 0, "s": r["s"] if r else 0,
                        "e": view["e"] or ""})
        total, correct = len(out), sum(1 for x in rows if x[2])
        if await s.get(Topic, tid) is None or not rows:
            await s.commit()
            return _err("Bu mavzu o'chirilgan, natija saqlanmadi.", 404)
        aid = None
        if st.get("retry"):
            # xatolar ustida ishlash: yangi test hisoblanmaydi, to'g'ri topilgani «o'zlashtirildi» bo'ladi
            good = [q for q, _, ok in rows if ok]
            if good:
                mine = select(TestAttempt.id).where(TestAttempt.user_id == uid)
                await s.execute(update(AnswerLog).where(AnswerLog.attempt_id.in_(mine), AnswerLog.question_id.in_(good),
                                                        AnswerLog.is_correct.is_(False)).values(resolved=True)
                                .execution_options(synchronize_session=False))
        else:
            att = TestAttempt(user_id=uid, topic_id=tid, total=total, correct=correct, score=correct)
            s.add(att)
            await s.flush()
            aid = att.id
            for qid, sel, ok in rows:
                s.add(AnswerLog(attempt_id=aid, question_id=qid, selected_option=sel, is_correct=ok))
                if not ok and os.getenv("SMART_REVIEW_ENABLED", "0") == "1":
                    try:
                        from .services.smart_review_service import register_wrong_answer

                        await register_wrong_answer(s, user_id=uid, question_id=qid)
                    except Exception:  # noqa: BLE001
                        log.exception("karvon: smart review")
            user.total_tests = (user.total_tests or 0) + 1
            user.total_questions = (user.total_questions or 0) + total
            user.correct_answers = (user.correct_answers or 0) + correct
            user.total_score = (user.total_score or 0) + correct
        ans = st["a"].values()
        await s.flush()
        await conn.execute(text(
            "INSERT INTO karvon_results (user_id, attempt_id, topic_id, mode, total, correct, points, helped, sure_ok, sure_bad, secs, created_at) "
            "VALUES (:u, :a, :t, :m, :n, :c, :p, :h, :so, :sb, :s, :now)"),
            {"u": uid, "a": aid, "t": tid, "m": "xato" if st.get("retry") else st["mode"], "n": total, "c": correct, "p": st["pts"],
             "h": sum(1 for r in ans if r["used"]), "so": sum(1 for r in ans if r["ok"] and r["sure"]),
             "sb": sum(1 for r in ans if not r["ok"] and r["sure"]), "s": min(86400, int(time.time() - st["t0"])),
             "now": datetime.utcnow()})
        best = await conn.scalar(text(
            "SELECT MAX(points) FROM karvon_results WHERE user_id = :u AND topic_id = :t AND mode = :m"),
            {"u": uid, "t": tid, "m": st["mode"]}) if not st.get("retry") else None
        await s.commit()
    return web.json_response({"attempt": aid, "total": total, "correct": correct, "pct": pct_1(correct, total),
                              "grade": grade_of(correct / total * 100), "pts": st["pts"], "best": best, "items": out,
                              "retry": bool(st.get("retry"))})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/test", test_page)
    r.add_post("/kvl/new", kvl_new)
    r.add_get("/kvl/check", kvl_check)
    r.add_get("/api/kv/ready", api_kv_ready)
    r.add_post("/api/kv/link", _gate(api_kv_link))
    r.add_get("/api/kv/me", _gate(api_kv_me))
    r.add_get("/api/kv/state", _gate(api_kv_state))
    r.add_get("/api/kv/topic/{id:\\d{1,9}}", _gate(api_kv_topic))
    r.add_get("/api/kv/topics/{id:\\d{1,9}}", _gate(api_kv_topics))
    r.add_post("/api/kv/step", _gate(api_kv_step))
    r.add_post("/api/kv/start", _gate(api_kv_start))
    r.add_post("/api/kv/help", _gate(api_kv_help))
    r.add_post("/api/kv/answer", _gate(api_kv_answer))
    r.add_post("/api/kv/finish", _gate(api_kv_finish))
