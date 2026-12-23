"""«🛠 Yordamchi» (faqat bosh admin): tayyor videoni chiqarish va kanalga viktorina.

Joylashuvi: app/services/yordamchi.py

Bot (handlers/yordamchi.py) va veb-ilova (webapp_yordamchi.py) shu yerdagi bitta mantiqdan foydalanadi.
Hech narsa egasi tasdiqlamasdan chiqmaydi. Video serverda saqlanmaydi: chiqarish paytida diskka olinadi,
tugashi bilan (xato bo'lsa ham) o'chiriladi. Bir vaqtda bitta video, bitta viktorina.
"""
from __future__ import annotations

import asyncio
import html
import logging
import os
import random
import re
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import func, select

from ..config import settings
from ..db import SessionLocal
from ..models import Question, QuizChannel, QuizChannelSent, Subject, Topic
from ..tartib import skey, topic_key
from ..tg_retry import retry
from . import ijtimoiy
from .kv import kv_get, kv_set

log = logging.getLogger(__name__)

MB = 1024 * 1024
BOT_API_LIMIT = 20 * MB
VIDEO_LIMIT = 1024 * MB
IG_LIMIT, IG_MIN, IG_MAX = 300 * MB, 3, 15 * 60  # Reels chegaralari
DOWNLOAD_SECONDS = 20 * 60
TMP = Path(tempfile.gettempdir()) / "yordamchi"
POLL_DELAY = 4  # savollar orasida soniya (Telegram kanalga daqiqasiga ~20 xabar beradi)
SONLAR = (5, 10, 15, 20, 30)  # aralash (butun fan)
MAVZU_SONLAR = (1, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 30)  # bitta mavzudan
JAMI = 40  # bitta viktorinada eng ko'pi
DRAFT_SECONDS = 3600
JOB_KEY = "yordamchi_ish:"

_tasks: set[asyncio.Task] = set()
_busy: set[str] = set()  # "video", "viktorina"


def band(kind: str) -> bool:
    return kind in _busy


def _start(kind: str, make) -> bool:
    """Ishni fonda boshlaydi. Shu turdagi ish ketayotgan bo'lsa — False."""
    if kind in _busy:
        return False
    _busy.add(kind)

    async def run():
        try:
            await make()
        except Exception:  # noqa: BLE001
            log.exception("yordamchi: %s bajarilmadi", kind)
        finally:
            _busy.discard(kind)

    t = asyncio.create_task(run())
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return True


async def uzilgan_ish(bot) -> None:
    """Bot qayta ishga tushganda: yarim qolgan ish bo'lsa, egasiga aytadi (o'zi qayta chiqarmaydi)."""
    shutil.rmtree(TMP, ignore_errors=True)
    for kind, matn in (("video", "Video chiqarish bot yangilangani uchun uzilib qoldi. Avval YouTube va Instagram'da "
                                 "chiqib qolmaganini tekshiring, keyin qayta yuboring."),
                       ("viktorina", "Viktorina bot yangilangani uchun yarmida to'xtab qoldi. Davom ettirish uchun shu "
                                     "mavzuni qayta tanlang: chiqqan savollar takrorlanmaydi.")):
        try:
            uid = await kv_get(JOB_KEY + kind)
            if uid:
                await kv_set(JOB_KEY + kind, "")
                await bot.send_message(int(uid), "⚠️ " + matn)
        except Exception:  # noqa: BLE001
            log.exception("yordamchi: uzilgan ish xabari yuborilmadi")


# ---------------------------------------------------------------
#  Video
# ---------------------------------------------------------------
def video_mumkin(v: dict, ulangan: dict[str, str]) -> dict[str, str]:
    """Platforma -> nega chiqarib bo'lmasligi (bo'sh satr: mumkin)."""
    out = {}
    for p in ijtimoiy.NAMES:
        why = "" if p in ulangan else "ulanmagan"
        if p == "instagram" and not why:
            if v["size"] > IG_LIMIT:
                why = "video 300 MB dan katta"
            elif v.get("duration") and not IG_MIN <= v["duration"] <= IG_MAX:
                why = "video 3 soniyadan 15 daqiqagacha bo'lishi kerak"
        out[p] = why
    return out


