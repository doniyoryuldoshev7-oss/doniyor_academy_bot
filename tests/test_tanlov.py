"""🧩 Tanlash: to'plam, tanlov, bazaga va Karvonga joylash, namuna."""
import asyncio
import io
import json
import os
import zipfile

import pytest

from app.services import tanlov as T
from tests.test_mantiq import signed

baza = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")
KITOB, MAVZU = "7-ozb", 6        # katalogdagi haqiqiy mavzu, fayldagi interaktivi yo'q


def test_savol(n, c=0):
    return {"s": f"{n}-savol matni qanday?", "v": [f"{n}a", f"{n}b", f"{n}c", f"{n}d"], "c": c}


test_savol.__test__ = False
PICK = {"k": "pick", "t": "To'ldiring", "txt": ["a ", " b"], "sel": [["x", "y"]], "c": [1], "e": "izoh", "clue": "dalil"}
TOSH = {"k": "tosh", "t": "Toshga o'ying", "n": [3], "harf": ["O", "N", "O", "X"], "c": ["N", "O", "X"], "e": "izoh"}


def paket(**qosh):
    f = [{"kod": str(i), "matn": f"Fakt {i}", "t": [{"id": "BI", "i": "Izoh", "p": "3", **test_savol(f"{i}1")}, {"id": "TE", **test_savol(f"{i}2")}, {"id": "BI2", **test_savol(f"{i}3")}],
          "q": [{"kalit": f"k{i}", "savol": PICK}, {"kalit": "birga", "savol": TOSH, "birga": ["1", "2"]}]} for i in (1, 2, 3)]
    return {"tur": "tanlov", "kitob": KITOB, "manba": "Darslik", "mavzular": [{"mavzu": MAVZU, "faktlar": f, "bog": [{**test_savol("bog"), "f": ["1", "3"]}], **qosh}]}


def zipla(d, **fayl):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("tanlov.json", json.dumps(d))
        for k, v in fayl.items():
            z.writestr(k + ".json", json.dumps(v))
    return b.getvalue()


def test_paket_oqish():
    assert T.paket_oqish(zipla(paket()))["kitob"] == KITOB
    assert T.paket_oqish(b"zip emas") is None
    for buz in (lambda d: d["mavzular"][0]["faktlar"][0]["t"][0].update(c=4), lambda d: d["mavzular"][0]["faktlar"][0]["t"][0].update(id="BI2"),
                lambda d: d["mavzular"][0]["faktlar"][0]["t"][0].update(v=["a", "a", "b", "c"]), lambda d: d["mavzular"][0]["bog"][0].pop("s"),
                lambda d: d["mavzular"][0]["faktlar"][0]["q"][0].update(savol={**PICK, "c": [5]}), lambda d: d.update(kitob="../x")):
        d = paket()
        d = json.loads(json.dumps(d))
        buz(d)
        with pytest.raises(ValueError, match="buzilgan"):
            T.paket_oqish(zipla(d))


def test_javob_harfi_teng():
    from collections import Counter
    soni = Counter()
    for i in range(8):
        v, c = T._harf(test_savol(i, c=0), soni)
        assert v[c] == f"{i}a" and len(set(v)) == 4
    assert set(soni.values()) == {2}
    v = ["a", "b", "c", "Hammasi to'g'ri"]
    assert T._harf({"v": v, "c": 0}, soni) == (v, 0)


def test_oz_test():
    assert T.oz_testlar("1. Savol matni qanday?\nA) a1\nB) b1 ++\nC) c1\nD) d1")[0]["c"] == 1
    assert T.oz_testlar("Shu haqda bitta savol tuz") == []


