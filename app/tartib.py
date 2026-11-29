"""Fan va mavzularning yagona tartibi (bot va veb-ilovaning hamma joyida bir xil).

Fanlar: sinf bo'yicha (5, 6, 7 … 11), bir sinf ichida darsliklar katalogidagi tartib
(O'zbekiston tarixi, keyin Jahon tarixi). Sinfsiz fanlar (masalan «KUNDALIK TESTLAR») oxirida.
Mavzular: darslikdagi tartib — nom boshidagi raqam («1-mavzu», «2–3-§», «4-dars») bo'yicha;
raqamsiz mavzu katalogdagi nomga mos kelsa, o'sha o'rinda; boshqalari oxirida, qo'shilgan tartibda.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .services.darsliklar import _sim, books, norm, topic_range

_GRADE = re.compile(r"(\d{1,2})\s*-?\s*sinf", re.I)
_BIG = 10_000


def _natural(text: str):
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"(\d+)", norm(text)))


@lru_cache(maxsize=1)
def _catalog() -> tuple[dict, dict]:
    """(fan nomi → katalogdagi o'rni, fan nomi → [mavzu nomlari])."""
    pos, tops = {}, {}
    for i, b in enumerate(books()):
        key = norm(b.get("subject"))
        pos[key] = i
        tops[key] = [t.get("name", "") for t in b.get("topics") or []]
    return pos, tops


def subject_key(name: str):
    n = norm(name)
    g = _GRADE.search(n)
    grade = int(g.group(1)) if g else _BIG
    pos = _catalog()[0].get(n, _BIG)
    if pos == _BIG and g:  # katalogda yo'q, lekin sinfi bor: O'zbekiston tarixi Jahon tarixidan oldin
        pos = 0 if "o'zbekiston" in n else 1 if "jahon" in n else 2
        pos += _BIG // 2
    return (grade, pos, _natural(name))


def topic_key(topic_name: str, subject_name: str = "", topic_id: int = 0):
    r = topic_range(topic_name)
    if r:
        return (0, r[0], r[1], _natural(topic_name), topic_id)
    names = _catalog()[1].get(norm(subject_name)) or []
    best, idx = 0.0, None
    for i, c in enumerate(names):
        if norm(c).endswith(norm(topic_name)) and len(norm(topic_name)) >= 6:
            best, idx = 1.0, i
            break
        sim = _sim(c, topic_name)
        if sim > best:
            best, idx = sim, i
    if idx is not None and best >= 0.6:
        cr = topic_range(names[idx])
        return (0, cr[0] if cr else idx + 1, cr[1] if cr else idx + 1, _natural(topic_name), topic_id)
    return (1, _BIG, _BIG, (), topic_id or 0)


def sort_subjects(items, name=lambda x: x.name):
    return sorted(items, key=lambda x: subject_key(name(x) or ""))


def sort_topics(items, subject_name: str = "", name=lambda x: x.name, tid=lambda x: x.id):
    return sorted(items, key=lambda x: topic_key(name(x) or "", subject_name, tid(x) or 0))


def _get(x, attr):
    if isinstance(x, dict):
        return x.get(attr)
    if isinstance(x, (tuple, list)):
        return x[1] if attr == "name" and len(x) > 1 and isinstance(x[1], str) else None
    return x if isinstance(x, str) and attr == "name" else getattr(x, attr, None)


def skey(x):
    """sort(key=skey): fan obyekti, {"name": …} yoki nom satri."""
    return subject_key(_get(x, "name") or "")


def tkey(x):
    """sort(key=tkey): mavzu obyekti, {"name": …, "id": …} yoki nom satri."""
    return topic_key(_get(x, "name") or "", "", _get(x, "id") or 0)