async def _yukla(bot, v: dict, path: Path) -> None:
    """Videoni Telegram'dan diskka oladi."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(path.parent).free < v["size"] + 100 * MB:
        raise ijtimoiy.IjtimoiyXato("Serverda vaqtincha joy yetmadi. Birozdan keyin qayta urining.")
    if v["size"] <= BOT_API_LIMIT:
        f = await retry(lambda: bot.get_file(v["file_id"]))
        await retry(lambda: bot.download_file(f.file_path, path, timeout=300))
    else:
        env = {**os.environ, "BOT_TOKEN": settings.bot_token, "TG_API_ID": settings.tg_api_id,
               "TG_API_HASH": settings.tg_api_hash}
        p = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "app.services.katta_fayl", str(v["msg_id"]), str(v["size"]), str(path),
            env=env, stderr=asyncio.subprocess.PIPE)
        try:
            _, err = await asyncio.wait_for(p.communicate(), DOWNLOAD_SECONDS)
        except asyncio.TimeoutError:
            raise ijtimoiy.IjtimoiyXato("Videoni Telegram'dan olish juda cho'zildi. Qayta urining.") from None
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()
        if p.returncode:
            log.error("katta fayl olinmadi (%s): %s", p.returncode, err.decode(errors="ignore")[-500:])
            raise ijtimoiy.IjtimoiyXato("Videoni Telegram'dan olib bo'lmadi. Videoni botga qaytadan yuboring.")
    if not path.is_file() or path.stat().st_size != v["size"]:
        raise ijtimoiy.IjtimoiyXato("Video to'liq olinmadi. Qayta urining.")


def katta_mumkin() -> bool:
    return settings.tg_api_id.strip().isdigit() and bool(settings.tg_api_hash.strip())


def video_chiqar(bot, uid: int, v: dict, targets: list[str], on_fail=None) -> bool:
    """Tasdiqdan keyin: videoni tanlangan joylarga birma-bir chiqaradi (fonda).

    on_fail(qolganlar) — chiqmaganlar uchun tugmalar (InlineKeyboardMarkup) qaytaradigan async funksiya.
    """
    async def ish():
        await kv_set(JOB_KEY + "video", str(uid))
        path = TMP / f"{secrets.token_hex(8)}.mp4"
        holat = {p: "⏳ navbatda" for p in targets}
        msg = await retry(lambda: bot.send_message(uid, "⏳ Video tayyorlanmoqda…"))
        last = [0.0]

        async def korsat(tugadi=False, kb=None, bosh="⏳ Video chiqarilmoqda…"):
            if not tugadi and time.monotonic() - last[0] < 3:
                return
            last[0] = time.monotonic()
            text = "\n\n".join([f"<b>{bosh}</b>"] + [f"{ijtimoiy.NAMES[p]}: {h}" for p, h in holat.items()])
            try:
                await retry(lambda: bot.edit_message_text(text, chat_id=uid, message_id=msg.message_id, reply_markup=kb,
                                                          disable_web_page_preview=True))
            except TelegramBadRequest as e:
                if "not modified" not in str(e):
                    raise
        chiqmadi = []
        try:
            try:
                await _yukla(bot, v, path)
            except Exception as e:  # noqa: BLE001
                chiqmadi = list(targets)
                holat = {p: f"❌ {_sabab(e)}" for p in targets}
            for p in targets if not chiqmadi else []:
                holat[p] = "⏳ yuklanmoqda…"
                try:
                    await korsat()
                    if p == "youtube":
                        async def foiz(n):
                            holat["youtube"] = f"⏳ {n}%"
                            try:
                                await korsat()
                            except Exception:  # noqa: BLE001 — foiz ko'rinmasa ham yuklash davom etadi
                                pass

                        r = await ijtimoiy.yt_upload(path, v["text"], v.get("mime") or "video/mp4", foiz)
                    else:
                        r = await ijtimoiy.ig_reel(path, v["text"])
                    holat[p] = f"✅ {html.escape(r)}"
                except Exception as e:  # noqa: BLE001
                    holat[p] = f"❌ {_sabab(e)}"
                    chiqmadi.append(p)
        finally:
            path.unlink(missing_ok=True)
            await kv_set(JOB_KEY + "video", "")
        kb = await on_fail(chiqmadi) if chiqmadi and on_fail else None
        bosh = "✅ Tayyor" if not chiqmadi else "⚠️ Chiqmadi" if len(chiqmadi) == len(targets) else "⚠️ Bir qismi chiqdi"
        await korsat(True, kb, bosh)

    return _start("video", ish)


def _sabab(e: Exception) -> str:
    if isinstance(e, ijtimoiy.IjtimoiyXato):
        return html.escape(str(e))
    log.exception("yordamchi: kutilmagan xato", exc_info=e)
    return "Kutilmagan xato. Keyinroq qayta urining."


# ---------------------------------------------------------------
#  Kanallar
# ---------------------------------------------------------------
async def kanallar() -> list[QuizChannel]:
    async with SessionLocal() as s:
        return list(await s.scalars(select(QuizChannel).order_by(QuizChannel.added_at)))


async def kanal_qosh(chat_id: int, title: str) -> None:
    async with SessionLocal() as s:
        ch = await s.get(QuizChannel, chat_id)
        if ch is None:
            s.add(QuizChannel(chat_id=chat_id, title=title[:255]))
        else:
            ch.title = title[:255]
        await s.commit()


async def kanal_olib_tashla(chat_id: int) -> None:
    async with SessionLocal() as s:
        ch = await s.get(QuizChannel, chat_id)
        if ch is not None:
            await s.delete(ch)
            await s.commit()


# ---------------------------------------------------------------
#  Viktorina savollari
# ---------------------------------------------------------------
def _yaroqli():
    """Kanalga mos savol: tasdiqlangan, 4 variantli, rasmsiz, Telegram uzunlik chegarasiga sig'adi."""
    q = Question
    shart = [q.is_active.is_(True), q.review == "ok", q.question_mode == "closed",
             func.coalesce(q.image_path, "") == "", func.upper(func.trim(q.correct_option)).in_(["A", "B", "C", "D"]),
             func.length(func.trim(q.text)).between(1, 300)]
    shart += [func.length(func.trim(o)).between(1, 100) for o in (q.option_a, q.option_b, q.option_c, q.option_d)]
    return shart


