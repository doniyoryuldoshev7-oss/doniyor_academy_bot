"""Veb-ilova: admin paneli — Saralash (yangi yuklangan savollarni birma-bir ko'rib tasdiqlash).

Faqat to'liq adminlar. Savollar `questions.review` bo'yicha (app/services/saralash.py):
new/later — kutmoqda (o'quvchi ko'rmaydi), ✅ bosilsa ok + is_active, 🗑 bosilsa butunlay o'chiriladi
(o'quvchilar hali ko'rmagan, javoblar tarixi yo'q).
"""
from __future__ import annotations

from aiohttp import web
from sqlalchemy import func, select

from .db import SessionLocal
from .models import Question, QuestionTranslation, Subject, Topic
from .tartib import skey, tkey


def _helpers():
    from .webapp import _err, _json

    return _err, _json


async def _admin(request):
    from .webapp_admin import _admin as check

    await check(request)


async def api_sr_home(request):
    from .services import saralash

    await _admin(request)
    async with SessionLocal() as s:
        rows = (await s.execute(
            select(Question.topic_id, Question.review, func.count(Question.id))
            .where(Question.review.in_(saralash.PENDING)).group_by(Question.topic_id, Question.review))).all()
        counts: dict[int, dict[str, int]] = {}
        for tid, rv, n in rows:
            counts.setdefault(tid, {"new": 0, "later": 0})[rv] = n
        topics = (await s.scalars(select(Topic).where(Topic.id.in_(list(counts) or [0])))).all()
        subj_ids = {t.subject_id for t in topics}
        subjects = (await s.scalars(select(Subject).where(Subject.id.in_(list(subj_ids) or [0])))).all()
    by_s: dict[int, list] = {}
    for t in topics:
        by_s.setdefault(t.subject_id, []).append(t)
    out = []
    for sub in sorted(subjects, key=skey):
        ts = sorted(by_s.get(sub.id, []), key=tkey)
        items = [{"id": t.id, "name": t.name, "new": counts[t.id]["new"], "later": counts[t.id]["later"]} for t in ts]
        out.append({"id": sub.id, "name": sub.name, "topics": items,
                    "pending": sum(x["new"] + x["later"] for x in items)})
    return web.json_response({"on": await saralash.enabled(), "total": sum(x["pending"] for x in out), "subjects": out})


async def _topic_state(s, tid: int) -> dict | None:
    from .services import saralash
    from .services.savol_import import split_source

    t = await s.get(Topic, tid)
    if t is None:
        return None
    sub = await s.get(Subject, t.subject_id)
    qs = (await s.scalars(select(Question).where(Question.topic_id == tid,
                                                 (Question.is_active.is_(True)) | Question.review.in_(saralash.PENDING))
                          .order_by(Question.id))).all()
    pending = [q for q in qs if q.review in saralash.PENDING]
    tr_ids = set()
    if pending:
        tr_ids = set((await s.scalars(select(QuestionTranslation.question_id)
                                      .where(QuestionTranslation.question_id.in_([q.id for q in pending])))).all())
    # takrorni qidirish: mavzudagi faol savollar + shu ro'yxatda undan oldingi kutayotganlar
    active = [(f"#{q.id}-savol (bazada)", q.text or "", saralash.right_text(q)) for q in qs if q.review == "ok" and q.is_active]
    seen: list[tuple[str, str, str]] = []
    out = []
    for n, q in enumerate(pending, 1):
        it = saralash.as_item(q)
        flags = saralash.audit_one(it, active + seen)
        seen.append((f"{n}-savol", q.text or "", saralash.right_text(q)))
        exp, src = split_source(q.explanation)
        out.append({"id": q.id, "n": n, "text": q.text or "", "a": q.option_a or "", "b": q.option_b or "",
                    "c": q.option_c or "", "d": q.option_d or "", "correct": (q.correct_option or "").strip().upper(),
                    "answer": q.correct_answer or "", "explanation": exp or "", "source": src or "",
                    "img": bool(q.image_path), "mode": q.question_mode or "closed", "review": q.review,
                    "tr": q.id in tr_ids, "level": saralash.level(flags), "flags": [r for _, r in flags]})
    return {"id": t.id, "name": t.name, "subject": sub.name if sub else "", "active": len(active), "questions": out}


