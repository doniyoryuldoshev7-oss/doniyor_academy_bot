"""Xarita o'yini uchun xarita fayllarini yasaydi (bir marta ishga tushiriladi).

Manba: Natural Earth (public domain) — https://www.naturalearthdata.com
  ne_50m_admin_0_countries, ne_10m_admin_0_countries, ne_10m_admin_1_states_provinces,
  ne_10m_rivers_lake_centerlines, ne_10m_lakes, ne_50m_lakes, ne_10m_lakes_historic (.geojson)
Relyef (fon rasmi): AWS Terrain Tiles, xarita_relief.py ga qarang.
Natija: app/assets/xarita/{dunyo,uzb,tarix,davlat}.json va shu nomli .jpg relyef rasmlari.

Kerak: pip install shapely numpy pillow
Ishlatish: python tools/xarita_build.py <manba_papka>
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import STRtree, get_coordinates, make_valid, voronoi_polygons
from shapely.geometry import MultiPoint, Point, Polygon, box, shape
from shapely.ops import polylabel, unary_union

sys.path.insert(0, str(Path(__file__).parent))
from xarita_nomlar import (DAVLAT_HUDUDLARI, DAVLATLAR, DAVRLAR, GEO_DAVLAT, GEO_DUNYO, GEO_TARIX,  # noqa: E402
                           GEO_UZB, POYTAXTLAR, QOSHILADI, SHAHARLAR, TARIX_SHAHARLAR, TARIX_VILOYATLAR,
                           VILOYAT_MARKAZI, VILOYATLAR)
from xarita_relief import render  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "app" / "assets" / "xarita"
R_KM = 6371.0
SRC = Path(".")


def load(name):
    return json.load(open(SRC / f"{name}.geojson", encoding="utf-8"))["features"]


# ---------- proyeksiyalar ----------
A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796


def equal_earth(lon, lat):
    t = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
    t2 = t * t; t6 = t2 * t2 * t2
    x = 2 * math.sqrt(3) * math.radians(lon) * math.cos(t) / (3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1))
    y = t * (A4 * t6 * t2 + A3 * t6 + A2 * t2 + A1)
    return x, -y


def equal_earth_inv(x, y):
    """Teskari Equal Earth (numpy massivlar uchun): proyeksiya (x, -y) -> (lon, lat) gradusda."""
    Y = -y
    t = Y / A1
    for _ in range(12):
        t2 = t * t; t6 = t2 * t2 * t2
        f = t * (A1 + A2 * t2 + A3 * t6 + A4 * t6 * t2) - Y
        t = t - f / (A1 + 3 * A2 * t2 + 7 * A3 * t6 + 9 * A4 * t6 * t2)
    t2 = t * t; t6 = t2 * t2 * t2
    lat = np.degrees(np.arcsin(np.clip(2 * np.sin(t) / math.sqrt(3), -1, 1)))
    lon = np.degrees(x * 3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1) / (2 * math.sqrt(3) * np.cos(t)))
    return lon, lat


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


def outer_rings(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [p[0] for p in polys]


def ring_d(pts, tol):
    pts = dp(pts, tol)
    if len(pts) < 4:
        return ""
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts[:-1]) + "Z"


def path(geom, fwd, tol, min_area):
    out = []
    for ring in rings_of(geom):
        pts = [fwd(lon, lat) for lon, lat in ring]
        if area(pts) >= min_area:
            out.append(ring_d(pts, tol))
    return "".join(out)


def fit(proj, lon0, lon1, lat0, lat1, width, samples=60):
    xs, ys = [], []
    for i in range(samples + 1):
        for j in range(samples + 1):
            x, y = proj(lon0 + (lon1 - lon0) * i / samples, lat0 + (lat1 - lat0) * j / samples)
            xs.append(x); ys.append(y)
    mx, my = min(xs), min(ys)
    s = width / (max(xs) - mx)
    return (lambda x, y: ((x - mx) * s, (y - my) * s)), round((max(ys) - my) * s), (mx, my, s)


def line_path(geom, fwd, tol):
    lines = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
    out = []
    for ln in lines:
        pts = dp([fwd(lon, lat) for lon, lat in ln], tol)
        if len(pts) >= 2:
            out.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts))
    return "".join(out)


def chaikin(ring, n=2):
    """Yopiq chiziqni silliqlash (qo'lda chizilgan burchaklar yumshoq bo'lsin)."""
    for _ in range(n):
        out = []
        for i in range(len(ring)):
            (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % len(ring)]
            out += [(0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1), (0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1)]
        ring = out
    return ring


def bbox_hit(geom, lo0, lo1, la0, la1, pad=5):
    for ring in (rings_of(geom) if geom["type"] in ("Polygon", "MultiPolygon")
                 else geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]):
        for lon, lat in ring[::3]:
            if lo0 - pad < lon < lo1 + pad and la0 - pad < lat < la1 + pad:
                return True
    return False


# ---------- qo'shnilar va ranglar ----------
def vertex_neighbors(geoms: dict, nd=3):
    """Umumiy chegara nuqtalari bo'yicha qo'shnilar (Natural Earth chegaralari bir xil nuqtalardan o'tadi)."""
    owner = defaultdict(set)
    for gid, gl in geoms.items():
        for g in gl:
            for ring in rings_of(g):
                for lon, lat in ring:
                    owner[(round(lon, nd), round(lat, nd))].add(gid)
    nb = defaultdict(set)
    for ids in owner.values():
        if len(ids) > 1:
            for a in ids:
                nb[a] |= ids - {a}
    return nb


def colorize(ids, nb, k=6):
    """DSatur: qo'shni hududlar har xil rangda; bir xil darajada bo'lsa, kam ishlatilgan rang olinadi."""
    col, used = {}, [0] * k
    left = set(ids)
    while left:
        v = max(left, key=lambda a: (len({col[b] for b in nb.get(a, ()) if b in col}), len(nb.get(a, ())), a))
        taken = {col[b] for b in nb.get(v, ()) if b in col}
        free = [c for c in range(k) if c not in taken] or list(range(k))
        c = min(free, key=lambda c: (used[c], c))
        col[v] = c; used[c] += 1
        left.remove(v)
    return col


# ---------- relyef fon rasmi ----------
def make_bg(name, W, H, inv, fwd, land, lakes, z, img_w, exag=2.5):
    img_h = round(img_w * H / W)
    W2, H2 = img_w * 2, img_h * 2
    jj, ii = np.mgrid[0:H2, 0:W2].astype(np.float32)
    lon, lat = inv((ii + 0.5) / W2 * W, (jj + 0.5) / H2 * H)
    outside = np.abs(lon) > 180
    lon = np.clip(lon, -180, 180)

    def px(ring):
        out = []
        for lo, la in ring:
            x, y = fwd(lo, la)
            out.append((x * W2 / W, y * H2 / H))
        return out
    f = OUT / f"{name}.jpg"
    render(lon.astype(np.float64), lat.astype(np.float64), [px(r) for r in land], [px(r) for r in lakes], z,
           SRC / "tiles", f, (img_w, img_h), exag=exag, outside=outside if outside.any() else None)
    print(f"  {name}.jpg {img_w}x{img_h} {f.stat().st_size // 1024} KB")
    return f"/app/x/{name}.jpg?v={hashlib.md5(f.read_bytes()).hexdigest()[:8]}"


def plain_inv(mx, my, s, k):
    return lambda u, v: (np.degrees((u / s + mx) / k), -np.degrees(v / s + my))


def geo_labels(lst, fwd):
    out = []
    for name, lon, lat, kind in lst:
        x, y = fwd(lon, lat)
        out.append({"t": name, "x": round(x, 1), "y": round(y, 1), "k": kind})
    return out


def flag(a2):
    if not a2 or len(a2) != 2 or not a2.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in a2.upper())