def _yangi(chat_id: int):
    """Shu kanalga hali chiqmagan."""
    return ~select(QuizChannelSent.question_id).where(
        QuizChannelSent.chat_id == chat_id, QuizChannelSent.question_id == Question.id).exists()


async def fanlar(chat_id: int) -> list[dict]:
    async with SessionLocal() as s:
        soni = dict((await s.execute(
            select(Topic.subject_id, func.count(Question.id)).join(Question, Question.topic_id == Topic.id)
            .where(*_yaroqli(), _yangi(chat_id)).group_by(Topic.subject_id))).all())
        subs = sorted((await s.scalars(select(Subject).where(Subject.id.in_(soni)))).all(), key=skey)
    return [{"id": x.id, "name": x.name, "count": soni[x.id]} for x in subs]


async def mavzular(chat_id: int, sid: int) -> list[dict]:
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
        soni = dict((await s.execute(
            select(Question.topic_id, func.count(Question.id)).join(Topic, Topic.id == Question.topic_id)
            .where(Topic.subject_id == sid, *_yaroqli(), _yangi(chat_id)).group_by(Question.topic_id))).all())
        tops = (await s.scalars(select(Topic).where(Topic.id.in_(soni)))).all()
        tops = sorted(tops, key=lambda t: topic_key(t.name, sub.name if sub else "", t.id))
    return [{"id": t.id, "name": t.name, "count": soni[t.id]} for t in tops]


_drafts: dict[str, dict] = {}


