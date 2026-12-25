"""Veb-ilova: admin paneli — Saralash (yangi yuklangan savollarni birma-bir ko'rib tasdiqlash) va Tarjimalar.

Faqat to'liq adminlar. Savollar `review` bo'yicha (app/services/saralash.py):
new/later — kutmoqda (o'quvchi ko'rmaydi), ✅ bosilsa ok, 🗑 bosilsa butunlay o'chiriladi (o'quvchilar hali
ko'rmagan, javoblar tarixi yo'q). Ikki tur: «q» — A–D savol (questions), «o» — yozma javobli savol (open_questions).

Tarjimalar (`question_translations.holat`): ok — o'quvchiga ko'rinadi; stale — o'zbekcha matn o'zgargan;
ai — tekin AI taklifi. stale/ai o'quvchiga chiqmaydi (o'quvchi o'zbekchasini ko'radi), admin ✅ bosguncha.
"""
from __future__ import annotations

from aiohttp import web
from sqlalchemy import func, select

from .db import SessionLocal
from .models import OpenQuestion, Question, QuestionTranslation, Subject, Topic
from .tartib import skey, tkey

TR_WAIT = ("stale", "ai")

# ---------------------------------------------------------------
#  💻 Kompyuter brauzerida ochish: Telegram'siz kirish uchun 12 soatlik imzolangan havola.
#  Faqat Saralash API (/api/sr/) va savol rasmlari ochiladi; har so'rovda adminlik yana tekshiriladi.
# ---------------------------------------------------------------
SR_PATHS = ("/api/sr/", "/api/s/qimg/")
SR_HOURS = 24 * 30  # brauzerda 30 kun kirilgan holda turadi («🚪 Chiqish» bilan o'chadi)


def _sr_sig(body: str, token: str) -> str:
    import hashlib
    import hmac

    key = hmac.new(b"SaralashLink", token.encode(), hashlib.sha256).digest()
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()[:32]


def make_sr_token(tg_id: int, token: str, now: float | None = None, hours: int = SR_HOURS) -> str:
    import time

    body = f"{int(tg_id)}.{int((now or time.time()) + hours * 3600)}"
    return f"{body}.{_sr_sig(body, token)}"


def verify_sr_token(value: str, token: str, now: float | None = None) -> dict | None:
    import hmac
    import time

    try:
        tg_id, exp, sig = (value or "").split(".")
        body = f"{int(tg_id)}.{int(exp)}"
    except ValueError:
        return None
    if not token or not hmac.compare_digest(sig, _sr_sig(body, token)) or int(exp) < (now or time.time()):
        return None
    return {"id": int(tg_id)}


def _visible():
    """Faol yoki saralashda kutayotgan savol (o'chirilganlarining tarjimasi ko'rsatilmaydi)."""
    return Question.is_active.is_(True) | Question.review.in_(("new", "later", "check"))


def _helpers():
    from .webapp import _err, _json

    return _err, _json


async def _admin(request):
    from .webapp_admin import _admin as check

    await check(request)


async def _tr_map(s, qids) -> dict[int, dict]:
    """{question_id: {lang: {text, a, b, c, d, explanation, holat}}}"""
    out: dict[int, dict] = {}
    if not qids:
        return out
    for r in (await s.scalars(select(QuestionTranslation).where(QuestionTranslation.question_id.in_(list(qids))))).all():
        out.setdefault(r.question_id, {})[r.lang] = {
            "text": r.text or "", "a": r.option_a or "", "b": r.option_b or "", "c": r.option_c or "",
            "d": r.option_d or "", "explanation": r.explanation or "", "holat": r.holat or "ok"}
    return out


