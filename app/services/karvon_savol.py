"""Karvon testining «Interaktiv» bo'limi: maxsus tuzilgan savollar.

Joylashuvi: app/services/karvon_savol.py, savollar: app/assets/karvon/*.json (bitta kitob — bir yoki bir nechta fayl).
Savol raqami (`id`) hech qachon o'zgarmaydi va qayta ishlatilmaydi: o'quvchining javoblari shu raqam bilan saqlanadi.
Seansda va API'da u manfiy (−id), shuning uchun bankdagi A–D savollar raqami bilan aralashmaydi.

Turlari (k): year, open, pick, text, place, suhbat, seq, match, multi, kim (o'ramni egasiga berish), guvohnoma,
soat (asr va uning qismi), nom (xaritadagi hududga nom qo'yish). Umumiy maydonlar: t — savol, c — javob,
clue — dalil, e — izoh, p — bet, mavzu — «7-ozb/3». O'chirilgan raqamlar: 70002.
Faylda xato savol bo'lsa, faqat o'sha savol tushib qoladi.
"""
from __future__ import annotations

import json
import logging
import random
import re
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)
PAPKA = Path(__file__).resolve().parent.parent / "assets" / "karvon"
YEAR_FARQ = 10
_PUBLIC = ("t", "items", "right", "txt", "bank", "sel", "f", "lo", "hi", "short", "dots", "n", "tok", "pic", "pts", "yozuv")


def _ints(v, n: int | None = None, top: int | None = None) -> bool:
    return (isinstance(v, list) and all(type(x) is int and x >= 0 for x in v)
            and (n is None or len(v) == n) and (top is None or all(x < top for x in v)))


def xato(q: dict, shaharlar) -> str | None:
    """Savol tuzilishidagi xato matni yoki None."""
    k, c = q.get("k"), q.get("c")
    if type(q.get("id")) is not int or q["id"] <= 0 or not str(q.get("t") or "").strip():
        return "id yoki savol matni yo'q"
    if not re.fullmatch(r"[\w-]+/\d+", str(q.get("mavzu") or "")):
        return "mavzu noto'g'ri"
    try:
        ok = {
            "year": lambda: all(type(q[x]) is int for x in ("lo", "hi", "c")) and q["lo"] + YEAR_FARQ < c < q["hi"],
            "open": lambda: len(q["f"]) == len(q["a"]) == len(c) > 0 and all(q["a"]) and all(norm(x) for x in c),
            "pick": lambda: len(q["txt"]) == len(q["sel"]) + 1 and _ints(c, len(q["sel"])) and all(x < len(s) for x, s in zip(c, q["sel"])),
            "text": lambda: _ints(c, len(q["txt"]) - 1, len(q["bank"])) and len(set(c)) == len(c),
            "place": lambda: _ints(c, len(q["items"]), len(q["dots"])) and len(set(c)) == len(c)
            and len(q["short"]) == len(c) and all(norm(x) in shaharlar for x in q["dots"]),
            "suhbat": lambda: len(q["steps"]) == q["n"] + 1 and _ints(c, q["n"]) and 0 < q["need"] <= q["n"]
            and all(x < len(s["o"]) for x, s in zip(c, q["steps"])) and all(s["y"] and s["x"] for s in q["steps"][1:]),
            "seq": lambda: sorted(c) == list(range(len(q["items"]))) and len(c) > 2,
            "match": lambda: _ints(c, len(q["items"]), len(q["right"])) and len(set(c)) == len(c),
            "kim": lambda: type(c) is int and 0 <= c < len(q["items"]) == len(q["pic"]) and len(q["items"]) > 2 and q["tok"],
            "guvohnoma": lambda: len(q["f"]) == len(q["sel"]) and q["pic"]
            and _ints(c, len(q["sel"])) and all(x < len(s) for x, s in zip(c, q["sel"])),
            "soat": lambda: _ints(c, 2) and 1 <= c[0] <= 12 and c[1] < len(q["sel"]),
            "nom": lambda: _ints(c, len(q["pts"]), len(q["items"])) and len(set(c)) == len(c)
            and all(len(p) == 2 and 0 <= p[0] <= 1000 and 0 <= p[1] <= 634 for p in q["pts"]),
            "multi": lambda: _ints(c, None, len(q["items"])) and c == sorted(set(c)) and c,
        }[k]()
    except (KeyError, TypeError, IndexError) as e:
        return f"maydon yetishmaydi: {e!r}"
    return None if ok else "javob savolga mos emas"


