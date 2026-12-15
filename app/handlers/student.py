from ..numfmt import pct_1
import html
import re
import asyncio
import os
import random
from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func
from ..config import settings
from ..admin_roles import can_add_questions, is_teacher
from ..db import SessionLocal
from ..models import User, Subject, Topic, Question, TestAttempt, AnswerLog
from ..services.smart_review_service import register_wrong_answer
from ..keyboards import main_menu, back_menu
from ..states import QuizState
from ..tartib import skey, tkey

router = Router()


async def _tq(q, tg):
    """Savolni foydalanuvchi tiliga moslaydi (xato bo'lsa, asl savol)."""
    try:
        from ..qlang import tq

        return await tq(q, tg)
    except Exception:
        return q


async def _tq_map(m, tg):
    try:
        from ..qlang import tq_map

        return await tq_map(m, tg)
    except Exception:
        return m



def natural_topic_key(topic):
    parts = re.split(r"(\d+)", topic.name.casefold())
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part)
        for part in parts
    )

async def _no_user(c) -> bool:
    """Bazada yo'q foydalanuvchi (ro'yxatdan o'tmagan yoki o'chirilgan) tugma bossa, xato o'rniga tushuntiradi."""
    await c.answer("Siz hali ro'yxatdan o'tmagansiz yoki ma'lumotingiz topilmadi. /start bosing.", show_alert=True)
    return True


async def edit_or_answer(message, *args, **kwargs):
    if message.photo:
        await message.delete()
        return await message.answer(*args, **kwargs)
    return await message.edit_text(*args, **kwargs)



def opt(q, l): 
    return {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}.get((l or "").strip().upper()) or "—"

def answer_kb(tid, qid): 
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="A", callback_data=f"answer:{tid}:{qid}:A"), InlineKeyboardButton(text="B", callback_data=f"answer:{tid}:{qid}:B")],
        [InlineKeyboardButton(text="C", callback_data=f"answer:{tid}:{qid}:C"), InlineKeyboardButton(text="D", callback_data=f"answer:{tid}:{qid}:D")],
        [InlineKeyboardButton(text="⛔ Testni tugatish", callback_data="quiz:finish")]
    ])

async def render(call, state, message=None):
    target_message = message or call.message
    print(">>> RENDER ENTERED", flush=True)

    d = await state.get_data()
    print(f">>> RENDER INDEX: {d.get("index")}", flush=True)
    print(f">>> RENDER QIDS: {d.get("qids")}", flush=True)

    async with SessionLocal() as s:
        q = await s.get(Question, d["qids"][d["index"]])
        topic = await s.get(Topic, d["topic_id"])

    q = await _tq(q, getattr(getattr(call, "from_user", None), "id", None))
    n = d["index"] + 1
    total = len(d["qids"])
    progress = int(n / total * 100)

    print(f">>> RENDER QUESTION ID: {q.id}", flush=True)
    print(f">>> RENDER IMAGE PATH: {q.image_path!r}", flush=True)
    print(f">>> RENDER MODE: {q.question_mode!r}", flush=True)

    text = (
        f"{chr(0x1F4DA)} <b>{topic.name}</b>\n\n"
        f"{chr(0x2501) * 12}\n"
        f"{chr(0x2753)} <b>Savol: {n}/{total}</b>\n"
        f"{chr(0x1F4CA)} <b>Progress: {progress}%</b>\n"
        f"{chr(0x2501) * 12}\n\n"
        f"{q.text or ''}\n\n"
        f"<b>A)</b> {q.option_a}\n"
        f"<b>B)</b> {q.option_b}\n"
        f"<b>C)</b> {q.option_c}\n"
        f"<b>D)</b> {q.option_d}"
    )

    if q.image_path:
        image_file = FSInputFile(q.image_path)
        print(f">>> IMAGE SEND: {q.image_path}", flush=True)

        try:
            await target_message.delete()
            print(">>> OLD MESSAGE DELETED", flush=True)

            sent = await target_message.answer_photo(
                photo=image_file,
                caption=text,
                reply_markup=answer_kb(topic.id, q.id)
            )

            print(f">>> PHOTO SENT: {sent.photo[-1].file_id}", flush=True)

        except Exception as e:
            print(f">>> PHOTO SEND ERROR: {type(e).__name__}: {e}", flush=True)
            raise
    else:
        await edit_or_answer(
            target_message,
            text,
            reply_markup=answer_kb(topic.id, q.id)
        )

@router.callback_query(F.data == 'home')
async def home(c, state): 
    from .milliy_yigish import clear_keep
    await clear_keep(state)
    await edit_or_answer(c.message, '🎓 <b>Doniyor Academy</b>\n\nBosh menyu:', reply_markup=main_menu(await can_add_questions(c.from_user.id), is_teacher=await is_teacher(c.from_user.id)))
    await c.answer()