async def api_sr_home(request):
    from .services import ai_tarjima, saralash

    await _admin(request)
    async with SessionLocal() as s:
        counts: dict[int, dict[str, int]] = {}
        for model in (Question, OpenQuestion):
            rows = (await s.execute(
                select(model.topic_id, model.review, func.count(model.id))
                .where(model.review.in_(saralash.PENDING)).group_by(model.topic_id, model.review))).all()
            for tid, rv, n in rows:
                c = counts.setdefault(tid, {"new": 0, "later": 0, "check": 0})
                c[rv] += n
        topics = (await s.scalars(select(Topic).where(Topic.id.in_(list(counts) or [0])))).all()
        subj_ids = {t.subject_id for t in topics}
        subjects = (await s.scalars(select(Subject).where(Subject.id.in_(list(subj_ids) or [0])))).all()
        tr_total = int(await s.scalar(
            select(func.count(func.distinct(QuestionTranslation.question_id)))
            .join(Question, Question.id == QuestionTranslation.question_id)
            .where(QuestionTranslation.holat.in_(TR_WAIT), _visible())) or 0)
    by_s: dict[int, list] = {}
    for t in topics:
        by_s.setdefault(t.subject_id, []).append(t)
    out = []
    for sub in sorted(subjects, key=skey):
        ts = sorted(by_s.get(sub.id, []), key=tkey)
        items = [{"id": t.id, "name": t.name, "new": counts[t.id]["new"] + counts[t.id]["check"],
                  "later": counts[t.id]["later"], "check": counts[t.id]["check"]} for t in ts]
        out.append({"id": sub.id, "name": sub.name, "topics": items, "check": sum(x["check"] for x in items),
                    "pending": sum(x["new"] + x["later"] for x in items)})
    return web.json_response({"on": await saralash.enabled(), "ai": ai_tarjima.enabled(), "tr_total": tr_total,
                              "total": sum(x["pending"] for x in out), "subjects": out})


def _q_view(q, n, flags, trs, split_source, saralash) -> dict:
    exp, src = split_source(q.explanation)
    return {"kind": "q", "id": q.id, "n": n, "text": q.text or "", "a": q.option_a or "", "b": q.option_b or "",
            "c": q.option_c or "", "d": q.option_d or "", "correct": (q.correct_option or "").strip().upper(),
            "answer": q.correct_answer or "", "explanation": exp or "", "source": src or "",
            "img": bool(q.image_path), "mode": q.question_mode or "closed", "review": q.review,
            "tr": trs.get(q.id, {}), "level": saralash.level(flags), "flags": [r for _, r in flags]}


async def _topic_state(s, tid: int) -> dict | None:
    from .services import faktlar, saralash
    from .services.savol_import import split_source

    t = await s.get(Topic, tid)
    if t is None:
        return None
    sub = await s.get(Subject, t.subject_id)
    qs = (await s.scalars(select(Question).where(Question.topic_id == tid,
                                                 (Question.is_active.is_(True)) | Question.review.in_(saralash.PENDING))
                          .order_by(Question.id))).all()
    pending = [q for q in qs if q.review in saralash.PENDING]
    # o'quvchilar javobiga ko'ra qaytarilganlar birinchi
    pending.sort(key=lambda q: (q.review != "check", q.id))
    trs = await _tr_map(s, [q.id for q in pending])
    picks = await saralash.answer_picks(s, [q.id for q in pending])
    sabab = await faktlar.sabablar(s, "q", [q.id for q in pending])
    # takrorni qidirish: mavzudagi faol savollar + shu ro'yxatda undan oldingi kutayotganlar
    active = [(f"#{q.id}-savol (bazada)", q.text or "", saralash.right_text(q)) for q in qs if q.review == "ok" and q.is_active]
    seen: list[tuple[str, str, str]] = []
    out = []
    for n, q in enumerate(pending, 1):
        flags = saralash.audit_one(saralash.as_item(q), active + seen)
        seen.append((f"{n}-savol", q.text or "", saralash.right_text(q)))
        v = _q_view(q, n, flags, trs, split_source, saralash)
        v["stats"] = saralash.picks_line(picks.get(q.id), v["correct"])
        v["sabab"] = sabab.get(q.id, "")
        out.append(v)

    oqs = (await s.scalars(select(OpenQuestion).where(OpenQuestion.topic_id == tid).order_by(OpenQuestion.id))).all()
    o_ok = [(f"#{o.id}-yozma savol (bazada)", o.stem or "") for o in oqs if (o.review or "ok") == "ok"]
    o_seen: list[tuple[str, str]] = []
    o_sabab = await faktlar.sabablar(s, "o", [o.id for o in oqs if o.review in saralash.PENDING])
    for o in oqs:
        if o.review not in saralash.PENDING:
            continue
        v = saralash.open_view(o)
        n = len(out) + 1
        flags = saralash.audit_open(v, o_ok + o_seen)
        o_seen.append((f"{n}-savol", o.stem or ""))
        out.append({"kind": "o", "id": o.id, "n": n, **v, "img": bool(v["img"]), "review": o.review,
                    "sabab": o_sabab.get(o.id, ""), "mode": "open", "tr": {}, "level": saralash.level(flags), "flags": [r for _, r in flags]})
    return {"id": t.id, "name": t.name, "subject": sub.name if sub else "", "active": len(active), "questions": out}


