"""Karvon testi (/test): savol ko'rinishlari, kirish kaliti va test seansi."""
import asyncio
import os

import pytest

from app.services import savol_shakl as shakl
from tests.test_mantiq import signed

O = dict(zip("ABCD", ("1, 2, 3", "3, 1, 2", "2, 3, 1", "3, 2, 1")))


def test_shakl_ketma_ketlik():
    r = shakl.parse("Xronologik tartibda joylashtiring: 1) Takash; 2) Anushtegin; 3) Otsiz.", O, "C")
    assert (r["k"], r["items"], r["c"]) == ("seq", ["Takash", "Anushtegin", "Otsiz"], [1, 2, 0])
    assert shakl.letter_of(r, [0, 1, 2]) == "A" and shakl.letter_of(r, [1, 0, 2]) == "?"


def test_shakl_moslash_va_hukm():
    r = shakl.parse("Moslang: 1) Narshaxiy; 2) Xorazmiy. a) «Buxoro tarixi»; b) «Kitob surat al-arz»; c) «Hidoya»",
                    {"A": "1-a, 2-b", "B": "1-b, 2-a", "C": "1-c, 2-a", "D": "1-a, 2-c"}, "A")
    assert r["k"] == "match" and r["c"] == [0, 1] and len(r["right"]) == 3
    r = shakl.parse("To'g'ri hukmlarni toping: 1) birinchi hukm; 2) ikkinchi hukm; 3) uchinchi hukm.",
                    {"A": "1, 2", "B": "1, 3", "C": "2, 3", "D": "faqat 3"}, "B")
    assert r["k"] == "multi" and r["c"] == [0, 2]


def test_shakl_oddiy_savol_ozgarmaydi():
    assert shakl.parse("Qaysi yilda?", {"A": "1040", "B": "1097", "C": "1172", "D": "1200"}, "A") is None
    assert shakl.parse("1) a; 2) b; 3) c", O, "A", has_image=True) is None


def test_dalil_javobni_oshkor_qilmaydi():
    c = shakl.clue("Dandanaqon jangi 1040-yilda bo'lib, saljuqiylar g'aznaviylar ustidan g'alaba qozongan, Xuroson ular qo'liga o'tgan.", "1040-yilda")
    assert c and "1040" not in c


def test_kalit():
    from app.webapp_karvon import approve_login, make_kv_token, new_code, verify_kv_token

    t = make_kv_token(77, "tok", now=1000)
    assert verify_kv_token(t, "tok", now=1001) == {"id": 77}
    assert verify_kv_token(t.replace("77.", "78.", 1), "tok", now=1001) is None
    assert verify_kv_token(t, "boshqa", now=1001) is None
    assert verify_kv_token(t, "tok", now=1000 + 31 * 86400) is None
    code = new_code()
    assert approve_login(code, 5) and not approve_login(code, 6) and not approve_login("yo'q", 5)