def norm(s) -> str:
    """Yozma javobni solishtirish: kichik harf, tutuq belgisi va tinish belgilarisiz."""
    return " ".join(re.sub(r"[^\w ]", "", re.sub(r"[‘’ʻʼ'`´]", "", str(s or "").casefold())).split())


@lru_cache(maxsize=1)
def shahar_nomlari() -> frozenset[str]:
    raw = json.loads((PAPKA.parent / "xarita" / "tarix.json").read_bytes())
    return frozenset(norm(d["name"]) for d in raw["dots"])


@lru_cache(maxsize=1)
def hammasi() -> dict[str, list[dict]]:
    """{kitob: [savol]}"""
    shaharlar = shahar_nomlari()
    out: dict[str, list[dict]] = {}
    seen: set[int] = set()
    for f in sorted(PAPKA.glob("*.json")):
        try:
            d = json.loads(f.read_bytes())
            rows, manba = d["savollar"], d["manba"]
        except (ValueError, KeyError, TypeError):
            log.exception("karvon savollari o'qilmadi: %s", f.name)
            continue
        for q in rows:
            e = xato(q, shaharlar) or ("id takrorlangan" if q["id"] in seen else None)
            if e:
                log.error("karvon savoli tashlab ketildi (%s, id=%s): %s", f.name, q.get("id"), e)
                continue
            seen.add(q["id"])
            out.setdefault(q["mavzu"].split("/")[0], []).append({**q, "manba": manba})
    return out


# Tanlash bosqichida (services/tanlov.py) joylangan savollar: {(kitob, mavzu): [savol]}. Mavzu shu yerda bo'lsa,
# uning fayldagi savollari o'rniga shular chiqadi.
BAZA_ID = 100000
_baza: dict[tuple[str, int], list[dict]] | None = None


async def bazani_oqi(s, majburiy: bool = False) -> None:
    global _baza
    if _baza is not None and not majburiy:
        return
    from sqlalchemy import select

    from ..models import FaktMavzu, FaktTanlov, KarvonSavol

    out: dict[tuple[str, int], list[dict]] = {
        (k, m): [] for k, m in (await s.execute(
            select(FaktMavzu.kitob, FaktMavzu.mavzu).join(FaktTanlov, FaktTanlov.mavzu_id == FaktMavzu.id)
            .where(FaktTanlov.joylangan_at.is_not(None)))).all()}
    for r in (await s.scalars(select(KarvonSavol).where(KarvonSavol.faol.is_(True)).order_by(KarvonSavol.id))).all():
        if (r.kitob, r.mavzu) in out:
            out[r.kitob, r.mavzu].append({**json.loads(r.data), "id": BAZA_ID + r.id, "mavzu": f"{r.kitob}/{r.mavzu}"})
    _baza = out


def mavzu_savollari(fan: str, mavzu: str) -> list[dict]:
    """Bankdagi fan va mavzu nomiga mos interaktiv savollar (katalogdagi kitob va mavzu raqami bo'yicha)."""
    from ..tartib import topic_key
    from .darsliklar import books
    from .darsliklar import norm as nom

    kitob = next((b["key"] for b in books() if nom(b["subject"]) == nom(fan)), None)
    baza = {m: qs for (k, m), qs in (_baza or {}).items() if k == kitob}
    rows = [q for q in hammasi().get(kitob or "", []) if int(q["mavzu"].split("/")[1]) not in baza]
    rows += [q for qs in baza.values() for q in qs]
    if not rows:
        return []
    r = topic_key(mavzu, fan)
    if r[0] != 0:
        return []
    return [q for q in rows if r[1] <= int(q["mavzu"].split("/")[1]) <= r[2]]


def build(q: dict) -> dict:
    """Seans elementi: v — o'quvchi ko'radigan qism, s — faqat serverda qoladigan qism."""
    v = {"id": -q["id"], "k": q["k"], **{x: q[x] for x in _PUBLIC if x in q}}
    if q["k"] == "suhbat":
        v["first"] = _qadam(q["steps"][0])
    s = {x: q[x] for x in ("a", "steps", "need", "clue") if q.get(x)}
    s["e"] = f"{q.get('e') or ''}\n({q['manba']}{', ' + q['p'] if q.get('p') else ''})".strip()
    return {"v": v, "c": q["c"], "m": None, "cl": bool(q.get("clue")) and q["k"] != "suhbat", "s": s}