async def api_sr_topic(request):
    _err, _ = _helpers()
    await _admin(request)
    async with SessionLocal() as s:
        st = await _topic_state(s, int(request.match_info["id"]))
    return web.json_response(st) if st else _err("Mavzu topilmadi.", 404)


async def _act_closed(s, q, act, ed, _err):
    """A–D savol. → (xato javobi | None, eslatma)."""
    from . import qtrans
    from .services import saralash
    from .services.savol_import import with_source
    from .webapp_admin import EXPL_MAX, clean_question

    note = ""
    if isinstance(ed, dict):
        image_only = bool(q.image_path) and not (q.text or "").strip()
        if (q.question_mode or "closed") not in ("closed", "image"):
            return _err("Bu turdagi savolni bu yerda tahrirlab bo'lmaydi."), ""
        if image_only:
            # savol va variantlar rasmda: faqat to'g'ri harf, izoh va manba
            letter = str(ed.get("correct") or "").strip().upper()
            if letter not in ("A", "B", "C", "D"):
                return _err("To'g'ri javob harfini tanlang."), ""
            exp = with_source(str(ed.get("explanation") or "").strip(), str(ed.get("source") or "").strip()[:500])
            if exp and len(exp) > EXPL_MAX:
                return _err("Izoh juda uzun."), ""
            q.correct_option, q.explanation = letter, exp or None
        else:
            f, e = clean_question(ed, require_all=True)
            if e:
                return _err(e), ""
            item = {"text": f["text"], "options": [f[k] for k in "abcd"], "correct": f["correct"],
                    "explanation": f["explanation"], "img": bool(q.image_path)}
            red = [r for lv, r in saralash.audit_one(item, []) if lv == "red"]
            if red:
                return _err("Saqlanmadi: " + "; ".join(red)), ""
            changed = (f["text"], f["a"], f["b"], f["c"], f["d"]) != (
                q.text, q.option_a, q.option_b, q.option_c, q.option_d)
            q.text, q.option_a, q.option_b, q.option_c, q.option_d = f["text"], f["a"], f["b"], f["c"], f["d"]
            q.correct_option, q.correct_answer = f["correct"], f[f["correct"].lower()]
            q.explanation = f["explanation"]
            if changed and await qtrans.mark_stale(s, q.id):
                note = "O'zbekcha matn o'zgardi: ru/en tarjimasi eskirgan deb belgilandi va o'quvchiga chiqmaydi. Uni «🌐 Tarjimalar»da yangilang."
    if act == "ok" and q.review == "check":
        await saralash.remember_ok(s, q)
    q.review = act
    q.is_active = act == "ok"
    if act == "ok" and (q.question_mode or "closed") == "closed" and q.correct_option:
        letter = q.correct_option.strip().upper()
        q.correct_answer = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}.get(letter) or q.correct_answer
    return None, note


async def api_sr_act(request):
    """Bitta savol: kind = q | o; action = ok | later | delete. ok/later bilan tahrirlangan maydonlar (edit) ham kelishi mumkin."""
    from .services import faktlar, saralash

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    act = body.get("action")
    kind = body.get("kind") or "q"
    try:
        qid = int(body.get("id"))
    except (TypeError, ValueError):
        return _err("Savol tanlanmadi.")
    if act not in ("ok", "later", "delete"):
        return _err("Noma'lum amal.")
    note = ""
    async with SessionLocal() as s:
        q = await s.get(OpenQuestion if kind == "o" else Question, qid)
        if q is None or q.review not in saralash.PENDING:
            return _err("Bu savol allaqachon ko'rilgan yoki topilmadi.", 404)
        tid = q.topic_id
        ed = body.get("edit")
        if act == "delete" and q.review == "check":
            # o'quvchilar ko'rgan savol: tarixi (xatolar, statistika) buzilmasin — yashirin o'chiriladi
            q.review = "del"
            if kind == "q":
                q.is_active = False
        elif act == "delete":
            await s.delete(q)
        elif kind == "o":
            if isinstance(ed, dict):
                parts, e = saralash.open_parts(ed, q.parts)
                if e:
                    return _err(e)
                q.stem = " ".join(str(ed.get("stem") or "").split())
                q.parts = parts
            q.review = act
        else:
            bad, note = await _act_closed(s, q, act, ed, _err)
            if bad is not None:
                return bad
        if act == "ok":
            await faktlar.sabab_ochir(s, "q" if kind != "o" else "o", qid)
        await s.commit()
        st = await _topic_state(s, tid)
    return web.json_response({**(st or {}), "note": note})


