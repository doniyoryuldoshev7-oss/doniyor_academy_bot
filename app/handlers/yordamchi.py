"""«🛠 Yordamchi»: faqat bosh admin (SUPERADMIN_IDS) uchun.

Joylashuvi: app/handlers/yordamchi.py

🎬 Video chiqarish: tayyor video → matn → YouTube / Instagram tanlash → tasdiq.
🧩 Kanalga viktorina: kanal → fan → mavzular (har biriga alohida son) → savollarni ko'rish → tasdiq.
🔗 Ulanishlar: YouTube, Instagram va kanallar.
Mantiq: app/services/yordamchi.py, app/services/ijtimoiy.py.
"""
from __future__ import annotations

import html
import json
import secrets

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message

from ..admin_roles import is_superadmin
from ..services import ijtimoiy, yordamchi as y
from ..services.kv import kv_get, kv_set

router = Router()


class Egasi(BaseFilter):
    async def __call__(self, event) -> bool:
        return bool(event.from_user and is_superadmin(event.from_user.id))


router.message.filter(Egasi(), F.chat.type == "private")
router.callback_query.filter(Egasi())


class Yor(StatesGroup):
    video = State()
    matn = State()
    kanal = State()


def _b(text, data=None, url=None):
    return InlineKeyboardButton(text=text, callback_data=data, url=url)


def _kb(*rows):
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows])


async def _show(event, text: str, kb: InlineKeyboardMarkup) -> None:
    if isinstance(event, Message):
        await event.answer(text, reply_markup=kb, disable_web_page_preview=True)
        return
    try:
        await event.message.edit_text(text, reply_markup=kb, disable_web_page_preview=True)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            await event.message.answer(text, reply_markup=kb, disable_web_page_preview=True)
    await event.answer()


# ---------------------------------------------------------------
#  Bosh ekran
# ---------------------------------------------------------------
@router.message(Command("yordamchi"))
@router.callback_query(F.data == "yor:home")
async def home(event, state: FSMContext):
    await state.clear()
    await _show(event, "🛠 <b>Yordamchi</b>\n\nBu bo'lim faqat sizga ko'rinadi.", _kb(
        [_b("🎬 Video chiqarish", "yor:v")], [_b("🧩 Kanalga viktorina", "yor:q")],
        [_b("🔗 Ulanishlar", "yor:u")], [_b("⬅️ Admin panel", "admin")]))


