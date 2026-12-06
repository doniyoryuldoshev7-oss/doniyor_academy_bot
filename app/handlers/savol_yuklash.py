"""Savol yuklash (bot): yopiq va ochiq savollar, bitta oddiy format.

Joylashuvi: app/handlers/savol_yuklash.py
Tugma: admin menyu, imtihonlar bosh sahifasi → «📥 Savol yuklash» (imq:home).
"""
from __future__ import annotations

import asyncio
import html
import io
import logging
import re
import time

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import select

from ..admin_roles import can_add_questions, is_full_admin
from ..db import SessionLocal
from ..models import ImportBatch, Subject, Topic
from ..services.savol_import import (
    HELP_HTML,
    MAX_FILE,
    MAX_TEXT,
    TEMPLATE_TEXT,
    can_import,
    extract_text,
    history,
    parse_text,
    preview,
    redo_batch,
    resolve_topics,
    save_image_bytes,
    save_parsed,
    template_docx_bytes,
    template_xlsx_bytes,
    undo_batch,
    _batch_counts,
)
from ..tartib import skey, tkey

log = logging.getLogger(__name__)
router = Router()


class ImportQ(StatesGroup):
    collect = State()


def kb(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


def B(text, data):
    return InlineKeyboardButton(text=text, callback_data=data)


def esc(s):
    return html.escape(str(s))


async def show(c: CallbackQuery, text: str, markup):
    try:
        await c.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as exc:
        if "not modified" in str(exc).lower():
            return
        await c.message.answer(text, reply_markup=markup)


async def gate(c: CallbackQuery) -> bool:
    if await can_import(c.from_user.id):
        return True
    await c.answer("Ruxsat yo'q.", show_alert=True)
    return False


async def may_create(uid: int) -> bool:
    return bool(is_full_admin(uid) or await can_add_questions(uid))


def collect_kb(has_text: bool):
    rows = []
    if has_text:
        rows.append([B("✅ Tayyor — tekshirish", "imq:done")])
        rows.append([B("🗑 Yuborganlarimni tozalash", "imq:clr")])
    rows.append([B("📄 Namuna fayl olish", "imq:tpl")])
    rows.append([B("❌ Bekor", "imq:x")])
    return kb(rows)


# ---------------------------------------------------------------
@router.callback_query(F.data == "imq:x")
async def cb_cancel(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(c, "Bekor qilindi.", kb([[B("📥 Savol yuklash", "imq:home")]]))
    await c.answer()


@router.callback_query(F.data.in_({"imq:home", "imq:again"}))
async def cb_home(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    data = await state.get_data()
    if c.data == "imq:again" and data.get("imq_topic"):
        return await _start_collect(c, state, data["imq_topic"])
    await state.clear()
    async with SessionLocal() as s:
        subjects = (await s.scalars(select(Subject).order_by(Subject.name))).all()
    subjects = sorted(subjects, key=skey)
    rows = [[B("📚 " + sub.name[:40], f"imq:s:{sub.id}")] for sub in subjects[:40]]
    rows.insert(0, [B("🤖 Avtomatik: darslik va mavzular fayldan aniqlanadi", "imq:auto")])
    rows.append([B("📜 Yuklashlarim (bekor qilish / tiklash)", "imq:hl")])
    rows.append([B("❌ Bekor", "imq:x")])
    await show(
        c,
        "📥 <b>Savol yuklash</b>\n\n"
        "Qaysi fanga yuklaymiz? Yoki «🤖 Avtomatik» ni bosing — fayldagi «1-mavzu. …», «19–20-§. …» "
        "sarlavhalaridan sinf, darslik va mavzular o'zi aniqlanadi (yoki faylda «Fan:» / «Mavzu:» qatorlari bo'lsin), "
        "bir fayldan bir necha mavzuga yuklash mumkin.",
        kb(rows),
    )
    await c.answer()


def _natural(x):
    """«2-mavzu» «10-mavzu» dan oldin; «5-sinf» «10-sinf» dan oldin."""
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"(\d+)", (x.name or "").casefold()))


@router.callback_query(F.data.startswith("imq:s:"))
async def cb_subject(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    sid = int(c.data.split(":")[2])
    async with SessionLocal() as s:
        sub = await s.get(Subject, sid)
        topics = (await s.scalars(select(Topic).where(Topic.subject_id == sid).order_by(Topic.name))).all()
        topics = sorted(topics, key=tkey)
    if sub is None:
        await c.answer("Fan topilmadi.", show_alert=True)
        return
    if not topics:
        await c.answer("Bu fanda hali mavzu yo'q.", show_alert=True)
        return
    rows = [[B("📖 " + t.name[:45], f"imq:t:{t.id}")] for t in topics[:60]]
    rows.append([B("⬅️ Orqaga", "imq:home")])
    await show(c, f"📚 <b>{esc(sub.name)}</b>\n\nMavzuni tanlang:", kb(rows))
    await c.answer()


@router.callback_query(F.data == "imq:auto")
async def cb_auto(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    await _start_collect(c, state, None)


@router.callback_query(F.data.startswith("imq:t:"))
async def cb_topic(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    await _start_collect(c, state, int(c.data.split(":")[2]))


async def _start_collect(c: CallbackQuery, state: FSMContext, topic_id):
    where = ("🤖 <b>Avtomatik</b>: fayldagi mavzu sarlavhalaridan («1-mavzu. …», «19–20-§. …») darslik va "
             "mavzular aniqlanadi. Butun fan bo'yicha (10 000 tagacha savol) bitta Word faylda yoki bir nechta faylni "
             "ZIP qilib yuborish mumkin (15 MB gacha). Mavzusi aniq bo'lmagan sarlavhani sizdan so'rayman.")
    if topic_id:
        async with SessionLocal() as s:
            t = await s.get(Topic, topic_id)
        if t is None:
            await c.answer("Mavzu topilmadi.", show_alert=True)
            return
        where = f"📖 <b>{esc(t.name)}</b>"
    await state.set_state(ImportQ.collect)
    await state.update_data(imq_topic=topic_id, imq_buf="", imq_fix={}, imq_subj=None, imq_unres=[], imq_busy=False)
    await show(
        c,
        f"{where}\n\n"
        "Savollarni yuboring: matn qilib (uzun bo'lsa bir necha xabar) yoki "
        ".txt / .docx / .zip fayl. Hammasini yuborgach «✅ Tayyor» ni bosing.\n\n" + HELP_HTML,
        collect_kb(False),
    )
    await c.answer()


# ---------------------------------------------------------------
@router.callback_query(F.data == "imq:tpl")
async def cb_template(c: CallbackQuery):
    if not await gate(c):
        return
    await c.message.answer_document(
        BufferedInputFile(("﻿" + TEMPLATE_TEXT).encode("utf-8"), filename="namuna.txt"),
        caption="Namuna (matn). Ochib, o'z savollaringiz bilan almashtiring.",
    )
    try:
        await c.message.answer_document(
            BufferedInputFile(template_docx_bytes(), filename="namuna.docx"),
            caption="Xuddi shu namuna Word ko'rinishida.",
        )
    except Exception:
        log.exception("namuna.docx")
    try:
        await c.message.answer_document(
            BufferedInputFile(template_xlsx_bytes(), filename="namuna.xlsx"),
            caption="Excel jadvali ko'rinishidagi namuna.",
        )
    except Exception:
        log.exception("namuna.xlsx")
    await c.answer()


async def _append(m: Message, state: FSMContext, chunk: str, notes=None):
    data = await state.get_data()
    buf = (data.get("imq_buf") or "")
    buf = (buf + "\n" + chunk) if buf else chunk
    if len(buf) > MAX_TEXT:
        await m.answer("Juda ko'p matn. «✅ Tayyor» ni bosing, qolganini keyingi yuklashda yuboring.",
                       reply_markup=collect_kb(True))
        return
    await state.update_data(imq_buf=buf)
    lines = len([x for x in buf.splitlines() if x.strip()])
    text = f"✅ Qabul qilindi ({lines} qator). Yana yuboring yoki «✅ Tayyor» ni bosing."
    if notes:
        text += "\n\n⚠️ " + "\n⚠️ ".join(esc(n) for n in notes)
    await m.answer(text, reply_markup=collect_kb(True))


async def _take_image(m: Message, state: FSMContext, file_obj, caption):
    try:
        buf = io.BytesIO()
        await m.bot.download(file_obj, destination=buf)
        name = save_image_bytes(buf.getvalue())
    except ValueError as exc:
        await m.answer("❌ " + esc(exc), reply_markup=collect_kb(False))
        return
    except Exception:
        log.exception("savol rasmi")
        await m.answer("❌ Rasmni qabul qilib bo'lmadi. Qayta yuboring.", reply_markup=collect_kb(False))
        return
    chunk = f"[rasm:{name}]" + (("\n" + caption) if (caption or "").strip() else "")
    await _append(m, state, chunk, None if (caption or "").strip() else
                  ["Rasm savol matnisiz keldi: u keyingi yuborgan savolingizga biriktiriladi."])


@router.message(ImportQ.collect, F.photo)
async def msg_photo(m: Message, state: FSMContext):
    if not await can_import(m.from_user.id):
        return
    await _take_image(m, state, m.photo[-1], m.caption)


@router.message(ImportQ.collect, F.document)
async def msg_file(m: Message, state: FSMContext):
    if not await can_import(m.from_user.id):
        return
    doc = m.document
    if (doc.mime_type or "").startswith("image/"):
        return await _take_image(m, state, doc, m.caption)
    if (doc.file_size or 0) > MAX_FILE:
        await m.answer("Fayl juda katta (15 MB dan oshmasin).", reply_markup=collect_kb(False))
        return
    try:
        buf = io.BytesIO()
        await m.bot.download(doc, destination=buf)
        text, notes = await asyncio.to_thread(extract_text, doc.file_name or "", buf.getvalue())
    except ValueError as exc:
        await m.answer("❌ " + esc(exc), reply_markup=collect_kb(False))
        return
    except Exception:
        log.exception("savol fayli")
        await m.answer("❌ Faylni o'qib bo'lmadi. Matnni to'g'ridan-to'g'ri yuboring.", reply_markup=collect_kb(False))
        return
    # fayl nomi ham darslikni aniqlashga yordam beradi («7-sinf O'zbekiston tarixi.docx»); ZIP ichida har fayl o'z nomi bilan
    if not text.lstrip().startswith("# Fayl:"):
        name = (doc.file_name or "fayl").replace("\n", " ")
        text = f"# Fayl: {name}\n{text}"
    await _append(m, state, text, notes)


@router.message(ImportQ.collect, F.text)
async def msg_text(m: Message, state: FSMContext):
    if not await can_import(m.from_user.id):
        return
    await _append(m, state, m.text)


@router.message(ImportQ.collect)
async def msg_other(m: Message):
    await m.answer("Matn yoki .txt / .docx / .zip fayl yuboring.", reply_markup=collect_kb(False))


@router.callback_query(ImportQ.collect, F.data == "imq:clr")
async def cb_clear(c: CallbackQuery, state: FSMContext):
    await state.update_data(imq_buf="", imq_fix={}, imq_subj=None, imq_unres=[], imq_busy=False)
    await show(c, "🗑 Tozalandi. Savollarni qaytadan yuboring.", collect_kb(False))
    await c.answer()


# ---------------------------------------------------------------
#  Tekshirish: darslik → noaniq mavzular (admin tanlaydi) → mavzular jadvali → saqlash (orqa fonda)
# ---------------------------------------------------------------
_TASKS: set = set()     # orqa fondagi saqlashlar (yig'ishtirib yuborilmasin)


async def _analyse(uid, data):
    auto = not data.get("imq_topic")
    # katta fayl (bir necha ming savol) — bot boshqa foydalanuvchilarga javob berishda davom etsin
    res = await asyncio.to_thread(parse_text, data.get("imq_buf") or "", auto, data.get("imq_subj"))
    async with SessionLocal() as s:
        mapping, new_topics, rerrors = await resolve_topics(
            s, res, data.get("imq_topic"), await may_create(uid), create=False,
            overrides=data.get("imq_fix") or {}, ask=auto,
        )
        table = await _table(s, res, mapping) if not rerrors and not res.unresolved else []
    return res, new_topics, rerrors, table


async def _table(s, res, mapping):
    """[(mavzu nomi, savollar soni)] — fayldagi tartibda."""
    from ..services.savol_import import INBOX_NAME

    order, cnt = [], {}
    for q in res.closed + res.open:
        tid = mapping.get(id(q))
        key = tid if tid != -1 else ("new", q.get("topic") or INBOX_NAME)
        if key not in cnt:
            order.append((key, q))
            cnt[key] = 0
        cnt[key] += 1
    out = []
    for key, q in order:
        if isinstance(key, tuple):
            name = "🆕 " + key[1]
        else:
            t = await s.get(Topic, key) if key else None
            name = t.name if t else "?"
        out.append((name, cnt[key]))
    return out


def _report_file(res, extra=None) -> BufferedInputFile:
    lines = ["SAVOL YUKLASH HISOBOTI", ""]
    errs = list(res.errors) + list(extra or [])
    lines.append(f"Xatolar: {len(errs)} ta (bu savollar saqlanmaydi, faylda tuzatib qayta yuklang)")
    lines += ["  • " + e for e in errs] + ["", f"Ogohlantirishlar: {len(res.warnings)} ta"]
    lines += ["  • " + w for w in res.warnings]
    return BufferedInputFile(("\ufeff" + "\n".join(lines)).encode("utf-8"), filename="yuklash_hisoboti.txt")


async def _subject_pick(c, state):
    async with SessionLocal() as s:
        subjects = sorted((await s.scalars(select(Subject))).all(), key=skey)
    rows = [[B("📚 " + sub.name[:40], f"imq:fs:{sub.id}")] for sub in subjects[:40]]
    rows.append([B("✏️ Tuzatib qayta yuboraman", "imq:clr")])
    rows.append([B("❌ Bekor", "imq:x")])
    await show(c, "📚 <b>Fayl qaysi fanga tegishli ekani aniqlanmadi.</b>\n\n"
                  "Fanni tanlang: mavzu sarlavhalari shu fan darsligidan qidiriladi.", kb(rows))


async def _ask_topic(c, state, res, data):
    """Birinchi hal qilinmagan sarlavha: yaqin mavzular + boshqasini tanlash + Taqsimlanmaganlar."""
    u = res.unresolved[0]
    await state.update_data(imq_unres=[x["key"] for x in res.unresolved])
    left = len(res.unresolved)
    why = ("Bu sarlavha katalogdagi mavzularga mos kelmadi." if u["kind"] == "unknown"
           else "Bu sarlavha qaysi mavzu ekani aniq emas (yaqin mavzular quyida).")
    if u["raw"].startswith("("):
        why = "Bu savollar oldida mavzu sarlavhasi yo'q."
    text = (f"❓ <b>Mavzuni tanlang</b> (qoldi: {left} ta)\n\n"
            f"📚 {esc(u['subject'])}\n📄 Fayldagi sarlavha: <b>{esc(u['raw'][:150])}</b>\n"
            f"📝 Ostida: {u['n']} ta savol\n\n{why} Qaysi mavzuga qo'yay?")
    rows = [[B("✅ " + name[:50], f"imq:fx:0:{tid}")] for tid, name in u["cands"]]
    rows.append([B("📂 Boshqa mavzuni tanlash", "imq:fl:0")])
    if await may_create(c.from_user.id) and not u["raw"].startswith("("):
        rows.append([B("🆕 Shu nom bilan yangi mavzu ochish", "imq:fx:0:new")])
    rows.append([B("📥 «Taqsimlanmagan savollar»ga", "imq:fx:0:inbox")])
    if data.get("imq_fix"):
        rows.append([B("↩️ Tanlovlarni qaytadan boshlash", "imq:fr")])
    rows.append([B("❌ Bekor", "imq:x")])
    await show(c, text, kb(rows))


async def _check(c: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not (data.get("imq_buf") or "").strip():
        await show(c, "Hali hech narsa yuborilmadi.", collect_kb(False))
        return
    if len(data.get("imq_buf") or "") > 200_000:
        await show(c, "⏳ Fayl tekshirilmoqda…", None)
    res, new_topics, rerrors, table = await _analyse(c.from_user.id, data)
    auto = not data.get("imq_topic")
    if auto and not data.get("imq_subj") and any(not q.get("subject") and not q.get("topic") for q in res.closed + res.open):
        return await _subject_pick(c, state)
    if res.unresolved and not rerrors:
        return await _ask_topic(c, state, res, data)
    errors = list(res.errors) + rerrors

    head = (
        f"{'✅' if not errors else '⚠️'} <b>Yopiq: {len(res.closed)} ta, ochiq: {len(res.open)} ta</b>"
        f"{f', xato: {len(errors)} ta' if errors else ''}"
    )
    parts = [head]
    if errors:
        parts.append("\n<b>Xatolar:</b>\n" + "\n".join("• " + esc(e) for e in errors[:12]))
        if len(errors) > 12:
            parts.append(f"… va yana {len(errors) - 12} ta xato (to'liq ro'yxat faylda).")
    if res.warnings:
        parts.append("\n<b>Ogohlantirish:</b>\n" + "\n".join("• " + esc(w) for w in res.warnings[:6]))
        if len(res.warnings) > 6:
            parts.append(f"… va yana {len(res.warnings) - 6} ta (faylda).")
    if new_topics:
        parts.append("\n🆕 Yangi mavzu ochiladi: " + esc("; ".join(sorted(set(new_topics)))))
    if len(table) > 1:
        tl = [f"{i}. {esc(n[:48])} — <b>{k}</b>" for i, (n, k) in enumerate(table, 1)]
        tbl = "\n📊 <b>Mavzular bo'yicha ({} ta):</b>\n".format(len(table)) + "\n".join(tl)
        if len(tbl) > 2300:
            tbl = tbl[:2300].rsplit("\n", 1)[0] + "\n… (davomi hisobot faylida)"
        parts.append(tbl)
    elif res.total:
        body = preview(res, 5).split("\n", 1)
        if len(body) > 1:
            parts.append("\n<b>Ko'rinish:</b>" + esc(body[1]))
    parts.append("\n⚠️ Hali bazaga yozilmagan.")
    text = "\n".join(parts)[:3900]

    rows = []
    if res.total and not rerrors and not any("Hech qanday" in e or "juda uzun" in e or "tadan ko'p" in e for e in res.errors):
        n = res.total
        rows.append([B(f"✅ Saqlash ({n} ta)" if not res.errors else f"✅ Faqat to'g'rilarini saqlash ({n} ta)", "imq:ok")])
    if data.get("imq_fix"):
        rows.append([B("↩️ Mavzu tanlovlarini qaytadan", "imq:fr")])
    rows.append([B("✏️ Tuzatib qayta yuboraman", "imq:clr")])
    rows.append([B("❌ Bekor", "imq:x")])
    await show(c, text, kb(rows))
    if len(errors) > 12 or len(res.warnings) > 6 or len(table) > 40:
        f = _report_file(res, rerrors)
        if len(table) > 1:
            f = BufferedInputFile(f.data + ("\n\nMAVZULAR BO'YICHA:\n" + "\n".join(
                f"  {i}. {n} — {k}" for i, (n, k) in enumerate(table, 1))).encode("utf-8"), filename=f.filename)
        await c.message.answer_document(f, caption="📄 To'liq hisobot: xatolar, ogohlantirishlar, mavzular.")


@router.callback_query(ImportQ.collect, F.data == "imq:done")
async def cb_done(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    data = await state.get_data()
    if not (data.get("imq_buf") or "").strip():
        await c.answer("Hali hech narsa yuborilmadi.", show_alert=True)
        return
    await c.answer()
    await _check(c, state)


@router.callback_query(ImportQ.collect, F.data.startswith("imq:fs:"))
async def cb_force_subject(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    async with SessionLocal() as s:
        sub = await s.get(Subject, int(c.data.split(":")[2]))
    if sub is None:
        await c.answer("Fan topilmadi.", show_alert=True)
        return
    await state.update_data(imq_subj=sub.name, imq_fix={})
    await c.answer()
    await _check(c, state)


@router.callback_query(ImportQ.collect, F.data.startswith("imq:fx:"))
async def cb_fix(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    _, _, i, val = c.data.split(":", 3)
    data = await state.get_data()
    keys = data.get("imq_unres") or []
    if not i.isdigit() or int(i) >= len(keys):
        await c.answer("Eskirgan tugma. «✅ Tayyor» ni qayta bosing.", show_alert=True)
        return
    if val not in ("new", "inbox") and not val.isdigit():
        await c.answer()
        return
    fix = dict(data.get("imq_fix") or {})
    fix[keys[int(i)]] = val if val in ("new", "inbox") else int(val)
    await state.update_data(imq_fix=fix)
    await c.answer("✅")
    await _check(c, state)


@router.callback_query(ImportQ.collect, F.data.startswith("imq:fl:"))
async def cb_fix_list(c: CallbackQuery, state: FSMContext):
    """Hal qilinmagan sarlavha uchun fandagi barcha mavzular ro'yxati."""
    if not await gate(c):
        return
    data = await state.get_data()
    keys = data.get("imq_unres") or []
    i = int(c.data.split(":")[2])
    if i >= len(keys):
        await c.answer("Eskirgan tugma.", show_alert=True)
        return
    from ..services.darsliklar import norm

    sname = keys[i].split("|", 1)[0]
    async with SessionLocal() as s:
        subj = next((x for x in (await s.scalars(select(Subject))).all() if norm(x.name) == sname), None)
        topics = (await s.scalars(select(Topic).where(Topic.subject_id == (subj.id if subj else 0)))).all() if subj else []
    topics = sorted(topics, key=tkey)
    rows = [[B("📖 " + t.name[:50], f"imq:fx:{i}:{t.id}")] for t in topics[:90]]
    rows.append([B("⬅️ Orqaga", "imq:done")])
    await show(c, f"📚 <b>{esc(subj.name if subj else '?')}</b>\n\nMavzuni tanlang:", kb(rows))
    await c.answer()


@router.callback_query(ImportQ.collect, F.data == "imq:fr")
async def cb_fix_reset(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    await state.update_data(imq_fix={})
    await c.answer("Tanlovlar tozalandi")
    await _check(c, state)


@router.callback_query(ImportQ.collect, F.data == "imq:ok")
async def cb_save(c: CallbackQuery, state: FSMContext):
    if not await gate(c):
        return
    data = await state.get_data()
    if data.get("imq_busy"):
        await c.answer("⏳ Saqlanmoqda, kuting…", show_alert=True)
        return
    # bir marta bosilsa kifoya: ikkinchi bosish saqlashni takrorlamasin
    await state.update_data(imq_busy=True)
    await c.answer("⏳ Saqlash boshlandi")
    try:
        res, _n, rerrors, _t = await _analyse(c.from_user.id, data)
    except Exception:
        log.exception("savol yuklash: tekshirish")
        await state.update_data(imq_busy=False)
        await c.message.answer("❌ Faylni tekshirishda xato. Qaytadan urinib ko'ring.")
        return
    if not res.total or rerrors or res.unresolved:
        await state.update_data(imq_busy=False)
        await _check(c, state)
        return
    await show(c, f"⏳ <b>Saqlanmoqda…</b> 0 / {res.total}\n\nBot ishlashda davom etadi, tugagach shu xabar yangilanadi.", None)
    task = asyncio.create_task(_bg_save(c.message, c.from_user.id, state, data, res))
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)


async def _bg_save(msg: Message, uid: int, state: FSMContext, data: dict, res):
    topic = data.get("imq_topic")
    last = [0.0]

    async def progress(done, total):
        now = time.monotonic()
        if done < total and now - last[0] < 3:
            return
        last[0] = now
        bar = "▓" * int(10 * done / total) + "░" * (10 - int(10 * done / total))
        try:
            await msg.edit_text(f"⏳ <b>Saqlanmoqda…</b> {done} / {total}\n{bar}")
        except TelegramBadRequest:
            pass

    try:
        async with SessionLocal() as s:
            out = await save_parsed(s, topic, res, uid, await may_create(uid),
                                    overrides=data.get("imq_fix") or {}, ask=not topic, progress=progress)
    except Exception:
        log.exception("savol yuklash")
        await state.update_data(imq_busy=False)
        await msg.edit_text("❌ Saqlashda xato. Hech narsa yo'qolmadi: «✅ Tayyor» ni qayta bosing.",
                            reply_markup=collect_kb(True))
        return
    if out["errors"] and not out.get("partial"):
        await state.update_data(imq_busy=False)
        await msg.edit_text("❌ Saqlanmadi: " + esc(out["errors"][0][:300]), reply_markup=collect_kb(True))
        return
    if out.get("partial"):
        # matn saqlanib qoladi: qayta bosilsa kirganlari takror qo'shilmaydi, qolgani qo'shiladi
        await state.update_data(imq_busy=False)
    else:
        await state.update_data(imq_buf="", imq_busy=False, imq_fix={}, imq_subj=None, imq_unres=[])
        await state.set_state(None)
    msg_t = f"✅ <b>Saqlandi:</b> {out['closed']} yopiq, {out['open']} ochiq savol."
    if out.get("partial"):
        msg_t = (f"⚠️ Saqlash yarim yo'lda to'xtadi: {out['closed'] + out['open']} ta savol kirdi. "
                 "«✅ Tayyor» → «✅ Saqlash» ni qayta bosing — kirganlari takror qo'shilmaydi, qolgani qo'shiladi.")
    if out["dup"]:
        msg_t += f"\n♻️ Takror bo'lgani uchun o'tkazib yuborildi: {out['dup']} ta."
    if res.errors:
        msg_t += f"\n❗ Xatoli {len(res.errors)} ta savol saqlanmadi (ro'yxati hisobot faylida)."
    if out.get("tr"):
        msg_t += f"\n🌐 Tarjimalar saqlandi: {out['tr']} ta."
    if out.get("pending"):
        msg_t += (f"\n🔎 {out['pending']} ta savol <b>saralashga</b> tushdi: o'quvchilar ularni "
                  "admin ✅ bosgandan keyin ko'radi (veb-ilova → Admin panel → Saralash).")
    if out.get("inbox"):
        msg_t += f"\n📥 Mavzusi aniqlanmagan {out['inbox']} ta savol «Taqsimlanmagan savollar» mavzusiga tushdi (Saralashda ko'rinadi)."
    if out["new_topics"]:
        msg_t += "\n🆕 Yangi mavzu: " + esc("; ".join(sorted(set(out["new_topics"]))))
    rows = []
    if out["batch"] and (out["closed"] or out["open"]):
        rows.append([B(f"↩️ Shu yuklashni bekor qilish (#{out['batch']})", f"imq:undo:{out['batch']}")])
        rows.append([B("📜 Barcha yuklashlarim", "imq:hl")])
    if topic:
        rows.append([B("➕ Shu mavzuga yana yuklash", "imq:again")])
    if out.get("partial"):
        rows.insert(0, [B("✅ Tayyor — qayta tekshirish", "imq:done")])
    rows.append([B("📥 Boshqa yuklash", "imq:home"), B("🎓 Milliy sertifikat", "exm:t")])
    try:
        await msg.edit_text(msg_t, reply_markup=kb(rows))
    except TelegramBadRequest:
        await msg.answer(msg_t, reply_markup=kb(rows))
    if res.errors:
        try:
            await msg.answer_document(_report_file(res), caption="📄 Saqlanmagan savollar ro'yxati.")
        except Exception:
            log.exception("hisobot fayli")


def _batch_line(b):
    c, o = _batch_counts(b)
    when = b.created_at.strftime("%d.%m %H:%M") if b.created_at else "?"
    return f"{'↩️' if b.undone else '✅'} #{b.id} · {when} · {c}+{o}"


async def _show_history(c: CallbackQuery):
    uid = c.from_user.id
    async with SessionLocal() as s:
        items = await history(s, uid, is_full_admin(uid))
    if not items:
        await show(c, "📜 Hali birorta yuklash yo'q.", kb([[B("⬅️ Orqaga", "imq:home")]]))
        return
    rows = [[B(_batch_line(b), f"imq:h:{b.id}")] for b in items]
    rows.append([B("⬅️ Orqaga", "imq:home")])
    await show(
        c,
        "📜 <b>Yuklashlarim</b>\n\nOxirgi yuklashlar (✅ faol, ↩️ bekor qilingan; "
        "raqamlar: yopiq+ochiq savollar). Birini bosing.",
        kb(rows),
    )


@router.callback_query(F.data == "imq:hl")
async def cb_history(c: CallbackQuery):
    if not await gate(c):
        return
    await _show_history(c)
    await c.answer()


async def _show_batch(c: CallbackQuery, bid: int):
    uid = c.from_user.id
    async with SessionLocal() as s:
        b = await s.get(ImportBatch, bid)
    if b is None or not (b.user_tg_id == uid or is_full_admin(uid)):
        await c.answer("Yuklash topilmadi.", show_alert=True)
        return
    n_c, n_o = _batch_counts(b)
    state_txt = "↩️ Bekor qilingan" if b.undone else "✅ Faol (savollar bazada ishlayapti)"
    rows = [[B("♻️ Qayta tiklash", f"imq:redo:{bid}")] if b.undone else [B("↩️ Bekor qilish", f"imq:undo:{bid}")]]
    rows.append([B("⬅️ Yuklashlar ro'yxati", "imq:hl")])
    await show(
        c,
        f"📦 <b>Yuklash #{bid}</b>\n{b.created_at:%d.%m.%Y %H:%M}\n"
        f"Yopiq: {n_c} ta, ochiq: {n_o} ta\nHolati: {state_txt}",
        kb(rows),
    )


@router.callback_query(F.data.startswith("imq:h:"))
async def cb_batch(c: CallbackQuery):
    if not await gate(c):
        return
    await _show_batch(c, int(c.data.split(":")[2]))
    await c.answer()


@router.callback_query(F.data.startswith("imq:undo:"))
async def cb_undo(c: CallbackQuery):
    if not await gate(c):
        return
    bid = int(c.data.split(":")[2])
    async with SessionLocal() as s:
        ok, msg = await undo_batch(s, bid, c.from_user.id, is_full_admin(c.from_user.id))
    if not ok:
        await c.answer(msg, show_alert=True)
        return
    await _show_batch(c, bid)
    await c.answer("↩️ " + msg, show_alert=True)


@router.callback_query(F.data.startswith("imq:redo:"))
async def cb_redo(c: CallbackQuery):
    if not await gate(c):
        return
    bid = int(c.data.split(":")[2])
    async with SessionLocal() as s:
        ok, msg = await redo_batch(s, bid, c.from_user.id, is_full_admin(c.from_user.id))
    if not ok:
        await c.answer(msg, show_alert=True)
        return
    await _show_batch(c, bid)
    await c.answer("♻️ " + msg, show_alert=True)
