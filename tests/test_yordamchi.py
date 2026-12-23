"""«🛠 Yordamchi»: faqat egasiga ko'rinishi, video yuklash (uzilishda ham), viktorina.

Tashqi xizmatlar o'rnida shu kompyuterdagi soxta server ishlaydi: internetga hech narsa chiqmaydi.
"""
import asyncio
import hashlib
import os
from datetime import datetime, timedelta
from types import SimpleNamespace as NS

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from app.services import ijtimoiy, yordamchi as y
from tests.test_mantiq import signed

baza = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL yo'q")
OWNER = 9101


def run(coro):
    async def go():
        from app.db import engine
        try:
            return await coro
        finally:
            await engine.dispose()
    return asyncio.run(go())


@pytest.fixture(autouse=True)
def egasi(monkeypatch):
    from app.config import settings
    monkeypatch.setenv("SUPERADMIN_IDS", str(OWNER))
    monkeypatch.setattr(settings, "admin_ids", f"1,{OWNER}")
    monkeypatch.setattr(y, "POLL_DELAY", 0)
    monkeypatch.setattr(ijtimoiy, "IG_WAIT_STEP", 0)
    y._busy.clear()


# ---------------------------------------------------------------- bazasiz
def test_izoh_chegarasi():
    assert y.izoh_matni(None) is None
    assert y.izoh_matni("a\nb\nc\nd\ne").count("\n") <= 2
    r = y.izoh_matni("x" * 400 + "\nManba: 7-sinf, 12-bet")
    assert len(r) <= 200 and r.endswith("Manba: 7-sinf, 12-bet")
    assert len(y.izoh_matni("x" * 400)) == 200


def test_yt_matn():
    assert ijtimoiy.yt_matn("Nomi\nTavsif <b>\n#tarix") == ("Nomi", "Tavsif ‹b›\n#tarix")
    nom, tavsif = ijtimoiy.yt_matn("a" * 150)
    assert len(nom) == 100 and tavsif == "a" * 150
    assert len(ijtimoiy.yt_matn("a\n" + "ў" * 5000)[1].encode()) <= 5000


def test_oauth_holati_bir_marta():
    from urllib.parse import parse_qs, urlparse
    st = parse_qs(urlparse(ijtimoiy.login_url("youtube", OWNER)).query)["state"][0]
    assert ijtimoiy.take_state("instagram", st) is None
    st = parse_qs(urlparse(ijtimoiy.login_url("youtube", OWNER)).query)["state"][0]
    assert ijtimoiy.take_state("youtube", st) == OWNER
    assert ijtimoiy.take_state("youtube", st) is None


def test_tugma_faqat_egasida():
    from app.handlers.admin._common import _owner_menu

    def bor(uid):
        return "yor:home" in [b.callback_data for r in _owner_menu(uid).inline_keyboard for b in r]
    assert bor(OWNER) and not bor(1) and not bor(555)


def test_instagram_chegaralari():
    ok = {"youtube": "K", "instagram": "@a"}
    assert y.video_mumkin({"size": 10, "duration": 60}, ok) == {"youtube": "", "instagram": ""}
    assert y.video_mumkin({"size": 400 * y.MB, "duration": 60}, ok)["instagram"]
    assert y.video_mumkin({"size": 10, "duration": 1000}, ok)["instagram"]
    assert y.video_mumkin({"size": 10}, {})["youtube"] == "ulanmagan"