@router.callback_query(F.data == "smart_review")
async def smart_review_dashboard(c, state):
    import os
    from datetime import datetime, timezone
    from sqlalchemy import func
    from ..models import Question, SmartReview
    from ..services.smart_review_queue import reviewable_condition

    await state.clear()

    if os.getenv("SMART_REVIEW_ENABLED", "0") != "1":
        await edit_or_answer(
            c.message,
            "\U0001F9E0 <b>Smart Takrorlash</b>\n\n"
            "Funksiya hozircha sinov rejimida.",
            reply_markup=back_menu(),
        )
        await c.answer()
        return

    now = datetime.now(timezone.utc)

    async with SessionLocal() as s:
        user = await s.scalar(
            select(User).where(
                User.telegram_id == c.from_user.id
            )
        )

        if user is None:
            await c.answer(
                "Foydalanuvchi topilmadi.",
                show_alert=True,
            )
            return

        due = await s.scalar(
            select(func.count(SmartReview.id))
            .join(Question, Question.id == SmartReview.question_id)
            .where(
                SmartReview.user_id == user.id,
                SmartReview.status == "active",
                SmartReview.next_review_at <= now,
                reviewable_condition(),
            )
        )

        upcoming = await s.scalar(
            select(func.count(SmartReview.id))
            .join(Question, Question.id == SmartReview.question_id)
            .where(
                SmartReview.user_id == user.id,
                SmartReview.status == "active",
                SmartReview.next_review_at > now,
                reviewable_condition(),
            )
        )

        mastered = await s.scalar(
            select(func.count(SmartReview.id)).where(
                SmartReview.user_id == user.id,
                SmartReview.status == "mastered",
            )
        )

    message = (
        "\U0001F9E0 <b>SMART TAKRORLASH</b>\n\n"
        f"\U0001F4C5 Bugun takrorlanadigan: <b>{due} ta</b>\n"
        f"\U0001F552 Keyinroq: <b>{upcoming} ta</b>\n"
        f"\u2705 Mustahkamlangan: <b>{mastered} ta</b>\n\n"
        "Takrorlashni boshlash uchun quyidagi tugmani bosing."
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="\u25B6\uFE0F Takrorlashni boshlash",
                    callback_data="sr:start",
                )
            ],
            [
                InlineKeyboardButton(
                    text="\U0001F3E0 Bosh menyu",
                    callback_data="home",
                )
            ],
        ]
    )

    await edit_or_answer(
        c.message,
        message,
        reply_markup=keyboard,
    )
    await c.answer()


async def _lim_block(c, tid) -> bool:
    """Fan limiti yo'q bo'lsa «Limit sotib olish» ekranini ko'rsatadi va True qaytaradi."""
    from ..services.limit import can_take_topic, topic_subject
    if await can_take_topic(c.from_user.id, tid):
        return False
    sid = await topic_subject(tid)
    if sid is None:
        await c.answer("Mavzu topilmadi.", show_alert=True)
        return True
    from .limit import buy_view
    text, kb = await buy_view(c.from_user.id, sid)
    await edit_or_answer(c.message, text, reply_markup=kb)
    await c.answer("Bu fan uchun limit kerak.", show_alert=True)
    return True
def _back(key):
    from .menyu import back_kb
    return back_kb(key)


