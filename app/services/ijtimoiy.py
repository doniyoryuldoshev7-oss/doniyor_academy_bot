"""Instagram va YouTube: rasmiy API orqali ulash (OAuth) va tayyor videoni joylash.

Joylashuvi: app/services/ijtimoiy.py

Video diskdagi vaqtinchalik fayldan bo'lak-bo'lak yuboriladi: xotiraga to'liq olinmaydi, bazaga yozilmaydi.
YouTube: resumable yuklash; aloqa uzilsa, qolgan joyidan davom etadi (video ikki marta chiqmaydi).
Instagram: Reels'ni o'zi havoladan oladi: fayl faqat joylash paytida /media/<token> da turadi.
Joylash faqat egasi botda tasdiqlagandan keyin chaqiriladi.
"""
from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import aiohttp
from sqlalchemy import delete, select

from ..config import settings
from ..db import SessionLocal
from ..models import SocialAccount

log = logging.getLogger(__name__)

NAMES = {"youtube": "YouTube", "instagram": "Instagram"}
GRAPH = "v26.0"
IG_SCOPES = "instagram_business_basic,instagram_business_content_publish"
YT_SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
FB_MARK = "unified"  # refresh_token ustunidagi belgi: Meta «Unified login» orqali ulangan (graph.facebook.com)
STATE_SECONDS = 600
YT_CHUNK = 8 * 1024 * 1024  # 256 KB ga karrali bo'lishi shart
YT_TRIES = 6
IG_WAIT_STEP, IG_WAIT_TRIES = 5, 144  # Reels tayyor bo'lishini 12 daqiqagacha kutamiz

_STATES: dict[str, tuple[str, int, float]] = {}  # OAuth holati: state -> (platforma, egasi, muddati)
MEDIA: dict[str, Path] = {}  # Instagram olayotgan vaqtinchalik fayllar: token -> yo'l


class IjtimoiyXato(Exception):
    """Egasiga ko'rsatiladigan tushunarli xato."""


def _base() -> str:
    from ..web_crop import public_base_url

    return public_base_url()


def config_id() -> str:
    """Meta «Unified login» konfiguratsiyasi ID si (butun Login URL qo'yilsa ham ichidan olinadi)."""
    v = settings.instagram_config_id.strip()
    m = re.search(r"config_id=(\d+)", v)
    return m.group(1) if m else v


def configured(platform: str) -> bool:
    if platform == "instagram":
        return bool(settings.instagram_app_id and settings.instagram_app_secret and _base())
    return bool(settings.google_client_id and settings.google_client_secret and _base())


def redirect_uri(platform: str) -> str:
    return f"{_base()}/oauth/{platform}/callback"


def _graph(path: str, fb: bool) -> str:
    return f"https://{'graph.facebook.com' if fb else 'graph.instagram.com'}/{GRAPH}/{path.lstrip('/')}"


def _session(total: float = 60) -> aiohttp.ClientSession:
    return aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=total, connect=30))


# ---------------------------------------------------------------
#  Ulash (OAuth)
# ---------------------------------------------------------------
def login_url(platform: str, uid: int) -> str:
    """Egasi bosadigan rasmiy kirish havolasi (10 daqiqa, bir marta amal qiladi)."""
    now = time.time()
    for k in [k for k, v in _STATES.items() if v[2] < now]:
        _STATES.pop(k, None)
    state = secrets.token_urlsafe(24)
    _STATES[state] = (platform, uid, now + STATE_SECONDS)
    q = {"redirect_uri": redirect_uri(platform), "response_type": "code", "state": state}
    if platform == "youtube":
        q |= {"client_id": settings.google_client_id, "scope": YT_SCOPES, "access_type": "offline", "prompt": "consent"}
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(q)
    q["client_id"] = settings.instagram_app_id
    if config_id():
        q["config_id"] = config_id()
        return f"https://www.facebook.com/{GRAPH}/dialog/oauth?" + urlencode(q)
    q |= {"scope": IG_SCOPES, "enable_fb_login": "0", "force_authentication": "1"}
    return "https://www.instagram.com/oauth/authorize?" + urlencode(q)


def take_state(platform: str, state: str) -> int | None:
    """Holat to'g'ri bo'lsa egasining Telegram ID si. Bir marta ishlaydi."""
    v = _STATES.pop(state or "", None)
    return v[1] if v and v[0] == platform and v[2] >= time.time() else None


