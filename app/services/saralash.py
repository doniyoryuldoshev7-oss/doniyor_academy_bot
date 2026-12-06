"""Savollarni saralash: yangi yuklangan savollar avval tekshiruvda turadi, admin ko'rib ✅ bosgach o'quvchilarga chiqadi.

Joylashuvi: app/services/saralash.py

Holat `questions.review` ustunida:
    ok     — tasdiqlangan (eski savollar ham shu; o'quvchilar ko'radi, agar is_active bo'lsa)
    new    — yangi, hali ko'rilmagan (is_active = False, o'quvchi ko'rmaydi)
    later  — «keyinroq» (is_active = False)
    undo   — yuklash bekor qilingan, saralashdan ham chiqqan

Tekshiruvdagi savol `is_active = False` bo'lgani uchun botning va veb-ilovaning barcha
o'quvchi qismlari uni o'z-o'zidan ko'rmaydi (mavjud filtrlar shuni talab qiladi).

`audit` — AI'siz avto-tekshiruv (Akki'ning test tuzish qoidalari bo'yicha, faqat tuzilish):
🔴 jiddiy (4 variant, javob, bir xil variant, takror), 🟡 shubhali. Faktning to'g'riligini tekshira olmaydi.
"""
from __future__ import annotations

import re

PENDING = ("new", "later")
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
    """Yangi savolni saralashga qo'yadi (o'quvchi ko'rmaydi)."""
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
