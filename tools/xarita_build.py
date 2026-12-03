"""Xarita o'yini uchun xarita fayllarini yasaydi (bir marta ishga tushiriladi).

Manba: Natural Earth (public domain) — https://www.naturalearthdata.com
  ne_50m_admin_0_countries.geojson, ne_10m_admin_1_states_provinces.geojson
Natija: app/assets/xarita/dunyo.json, app/assets/xarita/uzb.json

Ishlatish: python tools/xarita_build.py <manba_papka>
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from xarita_nomlar import DAVLATLAR, QOSHILADI, SHAHARLAR, VILOYATLAR  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "app" / "assets" / "xarita"


# ---------- proyeksiyalar ----------
def equal_earth(lon, lat):
    a1, a2, a3, a4 = 1.340264, -0.081106, 0.000893, 0.003796
    t = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
    t2 = t * t; t6 = t2 * t2 * t2
    x = 2 * math.sqrt(3) * math.radians(lon) * math.cos(t) / (3 * (9 * a4 * t6 * t2 + 7 * a3 * t6 + 3 * a2 * t2 + a1))
    y = t * (a4 * t6 * t2 + a3 * t6 + a2 * t2 + a1)
    return x, -y


def make_plain(lat0):
    k = math.cos(math.radians(lat0))
    return lambda lon, lat: (math.radians(lon) * k, -math.radians(lat))


# ---------- soddalashtirish (Douglas-Peucker) ----------
def dp(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1e-12
        best, bi = -1.0, -1
        for k in range(i + 1, j):
            x, y = pts[k]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / n if n > 1e-12 else math.hypot(x - x1, y - y1)
            if d > best:
                best, bi = d, k
        if best > tol and bi > 0:
            keep[bi] = True
            stack += [(i, bi), (bi, j)]
    return [p for p, k in zip(pts, keep) if k]


def area(r):
    return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2


def rings_of(geom):
    if geom["type"] == "Polygon":
        return geom["coordinates"]
    return [r for poly in geom["coordinates"] for r in poly]


def path(geom, proj, tr, tol, min_area):
    out = []
    for ring in rings_of(geom):
        pts = [tr(*proj(lon, lat)) for lon, lat in ring]
        if area(pts) < min_area:
            continue
        pts = dp(pts, tol)
        if len(pts) < 4:
            continue
        out.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts[:-1]) + "Z")
    return "".join(out)


def fit(proj, lon0, lon1, lat0, lat1, width, samples=60):
    xs, ys = [], []
    for i in range(samples + 1):
        for j in range(samples + 1):
            x, y = proj(lon0 + (lon1 - lon0) * i / samples, lat0 + (lat1 - lat0) * j / samples)
            xs.append(x); ys.append(y)
    mx, my = min(xs), min(ys)
    s = width / (max(xs) - mx)
    return (lambda x, y: ((x - mx) * s, (y - my) * s)), round((max(ys) - my) * s)


# ---------- dunyo ----------
SETS = [
    # kalit, nomi, (lon0, lon1, lat0, lat1), qit'alar yoki aniq ro'yxat
    ("dunyo", "Dunyo davlatlari", (-180, 180, -58, 84), None),
    ("osiyo", "Osiyo", (25, 150, -12, 56), {"Asia"}),
    ("yevropa", "Yevropa", (-25, 45, 34, 71), {"Europe"}),
    ("afrika", "Afrika", (-20, 55, -36, 38), {"Africa"}),
    ("shamerika", "Shimoliy va Markaziy Amerika", (-170, -55, 7, 75), {"North America"}),
    ("jamerika", "Janubiy Amerika", (-85, -33, -56, 14), {"South America"}),
    ("okeaniya", "Okeaniya", (110, 180, -48, 10), {"Oceania"}),
    ("markaziy", "Markaziy Osiyo va qo'shnilari", (44, 92, 28, 56),
     ["UZB", "KAZ", "KGZ", "TJK", "TKM", "AFG", "IRN", "PAK", "CHN", "MNG", "RUS", "AZE", "IND"]),
]
ZOOM = {"markaziy": 1}
EXTRA_CONT = {"RUS": {"Asia", "Europe"}, "MDV": {"Asia"}, "SYC": {"Africa"}, "MUS": {"Africa"}}


def build_world(src: Path):
    feats = json.load(open(src / "ne_50m_admin_0_countries.geojson"))["features"]
    W = 2000
    tr, H = fit(equal_earth, -180, 180, -58, 84, W)
    paths, items, ctx = {}, {}, []
    for f in feats:
        p = f["properties"]
        code = QOSHILADI.get(p["ADM0_A3"], p["ADM0_A3"])
        if code == "ATA":
            continue
        d = path(f["geometry"], equal_earth, tr, 0.25, 0.08)
        if code in DAVLATLAR:
            paths[code] = paths.get(code, "") + d
            if p["ADM0_A3"] == code:
                x, y = tr(*equal_earth(p["LABEL_X"], p["LABEL_Y"]))
                conts = {p["CONTINENT"]} | EXTRA_CONT.get(code, set())
                items[code] = {"id": code, "name": DAVLATLAR[code], "lx": round(x, 1), "ly": round(y, 1),
                               "lon": p["LABEL_X"], "lat": p["LABEL_Y"], "cont": sorted(conts)}
        elif d:
            ctx.append(d)
    for code, it in items.items():
        it["d"] = paths[code]
    sets = []
    for key, title, (lo0, lo1, la0, la1), rule in SETS:
        x0, y0 = tr(*equal_earth(lo0, la1))
        x1, _ = tr(*equal_earth(lo1, la1))
        xs = [tr(*equal_earth(lo, la))[0] for lo in (lo0, lo1) for la in (la0, la1, (la0 + la1) / 2)]
        ys = [tr(*equal_earth(lo, la))[1] for lo in (lo0, lo1, (lo0 + lo1) / 2) for la in (la0, la1)]
        vb = [round(min(xs), 1), round(min(ys), 1), round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)]
        if rule is None:
            ids = sorted(items)
        elif isinstance(rule, list):
            ids = rule
        else:
            ids = sorted(c for c, it in items.items() if set(it["cont"]) & rule
                         and lo0 <= it["lon"] <= lo1 and la0 <= it["lat"] <= la1)
        sets.append({"key": key, "title": title, "vb": vb, "zoom": ZOOM.get(key, 1.2), "ids": ids})
    for it in items.values():
        for k in ("lon", "lat", "cont"):
            it.pop(k)
    data = {"w": W, "h": H, "ctx": "".join(ctx), "items": [items[k] for k in sorted(items)], "sets": sets}
    (OUT / "dunyo.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("dunyo:", len(items), "davlat", (OUT / "dunyo.json").stat().st_size // 1024, "KB")


def build_uzb(src: Path):
    proj = make_plain(41.5)
    W = 1000
    tr, H = fit(proj, 55.3, 73.8, 36.6, 46.0, W)
    feats = json.load(open(src / "ne_10m_admin_1_states_provinces.geojson"))["features"]
    items = []
    for f in feats:
        p = f["properties"]
        if p.get("adm0_a3") != "UZB":
            continue
        code = p["iso_3166_2"]
        x, y = tr(*proj(p["longitude"], p["latitude"]))
        items.append({"id": code, "name": VILOYATLAR[code], "lx": round(x, 1), "ly": round(y, 1),
                      "d": path(f["geometry"], proj, tr, 0.4, 2)})
    world = json.load(open(src / "ne_50m_admin_0_countries.geojson"))["features"]
    ctx = []
    for f in world:
        if f["properties"]["ADM0_A3"] in ("KAZ", "KGZ", "TJK", "TKM", "AFG", "IRN", "CHN", "PAK"):
            ctx.append(path(f["geometry"], proj, tr, 0.4, 2))
    dots = []
    for i, (name, lon, lat) in enumerate(SHAHARLAR):
        x, y = tr(*proj(lon, lat))
        dots.append({"id": f"c{i}", "name": name, "x": round(x, 1), "y": round(y, 1)})
    items.sort(key=lambda it: it["name"])
    data = {"w": W, "h": H, "ctx": "".join(ctx), "items": items, "dots": dots,
            "sets": [{"key": "viloyat", "title": "O'zbekiston hududlari", "vb": [0, 0, W, H], "zoom": 1, "ids": [i["id"] for i in items]},
                     {"key": "shahar", "title": "O'zbekiston shaharlari", "vb": [0, 0, W, H], "zoom": 1, "dots": True,
                      "ids": [d["id"] for d in dots]}]}
    (OUT / "uzb.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("uzb:", len(items), "hudud,", len(dots), "shahar", (OUT / "uzb.json").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    src = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    build_world(src)
    build_uzb(src)