async def _check(r: aiohttp.ClientResponse) -> dict:
    try:
        d = await r.json(content_type=None)
    except Exception:  # noqa: BLE001
        d = {}
    if not isinstance(d, dict):
        d = {}
    if r.status < 400 and not d.get("error"):
        return d
    err = d.get("error")
    code = err.get("code") if isinstance(err, dict) else None
    msg = str((err.get("message") if isinstance(err, dict) else d.get("error_description") or err) or f"javob {r.status}")
    if code == 200 and "blocked" in msg.lower():
        raise IjtimoiyXato("Meta ilovani vaqtincha cheklagan (API access blocked). developers.facebook.com → My Apps dagi "
                           "ogohlantirishni bajarish kerak.")
    if "youtubeSignupRequired" in str(d):
        raise IjtimoiyXato("Bu Google akkauntida YouTube kanal yo'q.")
    if "quotaExceeded" in str(d) or "uploadLimitExceeded" in str(d):
        raise IjtimoiyXato("YouTube'ning bugungi yuklash chegarasi tugagan. Ertaga qayta urining.")
    x = IjtimoiyXato(f"{msg[:300]}{f' (kod {code})' if code else ''}")
    # Meta'ning 1/2-kodlari va 5xx odatda vaqtinchalik
    x.transient = r.status >= 500 or code in (1, 2)
    raise x


async def account(platform: str) -> SocialAccount | None:
    async with SessionLocal() as s:
        return await s.get(SocialAccount, platform)


async def accounts() -> dict[str, str]:
    """Ulangan akkauntlar: platforma -> nomi."""
    async with SessionLocal() as s:
        return {a.platform: a.name for a in await s.scalars(select(SocialAccount)) if a.access_token}


async def _save(platform: str, **kw) -> str:
    async with SessionLocal() as s:
        a = await s.get(SocialAccount, platform)
        if a is None:
            a = SocialAccount(platform=platform)
            s.add(a)
        for k, v in kw.items():
            setattr(a, k, v)
        await s.commit()
        return a.name


async def disconnect(platform: str) -> None:
    async with SessionLocal() as s:
        await s.execute(delete(SocialAccount).where(SocialAccount.platform == platform))
        await s.commit()


def _until(seconds) -> datetime:
    return datetime.utcnow() + timedelta(seconds=int(seconds))


async def finish_login(platform: str, code: str) -> str:
    """Kirishdan qaytgan kodni kalitga almashtirib saqlaydi. Ulangan akkaunt nomini qaytaradi."""
    async with _session() as h:
        if platform == "youtube":
            async with h.post("https://oauth2.googleapis.com/token", data={
                    "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
                    "grant_type": "authorization_code", "redirect_uri": redirect_uri(platform), "code": code}) as r:
                d = await _check(r)
            if not d.get("refresh_token"):
                raise IjtimoiyXato("Google doimiy ruxsat bermadi. Qayta ulang va hamma ruxsatlarga belgi qo'ying.")
            async with h.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                             headers={"Authorization": f"Bearer {d['access_token']}"}) as r:
                items = (await _check(r)).get("items") or []
            if not items:
                raise IjtimoiyXato("Bu Google akkauntida YouTube kanal topilmadi.")
            return await _save(platform, account_id=items[0]["id"], name=items[0]["snippet"]["title"][:255],
                               access_token=d["access_token"], refresh_token=d["refresh_token"],
                               expires_at=_until(d.get("expires_in", 3600)), connected_at=datetime.utcnow())
        app = {"client_id": settings.instagram_app_id, "client_secret": settings.instagram_app_secret}
        if config_id():
            async with h.get(_graph("oauth/access_token", True),
                             params={**app, "redirect_uri": redirect_uri(platform), "code": code}) as r:
                d = await _check(r)
            async with h.get(_graph("me/assigned_instagram_accounts", True),
                             params={"fields": "id,username", "access_token": d["access_token"]}) as r:
                accs = (await _check(r)).get("data") or []
            if not accs:
                raise IjtimoiyXato("Kirishda Instagram akkaunti tanlanmadi. Qayta ulang va akkauntni belgilang.")
            exp = int(d.get("expires_in") or 0)
            return await _save(platform, account_id=str(accs[0]["id"]), name="@" + str(accs[0].get("username", "")),
                               access_token=d["access_token"], refresh_token=FB_MARK,
                               expires_at=_until(exp) if exp else None, connected_at=datetime.utcnow())
        async with h.post("https://api.instagram.com/oauth/access_token", data={
                **app, "grant_type": "authorization_code", "redirect_uri": redirect_uri(platform), "code": code}) as r:
            d = await _check(r)
        if isinstance(d.get("data"), list) and d["data"]:
            d = d["data"][0]
        async with h.get("https://graph.instagram.com/access_token", params={
                "grant_type": "ig_exchange_token", "client_secret": settings.instagram_app_secret,
                "access_token": d["access_token"]}) as r:
            ll = await _check(r)
        async with h.get(_graph("me", False), params={"fields": "user_id,username", "access_token": ll["access_token"]}) as r:
            me = await _check(r)
        return await _save(platform, account_id=str(me.get("user_id") or d.get("user_id") or me.get("id")),
                           name="@" + me.get("username", ""), access_token=ll["access_token"], refresh_token="",
                           expires_at=_until(ll.get("expires_in", 5184000)), connected_at=datetime.utcnow())


