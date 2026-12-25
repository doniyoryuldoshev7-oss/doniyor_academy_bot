"""«📖 Faktlar»: to'plamni o'qish, baholash, tushib qolgan faktni qo'shish, fakt ↔ savol bog'lanishi."""
import asyncio
import io
import json
import os
import zipfile

import pytest

from app.services import faktlar as F
from tests.test_mantiq import signed

baza = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")


def toplam(matnlar, kitob="99-test", rasm=True, **qosh):
    from PIL import Image

    fakt = [{"kod": str(i), "tartib": i, "bet": "3" if i < 3 else "4–5", "daraja": "A", "matn": m,
             "joy": {"3": [[0.1, 0.1, 0.5, 0.02]]}, "imtihon": [{"q": "Savol?", "s": "2025"}] if i == 1 else []}
            for i, m in enumerate(matnlar, 1)]
    d = {"tur": "faktlar", "kitob": {"key": kitob, "nom": "Test kitob"}, "mavzular": [{"mavzu": 1, "nom": "1-mavzu", "faktlar": fakt}], **qosh}
    b, r = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(r, "WEBP")
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("fakt.json", json.dumps(d))
        z.writestr("betlar/3.webp", r.getvalue() if rasm else b"rasm emas")
        z.writestr("betlar/../../yomon.webp", b"x")
    return b.getvalue()


def test_fakt_qatori():
    assert F.fakt_ref("Fakt: 7-ozb/1/5, a2") == [("7-ozb", 1, "5"), ("7-ozb", 1, "a2")]
    assert F.fakt_ref("Faktlar: 7-ozb/12/5") == [("7-ozb", 12, "5")]
    for x in ("Fakt: Temur 1336-yilda tug'ilgan", "Faktni toping: 7-ozb/1/5", "", "Fakt: 7-ozb/1/"):
        assert F.fakt_ref(x) is None


def test_savol_faylida_fakt():
    from app.services.savol_import import parse_text

    r = parse_text("1. Savol matni qanday?\nA) a1\nB) b1 ++\nC) c1\nD) d1\nManba: 3-bet\nFakt: 7-ozb/1/5, 12\n"
                   "2. Ikkinchi savol matni?\nA) a2\nB) b2\nC) c2 ++\nD) d2\n---\nYozma savol\na) kim => u\nFakt: 7-ozb/1/7")
    assert not r.errors
    assert [q["fakt"] for q in r.closed] == [[("7-ozb", 1, "5"), ("7-ozb", 1, "12")], []]
    assert r.closed[0]["source"] == "3-bet"
    assert r.open[0]["fakt"] == [("7-ozb", 1, "7")]


def test_buzuq_toplam():
    d, betlar = F.toplam_oqish(toplam(["Bir fakt"]))
    assert list(betlar) == [3]
    for yomon in (b"zip emas", toplam(["a"], rasm=False), toplam(["a"], kitob="../etc"), toplam(["a"], tur="boshqa"), toplam([" "])):
        with pytest.raises(ValueError, match="fakt"):
            F.toplam_oqish(yomon)
    assert F.bet_yoli("../x", 3) is None