async def qoralama(uid: int, chat_id: int, tanlov: list[tuple[int, int]], sid: int = 0) -> dict | None:
    """Tasdiqlash uchun aniq savollar to'plami. Savol qolmagan bo'lsa None.

    tanlov — [(mavzu, nechta savol)], tanlangan tartibda; mavzu 0 bo'lsa — `sid` fanining hamma mavzusidan aralash.
    """
    for k in [k for k, d in _drafts.items() if d["till"] < time.time()]:
        _drafts.pop(k, None)
    seen, bolimlar, joy = set(), [], JAMI
    async with SessionLocal() as s:
        ch = await s.get(QuizChannel, chat_id)
        if ch is None:
            return None
        for tid, n in tanlov:
            top = await s.get(Topic, tid) if tid else None
            sub = await s.get(Subject, top.subject_id if top else sid)
            if sub is None or (tid and top is None):
                continue
            rows = (await s.execute(
                select(Question.id, Question.text).join(Topic, Topic.id == Question.topic_id)
                .where(Question.topic_id == tid if tid else Topic.subject_id == sid, *_yaroqli(), _yangi(chat_id)))).all()
            random.shuffle(rows)
            chosen = []
            for qid, text in rows:
                if len(chosen) >= min(n, joy):
                    break
                key = re.sub(r"\W+", "", text.casefold())  # bir xil matnli savol bitta viktorinaga ikki marta tushmasin
                if key not in seen:
                    seen.add(key)
                    chosen.append((qid, text.strip()))
            if chosen:
                joy -= len(chosen)
                bolimlar.append({"subject": sub.name, "topic": top.name if top else "Aralash mavzular",
                                 "ids": [c[0] for c in chosen], "texts": [c[1] for c in chosen]})
    if not bolimlar:
        return None
    d = {"key": secrets.token_hex(6), "uid": uid, "chat_id": chat_id, "channel": ch.title, "groups": bolimlar,
         "ids": [i for b in bolimlar for i in b["ids"]], "till": time.time() + DRAFT_SECONDS}
    _drafts[d["key"]] = d
    return d


def _qisqa(text: str, n: int) -> str:
    return html.escape(text if len(text) <= n else text[:n - 1].rstrip() + "…")


def mavzular_matni(d: dict, savollar: bool, limit: int = 3700) -> str:
    """Fan va mavzular ro'yxati: kanal uchun (sarlavha) yoki egasiga tekshirish uchun (savollari bilan)."""
    out = ""
    for uz_t, uz_q in ((90, 90), (60, 60), (36, 38)):  # Telegram xabariga (4096 belgi) sig'guncha qisqartiriladi
        lines, fan, n = [], None, 0
        for b in d["groups"]:
            if b["subject"] != fan:
                fan = b["subject"]
                lines.append(("\n" if lines else "") + f"📚 <b>{_qisqa(fan, uz_t)}</b>")
            soni = f" — {len(b['ids'])} ta" if len(d["groups"]) > 1 else ""
            lines.append(f"📖 {_qisqa(b['topic'], uz_t)}{soni}")
            for t in b["texts"] if savollar else []:
                n += 1
                lines.append(f"{n}. {_qisqa(' '.join(t.split()), uz_q)}")
        out = "\n".join(lines)
        if len(html.unescape(out)) <= limit:
            break
    return out


def qoralama_ol(key: str, uid: int) -> dict | None:
    """Qoralamani bir marta oladi (tugma ikki marta bosilsa, ikkinchi marta chiqmaydi)."""
    d = _drafts.get(key)
    if d is None or d["uid"] != uid or d["till"] < time.time():
        return None
    return _drafts.pop(key)


def izoh_matni(text: str | None, limit: int = 200) -> str | None:
    """Telegram viktorina izohi: 200 belgigacha, ko'pi bilan 2 ta yangi qator."""
    text = "\n".join(x.strip() for x in (text or "").splitlines() if x.strip())
    if text.count("\n") > 2:
        text = " ".join(text.split("\n"))
    if len(text) <= limit:
        return text or None
    # Manba saqlansin, izoh qisqarsin
    m = re.search(r"\s*((?:📚\s*)?Manba\s*:.*)$", text, re.S | re.I)
    tail = " ".join(m.group(1).split()) if m else ""
    if tail and len(tail) <= limit // 2:
        return text[:m.start()][:limit - len(tail) - 2].rstrip() + "…\n" + tail
    return text[:limit - 1].rstrip() + "…"