async def _scenario():
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy import select, text

    import app.webapp_karvon as kv
    from app.config import settings
    from app.db import SessionLocal, engine, init_db
    from app.models import AnswerLog, Question, Subject, TestAttempt, Topic, User
    from app.web_crop import create_app
    from app.webapp import setup_webapp

    kv._ready = False
    await init_db()
    async with SessionLocal() as s:
        for uid in (9101, 9102):
            if not await s.scalar(select(User).where(User.telegram_id == uid)):
                s.add(User(telegram_id=uid, full_name=f"K{uid}", registration_status="approved"))
        sub = Subject(name=f"KarvonFan{os.getpid()}")
        s.add(sub)
        await s.flush()
        t = Topic(name="1-mavzu", subject_id=sub.id)
        s.add(t)
        await s.flush()
        for i in range(5):
            s.add(Question(topic_id=t.id, text=f"Q{i}", option_a="a", option_b="b", option_c="c", option_d="d", correct_option="B",
                           is_active=True, explanation="Bu savolning izohi yetarlicha uzun bo'lib, unda bir nechta foydali so'z bor."))
        s.add(Question(topic_id=t.id, text="Tartiblang: 1) Takash; 2) Anushtegin; 3) Otsiz.", option_a=O["A"], option_b=O["B"],
                       option_c=O["C"], option_d=O["D"], correct_option="C", is_active=True))
        await s.commit()
        tid = t.id
        u1 = await s.scalar(select(User).where(User.telegram_id == 9101))
        uid, before = u1.id, (u1.total_tests or 0, u1.total_questions or 0, u1.correct_answers or 0)
    app = create_app()
    setup_webapp(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    out = {}
    try:
        # egasi ochmaguncha o'quvchiga yopiq, egasiga ochiq
        S1, S2 = {"X-Init-Data": signed(9101)}, {"X-Init-Data": signed(9102)}
        await kv.set_open(False)
        os.environ["SUPERADMIN_IDS"] = "9102"
        settings.admin_ids = "9102"
        out["closed"] = [(await (await c.get("/api/kv/ready", headers=h)).json())["on"] for h in (S1, S2)]
        T = {"X-Kv-Token": kv.make_kv_token(9101, settings.bot_token)}
        out["closed_api"] = [(await c.post("/api/kv/link", json={}, headers=S1)).status, (await c.get("/api/kv/me", headers=T)).status,
                             (await c.post("/api/kv/start", json={"topic_id": tid}, headers=T)).status,
                             (await c.get("/api/kv/me", headers=S2)).status]
        await kv.set_open(True)
        out["opened"] = (await (await c.get("/api/kv/ready", headers=S1)).json())["on"]
        link = await (await c.post("/api/kv/link", json={}, headers={"X-Init-Data": signed(9101)})).json()
        code = link["url"].split("n=")[1]
        H = {"X-Kv-Token": (await (await c.get("/kvl/check", params={"n": code})).json())["token"]}
        out["code_once"] = await (await c.get("/kvl/check", params={"n": code})).json()
        H2 = {"X-Kv-Token": kv.make_kv_token(9102, settings.bot_token)}

        async def post(path, body, h=H):
            r = await c.post("/api/kv/" + path, json=body, headers=h)
            return r.status, await r.json()

        out["no_token"] = (await c.get("/api/kv/me")).status
        out["other_api"] = (await c.get("/api/s/stats", headers=H)).status
        out["page"] = [(await c.get(p)).status for p in ("/test", "/app/karvon.js", "/app/manzara.js")]
        out["map"] = sorted(set(await (await c.get("/api/x/map/tarix", headers=H)).json()) & {"rivers", "dots", "img"})
        out["topic"] = await (await c.get(f"/api/kv/topic/{tid}", headers=H)).json()
        _, d = await post("start", {"topic_id": tid, "size": 10, "mode": "mashq"})
        out["leak"] = [q for q in d["questions"] if {"c", "m", "map"} & set(q)]
        sid, seq = d["sid"], next(q["id"] for q in d["questions"] if q["k"] == "seq")
        ones = [q["id"] for q in d["questions"] if q["k"] == "one"]
        a = lambda qid, v, **k: post("answer", {"sid": sid, "qid": qid, "v": v, **k})
        out["stranger"] = (await post("answer", {"sid": sid, "qid": ones[0], "v": "B"}, H2))[0]
        out["bad_value"] = [(await a(seq, v))[0] for v in ([0, 0, 1], [0, 1], "C", [0, 1, 9], None)]
        out["seq"] = (await a(seq, [1, 2, 0], sure=True))[1]
        out["half"] = (await post("help", {"sid": sid, "qid": ones[0], "what": "half"}))[1]
        out["helped"] = (await a(ones[0], "B"))[1]
        out["reanswer"] = (await a(ones[0], "A"))[1]
        await post("help", {"sid": sid, "qid": ones[1], "what": "again"})
        out["again"] = [(await a(ones[1], "A"))[1], (await a(ones[1], "B"))[1]]
        out["wrong"] = (await a(ones[2], "D", sure=True))[1]
        out["resume"] = (await (await c.get("/api/kv/state", headers=H)).json())
        out["finish"] = (await post("finish", {"sid": sid}))[1]
        out["finish_again"] = (await post("finish", {"sid": sid}))[0]
        async with SessionLocal() as s:
            att = await s.get(TestAttempt, out["finish"]["attempt"])
            logs = (await s.scalars(select(AnswerLog).where(AnswerLog.attempt_id == att.id))).all()
            u1 = await s.get(User, uid)
            out["db"] = (att.total, att.correct, {x.question_id: (x.selected_option, x.is_correct) for x in logs})
            out["user"] = tuple(x - y for x, y in zip((u1.total_tests, u1.total_questions, u1.correct_answers), before))
        # xatolarni qayta ishlash: yangi urinish yozilmaydi, topilgani tuzatilgan bo'ladi
        _, d = await post("start", {"retry": att.id})
        out["retry_ids"] = {q["id"] for q in d["questions"]}
        await post("answer", {"sid": d["sid"], "qid": ones[2], "v": "B"})
        out["retry"] = (await post("finish", {"sid": d["sid"]}))[1]
        out["retry_stranger"] = (await post("start", {"retry": att.id}, H2))[0]
        async with SessionLocal() as s:
            out["resolved"] = {x.question_id for x in (await s.scalars(select(AnswerLog).where(AnswerLog.attempt_id == att.id, AnswerLog.resolved.is_(True)))).all()}
            out["attempts"] = len((await s.scalars(select(TestAttempt).where(TestAttempt.user_id == uid, TestAttempt.topic_id == tid))).all())
        # imtihon: yordam ham, natija ham test tugamaguncha yo'q
        _, d = await post("start", {"topic_id": tid, "size": 10, "mode": "imtihon"})
        q = next(q for q in d["questions"] if q["k"] == "one")["id"]
        out["exam"] = [d["sec"], (await post("help", {"sid": d["sid"], "qid": q, "what": "half"}))[0],
                       (await post("answer", {"sid": d["sid"], "qid": q, "v": "A"}))[1],
                       (await (await c.get("/api/kv/state", headers=H)).json())["a"]]
        async with engine.begin() as conn:
            import json
            st = json.loads(await conn.scalar(text("SELECT st FROM karvon_tests WHERE user_id = :u"), {"u": uid}))
            st["end"] -= 100000
            await conn.execute(text("UPDATE karvon_tests SET st = :s WHERE user_id = :u"), {"u": uid, "s": json.dumps(st)})
        out["late"] = (await post("answer", {"sid": d["sid"], "qid": seq, "v": [1, 2, 0]}))[1]
        out["exam_end"] = (await post("finish", {"sid": d["sid"]}))[1]
        out["ids"] = (seq, ones)
    finally:
        await c.close()
        await engine.dispose()
    return out


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")
def test_karvon_seansi(monkeypatch):
    from app.config import settings

    monkeypatch.setenv("SUPERADMIN_IDS", "")
    monkeypatch.setattr(settings, "admin_ids", settings.admin_ids)
    r = asyncio.run(_scenario())
    seq, ones = r["ids"]
    assert r["closed"] == [False, True] and r["closed_api"] == [403, 403, 403, 200] and r["opened"]
    assert r["code_once"] == {"expired": True}
    assert r["no_token"] == 401 and r["other_api"] == 401      # kalit faqat Karvon manzillariga kiradi
    assert r["page"] == [200, 200, 200] and r["map"] == ["dots", "img", "rivers"]
    assert r["topic"]["count"] == 6
    assert not r["leak"] and r["stranger"] == 410
    assert r["bad_value"] == [400] * 5
    assert r["seq"]["ok"] and r["seq"]["pt"] == 150
    assert len(r["half"]["h"]["half"]["cut"]) == 2 and "B" not in r["half"]["h"]["half"]["cut"] and r["half"]["left"]["half"] == 2
    assert r["helped"]["pt"] == 75 and r["reanswer"]["v"] == "B"
    assert r["again"][0]["again"] and "c" not in r["again"][0] and r["again"][1]["ok"]
    assert r["wrong"]["ok"] is False and r["wrong"]["pt"] == -50 and r["wrong"]["c"] == "B"
    assert len(r["resume"]["a"]) == 4 and r["resume"]["pts"] == r["finish"]["pts"] == 250
    assert (r["finish"]["total"], r["finish"]["correct"], r["finish_again"]) == (6, 2, 410)
    assert r["db"] == (6, 2, {seq: ("C", True), ones[0]: ("B", True), ones[1]: ("A", False), ones[2]: ("D", False)})
    assert r["user"] == (1, 6, 2)
    assert r["retry_ids"] == {ones[1], ones[2]} and r["retry"]["attempt"] is None and r["retry_stranger"] == 404
    assert r["resolved"] == {ones[2]} and r["attempts"] == 1
    assert 700 < r["exam"][0] <= 720 and r["exam"][1] == 400 and r["exam"][2] == {"saved": True}
    assert all(set(x) == {"v"} for x in r["exam"][3].values())
    assert r["late"] == {"late": True} and r["exam_end"]["correct"] == 0


def test_ochish_tugmasi(monkeypatch):
    """Faqat bot egasi ocha oladi; tasdiqlangandan keyin buyruqlar menyusi yangilanadi."""
    from unittest.mock import AsyncMock, MagicMock

    import app.bot_commands as bc
    import app.handlers.karvon_kirish as kk

    state = {"on": False}

    async def fake_set(on):
        state["on"] = on

    monkeypatch.setattr(kk, "is_superadmin", lambda uid: uid == 1)
    monkeypatch.setattr(kk, "set_open", fake_set)
    menu = AsyncMock()
    monkeypatch.setattr(bc, "install_commands", menu)

    def press(uid, data):
        call = MagicMock(data=data, answer=AsyncMock())
        call.from_user.id = uid
        call.message.answer, call.message.edit_text = AsyncMock(), AsyncMock()
        asyncio.run(kk.karvon_ochish(call))

    press(2, "karvon:ha:1")
    press(1, "karvon:sora:1")
    press(1, "karvon:yoq:1")
    assert state["on"] is False and not menu.called
    press(1, "karvon:ha:1")
    assert state["on"] is True and menu.await_count == 1
    press(1, "karvon:ha:0")
    assert state["on"] is False
