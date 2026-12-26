"""Karvon testi, «Interaktiv» bo'lim: savollar fayli va seans."""
import asyncio
import json
import os

import pytest

from app.services import karvon_savol as ks
from tests.test_mantiq import signed

HAMMASI = [q for rows in ks.hammasi().values() for q in rows]


def test_fayldagi_hamma_savol_yaroqli():
    raw = [q for f in ks.PAPKA.glob("*.json") for q in json.loads(f.read_bytes())["savollar"]]
    assert raw and len(HAMMASI) == len(raw) == len({q["id"] for q in raw})


def test_togri_javob_tan_olinadi_va_sirlar_yashirin():
    for q in HAMMASI:
        it = ks.build(q)
        assert ks.judge(it, ks.clean(it, q["c"]))[0], q["id"]
        assert not {"c", "a", "e", "clue", "steps", "need"} & set(it["v"]), q["id"]
        assert "y" not in it["v"].get("first", {})
        for _ in range(20):
            h = ks.half(it)
            if q["k"] == "year":
                assert h["range"][0] <= q["c"] <= h["range"][1]
            elif h and "cut" in h:
                assert not set(h["cut"]) & set(q["c"])


def test_yozma_javob_va_yil():
    o = ks.build({"id": 1, "k": "open", "t": "?", "f": ["a"], "a": [["afrigiylar"]], "c": ["Afrig‘iylar"], "manba": "m", "mavzu": "7-ozb/3"})
    assert ks.judge(o, ["  AFRIG'IYLAR. "])[0] and not ks.judge(o, ["qang"])[0]
    y = ks.build({"id": 2, "k": "year", "t": "?", "lo": 300, "hi": 700, "c": 476, "manba": "m", "mavzu": "7-ozb/1"})
    assert ks.judge(y, 486)[0] and not ks.judge(y, 487)[0] and ks.clean(y, 701) is None and ks.clean(y, "476") is None


def test_mavzu_moslash():
    n = lambda m: {q["mavzu"] for q in ks.mavzu_savollari("7-sinf O‘zbekiston tarixi", m)}
    assert n("3–4-mavzular. IV–VII asrlarda Xorazm") == {"7-ozb/3"} and n("5-mavzu. Xioniylar") == {"7-ozb/5"}
    assert not n("8–9-mavzular. Turk xoqonligi") and not ks.mavzu_savollari("7-sinf Jahon tarixi", "3-mavzu. X")


def test_xato_savol_tushib_qoladi():
    good = {"id": 1, "k": "pick", "t": "?", "txt": ["a", "b"], "sel": [["x", "y"]], "c": [1], "mavzu": "7-ozb/1"}
    assert ks.xato(good, set()) is None
    assert ks.xato({**good, "c": [2]}, set()) and ks.xato({**good, "txt": ["a"]}, set()) and ks.xato({**good, "k": "yangi"}, set())


def test_yangi_turlar():
    tosh = {"id": 9, "mavzu": "7-ozb/1", "manba": "m", "k": "tosh", "t": "?", "n": [2, 3], "harf": ["A", "SH", "O‘", "A", "N", "K"], "c": ["O‘", "A", "SH", "A", "N"]}
    assert ks.xato(tosh, set()) is None
    assert ks.xato({**tosh, "n": [2, 2]}, set()) and ks.xato({**tosh, "c": ["O‘", "O‘", "SH", "A", "N"]}, set())
    by = {q["k"]: ks.build(q) for q in [*HAMMASI, tosh] if q["k"] in ("guvohnoma", "nom", "tosh")}
    assert len(by) == 3
    bad = {"guvohnoma": [[1, 0], [1, 0, 3], 1, None], "nom": [[3], [3, 3], [3, 4], "3,1"], "tosh": [[2, 0, 1, 0, 4], [2, 0, 1, 3], [2, 0, 1, 3, 6], "OASHAN"]}
    wrong = {"guvohnoma": [0, 0, 2], "nom": [1, 3], "tosh": [2, 0, 1, 3, 5]}
    for k, it in by.items():
        assert all(ks.clean(it, v) is None for v in bad[k]), k
        assert ks.clean(it, wrong[k]) == wrong[k] and not ks.judge(it, wrong[k])[0], k
        assert ks.half(it), k
    assert ks.judge(by["tosh"], [2, 3, 1, 0, 4])[0] and ks.half(by["tosh"]) == {"lock": [2, 0]}     # bir xil harfning istalgani


