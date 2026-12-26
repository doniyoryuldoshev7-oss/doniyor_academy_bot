"""«📖 Faktlar»: savol tuzishdan oldin darslik faktlarini ko'rib chiqish.

Joylashuvi: app/services/faktlar.py

Fakt to'plami — ZIP: `fakt.json` (faktlar, darslik betidagi o'rni, imtihonda uchragan savollar) va `betlar/<n>.webp`
(darslik beti rasmi). Kod ombori ochiq bo'lgani uchun darslik betlari va imtihon savollari kodga qo'shilmaydi: to'plam
saralash sahifasidan yuklanadi, bet rasmlari server diskida (question_images/darslik), qolgani bazada turadi.

Savol tuzishga faqat TASDIQLANGAN fakt o'tadi: «qolsin» yoki matni tuzatilgan. Matni tuzatilmay faqat izoh yozilgan
«tuzatilsin» faktni avval Claude tuzatadi (yangi to'plam yuklanganda u yana baholanadi).

Fakt o'zgarsa yoki olib tashlansa, undan tuzilgan jonli savollar saralashga qaytadi (review = "check").
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

from ..models import Fakt, FaktMavzu, FaktSavol, OpenQuestion, Question

BET_DIR = Path("app/question_images/darslik")
KITOB_RE = re.compile(r"^[a-z0-9-]{2,30}$")
MAX_ZIP = 60 * 1024 * 1024
MAX_OCHIQ = 200 * 1024 * 1024  # ochilgandagi umumiy hajm
MAX_BET = 3 * 1024 * 1024
MATN_MAX = 2000

# Savol faylida: «Fakt: 7-ozb/1/5, 12» — savol shu faktlardan tuzilgan
FAKT_RE = re.compile(r"^fakt(?:lar)?\s*:\s*([a-z0-9-]{2,30})\s*/\s*(\d{1,3})\s*/\s*([a-z0-9]+(?:\s*,\s*[a-z0-9]+)*)\s*$", re.I)


def fakt_ref(line: str):
    """«Fakt: 7-ozb/1/5, 12» → [("7-ozb", 1, "5"), ("7-ozb", 1, "12")] | None"""
    m = FAKT_RE.match((line or "").strip())
    if not m:
        return None
    return [(m.group(1).lower(), int(m.group(2)), k.strip().lower()) for k in m.group(3).split(",")]


def toza(v, limit: int = MATN_MAX) -> str:
    return " ".join((v if isinstance(v, str) else "").split())[:limit]


def amaldagi(f: Fakt) -> str:
    """Savol tuziladigan matn; fakt tasdiqlanmagan bo'lsa — bo'sh."""
    if f.baho == "q" or (f.baho == "t" and f.tuzatma):
        return f.tuzatma or f.matn
    return ""


def bet_yoli(kitob: str, bet: int) -> Path | None:
    if not KITOB_RE.match(kitob or ""):
        return None
    p = BET_DIR / kitob / f"{int(bet)}.webp"
    return p if p.is_file() else None


# ---------------------------------------------------------------- to'plamni o'qish
def toplam_oqish(data: bytes) -> tuple[dict, dict[int, bytes]]:
    """ZIP → (fakt.json, {bet: webp}). Xato bo'lsa ValueError (o'zbekcha matn bilan)."""
    from PIL import Image

    if len(data) > MAX_ZIP:
        raise ValueError("Fayl juda katta (60 MB dan oshmasin).")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if sum(i.file_size for i in z.infolist()) > MAX_OCHIQ:
            raise ValueError("Fayl juda katta.")
        d = json.loads(z.read("fakt.json").decode("utf-8"))
        kitob = d["kitob"]
        if d.get("tur") != "faktlar" or not KITOB_RE.match(kitob["key"]) or not toza(kitob["nom"]):
            raise KeyError("kitob")
        for m in d["mavzular"]:
            int(m["mavzu"]), m["nom"]
            kodlar = [str(f["kod"]) for f in m["faktlar"]]
            if len(set(kodlar)) != len(kodlar) or not all(re.fullmatch(r"\d{1,5}", k) for k in kodlar):
                raise KeyError("kod")
            for f in m["faktlar"]:
                if not toza(f["matn"]):
                    raise KeyError("matn")
                float(f["tartib"])
        betlar = {}
        for i in z.infolist():
            m = re.fullmatch(r"betlar/(\d{1,4})\.webp", i.filename)
            if not m or i.file_size > MAX_BET:
                continue
            raw = z.read(i)
            with Image.open(io.BytesIO(raw)) as im:
                if im.format != "WEBP":
                    raise KeyError("rasm")
                im.verify()
            betlar[int(m.group(1))] = raw
    except ValueError as exc:
        if type(exc) is ValueError:
            raise
        raise ValueError("Fayl buzilgan yoki faktlar to'plami emas.") from exc
    except (zipfile.BadZipFile, KeyError, TypeError, AttributeError, OSError, SyntaxError, RuntimeError, NotImplementedError) as exc:
        raise ValueError("Bu fayl faktlar to'plami emas. Claude bergan ZIP faylni o'zgartirmasdan yuklang.") from exc
    return d, betlar


def fakt_bor(data: bytes) -> bool:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return "fakt.json" in z.namelist()


async def toplam_saqlash(s, d: dict, betlar: dict[int, bytes]) -> dict:
    """Bazaga yozadi. Qo'yilgan baholar saqlanadi. Faqat «tuzatilsin» deb izoh yozilgan (matni tuzatilmagan) faktning
    yangi matni kelsa, u yana ko'rilmagan bo'ladi. → {yangi, yangilandi, qayta, mavzular}"""
    kitob = d["kitob"]["key"]
    n = {"yangi": 0, "yangilandi": 0, "qayta": 0, "mavzular": len(d["mavzular"])}
    for m in d["mavzular"]:
        mv = await s.scalar(select(FaktMavzu).where(FaktMavzu.kitob == kitob, FaktMavzu.mavzu == int(m["mavzu"])))
        if mv is None:
            mv = FaktMavzu(kitob=kitob, mavzu=int(m["mavzu"]))
            s.add(mv)
        mv.kitob_nom, mv.nom = toza(d["kitob"]["nom"], 255), toza(m["nom"], 255)
        await s.flush()
        bor = {f.kod: f for f in (await s.scalars(select(Fakt).where(Fakt.mavzu_id == mv.id))).all()}
        for x in m["faktlar"]:
            matn, f = toza(x["matn"]), bor.get(str(x["kod"]))
            if f is None:
                f = Fakt(mavzu_id=mv.id, kod=str(x["kod"]), matn=matn, baho="")
                s.add(f)
                n["yangi"] += 1
            elif f.matn != matn and (not f.baho or (f.baho == "t" and not f.tuzatma)):
                n["qayta" if f.baho else "yangilandi"] += 1
                f.matn, f.baho, f.baho_at = matn, "", None
            f.tartib, f.bet = float(x["tartib"]), toza(x.get("bet"), 20)
            f.daraja = x.get("daraja") if x.get("daraja") in ("A", "Q", "S") else "A"
            f.darslik, f.eslatma = toza(x.get("darslik")), toza(x.get("eslatma"))
            f.joy = json.dumps(x.get("joy") or {})
            f.imtihon = json.dumps(x.get("imtihon") or [], ensure_ascii=False)
    papka = BET_DIR / kitob
    papka.mkdir(parents=True, exist_ok=True)
    for bet, raw in betlar.items():
        (papka / f"{bet}.webp").write_bytes(raw)
    await s.commit()
    return n


# ---------------------------------------------------------------- fakt ↔ savol
async def bogla(s, juftlar) -> int:
    """juftlar: [(tur, savol_id, [(kitob, mavzu, kod), …])]. Topilmagan faktlar tashlab ketiladi. → bog'langanlar soni."""
    n = 0
    for tur, sid, refs in juftlar:
        for kitob, mavzu, kod in dict.fromkeys(refs):
            fid = await s.scalar(select(Fakt.id).join(FaktMavzu, FaktMavzu.id == Fakt.mavzu_id)
                                 .where(FaktMavzu.kitob == kitob, FaktMavzu.mavzu == mavzu, Fakt.kod == kod))
            if fid and await s.get(FaktSavol, (fid, tur, sid)) is None:
                s.add(FaktSavol(fakt_id=fid, tur=tur, savol_id=sid, sabab=""))
                n += 1
    return n