async def api_sr_green(request):
    """Mavzudagi barcha 🟢 (shubhasiz) yangi savollarni birdan tasdiqlaydi."""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    tid = int(body.get("topic_id") or 0)
    async with SessionLocal() as s:
        st = await _topic_state(s, tid)
        if st is None:
            return _err("Mavzu topilmadi.", 404)
        green = [q for q in st["questions"] if q["level"] == "green" and q["review"] == "new"]
        qids = [q["id"] for q in green if q["kind"] == "q"]
        oids = [q["id"] for q in green if q["kind"] == "o"]
        for q in (await s.scalars(select(Question).where(Question.id.in_(qids or [0])))).all():
            q.review, q.is_active = "ok", True
        for o in (await s.scalars(select(OpenQuestion).where(OpenQuestion.id.in_(oids or [0])))).all():
            o.review = "ok"
        await s.commit()
        st = await _topic_state(s, tid)
    return web.json_response({**st, "done": len(green)})


async def api_sr_green_subject(request):
    """Butun fan: har mavzudagi barcha 🟢 (shubhasiz) yangi savollarni birdan tasdiqlaydi (katta fayl yuklangandan keyin).
    🟡/🔴 lar qoladi — admin faqat shularni birma-bir ko'radi."""
    from .services import saralash

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    sid = int(body.get("subject_id") or 0)
    done = left = 0
    async with SessionLocal() as s:
        tids = set()
        for model in (Question, OpenQuestion):
            tids |= set((await s.scalars(
                select(model.topic_id).join(Topic, Topic.id == model.topic_id)
                .where(Topic.subject_id == sid, model.review.in_(saralash.PENDING)).distinct())).all())
        for tid in sorted(tids):
            st = await _topic_state(s, tid)
            if st is None:
                continue
            green = [q for q in st["questions"] if q["level"] == "green" and q["review"] == "new"]
            left += len(st["questions"]) - len(green)
            qids = [q["id"] for q in green if q["kind"] == "q"]
            oids = [q["id"] for q in green if q["kind"] == "o"]
            for q in (await s.scalars(select(Question).where(Question.id.in_(qids or [0])))).all():
                q.review, q.is_active = "ok", True
            for o in (await s.scalars(select(OpenQuestion).where(OpenQuestion.id.in_(oids or [0])))).all():
                o.review = "ok"
            await s.commit()
            done += len(green)
    return web.json_response({"done": done, "left": left})


async def api_sr_later_ok(request):
    """«Keyinroq» qoldirilganlarning hammasini tasdiqlash (oxirida bir marta so'raladi)."""
    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    tid = int(body.get("topic_id") or 0)
    async with SessionLocal() as s:
        rows = (await s.scalars(select(Question).where(Question.topic_id == tid, Question.review == "later"))).all()
        for q in rows:
            q.review, q.is_active = "ok", True
        orows = (await s.scalars(select(OpenQuestion).where(OpenQuestion.topic_id == tid, OpenQuestion.review == "later"))).all()
        for o in orows:
            o.review = "ok"
        await s.commit()
        st = await _topic_state(s, tid)
    if st is None:
        return _err("Mavzu topilmadi.", 404)
    return web.json_response({**st, "done": len(rows) + len(orows)})


async def api_sr_toggle(request):
    from .services import saralash

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    await saralash.set_enabled(bool(body.get("on")))
    return web.json_response({"on": await saralash.enabled()})


# ---------------------------------------------------------------
#  Tarjimalar: eskirgan (stale) va AI taklif qilgan (ai) tarjimalarni ko'rish, tuzatish, tasdiqlash
# ---------------------------------------------------------------
async def _tr_item(s, q) -> dict:
    from .services.savol_import import split_source

    t = await s.get(Topic, q.topic_id)
    sub = await s.get(Subject, t.subject_id) if t else None
    exp, src = split_source(q.explanation)
    return {"id": q.id, "topic": t.name if t else "", "subject": sub.name if sub else "", "text": q.text or "",
            "a": q.option_a or "", "b": q.option_b or "", "c": q.option_c or "", "d": q.option_d or "",
            "correct": (q.correct_option or "").strip().upper(), "explanation": exp or "", "source": src or "",
            "img": bool(q.image_path), "review": q.review, "tr": (await _tr_map(s, [q.id])).get(q.id, {})}