@router.callback_query(F.data == 'subjects')
async def subjects(c, state):
    await state.clear()
    async with SessionLocal() as s: 
        xs = (await s.scalars(select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.name))).all()
    xs = sorted(xs, key=skey)   # sinf bo'yicha: 5, 6 … 11; bir sinfda O'zbekiston tarixi, keyin Jahon tarixi
    from ..services.limit import subject_state as _lim_state, fmt_local as _lim_fmt
    try:
        lim = await _lim_state(c.from_user.id)
    except Exception:
        lim = {"on": False, "free": True, "until": {}}

    def _lbl(x):
        if lim["free"]:
            return f'📚 {x.name}'
        until = lim["until"].get(x.id)
        return f'✅ {x.name} · {_lim_fmt(until)[:5]} gacha' if until else f'🔒 {x.name}'

    kb = [[InlineKeyboardButton(text=_lbl(x), callback_data=f'sub:{x.id}')] for x in xs]
    kb.append([InlineKeyboardButton(text='⬅️ Orqaga', callback_data='mn:test')])
    kb.append([InlineKeyboardButton(text='🏠 Bosh menyu', callback_data='home')])
    head = '📚 <b>Fanlar</b>\n\nFanni tanlang:'
    if lim["on"] and not lim["free"]:
        head += '\n\n🔒 — limit kerak, ✅ — ochiq (qachongacha). Limitni fanni bosib sotib olasiz.'
    await edit_or_answer(c.message, head, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await c.answer()

@router.callback_query(F.data.startswith('sub:'))
async def topics(c, state):
    await state.clear()
    sid = int(c.data.split(':')[1])
    from ..services.limit import can_open_subject as _lim_ok
    if not await _lim_ok(c.from_user.id, sid):
        from .limit import buy_view
        text, kb = await buy_view(c.from_user.id, sid)
        await edit_or_answer(c.message, text, reply_markup=kb)
        await c.answer()
        return
    async with SessionLocal() as s: 
        sub = await s.get(Subject, sid)
        xs = (await s.scalars(select(Topic).where(Topic.subject_id == sid).order_by(Topic.name))).all()
    if sub is None or not getattr(sub, "is_active", True):
        # eski xabardagi o'chirilgan fan tugmasi: yangilangan fanlar ro'yxati ko'rsatiladi
        return await subjects(c, state)
    xs = sorted(xs, key=tkey)
    kb = [[InlineKeyboardButton(text=f'📖 {x.name}', callback_data=f'topic:{x.id}')] for x in xs]
    kb.append([InlineKeyboardButton(text='⬅️ Orqaga', callback_data='subjects')])
    kb.append([InlineKeyboardButton(text='🏠 Bosh menyu', callback_data='home')])
    await edit_or_answer(c.message, f'📚 <b>{html.escape(sub.name)}</b>\n\nMavzuni tanlang:', reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await c.answer()

@router.callback_query(F.data.startswith('topic:'))
async def choose(c, state):
    await state.clear()

    tid = int(c.data.split(':')[1])
    if await _lim_block(c, tid):
        return

    async with SessionLocal() as s:
        topic = await s.get(Topic, tid)
        count = int(
            await s.scalar(
                select(func.count(Question.id)).where(
                    Question.is_active.is_(True),
                    Question.topic_id == tid,
                )
            )
            or 0
        )

    if topic is None:
        await c.answer("Bu mavzu endi yo'q.", show_alert=True)
        return

    if not count:
        await c.answer(
            'Bu mavzuda hozircha test yo\u2018q.',
            show_alert=True,
        )
        return

    from ..services import izoh_rejim

    izoh = await izoh_rejim.get(c.from_user.id)

    kb = [
        [
            InlineKeyboardButton(
                text=f"\U0001F4DD Testni boshlash \u2014 {count} ta savol",
                callback_data=f"quizsize:{tid}:{count}",
            )
        ],
        [
            InlineKeyboardButton(
                text=("\U0001F4A1 Izoh: har savoldan keyin" if izoh == "each" else "\U0001F4A1 Izoh: test oxirida")
                + " (o\u2018zgartirish)",
                callback_data=f"izohm:{tid}",
            )
        ],
        [
            InlineKeyboardButton(
                text="\U0001F465 Guruh testi",
                callback_data=f"gquiz:choose:{tid}",
            )
        ],
        [
            InlineKeyboardButton(
                text="\u2B05\uFE0F Orqaga",
                callback_data=f"sub:{topic.subject_id}",
            )
        ],
    ]

    await edit_or_answer(
        c.message,
        f'\U0001F4D6 <b>{topic.name}</b>\n\n'
        f'Jami savollar: <b>{count}</b>\n\n'
        + ('\U0001F4A1 Izoh va manba har javobdan keyin ko\u2018rsatiladi.\n\n' if izoh == "each"
           else '\U0001F4A1 Izoh va manba test oxirida \u00abTest tafsilotlari\u00bbda ko\u2018rsatiladi.\n\n')
        + 'Test turini tanlang:',
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=kb
        ),
    )

    await c.answer()


@router.callback_query(F.data.startswith('izohm:'))
async def izoh_mode_toggle(c, state):
    """O'quvchi izoh rejimini o'zi tanlaydi: har savoldan keyin / test oxirida."""
    from ..services import izoh_rejim

    await izoh_rejim.set_mode(c.from_user.id, "end" if await izoh_rejim.get(c.from_user.id) == "each" else "each")
    await choose(c, state)  # ekran yangi rejim bilan qayta chiziladi


@router.callback_query(F.data.startswith('quizsize:'))
async def start(c, state):
    print(">>> QUIZSIZE CALLBACK RECEIVED:", c.data, flush=True)
    _, tid, size = c.data.split(':')
    tid = int(tid)
    size = int(size)
    if await _lim_block(c, tid):
        return
    async with SessionLocal() as s: 
        qs = list(
            (
                await s.scalars(
                    select(Question.id).where(
                        Question.is_active.is_(True),
                        Question.topic_id == tid,
                    )
                )
            ).all()
        )

    if not qs:
        await c.answer("Bu mavzuda hozircha test yo'q.", show_alert=True)
        return

    qs = random.sample(qs, max(1, min(size, len(qs))))

    await state.set_state(QuizState.active)
    from ..services import izoh_rejim

    await state.update_data(topic_id=tid, qids=list(qs), index=0, correct=0, answered=0, selected=[],
                            izoh=await izoh_rejim.get(c.from_user.id))
    await render(c, state)
    await c.answer('Test boshlandi! 🚀')

@router.callback_query(QuizState.active, F.data.startswith("answer:"))
async def answer(c, state):
    _, tid, qid, sel = c.data.split(":")
    qid = int(qid)
    d = await state.get_data()

    if qid != d["qids"][d["index"]]:
        await c.answer("Bu savol allaqachon javoblangan.", show_alert=True)
        return

    async with SessionLocal() as s:
        q = await s.get(Question, qid)

    if not q:
        await c.answer("❌ Savol topilmadi.", show_alert=True)
        return

    q = await _tq(q, c.from_user.id)
    ok = sel == q.correct_option

    # ==========================================
    # 🔄 XATONI QAYTA ISHLASH REJIMI
    # ==========================================
    if d.get("retry_mode"):
        if not ok:
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="A", callback_data=f"answer:{tid}:{qid}:A"), InlineKeyboardButton(text="B", callback_data=f"answer:{tid}:{qid}:B")],
                    [InlineKeyboardButton(text="C", callback_data=f"answer:{tid}:{qid}:C"), InlineKeyboardButton(text="D", callback_data=f"answer:{tid}:{qid}:D")],
                    [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="my_errors")]
                ]
            )

            retry_text = (
                f"❌ <b>Yana bir bor urinib ko‘ring!</b>\n\n"
                f"❓ <b>{q.text}</b>\n\n"
                f"<b>A)</b> {q.option_a}\n"
                f"<b>B)</b> {q.option_b}\n"
                f"<b>C)</b> {q.option_c}\n"
                f"<b>D)</b> {q.option_d}\n\n"
                f"💡 <i>To‘g‘ri javobni topmaguningizcha davom etamiz.</i>"
            )

            if q.image_path:
                try:
                    await c.message.delete()
                except Exception:
                    pass

                await c.message.answer_photo(
                    FSInputFile(q.image_path),
                    caption=retry_text,
                    reply_markup=keyboard
                )
            else:
                await edit_or_answer(
                    c.message,
                    retry_text,
                    reply_markup=keyboard
                )
            await c.answer("❌ Noto‘g‘ri. Yana urinib ko‘ring!")
            return

        async with SessionLocal() as s:
            u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
            if u is None:
                return await _no_user(c)
            old_errors = (
                await s.scalars(
                    select(AnswerLog)
                    .join(TestAttempt, AnswerLog.attempt_id == TestAttempt.id)
                    .where(
                        TestAttempt.user_id == u.id,
                        AnswerLog.question_id == qid,
                        AnswerLog.is_correct.is_(False)
                    )
                )
            ).all()

            for log in old_errors:
                # Javob tarixi o'chirilmaydi (statistika va hisobotlar
                # buzilmasligi uchun), faqat "o'zlashtirildi" deb belgilanadi
                log.resolved = True
            await s.commit()

        await state.clear()
        await edit_or_answer(c.message, 
            f"🎉 <b>BARAKALLA!</b>\n"
            f"━━━━━━━━━━━━━━\n\n"
            f"✅ Siz savolga to‘g‘ri javob berdingiz!\n\n"
            f"❓ <b>{q.text}</b>\n\n"
            f"✅ To‘g‘ri javob:\n"
            f"<b>{q.correct_option}) {opt(q, q.correct_option)}</b>\n\n"
            f"🏆 <b>Bu savol o‘zlashtirildi!</b>\n\n"
            f"Endi u <b>“Mening xatolarim”</b> bo‘limida chiqmaydi.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="❌ Mening xatolarim", callback_data="my_errors")],
                    [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")]
                ]
            )
        )
        await c.answer("✅ To‘g‘ri! Savol o‘zlashtirildi.")
        return

    # ==========================================
    # 📝 ODDIY TEST REJIMI
    # ==========================================
    correct = d["correct"] + int(ok)
    answered = d["answered"] + 1
    logs = d["selected"] + [{"qid": qid, "selected": sel, "correct": ok}]

    await state.update_data(correct=correct, answered=answered, selected=logs)

    if ok:
        result = "✅ <b>To‘g‘ri!</b>"
    else:
        result = (
            f"❌ <b>Xato.</b>\n"
            f"To‘g‘ri javob: <b>{q.correct_option}) {opt(q, q.correct_option)}</b>"
        )

    if q.explanation and d.get("izoh") != "end":
        result += f"\n\n💡 <b>Izoh:</b> {q.explanation}"

    if d["index"] + 1 >= len(d["qids"]):
        buttons = [[InlineKeyboardButton(text="🏆 Natijani ko‘rish", callback_data="quiz:finish")]]

        await edit_or_answer(
            c.message,
            f"{result}\n\n📊 Hozirgi natija: <b>{correct}/{answered}</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
        )
        await c.answer()
        return

    transition_message = await edit_or_answer(
        c.message,
        f"{result}\n\n📊 Hozirgi natija: <b>{correct}/{answered}</b>"
    )
    await c.answer()
    await asyncio.sleep(1.2)

    await state.update_data(index=d["index"] + 1)
    await render(
        c,
        state,
        message=transition_message,
    )
    return
