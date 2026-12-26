"""«🧩 Tanlash»: tasdiqlangan har bir faktga interaktiv qolip va A–D test tanlash, keyin ularni Academy'ga joylash.

Joylashuvi: app/services/tanlov.py

To'plam — ZIP ichidagi `tanlov.json` (fakt to'plami bilan bitta faylda ham kelishi mumkin). Kod ombori ochiq bo'lgani
uchun savollar kodga qo'shilmaydi, «📖 Faktlar» sahifasidan yuklanadi:
  {"tur": "tanlov", "kitob": "7-ozb", "manba": "...", "mavzular": [{"mavzu": 1, "faktlar": [
     {"kod": "5", "matn": fakt matni, "z": eslatma, "q": [{"kalit", "s": nega, "savol": Karvon savoli, "birga": [kodlar]}],
      "t": [{"id": "BI", "s": savol, "v": [4 variant], "c": to'g'risi (0–3), "i": izoh, "p": bet, "f": [fakt kodlari]}]}],
     "bog": [murakkab testlar (bir nechta faktni bog'laydi), xuddi shu shaklda, "z": izoh], "tanlov": oldin qilingan tanlov (ixtiyoriy)}]}

Tanlov: {fakt kodi: {"qs": [qolip kaliti yoki "t:<tur>" — shu turda Claude tuzadi], "ts": [test id], "oz": o'z testi bormi, "m": o'z matni,
"x": fakt kerak emas, "ok": tugadi}, "bog": {"v": [0/1], "ok"}}.

Joylash istalgancha takrorlanadi: yangi tanlangani qo'shiladi, tanlovdan chiqqani testlardan olinadi, qolganiga tegilmaydi.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime

from sqlalchemy import select

from ..models import Fakt, FaktMavzu, FaktTanlov, KarvonSavol, Question, Subject, Topic
from . import faktlar as F
from . import karvon_savol as ks

TUR = {"BI": ("Bilish", "Faktning o'zini so'raydi."), "TE": ("Teskari", "Javobdan savolga qarab so'raydi."),
       "SA": ("Sabab va oqibat", "Nega bo'lgan va nimaga olib kelgan."), "QO": ("Qo'llash", "Bilganini yangi vaziyatda ishlatadi."),
       "HU": ("Hukmlar", "Gapning to'g'ri yoki xatosini topadi."), "IM": ("Imtihon uslubi", "Sertifikat savollariga o'xshaydi.")}
TID = re.compile(rf"(?:{'|'.join(TUR)})\d{{0,2}}")        # bitta turning keyingi variantlari: BI2, BI3 …
MAX_JSON = 5 * 1024 * 1024
MAX_MATN = 3000
# Egasi tanlagan interaktiv turlar (2026-12-26). Boshqa turlar rad etilgan: qo'shilmaydi.
QOLIP = {"year": "Yilni surib topish", "pick": "Matnda variant tanlash", "text": "Matnga so'z joylash", "open": "Javobni o'zi yozish",
         "match": "Moslashtirish", "seq": "Ketma-ketlik", "multi": "Hukmlar", "place": "Xaritaga joylash", "suhbat": "Suhbat sahnasi",
         "tosh": "Toshga o'yish", "guvohnoma": "Guvohnoma", "nom": "Xaritaga nom qo'yish"}


# ---------------------------------------------------------------- to'plam
def _test_xato(t: dict) -> bool:
    return not (isinstance(t.get("s"), str) and t["s"].strip() and isinstance(t.get("v"), list) and len(t["v"]) == 4
                and all(isinstance(x, str) and x.strip() for x in t["v"]) and len(set(t["v"])) == 4
                and type(t.get("c")) is int and 0 <= t["c"] < 4)


def paket_oqish(data: bytes) -> dict | None:
    """ZIP → tanlov.json; bunday fayl bo'lmasa None. Buzuq bo'lsa ValueError."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if "tanlov.json" not in z.namelist():
            return None
        if z.getinfo("tanlov.json").file_size > MAX_JSON:
            raise ValueError("Fayl juda katta.")
        d = json.loads(z.read("tanlov.json").decode("utf-8"))
        if d["tur"] != "tanlov" or not F.KITOB_RE.match(d["kitob"]):
            raise KeyError("tur")
        for m in d["mavzular"]:
            int(m["mavzu"])
            for f in m["faktlar"]:
                if not re.fullmatch(r"a?\d{1,5}", f["kod"]) or not f["t"] or any(_test_xato(t) or not TID.fullmatch(t["id"]) for t in f["t"]) \
                        or len({t["id"] for t in f["t"]}) != len(f["t"]):
                    raise KeyError(f"fakt {f.get('kod')}")
                for q in f["q"]:
                    x = ks.xato({**q["savol"], "id": 1, "mavzu": f"{d['kitob']}/{m['mavzu']}"}, ks.shahar_nomlari())
                    if x or q["savol"]["k"] not in QOLIP or not re.fullmatch(r"\w{1,40}", q["kalit"]):
                        raise KeyError(f"interaktiv {q['kalit']}: {x}")
            if any(_test_xato(t) for t in m.get("bog") or []):
                raise KeyError("bog")
    except zipfile.BadZipFile:
        return None          # xabarini faktlar.toplam_oqish beradi
    except (ValueError, KeyError, TypeError, AttributeError, OSError, RuntimeError, NotImplementedError) as exc:
        raise ValueError(f"Tanlash fayli buzilgan ({exc}). Claude bergan ZIP faylni o'zgartirmasdan yuklang.") from exc
    return d