async def _scenario():
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy import delete, func, select

    import app.webapp_karvon as kv
    from app.config import settings
    from app.db import SessionLocal, engine, init_db
    from app.models import FaktMavzu, Subject, TestAttempt, Topic, User
    from app.services.darsliklar import sync_catalog
    from app.web_crop import create_app
    from app.webapp import setup_webapp

    kv._ready = False
    ks._baza = None
    await init_db()
    async with SessionLocal() as s:
        if not await s.scalar(select(User).where(User.telegram_id == 9201)):
            s.add(User(telegram_id=9201, full_name="Inter", registration_status="approved"))
        await s.execute(delete(FaktMavzu).where(FaktMavzu.kitob == "7-ozb"))      # joylangan mavzular fayldagilarni almashtiradi
        await sync_catalog(s)
        await s.commit()
        sub = next(x for x in (await s.scalars(select(Subject))).all() if x.name == "7-sinf O‘zbekiston tarixi")
        tid = next(t.id for t in (await s.scalars(select(Topic).where(Topic.subject_id == sub.id))).all() if t.name.startswith("3–4"))
        uid, sub_id = await s.scalar(select(User.id).where(User.telegram_id == 9201)), sub.id
    app = create_app()
    setup_webapp(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    out = {}
    by = {-q["id"]: q for q in HAMMASI}
    try:
        await kv.set_open(True)
        H = {"X-Kv-Token": kv.make_kv_token(9201, settings.bot_token)}

        async def post(path, body):
            r = await c.post("/api/kv/" + path, json=body, headers=H)
            return r.status, await r.json()

        t = (await (await c.get(f"/api/kv/topics/{sub_id}", headers=H)).json())["topics"]
        out["counts"] = [x["inter"] for x in t[:5]]
        out["topic"] = await (await c.get(f"/api/kv/topic/{tid}", headers=H)).json()
        _, d = await post("start", {"topic_id": tid, "size": 10, "mode": "mashq", "bolim": "inter"})
        out["kinds"] = sorted(q["k"] for q in d["questions"])
        sid, dlg = d["sid"], next(q["id"] for q in d["questions"] if q["k"] == "suhbat")
        out["early"] = (await post("answer", {"sid": sid, "qid": dlg, "v": by[dlg]["c"]}))[0]
        out["no_again"] = (await post("help", {"sid": sid, "qid": dlg, "what": "again"}))[0]
        wrong = (by[dlg]["c"][0] + 1) % 3
        out["steps"] = [(await post("step", {"sid": sid, "qid": dlg, "step": 0, "v": wrong}))[1]["ok"]]
        out["locked"] = (await post("step", {"sid": sid, "qid": dlg, "step": 0, "v": by[dlg]["c"][0]}))[1]["ok"]
        out["skip"] = (await post("step", {"sid": sid, "qid": dlg, "step": 3, "v": 0}))[0]
        out["resume"] = (await (await c.get("/api/kv/state", headers=H)).json())["d"][str(dlg)]
        for i in range(1, 4):
            last = (await post("step", {"sid": sid, "qid": dlg, "step": i, "v": by[dlg]["c"][i]}))[1]
            out["steps"].append(last["ok"])
        out["bye"] = last["next"]
        out["dialog"] = (await post("answer", {"sid": sid, "qid": dlg, "v": []}))[1]
        rest = [q for q in d["questions"] if q["id"] != dlg]
        yr = next(q["id"] for q in rest if q["k"] == "year")
        out["clue"] = (await post("help", {"sid": sid, "qid": yr, "what": "clue"}))[1]["h"]["clue"] == by[yr]["clue"]
        for q in rest:
            v = by[q["id"]]["c"] if q["id"] != yr else by[yr]["lo"]
            out.setdefault("ok", {})[q["id"] == yr] = (await post("answer", {"sid": sid, "qid": q["id"], "v": v}))[1]["ok"]
        out["finish"] = (await post("finish", {"sid": sid}))[1]
        _, r = await post("start", {"retry_i": out["finish"]["result"]})
        out["retry"] = [q["id"] for q in r["questions"]] == [yr] and r["retry"]
        out["retry_bad"] = (await post("start", {"retry_i": 10 ** 6}))[0]
        async with SessionLocal() as s:
            out["attempts"] = await s.scalar(select(func.count(TestAttempt.id)).where(TestAttempt.user_id == uid))
    finally:
        await c.close()
        await engine.dispose()
    return out


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")
def test_interaktiv_seans():
    r = asyncio.run(_scenario())
    assert r["counts"] == [5, 2, 6, 4, 0] and r["topic"]["inter"] == 6
    assert r["kinds"] == ["open", "open", "pick", "pick", "suhbat", "year"]
    assert r["early"] == 400 and r["no_again"] == 400 and r["skip"] == 400
    assert r["steps"] == [False, True, True, True] and r["locked"] is False      # birinchi javob o'zgarmaydi
    assert len(r["resume"]["v"]) == 1 and r["resume"]["log"][0]["ok"] is False and r["resume"]["step"]["o"]
    assert "o" not in r["bye"] and r["dialog"]["ok"] and r["clue"]
    assert r["ok"] == {False: True, True: False}
    assert (r["finish"]["total"], r["finish"]["correct"], r["finish"]["attempt"]) == (6, 5, None)
    assert r["retry"] and r["retry_bad"] == 404 and r["attempts"] == 0