async def api_sr_tr_list(request):
    """Tarjimasi kutayotgan savollar (birinchisi to'liq) va jami soni."""
    await _admin(request)
    async with SessionLocal() as s:
        ids = list((await s.scalars(
            select(QuestionTranslation.question_id)
            .join(Question, Question.id == QuestionTranslation.question_id)
            .where(QuestionTranslation.holat.in_(TR_WAIT), _visible())
            .group_by(QuestionTranslation.question_id).order_by(QuestionTranslation.question_id))).all())
        skip = {int(x) for x in (request.query.get("skip") or "").split(",") if x.isdigit()}
        rest = [i for i in ids if i not in skip] or ids
        item = None
        if rest:
            q = await s.get(Question, rest[0])
            item = await _tr_item(s, q) if q else None
    return web.json_response({"total": len(ids), "item": item})


async def _tr_one(request):
    from . import qtrans

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    lang = str(body.get("lang") or "").lower()
    try:
        qid = int(body.get("id"))
    except (TypeError, ValueError):
        return None, None, _err("Savol tanlanmadi."), body
    if lang not in qtrans.LANGS:
        return None, None, _err("Til noto'g'ri."), body
    return qid, lang, None, body


async def api_sr_tr_ai(request):
    """Tekin Gemini bilan tarjima taklifi (holat = ai, admin ✅ bosguncha yashirin)."""
    from . import qtrans
    from .services import ai_tarjima
    from .services.savol_import import split_source

    _err, _ = _helpers()
    qid, lang, bad, _b = await _tr_one(request)
    if bad is not None:
        return bad
    async with SessionLocal() as s:
        q = await s.get(Question, qid)
        if q is None or not (q.text or "").strip():
            return _err("Bu savolni (rasmli) AI tarjima qila olmaydi.")
        exp, _src = split_source(q.explanation)
        src = {"text": q.text, "a": q.option_a or "", "b": q.option_b or "", "c": q.option_c or "",
               "d": q.option_d or "", "explanation": exp or ""}
    try:
        tr = await ai_tarjima.translate(lang, src)
    except ai_tarjima.TarjimaError as exc:
        return _err(str(exc))
    async with SessionLocal() as s:
        row = await qtrans.upsert(s, qid, lang, tr["text"], {L: tr[L.lower()] for L in "ABCD"}, tr["explanation"])
        row.holat = "ai"
        await s.commit()
        q = await s.get(Question, qid)
        return web.json_response({"item": await _tr_item(s, q)})


async def api_sr_tr_save(request):
    """Admin tarjimani o'zi yozdi / tuzatdi: holat = ok (o'quvchiga chiqadi)."""
    from . import qtrans

    _err, _ = _helpers()
    qid, lang, bad, body = await _tr_one(request)
    if bad is not None:
        return bad
    text = " ".join(str(body.get("text") or "").split())
    opts = {L: " ".join(str(body.get(L.lower()) or "").split()) for L in "ABCD"}
    if not text or not all(opts.values()):
        return _err("Savol va 4 ta variantning tarjimasini to'liq yozing.")
    async with SessionLocal() as s:
        q = await s.get(Question, qid)
        if q is None:
            return _err("Savol topilmadi.", 404)
        await qtrans.upsert(s, qid, lang, text, opts, " ".join(str(body.get("explanation") or "").split()))
        await s.commit()
        return web.json_response({"item": await _tr_item(s, q)})


async def api_sr_tr_ok(request):
    """Tarjimani o'zgartirmasdan tasdiqlash (eskirgan bo'lsa ham to'g'ri deb topildi yoki AI taklifi to'g'ri)."""
    _err, _ = _helpers()
    qid, lang, bad, _b = await _tr_one(request)
    if bad is not None:
        return bad
    async with SessionLocal() as s:
        row = await s.scalar(select(QuestionTranslation).where(
            QuestionTranslation.question_id == qid, QuestionTranslation.lang == lang))
        if row is None:
            return _err("Tarjima topilmadi.", 404)
        row.holat = "ok"
        await s.commit()
        q = await s.get(Question, qid)
        return web.json_response({"item": await _tr_item(s, q)})