async def paket_saqlash(s, d: dict) -> int:
    """→ mavzular soni. Avvalgi tanlov saqlanadi. Faktlari yuklanmagan mavzu bo'lsa ValueError."""
    for m in d["mavzular"]:
        mv = await s.scalar(select(FaktMavzu).where(FaktMavzu.kitob == d["kitob"], FaktMavzu.mavzu == int(m["mavzu"])))
        if mv is None:
            raise ValueError(f"{m['mavzu']}-mavzuning faktlari hali yuklanmagan. Avval fakt faylini yuklang.")
        r = await s.get(FaktTanlov, mv.id)
        if r is None:
            r = FaktTanlov(mavzu_id=mv.id, tanlov="{}", joylangan="{}")
            s.add(r)
        r.paket = json.dumps({"manba": F.toza(d.get("manba"), 255), "faktlar": m["faktlar"], "bog": m.get("bog") or []}, ensure_ascii=False)
        if r.tanlov in ("", "{}") and isinstance(m.get("tanlov"), dict):
            r.tanlov = json.dumps(m["tanlov"], ensure_ascii=False)
    await s.commit()
    return len(d["mavzular"])


# ---------------------------------------------------------------- tanlov
def _toza_w(f: dict, w) -> dict:
    """Bitta faktning tanlovi: to'plamda yo'q narsalar tashlanadi. Tanlanmagan bo'lsa — tavsiyalar belgilangan holat."""
    w = w if isinstance(w, dict) else {}
    qk, tk = [q["kalit"] for q in f["q"]], [t["id"] for t in f["t"]]
    qs = w.get("qs")
    qs = [x for x in (*qk, *(f"t:{k}" for k in QOLIP)) if x in qs] if isinstance(qs, list) else qk[:1]
    ts = w.get("ts")
    ts = [x for x in tk if x in ts] if isinstance(ts, list) else tk[:1]
    m = w["m"].strip()[:MAX_MATN] if isinstance(w.get("m"), str) else ""
    oz, x = bool(w.get("oz")), bool(w.get("x"))
    return {"qs": qs, "ts": ts, "oz": oz, "m": m, "x": x, "ok": bool(w.get("ok")) and (x or bool(ts) or (oz and bool(m)))}