async def _go(tmp):
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy import delete, select

    from app.db import SessionLocal, engine, init_db
    from app.models import FaktMavzu, OpenQuestion, Question, Subject, Topic, User
    from app.services.savol_import import parse_text, save_parsed
    from app.web_crop import create_app
    from app.webapp import setup_webapp

    await init_db()
    async with SessionLocal() as s:
        await s.execute(delete(FaktMavzu).where(FaktMavzu.kitob == "99-test"))
        for uid in (1, 9001):
            if not await s.scalar(select(User).where(User.telegram_id == uid)):
                s.add(User(telegram_id=uid, full_name=f"T{uid}", registration_status="approved"))
        sub = Subject(name=f"FaktFan{os.getpid()}")
        s.add(sub)
        await s.flush()
        t = Topic(name="1-mavzu", subject_id=sub.id)
        s.add(t)
        await s.commit()
        tid = t.id
    app = create_app()
    setup_webapp(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    A, O = {"X-Init-Data": signed(1)}, {"X-Init-Data": signed(9001)}

    async def post(url, body, kod=200):
        r = await c.post("/api/sr/f/" + url, json=body, headers=A)
        assert r.status == kod, await r.text()
        return await r.json()
    try:
        assert (await c.get("/api/sr/f/home", headers=O)).status == 403
        assert (await c.post("/api/sr/f/yukla", data=b"x", headers=O)).status == 403
        z = toplam(["Birinchi fakt", "Ikkinchi fakt", "Uchinchi fakt", "Tortinchi fakt"])
        r = await (await c.post("/api/sr/f/yukla", data=z, headers=A)).json()
        assert r["yangi"] == 4
        assert (await c.get("/api/sr/f/bet/99-test/3", headers=A)).status == 200
        assert (await c.get("/api/sr/f/bet/99-test/3", headers=O)).status == 403
        assert (await c.get("/api/sr/f/bet/99-test/9", headers=A)).status == 404
        home = await (await c.get("/api/sr/f/home", headers=A)).json()
        mid = next(m["id"] for k in home["kitoblar"] for m in k["mavzular"] if k["nom"] == "Test kitob")
        fs = (await (await c.get(f"/api/sr/f/mavzu/{mid}", headers=A)).json())["faktlar"]
        ids = [f["id"] for f in fs]

        await post("baho", {"id": ids[0], "baho": "q", "matn": "Birinchi fakt"})
        d = await post("baho", {"id": ids[1], "baho": "q", "matn": "Ikkinchi fakt, tuzatilgan"})
        assert (d["faktlar"][1]["baho"], d["faktlar"][1]["tasdiq"]) == ("t", True)
        await post("baho", {"id": ids[2], "baho": "t", "matn": "Uchinchi fakt"}, 400)
        d = await post("baho", {"id": ids[2], "baho": "t", "matn": "Uchinchi fakt", "izoh": "yili xato"})
        assert d["faktlar"][2]["tasdiq"] is False
        d = await post("qosh", {"id": ids[2], "matn": "Tushib qolgan fakt"})
        assert [f["kod"] for f in d["faktlar"]] == ["1", "2", "3", "a1", "4"] and d["faktlar"][3]["tasdiq"]
        await post("qosh", {"id": ids[2], "matn": "tushib qolgan  fakt"}, 400)
        ozi = d["yangi_id"]

        # yangi to'plam: baholar joyida, faqat «Claude tuzatsin» degani qayta ko'riladi
        z = toplam(["Birinchi BOSHQA", "Ikkinchi BOSHQA", "Uchinchi tuzatilgan", "Tortinchi yangi"])
        r = await (await c.post("/api/sr/f/yukla", data=z, headers=A)).json()
        assert (r["yangi"], r["yangilandi"], r["qayta"]) == (0, 1, 1)
        fs = (await (await c.get(f"/api/sr/f/mavzu/{mid}", headers=A)).json())["faktlar"]
        assert [(f["matn"], f["baho"]) for f in fs] == [
            ("Birinchi fakt", "q"), ("Ikkinchi fakt", "t"), ("Uchinchi tuzatilgan", ""), ("Tushib qolgan fakt", "q"), ("Tortinchi yangi", "")]
        d = await post("bet_qolsin", {"id": ids[2]})
        assert d["belgilandi"] == 2 and all(f["baho"] for f in d["faktlar"])

        # savollar faktga bog'lanadi; fakt o'zgarsa tekshiruvga qaytadi
        p = parse_text("1. Birinchi savol matni qanday?\nA) a1\nB) b1 ++\nC) c1\nD) d1\nFakt: 99-test/1/1, 77\n"
                       "2. Ikkinchi savol matni qanday?\nA) a2\nB) b2 ++\nC) c2\nD) d2\nFakt: 99-test/1/2\n---\nYozma savol\na) kim => u\nFakt: 99-test/1/1")
        async with SessionLocal() as s:
            await save_parsed(s, tid, p, 1)
        async with SessionLocal() as s:
            for M in (Question, OpenQuestion):
                for q in (await s.scalars(select(M).where(M.topic_id == tid))).all():
                    q.review = "ok"
                    if M is Question:
                        q.is_active = True
            await s.commit()
        d = await post("baho", {"id": ids[0], "baho": "q", "matn": "Birinchi fakt"})
        assert d["qaytdi"] == 0 and d["faktlar"][0]["savol"] == 2
        d = await post("baho", {"id": ids[0], "baho": "q", "matn": "Birinchi fakt 1336-yil"})
        assert d["qaytdi"] == 2 and d["faktlar"][0]["savol"] == 0
        st = await (await c.get(f"/api/sr/topic/{tid}", headers=A)).json()
        assert [(q["kind"], q["review"]) for q in st["questions"]] == [("q", "check"), ("o", "check")]
        assert all("1336-yil" in q["sabab"] for q in st["questions"])
        q1, o1 = st["questions"]
        st = await (await c.post("/api/sr/act", json={"kind": "q", "id": q1["id"], "action": "ok"}, headers=A)).json()
        assert len(st["questions"]) == 1
        await c.post("/api/sr/act", json={"kind": "o", "id": o1["id"], "action": "delete"}, headers=A)
        async with SessionLocal() as s:
            assert (await s.get(OpenQuestion, o1["id"])).review == "del"
            assert (await s.get(Question, q1["id"])).is_active is True
            assert await F.sabablar(s, "q", [q1["id"]]) == {}
        d = await post("baho", {"id": ids[0], "baho": "o", "matn": "Birinchi fakt 1336-yil"})
        assert d["qaytdi"] == 1

        await post("ochir", {"id": ids[1]}, 400)
        d = await post("ochir", {"id": ozi})
        assert len(d["faktlar"]) == 4
        async with SessionLocal() as s:
            mv = await s.get(FaktMavzu, mid)
            from app.webapp_faktlar import _faktlar
            matn = F.eksport_matni(mv, await _faktlar(s, mid))
        assert "2. (3-bet) [tuzatilgan] Ikkinchi fakt, tuzatilgan" in matn and "OLIB TASHLANGAN: 1 ta" in matn
    finally:
        await c.close()
        await engine.dispose()


@baza
def test_faktlar_yoli(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "BET_DIR", tmp_path / "darslik")
    asyncio.run(_go(tmp_path))