async def api_sr_topic(request):
    _err, _ = _helpers()
    await _admin(request)
    async with SessionLocal() as s:
        st = await _topic_state(s, int(request.match_info["id"]))
    return web.json_response(st) if st else _err("Mavzu topilmadi.", 404)


async def api_sr_act(request):
    """Bitta savol: action = ok | later | delete. ok/later bilan tahrirlangan maydonlar (edit) ham kelishi mumkin."""
    from .services import saralash
    from .webapp_admin import clean_question

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    act = body.get("action")
    try:
        qid = int(body.get("id"))
    except (TypeError, ValueError):
        return _err("Savol tanlanmadi.")
    note = ""
    async with SessionLocal() as s:
        q = await s.get(Question, qid)
        if q is None or q.review not in saralash.PENDING:
            return _err("Bu savol allaqachon ko'rilgan yoki topilmadi.", 404)
        tid = q.topic_id
        if act == "delete":
            await s.delete(q)
        elif act in ("ok", "later"):
            ed = body.get("edit")
            if isinstance(ed, dict):
                if (q.question_mode or "closed") != "closed" or (q.image_path and not (q.text or "").strip()):
                    return _err("Rasmli va ochiq savollarni bu yerda tahrirlab bo'lmaydi.")
                f, e = clean_question(ed, require_all=True)
                if e:
                    return _err(e)
                item = {"text": f["text"], "options": [f[k] for k in "abcd"], "correct": f["correct"],
                        "explanation": f["explanation"], "img": bool(q.image_path)}
                red = [r for lv, r in saralash.audit_one(item, []) if lv == "red"]
                if red:
                    return _err("Saqlanmadi: " + "; ".join(red))
                changed = (f["text"], f["a"], f["b"], f["c"], f["d"], f["correct"]) != (
                    q.text, q.option_a, q.option_b, q.option_c, q.option_d, (q.correct_option or "").strip().upper())
                q.text, q.option_a, q.option_b, q.option_c, q.option_d = f["text"], f["a"], f["b"], f["c"], f["d"]
                q.correct_option, q.correct_answer = f["correct"], f[f["correct"].lower()]
                q.explanation = f["explanation"]
                if changed and await s.scalar(select(func.count(QuestionTranslation.id))
                                              .where(QuestionTranslation.question_id == q.id)):
                    note = "Savolning ru/en tarjimasi bor — uni ham tekshiring (Fanlar → savol → tarjima)."
            q.review = act
            q.is_active = act == "ok"
            if act == "ok" and (q.question_mode or "closed") == "closed" and q.correct_option:
                letter = q.correct_option.strip().upper()
                q.correct_answer = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}.get(letter) or q.correct_answer
        else:
            return _err("Noma'lum amal.")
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
        ids = [q["id"] for q in st["questions"] if q["level"] == "green" and q["review"] == "new"]
        for q in (await s.scalars(select(Question).where(Question.id.in_(ids or [0])))).all():
            q.review, q.is_active = "ok", True
        await s.commit()
        st = await _topic_state(s, tid)
    return web.json_response({**st, "done": len(ids)})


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
        await s.commit()
        st = await _topic_state(s, tid)
    if st is None:
        return _err("Mavzu topilmadi.", 404)
    return web.json_response({**st, "done": len(rows)})


async def api_sr_toggle(request):
    from .services import saralash

    _err, _json = _helpers()
    await _admin(request)
    body = await _json(request)
    await saralash.set_enabled(bool(body.get("on")))
    return web.json_response({"on": await saralash.enabled()})


def setup(app: web.Application) -> None:
    r = app.router
    r.add_get("/api/sr/home", api_sr_home)
    r.add_get("/api/sr/topic/{id:\\d+}", api_sr_topic)
    r.add_post("/api/sr/act", api_sr_act)
    r.add_post("/api/sr/green", api_sr_green)
    r.add_post("/api/sr/later_ok", api_sr_later_ok)
    r.add_post("/api/sr/toggle", api_sr_toggle)