async def yukla(s, mid: int, qulf: bool = False):
    """→ (FaktMavzu, FaktTanlov, paket, {kod: tanlov, "bog": …}, tasdiqlangan {kod: Fakt}) yoki None.
    Endi tasdiqlanmagan fakt to'plamdan chiqariladi."""
    mv = await s.get(FaktMavzu, mid)
    r = await s.get(FaktTanlov, mid, with_for_update=qulf) if mv else None
    if r is None:
        return None
    p, w = json.loads(r.paket), json.loads(r.tanlov or "{}")
    fakt = {f.kod: f for f in (await s.scalars(select(Fakt).where(Fakt.mavzu_id == mid).order_by(Fakt.tartib, Fakt.id))).all() if F.amaldagi(f)}
    bor = {f["kod"]: f for f in p["faktlar"]}
    p["faktlar"] = [bor[k] for k in fakt if k in bor]
    out = {f["kod"]: _toza_w(f, w.get(f["kod"])) for f in p["faktlar"]}
    b = w.get("bog") if isinstance(w.get("bog"), dict) else {}
    v = b.get("v")
    if not isinstance(v, list) or len(v) != len(p["bog"]):      # yangi qo'shilganlari belgilanmagan holda chiqadi
        v = [*(v if isinstance(v, list) else []), *[0] * len(p["bog"])][:len(p["bog"])]
        b = {}
    out["bog"] = {"v": [1 if x else 0 for x in v], "ok": bool(b.get("ok")) or not p["bog"]}
    return mv, r, p, out, fakt


async def tanla(s, mid: int, kod: str, w) -> bool:
    d = await yukla(s, mid, qulf=True)
    if d is None:
        return False
    _, r, p, out, _ = d
    if kod == "bog":
        v = w.get("v") if isinstance(w, dict) else None
        if not isinstance(v, list) or len(v) != len(p["bog"]):
            return False
        yangi = {"v": [1 if x else 0 for x in v], "ok": bool(w.get("ok"))}
    else:
        f = next((x for x in p["faktlar"] if x["kod"] == kod), None)
        if f is None or not isinstance(w, dict):
            return False
        yangi = _toza_w(f, w)
    r.tanlov = json.dumps({**json.loads(r.tanlov or "{}"), kod: yangi}, ensure_ascii=False)
    await s.commit()
    return True


async def qisqa(s) -> dict[int, dict]:
    """{mavzu_id: {jami, tanlandi, joylangan}} — mavzular ro'yxati uchun."""
    out = {}
    for mid in (await s.scalars(select(FaktTanlov.mavzu_id))).all():
        _, r, p, w, _ = await yukla(s, mid)
        out[mid] = {"jami": len(p["faktlar"]), "tanlandi": sum(1 for f in p["faktlar"] if w[f["kod"]]["ok"]),
                    "joylangan": r.joylangan_at is not None}
    return out


# ---------------------------------------------------------------- joylash
def _kalit(kod: str, tid: str, t: dict) -> str:
    return f"{kod}.{tid}." + hashlib.sha1(json.dumps([t["s"], t["v"], t["c"], t.get("i")], ensure_ascii=False).encode()).hexdigest()[:10]


def oz_testlar(matn: str) -> list[dict]:
    """Admin o'zi yozgan matn to'liq A–D savol bo'lsa — savollar, aks holda [] (uni Claude tuzadi)."""
    from .savol_import import parse_text

    r = parse_text(matn)
    if r.errors or r.open or not r.closed:
        return []
    out = [{"s": q["text"], "v": [q["options"][x] for x in "ABCD"], "c": "ABCD".index(q["correct"]), "i": q.get("explanation") or "",
            "manba": q.get("source") or ""} for q in r.closed if q.get("correct") in tuple("ABCD") and not q.get("image")]
    return out if len(out) == len(r.closed) and not any(_test_xato(t) for t in out) else []