async def _tg(make):
    """Kanalga yuborish: Telegram «kuting» desa, aytgan vaqtini to'liq kutadi."""
    for n in range(1, 7):
        try:
            return await make()
        except TelegramRetryAfter as e:
            if n == 6 or e.retry_after > 600:
                raise
            await asyncio.sleep(e.retry_after + 1)
        except TelegramNetworkError:
            if n >= 3:
                raise
            await asyncio.sleep(3 * n)


def _poll(q: Question) -> dict | None:
    opts = [(x or "").strip() for x in (q.option_a, q.option_b, q.option_c, q.option_d)]
    text, harf = (q.text or "").strip(), (q.correct_option or "").strip().upper()
    if not q.is_active or q.review != "ok" or not text or len(text) > 300 or harf not in {"A", "B", "C", "D"} \
            or any(not o or len(o) > 100 for o in opts):
        return None
    togri = "ABCD".index(harf)
    order = [0, 1, 2, 3]
    random.shuffle(order)
    # parse_mode=None: savoldagi < > & belgilari HTML deb o'qilmasin
    return dict(question=text, options=[opts[i] for i in order], type="quiz", is_anonymous=True,
                correct_option_id=order.index(togri), explanation=izoh_matni(q.explanation),
                question_parse_mode=None, explanation_parse_mode=None)


def viktorina_chiqar(bot, uid: int, d: dict) -> bool:
    """Tasdiqdan keyin: savollarni kanalga birma-bir chiqaradi (fonda)."""
    async def ish():
        await kv_set(JOB_KEY + "viktorina", str(uid))
        n, xato = 0, ""
        try:
            await _tg(lambda: bot.send_message(
                d["chat_id"], f"📝 <b>Viktorina</b>\n\n{mavzular_matni(d, False)}\n\n{len(d['ids'])} ta savol. Omad!"))
            for qid in d["ids"]:
                async with SessionLocal() as s:
                    q = await s.get(Question, qid)
                kw = _poll(q) if q else None
                if kw is None:  # tasdiqdan keyin o'chirilgan yoki o'zgartirilgan
                    continue
                await asyncio.sleep(POLL_DELAY)
                await _tg(lambda: bot.send_poll(d["chat_id"], **kw))
                n += 1
                async with SessionLocal() as s:
                    await s.merge(QuizChannelSent(chat_id=d["chat_id"], question_id=qid))
                    await s.commit()
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            log.warning("yordamchi: viktorina to'xtadi: %s", e)
            xato = ("Bot kanalda admin emas yoki xabar yozish huquqi yo'q."
                    if isinstance(e, TelegramForbiddenError) or "rights" in str(e) or "chat not found" in str(e)
                    else f"Telegram savolni qabul qilmadi: {html.escape(e.message)}")
        except Exception as e:  # noqa: BLE001
            log.exception("yordamchi: viktorina to'xtadi")
            xato = "Telegram bilan aloqa uzildi." if isinstance(e, (TelegramNetworkError, TelegramRetryAfter)) else "Kutilmagan xato."
        finally:
            await kv_set(JOB_KEY + "viktorina", "")
        kanal = html.escape(d["channel"])
        if xato:
            text = (f"⚠️ «{kanal}» ga viktorina to'liq chiqmadi: {n}/{len(d['ids'])} ta savol.\n{xato}\n\n"
                    "Qayta tanlasangiz, chiqqan savollar takrorlanmaydi.")
        else:
            text = f"✅ «{kanal}» ga viktorina chiqdi: {n} ta savol."
        await retry(lambda: bot.send_message(uid, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛠 Yordamchi", callback_data="yor:home")]])))

    return _start("viktorina", ish)