async def api_sr_tr_del(request):
    from . import qtrans

    _err, _ = _helpers()
    qid, lang, bad, _b = await _tr_one(request)
    if bad is not None:
        return bad
    async with SessionLocal() as s:
        await qtrans.remove(s, qid, lang)
        await s.commit()
        q = await s.get(Question, qid)
        return web.json_response({"item": await _tr_item(s, q) if q else None})

# ---------------------------------------------------------------
#  🔁 Qayta ko'rish: saralashdan o'tgan (o'quvchilarga ko'rinib turgan) savollarni yana birma-bir ko'rish.
#  Savollar shu paytda ham o'quvchilarga ko'rinadi. ✅ Qoldirish → qk_at belgilanadi; 🗑 Olib tashlash →
#  yashirin o'chirish (review="del", o'quvchilar natijasi saqlanadi), ↩️ bilan qaytarsa bo'ladi.
# ---------------------------------------------------------------
QK_BATCH = 10


def _qk_live(model):
    if model is Question:
        return (Question.is_active.is_(True), Question.review == "ok")
    return (OpenQuestion.review == "ok",)


async def api_sr_qk_home(request):
    await _admin(request)
    async with SessionLocal() as s:
        counts: dict[int, list[int]] = {}  # topic_id -> [jami, qayta ko'rilmagan]
        for model in (Question, OpenQuestion):
            rows = (await s.execute(
                select(model.topic_id, func.count(model.id), func.count(model.id).filter(model.qk_at.is_(None)))
                .where(*_qk_live(model)).group_by(model.topic_id))).all()
            for tid, n, left in rows:
                c = counts.setdefault(tid, [0, 0])
                c[0] += int(n or 0)
                c[1] += int(left or 0)
        topics = (await s.scalars(select(Topic).where(Topic.id.in_(list(counts) or [0])))).all()
        subjects = (await s.scalars(select(Subject).where(
            Subject.id.in_(list({t.subject_id for t in topics}) or [0])))).all()
    by_s: dict[int, list] = {}
    for t in topics:
        by_s.setdefault(t.subject_id, []).append(t)
    out = []
    for sub in sorted(subjects, key=skey):
        items = [{"id": t.id, "name": t.name, "total": counts[t.id][0], "left": counts[t.id][1]}
                 for t in sorted(by_s.get(sub.id, []), key=tkey)]
        out.append({"id": sub.id, "name": sub.name, "topics": items,
                    "total": sum(x["total"] for x in items), "left": sum(x["left"] for x in items)})
    return web.json_response({"subjects": out, "left": sum(x["left"] for x in out),
                              "total": sum(x["total"] for x in out)})


async def _qk_state(s, tid: int, skip: set[tuple[str, int]] | None = None) -> dict | None:
    """Mavzuda hali qayta ko'rilmagan savollardan keyingi QK_BATCH tasi (avto-tekshiruv va o'quvchilar tanlovi bilan)."""
    from .services import saralash
    from .services.savol_import import split_source

    skip = skip or set()
    t = await s.get(Topic, tid)
    if t is None:
        return None
    sub = await s.get(Subject, t.subject_id)
    qs = (await s.scalars(select(Question).where(Question.topic_id == tid, *_qk_live(Question))
                          .order_by(Question.id))).all()
    oqs = (await s.scalars(select(OpenQuestion).where(OpenQuestion.topic_id == tid, *_qk_live(OpenQuestion))
                           .order_by(OpenQuestion.id))).all()
    left_q = [q for q in qs if q.qk_at is None]
    left_o = [o for o in oqs if o.qk_at is None]
    total, left = len(qs) + len(oqs), len(left_q) + len(left_o)
    batch_q = [q for q in left_q if ("q", q.id) not in skip][:QK_BATCH]
    batch_o = [o for o in left_o if ("o", o.id) not in skip][:max(0, QK_BATCH - len(batch_q))]
    trs = await _tr_map(s, [q.id for q in batch_q])
    picks = await saralash.answer_picks(s, [q.id for q in batch_q])
    every = [(f"#{q.id}-savol", q.text or "", saralash.right_text(q), q.id) for q in qs]
    out = []
    for q in batch_q:
        others = [(n, tx, r) for n, tx, r, i in every if i != q.id]
        flags = saralash.audit_one(saralash.as_item(q), others)
        v = _q_view(q, qs.index(q) + 1, flags, trs, split_source, saralash)
        v["stats"] = saralash.picks_line(picks.get(q.id), v["correct"])
        out.append(v)
    o_all = [(f"#{o.id}-yozma savol", o.stem or "", o.id) for o in oqs]
    for o in batch_o:
        v = saralash.open_view(o)
        flags = saralash.audit_open(v, [(n, tx) for n, tx, i in o_all if i != o.id])
        out.append({"kind": "o", "id": o.id, "n": len(qs) + oqs.index(o) + 1, **v, "img": bool(v["img"]),
                    "review": o.review, "mode": "open", "tr": {}, "level": saralash.level(flags),
                    "flags": [r for _, r in flags], "stats": ""})
    return {"id": t.id, "name": t.name, "subject": sub.name if sub else "", "total": total, "left": left,
            "skipped": len(skip), "questions": out}