@router.callback_query(QuizState.active, F.data == "quiz:next")
async def quiz_next(c, state):
    d = await state.get_data()

    if d.get("retry_mode"):
        await c.answer("Bu savolni avval to‘g‘ri javoblang.", show_alert=True)
        return

    next_index = d["index"] + 1

    if next_index >= len(d["qids"]):
        await c.answer("Test yakunlandi.", show_alert=True)
        return

    await state.update_data(index=next_index)

    await render(c, state)
    await c.answer()


@router.callback_query(QuizState.active, F.data == "quiz:finish")
async def quiz_finish(c, state):
    d = await state.get_data()

    if d.get("retry_mode"):
        await c.answer("Bu rejimda testni tugatib bo‘lmaydi.", show_alert=True)
        return

    qids = d.get("qids", [])
    selected = d.get("selected", [])
    total = len(qids)
    correct = d.get("correct", 0)
    topic_id = d.get("topic_id")

    async with SessionLocal() as s:
        u = await s.scalar(
            select(User).where(User.telegram_id == c.from_user.id)
        )

        if not u:
            await c.answer("Foydalanuvchi topilmadi.", show_alert=True)
            return

        attempt = TestAttempt(
            user_id=u.id,
            topic_id=topic_id,
            total=total,
            correct=correct,
            score=correct
        )

        s.add(attempt)
        await s.flush()

        for item in selected:
            log = AnswerLog(
                attempt_id=attempt.id,
                question_id=item["qid"],
                selected_option=item["selected"],
                is_correct=item["correct"]
            )
            s.add(log)

            # Smart Takrorlash: faqat xato javoblar
            # PostgreSQL jadvali tayyor bo'lmaguncha o'chirilgan
            if (
                os.getenv("SMART_REVIEW_ENABLED", "0") == "1"
                and item["correct"] is False
            ):
                await register_wrong_answer(
                    s,
                    user_id=u.id,
                    question_id=item["qid"],
                )

        u.total_tests += 1
        u.total_questions += total
        u.correct_answers += correct
        u.total_score += correct

        await s.commit()

    percentage = (correct / total * 100) if total else 0

    izoh_end = d.get("izoh") == "end"

    grade = (
        "🏆 A'lo" if percentage >= 90
        else "🥇 Yaxshi" if percentage >= 70
        else "📖 Qoniqarli" if percentage >= 50
        else "💪 Ko‘proq mashq kerak"
    )

    await state.clear()

    await edit_or_answer(c.message, 
        f"🏆 <b>TEST NATIJASI</b>\n"
        f"━━━━━━━━━━━━━━\n\n"
        f"🎯 Natija: <b>{correct}/{total}</b>\n"
        f"📈 Foiz: <b>{pct_1(correct, total):.1f}%</b>\n"
        f"⭐ Ball: <b>+{correct}</b>\n"
        f"🏅 Baho: <b>{grade}</b>\n"
        + ("\n💡 Izoh va manbalar: «📖 Test tafsilotlari va izohlar» tugmasida.\n" if izoh_end else ""),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(
                    text="📖 Test tafsilotlari va izohlar" if izoh_end else "📖 Test tafsilotlari",
                    callback_data=f"attempt:{attempt.id}"
                )],
                [InlineKeyboardButton(
                    text="❌ Mening xatolarim",
                    callback_data="my_errors"
                )],
                [InlineKeyboardButton(
                    text="🏠 Bosh menyu",
                    callback_data="home"
                )]
            ]
        )
    )

    await c.answer()