async def _go():
    from aiohttp.test_utils import TestClient, TestServer
    from sqlalchemy import delete, func, select

    from app.db import SessionLocal, engine, init_db
    from app.models import Fakt, FaktMavzu, FaktSavol, KarvonSavol, Question, User
    from app.services import karvon_savol as ks
    from app.services.darsliklar import sync_catalog
    from app.web_crop import create_app
    from app.webapp import setup_webapp

    await init_db()
    async with SessionLocal() as s:
        await s.execute(delete(FaktMavzu).where(FaktMavzu.kitob == KITOB, FaktMavzu.mavzu == MAVZU))
        await s.execute(delete(KarvonSavol).where(KarvonSavol.kitob == KITOB, KarvonSavol.mavzu == MAVZU))
        await sync_catalog(s)
        for uid in (1, 9001):
            if not await s.scalar(select(User).where(User.telegram_id == uid)):
                s.add(User(telegram_id=uid, full_name=f"T{uid}", registration_status="approved"))
        top = await T.topic_top(s, KITOB, MAVZU)
        assert top is not None and await T.topic_top(s, KITOB, 999) is None and await T.topic_top(s, "yoq", 1) is None
        await s.execute(delete(Question).where(Question.topic_id == top.id))
        s.add(Question(topic_id=top.id, text="22-savol matni qanday?", question_mode="closed", option_a="22a", option_b="22b", option_c="22c",
                       option_d="22d", correct_option="A", correct_answer="22a", review="ok", is_active=True))
        await s.commit()
        tid, nom = top.id, top.name
    app = create_app()
    setup_webapp(app)
    c = TestClient(TestServer(app))
    await c.start_server()
    A, O = {"X-Init-Data": signed(1)}, {"X-Init-Data": signed(9001)}

    async def post(url, body, kod=200, h=A):
        r = await c.post("/api/sr/" + url, headers=h, **({"data": body} if isinstance(body, bytes) else {"json": body}))
        assert r.status == kod, await r.text()
        return await r.json()

    async def faol():
        async with SessionLocal() as s:
            return {q.text: q for q in (await s.scalars(select(Question).where(Question.topic_id == tid, Question.is_active.is_(True)))).all()}

    async def inter():
        async with SessionLocal() as s:
            await ks.bazani_oqi(s)
        return sorted(q["k"] for q in ks.mavzu_savollari("7-sinf O‘zbekiston tarixi", nom))
    try:
        assert "yuklanmagan" in (await post("f/yukla", zipla(paket()), 400))["error"]          # avval faktlar
        fakt = {"tur": "faktlar", "kitob": {"key": KITOB, "nom": "7-sinf"}, "mavzular": [{"mavzu": MAVZU, "nom": "6-mavzu", "faktlar": [
            {"kod": str(i), "tartib": i, "bet": "3", "matn": f"Fakt {i}"} for i in (1, 2, 3, 4)]}]}
        r = await post("f/yukla", zipla(paket(), fakt=fakt))
        assert (r["yangi"], r["tanlov"]) == (4, 1)
        async with SessionLocal() as s:
            mid = await s.scalar(select(FaktMavzu.id).where(FaktMavzu.kitob == KITOB, FaktMavzu.mavzu == MAVZU))
            for f in (await s.scalars(select(Fakt).where(Fakt.mavzu_id == mid))).all():
                f.baho = "q"
            await s.commit()
        for url in ("t/tanla", "t/joyla", "t/namuna"):
            await post(url, {"mavzu": mid}, 403, O)
        assert (await c.get(f"/api/sr/t/mavzu/{mid}", headers=O)).status == 403
        d = await (await c.get(f"/api/sr/t/mavzu/{mid}", headers=A)).json()
        assert [f["kod"] for f in d["faktlar"]] == ["1", "2", "3"] and d["paketsiz"] == 1 and "savol" not in d["faktlar"][0]["q"][0]
        assert d["tanlov"]["1"] == {"qs": ["k1"], "ts": ["BI"], "oz": False, "m": "", "x": False, "ok": False}      # tavsiya belgilangan
        assert "3 ta fakt" in (await post("t/joyla", {"mavzu": mid}, 400))["error"]

        async def tanla(kod, **w):
            await post("t/tanla", {"mavzu": mid, "kod": kod, "w": w})
        await tanla("1", qs=["birga"], ts=["BI", "TE", "yolg'on"], ok=True)
        await tanla("2", qs=["birga"], ts=["TE"], ok=True, oz=True, m="Shu haqda savol tuz")
        await tanla("3", qs=["t:year", "t:kim"], ts=[], ok=True)                                             # test yo'q — tugallanmagan
        await post("t/tanla", {"mavzu": mid, "kod": "77", "w": {}}, 404)
        assert "1 ta fakt" in (await post("t/joyla", {"mavzu": mid}, 400))["error"]
        await asyncio.gather(tanla("3", qs=["t:year", "t:kim"], ts=["BI"], ok=True), tanla("bog", v=[1], ok=True))   # bir vaqtda ikki yozuv
        home = await (await c.get("/api/sr/f/home", headers=A)).json()
        assert next(m for k in home["kitoblar"] for m in k["mavzular"] if m["id"] == mid)["tanlov"] == {"jami": 3, "tanlandi": 3, "joylangan": False}

        r = await post("t/joyla", {"mavzu": mid})
        assert (r["test"], r["qoshildi"], r["bor_edi"], r["inter"], r["olindi"]) == (5, 4, 1, 1, 0)
        assert [x["kod"] for x in r["qoldi"]] == ["2", "3"]
        q = await faol()
        assert len(q) == 5 and await inter() == ["tosh"]
        x = q["11-savol matni qanday?"]
        assert x.correct_answer == "11a" == getattr(x, "option_" + x.correct_option.lower()) and x.explanation == "Izoh\n📚 Manba: Darslik, 3-bet"
        async with SessionLocal() as s:
            assert await s.scalar(select(func.count()).select_from(FaktSavol).where(FaktSavol.savol_id == q["bog-savol matni qanday?"].id)) == 2

        r = await post("t/joyla", {"mavzu": mid})                                                 # ikkinchi marta: hech narsa takrorlanmaydi
        assert (r["qoshildi"], r["bor_edi"], r["olindi"]) == (0, 0, 0) and len(await faol()) == 5

        await tanla("1", x=True, ok=True)                                                         # fakt olib tashlandi: birga interaktiv ham chiqmaydi
        await tanla("2", qs=["k2"], ts=["BI"], ok=True)
        r = await post("t/joyla", {"mavzu": mid})
        assert (r["olindi"], r["qoshildi"]) == (2, 1)
        assert set(await faol()) == {"21-savol matni qanday?", "22-savol matni qanday?", "31-savol matni qanday?", "bog-savol matni qanday?"}   # 22 bazada oldindan bor edi
        assert await inter() == ["pick"]
        await tanla("2", qs=["birga"], ts=["BI"], ok=True)
        r = await post("t/joyla", {"mavzu": mid})
        assert r["inter"] == 0 and "olib tashlagan" in r["qoldi"][0]["nima"] and await inter() == []

        await tanla("1", qs=["k1"], ts=["BI"], ok=True)                                              # qaytarildi: o'sha savolning o'zi tiklanadi
        await post("t/joyla", {"mavzu": mid})
        assert (await faol())["11-savol matni qanday?"].id == x.id

        assert (await post("f/yukla", zipla(paket(tanlov={"1": {"x": True, "ok": True}}))))["tanlov"] == 1     # qayta yuklash tanlovni o'chirmaydi
        d = await (await c.get(f"/api/sr/t/mavzu/{mid}", headers=A)).json()
        assert d["tanlov"]["1"]["x"] is False and d["joylangan"]

        n = {"mavzu": mid, "kod": "1"}
        b = await post("t/namuna", {**n, "q": "birga", "a": "start"})
        assert not {"c", "e"} & set(b["savol"]) and b["savol"]["half"]
        assert (await post("t/namuna", {**n, "q": "birga", "a": "half"}))["v"]["lock"] == [1]
        assert (await post("t/namuna", {**n, "q": "birga", "a": "answer", "v": [1, 2, 3]}))["ok"] is True      # ikki «O»dan istalgani
        await post("t/namuna", {**n, "q": "birga", "a": "answer", "v": [1, 1, 3]}, 400)
        await post("t/namuna", {**n, "q": "k1", "a": "step", "v": 0, "step": 0}, 400)
        await post("t/namuna", {**n, "q": "k2", "a": "start"}, 404)
        assert (await c.get("/app/qolip/tosh.jpg")).status == 200 and (await c.get("/app/qolip/yoq.jpg")).status == 404
    finally:
        await c.close()
        async with SessionLocal() as s:
            await s.execute(delete(FaktMavzu).where(FaktMavzu.kitob == KITOB, FaktMavzu.mavzu == MAVZU))
            await s.execute(delete(KarvonSavol).where(KarvonSavol.kitob == KITOB, KarvonSavol.mavzu == MAVZU))
            await s.commit()
        ks._baza = None
        await engine.dispose()


@baza
def test_tanlash_yoli():
    asyncio.run(_go())