def _qk_skip(raw) -> set[tuple[str, int]]:
    out = set()
    for x in raw or []:
        try:
            k, i = str(x).split(":", 1)
            if k in ("q", "o"):
                out.add((k, int(i)))
        except ValueError:
            continue
    return out


async def api_sr_qk_topic(request):
    _err, _ = _helpers()
    await _admin(request)
    skip = _qk_skip((request.query.get("skip") or "").split(",") if request.query.get("skip") else [])
    async with SessionLocal() as s:
        st = await _qk_state(s, int(request.match_info["id"]), skip)
    return web.json_response(st) if st else _err("Mavzu topilmadi.", 404)


async def api_sr_qk_act(request):
    """Qayta ko'rik: action = keep (✅ qoldirish, edit bilan ham) | delete (🗑 olib tashlash) | restore (↩️ qaytarish)."""
    from datetime import datetime

    from .services import saralash

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    act = body.get("action")
    kind = body.get("kind") or "q"
    try:
        qid = int(body.get("id"))
    except (TypeError, ValueError):
        return _err("Savol tanlanmadi.")
    if act not in ("keep", "delete", "restore"):
        return _err("Noma'lum amal.")
    note = ""
    async with SessionLocal() as s:
        q = await s.get(OpenQuestion if kind == "o" else Question, qid)
        if q is None:
            return _err("Savol topilmadi.", 404)
        if act == "restore":
            if q.review != "del":
                return _err("Bu savol o'chirilmagan.")
            q.review = "ok"
            if kind == "q":
                q.is_active = True
            q.qk_at = datetime.utcnow()
        else:
            live = q.review == "ok" and (kind == "o" or q.is_active)
            if not live:
                return _err("Bu savol allaqachon olib tashlangan yoki saralashda.", 404)
            if act == "delete":
                q.review = "del"
                if kind == "q":
                    q.is_active = False
            else:
                ed = body.get("edit")
                if kind == "o":
                    if isinstance(ed, dict):
                        parts, e = saralash.open_parts(ed, q.parts)
                        if e:
                            return _err(e)
                        q.stem = " ".join(str(ed.get("stem") or "").split())
                        q.parts = parts
                elif isinstance(ed, dict):
                    bad, note = await _act_closed(s, q, "ok", ed, _err)
                    if bad is not None:
                        return bad
                q.qk_at = datetime.utcnow()
        tid = q.topic_id
        await s.commit()
        st = await _qk_state(s, tid, _qk_skip(body.get("skip")))
    return web.json_response({**(st or {}), "note": note})


async def api_sr_qk_reset(request):
    """Mavzuni qayta ko'rishni boshidan boshlash (hamma savol yana «qayta ko'rilmagan»)."""
    from sqlalchemy import update

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    tid = int(body.get("topic_id") or 0)
    async with SessionLocal() as s:
        for model in (Question, OpenQuestion):
            await s.execute(update(model).where(model.topic_id == tid, *_qk_live(model)).values(qk_at=None))
        await s.commit()
        st = await _qk_state(s, tid)
    return web.json_response(st) if st else _err("Mavzu topilmadi.", 404)


# ---------------------------------------------------------------
#  Alohida sahifa: <manzil>/saralash — brauzerda Telegram orqali bir bosishda kirish.
#  Sahifa /srl/new dan bir martalik kod oladi → admin botda t.me/<bot>?start=srl_<kod> ni bosadi →
#  bot approve_login() qiladi → sahifa /srl/check bilan imzolangan kalitni oladi (localStorage).
# ---------------------------------------------------------------
_LOGINS: dict[str, dict] = {}
_LOGIN_TTL = 600
_BOT_USERNAME = ""