# ---------------------------------------------------------------
#  YouTube
# ---------------------------------------------------------------
async def _yt_token(h) -> str:
    a = await account("youtube")
    if a is None or not a.refresh_token:
        raise IjtimoiyXato("YouTube ulanmagan.")
    if a.expires_at and a.expires_at > datetime.utcnow() + timedelta(minutes=5):
        return a.access_token
    async with h.post("https://oauth2.googleapis.com/token", data={
            "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
            "grant_type": "refresh_token", "refresh_token": a.refresh_token}) as r:
        try:
            d = await _check(r)
        except IjtimoiyXato as e:
            if getattr(e, "transient", False):
                raise
            raise IjtimoiyXato("YouTube ruxsati tugagan. Yordamchi → 🔗 Ulanishlar orqali qayta ulang.") from e
    await _save("youtube", access_token=d["access_token"], expires_at=_until(d.get("expires_in", 3600)))
    return d["access_token"]


def yt_matn(text: str) -> tuple[str, str]:
    """Egasi yozgan matndan YouTube nomi (birinchi qator, 100 belgi) va tavsifi (5000 bayt)."""
    text = text.replace("<", "‹").replace(">", "›").strip()  # YouTube < va > belgilarini qabul qilmaydi
    first, _, rest = text.partition("\n")
    first = first.strip()
    if len(first) > 100:
        return first[:99].rstrip() + "…", text.encode()[:4900].decode(errors="ignore")
    return first, rest.strip().encode()[:4900].decode(errors="ignore")


def _read(path: Path, start: int, size: int) -> bytes:
    with path.open("rb") as f:
        f.seek(start)
        return f.read(size)


def _next_offset(r: aiohttp.ClientResponse) -> int:
    m = re.search(r"(\d+)$", r.headers.get("Range", ""))
    return int(m.group(1)) + 1 if m else 0


