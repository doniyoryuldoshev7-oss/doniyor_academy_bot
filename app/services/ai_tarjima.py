"""Tekin AI (Google Gemini) bilan savol tarjimasi TAKLIFI: uz → ru / en.

Joylashuvi: app/services/ai_tarjima.py

Faqat tekin Gemini (kalit Railway Variables'da: GEMINI_API_KEY, model GEMINI_MODEL, standart
gemini-flash-latest). Pullik AI ishlatilmaydi. Natija `question_translations.holat = "ai"` bo'lib
saqlanadi va admin «🔎 Saralash → 🌐 Tarjimalar» da ✅ bosmaguncha o'quvchiga chiqmaydi.
"""
from __future__ import annotations

import json
import logging
import os

log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
NAMES = {"ru": "rus", "en": "ingliz"}


class TarjimaError(Exception):
    pass


def key() -> str:
    return (os.getenv("GEMINI_API_KEY") or "").strip()


def enabled() -> bool:
    return bool(key())


def _prompt(lang: str, q: dict) -> str:
    src = {"savol": q["text"], "A": q["a"], "B": q["b"], "C": q["c"], "D": q["d"], "izoh": q.get("explanation") or ""}
    return (
        f"Quyidagi o'zbekcha tarix test savolini {NAMES[lang]} tiliga tarjima qil.\n"
        "Qoidalar: mazmun, qiyinlik va tarixiy faktlar aynan saqlansin; hech narsa qo'shma va tashlab ketma; "
        "variantlar tartibi va soni o'zgarmasin (A, B, C, D); to'g'ri javobni ochib berma; ism, joy va atamalarni "
        "o'sha tildagi qabul qilingan yozilishida ber; izoh bo'sh bo'lsa bo'sh qoldir.\n"
        'Faqat JSON qaytar: {"text": "...", "a": "...", "b": "...", "c": "...", "d": "...", "explanation": "..."}\n\n'
        + json.dumps(src, ensure_ascii=False)
    )


async def translate(lang: str, q: dict) -> dict:
    """q: text, a, b, c, d, explanation (manbasiz). → {"text","a","b","c","d","explanation"}."""
    import aiohttp

    if lang not in NAMES:
        raise TarjimaError("Til noto'g'ri.")
    if not key():
        raise TarjimaError("Tekin AI kaliti (GEMINI_API_KEY) Academy'ning Railway sozlamalarida yo'q.")
    model = (os.getenv("GEMINI_MODEL") or "gemini-flash-latest").strip()
    body = {
        "contents": [{"role": "user", "parts": [{"text": _prompt(lang, q)}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2000, "responseMimeType": "application/json"},
    }
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as http:
            async with http.post(URL.format(model=model), json=body, headers={"x-goog-api-key": key()}) as r:
                data = await r.json(content_type=None)
                if r.status == 429:
                    raise TarjimaError("Tekin AI limiti tugadi, birozdan keyin qayta urinib ko'ring.")
                if r.status >= 400:
                    log.warning("Gemini %s: %s", r.status, str(data)[:300])
                    raise TarjimaError(f"Tekin AI javob bermadi ({r.status}).")
    except TarjimaError:
        raise
    except Exception as exc:  # noqa: BLE001
        log.warning("Gemini so'rovi: %s", exc)
        raise TarjimaError("Tekin AI bilan bog'lanib bo'lmadi.") from exc
    try:
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        out = json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())
    except Exception as exc:  # noqa: BLE001
        raise TarjimaError("Tekin AI javobini o'qib bo'lmadi, qayta urinib ko'ring.") from exc
    res = {k: " ".join(str(out.get(k) or "").split()) for k in ("text", "a", "b", "c", "d", "explanation")}
    if not res["text"] or not all(res[k] for k in "abcd"):
        raise TarjimaError("Tekin AI to'liq tarjima bermadi, qayta urinib ko'ring.")
    return res