def write(name, data, extra=""):
    f = OUT / f"{name}.json"
    f.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {extra} {f.stat().st_size // 1024} KB")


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


def build_world():
    feats = load("ne_50m_admin_0_countries")
    W = 2000
    tr, H, (mx, my, s) = fit(equal_earth, -180, 180, -58, 84, W)
    fwd = lambda lon, lat: tr(*equal_earth(lon, lat))  # noqa: E731
    paths, items, ctx, geoms, land = {}, {}, [], defaultdict(list), []
    for f in feats:
        p = f["properties"]
        code = QOSHILADI.get(p["ADM0_A3"], p["ADM0_A3"])
        if code == "ATA":
            continue
        land += outer_rings(f["geometry"])
        d = path(f["geometry"], fwd, 0.25, 0.08)
        if code in DAVLATLAR:
            paths[code] = paths.get(code, "") + d
            geoms[code].append(f["geometry"])
            if p["ADM0_A3"] == code:
                x, y = fwd(p["LABEL_X"], p["LABEL_Y"])
                conts = {p["CONTINENT"]} | EXTRA_CONT.get(code, set())
                items[code] = {"id": code, "name": DAVLATLAR[code], "lx": round(x, 1), "ly": round(y, 1),
                               "lon": round(p["LABEL_X"], 2), "lat": round(p["LABEL_Y"], 2), "cont": sorted(conts),
                               "fl": flag(p.get("ISO_A2_EH") if p.get("ISO_A2_EH") not in (None, "-99") else p.get("ISO_A2"))}
                if code in POYTAXTLAR:
                    items[code]["info"] = "Poytaxti: " + POYTAXTLAR[code]
        elif d:
            ctx.append(d)
    nb = vertex_neighbors(geoms)
    col = colorize(sorted(items), nb)
    for code, it in items.items():
        it["d"] = paths[code]
        it["c"] = col[code]
        it["nb"] = sorted(nb.get(code, ()))
    sets = []
    for key, title, (lo0, lo1, la0, la1), rule in SETS:
        xs = [fwd(lo, la)[0] for lo in (lo0, lo1) for la in (la0, la1, (la0 + la1) / 2)]
        ys = [fwd(lo, la)[1] for lo in (lo0, lo1, (lo0 + lo1) / 2) for la in (la0, la1)]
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
        it.pop("cont")
    lakes = [r for f in load("ne_50m_lakes") if (f["properties"].get("scalerank") or 9) <= 2 for r in outer_rings(f["geometry"])]
    img = make_bg("dunyo", W, H, lambda u, v: equal_earth_inv(u / s + mx, v / s + my), fwd, land, lakes, 3, 2000, exag=12)
    water = "".join(path(f["geometry"], fwd, 0.3, 0.3) for f in load("ne_50m_lakes") if (f["properties"].get("scalerank") or 9) <= 1)
    data = {"w": W, "h": H, "img": img, "ctx": "".join(ctx), "water": water, "geo": geo_labels(GEO_DUNYO, fwd),
            "items": [items[k] for k in sorted(items)], "sets": sets}
    write("dunyo", data, f"{len(items)} davlat")


# ---------- O'zbekiston ----------
RIVERS = {"Syr Darya", "Amu Darya", "Naryn", "Zarafshon", "Panj", "Ile", "Harirud", "Atrek"}


def region_ctx(lo0, lo1, la0, la1, fwd, tol, skip=()):
    """Atrofdagi davlatlar (10m, aniq chegaralar; ko'rinish atrofida kesilgan), quruqlik halqalari va hozirgi O'zbekiston chegarasi."""
    ctx, land, hl = [], [], ""
    frame = box(lo0 - 2, la0 - 2, lo1 + 2, la1 + 2)
    for f in load("ne_10m_admin_0_countries"):
        g = f["geometry"]
        if not bbox_hit(g, lo0, lo1, la0, la1):
            continue
        G = shape(g).intersection(frame)
        if G.is_empty:
            continue
        for part in getattr(G, "geoms", [G]):
            if part.geom_type == "Polygon":
                land.append(list(part.exterior.coords))
        a3 = f["properties"]["ADM0_A3"]
        d = shp_path(G, fwd, tol, 0.3)
        if a3 == "UZB":
            hl = d
        if a3 not in skip:
            ctx.append(d)
    return "".join(ctx), land, hl


def lakes_in(lo0, lo1, la0, la1, names=None):
    out = []
    for f in load("ne_10m_lakes"):
        g = f["geometry"]
        if bbox_hit(g, lo0, lo1, la0, la1, pad=0) and (names is None or f["properties"].get("name") in names):
            out.append(g)
    return out


def rivers_in(lo0, lo1, la0, la1, names, fwd):
    out = []
    for f in load("ne_10m_rivers_lake_centerlines"):
        g = f["geometry"]
        if g and (f["properties"].get("name") or "").replace("  ", " ") in names and bbox_hit(g, lo0, lo1, la0, la1, pad=1):
            out.append(line_path(g, fwd, 0.35))
    return "".join(out)


def build_uzb():
    lat0 = 41.5
    proj = make_plain(lat0)
    lo0, lo1, la0, la1 = 55.3, 73.8, 36.6, 46.0
    W = 1000
    tr, H, (mx, my, s) = fit(proj, lo0, lo1, la0, la1, W)
    fwd = lambda lon, lat: tr(*proj(lon, lat))  # noqa: E731
    items, geoms, regions = [], {}, {}
    for f in load("ne_10m_admin_1_states_provinces"):
        p = f["properties"]
        if p.get("adm0_a3") != "UZB":
            continue
        code = p["iso_3166_2"]
        x, y = fwd(p["longitude"], p["latitude"])
        geoms[code] = [f["geometry"]]
        regions[code] = shape(f["geometry"])
        items.append({"id": code, "name": VILOYATLAR[code], "info": VILOYAT_MARKAZI[code], "lx": round(x, 1), "ly": round(y, 1),
                      "lon": round(p["longitude"], 2), "lat": round(p["latitude"], 2), "d": path(f["geometry"], fwd, 0.22, 1)})
    nb = vertex_neighbors(geoms)
    col = colorize([i["id"] for i in items], nb)
    for it in items:
        it["c"] = col[it["id"]]; it["nb"] = sorted(nb.get(it["id"], ()))
    ctx, land, _ = region_ctx(lo0, lo1, la0, la1, fwd, 0.3, skip={"UZB"})
    lk = lakes_in(lo0, lo1, la0, la1)
    water = "".join(path(g, fwd, 0.25, 0.3) for g in lk)
    rivers = rivers_in(lo0, lo1, la0, la1, {"Syr Darya", "Amu Darya", "Naryn", "Zarafshon", "Panj"}, fwd)
    centers = {"Toshkent": "O'zbekiston poytaxti", "Nukus": "Qoraqalpog'iston poytaxti"}
    for code, m in VILOYAT_MARKAZI.items():
        if m.startswith("Markazi: "):
            centers[m[9:]] = f"{VILOYATLAR[code]} markazi"
    dots = []
    for i, (name, lon, lat) in enumerate(SHAHARLAR):
        x, y = fwd(lon, lat)
        pt = Point(lon, lat)
        reg = next((c for c, g in regions.items() if g.contains(pt)), None)
        info = centers.get(name) or (VILOYATLAR[reg] if reg else "")
        dots.append({"id": f"c{i}", "name": name, "info": info, "x": round(x, 1), "y": round(y, 1), "lon": lon, "lat": lat})
    items.sort(key=lambda it: it["name"])
    img = make_bg("uzb", W, H, plain_inv(mx, my, s, math.cos(math.radians(lat0))), fwd, land,
                  [r for g in lk for r in outer_rings(g)], 7, 1600)
    data = {"w": W, "h": H, "img": img, "km": round(R_KM / s, 4), "ctx": ctx, "water": water, "rivers": rivers,
            "geo": geo_labels(GEO_UZB, fwd), "items": items, "dots": dots,
            "sets": [{"key": "viloyat", "title": "O'zbekiston hududlari", "vb": [0, 0, W, H], "zoom": 1, "ids": [i["id"] for i in items]},
                     {"key": "shahar", "title": "O'zbekiston shaharlari", "vb": [0, 0, W, H], "zoom": 1, "dots": True,
                      "ids": [d["id"] for d in dots]}]}
    write("uzb", data, f"{len(items)} hudud, {len(dots)} shahar")


# ---------- tarixiy xaritalar: qo'lda chizilgan hududlar ----------
def hist_land(lo0, lo1, la0, la1, k, lake_geoms):
    """Quruqlik (Kaspiy, Fors ko'rfazi, Orol va ko'llarsiz) — tekis koordinatalarda (lon*k, lat)."""
    parts = []
    for f in load("ne_10m_admin_0_countries"):
        g = f["geometry"]
        if bbox_hit(g, lo0, lo1, la0, la1, pad=3):
            for ring in outer_rings(g):
                if len(ring) > 3:
                    parts.append(Polygon([(lon * k, lat) for lon, lat in ring]).buffer(0).simplify(0.01))
    land = unary_union(parts).buffer(0.002)
    for g in lake_geoms:
        for ring in outer_rings(g):
            land = land.difference(Polygon([(lon * k, lat) for lon, lat in ring]).buffer(0))
    return land


def hist_partition(rings, k, land, buf):
    """Qo'lda chizilgan hududlarni haqiqiy xaritaga moslash:
    1) burchaklar silliqlanadi; 2) kesishgan joy ikki chegaraning o'rtasidan bo'linadi;
    3) orasidagi kichik bo'shliqlar (buf gacha) yaqin hududga qo'shiladi, qo'shnilar bir chiziqda tutashadi;
    4) dengiz, Orol va ko'llar kesib tashlanadi."""
    polys = [make_valid(Polygon(chaikin([(lon * k, lat) for lon, lat in r]))).buffer(0) for r in rings]
    pts, lab, seen = [], [], set()
    for i, P in enumerate(polys):
        for x, y in get_coordinates(P.boundary.segmentize(0.05)):
            key = (round(x, 5), round(y, 5))
            if key not in seen:
                seen.add(key); pts.append(Point(x, y)); lab.append(i)
    env = box(*unary_union(polys).buffer(buf * 4).bounds)
    cells = voronoi_polygons(MultiPoint(pts), extend_to=env)
    tree = STRtree(pts)
    own = defaultdict(list)
    for cell in cells.geoms:
        hit = [j for j in tree.query(cell) if cell.contains(pts[j])]
        if hit:
            own[lab[hit[0]]].append(cell)
    out = []
    U = unary_union(polys)
    for i, P in enumerate(polys):
        V = unary_union(own[i]).buffer(1e-6)
        others = unary_union([q for j, q in enumerate(polys) if j != i])
        excl = P.difference(others)                       # faqat shu hududga tegishli qism — to'liq qoladi
        lens = P.intersection(others).intersection(V)     # kesishgan joy — o'rtadan bo'linadi
        gap = P.buffer(buf, join_style="round").difference(U).intersection(V)   # bo'shliq — yaqiniga
        R = unary_union([excl, lens, gap])
        # yoriqlar va ingichka tikanlarni tozalash, so'ng qirg'oq bo'yicha aniq kesish
        R = R.buffer(0.04).buffer(-0.04).buffer(-0.025).buffer(0.025).intersection(land)
        geoms = [g for g in getattr(R, "geoms", [R]) if g.geom_type == "Polygon"]
        big = max((g.area for g in geoms), default=0)
        R = unary_union([Polygon(g.exterior, [h for h in g.interiors if Polygon(h).area > 0.05])
                         for g in geoms if g.area >= big * 0.04])
        out.append(R)
    return out


def shp_path(geom, to_map, tol, min_area=0.0):
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.geom_type != "Polygon":
            continue
        for ring in [g.exterior, *g.interiors]:
            pts = [to_map(x, y) for x, y in ring.coords]
            if area(pts) >= min_area:
                out.append(ring_d(pts, tol))
    return "".join(out)


def hist_items(prefix, rows, k, land, buf, to_map):
    """rows: [(nomi, izoh, halqa, qo'shimcha maydonlar)] -> items (rang, qo'shni, nom nuqtasi bilan)."""
    shapes = hist_partition([r[2] for r in rows], k, land, buf)
    items = []
    for i, ((name, info, _ring, extra), R) in enumerate(zip(rows, shapes)):
        main = max(getattr(R, "geoms", [R]), key=lambda g: g.area)
        c = polylabel(main, tolerance=0.02)
        x, y = to_map(c.x, c.y)
        items.append({"id": f"{prefix}{i}", "name": name, "info": info, "lx": round(x, 1), "ly": round(y, 1),
                      "lon": round(c.x / k, 2), "lat": round(c.y, 2), "d": shp_path(R, to_map, 0.3), **extra})
    return items, shapes


def hist_colors(items, shapes, groups):
    """Qo'shnilar (bir guruh/davr ichida) va ranglar."""
    nb = defaultdict(set)
    for grp in groups:
        for a in grp:
            for b in grp:
                if a < b and shapes[a].distance(shapes[b]) < 0.03:
                    nb[items[a]["id"]].add(items[b]["id"]); nb[items[b]["id"]].add(items[a]["id"])
    col = {}
    for grp in groups:
        col.update(colorize([items[i]["id"] for i in grp], nb))
    for it in items:
        it["c"] = col[it["id"]]; it["nb"] = sorted(nb.get(it["id"], ()))


def hist_base(lat0, lo0, lo1, la0, la1, W):
    proj = make_plain(lat0)
    k = math.cos(math.radians(lat0))
    tr, H, (mx, my, s) = fit(proj, lo0, lo1, la0, la1, W)
    fwd = lambda lon, lat: tr(*proj(lon, lat))  # noqa: E731
    to_map = lambda x, y: fwd(x / k, y)  # noqa: E731
    return k, H, (mx, my, s), fwd, to_map


def old_waters(lo0, lo1, la0, la1, names):
    lk = [f["geometry"] for f in load("ne_10m_lakes_historic") if f["properties"].get("name") == "Aral Sea"]
    return lk + lakes_in(lo0, lo1, la0, la1, names)


def build_tarix():
    """IV–XIII asrlar: tarixiy viloyatlar (taxminiy) va shaharlar, daryolar, eski Orol."""
    lat0, (lo0, lo1, la0, la1), W = 40.0, (52.5, 80.5, 33.0, 46.6), 1000
    k, H, (mx, my, s), fwd, to_map = hist_base(lat0, lo0, lo1, la0, la1, W)
    ctx, land_rings, hl = region_ctx(lo0, lo1, la0, la1, fwd, 0.35)
    lk = old_waters(lo0, lo1, la0, la1, {"Issyk-Kul", "Lake Balkhash", "Sarygamysh Köli"})
    land = hist_land(lo0, lo1, la0, la1, k, lk)
    items, shapes = hist_items("t", [(n, i, r, {}) for n, i, r in TARIX_VILOYATLAR], k, land, 0.35, to_map)
    hist_colors(items, shapes, [list(range(len(items)))])
    dots = []
    for i, (name, info, lon, lat) in enumerate(TARIX_SHAHARLAR):
        x, y = fwd(lon, lat)
        dots.append({"id": f"s{i}", "name": name, "info": info, "x": round(x, 1), "y": round(y, 1), "lon": lon, "lat": lat})
    img = make_bg("tarix", W, H, plain_inv(mx, my, s, k), fwd, land_rings, [r for g in lk for r in outer_rings(g)], 7, 1600)
    note = "Chegaralar taxminiy, darslikdagi tavsif asosida chizilgan."
    data = {"w": W, "h": H, "img": img, "km": round(R_KM / s, 4), "ctx": ctx, "ctxLine": True, "hl": hl,
            "water": "".join(path(g, fwd, 0.3, 0.3) for g in lk), "rivers": rivers_in(lo0, lo1, la0, la1, RIVERS, fwd),
            "geo": geo_labels(GEO_TARIX, fwd), "items": items, "dots": dots,
            "sets": [{"key": "tviloyat", "title": "Tarixiy viloyatlar (IV–XIII asrlar)", "vb": [0, 0, W, H], "zoom": 1,
                      "note": note, "ids": [i["id"] for i in items]},
                     {"key": "tshahar", "title": "Tarixiy shaharlar (IV–XIII asrlar)", "vb": [0, 0, W, H], "zoom": 1,
                      "dots": True, "note": "Shaharning hozirgi joyi o'rganish rejimida ko'rsatiladi.", "ids": [d["id"] for d in dots]}]}
    write("tarix", data, f"{len(items)} viloyat, {len(dots)} shahar")


def build_davlat():
    """Davlatlar xaritasi: har davr alohida qatlam (bir davrda bir nechta davlat)."""
    lat0, (lo0, lo1, la0, la1), W = 37.0, (33.0, 92.0, 22.5, 50.0), 1000
    k, H, (mx, my, s), fwd, to_map = hist_base(lat0, lo0, lo1, la0, la1, W)
    ctx, land_rings, hl = region_ctx(lo0, lo1, la0, la1, fwd, 0.35)
    lk = old_waters(lo0, lo1, la0, la1, {"Issyk-Kul", "Lake Balkhash"})
    land = hist_land(lo0, lo1, la0, la1, k, lk)
    items, groups = [], []
    allshapes = []
    for key, _title, _vb in DAVRLAR:
        rows = [(n, i, r, {"era": e}) for e, n, i, r in DAVLAT_HUDUDLARI if e == key]
        its, shp = hist_items("d", rows, k, land, 0.6, to_map)
        groups.append(list(range(len(items), len(items) + len(its))))
        items += its; allshapes += shp
    for i, it in enumerate(items):
        it["id"] = f"d{i}"
    hist_colors(items, allshapes, groups)
    eras = []
    for key, title, (a0, a1, b0, b1) in DAVRLAR:
        x0, y0 = fwd(a0, b1); x1, y1 = fwd(a1, b0)
        eras.append({"key": key, "title": title, "vb": [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]})
    img = make_bg("davlat", W, H, plain_inv(mx, my, s, k), fwd, land_rings, [r for g in lk for r in outer_rings(g)], 6, 1800, exag=3.5)
    data = {"w": W, "h": H, "img": img, "km": round(R_KM / s, 4), "ctx": ctx, "ctxLine": True, "hl": hl,
            "water": "".join(path(g, fwd, 0.3, 0.3) for g in lk),
            "rivers": rivers_in(lo0, lo1, la0, la1, RIVERS | {"Indus", "Tigris", "Euphrates"}, fwd),
            "geo": geo_labels(GEO_DAVLAT, fwd), "items": items, "eras": eras,
            "sets": [{"key": "davlat", "title": "Davlatlar xaritasi (X–XIX asrlar)", "vb": eras[0]["vb"], "zoom": 1,
                      "eras": True, "note": "Har savolda o'sha davr xaritasi chiqadi. Chegaralar taxminiy.",
                      "ids": [i["id"] for i in items]}]}
    write("davlat", data, f"{len(items)} davlat, {len(eras)} davr")


if __name__ == "__main__":
    SRC = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[2:])
    for name, fn in (("dunyo", build_world), ("uzb", build_uzb), ("tarix", build_tarix), ("davlat", build_davlat)):
        if not only or name in only:
            fn()
