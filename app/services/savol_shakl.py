"""Oddiy A–D savolni interaktiv ko'rinishga aylantirish («Karvon testi» sahifasi uchun).

Bazadagi savol o'zgarmaydi: imtihon shaklida yozilgan savolning matni va variantlaridan
qaysi ko'rinishda ishlash mumkinligi aniqlanadi:

    one    -- bitta javob (A–D), hamma savol uchun
    seq    -- ketma-ketlik: «1) …; 2) …; 3) …», variantlar «2, 3, 1» (hammasi bir xil raqamlar)
    multi  -- bir nechta to'g'ri hukm: variantlar «1, 3» kabi har xil to'plamlar
    match  -- moslashtirish: «1) …; 2) … a) …; b) …», variantlar «1-b, 2-a»

Tuzilma to'liq va xatosiz ajralmasa, savol oddiy A–D bo'lib qoladi (None qaytadi).
"""

from __future__ import annotations

import re

LETTERS = "ABCD"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
_DASH = r"[-–—=]"
_PAIR = re.compile(rf"\b(\d|VIII|VII|VI|IV|V|III|II|I)\s*[.)]?\s*{_DASH}?\s*([a-h])\b", re.I)
_LABEL = re.compile(r"^[^\d:;.?!]{2,60}:$")
# «mil. avv. V asr», «A. Navoiy» kabi qisqartmadan keyingi nuqta gap oxiri emas
_SENT = re.compile(r"(?<=[.?!])\s+(?=[A-ZА-ЯЎҚҒҲ«])")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _numbers(opt: str) -> list[int] | None:
    """«4, 2, 1, 3», «I, III», «1 va 3» -> [4, 2, 1, 3]; boshqa matn bo'lsa None."""
    s = re.sub(r"^faqat\s+", "", _clean(opt).rstrip(".;"), flags=re.I)
    toks = [t for t in re.split(r"\s*(?:[,;–—→>-]|\bva\b|\s)\s*", s) if t]
    out = []
    for t in toks:
        if re.fullmatch(r"[1-8]", t):
            out.append(int(t))
        elif t in ROMAN:
            out.append(ROMAN.index(t) + 1)
        else:
            return None
    return out if out and len(set(out)) == len(out) else None


def _pairs(opt: str) -> dict[int, int] | None:
    """«1-b, 2-a» -> {1: 1, 2: 0}."""
    s = _clean(opt).rstrip(".;")
    rest = _PAIR.sub("", s)
    if re.sub(r"[\s,;.]|\bva\b", "", rest):
        return None
    out = {}
    for left, right in _PAIR.findall(s):
        n = int(left) if left.isdigit() else ROMAN.index(left.upper()) + 1
        if n in out:
            return None
        out[n] = "abcdefgh".index(right.lower())
    return out or None


def _find_list(text: str, marks: list[str], start: int = 0) -> list[tuple[int, int]]:
    """Belgilar ketma-ket topiladi: [(belgi boshi, belgi oxiri)]. Kamida ikkitasi bo'lishi kerak."""
    best: list[tuple[int, int]] = []
    for close in (r"\)", r"\."):
        found, pos = [], start
        for m in marks:
            x = re.compile(rf"(?:(?<=^)|(?<=[\s:;,.(]))\(?{m}{close}\s*").search(text, pos)
            if not x:
                break
            found.append((x.start(), x.end()))
            pos = x.end()
        if len(found) >= 2 and len(found) > len(best):
            best = found
    return best


def _cut_tail(item: str) -> tuple[str, str]:
    """Ro'yxatning oxirgi bandidan keyin kelgan gap yoki sarlavhani ajratadi."""
    for m in _SENT.finditer(item):
        word = re.search(r"([^\s.]*)[.?!]$", item[:m.start()])
        if item[m.start() - 1] == "." and word and len(word.group(1)) <= 3:
            continue
        tail = item[m.end():].strip()
        if _LABEL.match(tail) or len(tail.split()) >= 3:
            return item[:m.start()].strip(), tail
    return item, ""


def _slice(text: str, marks: list[tuple[int, int]], end: int) -> tuple[list[str], str]:
    items = []
    for i, (_, b) in enumerate(marks):
        e = marks[i + 1][0] if i + 1 < len(marks) else end
        items.append(text[b:e].strip())
    items[-1], tail = _cut_tail(items[-1])
    return [_clean(x).strip(" ;,").rstrip(".") if not x.endswith(("y.", "h.k.")) else _clean(x) for x in items], tail


def _intro(head: str, *tails: str) -> str:
    lines = [_clean(x) for x in head.split("\n")]
    text = " ".join(x for x in lines if x)
    # «…toping. Voqealar:» — ro'yxat sarlavhasi savol matnidan olib tashlanadi
    parts = _SENT.split(text)
    if len(parts) > 1 and _LABEL.match(parts[-1]):
        text = " ".join(parts[:-1])
    elif _LABEL.match(text) and any(t and not _LABEL.match(t) for t in tails):
        text = ""
    extra = [t for t in tails if t and not _LABEL.match(t)]
    return _clean(" ".join([text, *extra]))