def tanlanganlar(p: dict, w: dict) -> dict:
    """→ {test: {kalit: test}, inter: {kalit: Karvon savoli}, qoldi: [Claude tuzishi kerak bo'lganlari]}"""
    test, inter, qoldi = {}, {}, []
    yoq = {k for k, x in w.items() if k != "bog" and x["x"]}
    for f in p["faktlar"]:
        kod, x = f["kod"], w[f["kod"]]
        if x["x"]:
            continue
        for t in f["t"]:
            if t["id"] in x["ts"]:
                test[_kalit(kod, t["id"], t)] = {**t, "f": t.get("f") or [kod]}
        if x["oz"] and x["m"]:
            oz = oz_testlar(x["m"])
            for t in oz:
                test[_kalit(kod, "oz", t)] = {**t, "f": [kod]}
            if not oz:
                qoldi.append({"kod": kod, "nima": "O'zingiz yozgan test", "matn": x["m"]})
        for q in f["q"]:
            if q["kalit"] not in x["qs"]:
                continue
            if yoq & set(q.get("birga") or []):
                qoldi.append({"kod": kod, "nima": f"«{QOLIP[q['savol']['k']]}» qayta tuziladi: unda siz olib tashlagan fakt ham bor", "matn": ""})
            else:
                inter[q["kalit"]] = q["savol"]
        qoldi += [{"kod": kod, "nima": f"«{QOLIP[k[2:]]}» interaktivi", "matn": ""} for k in x["qs"] if k.startswith("t:")]
    for i, (t, bor) in enumerate(zip(p["bog"], w["bog"]["v"])):
        if bor:
            test[_kalit("bog", str(i), t)] = {**t, "f": t.get("f") or []}
    return {"test": test, "inter": inter, "qoldi": qoldi}


async def topic_top(s, kitob: str, mavzu: int) -> Topic | None:
    """Darslik mavzusiga mos Academy mavzusi (bir nechta bo'lsa, oralig'i eng tori)."""
    from ..tartib import topic_key
    from .darsliklar import books, norm

    nom = next((b["subject"] for b in books() if b["key"] == kitob), None)
    sub = next((x for x in (await s.scalars(select(Subject))).all() if nom and norm(x.name) == norm(nom)), None)
    if sub is None:
        return None
    mos = []
    for t in (await s.scalars(select(Topic).where(Topic.subject_id == sub.id))).all():
        k = topic_key(t.name, sub.name, t.id)
        if k[0] == 0 and k[1] <= mavzu <= k[2]:
            mos.append((k[2] - k[1], t.id, t))
    return min(mos)[2] if mos else None


def _harf(t: dict, soni: Counter) -> tuple[list[str], int]:
    """To'g'ri javob joyi A–D bo'yicha teng taqsimlanadi. «Hammasi to'g'ri» kabi variantli savol tartibi o'zgarmaydi."""
    v, c = list(t["v"]), t["c"]
    if not any(re.match(r"hammasi|barcha", x.strip(), re.I) for x in v):
        k = min(range(4), key=lambda i: (soni["ABCD"[i]], (i - c) % 4))
        v[c], v[k], c = v[k], v[c], k
    soni["ABCD"[c]] += 1
    return v, c