@router.callback_query(F.data == "my_errors")
async def my_errors(c, state):
    await errors_page(c, state)

@router.callback_query(F.data.startswith("errors_page:"))
async def errors_page(c, state):
    await state.clear()
    page = int(c.data.split(":")[1]) if ":" in c.data else 0
    per_page = 5

    async with SessionLocal() as s:
        u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if u is None:
            return await _no_user(c)
        logs = (
            await s.execute(
                select(
                    AnswerLog.question_id,
                    func.max(AnswerLog.id).label("last_id"),
                )
                .join(TestAttempt, AnswerLog.attempt_id == TestAttempt.id)
                .where(
                    TestAttempt.user_id == u.id,
                    AnswerLog.is_correct.is_(False),
                    AnswerLog.resolved.is_(False),
                )
                .group_by(AnswerLog.question_id)
                .order_by(func.max(AnswerLog.id).desc())
            )
        ).all()  # tezlik2: bazada guruhlangan

        latest = {}
        for log in logs:
            if log.question_id not in latest:
                latest[log.question_id] = log

        errors_list = list(latest.values())

    if not errors_list:
        await edit_or_answer(c.message, 
            "❌ <b>Mening xatolarim</b>\n\n🎉 Xatolar mavjud emas!",
            reply_markup=back_menu()
        )
        await c.answer()
        return

    total_pages = (len(errors_list) + per_page - 1) // per_page
    if page >= total_pages:
        page = total_pages - 1

    start_index = page * per_page
    page_items = errors_list[start_index:start_index + per_page]
    buttons = []

    async with SessionLocal() as s:
        _qmap = {
            _q.id: _q
            for _q in (
                await s.scalars(
                    select(Question).where(
                        Question.id.in_([_l.question_id for _l in page_items])
                    )
                )
            ).all()
        }  # tezlik2: savollar bitta so'rovda
        _qmap = await _tq_map(_qmap, c.from_user.id)

        for i, log in enumerate(page_items, start_index + 1):
            q = _qmap.get(log.question_id)
            if q:
                short_text = q.text[:45].replace("\n", " ")
                if len(q.text) > 45:
                    short_text += "..."
                buttons.append([InlineKeyboardButton(text=f"❌ {i}. {short_text}", callback_data=f"errorq:{q.id}")])

    navigation = []
    if page > 0:
        navigation.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"errors_page:{page - 1}"))
    if page < total_pages - 1:
        navigation.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"errors_page:{page + 1}"))

    if navigation:
        buttons.append(navigation)

    buttons.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")])

    await edit_or_answer(c.message, 
        f"❌ <b>Mening xatolarim</b>\n\n"
        f"Jami: <b>{len(errors_list)}</b> ta xato\n"
        f"Sahifa: <b>{page + 1}/{total_pages}</b>\n\n"
        f"Ko'rish uchun savolni tanlang:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await c.answer()
@router.callback_query(F.data.startswith("retry_error:"))
async def retry_error(c, state):
    await state.clear()

    qid = int(c.data.split(":")[1])

    async with SessionLocal() as s:
        q = await s.get(Question, qid)

        if not q:
            await c.answer("Savol topilmadi.", show_alert=True)
            return

        topic = await s.get(Topic, q.topic_id)

    q = await _tq(q, c.from_user.id)
    await state.set_state(QuizState.active)

    await state.update_data(
        topic_id=topic.id,
        qids=[qid],
        index=0,
        correct=0,
        answered=0,
        selected=[],
        retry_mode=True
    )

    retry_text = (
        f"{chr(0x1F504)} <b>XATO SAVOLNI QAYTA ISHLASH</b>\n\n"
        f"{chr(0x1F4DA)} <b>{topic.name}</b>\n\n"
        f"{chr(0x2753)} <b>{q.text or ''}</b>\n\n"
        f"<b>A)</b> {q.option_a}\n"
        f"<b>B)</b> {q.option_b}\n"
        f"<b>C)</b> {q.option_c}\n"
        f"<b>D)</b> {q.option_d}\n\n"
        f"{chr(0x1F4A1)} <i>To'g'ri javobni toping.</i>"
    )

    if q.image_path:
        try:
            await c.message.delete()
        except Exception:
            pass

        await c.message.answer_photo(
            FSInputFile(q.image_path),
            caption=retry_text,
            reply_markup=answer_kb(topic.id, q.id)
        )
    else:
        await edit_or_answer(
            c.message,
            retry_text,
            reply_markup=answer_kb(topic.id, q.id)
        )

    await c.answer(f"{chr(0x1F504)} Savol qayta yuklandi.")


@router.callback_query(F.data.startswith('errorq:'))
async def error_question(c, state):
    await state.clear()
    qid = int(c.data.split(":")[1])

    async with SessionLocal() as s:
        q = await s.get(Question, qid)

        if not q:
            await c.answer("Savol topilmadi.", show_alert=True)
            return

        topic = await s.get(Topic, q.topic_id)
        u = await s.scalar(
            select(User).where(User.telegram_id == c.from_user.id)
        )

        log = await s.scalar(
            select(AnswerLog)
            .join(TestAttempt, AnswerLog.attempt_id == TestAttempt.id)
            .where(
                TestAttempt.user_id == u.id,
                AnswerLog.question_id == qid
            )
            .order_by(AnswerLog.id.desc())
        )

    if not log:
        await c.answer("Javob tarixi topilmadi.", show_alert=True)
        return

    q = await _tq(q, c.from_user.id)
    selected_text = opt(q, log.selected_option)
    correct_text = opt(q, q.correct_option)

    text = (
        f"{chr(0x274C)} <b>XATO SAVOL</b>\n"
        f"{chr(0x2501) * 14}\n\n"
        f"{chr(0x1F4DA)} <b>{topic.name}</b>\n\n"
        f"{chr(0x2753)} <b>{q.text or ''}</b>\n\n"
        f"<b>A)</b> {q.option_a}\n"
        f"<b>B)</b> {q.option_b}\n"
        f"<b>C)</b> {q.option_c}\n"
        f"<b>D)</b> {q.option_d}\n\n"
        f"{chr(0x274C)} Sizning javobingiz:\n"
        f"<b>{log.selected_option}) {selected_text}</b>\n\n"
        f"{chr(0x2705)} To'g'ri javob:\n"
        f"<b>{q.correct_option}) {correct_text}</b>"
    )

    if q.explanation:
        text += f"\n\n{chr(0x1F4A1)} <b>Izoh:</b>\n{q.explanation}"

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 Qayta ishlash",
                    callback_data=f"retry_error:{q.id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Orqaga",
                    callback_data="my_errors"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Bosh menyu",
                    callback_data="home"
                )
            ]
        ]
    )

    if q.image_path:
        try:
            await c.message.delete()
        except Exception:
            pass

        await c.message.answer_photo(
            FSInputFile(q.image_path),
            caption=text,
            reply_markup=keyboard
        )
    else:
        await edit_or_answer(
            c.message,
            text,
            reply_markup=keyboard
        )

    await c.answer()