def parse(text: str | None, options: dict, correct: str | None, has_image: bool = False) -> dict | None:
    """options: {"A": …}. Qaytaradi: {"k", "t", "items", ["right"], "c", "map"} yoki None.

    c   -- to'g'ri javob (seq: tartib, multi: tartiblangan to'plam, match: har band uchun o'ng raqami);
    map -- {harf: shu ko'rinishdagi javob}: o'quvchi javobi qaysi variantga tengligini bilish uchun.
    """
    correct = (correct or "").strip().upper()
    if has_image or not text or correct not in options or len(correct) != 1:
        return None
    opts = {k: v for k, v in options.items() if _clean(v or "")}
    if len(opts) < 3 or correct not in opts:
        return None

    nums = {k: _numbers(v) for k, v in opts.items()}
    pairs = None if all(nums.values()) else {k: _pairs(v) for k, v in opts.items()}
    if not all(nums.values()) and not (pairs and all(pairs.values())):
        return None

    marks = max((_find_list(text, m) for m in ([str(i) for i in range(1, 9)], ROMAN)), key=len)
    if not marks:
        return None

    if all(nums.values()):
        items, tail = _slice(text, marks, len(text))
        n = len(items)
        if not all(items) or any(max(v) > n for v in nums.values()):
            return None
        t = _intro(text[:marks[0][0]], tail)
        if not t or len(set(items)) != n:
            return None
        full = all(sorted(v) == list(range(1, n + 1)) for v in nums.values())
        if full:
            if n < 3:
                return None
            m = {k: [x - 1 for x in v] for k, v in nums.items()}
            kind = "seq"
        else:
            m = {k: sorted(x - 1 for x in v) for k, v in nums.items()}
            kind = "multi"
        if len({tuple(v) for v in m.values()}) != len(m):
            return None
        return {"k": kind, "t": t, "items": items, "c": m[correct], "map": m}

    second = _find_list(text, list("abcdefgh"), marks[-1][1])
    if not second:
        return None
    left, tail1 = _slice(text, marks, second[0][0])
    right, tail2 = _slice(text, second, len(text))
    # «… 3) Zamaxshariy. Asarlar: a) …» — ikkinchi ro'yxat sarlavhasi oxirgi bandda qolmasin
    if not tail1:
        x = re.search(r"[\s;.]+([^\s:;.]+(?:\s[^\s:;.]+){0,4}):$", left[-1])
        if x:
            left[-1] = left[-1][:x.start()].strip()
    n = len(left)
    ok = all(sorted(v) == list(range(1, n + 1)) and max(v.values()) < len(right)
             and len(set(v.values())) == n for v in pairs.values())
    if not ok or n < 2 or not all(left) or not all(right) or left[-1].endswith(":"):
        return None
    t = _intro(text[:marks[0][0]], tail1, tail2)
    m = {k: [v[i] for i in range(1, n + 1)] for k, v in pairs.items()}
    if not t or len({tuple(v) for v in m.values()}) != len(m) or len(set(right)) != len(right):
        return None
    return {"k": "match", "t": t, "items": left, "right": right, "c": m[correct], "map": m}


def letter_of(shape: dict, value: list) -> str:
    """O'quvchi yig'gan javob qaysi A–D variantga teng; hech biriga teng bo'lmasa «?»."""
    return next((k for k, v in shape["map"].items() if v == value), "?")


# ---------------------------------------------------------------
#  Dalil: izohdan javobni yashirib, yo'l ko'rsatish
# ---------------------------------------------------------------
_WORD = re.compile(r"[\w‘’ʻʼ'`]+")
MASK = "▒▒▒"


def _stem(w: str) -> str:
    return re.sub(r"[‘’ʻʼ'`]", "", w.casefold())


def clue(explanation: str | None, right_text: str | None) -> str | None:
    """Izohdagi to'g'ri javob so'zlari va raqamlari yashiriladi. Foydali matn qolmasa — None."""
    exp = _clean((explanation or "").split("📚")[0])
    if len(exp) < 40 or not _clean(right_text or ""):
        return None
    keys = {_stem(w) for w in _WORD.findall(right_text)}
    keys = {k for k in keys if k.isdigit() or len(k) >= 3}

    def hide(m):
        w = _stem(m.group(0))
        for k in keys:
            if w == k or (k[0].isdigit() and k[:4] in w) or (len(k) >= 4 and len(w) >= 4 and w[:max(4, len(k) - 3)] == k[:max(4, len(k) - 3)]):
                return MASK
        return m.group(0)

    out = _WORD.sub(hide, exp)
    out = re.sub(rf"{MASK}(?:[\s,]+{MASK})+", MASK, out)
    left = [w for w in _WORD.findall(out.replace(MASK, " ")) if len(w) > 2]
    if len(left) < 5 or MASK not in out or len(left) < 1.5 * out.count(MASK):
        return None
    return out


# ---------------------------------------------------------------
#  Xarita: variantlarning hammasi tarixiy xaritadagi shahar bo'lsa
# ---------------------------------------------------------------
def _city(s: str) -> str:
    return re.sub(r"\s+shahri$", "", _stem(_clean(s).rstrip(".;")))


def pins(options: dict, dots: dict) -> dict | None:
    """dots: {shahar nomi: [x, y]}. Hamma variant shahar bo'lsa {"A": [x, y], …}, aks holda None."""
    base = {_stem(k): v for k, v in dots.items()}
    out = {}
    for k, v in options.items():
        w = _city(v or "")
        w = next((x for x in (w, *(w[:-n] for n in (2, 3, 5) if w.endswith(("da", "dan", "da edi")[(2, 3, 5).index(n)]))) if x in base), None)
        if w is None:
            return None
        out[k] = base[w]
    return out if len(out) == 4 and len({tuple(x) for x in out.values()}) == 4 else None