async def _bot_username() -> str:
    global _BOT_USERNAME
    if not _BOT_USERNAME:
        from .webapp_elon import _Bot

        async with _Bot() as bot:
            _BOT_USERNAME = (await bot.get_me()).username or ""
    return _BOT_USERNAME


def _purge_logins() -> None:
    import time

    now = time.time()
    for k in [k for k, v in _LOGINS.items() if now - v["t"] > _LOGIN_TTL]:
        _LOGINS.pop(k, None)


def approve_login(nonce: str, tg_id: int) -> bool:
    """Botdagi «Start» (srl_<kod>): kod hali kutilayotgan bo'lsa, shu admin bilan bog'lanadi."""
    _purge_logins()
    rec = _LOGINS.get(nonce or "")
    if rec is None or rec["tg"] is not None:
        return False
    rec["tg"] = int(tg_id)
    return True


async def srl_new(request):
    import secrets
    import time

    _purge_logins()
    if len(_LOGINS) > 300:
        return web.json_response({"error": "Hozir juda ko'p urinish. Birozdan keyin qayta urinib ko'ring."}, status=429)
    try:
        user = await _bot_username()
    except Exception:  # noqa: BLE001
        return web.json_response({"error": "Bot bilan bog'lanib bo'lmadi. Qayta urinib ko'ring."}, status=503)
    nonce = secrets.token_urlsafe(18)
    _LOGINS[nonce] = {"t": time.time(), "tg": None}
    return web.json_response({"nonce": nonce, "url": f"https://t.me/{user}?start=srl_{nonce}"})


async def srl_check(request):
    from .admin_roles import is_full_admin
    from .config import settings

    _purge_logins()
    nonce = request.query.get("n", "")
    rec = _LOGINS.get(nonce)
    if rec is None:
        return web.json_response({"expired": True})
    if rec["tg"] is None:
        return web.json_response({"wait": True})
    _LOGINS.pop(nonce, None)
    if not is_full_admin(rec["tg"]):
        return web.json_response({"error": "Saralash faqat adminlar uchun."}, status=403)
    return web.json_response({"token": make_sr_token(rec["tg"], settings.bot_token)})


async def api_sr_link(request):
    """Faqat Telegram ichidan (initData bilan) — brauzer uchun havola."""
    from .config import settings
    from .web_crop import public_base_url

    _err, _ = _helpers()
    await _admin(request)
    if not request.headers.get("X-Init-Data"):
        return _err("Havolani Telegram ichidagi veb-ilovadan oling.", 403)
    base = (public_base_url() or f"https://{request.host}").rstrip("/")
    return web.json_response({"url": f"{base}/saralash?sr={make_sr_token(request['tg_id'], settings.bot_token)}",
                              "address": f"{base}/saralash", "days": SR_HOURS // 24})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_post("/api/sr/link", api_sr_link)
    r.add_post("/srl/new", srl_new)
    r.add_get("/srl/check", srl_check)
    r.add_get("/api/sr/qk/home", api_sr_qk_home)
    r.add_get("/api/sr/qk/topic/{id:\\d+}", api_sr_qk_topic)
    r.add_post("/api/sr/qk/act", api_sr_qk_act)
    r.add_post("/api/sr/qk/reset", api_sr_qk_reset)
    r.add_get("/api/sr/home", api_sr_home)
    r.add_get("/api/sr/topic/{id:\\d+}", api_sr_topic)
    r.add_post("/api/sr/act", api_sr_act)
    r.add_post("/api/sr/green", api_sr_green)
    r.add_post("/api/sr/green_subject", api_sr_green_subject)
    r.add_post("/api/sr/later_ok", api_sr_later_ok)
    r.add_post("/api/sr/toggle", api_sr_toggle)
    r.add_get("/api/sr/tr", api_sr_tr_list)
    r.add_post("/api/sr/tr_ai", api_sr_tr_ai)
    r.add_post("/api/sr/tr_save", api_sr_tr_save)
    r.add_post("/api/sr/tr_ok", api_sr_tr_ok)
    r.add_post("/api/sr/tr_del", api_sr_tr_del)
