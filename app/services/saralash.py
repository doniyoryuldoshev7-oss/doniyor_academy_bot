"""Savollarni saralash: yangi yuklangan savollar avval tekshiruvda turadi, admin ko'rib ✅ bosgach o'quvchilarga chiqadi.

Joylashuvi: app/services/saralash.py

Holat `questions.review` ustunida:
    ok     — tasdiqlangan (eski savollar ham shu; o'quvchilar ko'radi, agar is_active bo'lsa)
    new    — yangi, hali ko'rilmagan (is_active = False, o'quvchi ko'rmaydi)
    later  — «keyinroq» (is_active = False)
    check  — o'quvchilar javobiga ko'ra kaliti shubhali, saralashga qaytarilgan (is_active = False)
    undo   — yuklash bekor qilingan, saralashdan ham chiqqan

Tekshiruvdagi savol `is_active = False` bo'lgani uchun botning va veb-ilovaning barcha
o'quvchi qismlari uni o'z-o'zidan ko'rmaydi (mavjud filtrlar shuni talab qiladi).

`audit` — AI'siz avto-tekshiruv (Akki'ning test tuzish qoidalari bo'yicha, faqat tuzilish):
🔴 jiddiy (4 variant, javob, bir xil variant, takror), 🟡 shubhali. Faktning to'g'riligini tekshira olmaydi.
"""
from __future__ import annotations

import re

PENDING = ("new", "later", "check")
KV_KEY = "saralash_on"

_APOS = "'’ʻ`‘"
BANNED = re.compile(
    r"(darslik|matn|kitob|muallif|manba)(da|ga|ka|ning|dagi)?\s+(ko[" + _APOS + r"]ra|fikricha|aytilishicha|yozilishicha|berilishicha|"
    r"ma[" + _APOS + r"]lumotiga\s+ko[" + _APOS + r"]ra)|yuqoridagi\s+matn|ushbu\s+bet|quyidagi\s+matn",
    re.I)
WEAK_OPTION = re.compile(r"^(barcha|hamma|hech\s+bir)(si|lari)?\b|barcha\s+javoblar|hammasi\s+to[" + _APOS + r"]g[" + _APOS + r"]ri", re.I)
_NUM = re.compile(r"^[\d\s.,–\-—/]+(-?yil(lar)?|-?asr(lar)?|\s*(ming|mln|million))?[a-z' ]{0,6}$", re.I)
POLL_MAX = 100  # Telegram viktorinasi (guruh testi) variant chegarasi


async def enabled() -> bool:
    from .kv import kv_get

    try:
        return (await kv_get(KV_KEY)) != "0"
    except Exception:
        return True


async def set_enabled(on: bool) -> None:
    from .kv import kv_set

    await kv_set(KV_KEY, "1" if on else "0")


def hold(q) -> None:
    """Yangi savolni saralashga qo'yadi (o'quvchi ko'rmaydi). Yopiq savol (Question) faol emas qilinadi;
    ochiq savol (OpenQuestion) imtihonga faqat review == "ok" bo'lsa olinadi."""
    if hasattr(q, "is_active"):
        q.is_active = False
    q.review = "new"


async def hold_all(rows) -> int:
    """Saralash yoqilgan bo'lsa, ro'yxatdagi yangi savollarni tekshiruvga qo'yadi. → nechtasi."""
    if not await enabled():
        return 0
    n = 0
    for q in rows:
        hold(q)
        n += 1
    return n


_AP = re.compile(r"['’ʻ‘`]")


def _words(t: str) -> set[str]:
    # «tug'ilgan» bitta so'z bo'lib qolsin (apostrof tashlanadi)
    return {w for w in re.findall(r"\w+", _AP.sub("", (t or "").lower())) if len(w) > 3}