# ---------------------------------------------------------------
#  Ulanishlar
# ---------------------------------------------------------------
@router.callback_query(F.data == "yor:u")
async def ulanishlar(event, state: FSMContext):
    await state.clear()
    acc = await ijtimoiy.accounts()
    lines, rows = ["🔗 <b>Ulanishlar</b>", ""], []
    for p, name in ijtimoiy.NAMES.items():
        if p in acc:
            lines.append(f"✅ {name}: {html.escape(acc[p])}")
            rows.append([_b(f"❌ {name}'ni uzish", f"yor:off:{p}")])
        elif ijtimoiy.configured(p):
            lines.append(f"▫️ {name}: ulanmagan")
            rows.append([_b(f"🔑 {name}'ni ulash", url=ijtimoiy.login_url(p, event.from_user.id))])
        else:
            lines.append(f"▫️ {name}: hali sozlanmagan")
    chs = await y.kanallar()
    lines.append("")
    for c in chs:
        lines.append(f"📢 {html.escape(c.title)}")
        rows.append([_b(f"❌ «{c.title[:30]}» ni olib tashlash", f"yor:choff:{c.chat_id}")])
    if not chs:
        lines.append("📢 Kanal: qo'shilmagan")
    lines += ["", "Ulash tugmalari 10 daqiqa ishlaydi."]
    rows += [[_b("➕ Kanal qo'shish", "yor:chadd")], [_b("🔄 Yangilash", "yor:u")], [_b("⬅️ Orqaga", "yor:home")]]
    await _show(event, "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.regexp(r"^yor:off:(youtube|instagram)$"))
async def uzish(c: CallbackQuery):
    p = c.data.split(":")[2]
    await _show(c, f"{ijtimoiy.NAMES[p]} uzilsinmi? Keyin yana ulash mumkin.",
                _kb([_b("Ha, uzilsin", f"yor:offok:{p}")], [_b("⬅️ Orqaga", "yor:u")]))


@router.callback_query(F.data.regexp(r"^yor:offok:(youtube|instagram)$"))
async def uzish_ok(c: CallbackQuery, state: FSMContext):
    await ijtimoiy.disconnect(c.data.split(":")[2])
    await ulanishlar(c, state)


@router.callback_query(F.data == "yor:chadd")
async def kanal_qoshish(c: CallbackQuery, state: FSMContext, bot):
    await state.set_state(Yor.kanal)
    me = await bot.me()
    await _show(c, "📢 <b>Kanal qo'shish</b>\n\nPastdagi tugmani bosib, kanalingizni tanlang. Bot kanalga admin bo'ladi va "
                   "o'zi ro'yxatga tushadi.\n\nBot allaqachon admin bo'lsa, kanal nomini yozing (masalan: @kanal) yoki "
                   "kanaldan bitta postni shu yerga uzating.",
                _kb([_b("➕ Kanalni tanlash", url=f"https://t.me/{me.username}?startchannel&admin=post_messages")],
                    [_b("⬅️ Orqaga", "yor:u")]))


@router.message(Yor.kanal, ~F.text.startswith("/"))
async def kanal_nomi(m: Message, state: FSMContext, bot):
    chat = getattr(m.forward_origin, "chat", None) or m.forward_from_chat
    ref = chat.id if chat else (m.text or "").strip().replace("https://t.me/", "@").replace("t.me/", "@")
    orqaga = _kb([_b("⬅️ Orqaga", "yor:u")])
    if not chat and not ref.startswith("@"):
        await m.answer("Kanal nomini @ bilan yozing yoki kanaldan bitta postni uzating.", reply_markup=orqaga)
        return
    try:
        info = await bot.get_chat(ref)
        me = await bot.get_chat_member(info.id, bot.id)
    except TelegramAPIError:
        await m.answer("Kanal topilmadi yoki bot u yerda admin emas. Botni kanalga admin qilib, qayta yozing.", reply_markup=orqaga)
        return
    if info.type != "channel" or not _yoza_oladi(me):
        await m.answer("Bot bu kanalda admin emas yoki xabar yozish huquqi yo'q.", reply_markup=orqaga)
        return
    await state.clear()
    await y.kanal_qosh(info.id, info.title or "Kanal")
    await m.answer(f"✅ Kanal qo'shildi: {html.escape(info.title or '')}",
                   reply_markup=_kb([_b("🧩 Kanalga viktorina", "yor:q")], [_b("⬅️ Orqaga", "yor:u")]))


def _yoza_oladi(member) -> bool:
    return member.status == "creator" or (member.status == "administrator" and bool(getattr(member, "can_post_messages", False)))


@router.my_chat_member(F.chat.type == "channel")
async def kanal_azolik(e: ChatMemberUpdated, bot):
    """Egasi botni kanalga admin qilsa — o'zi qo'shiladi; huquq olinsa — ro'yxatdan chiqadi."""
    if _yoza_oladi(e.new_chat_member):
        if e.from_user and is_superadmin(e.from_user.id):
            await y.kanal_qosh(e.chat.id, e.chat.title or "Kanal")
            await bot.send_message(e.from_user.id, f"✅ Kanal qo'shildi: {html.escape(e.chat.title or '')}",
                                   reply_markup=_kb([_b("🧩 Kanalga viktorina", "yor:q")], [_b("🛠 Yordamchi", "yor:home")]))
    else:
        await y.kanal_olib_tashla(e.chat.id)


@router.callback_query(F.data.regexp(r"^yor:choff:-?\d+$"))
async def kanal_uzish(c: CallbackQuery, state: FSMContext):
    await y.kanal_olib_tashla(int(c.data.split(":")[2]))
    await ulanishlar(c, state)


# ---------------------------------------------------------------
#  🎬 Video chiqarish
# ---------------------------------------------------------------
def _vkey(uid: int) -> str:
    return f"yordamchi_video:{uid}"


async def _video(uid: int, key: str | None = None) -> dict | None:
    v = json.loads(await kv_get(_vkey(uid)) or "null")
    return v if v and (key is None or v["key"] == key) else None


@router.callback_query(F.data == "yor:v")
async def video_boshla(c: CallbackQuery, state: FSMContext):
    if not await ijtimoiy.accounts():
        await _show(c, "🎬 <b>Video chiqarish</b>\n\nAvval YouTube yoki Instagram'ni ulang.",
                    _kb([_b("🔗 Ulanishlar", "yor:u")], [_b("⬅️ Orqaga", "yor:home")]))
        return
    await state.set_state(Yor.video)
    await _show(c, "🎬 <b>Video chiqarish</b>\n\nTayyor videoni shu yerga yuboring.\n\nVideo matnini (nomi, tavsifi, "
                   "#heshteglar) video tagiga yozsangiz ham bo'ladi. Birinchi qator YouTube'da video nomi bo'ladi.",
                _kb([_b("⬅️ Orqaga", "yor:home")]))


@router.message(Yor.video, F.video | F.document.mime_type.startswith("video/"))
async def video_keldi(m: Message, state: FSMContext):
    f = m.video or m.document
    size = f.file_size or 0
    orqaga = _kb([_b("⬅️ Orqaga", "yor:home")])
    if not size or size > y.VIDEO_LIMIT:
        await m.answer("Video 1 GB dan katta. Kichikroq qilib yuboring.", reply_markup=orqaga)
        return
    if size > y.BOT_API_LIMIT and not y.katta_mumkin():
        await m.answer("Hozircha 20 MB gacha video chiqadi: katta videolar uchun sozlama hali qo'yilmagan.", reply_markup=orqaga)
        return
    v = {"key": secrets.token_hex(4), "file_id": f.file_id, "msg_id": m.message_id, "size": size,
         "duration": getattr(f, "duration", None), "mime": f.mime_type or "video/mp4", "text": (m.caption or "").strip()}
    mumkin = y.video_mumkin(v, await ijtimoiy.accounts())
    v["to"] = [p for p, why in mumkin.items() if not why]
    await kv_set(_vkey(m.from_user.id), json.dumps(v, ensure_ascii=False))
    if v["text"]:
        await state.clear()
        await _video_karta(m, v)
        return
    await state.set_state(Yor.matn)
    await m.answer("✍️ Video matnini yozing.\n\nBirinchi qator — nomi, keyingi qatorlar — tavsifi va #heshteglar.", reply_markup=orqaga)


@router.message(Yor.video, ~F.text.startswith("/"))
async def video_emas(m: Message):
    await m.answer("Bu video emas. Tayyor videoni yuboring.", reply_markup=_kb([_b("⬅️ Orqaga", "yor:home")]))


@router.message(Yor.matn, F.text, ~F.text.startswith("/"))
async def video_matn(m: Message, state: FSMContext):
    v = await _video(m.from_user.id)
    await state.clear()
    if v is None:
        await m.answer("Video topilmadi, qaytadan yuboring.", reply_markup=_kb([_b("🎬 Video chiqarish", "yor:v")]))
        return
    v["text"] = m.text.strip()
    v["key"] = secrets.token_hex(4)  # eski kartadagi tugma eski matnni chiqarib yubormasin
    await kv_set(_vkey(m.from_user.id), json.dumps(v, ensure_ascii=False))
    await _video_karta(m, v)


async def _video_karta(event, v: dict) -> None:
    acc = await ijtimoiy.accounts()
    mumkin = y.video_mumkin(v, acc)
    v["to"] = [p for p in v["to"] if not mumkin[p]]
    nom, tavsif = ijtimoiy.yt_matn(v["text"])
    lines = ["🎬 <b>Tekshiring</b>", "", f"<b>Nomi:</b> {html.escape(nom)}"]
    if tavsif:
        lines.append(f"<b>Tavsifi:</b> {html.escape(tavsif[:600])}{'…' if len(tavsif) > 600 else ''}")
    lines += [f"<b>Hajmi:</b> {v['size'] / y.MB:.0f} MB", ""]
    rows = []
    for p, name in ijtimoiy.NAMES.items():
        if mumkin[p]:
            lines.append(f"▫️ {name}: {mumkin[p]}")
        else:
            rows.append([_b(f"{'✅' if p in v['to'] else '⬜️'} {name} ({acc[p][:30]})", f"yor:vt:{v['key']}:{p}")])
    if v["to"]:
        lines.append("Qayerga chiqsin? Belgilab, pastdagi tugmani bosing. Video hammaga ochiq chiqadi.")
        rows.append([_b("🚀 Chiqarish: " + " + ".join(ijtimoiy.NAMES[p] for p in v["to"]), f"yor:vgo:{v['key']}")])
    rows += [[_b("✏️ Matnni o'zgartirish", f"yor:ve:{v['key']}")], [_b("❌ Bekor qilish", "yor:home")]]
    await _show(event, "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows))


async def _eski(c: CallbackQuery) -> None:
    await c.answer("Bu tugma eskirgan. Videoni qaytadan yuboring.", show_alert=True)


@router.callback_query(F.data.startswith("yor:vt:"))
async def video_belgi(c: CallbackQuery):
    _, _, key, p = c.data.split(":")
    v = await _video(c.from_user.id, key)
    if v is None or p not in ijtimoiy.NAMES:
        return await _eski(c)
    v["to"] = [x for x in ijtimoiy.NAMES if (x in v["to"]) != (x == p)]
    await kv_set(_vkey(c.from_user.id), json.dumps(v, ensure_ascii=False))
    await _video_karta(c, v)


@router.callback_query(F.data.startswith("yor:ve:"))
async def video_tahrir(c: CallbackQuery, state: FSMContext):
    if await _video(c.from_user.id, c.data.split(":")[2]) is None:
        return await _eski(c)
    await state.set_state(Yor.matn)
    await _show(c, "✍️ Yangi matnni to'liq yozing.\n\nBirinchi qator — nomi, keyingi qatorlar — tavsifi va #heshteglar.",
                _kb([_b("❌ Bekor qilish", "yor:home")]))


@router.callback_query(F.data.startswith("yor:vgo:"))
async def video_tasdiq(c: CallbackQuery, state: FSMContext, bot):
    uid = c.from_user.id
    v = await _video(uid, c.data.split(":")[2])
    if v is None:
        return await _eski(c)
    if y.band("video"):
        await c.answer("Oldingi video hali chiqarilmoqda. Tugagach qayta bosing.", show_alert=True)
        return
    mumkin = y.video_mumkin(v, await ijtimoiy.accounts())
    to = [p for p in v["to"] if not mumkin[p]]
    if not to:
        await _video_karta(c, v)
        return
    await state.clear()
    await kv_set(_vkey(uid), "")  # ikki marta bosilsa, ikkinchi marta chiqmaydi

    async def qayta(qolgan):
        # Oradan yangi video yuborilgan bo'lsa, unga tegilmaydi
        if await _video(uid) is not None:
            return None
        yangi = {**v, "key": secrets.token_hex(4), "to": qolgan}
        await kv_set(_vkey(uid), json.dumps(yangi, ensure_ascii=False))
        nomlar = " + ".join(ijtimoiy.NAMES[p] for p in qolgan)
        return _kb([_b(f"🔁 Qayta chiqarish: {nomlar}", f"yor:vgo:{yangi['key']}")], [_b("🛠 Yordamchi", "yor:home")])

    if not y.video_chiqar(bot, uid, v, to, qayta):
        await kv_set(_vkey(uid), json.dumps(v, ensure_ascii=False))
        await c.answer("Oldingi video hali chiqarilmoqda.", show_alert=True)
        return
    await c.message.edit_reply_markup(reply_markup=None)
    await c.answer("Boshlandi")


# ---------------------------------------------------------------
#  🧩 Kanalga viktorina
# ---------------------------------------------------------------
PAGE = 12


@router.callback_query(F.data == "yor:q")
async def vik_kanal(c: CallbackQuery, state: FSMContext):
    await state.clear()
    chs = await y.kanallar()
    if not chs:
        await _show(c, "🧩 <b>Kanalga viktorina</b>\n\nAvval kanalingizni qo'shing.",
                    _kb([_b("➕ Kanal qo'shish", "yor:chadd")], [_b("⬅️ Orqaga", "yor:home")]))
    elif len(chs) == 1:
        await _fanlar(c, chs[0].chat_id, "yor:home")
    else:
        await _show(c, "🧩 <b>Kanalga viktorina</b>\n\nQaysi kanalga?",
                    _kb(*[[_b(f"📢 {x.title}", f"yor:qc:{x.chat_id}")] for x in chs], [_b("⬅️ Orqaga", "yor:home")]))


@router.callback_query(F.data.regexp(r"^yor:qc:-?\d+$"))
async def vik_fan(c: CallbackQuery):
    await _fanlar(c, int(c.data.split(":")[2]), "yor:q")


async def _fanlar(c: CallbackQuery, ch: int, back: str) -> None:
    fs = await y.fanlar(ch)
    text = "🧩 <b>Kanalga viktorina</b>\n\nFanni tanlang. Yonida kanalga hali chiqmagan savollar soni." if fs \
        else "Kanalga mos yangi savol qolmagan."
    if back == "yor:q" and len(await y.kanallar()) < 2:
        back = "yor:home"
    await _show(c, text, _kb(*[[_b(f"📚 {f['name']} · {f['count']}", f"yor:qs:{ch}:{f['id']}:0")] for f in fs],
                             [_b("⬅️ Orqaga", back)]))


async def _savat(state: FSMContext, ch: int) -> dict[int, int]:
    """Shu kanal uchun tanlangan mavzular: mavzu -> savollar soni (tanlangan tartibda)."""
    v = (await state.get_data()).get("yor_savat") or {}
    return {int(k): n for k, n in v["mavzu"]} if v.get("ch") == ch else {}


async def _savat_yoz(state: FSMContext, ch: int, savat: dict[int, int]) -> None:
    await state.update_data(yor_savat={"ch": ch, "mavzu": [[k, n] for k, n in savat.items()]})


async def _mavzular(c: CallbackQuery, state: FSMContext, ch: int, sid: int, page: int) -> None:
    ms = await y.mavzular(ch, sid)
    savat = await _savat(state, ch)
    pages = max(1, -(-len(ms) // PAGE))
    page = min(page, pages - 1)
    rows = [[_b(f"▶️ Davom etish · {len(savat)} mavzu, {sum(savat.values())} savol", f"yor:qk:{ch}")],
            [_b("🗑 Tanlovni tozalash", f"yor:qx:{ch}:{sid}:{page}")]] if savat else []
    if ms and not savat:
        rows.append([_b(f"🔀 Aralash (butun fan) · {sum(m['count'] for m in ms)}", f"yor:qt:{ch}:{sid}:0")])
    for m in ms[page * PAGE:(page + 1) * PAGE]:
        n = savat.get(m["id"])
        text = f"✅ {n} ta · {m['name'][:50]}" if n else f"📖 {m['name'][:50]} · {m['count']}"
        rows.append([_b(text, f"yor:qt:{ch}:{sid}:{m['id']}")])
    if pages > 1:
        nav = [_b("◀️", f"yor:qs:{ch}:{sid}:{page - 1}")] if page else []
        nav.append(_b(f"{page + 1}/{pages}", f"yor:qs:{ch}:{sid}:{page}"))
        nav += [_b("▶️", f"yor:qs:{ch}:{sid}:{page + 1}")] if page < pages - 1 else []
        rows.append(nav)
    rows.append([_b("⬅️ Fanlar", f"yor:qc:{ch}")])
    text = "Mavzuni tanlang. Bir nechta mavzu tanlasa ham bo'ladi: har biriga savol sonini alohida belgilaysiz." if ms \
        else "Bu fanda yangi savol qolmagan."
    await _show(c, text, InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.regexp(r"^yor:qs:-?\d+:\d+:\d+$"))
async def vik_mavzu(c: CallbackQuery, state: FSMContext):
    await _mavzular(c, state, *map(int, c.data.split(":")[2:]))


@router.callback_query(F.data.regexp(r"^yor:qx:-?\d+:\d+:\d+$"))
async def vik_tozala(c: CallbackQuery, state: FSMContext):
    ch, sid, page = map(int, c.data.split(":")[2:])
    await _savat_yoz(state, ch, {})
    await _mavzular(c, state, ch, sid, page)


@router.callback_query(F.data.regexp(r"^yor:qt:-?\d+:\d+:\d+$"))
async def vik_son(c: CallbackQuery, state: FSMContext):
    ch, sid, tid = map(int, c.data.split(":")[2:])
    ms = await y.mavzular(ch, sid)
    savat = await _savat(state, ch)
    page = next((i // PAGE for i, m in enumerate(ms) if m["id"] == tid), 0)
    bor = sum(m["count"] for m in ms if tid in (0, m["id"]))
    joy = min(bor, y.JAMI - sum(n for t, n in savat.items() if t != tid)) if tid else min(bor, y.SONLAR[-1])
    royxat = y.MAVZU_SONLAR if tid else y.SONLAR
    sonlar = [n for n in royxat if n < joy] + ([joy] if 0 < joy <= royxat[-1] else [royxat[-1]] if joy > 0 else [])
    btns = [_b(f"{n} ta", f"yor:qn:{ch}:{sid}:{tid}:{n}") for n in sonlar]
    rows = [btns[i:i + 4] for i in range(0, len(btns), 4)]
    if tid in savat:
        rows.append([_b("❌ Bu mavzuni olib tashlash", f"yor:qn:{ch}:{sid}:{tid}:0")])
    rows.append([_b("⬅️ Orqaga", f"yor:qs:{ch}:{sid}:{page}")])
    nom = next((html.escape(m["name"]) for m in ms if m["id"] == tid), "Aralash (butun fan)")
    text = f"<b>{nom}</b>\n\nNechta savol chiqsin?" if joy > 0 else "Yangi savol qolmagan." if not bor \
        else f"Bitta viktorinada ko'pi bilan {y.JAMI} ta savol bo'ladi. Joy qolmadi."
    await _show(c, text, InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.regexp(r"^yor:qn:-?\d+:\d+:\d+:\d+$"))
async def vik_son_tanlandi(c: CallbackQuery, state: FSMContext):
    ch, sid, tid, n = map(int, c.data.split(":")[2:])
    if not tid:  # aralash: darhol ko'rish
        await _korish(c, ch, [(0, n)], sid, c.data, f"yor:qt:{ch}:{sid}:0")
        return
    savat = await _savat(state, ch)
    n = min(n, y.JAMI - sum(k for t, k in savat.items() if t != tid))
    if n > 0:
        savat[tid] = n
    else:
        savat.pop(tid, None)
    await _savat_yoz(state, ch, savat)
    page = next((i // PAGE for i, m in enumerate(await y.mavzular(ch, sid)) if m["id"] == tid), 0)
    await _mavzular(c, state, ch, sid, page)


@router.callback_query(F.data.regexp(r"^yor:qk:-?\d+$"))
async def vik_savat(c: CallbackQuery, state: FSMContext):
    ch = int(c.data.split(":")[2])
    savat = await _savat(state, ch)
    if not savat:
        await c.answer("Avval mavzu tanlang.", show_alert=True)
        return
    await _korish(c, ch, list(savat.items()), 0, c.data, f"yor:qc:{ch}")


async def _korish(c: CallbackQuery, ch: int, tanlov: list, sid: int, yana: str, orqaga: str) -> None:
    d = await y.qoralama(c.from_user.id, ch, tanlov, sid)
    if d is None:
        await c.answer("Savol qolmagan yoki kanal o'chirilgan.", show_alert=True)
        return
    rows = [[_b("✅ Kanalga chiqarish", f"yor:qgo:{d['key']}")], [_b("🔀 Boshqa savollar", yana)]]
    if not sid:
        rows.append([_b("➕ Yana mavzu qo'shish", orqaga)])
    rows.append([_b("⬅️ Orqaga", orqaga)] if sid else [_b("❌ Bekor qilish", "yor:home")])
    await _show(c, f"🧩 <b>Tekshiring</b> · 📢 {html.escape(d['channel'])}\n\n{y.mavzular_matni(d, True)}\n\n"
                   f"{len(d['ids'])} ta savol kanalga chiqsinmi?", InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("yor:qgo:"))
async def vik_tasdiq(c: CallbackQuery, state: FSMContext, bot):
    if y.band("viktorina"):
        await c.answer("Oldingi viktorina hali chiqmoqda. Tugagach qayta bosing.", show_alert=True)
        return
    d = y.qoralama_ol(c.data.split(":")[2], c.from_user.id)
    if d is None:
        await c.answer("Bu ro'yxat eskirgan. Mavzuni qaytadan tanlang.", show_alert=True)
        return
    y.viktorina_chiqar(bot, c.from_user.id, d)
    await state.update_data(yor_savat=None)
    await _show(c, f"⏳ {len(d['ids'])} ta savol chiqmoqda, taxminan {len(d['ids']) * (y.POLL_DELAY + 1) // 60 + 1} daqiqa. "
                   "Tugagach xabar beraman.", _kb([_b("🛠 Yordamchi", "yor:home")]))