def _jonli(tur: str):
    if tur == "o":
        return OpenQuestion, (OpenQuestion.review == "ok",)
    return Question, (Question.is_active.is_(True), Question.review == "ok")


async def savol_soni(s, fakt_idlar) -> dict[int, int]:
    """{fakt_id: undan tuzilgan jonli savollar soni}"""
    out: dict[int, int] = {}
    for tur in "qo":
        M, shart = _jonli(tur)
        for fid, k in (await s.execute(
                select(FaktSavol.fakt_id, func.count()).join(M, M.id == FaktSavol.savol_id)
                .where(FaktSavol.tur == tur, FaktSavol.fakt_id.in_(list(fakt_idlar) or [0]), *shart)
                .group_by(FaktSavol.fakt_id))).all():
            out[fid] = out.get(fid, 0) + int(k)
    return out


async def savollarni_qaytar(s, fakt_id: int, sabab: str) -> int:
    """Shu faktdan tuzilgan jonli savollar saralashga qaytadi (o'quvchilarga chiqmay turadi). → nechtasi."""
    n = 0
    for tur in "qo":
        M, shart = _jonli(tur)
        for link, q in (await s.execute(select(FaktSavol, M).join(M, M.id == FaktSavol.savol_id)
                                        .where(FaktSavol.tur == tur, FaktSavol.fakt_id == fakt_id, *shart))).all():
            q.review = "check"
            if tur == "q":
                q.is_active = False
            link.sabab = sabab
            n += 1
    return n