def _qadam(st: dict, old: str = "") -> dict:
    out = {"who": st["who"], "name": st["name"], "t": f"{old} {st['t']}".strip()}
    if st.get("o"):
        out["o"] = st["o"]
    return out


def qadam(it: dict, step: int, v: int) -> dict:
    """Suhbatda bitta javob: to'g'rimi va keyingi gap."""
    ok, n = it["c"][step] == v, it["s"]["steps"][step + 1]
    return {"ok": ok, "next": _qadam(n, n["y"] if ok else n["x"])}


def suhbat_holati(it: dict, d: list[int]) -> dict:
    """Sahifa yangilansa, suhbat to'xtagan joyidan davom etadi."""
    r = [qadam(it, i, v) for i, v in enumerate(d)]
    steps = it["s"]["steps"]
    return {"v": d, "log": [{"me": steps[i]["o"][v], "ok": r[i]["ok"]} for i, v in enumerate(d)], "step": r[-1]["next"] if r else None}


def clean(it: dict, value):
    """Mijoz javobini tekshiradi; shakli noto'g'ri bo'lsa None."""
    q, k = it["v"], it["v"]["k"]
    if k == "year":
        return value if type(value) is int and q["lo"] <= value <= q["hi"] else None
    if k == "open":
        good = isinstance(value, list) and len(value) == len(q["f"]) and all(isinstance(x, str) and x.strip() for x in value)
        return [x.strip()[:100] for x in value] if good else None
    if k == "kim":
        return value if type(value) is int and 0 <= value < len(q["items"]) else None
    if k == "soat":
        return value if _ints(value, 2) and 1 <= value[0] <= 12 and value[1] < len(q["sel"]) else None
    if k in ("pick", "guvohnoma"):
        return value if _ints(value, len(q["sel"])) and all(x < len(s) for x, s in zip(value, q["sel"])) else None
    if k == "multi":
        return sorted(value) if value and _ints(value, None, len(q["items"])) and len(set(value)) == len(value) else None
    if k == "suhbat":
        return value if _ints(value, q["n"]) else None
    n, top = {"text": lambda: (len(q["txt"]) - 1, len(q["bank"])), "place": lambda: (len(q["items"]), len(q["dots"])),
              "nom": lambda: (len(q["pts"]), len(q["items"])), "seq": lambda: (len(q["items"]),) * 2, "match": lambda: (len(q["items"]), len(q["right"]))}[k]()
    return value if _ints(value, n, top) and len(set(value)) == n else None


def judge(it: dict, v) -> tuple[bool, list[bool] | None]:
    """(to'g'rimi, yozma javobda har qismi alohida)."""
    k, c = it["v"]["k"], it["c"]
    if k == "year":
        return abs(v - c) <= YEAR_FARQ, None
    if k == "open":
        each = [norm(x) in {norm(y) for y in [*a, r]} for x, a, r in zip(v, it["s"]["a"], c)]
        return all(each), each
    if k == "suhbat":
        return sum(x == y for x, y in zip(v, c)) >= it["s"]["need"], None
    return v == c, None


def half(it: dict, rnd=random) -> dict | None:
    """50/50: yil — oraliq qisqaradi, hukmlar, olimlar va soat — xatolar kamayadi, qolganlari — yarmi joylanadi."""
    q, k, c = it["v"], it["v"]["k"], it["c"]
    if k == "suhbat":
        return None
    if k == "year":
        w = max(40, (q["hi"] - q["lo"]) // 4)
        lo = max(q["lo"], c - rnd.randint(w // 5, w - w // 5))
        return {"range": [lo, min(q["hi"], lo + w)]}
    if k == "kim":
        wrong = [i for i in range(len(q["items"])) if i != c]
        return {"cut": sorted(rnd.sample(wrong, len(q["items"]) // 2))}
    if k == "soat":
        return {"cut": sorted(rnd.sample([i for i in range(1, 13) if i != c[0]], 6))}
    if k == "multi":
        wrong = [i for i in range(len(q["items"])) if i not in c]
        return {"cut": sorted(rnd.sample(wrong, (len(wrong) + 1) // 2))} if wrong else None
    return {"lock": c[: len(c) // 2]} if len(c) > 1 else None
