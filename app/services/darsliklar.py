"""Darsliklar katalogi: sinflar bo'yicha fanlar va mavzular.

Joylashuvi: app/services/darsliklar.py, ma'lumot: app/assets/darsliklar.json

1) Bot ishga tushganda katalogdagi fanlar va mavzular bazaga qo'shiladi
   (yo'qlari qo'shiladi; mavjudlari o'zgartirilmaydi va o'chirilmaydi).
2) Savol yuklashda fayl qaysi darslikka tegishli ekani avtomatik aniqlanadi:
   «1-mavzu. …», «19–20-§. …», «3-dars. …» kabi sarlavhalar katalog bilan
   solishtiriladi va har bir savol o'z mavzusiga joylanadi.
"""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

CATALOG = Path(__file__).resolve().parent.parent / "assets" / "darsliklar.json"

_APOS = str.maketrans({c: "'" for c in "‘’ʻʼ`´′"})
_DASH = str.maketrans({c: "-" for c in "–—−‑"})

# «12-mavzu.», «41–42-mavzular:», «19–20-§.», «§ 12.», «3-dars», «12 - MAVZU»
HEAD_RE = re.compile(
    r"^\s*(?:(\d{1,2})(?:\s*-+\s*(\d{1,2}))?\s*-*\s*(mavzu(?:lar)?\b|§|&|dars\b)|[§&]\s*(\d{1,2})(?:\s*-+\s*(\d{1,2}))?)"
    r"[\s\.:,;•·|)\-]*(.*)$",
    re.I,
)
# «22–23. Qarluqlar…» (ikki raqam — savol raqami bo'la olmaydi)
RANGE_RE = re.compile(r"^\s*(\d{1,2})\s*-\s*(\d{1,2})\s*[\.\)]\s+(\S.{2,200})$")
# «38. Etnik jarayonlar…» — savolga o'xshaydi, shuning uchun faqat katalogdagi nomga juda mos bo'lsa sarlavha
WEAK_RE = re.compile(r"^\s*(\d{1,2})\s*\.\s+([^?]{4,160})$")
BOB_RE = re.compile(r"^\s*(?:[IVXL]+|\d{1,2})\s*-?\s*(?:bob|bo'lim)\b", re.I)
QSTART_RE = re.compile(r"^\s*\d{1,4}\s*[\.\)]\s*\S")
GRADE_RE = re.compile(r"(\d{1,2})\s*-?\s*sinf", re.I)


def norm(text: str | None) -> str:
    t = (text or "").translate(_APOS).translate(_DASH).casefold()
    return " ".join(t.split())