async def yt_upload(path: Path, text: str, mime: str = "video/mp4", progress=None) -> str:
    title, description = yt_matn(text)
    size = path.stat().st_size
    meta = {"snippet": {"title": title, "description": description, "categoryId": "27"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    async with _session(600) as h:
        token = await _yt_token(h)
        async with h.post("https://www.googleapis.com/upload/youtube/v3/videos",
                          params={"uploadType": "resumable", "part": "snippet,status"}, json=meta,
                          headers={"Authorization": f"Bearer {token}", "X-Upload-Content-Type": mime,
                                   "X-Upload-Content-Length": str(size)}) as r:
            await _check(r)
            loc = r.headers.get("Location")
        if not loc:
            raise IjtimoiyXato("YouTube yuklash manzilini bermadi.")
        pos, fails, ask, d = 0, 0, False, None
        while d is None:
            # ask=True: aloqa uzilgandan keyin YouTube qayergacha olganini so'raymiz
            data = b"" if ask else await asyncio.to_thread(_read, path, pos, YT_CHUNK)
            rng = f"bytes */{size}" if ask else f"bytes {pos}-{pos + len(data) - 1}/{size}"
            try:
                async with h.put(loc, data=data, headers={"Content-Range": rng, "Content-Type": mime},
                                 allow_redirects=False) as r:
                    if r.status == 308:
                        new = _next_offset(r)
                        if new > pos:
                            fails = 0
                        elif not ask:
                            raise aiohttp.ClientError("bo'lak qabul qilinmadi")
                        pos, ask = new, False
                        if progress:
                            await progress(pos * 100 // size)
                        continue
                    if r.status >= 500:
                        raise aiohttp.ClientError(f"javob {r.status}")
                    d = await _check(r)
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
                fails += 1
                log.warning("youtube yuklash uzildi (%s/%s): %s", fails, YT_TRIES, type(e).__name__)
                if fails >= YT_TRIES:
                    raise IjtimoiyXato("YouTube bilan aloqa uzildi. Qayta chiqarishdan oldin YouTube Studio'da video "
                                       "chiqib qolmaganini tekshiring.") from None
                ask = True
                await asyncio.sleep(min(30, 2 ** fails))
    msg = f"https://youtu.be/{d.get('id', '')}"
    if (d.get("status") or {}).get("privacyStatus") == "private":
        msg += "\n⚠️ YouTube bu videoni «yopiq» qilib qo'ydi: YouTube Studio'da «Ochiq» ga o'zgartiring."
    return msg


# ---------------------------------------------------------------
#  Instagram Reels
# ---------------------------------------------------------------
async def _ig(h) -> SocialAccount:
    a = await account("instagram")
    if a is None or not a.access_token:
        raise IjtimoiyXato("Instagram ulanmagan.")
    now = datetime.utcnow()
    if a.expires_at and a.expires_at < now:
        raise IjtimoiyXato("Instagram ruxsati tugagan. Yordamchi → 🔗 Ulanishlar orqali qayta ulang.")
    if a.refresh_token != FB_MARK and a.expires_at and a.expires_at < now + timedelta(days=30):
        try:  # 60 kunlik kalit har foydalanishda uzaytiriladi
            async with h.get("https://graph.instagram.com/refresh_access_token",
                             params={"grant_type": "ig_refresh_token", "access_token": a.access_token}) as r:
                d = await _check(r)
            await _save("instagram", access_token=d["access_token"], expires_at=_until(d.get("expires_in", 5184000)))
            a = await account("instagram")
        except (IjtimoiyXato, aiohttp.ClientError, asyncio.TimeoutError):
            log.warning("instagram kaliti uzaytirilmadi")
    return a


async def _ig_status(h, cid: str, a: SocialAccount) -> dict:
    async with h.get(_graph(cid, a.refresh_token == FB_MARK),
                     params={"fields": "status_code,status", "access_token": a.access_token}) as r:
        return await _check(r)


async def _ig_wait(h, cid: str, a: SocialAccount) -> None:
    for _ in range(IG_WAIT_TRIES):
        try:
            d = await _ig_status(h, cid, a)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            d = {}
        except IjtimoiyXato as e:
            if not getattr(e, "transient", False):
                raise
            d = {}
        if d.get("status_code") == "FINISHED":
            return
        if d.get("status_code") in ("ERROR", "EXPIRED"):
            raise IjtimoiyXato(f"Instagram videoni qabul qilmadi: {d.get('status') or d['status_code']}")
        await asyncio.sleep(IG_WAIT_STEP)
    raise IjtimoiyXato("Instagram videoni juda uzoq qayta ishladi va u chiqmadi. Keyinroq qayta urining.")


async def ig_reel(path: Path, caption: str) -> str:
    token = secrets.token_urlsafe(24) + ".mp4"
    MEDIA[token] = path
    try:
        async with _session(120) as h:
            a = await _ig(h)
            fb = a.refresh_token == FB_MARK
            for attempt in range(1, 4):  # bu bosqichda hali hech narsa chiqmaydi: qayta urinish xavfsiz
                try:
                    async with h.post(_graph(f"{a.account_id}/media", fb), data={
                            "media_type": "REELS", "video_url": f"{_base()}/media/{token}",
                            "caption": caption[:2200], "access_token": a.access_token}) as r:
                        cid = (await _check(r))["id"]
                    await _ig_wait(h, cid, a)
                    break
                except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                    if attempt == 3:
                        raise IjtimoiyXato("Instagram bilan aloqa uzildi, video chiqmadi. Keyinroq qayta urining.") from e
                except IjtimoiyXato as e:
                    if attempt == 3 or not getattr(e, "transient", False):
                        raise
                await asyncio.sleep(15 * attempt)
            return await _ig_publish(h, cid, a, fb)
    finally:
        MEDIA.pop(token, None)


async def _ig_publish(h, cid: str, a: SocialAccount, fb: bool) -> str:
    """Chiqarish so'rovi. Javob kelmasa, qayta yubormasdan holatini tekshiradi (ikki marta chiqmasin)."""
    try:
        async with h.post(_graph(f"{a.account_id}/media_publish", fb),
                          data={"creation_id": cid, "access_token": a.access_token}) as r:
            mid = (await _check(r)).get("id")
    except (aiohttp.ClientError, asyncio.TimeoutError, IjtimoiyXato) as e:
        if isinstance(e, IjtimoiyXato) and not getattr(e, "transient", False):
            raise
        await asyncio.sleep(10)
        try:
            published = (await _ig_status(h, cid, a)).get("status_code") == "PUBLISHED"
        except (aiohttp.ClientError, asyncio.TimeoutError, IjtimoiyXato):
            published = None
        if published:
            return "Reels'ga chiqdi"
        raise IjtimoiyXato("Instagram javob bermadi. Qayta chiqarishdan oldin Instagram'da video chiqib qolmaganini "
                           "tekshiring.") from e
    try:
        async with h.get(_graph(mid, fb), params={"fields": "permalink", "access_token": a.access_token}) as r:
            return (await _check(r)).get("permalink") or "Reels'ga chiqdi"
    except (aiohttp.ClientError, asyncio.TimeoutError, IjtimoiyXato):
        return "Reels'ga chiqdi"