def similar(a: str, b: str) -> float:
    x, y = _words(a), _words(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def _kind(o: str) -> str:
    return "num" if _NUM.match(o or "") else "text"


def _compact(s) -> str:
    return " ".join(str(s or "").split()).casefold()


def audit_one(q: dict, others: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """Bitta savol. q: text, options [A,B,C,D], correct ('A'..'D'), explanation, img (bool).
    others: [(nom, savol matni, to'g'ri javob matni)] — shu mavzudagi boshqa savollar (takrorni qidirish uchun).
    → [("red"|"yellow", sabab)]; bo'sh — 🟢."""
    from .savol_import import split_source

    f: list[tuple[str, str]] = []
    text = " ".join((q.get("text") or "").split())
    opts = [" ".join((o or "").split()) for o in q.get("options") or []]
    letter = (q.get("correct") or "").strip().upper()
    ans = "ABCD".find(letter) if len(letter) == 1 else -1
    img = bool(q.get("img"))
    image_only = img and not text and not any(opts)
    open_q = q.get("mode") == "open"
    if open_q:
        if not (q.get("answer") or "").strip():
            f.append(("red", "ochiq savolning to'g'ri javobi yo'q"))
    elif not image_only:
        if len(opts) != 4 or any(not o for o in opts):
            f.append(("red", "4 ta to'liq variant kerak"))
        if len({o.casefold() for o in opts if o}) < len([o for o in opts if o]):
            f.append(("red", "bir xil variantlar bor"))
    if ans < 0 and not open_q:
        f.append(("red", "to'g'ri javob belgilanmagan"))
    exp, src = split_source(q.get("explanation"))
    if not src:
        f.append(("yellow", "manba yo'q (sinf, darslik, yil, bet)"))
    if not exp:
        f.append(("yellow", "izoh yo'q"))
    if image_only:
        return f
    if open_q:
        opts = []
    if len(text) < 12:
        f.append(("yellow", "savol juda qisqa"))
    if BANNED.search(text):
        f.append(("yellow", "taqiqlangan ibora («Darslikka ko'ra» kabi)"))
    if any(WEAK_OPTION.search(o) for o in opts):
        f.append(("yellow", "«hammasi / hech biri» kabi variant"))
    long = [("ABCD")[i] for i, o in enumerate(opts) if len(o) > POLL_MAX]
    if long:
        f.append(("yellow", f"{', '.join(long)} variant {POLL_MAX} belgidan uzun — guruh viktorinasida (Telegram) chiqmaydi"))
    right = opts[ans] if 0 <= ans < len(opts) and len(opts) == 4 else None
    if right:
        rest = [o for i, o in enumerate(opts) if i != ans]
        if len(right) >= 25 and len(right) > max(len(o) for o in rest) * 1.5:
            f.append(("yellow", "to'g'ri javob boshqalardan ancha uzun — ajralib turibdi"))
        kinds = {_kind(o) for o in rest}
        if len(kinds) == 1 and _kind(right) not in kinds:
            f.append(("yellow", "to'g'ri javob boshqa variantlardan boshqa turda (raqam/matn)"))
        rw, qw = _words(right), _words(text)
        if rw and rw <= qw and not any(_words(o) and _words(o) <= qw for o in rest):
            f.append(("yellow", "to'g'ri javob so'zlari savolning o'zida bor"))
    right_c = _compact(right)
    if text:
        best = None
        for name, t2, r2 in others:
            if not t2:
                continue
            if _compact(t2) == _compact(text):
                best = ("red", f"{name} bilan aynan bir xil")
                break
            sim = similar(text, t2)
            if sim >= 0.85 or (sim >= 0.6 and right_c and right_c == _compact(r2)):
                best = ("red", f"{name} bilan takror")
                break
            if best is None and (sim >= 0.6 or (sim >= 0.4 and right_c and right_c == _compact(r2))):
                best = ("yellow", f"{name}ga o'xshash" + ("" if sim >= 0.6 else " (to'g'ri javobi ham bir xil)"))
        if best:
            f.append(best)
    return f


def level(flags) -> str:
    return "red" if any(lv == "red" for lv, _ in flags) else "yellow" if flags else "green"


def as_item(q) -> dict:
    return {"text": q.text or "", "options": [q.option_a or "", q.option_b or "", q.option_c or "", q.option_d or ""],
            "correct": q.correct_option or "", "explanation": q.explanation or "", "img": bool(q.image_path),
            "mode": q.question_mode or "closed", "answer": q.correct_answer or ""}


def right_text(q) -> str:
    letter = (q.correct_option or "").strip().upper()
    return {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}.get(letter) or ""


def open_view(o) -> dict:
    """Ochiq savol (OpenQuestion) → saralash ko'rinishi: stem, parts [{q, a: "x | y"}], izoh, manba, rasm."""
    import json

    try:
        parts = json.loads(o.parts or "[]")
    except ValueError:
        parts = []
    first = parts[0] if parts and isinstance(parts[0], dict) else {}
    out = []
    for p in parts:
        if not isinstance(p, dict):
            continue
        a = p.get("a")
        a = " | ".join(str(x) for x in a) if isinstance(a, list) else str(a or "")
        out.append({"q": str(p.get("q") or ""), "a": a})
    return {"stem": o.stem or "", "parts": out, "explanation": first.get("_e") or "", "source": first.get("_m") or "",
            "img": first.get("_img") or None}


def open_parts(edit: dict, old_parts_json: str) -> tuple[str | None, str]:
    """Tahrirlangan ochiq savol qismlari → bazadagi JSON (rasm saqlanadi). → (json, xato)."""
    import json

    try:
        old = json.loads(old_parts_json or "[]")
    except ValueError:
        old = []
    img = old[0].get("_img") if old and isinstance(old[0], dict) else None
    parts = []
    for p in edit.get("parts") or []:
        q = " ".join(str((p or {}).get("q") or "").split())
        alts = [" ".join(x.split()) for x in str((p or {}).get("a") or "").split("|")]
        alts = [x for x in alts if x]
        if not q and not alts:
            continue
        if not q or not alts:
            return None, "Har qismda savol ham, javob ham bo'lsin."
        parts.append({"q": q, "a": alts})
    if not parts:
        return None, "Kamida bitta qism (savol → javob) kerak."
    if len(parts) > 4:
        return None, "Ko'pi bilan 4 ta qism."
    exp = " ".join(str(edit.get("explanation") or "").split())
    src = " ".join(str(edit.get("source") or "").split())
    if img:
        parts[0]["_img"] = img
    if exp:
        parts[0]["_e"] = exp
    if src:
        parts[0]["_m"] = src
    return json.dumps(parts, ensure_ascii=False), ""


def audit_open(v: dict, others: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Ochiq savol tekshiruvi. others: [(nom, stem)] — shu mavzudagi boshqa ochiq savollar."""
    f: list[tuple[str, str]] = []
    stem = " ".join((v.get("stem") or "").split())
    if not v["parts"]:
        f.append(("red", "birorta ham «savol → javob» qismi yo'q"))
    for i, p in enumerate(v["parts"], 1):
        if not p["a"].strip():
            f.append(("red", f"{i}-qismning javobi yo'q"))
        if not p["q"].strip():
            f.append(("red", f"{i}-qismning savoli yo'q"))
    if not stem and not v.get("img"):
        f.append(("yellow", "savol matni (kirish qismi) yo'q"))
    if not v.get("source"):
        f.append(("yellow", "manba yo'q (sinf, darslik, yil, bet)"))
    if not v.get("explanation"):
        f.append(("yellow", "izoh yo'q"))
    if stem and BANNED.search(stem):
        f.append(("yellow", "taqiqlangan ibora («Darslikka ko'ra» kabi)"))
    if stem:
        for name, t2 in others:
            if t2 and _compact(t2) == _compact(stem):
                f.append(("red", f"{name} bilan aynan bir xil"))
                break
            if t2 and similar(stem, t2) >= 0.8:
                f.append(("yellow", f"{name}ga o'xshash"))
                break
    return f


# ---------------------------------------------------------------
#  3-paket: kaliti shubhali savollar o'zi saralashga qaytadi
# ---------------------------------------------------------------
def _ok_key(qid: int) -> str:
    return f"sr_kalit_ok:{int(qid)}"


async def answer_picks(session, qids) -> dict[int, dict]:
    """{qid: {"n": jami javob, "A": .., "B": .., "C": .., "D": ..}} — o'quvchilar tanlovi (AnswerLog)."""
    from sqlalchemy import case, func, select

    from ..models import AnswerLog

    qids = [int(x) for x in qids or []]
    if not qids:
        return {}
    cols = [func.sum(case((AnswerLog.selected_option == L, 1), else_=0)) for L in "ABCD"]
    rows = (await session.execute(select(AnswerLog.question_id, func.count(AnswerLog.id), *cols)
                                  .where(AnswerLog.question_id.in_(qids)).group_by(AnswerLog.question_id))).all()
    return {r[0]: {"n": int(r[1] or 0), **{L: int(r[2 + i] or 0) for i, L in enumerate("ABCD")}} for r in rows}


def picks_line(p: dict | None, key: str) -> str:
    """«📊 40 ta javob: A 5% · B 70% · C 20% · D 5% (kalit C)»"""
    if not p or not p.get("n"):
        return ""
    n = p["n"]
    parts = " · ".join(f"{L} {round(100 * p.get(L, 0) / n)}%" for L in "ABCD")
    return f"📊 O'quvchilar: {n} ta javob — {parts} (kalit {key or '—'})"


async def remember_ok(session, q) -> None:
    """Admin «check» savolini tasdiqladi: shu paytdagi javoblar soni eslab qolinadi — javoblar ikki baravar
    ko'paymaguncha shu savol qayta qaytarilmaydi."""
    from .kv import kv_set

    p = (await answer_picks(session, [q.id])).get(q.id) or {}
    try:
        await kv_set(_ok_key(q.id), str(p.get("n", 0)))
    except Exception:  # noqa: BLE001
        pass


async def send_back(session) -> list[int]:
    """«Savollar sifati»dagi «kaliti shubhali» savollarni saralashga qaytaradi. → qaytarilganlar id lari."""
    from .kv import kv_get
    from .question_stats import KIND_SUSPECT, question_stats

    out = []
    from ..models import Question

    for st in await question_stats(session):
        if KIND_SUSPECT not in st.kinds:
            continue
        prev = await kv_get(_ok_key(st.question_id))
        if prev and prev.isdigit() and st.answers < 2 * max(1, int(prev)):
            continue  # admin allaqachon ko'rib tasdiqlagan
        q = await session.get(Question, st.question_id)
        if q is None or not q.is_active or (q.review or "ok") != "ok":
            continue
        q.review, q.is_active = "check", False
        out.append(q.id)
    if out:
        await session.commit()
    return out


async def kalit_loop(bot) -> None:
    """Har 6 soatda: kaliti shubhali savollar saralashga qaytadi, adminlarga bitta xabar."""
    import asyncio
    import logging

    from ..db import SessionLocal

    log = logging.getLogger(__name__)
    await asyncio.sleep(300)
    while True:
        try:
            if await enabled():
                async with SessionLocal() as s:
                    ids = await send_back(s)
                if ids:
                    log.info("Saralash: kaliti shubhali %s ta savol qaytarildi: %s", len(ids), ids[:20])
                    from .admin_ogoh import notify_admins

                    await notify_admins(
                        bot,
                        f"⚠️ <b>{len(ids)} ta savol saralashga qaytarildi</b>\n\n"
                        "O'quvchilarning ko'pchiligi bitta xato variantni tanlayapti — kalit noto'g'ri "
                        "belgilangan bo'lishi mumkin. Siz tekshirguningizcha bu savollar testlarda chiqmaydi.\n\n"
                        "Veb-ilova → Admin panel → 🔎 Saralash.",
                        key="saralash_kalit",
                        cooldown=60,
                    )
        except Exception:  # noqa: BLE001
            log.exception("Saralash: kalit tekshiruvi")
        await asyncio.sleep(6 * 3600)
