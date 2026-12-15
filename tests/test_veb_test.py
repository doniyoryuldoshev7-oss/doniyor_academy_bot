"""Veb-ilova mavzu testi: javob faqat boshlangan testda, natija bir marta.
PostgreSQL kerak (TEST_DATABASE_URL); bo'lmasa o'tkazib yuboriladi."""
import asyncio
import os

import pytest

from tests.test_mantiq import signed

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")


def run(coro):
    return asyncio.run(coro)


async def _scenario():
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy import delete, select

    from app.db import SessionLocal, init_db, engine
    from app.models import Question, Subject, Topic, User
    from app.web_crop import create_app
    from app.webapp import setup_webapp

    await init_db()
    async with SessionLocal() as s:
        for uid in (9001, 9002):
            if not await s.scalar(select(User).where(User.telegram_id == uid)):
                s.add(User(telegram_id=uid, full_name=f"T{uid}", registration_status="approved"))
        sub = Subject(name=f"TestFan{os.getpid()}")
        s.add(sub)
        await s.flush()
        t1, t2 = Topic(name="1-mavzu", subject_id=sub.id), Topic(name="2-mavzu", subject_id=sub.id)
        s.add_all([t1, t2])
        await s.flush()
        for i in range(4):
            s.add(Question(topic_id=t1.id, text=f"Q{i}", option_a="a", option_b="b", option_c="c", option_d="d",
                           correct_option="B", is_active=True))
        other = Question(topic_id=t2.id, text="boshqa", option_a="a", option_b="b", option_c="c", option_d="d",
                         correct_option="C", is_active=True)
        s.add(other)
        await s.commit()
        tid, other_id = t1.id, other.id

    app = create_app()
    setup_webapp(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    out = {}
    try:
        H = {"X-Init-Data": signed(9001)}
        d = await (await c.post("/api/s/start", json={"topic_id": tid, "size": 4}, headers=H)).json()
        sid, qids = d["sid"], [q["id"] for q in d["questions"]]
        out["no_answers_leak"] = all("c" not in q for q in d["questions"])
        out["no_sid"] = (await c.post("/api/s/check", json={"qid": qids[0], "sel": "B"}, headers=H)).status
        out["other_q"] = (await c.post("/api/s/check", json={"sid": sid, "qid": other_id, "sel": "C"}, headers=H)).status
        out["first"] = await (await c.post("/api/s/check", json={"sid": sid, "qid": qids[0], "sel": "A"}, headers=H)).json()
        out["repick"] = await (await c.post("/api/s/check", json={"sid": sid, "qid": qids[0], "sel": "B"}, headers=H)).json()
        await c.post("/api/s/check", json={"sid": sid, "qid": qids[1], "sel": "B"}, headers=H)
        H2 = {"X-Init-Data": signed(9002)}
        out["other_user"] = (await c.post("/api/s/check", json={"sid": sid, "qid": qids[2], "sel": "B"}, headers=H2)).status
        body = {"sid": sid, "topic_id": tid, "qids": qids, "answers": [{"qid": q, "sel": "B"} for q in qids]}
        out["finish"] = await (await c.post("/api/s/finish", json=body, headers=H)).json()
        out["finish_again"] = (await c.post("/api/s/finish", json=body, headers=H)).status
        out["solve_not_mine"] = (await c.post("/api/s/error_solve", json={"qid": other_id, "sel": "C"}, headers=H)).status
    finally:
        await c.close()
        await engine.dispose()
    return out


def test_veb_test_himoyasi():
    r = run(_scenario())
    assert r["no_answers_leak"]
    assert r["no_sid"] == 410
    assert r["other_q"] == 404
    assert r["first"]["ok"] is False and r["first"]["correct"] == "B"
    assert r["repick"]["sel"] == "A" and r["repick"]["ok"] is False   # birinchi tanlov o'zgarmaydi
    assert r["other_user"] == 410
    assert (r["finish"]["total"], r["finish"]["correct"]) == (4, 1)  # mijoz "hammasi B" desa ham
    assert r["finish_again"] == 410
    assert r["solve_not_mine"] == 404