@router.callback_query(F.data == 'profile')
async def profile(c):
    async with SessionLocal() as s:
        u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if u is None:
            return await _no_user(c)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Testlar tarixi", callback_data="history")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="mn:prof")],
        [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")]
    ])

    await edit_or_answer(c.message, 
        f"👤 <b>Profil</b>\n\n"
        f"Ism: {html.escape(u.full_name or '')}\n"
        f"Username: @{u.username or '—'}\n"
        f"Testlar: {u.total_tests}\n"
        f"Savollar: {u.total_questions}\n"
        f"To‘g‘ri: {u.correct_answers}\n"
        f"Ball: {u.total_score}",
        reply_markup=kb
    )
    await c.answer()

@router.callback_query(F.data == 'history')
async def history(c):
    async with SessionLocal() as s:
        u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if u is None:
            return await _no_user(c)
        attempts = (
            await s.scalars(
                select(TestAttempt)
                .where(TestAttempt.user_id == u.id)
                .order_by(TestAttempt.created_at.desc())
                .limit(10)
            )
        ).all()

        if not attempts:
            await edit_or_answer(c.message, "📋 <b>Testlar tarixi</b>\n\nHozircha test ishlanmagan.", reply_markup=_back("profile"))
            await c.answer()
            return

        lines = ["📋 <b>TESTLAR TARIXI</b>\n"]
        buttons = []

        _tmap = {
            _t.id: _t
            for _t in (
                await s.scalars(
                    select(Topic).where(
                        Topic.id.in_({_a.topic_id for _a in attempts})
                    )
                )
            ).all()
        }  # tezlik2: mavzular bitta so'rovda

        for i, a in enumerate(attempts, 1):
            topic = _tmap.get(a.topic_id)
            pct = (a.correct / a.total * 100) if a.total else 0
            date = a.created_at.strftime("%d.%m.%Y %H:%M")

            _name = "📝 Imtihon" if getattr(a, "source", None) == "exam" else (topic.name if topic else 'Mavzu o‘chirilgan')
            lines.append(
                f"<b>{i}. {_name}</b>\n"
                f"   🎯 {a.correct}/{a.total} — {pct_1(a.correct, a.total):.1f}%\n"
                f"   ⭐ +{a.score} ball · {date}\n"
            )

            buttons.append([InlineKeyboardButton(text=f"📖 {i}-test natijasini ko‘rish", callback_data=f"attempt:{a.id}")])

        buttons.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="profile")])
        buttons.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")])

        await edit_or_answer(c.message, "\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await c.answer()

@router.callback_query(F.data.startswith('attempt:'))
async def attempt_detail(c):
    attempt_id = int(c.data.split(":")[1])

    async with SessionLocal() as s:
        u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if u is None:
            return await _no_user(c)
        attempt = await s.get(TestAttempt, attempt_id)

        if not attempt or attempt.user_id != u.id:
            await c.answer("Bu testni ko‘rishga ruxsat yo‘q.", show_alert=True)
            return

        topic = await s.get(Topic, attempt.topic_id)
        logs = (await s.scalars(select(AnswerLog).where(AnswerLog.attempt_id == attempt.id).order_by(AnswerLog.id))).all()

        questions = {}
        if logs:
            for question in await s.scalars(
                select(Question).where(
                    Question.id.in_({log.question_id for log in logs})
                )
            ):
                questions[question.id] = question

    questions = await _tq_map(questions, c.from_user.id)
    pct = (attempt.correct / attempt.total * 100) if attempt.total else 0
    answered = len(logs)
    unanswered = attempt.total - answered

    grade = (
        "🏆 A'lo" if pct >= 90
        else "🥇 Yaxshi" if pct >= 70
        else "📖 Qoniqarli" if pct >= 50
        else "💪 Ko‘proq mashq kerak"
    )

    lines = [
        "📖 <b>TEST NATIJASI</b>",
        "━━━━━━━━━━━━━━",
        "",
        f"📚 Mavzu: <b>{topic.name if topic else 'Mavzu o‘chirilgan'}</b>",
        "",
        f"🎯 Natija: <b>{attempt.correct}/{attempt.total}</b>",
        f"📈 Foiz: <b>{pct_1(attempt.correct, attempt.total):.1f}%</b>",
        f"❓ Javob berilmagan: <b>{unanswered}</b>",
        f"⭐ Ball: <b>+{attempt.score}</b>",
        f"🏅 Baho: <b>{grade}</b>",
        f"⏰ Sana: <b>{attempt.created_at.strftime('%d.%m.%Y %H:%M')}</b>",
        "",
        "📋 <b>JAVOBLAR:</b>",
        ""
    ]

    for i, log in enumerate(logs, 1):
        question = questions.get(log.question_id)
        if not question:
            continue

        correct_option = (question.correct_option or "").strip().upper()
        selected_option = (log.selected_option or "").strip().upper()

        selected_text = opt(question, selected_option)
        correct_text = opt(question, correct_option)

        if log.is_correct:
            lines.append(f"{i}. ✅ <b>To‘g‘ri</b>")
        else:
            lines.append(f"{i}. ❌ <b>Xato</b>")

        lines.append(f"   ❓ <b>{question.text}</b>")
        lines.append(f"   👤 Sizning javobingiz:")
        lines.append(f"   <b>{selected_option})</b> {selected_text}")

        if not log.is_correct:
            lines.append(f"   ✅ To‘g‘ri javob:")
            lines.append(f"   <b>{correct_option})</b> {correct_text}")

        if question.explanation:
            lines.append(f"   💡 <b>Izoh:</b> {question.explanation}")

        lines.append("")

    if unanswered > 0:
        lines.append(f"⚠️ <b>{unanswered} ta savolga javob berilmagan.</b>")

    await edit_or_answer(c.message, 
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="history")],
                [InlineKeyboardButton(text="👤 Profil", callback_data="profile")],
                [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")]
            ]
        )
    )
    await c.answer()