async def joyla(s, mid: int) -> dict:
    """Tanlangan testlar savollar bazasiga, interaktivlar Karvon testiga. ValueError — hali mumkin emas."""
    from .savol_import import qkey, with_source

    d = await yukla(s, mid, qulf=True)
    if d is None:
        raise ValueError("Bu mavzuga tanlash fayli yuklanmagan.")
    mv, r, p, w, _ = d
    kam = sum(1 for f in p["faktlar"] if not w[f["kod"]]["ok"])
    if kam:
        raise ValueError(f"Yana {kam} ta fakt tanlanmagan.")
    if not w["bog"]["ok"]:
        raise ValueError("Murakkab testlar bo'limi hali ko'rilmagan.")
    topic = await topic_top(s, mv.kitob, mv.mavzu)
    if topic is None:
        raise ValueError("Academy'da shu darslikning bu mavzusi topilmadi.")
    T = tanlanganlar(p, w)
    joy = json.loads(r.joylangan or "{}")
    n = {"qoshildi": 0, "olindi": 0, "bor_edi": 0}

    for k, x in joy.items():                      # tanlovdan chiqqanlari
        if x["on"] and k not in T["test"]:
            x["on"] = 0
            q = await s.get(Question, x["id"])
            if q is not None and not x.get("eski") and q.review != "del":
                q.review, q.is_active = "del", False
                n["olindi"] += 1
    bor = {}
    for q in (await s.scalars(select(Question).where(Question.topic_id == topic.id, Question.is_active.is_(True), Question.review == "ok"))).all():
        bor[qkey(q.text, (q.option_a, q.option_b, q.option_c, q.option_d), q.image_path)] = q
    soni = Counter()
    for k in T["test"]:
        if k in joy and joy[k]["on"] and (q := await s.get(Question, joy[k]["id"])):
            soni[q.correct_option] += 1
    refs = []
    for k, t in T["test"].items():
        x = joy.get(k)
        if x and x["on"]:
            continue                              # joylangan: keyin tahrirlangan yoki o'chirilgan bo'lsa ham tegilmaydi
        q = await s.get(Question, x["id"]) if x else None
        eski = bool(x and x.get("eski"))
        if q is not None and not eski:
            q.review, q.is_active = "ok", True
            soni[q.correct_option] += 1
            n["qoshildi"] += 1
        elif (q := bor.get(qkey(t["s"], t["v"]))) is not None and q.correct_answer == t["v"][t["c"]]:
            eski = True
            soni[q.correct_option] += 1
            n["bor_edi"] += 1
        else:
            v, c = _harf(t, soni)
            manba = t.get("manba") or ", ".join(x for x in (p["manba"], f"{t['p']}-bet" if t.get("p") else "") if x)
            q = Question(topic_id=topic.id, text=t["s"], question_mode="closed", option_a=v[0], option_b=v[1], option_c=v[2], option_d=v[3],
                         correct_option="ABCD"[c], correct_answer=v[c], explanation=with_source(t.get("i") or None, manba or None),
                         review="ok", is_active=True)
            s.add(q)
            await s.flush()
            eski = False
            n["qoshildi"] += 1
        joy[k] = {"id": q.id, "on": 1, **({"eski": 1} if eski else {})}
        refs.append(("q", q.id, [(mv.kitob, mv.mavzu, kod) for kod in t["f"]]))
    await F.bogla(s, refs)

    eskilar = {x.kalit: x for x in (await s.scalars(select(KarvonSavol).where(KarvonSavol.kitob == mv.kitob, KarvonSavol.mavzu == mv.mavzu))).all()}
    for k, q in T["inter"].items():
        x = eskilar.pop(k, None)
        if x is None:
            x = KarvonSavol(kitob=mv.kitob, mavzu=mv.mavzu, kalit=k)
            s.add(x)
        x.data, x.faol = json.dumps({**q, "manba": p["manba"]}, ensure_ascii=False), True
    for x in eskilar.values():
        x.faol = False
    r.joylangan, r.joylangan_at = json.dumps(joy), datetime.utcnow()
    await s.commit()
    await ks.bazani_oqi(s, majburiy=True)
    return {**n, "test": len(T["test"]), "inter": len(T["inter"]), "qoldi": T["qoldi"], "topic": topic.name}


def eksport_matni(p: dict, w: dict) -> str:
    """Claude tuzishi kerak bo'lgan qismi bilan tanlov natijasi (oddiy matn)."""
    out = ["", "== TANLOV =="]
    for f in p["faktlar"]:
        x = w[f["kod"]]
        out.append(f"{f['kod']}. " + ("hali tanlanmagan" if not x["ok"] else "kerak emas" if x["x"] else
                   f"{', '.join(x['qs']) or 'interaktivsiz'}; test: {', '.join(x['ts']) or '-'}" + (f"\n   O'z testi: {x['m']}" if x["oz"] and x["m"] else "")))
    return "\n".join([*out, "Murakkab: " + ", ".join(str(i + 1) for i, v in enumerate(w["bog"]["v"]) if v)])
