"""O'quvchining o'zi tanlaydigan izoh rejimi (mavzu testlari uchun, bot va veb-ilova bir xil).

Joylashuvi: app/services/izoh_rejim.py

    each — har javobdan keyin to'g'ri javob bilan birga 💡 izoh va 📚 manba (standart)
    end  — javobdan keyin faqat to'g'ri/xato; izohlar test oxirida «Test tafsilotlari»da

Bazada: bot_kv, kalit «izoh_rejim:<telegram_id>».
"""
from __future__ import annotations

MODES = ("each", "end")


def _key(tg_id: int) -> str:
    return f"izoh_rejim:{int(tg_id)}"


async def get(tg_id: int) -> str:
    from .kv import kv_get

    try:
        v = await kv_get(_key(tg_id))
    except Exception:
        return "each"
    return v if v in MODES else "each"


async def set_mode(tg_id: int, mode: str) -> str:
    from .kv import kv_set

    mode = mode if mode in MODES else "each"
    await kv_set(_key(tg_id), mode)
    return mode
