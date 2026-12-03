"""Xarita o'yini uchun relyef (tog'lar, tekisliklar, dengiz chuqurligi) fon rasmlari.

Balandlik manbasi: AWS Terrain Tiles (Mapzen "terrarium", ochiq ma'lumot: SRTM, GMTED, ETOPO1 va boshqalar)
  https://registry.opendata.aws/terrain-tiles/
Quruqlik/suv chegarasi: Natural Earth (public domain).

xarita_build.py chaqiradi: relief(...) -> app/assets/xarita/<nom>.jpg
Plitkalar <manba>/tiles/ ichida saqlanadi (qayta yuklanmaydi).
"""
from __future__ import annotations

import io
import math
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

TILE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def _tile(cache: Path, z: int, x: int, y: int) -> np.ndarray:
    f = cache / f"{z}_{x}_{y}.png"
    if not f.exists():
        cache.mkdir(parents=True, exist_ok=True)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(TILE.format(z=z, x=x, y=y), timeout=60) as r:
                    body = r.read()
                break
            except Exception:   # tarmoq uzilsa, qayta urinadi
                if attempt == 3:
                    raise
                time.sleep(2 * (attempt + 1))
        f.write_bytes(body)
    a = np.asarray(Image.open(f).convert("RGB"), dtype=np.float32)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def elevation(lon: np.ndarray, lat: np.ndarray, z: int, cache: Path) -> np.ndarray:
    """Har nuqta (lon, lat) uchun balandlik (metr), Web Merkator plitkalaridan bilinear o'qiladi."""
    n = 2 ** z
    X = (lon + 180.0) / 360.0 * n * 256
    la = np.radians(np.clip(lat, -85.0, 85.0))
    Y = (1 - np.log(np.tan(np.pi / 4 + la / 2)) / np.pi) / 2 * n * 256
    tx0, tx1 = int(X.min() // 256), int(min(X.max(), n * 256 - 1) // 256)
    ty0, ty1 = int(max(Y.min(), 0) // 256), int(min(Y.max(), n * 256 - 1) // 256)
    mos = np.zeros(((ty1 - ty0 + 1) * 256 + 1, (tx1 - tx0 + 1) * 256 + 1), np.float32)
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            mos[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = _tile(cache, z, tx % n, ty)
    mos[-1, :] = mos[-2, :]; mos[:, -1] = mos[:, -2]
    x = np.clip(X - tx0 * 256, 0, mos.shape[1] - 2); y = np.clip(Y - ty0 * 256, 0, mos.shape[0] - 2)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = x - x0; fy = y - y0
    return ((mos[y0, x0] * (1 - fx) + mos[y0, x0 + 1] * fx) * (1 - fy)
            + (mos[y0 + 1, x0] * (1 - fx) + mos[y0 + 1, x0 + 1] * fx) * fy)


def _ramp(v: np.ndarray, stops) -> np.ndarray:
    xs = [s[0] for s in stops]
    out = np.zeros(v.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(v, xs, [s[1][c] for s in stops])
    return out


def _hex(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


LAND = [(-200, "#3d6a4a"), (0, "#3f6d49"), (250, "#557a4a"), (600, "#7c8452"), (1200, "#8f7a52"),
        (2000, "#86664c"), (3000, "#7f6a5e"), (4200, "#a39a92"), (5500, "#e9e6e1")]
SEA = [(-7000, "#0a2347"), (-3000, "#0e2f5d"), (-1000, "#14417a"), (-200, "#1a5291"), (-30, "#2265a8"), (0, "#2a71b5")]
LAKE = "#2f78bd"
SPACE = "#0a1631"


def _blur(E):
    """Plitka shovlari va shovqin bilinmasin: 3x3 o'rtacha."""
    P = np.pad(E, 1, mode="edge")
    return sum(P[1 + dy:P.shape[0] - 1 + dy, 1 + dx:P.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9


def hillshade(E, lon, lat, exag=2.5, az=315.0, alt=40.0):
    mx = np.hypot(np.gradient(lon, axis=1) * 111320 * np.cos(np.radians(lat)), np.gradient(lat, axis=1) * 110540)
    my = np.hypot(np.gradient(lon, axis=0) * 111320 * np.cos(np.radians(lat)), np.gradient(lat, axis=0) * 110540)
    dzdx = np.gradient(E, axis=1) / np.maximum(mx, 1) * exag
    dzdn = -np.gradient(E, axis=0) / np.maximum(my, 1) * exag   # qatorlar janubga qarab o'sadi
    nz = 1 / np.sqrt(dzdx ** 2 + dzdn ** 2 + 1)
    a, h = math.radians(az), math.radians(alt)
    L = (math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h))
    return np.clip((-dzdx * L[0] - dzdn * L[1] + L[2]) * nz, 0, 1)


def _mask(rings, W2, H2):
    m = Image.new("L", (W2, H2), 0)
    d = ImageDraw.Draw(m)
    for ring in rings:
        if len(ring) > 2:
            d.polygon(ring, fill=255)
    return (np.asarray(m, np.float32) / 255)[..., None]


def render(lon, lat, land_polys, lake_polys, z, cache: Path, out: Path, size, quality=78, exag=2.5, dark=0.82, outside=None):
    """lon, lat: chiqish rasmining har pikseli uchun (2x katta to'r).
    land_polys/lake_polys: [[(px, py), ...], ...] shu to'r koordinatalarida.
    outside: xarita chegarasidan tashqaridagi piksellar (dunyo xaritasining burchaklari) — fon rangida."""
    H2, W2 = lon.shape
    E = elevation(lon, lat, z, cache)
    E = _blur(E.astype(np.float32))
    land = _mask(land_polys, W2, H2)
    lake = _mask(lake_polys, W2, H2)
    hs = hillshade(E, lon, lat, exag)[..., None]
    lc = _ramp(E, [(e, _hex(c)) for e, c in LAND])
    lc = lc * (0.42 + 0.85 * hs)
    sc = _ramp(np.minimum(E, 0), [(e, _hex(c)) for e, c in SEA]) * (0.9 + 0.2 * hs)
    img = sc * (1 - land) + lc * land
    img = (img * (1 - lake) + np.array(_hex(LAKE), np.float32) * lake) * dark
    if outside is not None:
        img[outside] = _hex(SPACE)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").resize(size, Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    out.write_bytes(buf.getvalue())
    return len(buf.getvalue())