@router.callback_query(F.data == 'stats')
async def stats(c):
    async with SessionLocal() as s: 
        u = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if u is None:
            return await _no_user(c)
    pct = u.correct_answers / u.total_questions * 100 if u.total_questions else 0
    await edit_or_answer(c.message, f'📊 <b>Statistika</b>\n\n📝 Savollar: {u.total_questions}\n✅ To‘g‘ri: {u.correct_answers}\n❌ Xato: {u.total_questions-u.correct_answers}\n📈 Aniqlik: {pct_1(u.correct_answers, u.total_questions):.1f}%\n⭐ Ball: {u.total_score}', reply_markup=_back('prof'))
    await c.answer()

@router.callback_query(F.data == 'leaderboard')
async def leaderboard(c):
    # Reyting: o'quvchi faqat o'z ismi, o'rni va balini ko'radi; boshqalar yashirin. Admin to'liq ro'yxatni ko'radi.
    import html as _html
    async with SessionLocal() as s:
        me = await s.scalar(select(User).where(User.telegram_id == c.from_user.id))
        if c.from_user.id in settings.admins:
            us = (await s.scalars(select(User).order_by(User.total_score.desc()).limit(10))).all()
            total = ahead = 0
        else:
            us = None
            my_score = me.total_score if me else 0
            total = int(await s.scalar(select(func.count(User.id)).where(User.registration_status == 'approved')) or 0)
            ahead = int(await s.scalar(select(func.count(User.id)).where(
                User.registration_status == 'approved', User.total_score > my_score)) or 0)
    if us is not None:
        lines = ['🏆 <b>TOP 10 REYTING</b> (faqat admin ko‘radi)\n']
        medals = {1: '🥇', 2: '🥈', 3: '🥉'}
        for i, u in enumerate(us, 1):
            lines.append(f"{medals.get(i, str(i) + '.')} {_html.escape(u.full_name or '')} — <b>{u.total_score}</b> ball")
    else:
        name = _html.escape((me.full_name if me else '') or 'Siz')
        lines = [
            '🏆 <b>REYTING</b>\n',
            f'👤 {name}',
            f"🏅 O‘rningiz: <b>{ahead + 1}</b>" + (f' / {total}' if total else ''),
            f"⭐ Ballingiz: <b>{me.total_score if me else 0}</b>",
            '',
            '🔒 Boshqa o‘quvchilarning ismi va bali yashirin. Sizning ismingiz va balingiz ham boshqalarga ko‘rinmaydi.',
        ]
    await edit_or_answer(c.message, '\n'.join(lines), reply_markup=_back('prof'))
    await c.answer()

@router.callback_query(F.data == 'announcements')
async def announcements(c): 
    await edit_or_answer(c.message, "📢 <b>E'lonlar</b>\n\nHozircha yangi e'lonlar mavjud emas.", reply_markup=back_menu())
    await c.answer()