# ---------------------------------------------------------------- soxta tashqi server
class Soxta:
    """YouTube va Instagram o'rnidagi server."""

    def __init__(self):
        self.data, self.size, self.drop, self.ig, self.videos = b"", 0, 1, {}, 0
        self.ig_bytes, self.publish_500 = None, False
        self.app = web.Application(client_max_size=64 * 1024 * 1024)
        self.app.router.add_route("*", "/{host}/{path:.*}", self.handle)

    async def handle(self, r):
        path = r.match_info["path"]
        if path == "token":
            return web.json_response({"access_token": "yangi", "expires_in": 3600})
        if path == "upload/youtube/v3/videos":
            assert r.headers["Authorization"] == "Bearer yangi"
            self.meta, self.size = await r.json(), int(r.headers["X-Upload-Content-Length"])
            return web.Response(headers={"Location": "https://www.googleapis.com/sessiya"})
        if path == "sessiya":
            rng = r.headers["Content-Range"]
            if not rng.startswith("bytes */"):
                body = await r.read()
                start = int(rng.split()[1].split("-")[0])
                assert start == len(self.data)
                if self.drop and start:  # bir marta: yarmi olindi, javob esa uzildi
                    self.drop -= 1
                    self.data += body[:len(body) // 2]
                    r.transport.close()
                    return web.Response()
                self.data += body
            if len(self.data) == self.size:
                self.videos += 1
                return web.json_response({"id": "VID", "status": {"privacyStatus": "public"}})
            h = {"Range": f"bytes=0-{len(self.data) - 1}"} if self.data else {}
            return web.Response(status=308, headers=h)
        if path.endswith("/media") and r.method == "POST":
            self.ig = dict(await r.post())
            async with aiohttp.ClientSession() as h, h.get(self.ig["video_url"]) as v:
                assert v.status == 200 and v.content_type == "video/mp4"
                self.ig_bytes = await v.read()
            return web.json_response({"id": "C1"})
        if path.endswith("/C1"):
            return web.json_response({"status_code": "PUBLISHED" if self.videos else "FINISHED"})
        if path.endswith("/media_publish"):
            self.videos += 1
            if self.publish_500:
                return web.json_response({"error": {"message": "unknown", "code": 1}}, status=500)
            return web.json_response({"id": "M1"})
        if path.endswith("/M1"):
            return web.json_response({"permalink": "https://www.instagram.com/reel/x/"})
        return web.Response(status=404)

    def session(self, server):
        base = str(server.make_url("/"))

        def make(total=60):
            s = aiohttp.ClientSession()

            class S:
                async def __aenter__(_):
                    return _

                async def __aexit__(_, *a):
                    await s.close()

                def __getattr__(_, name):
                    return lambda url, **kw: getattr(s, name)(base + url.replace("https://", "", 1), **kw)
            return S()
        return make


async def _ulangan(platform, **kw):
    from app.db import init_db
    await init_db()
    await ijtimoiy._save(platform, account_id="77", name="@a", access_token="t", **kw)


@baza
def test_youtube_uzilsa_davom_etadi(monkeypatch, tmp_path):
    async def go():
        await _ulangan("youtube", refresh_token="r", expires_at=datetime.utcnow() - timedelta(days=1))
        f = Soxta()
        srv = TestServer(f.app)
        await srv.start_server()
        monkeypatch.setattr(ijtimoiy, "_session", f.session(srv))
        monkeypatch.setattr(ijtimoiy, "YT_CHUNK", 256 * 1024)
        p = tmp_path / "v.mp4"
        p.write_bytes(os.urandom(1_000_003))
        foiz = []

        async def progress(n):
            foiz.append(n)
        link = await ijtimoiy.yt_upload(p, "Nom\nTavsif", progress=progress)
        await srv.close()
        assert link == "https://youtu.be/VID" and f.videos == 1 and f.drop == 0
        assert hashlib.sha256(f.data).digest() == hashlib.sha256(p.read_bytes()).digest()
        assert f.meta["snippet"]["title"] == "Nom" and foiz == sorted(foiz)
    run(go())


@baza
@pytest.mark.parametrize("javobsiz", [False, True])
def test_reels_havola_orqali(monkeypatch, tmp_path, javobsiz):
    async def go():
        from app.web_crop import create_app
        from app.webapp_yordamchi import setup
        await _ulangan("instagram", refresh_token=ijtimoiy.FB_MARK, expires_at=None)
        f = Soxta()
        f.publish_500 = javobsiz
        srv, ours = TestServer(f.app), TestServer(create_app())
        setup(ours.app)
        await srv.start_server()
        await ours.start_server()
        monkeypatch.setattr(ijtimoiy, "_session", f.session(srv))
        monkeypatch.setattr(ijtimoiy, "_base", lambda: str(ours.make_url("")).rstrip("/"))
        real = asyncio.sleep
        monkeypatch.setattr(ijtimoiy.asyncio, "sleep", lambda s: real(0))
        p = tmp_path / "v.mp4"
        p.write_bytes(os.urandom(300_000))
        r = await ijtimoiy.ig_reel(p, "matn")
        assert f.ig_bytes == p.read_bytes() and f.videos == 1 and f.ig["caption"] == "matn"
        assert ("Reels" in r) if javobsiz else r.startswith("https://www.instagram.com/")
        assert not ijtimoiy.MEDIA  # havola yopildi
        async with aiohttp.ClientSession() as h, h.get(f.ig["video_url"]) as v:
            assert v.status == 404
        await srv.close()
        await ours.close()
    run(go())


# ---------------------------------------------------------------- bot
class SoxtaBot:
    def __init__(self, fail_at=None):
        self.polls, self.texts, self.kb, self.fail_at = [], [], None, fail_at

    async def send_message(self, chat, text, **kw):
        self.texts.append((chat, text))
        return NS(message_id=len(self.texts))

    async def edit_message_text(self, text, chat_id, message_id, reply_markup=None, **kw):
        self.texts.append((chat_id, text))
        self.kb = reply_markup

    async def send_poll(self, chat, **kw):
        if self.fail_at == len(self.polls):
            raise RuntimeError("uzildi")
        self.polls.append(kw)

    async def get_file(self, fid):
        return NS(file_path="x")

    async def download_file(self, src, path, **kw):
        path.write_bytes(b"v" * 1000)


async def _kut():
    while y._tasks:
        await asyncio.gather(*y._tasks)


@baza
def test_video_birida_xato_fayl_ochiriladi(monkeypatch):
    async def go():
        await _ulangan("youtube")
        korilgan = []

        async def yt(path, *a):
            korilgan.append(path.stat().st_size)
            return "https://youtu.be/VID"

        async def ig(path, *a):
            raise ijtimoiy.IjtimoiyXato("rad <etildi>")
        monkeypatch.setattr(ijtimoiy, "yt_upload", yt)
        monkeypatch.setattr(ijtimoiy, "ig_reel", ig)
        bot, qolgan = SoxtaBot(), []

        async def on_fail(q):
            qolgan.extend(q)
        v = {"file_id": "f", "msg_id": 1, "size": 1000, "text": "Nom"}
        assert y.video_chiqar(bot, OWNER, v, ["youtube", "instagram"], on_fail)
        assert not y.video_chiqar(bot, OWNER, v, ["youtube"])  # bir vaqtda bitta
        await _kut()
        assert korilgan == [1000] and qolgan == ["instagram"] and not list(y.TMP.glob("*"))
        oxir = bot.texts[-1][1]
        assert "youtu.be/VID" in oxir and "rad &lt;etildi&gt;" in oxir and "Bir qismi" in oxir
        assert not await y.kv_get(y.JOB_KEY + "video")
    run(go())


async def _savollar():
    from app.db import SessionLocal, init_db
    from app.models import Question, Subject, Topic, User
    from sqlalchemy import select
    await init_db()
    async with SessionLocal() as s:
        for uid in (OWNER, 1):
            if not await s.scalar(select(User).where(User.telegram_id == uid)):
                s.add(User(telegram_id=uid, full_name=f"T{uid}", registration_status="approved"))
        sub = Subject(name="YorFan" + os.urandom(4).hex())
        s.add(sub)
        await s.flush()
        t = Topic(name="1-mavzu", subject_id=sub.id)
        s.add(t)
        await s.flush()

        def q(text, **kw):
            s.add(Question(**{"topic_id": t.id, "text": text, "option_a": "a", "option_b": "b<", "option_c": "c", "option_d": "d",
                              "correct_option": "B", "explanation": "izoh", "is_active": True, **kw}))
        for i in range(7):
            q(f"Savol {i} <&>")
        q("Savol 0 <&>!")  # takror matn
        q("ochirilgan", is_active=False)
        q("saralashda", review="new")
        q("uzun variant", option_a="x" * 101)
        q("rasmli", image_path="x.jpg")
        q("ochiq", question_mode="open")
        await s.commit()
        ch = -100_000_000 - sub.id
        await y.kanal_qosh(ch, "Kanal")
        return ch, sub.id, t.id


@baza
def test_viktorina_yaroqli_va_takrorsiz():
    async def go():
        ch, sid, tid = await _savollar()
        assert [f["count"] for f in await y.fanlar(ch) if f["id"] == sid] == [8]
        d = await y.qoralama(OWNER, ch, [(tid, 5)])
        assert len(d["ids"]) == 5
        assert y.qoralama_ol(d["key"], 1) is None  # boshqa admin ololmaydi
        assert y.qoralama_ol(d["key"], OWNER) and y.qoralama_ol(d["key"], OWNER) is None
        bot = SoxtaBot(fail_at=3)  # 3 tasidan keyin uziladi
        assert y.viktorina_chiqar(bot, OWNER, d)
        await _kut()
        assert len(bot.polls) == 3 and "3/5" in bot.texts[-1][1]
        d2 = await y.qoralama(OWNER, ch, [(0, 30)], sid)
        assert not set(d["ids"][:3]) & set(d2["ids"])
        bot2 = SoxtaBot()
        y.viktorina_chiqar(bot2, OWNER, d2)
        await _kut()
        for p in bot.polls + bot2.polls:
            assert p["options"][p["correct_option_id"]] == "b<" and p["question_parse_mode"] is None
        assert len(bot2.polls) == len(d2["ids"])
    run(go())


@baza
def test_viktorina_bir_nechta_mavzu():
    async def go():
        ch, _, t1 = await _savollar()
        ch2, _, t2 = await _savollar()  # boshqa fan
        d = await y.qoralama(OWNER, ch, [(t2, 3), (t1, 4), (999999, 5)])
        # ikkala mavzuda savol matnlari bir xil: takror matn olinmaydi, tartib tanlangandek
        assert [len(g["ids"]) for g in d["groups"]] == [3, 4]
        bot = SoxtaBot()
        y.viktorina_chiqar(bot, OWNER, d)
        await _kut()
        bosh = bot.texts[0][1]
        assert len(bot.polls) == 7 and "— 3 ta" in bosh and "— 4 ta" in bosh and "7 ta savol" in bosh
    run(go())


def test_uzun_royxat_xabarga_sigadi():
    import html
    d = {"groups": [{"subject": "F" * 200, "topic": f"{i}" + "<" * 200, "ids": [i], "texts": ["&" * 300]} for i in range(y.JAMI)]}
    for savol in (True, False):
        assert len(html.unescape(y.mavzular_matni(d, savol))) < 3900


@baza
def test_veb_faqat_egasiga(monkeypatch):
    async def go():
        from app import webapp_yordamchi as w
        from app.web_crop import create_app
        from app.webapp import setup_webapp
        ch, sid, tid = await _savollar()
        bot = SoxtaBot()

        async def me():
            return NS(username="b")
        bot.me = me
        monkeypatch.setattr(w, "_bot", lambda r: bot)
        app = create_app()
        setup_webapp(app)
        c = TestClient(TestServer(app))
        await c.start_server()
        E, A = {"X-Init-Data": signed(OWNER)}, {"X-Init-Data": signed(1)}
        yollar = ["/api/yor/home", f"/api/yor/subjects/{ch}", f"/api/yor/topics/{ch}/{sid}"]
        assert [(await c.get(u, headers=A)).status for u in yollar] == [403] * 3
        assert [(await c.post(f"/api/yor/{u}", json={}, headers=A)).status for u in ("login", "off", "draft", "send")] == [403] * 4
        assert [(await c.get(u, headers=E)).status for u in yollar] == [200] * 3
        d = await (await c.post("/api/yor/draft", json={"channel": str(ch), "picks": [{"topic": tid, "count": 5}]}, headers=E)).json()
        r = [(await c.post("/api/yor/send", json={"key": d["key"]}, headers=E)).status for _ in range(2)]
        await _kut()
        assert r == [200, 400] and len(bot.polls) == 5
        assert (await c.get("/oauth/youtube/callback?state=x&code=y")).status == 200
        assert (await c.get("/media/yoq")).status == 404
        assert (await (await c.get("/api/g/me", headers=A)).json())["owner"] is False
        await c.close()
    run(go())


@baza
def test_zaxirada_kalit_yoq():
    import gzip

    async def go():
        from app.services.baza_zaxira import build_backup
        await _ulangan("youtube", refresh_token="MAXFIY_KALIT")
        data, _ = await build_backup()
        assert b"MAXFIY_KALIT" not in gzip.decompress(data)
    run(go())