def _tokens(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-zа-яёўқғҳ0-9']+", norm(text).replace("'", "")) if len(w) >= 3}


def _sim(a: str, b: str) -> float:
    x, y = _tokens(a), _tokens(b)
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


@lru_cache(maxsize=1)
def books() -> list[dict]:
    try:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
        return list(data.get("books") or [])
    except Exception:  # noqa: BLE001
        log.exception("Darsliklar katalogi o'qilmadi")
        return []


def topic_title(name: str) -> str:
    """«12-mavzu. Salib yurishlari» -> «Salib yurishlari»."""
    name = name or ""
    m = HEAD_RE.match(name.translate(_DASH))     # tire almashtirish 1:1, joylashuv o'zgarmaydi
    return (name[m.start(6):] if m else name).strip()


def topic_range(name: str):
    """Nom boshidagi raqam(lar): (from, to) yoki None."""
    m = HEAD_RE.match((name or "").translate(_DASH))
    if not m:
        return None
    a = m.group(1) or m.group(4)
    b = m.group(2) or m.group(5) or a
    return int(a), int(b)


# ---------------------------------------------------------------
#  1) Katalogni bazaga yozish
# ---------------------------------------------------------------
async def sync_catalog(session) -> dict:
    """Yo'q fan va mavzularni qo'shadi. Qaytaradi: {"subjects": n, "topics": n}.
    Mavjud fan/mavzu (nomi bir xil yoki raqami bir xil) qayta qo'shilmaydi, hech narsa o'chirilmaydi."""
    from sqlalchemy import select

    from ..models import Subject, Topic

    added_s = added_t = 0
    subjects = {norm(s.name): s for s in (await session.scalars(select(Subject))).all()}
    for book in books():
        subj = subjects.get(norm(book["subject"]))
        if subj is None:
            subj = Subject(name=book["subject"][:255], description=f"{book.get('book', '')} ({book.get('year', '')})"[:1000], is_active=True)
            session.add(subj)
            await session.flush()
            subjects[norm(subj.name)] = subj
            added_s += 1
        have = list(await session.scalars(select(Topic).where(Topic.subject_id == subj.id)))
        names = {norm(t.name) for t in have}
        ranges = {topic_range(t.name) for t in have}
        for t in book["topics"]:
            if norm(t["name"]) in names or (t["from"], t["to"]) in ranges:
                continue
            session.add(Topic(subject_id=subj.id, name=t["name"][:255]))
            added_t += 1
    await session.commit()
    return {"subjects": added_s, "topics": added_t}


async def sync_on_start() -> None:
    from ..db import SessionLocal

    try:
        async with SessionLocal() as session:
            res = await sync_catalog(session)
        print(f"DARSLIKLAR: yangi fan={res['subjects']}, yangi mavzu={res['topics']}", flush=True)
    except Exception:  # noqa: BLE001
        log.exception("Darsliklar katalogini bazaga yozishda xato")


# ---------------------------------------------------------------
#  2) Yuklangan fayl qaysi darslikka tegishli
# ---------------------------------------------------------------
def _headings(lines: list[str]):
    """[(qator, from, to, nom, kuchsizmi)]"""
    out = []
    for i, raw in enumerate(lines):
        line = raw.translate(_DASH)
        m = HEAD_RE.match(line)
        if m:
            a = m.group(1) or m.group(4)
            b = m.group(2) or m.group(5) or a
            title = (m.group(6) or "").strip()
            if len(title) <= 220:
                out.append((i, int(a), int(b), title, False))
            continue
        m = RANGE_RE.match(line)
        if m and int(m.group(1)) < int(m.group(2)):
            out.append((i, int(m.group(1)), int(m.group(2)), m.group(3).strip(), False))
            continue
        m = WEAK_RE.match(line)
        if m:
            out.append((i, int(m.group(1)), int(m.group(1)), m.group(2).strip(), True))
    return out


def _pick(book: dict, a: int, b: int, title: str):
    """Kitob ichida sarlavhaga mos mavzu: (mavzu | None, nom o'xshashligi 0..1).
    Raqam aniq mos kelsa — shu mavzu (muallif nomni qisqa yozgan bo'lishi mumkin);
    raqam oralig'iga tushsa — shu; raqam mos kelmasa — nomi eng o'xshashi."""
    exact = [t for t in book["topics"] if t["from"] == a and t["to"] == b]
    inside = [t for t in book["topics"] if t["from"] <= a <= t["to"]]
    sims = [(_sim(title, topic_title(t["name"])) if title else 0.0, t) for t in book["topics"]]
    best_sim, best_t = max(sims, key=lambda x: x[0]) if sims else (0.0, None)
    for group in (exact, inside):
        if group:
            t = group[0]
            return t, (_sim(title, topic_title(t["name"])) if title else 0.0)
    if best_t is not None and best_sim >= 0.35:
        return best_t, best_sim
    return None, 0.0


def _book_score(book: dict, heads) -> float:
    """Kitob mosligi: sarlavha nomlarining shu kitob mavzulariga o'xshashligi (+ raqam mosligi)."""
    total = 0.0
    for _i, a, b, title, weak in heads:
        if weak:
            continue
        best = 0.0
        for t in book["topics"]:
            sc = (_sim(title, topic_title(t["name"])) if title else 0.0)
            if t["from"] <= a <= t["to"]:
                sc += 0.3
            best = max(best, sc)
        total += best
    n = sum(1 for h in heads if not h[4])
    return total / n if n else 0.0


def _hints(text: str):
    head = norm(text[:1500])
    grades = {int(g) for g in GRADE_RE.findall(head)}
    fans = set()
    if "jahon" in head:
        fans.add("jahon")
    if "o'zbekiston" in head or "ozbekiston" in head:
        fans.add("ozb")
    if "qadimgi dunyo" in head:
        fans.add("jahon")
    if "hikoya" in head:
        fans.add("tarix")
    return grades, fans


def detect(text: str):
    """Qaytaradi: (darslik, [(qator raqami, mavzu nomi | None, sarlavha)]) yoki (None, sabab)."""
    lines = text.split("\n")
    heads = _headings(lines)
    if not any(not h[4] for h in heads):
        return None, None
    grades, fans = _hints(text)
    scored = []
    for book in books():
        sc = _book_score(book, heads)
        if grades and book["grade"] in grades:
            sc += 0.5
        if fans and book["fan"] in fans:
            sc += 0.3
        scored.append((sc, book))
    scored.sort(key=lambda x: -x[0])
    best_sc, best = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    if best_sc < 0.6 or best_sc - second < 0.2:
        return None, ("Fayl qaysi darslikka tegishli ekani aniq bo'lmadi. Faylning boshiga "
                      "«Fan: 7-sinf Jahon tarixi» kabi qator yozing.")
    mapped = []
    for i, a, b, title, weak in heads:
        t, sim = _pick(best, a, b, title)
        if weak:
            # «38. Etnik jarayonlar…» — faqat raqami va nomi katalogdagiga mos bo'lsa sarlavha
            if t is not None and t["from"] == a and sim >= 0.5:
                mapped.append((i, t["name"], lines[i].strip()))
            continue
        mapped.append((i, t["name"] if t is not None else None, lines[i].strip()))
    return best, mapped


OPT_RE = re.compile(r"^\s*[A-Da-d]\s*[\)\.]")
META_RE = re.compile(r"^\s*(izoh|manba|javob|answer|qabul|ru|en|fan|mavzu|to'g'ri javob)\s*[:=]", re.I)
FILE_RE = re.compile(r"^\s*#\s*fayl\s*:", re.I)
QNUM_RE = re.compile(r"^\s*(\d{1,4})\s*[\.\)]\s*\S")
FAN_RE = re.compile(r"^\s*fan\s*[:=]\s*(.+?)\s*$", re.I)


def book_by_subject(name: str | None):
    """«Fan: 7-sinf O'zbekiston tarixi» → katalogdagi darslik (nomi aniq yoki juda o'xshash bo'lsa)."""
    if not name:
        return None
    n = norm(name)
    for b in books():
        if norm(b["subject"]) == n:
            return b
    best = max(books(), key=lambda b: _sim(name, b["subject"]), default=None)
    if best is not None and _sim(name, best["subject"]) >= 0.75:
        g = GRADE_RE.search(name)
        if not g or int(g.group(1)) == best["grade"]:
            return best
    return None


def _by_name(book: dict, title: str, k: int = 3):
    """Nomi eng o'xshash mavzular: [(o'xshashlik, mavzu)], kamayish tartibida."""
    if not title:
        return []
    sims = sorted(((_sim(title, topic_title(t["name"])), t) for t in book["topics"]), key=lambda x: -x[0])
    return [x for x in sims[:k] if x[0] > 0]


def _match(book: dict, a: int, b: int, title: str):
    """Raqamli sarlavha → (holat, mavzu | None, nomzodlar).
    holat: ok — ishonchli; doubt — raqami bir mavzuga, nomi boshqasiga o'xshaydi; unknown — topilmadi."""
    exact = [t for t in book["topics"] if t["from"] == a and t["to"] == b]
    inside = [t for t in book["topics"] if t["from"] <= a <= t["to"]]
    named = _by_name(book, title)
    by_num = (exact or inside or [None])[0]
    if by_num is not None:
        sim = _sim(title, topic_title(by_num["name"])) if title else 1.0
        better = [t for s, t in named if s >= 0.5 and t is not by_num]
        if sim < 0.2 and better:
            return "doubt", None, [by_num] + better[:2]
        return "ok", by_num, []
    if named and named[0][0] >= 0.6:
        return "ok", named[0][1], []
    if named and named[0][0] >= 0.3:
        return "doubt", None, [t for _s, t in named]
    near = sorted(book["topics"], key=lambda t: min(abs(t["from"] - a), abs(t["to"] - a)))[:2]
    return "unknown", None, near + [t for _s, t in named if t not in near]


def _guess_book(text: str, heads):
    """Darslikni aniqlash: sarlavhalar + fayl boshidagi sinf/fan so'zlari (fayl nomi ham). → (darslik | None)."""
    grades, fans = _hints(text)
    strong = [h for h in heads if not h[4]]
    if not strong:
        cands = [b for b in books() if (not grades or b["grade"] in grades) and (not fans or b["fan"] in fans)]
        return cands[0] if grades and fans and len(cands) == 1 else None
    scored = []
    for book in books():
        sc = _book_score(book, strong)
        if grades and book["grade"] in grades:
            sc += 0.5
        if fans and book["fan"] in fans:
            sc += 0.3
        scored.append((sc, book))
    scored.sort(key=lambda x: -x[0])
    best_sc, best = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    if best_sc < 0.6 or best_sc - second < 0.2:
        return None
    return best


def _plain_head(lines, i) -> bool:
    """Raqamsiz sarlavhaga o'xshash qator: savol/variant/izoh emas, qisqa, oldida savol tugagan, keyin savol boshlanadi."""
    st = lines[i].strip()
    if not (3 <= len(st) <= 160) or st.endswith("?") or st[0] in "#[(" or QSTART_RE.match(st) or OPT_RE.match(st):
        return False
    if META_RE.match(st) or BOB_RE.match(st.translate(_APOS)) or "=>" in st or "++" in st:
        return False
    nxt = next((lines[j] for j in range(i + 1, len(lines)) if lines[j].strip()), "")
    if not QSTART_RE.match(nxt):
        return False
    prv = next((lines[j] for j in range(i - 1, -1, -1) if lines[j].strip()), None)
    return prv is None or bool(OPT_RE.match(prv) or META_RE.match(prv) or FILE_RE.match(prv))


def _after_meta(lines, i) -> bool:
    """Qator to'g'ridan-to'g'ri (bo'sh qatorsiz) «Izoh:/Manba:/Javob:» dan keyin keladi — izohning davomi bo'lishi mumkin."""
    return i > 0 and bool(lines[i - 1].strip()) and bool(META_RE.match(lines[i - 1]))


def _annotate_part(lines: list[str], forced, info) -> list[str]:
    """Bitta fayl (yoki bitta xabarlar to'plami) qismi. Sarlavhalar «Fan:»/«Mavzu:» qatorlariga aylanadi."""
    heads = _headings(lines)
    head_rows = {h[0] for h in heads}
    fan_line = next((FAN_RE.match(x).group(1) for x in lines if FAN_RE.match(x)), None)
    book = forced or book_by_subject(fan_line) or _guess_book("\n".join(lines), heads)
    plain = [i for i in range(len(lines)) if i not in head_rows and _plain_head(lines, i)]
    if book is None:
        if any(not h[4] for h in heads) or plain or fan_line:
            info["need_subject"] = True
        return lines
    info["books"].append(book["subject"])

    # sarlavha → (holat, mavzu, nomzodlar)
    found: dict[int, tuple] = {}
    for i, a, b, title, weak in heads:
        st, t, cands = _match(book, a, b, title)
        if weak:
            # «38. Etnik jarayonlar…» — faqat raqami va nomi katalogdagiga mos bo'lsa sarlavha
            if st == "ok" and t["from"] == a and title and _sim(title, topic_title(t["name"])) >= 0.5:
                found[i] = ("ok", t, [])
            continue
        found[i] = (st, t, cands)
    # savol boshlanishi: raqamli qator, oldingi qatori variant/izoh/sarlavha (savol ichidagi «1) …» ro'yxati emas)
    qnums = {}
    prv = None
    for i, x in enumerate(lines):
        if not x.strip():
            continue
        m = QNUM_RE.match(x)
        if m and (prv is None or prv in found or OPT_RE.match(lines[prv]) or META_RE.match(lines[prv])
                  or FILE_RE.match(lines[prv]) or _plain_head(lines, prv)):
            qnums[i] = int(m.group(1))
        prv = i
    for i in plain:
        named = _by_name(book, lines[i].strip())
        nxt = next((n for j, n in qnums.items() if j > i), None)
        prev = next((n for j, n in sorted(qnums.items(), reverse=True) if j < i), None)
        restart = nxt == 1 and (prev or 0) > 1
        if named and named[0][0] >= 0.6 and not _after_meta(lines, i):
            found[i] = ("ok", named[0][1], [])
        elif named and named[0][0] >= 0.3:
            found[i] = ("doubt", None, [t for _s, t in named])
        elif restart:
            found[i] = ("unknown", None, [t for _s, t in named])
    # ostida birorta savol bo'lmagan sarlavha (masalan, «41–48-MAVZULAR • TEST» kabi umumiy sarlavha) tashlanadi
    starts = sorted(found)
    drop = set()
    for k, i in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        if not any(QSTART_RE.match(lines[j]) for j in range(i + 1, end)):
            drop.add(i)
    first = min((i for i in starts if i not in drop), default=None)
    if first is None and fan_line is None and forced is None:
        return lines

    # savol raqami 1 dan qayta boshlangan, lekin sarlavha yo'q — mavzu sarlavhasi tushib qolgan bo'lishi mumkin
    live = {h for h in starts if h not in drop}
    prev_n = None
    for j in range(len(lines)):
        if j in live:
            prev_n = None
            continue
        n = qnums.get(j)
        if n is None:
            continue
        if n == 1 and (prev_n or 0) > 1:
            info["restart"].append(f"«{lines[j].strip()[:50]}» — savol raqami 1 dan qayta boshlandi, lekin oldida mavzu sarlavhasi yo'q")
        prev_n = n

    out = [f"Fan: {book['subject']}"]
    used = set()
    # sarlavhadan oldingi kirish qatorlari (fayl nomi, kitob nomi) tashlanadi, lekin birinchi savoldan boshlab
    # hammasi (izoh, manba, «Javob:») saqlanadi
    q0 = next((j for j, x in enumerate(lines) if QSTART_RE.match(x)), len(lines))
    for i, raw in enumerate(lines):
        if first is not None and i < first and i < q0:
            if not raw.strip():
                out.append(raw)
            continue
        if i in drop or FAN_RE.match(raw):
            continue
        if i in found:
            st, t, cands = found[i]
            rawh = raw.strip()
            if st == "ok":
                used.add(t["name"])
                out.append(f"Mavzu: {t['name']}")
            else:
                out.append(f"Mavzu: {rawh}")
                info["ask"][norm(rawh)] = {"raw": rawh, "kind": st, "cands": [c["name"] for c in cands]}
            continue
        if BOB_RE.match(raw.translate(_APOS)) and not QSTART_RE.match(raw):
            continue
        out.append(raw)
    info["notes"].append(f"📚 {book['subject']}: {len(used)} ta mavzu aniqlandi ({book.get('book', '')}, {book.get('year', '')}).")
    return out


def annotate(text: str, subject: str | None = None):
    """Sarlavhalarni «Fan:» / «Mavzu:» qatorlariga aylantiradi.
    Matn «# Fayl: …» qatorlari bo'yicha qismlarga bo'linadi (ZIP yoki bir necha fayl) — har qism alohida aniqlanadi.
    subject — admin tanlagan fan (darslik aniqlanmaganda).
    Qaytaradi: (matn, izohlar, ogohlantirishlar, info). info: ask {norm(sarlavha): {raw, kind, cands}},
    need_subject (darslik aniqlanmadi), books. Faylda «Mavzu:» qatorlari bo'lsa — matn o'zgarmaydi."""
    info = {"ask": {}, "need_subject": False, "books": [], "notes": [], "restart": []}
    if re.search(r"^\s*mavzu\s*[:=]", text or "", re.I | re.M):
        return text, [], [], info
    forced = book_by_subject(subject) if subject else None
    lines = (text or "").split("\n")
    parts, cur = [], []
    for raw in lines:
        if FILE_RE.match(raw) and cur:
            parts.append(cur)
            cur = []
        cur.append(raw)
    parts.append(cur)
    out = []
    for part in parts:
        out.extend(_annotate_part(part, forced, info))
    warns = []
    for a in info["ask"].values():
        if a["kind"] == "unknown":
            warns.append(f"«{a['raw'][:80]}» sarlavhasi katalogdagi mavzularga mos kelmadi")
        else:
            warns.append(f"«{a['raw'][:80]}» sarlavhasi qaysi mavzu ekani aniq emas")
    warns.extend(info["restart"][:10])
    if len(info["restart"]) > 10:
        warns.append(f"… va yana {len(info['restart']) - 10} joyda savol raqami 1 dan qayta boshlandi")
    if info["need_subject"]:
        warns.append("Fayl (yoki uning bir qismi) qaysi darslikka tegishli ekani aniqlanmadi.")
    return "\n".join(out), info["notes"], warns, info
