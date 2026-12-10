"""Shaxs/Davlat o'yini: davlat kartalari uchun xarita (bitta umumiy asos + har davlat hududi).

Chegaralar TAXMINIY: darslikdagi tavsif asosida qo'lda chizilgan, so'ng xarita_build.py dagi kabi
silliqlanib, dengiz va ko'llar bo'yicha kesiladi. Manba: Natural Earth (public domain).
Kerak: pip install shapely numpy
Ishlatish: python tools/shaxs_xarita.py <natural_earth_geojson_papka>
Natija: app/assets/shaxs/_xarita.json  (kalit = karta nomi, app/assets/shaxs/<kitob>.json dagi «nom»)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import xarita_build as xb  # noqa: E402
from shapely.affinity import scale  # noqa: E402
from shapely.geometry import Polygon, box, shape  # noqa: E402
from shapely.ops import polylabel, unary_union  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "app" / "assets" / "shaxs" / "_xarita.json"
FRAME = (15.0, 125.0, 15.0, 62.0)   # lon0, lon1, lat0, lat1
LAT0 = 40.0
RIVERS = xb.RIVERS | {"Volga", "Ural", "Irtysh", "Tobol", "Ob", "Indus", "Ganges", "Tigris", "Euphrates", "Nile",
                      "Kama", "Ishim", "Tarim", "Huang", "Yangtze", "Danube", "Don"}

# karta nomi -> hudud tarkibi (TAXMINIY). Hozirgi ma'muriy birliklardan yig'iladi, shunda chegara tog' va daryolar
# bo'ylab tabiiy chiqadi. Yozuv: "UZB:Bukhoro" (Natural Earth admin-1 nomi), "AZE:*" (butun davlat),
# ("KAZ:Qyzylorda", (lon0, lon1, lat0, lat1)) — viloyatning faqat shu to'rtburchakdagi qismi.
UZ_VODIY = ["UZB:Ferghana", "UZB:Namangan", "UZB:Andijon"]
MOVAROUNNAHR = ["UZB:Bukhoro", "UZB:Navoi", "UZB:Samarkand", "UZB:Kashkadarya", "UZB:Surkhandarya", "UZB:Jizzakh",
                "TJK:Tadzhikistan Territories", "TJK:Dushanbe", "TJK:Khatlon", "TKM:Chardzhou"]
AFG_SHIMOL = ["AFG:Balkh", "AFG:Jawzjan", "AFG:Faryab", "AFG:Sari Pul", "AFG:Samangan", "AFG:Kunduz", "AFG:Takhar"]
KGZ_JANUB = ["KGZ:Osh", "KGZ:Jalal-Abad", "KGZ:Batken"]
HUDUDLAR = {
    # 9-sinf 7-bet: Yoyiq (Ural) daryosidan Balxash ko'ligacha, Sirdaryo quyi oqimidan Tobol va Irtishgacha
    "Abulxayrxon davlati": [("KAZ:West Kazakhstan", (51, 56, 46, 52)), "KAZ:Aqtöbe", "KAZ:Qostanay", "KAZ:North Kazakhstan",
                            "KAZ:Aqmola", "KAZ:Astana", ("KAZ:Qaraghandy", (60, 75.5, 43, 56)), "KAZ:Qyzylorda",
                            ("KAZ:South Kazakhstan", (60, 72, 43.6, 50)), ("KAZ:Pavlodar", (70, 77.5, 50, 56)),
                            "RUS:Kurgan", ("RUS:Tyumen'", (60, 72, 55, 58)), ("RUS:Omsk", (70, 76, 53, 57))],
    "Qozoq xonligi": ["KAZ:Almaty", "KAZ:Almaty City", "KAZ:Zhambyl", "KAZ:South Kazakhstan", "KAZ:Qyzylorda", "KAZ:Qaraghandy",
                      "KAZ:Aqmola", "KAZ:Astana", "KAZ:Aqtöbe", "KAZ:Qostanay", "KAZ:Pavlodar", "KAZ:North Kazakhstan",
                      ("KAZ:East Kazakhstan", (75, 83, 45, 52)), "KGZ:Chuy", "KGZ:Bishkek", "KGZ:Talas"],
    # Movarounnahr, Toshkent, Farg'ona, Balx
    "Shayboniylar davlati (Buxoro xonligi)": MOVAROUNNAHR + ["UZB:Tashkent", "UZB:Sirdaryo", "TJK:Leninabad"] + UZ_VODIY
                                             + KGZ_JANUB + AFG_SHIMOL,
    "Ashtarxoniylar davlati": MOVAROUNNAHR + ["UZB:Sirdaryo", "TJK:Leninabad"] + UZ_VODIY + KGZ_JANUB + AFG_SHIMOL
                              + ["AFG:Badakhshan"],
    "Buxoro amirligi (mang'itlar)": MOVAROUNNAHR + [("TJK:Leninabad", (67, 69.3, 39, 40.5)), ("TJK:Gorno-Badakhshan", (70, 72, 36, 39.5))],
    "Safaviylar davlati": ["IRN:*", "AZE:*", "ARM:*", "AFG:Hirat", "AFG:Farah", "AFG:Nimroz", ("IRQ:Baghdad", (43, 46, 32, 34.5))],
    "Qojarlar": ["IRN:*"],
    "Usmonli sultonligi": ["TUR:*", "GRC:*", "BGR:*", "MKD:*", "ALB:*", "SRB:*", "KOS:*", "BIH:*", "MNE:*", "SYR:*", "LBN:*",
                           "ISR:*", "PSX:*", "JOR:*", "IRQ:*", "EGY:*", "CYP:*", ("ROU:*", (27, 30, 43.5, 45.5)),
                           ("SAU:*", (34, 41.5, 18, 30)), ("HUN:*", (16, 22, 45.7, 47.6))],
    "Sibir xonligi": [("RUS:Tyumen'", (62, 74, 55, 60)), "RUS:Kurgan", ("RUS:Omsk", (70, 76, 55, 59))],
    "Boburiylar davlati": ["PAK:*", "BGD:*", "IND:Punjab", "IND:Haryana", "IND:Delhi", "IND:Chandigarh", "IND:Uttar Pradesh",
                           "IND:Uttarakhand", "IND:Himachal Pradesh", "IND:Jammu and Kashmir", "IND:Rajasthan", "IND:Gujarat",
                           "IND:Madhya Pradesh", "IND:Bihar", "IND:Jharkhand", "IND:West Bengal",
                           "AFG:Kabul", "AFG:Kapisa", "AFG:Parwan", "AFG:Logar", "AFG:Wardak", "AFG:Ghazni", "AFG:Laghman",
                           "AFG:Nangarhar", "AFG:Kunar", "AFG:Paktya", "AFG:Khost", "AFG:Kandahar"],
    "Ashtarxon xonligi": ["RUS:Astrakhan'", ("RUS:Kalmyk", ((45.3, 45.7), (45.0, 46.8), (46.0, 47.6), (47.2, 47.0), (47.0, 45.8)))],
    "Qozon xonligi": ["RUS:Tatarstan", "RUS:Chuvash", "RUS:Mariy-El", ("RUS:Udmurt", (51, 54.5, 56, 57.5))],
    # 9-sinf 90-bet: Xorazmda
    "Arabshohiylar sulolasi (Xiva xonligi)": ["UZB:Khorezm", "TKM:Tashauz",
                                              ("UZB:Karakalpakstan", ((56, 41.3), (57.5, 42.6), (58.8, 43.1), (60.3, 42.9), (61.5, 42.0), (61.6, 41.0))),
                                              ("TKM:Balkan", ((54.6, 41.9), (56.5, 41.6), (58, 40.8), (57.2, 39.6), (55.5, 39.2), (54.3, 39.9)))],
    "Qo'ng'irotlar sulolasi (Xiva)": ["UZB:Khorezm", "TKM:Tashauz",
                                      ("UZB:Karakalpakstan", ((56, 41.3), (56.5, 43.5), (58.2, 44.8), (60.5, 44.6), (61.8, 43.3), (62, 41.5))),
                                      ("TKM:Balkan", ((54.4, 42.0), (56.5, 41.6), (58, 40.8), (57.2, 39.3), (55.3, 38.9), (54.0, 39.8)))],
    # 9-sinf 121-bet: Xiva xonligining shimolida
    "Orol (Aran) davlati": [("UZB:Karakalpakstan", ((58.0, 43.4), (58.6, 44.6), (59.8, 45.0), (61.0, 44.4), (61.2, 43.4), (60.2, 42.8), (58.9, 42.8)))],
    # 9-sinf 122-bet: Sirdaryo bo'yida
    "Qoraqalpoqlar davlati (1714)": [("KAZ:Qyzylorda", ((61.0, 45.4), (62.0, 46.4), (64.0, 46.6), (66.2, 45.8), (66.8, 44.8), (65.6, 44.2), (63.5, 44.6), (61.6, 44.7)))],
    "Jung'or xonligi": ["MNG:Bayan-Ölgiy", "MNG:Hovd", "MNG:Uvs", "MNG:Govi-Altay", "MNG:Dzavhan", ("CHN:Xinjiang", (73, 96, 42.6, 50)),
                        ("KAZ:East Kazakhstan", (78, 87, 46, 51)), ("KAZ:Almaty", (76, 83, 44.3, 47))],
    "No'g'ay xonligi": [("RUS:Astrakhan'", (46.2, 49, 45.5, 49)), ("RUS:Volgograd", (45.5, 47.5, 48, 51)),
                        ("RUS:Saratov", (46.5, 51, 50.5, 52.5)), "RUS:Orenburg", ("RUS:Bashkortostan", (54, 59, 51, 54)),
                        "KAZ:West Kazakhstan", "KAZ:Atyrau", ("KAZ:Aqtöbe", (54, 59, 46, 51.5))],
    "Kichik juz": ["KAZ:West Kazakhstan", "KAZ:Atyrau", "KAZ:Aqtöbe", "KAZ:Mangghystau", ("KAZ:Qyzylorda", (59, 62.5, 44, 47.5))],
    # 9-sinf 142-, 145-, 150-bet: Farg'ona vodiysi, Toshkent, Turkiston, Qorategin, Qipchoq dashti yerlarining bir qismi
    "Qo'qon xonligi": UZ_VODIY + KGZ_JANUB + ["UZB:Tashkent", "UZB:Sirdaryo", ("TJK:Leninabad", (68.8, 71, 39.5, 41.5)),
                       ("TJK:Tadzhikistan Territories", (69.8, 74, 38.3, 39.8)), "KGZ:Naryn", "KGZ:Chuy", "KGZ:Bishkek", "KGZ:Talas",
                       "KGZ:Ysyk-Köl", "KAZ:South Kazakhstan", "KAZ:Zhambyl", ("KAZ:Almaty", (74, 79, 42.5, 45)), "KAZ:Almaty City"],
    # 9-sinf 144-bet: Sharqiy Turkiston hokimlari
    "Xo'jagon sulolasi": [("CHN:Xinjiang", ((73, 39), (74, 41), (76, 41.3), (78, 41.8), (80, 42.3), (82.5, 42.6), (86, 42.3),
                                            (88.5, 41.5), (89.5, 39.5), (88, 37), (84, 35.5), (80, 35.3), (77, 35.6), (74.5, 37)))],
    "Xitoy (Chin hukumati)": ["CHN:*", "MNG:*", "TWN:*"],
}


def _admin(src):
    by1, by0 = {}, {}
    for f in xb.load("ne_10m_admin_1_states_provinces"):
        p = f["properties"]
        if not p.get("name"):
            continue
        g = shape(f["geometry"]).buffer(0)
        k = f"{p['adm0_a3']}:{p['name']}"
        by1[k] = unary_union([by1[k], g]) if k in by1 else g
    for f in xb.load("ne_10m_admin_0_countries"):
        p = f["properties"]
        by0[p["ADM0_A3"]] = shape(f["geometry"]).buffer(0)
        by0.setdefault(p.get("ISO_A3") or "", by0[p["ADM0_A3"]])
    return by1, by0


def compose(parts, by1, by0, name):
    gs = []
    for it in parts:
        key, clip = (it, None) if isinstance(it, str) else it
        a3, nm = key.split(":", 1)
        g = by0.get(a3) if nm == "*" else by1.get(key)
        if g is None:
            raise SystemExit(f"{name}: «{key}» topilmadi")
        if clip:
            g = g.intersection(box(clip[0], clip[2], clip[1], clip[3]) if len(clip) == 4 and not isinstance(clip[0], tuple)
                               else Polygon(xb.chaikin(list(clip), 2)))
        gs.append(g)
    G = unary_union(gs).buffer(0.12).buffer(-0.12)     # ichki chiziqlar va tirqishlar yo'qoladi
    G = G.buffer(-0.25).buffer(0.25)                    # kesilgan to'rtburchak burchaklari yumshaydi
    ps = [g for g in getattr(G, "geoms", [G]) if g.geom_type == "Polygon"]
    big = max((g.area for g in ps), default=0)
    G = unary_union([Polygon(g.exterior) for g in ps if g.area >= max(0.3, big * 0.06)])
    return G.simplify(0.02)                             # anklavlar (teshiklar) yopiladi; ko'llar keyin quruqlik bilan kesiladi


def main(src: str) -> None:
    xb.SRC = Path(src)
    lo0, lo1, la0, la1 = FRAME
    k, H, (mx, my, s), fwd, to_map = xb.hist_base(LAT0, lo0, lo1, la0, la1, 1000)
    lk = xb.old_waters(lo0, lo1, la0, la1, {"Issyk-Kul", "Lake Balkhash", "Lake Baikal"})
    land = xb.hist_land(lo0, lo1, la0, la1, k, lk)
    by1, by0 = _admin(src)
    items = {}
    for name, parts in HUDUDLAR.items():
        R = scale(compose(parts, by1, by0, name), xfact=k, yfact=1, origin=(0, 0)).intersection(land)
        main_part = max(getattr(R, "geoms", [R]), key=lambda g: g.area)
        c = polylabel(main_part, tolerance=0.02)
        lx, ly = to_map(c.x, c.y)
        b0, b1, b2, b3 = R.bounds
        x0, y0 = to_map(b0, b3); x1, y1 = to_map(b2, b1)
        w, h = x1 - x0, y1 - y0
        side = max(w, h * 1.6, 70) * 1.5            # kartada 16:10 ko'rinish, atrofi ham ko'rinsin
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        vb = [cx - side / 2, cy - side / 1.6 / 2, side, side / 1.6]
        items[name] = {"d": xb.shp_path(R, to_map, 0.2, 0.3), "lx": round(lx, 1), "ly": round(ly, 1),
                       "vb": [round(v, 1) for v in vb]}
    uz = scale(by0["UZB"], xfact=k, yfact=1, origin=(0, 0))
    data = {"w": 1000, "h": H, "uz": xb.shp_path(uz, to_map, 0.3, 0.5), "land": xb.shp_path(land, to_map, 0.3, 1.5),
            "water": "".join(xb.path(g, fwd, 0.15, 0.05) for g in lk),
            "rivers": xb.rivers_in(lo0, lo1, la0, la1, RIVERS, fwd),
            "note": "Chegaralar taxminiy, darslikdagi tavsif asosida chizilgan.", "items": items}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.name}: {len(items)} davlat, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