async def sabablar(s, tur: str, idlar) -> dict[int, str]:
    rows = (await s.execute(select(FaktSavol.savol_id, FaktSavol.sabab).where(
        FaktSavol.tur == tur, FaktSavol.savol_id.in_(list(idlar) or [0]), FaktSavol.sabab != ""))).all()
    out: dict[int, list[str]] = {}
    for sid, sb in rows:
        out.setdefault(sid, []).append(sb)
    return {k: "\n".join(v) for k, v in out.items()}


async def sabab_ochir(s, tur: str, savol_id: int) -> None:
    from sqlalchemy import update

    await s.execute(update(FaktSavol).where(FaktSavol.tur == tur, FaktSavol.savol_id == savol_id).values(sabab=""))


async def bahola(s, f: Fakt, baho: str, matn: str, izoh: str) -> int:
    """Faktga baho qo'yadi. Amaldagi matn o'zgarsa, bog'langan savollar saralashga qaytadi. → qaytgan savollar soni.
    Matn tahrirlangan bo'lsa «qolsin» ham tuzatilgan (t) hisoblanadi."""
    eski = amaldagi(f)
    matn = toza(matn) or f.matn
    f.tuzatma = "" if matn == f.matn else matn
    f.izoh = toza(izoh)
    f.baho = "t" if baho == "q" and f.tuzatma else baho
    f.baho_at = datetime.utcnow() if f.baho else None
    yangi = amaldagi(f)
    if not eski or eski == yangi:
        return 0
    if yangi:
        sabab = f"Fakt tuzatildi. Oldin: «{eski}» Endi: «{yangi}»"
    else:
        sabab = f"Fakt endi tasdiqlanmagan: «{eski}»" + (f" ({f.izoh})" if f.izoh else "")
    return await savollarni_qaytar(s, f.id, sabab)


def eksport_matni(mv: FaktMavzu, faktlar) -> str:
    """Baholash natijasi — Claude savol tuzishi uchun oddiy matn."""
    out = [f"FAKTLAR: {mv.kitob_nom}. {mv.nom}", f"Kalit: {mv.kitob}/{mv.mavzu}", ""]
    guruh = [("TASDIQLANGAN (savol faqat shulardan)", lambda f: bool(amaldagi(f))),
             ("CLAUDE TUZATADI", lambda f: f.baho == "t" and not f.tuzatma),
             ("OLIB TASHLANGAN", lambda f: f.baho == "o"), ("KO'RILMAGAN", lambda f: not f.baho)]
    for nom, shart in guruh:
        qator = [f for f in faktlar if shart(f)]
        if not qator:
            continue
        out.append(f"== {nom}: {len(qator)} ta ==")
        for f in qator:
            belgi = " [o'zi qo'shgan]" if f.ozi else " [tuzatilgan]" if f.tuzatma else ""
            out.append(f"{f.kod}. ({f.bet}-bet){belgi} {f.tuzatma or f.matn}" + (f"\n   Izoh: {f.izoh}" if f.izoh else ""))
        out.append("")
    return "\n".join(out)
