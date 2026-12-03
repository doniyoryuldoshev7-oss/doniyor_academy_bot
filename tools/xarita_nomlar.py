"""Xarita o'yini: davlatlarning o'zbekcha nomlari (Natural Earth ADM0_A3 kodi bo'yicha).

Faqat shu ro'yxatdagi davlatlar so'raladi; qolganlari xaritada kulrang fon bo'lib turadi.
"""

DAVLATLAR = {
    # Osiyo
    "UZB": "O'zbekiston", "KAZ": "Qozog'iston", "KGZ": "Qirg'iziston", "TJK": "Tojikiston",
    "TKM": "Turkmaniston", "AFG": "Afg'oniston", "IRN": "Eron", "PAK": "Pokiston", "IND": "Hindiston",
    "CHN": "Xitoy", "MNG": "Mo'g'uliston", "RUS": "Rossiya", "JPN": "Yaponiya", "KOR": "Janubiy Koreya",
    "PRK": "Shimoliy Koreya", "VNM": "Vyetnam", "LAO": "Laos", "KHM": "Kambodja", "THA": "Tailand",
    "MMR": "Myanma", "BGD": "Bangladesh", "NPL": "Nepal", "BTN": "Butan", "LKA": "Shri-Lanka",
    "MYS": "Malayziya", "SGP": "Singapur", "IDN": "Indoneziya", "PHL": "Filippin", "BRN": "Bruney",
    "TLS": "Sharqiy Timor", "TUR": "Turkiya", "SYR": "Suriya", "IRQ": "Iroq", "SAU": "Saudiya Arabistoni",
    "YEM": "Yaman", "OMN": "Ummon", "ARE": "Birlashgan Arab Amirliklari", "QAT": "Qatar",
    "BHR": "Bahrayn", "KWT": "Quvayt", "JOR": "Iordaniya", "ISR": "Isroil", "PSX": "Falastin",
    "LBN": "Livan", "CYP": "Kipr", "GEO": "Gruziya", "ARM": "Armaniston", "AZE": "Ozarbayjon",
    "MDV": "Maldiv orollari",
    # Yevropa
    "GBR": "Buyuk Britaniya", "IRL": "Irlandiya", "FRA": "Fransiya", "ESP": "Ispaniya", "PRT": "Portugaliya",
    "DEU": "Germaniya", "ITA": "Italiya", "NLD": "Niderlandiya", "BEL": "Belgiya", "LUX": "Lyuksemburg",
    "CHE": "Shveytsariya", "AUT": "Avstriya", "POL": "Polsha", "CZE": "Chexiya", "SVK": "Slovakiya",
    "HUN": "Vengriya", "ROU": "Ruminiya", "BGR": "Bolgariya", "GRC": "Gretsiya", "SRB": "Serbiya",
    "HRV": "Xorvatiya", "SVN": "Sloveniya", "BIH": "Bosniya va Gertsegovina", "MNE": "Chernogoriya",
    "MKD": "Shimoliy Makedoniya", "ALB": "Albaniya", "UKR": "Ukraina", "BLR": "Belarus", "MDA": "Moldova",
    "LTU": "Litva", "LVA": "Latviya", "EST": "Estoniya", "FIN": "Finlandiya", "SWE": "Shvetsiya",
    "NOR": "Norvegiya", "DNK": "Daniya", "ISL": "Islandiya", "MLT": "Malta", "AND": "Andorra",
    "MCO": "Monako", "SMR": "San-Marino", "LIE": "Lixtenshteyn", "VAT": "Vatikan",
    # Afrika
    "EGY": "Misr", "LBY": "Liviya", "TUN": "Tunis", "DZA": "Jazoir", "MAR": "Marokash", "SDN": "Sudan",
    "SDS": "Janubiy Sudan", "ETH": "Efiopiya", "ERI": "Eritreya", "DJI": "Jibuti", "SOM": "Somali",
    "KEN": "Keniya", "UGA": "Uganda", "TZA": "Tanzaniya", "RWA": "Ruanda", "BDI": "Burundi",
    "COD": "Kongo Demokratik Respublikasi", "COG": "Kongo Respublikasi", "GAB": "Gabon",
    "GNQ": "Ekvatorial Gvineya", "CMR": "Kamerun", "CAF": "Markaziy Afrika Respublikasi", "TCD": "Chad",
    "NER": "Niger", "NGA": "Nigeriya", "BEN": "Benin", "TGO": "Togo", "GHA": "Gana", "CIV": "Kot-d'Ivuar",
    "BFA": "Burkina-Faso", "MLI": "Mali", "MRT": "Mavritaniya", "SEN": "Senegal", "GMB": "Gambiya",
    "GNB": "Gvineya-Bisau", "GIN": "Gvineya", "SLE": "Syerra-Leone", "LBR": "Liberiya", "AGO": "Angola",
    "ZMB": "Zambiya", "ZWE": "Zimbabve", "MWI": "Malavi", "MOZ": "Mozambik", "NAM": "Namibiya",
    "BWA": "Botsvana", "ZAF": "Janubiy Afrika Respublikasi", "LSO": "Lesoto", "SWZ": "Esvatini",
    "MDG": "Madagaskar", "COM": "Komor orollari", "MUS": "Mavrikiy", "SYC": "Seyshel orollari",
    "CPV": "Kabo-Verde", "STP": "San-Tome va Prinsipi",
    # Shimoliy va Markaziy Amerika
    "USA": "AQSH", "CAN": "Kanada", "MEX": "Meksika", "GTM": "Gvatemala", "BLZ": "Beliz",
    "HND": "Gonduras", "SLV": "Salvador", "NIC": "Nikaragua", "CRI": "Kosta-Rika", "PAN": "Panama",
    "CUB": "Kuba", "JAM": "Yamayka", "HTI": "Gaiti", "DOM": "Dominikan Respublikasi", "BHS": "Bagama orollari",
    "TTO": "Trinidad va Tobago", "BRB": "Barbados", "DMA": "Dominika", "GRD": "Grenada",
    "LCA": "Sent-Lyusiya", "VCT": "Sent-Vinsent va Grenadinlar", "KNA": "Sent-Kits va Nevis",
    "ATG": "Antigua va Barbuda",
    # Janubiy Amerika
    "BRA": "Braziliya", "ARG": "Argentina", "CHL": "Chili", "PER": "Peru", "COL": "Kolumbiya",
    "VEN": "Venesuela", "ECU": "Ekvador", "BOL": "Boliviya", "PRY": "Paragvay", "URY": "Urugvay",
    "GUY": "Gayana", "SUR": "Surinam",
    # Okeaniya
    "AUS": "Avstraliya", "NZL": "Yangi Zelandiya", "PNG": "Papua – Yangi Gvineya", "FJI": "Fiji",
    "SLB": "Solomon orollari", "VUT": "Vanuatu", "WSM": "Samoa", "TON": "Tonga", "KIR": "Kiribati",
    "FSM": "Mikroneziya", "MHL": "Marshall orollari", "PLW": "Palau", "NRU": "Nauru", "TUV": "Tuvalu",
}

# Bitta davlat bo'lib ko'rsatiladigan qismlar (Natural Earth ularni alohida beradi)
QOSHILADI = {"SOL": "SOM", "CYN": "CYP", "KAS": "IND"}

VILOYATLAR = {
    "UZ-QR": "Qoraqalpog'iston Respublikasi", "UZ-AN": "Andijon viloyati", "UZ-BU": "Buxoro viloyati",
    "UZ-FA": "Farg'ona viloyati", "UZ-JI": "Jizzax viloyati", "UZ-XO": "Xorazm viloyati",
    "UZ-NG": "Namangan viloyati", "UZ-NW": "Navoiy viloyati", "UZ-QA": "Qashqadaryo viloyati",
    "UZ-SA": "Samarqand viloyati", "UZ-SI": "Sirdaryo viloyati", "UZ-SU": "Surxondaryo viloyati",
    "UZ-TO": "Toshkent viloyati", "UZ-TK": "Toshkent shahri",
}

# Shaharlar: (nomi, uzunlik, kenglik). Natural Earth populated places asosida.
SHAHARLAR = [
    ("Toshkent", 69.2688, 41.3038), ("Samarqand", 66.9450, 39.6700), ("Buxoro", 64.4300, 39.7800),
    ("Xiva", 60.3557, 41.3911), ("Urganch", 60.6400, 41.5600), ("Nukus", 59.6150, 42.4700),
    ("Andijon", 72.3400, 40.7900), ("Namangan", 71.6700, 41.0000), ("Farg'ona", 71.7800, 40.3900),
    ("Qo'qon", 70.9400, 40.5404), ("Termiz", 67.2729, 37.2329), ("Qarshi", 65.8000, 38.8704),
    ("Shahrisabz", 66.8315, 39.0618), ("Navoiy", 65.3550, 40.1104), ("Jizzax", 67.8300, 40.1004),
    ("Guliston", 68.7907, 40.4957), ("Angren", 70.1549, 41.0304), ("Chirchiq", 69.5600, 41.4550),
    ("Olmaliq", 69.5950, 40.8504), ("Zarafshon", 64.2018, 41.5822), ("Kattaqo'rg'on", 66.2608, 39.9007),
    ("Denov", 67.8872, 38.2772), ("Mo'ynoq", 59.0214, 43.7683), ("Qo'ng'irot", 58.9000, 43.0704),
    ("Marg'ilon", 71.7246, 40.4724),
]

# ---------- Tarixiy xarita: IV–XIII asrlar (7-sinf O'zbekiston tarixi darsligi asosida) ----------
# Chegaralar TAXMINIY: darslikdagi tavsif (daryolar, tog'lar) bo'yicha soddalashtirib chizilgan.
# (nomi, izoh, [(uzunlik, kenglik), ...])
TARIX_VILOYATLAR = [
    ("Xorazm", "Amudaryoning quyi oqimi. Shaharlari: Kat, Gurganj, Xiva",
     [(58.5, 43.6), (59.5, 43.9), (60.6, 43.6), (61.6, 42.4), (61.9, 41.3), (61.2, 40.8), (60.2, 40.9), (59.2, 41.4), (58.6, 42.3)]),
    ("Sug'd", "Zarafshon va Qashqadaryo vohalari: Samarqand, Buxoro, Kesh",
     [(63.5, 39.6), (63.8, 40.1), (64.6, 40.35), (65.6, 40.3), (66.6, 40.2), (67.4, 40.0), (68.0, 39.6), (67.6, 39.2),
      (67.2, 38.85), (66.6, 38.6), (65.6, 38.5), (64.9, 38.7), (64.3, 39.1)]),
    ("Ustrushona", "Sug'd bilan Farg'ona oralig'idagi hudud",
     [(67.4, 40.0), (68.0, 40.6), (68.8, 40.6), (69.4, 40.3), (69.6, 39.9), (69.3, 39.5), (68.5, 39.3), (68.0, 39.6)]),
    ("Choch", "Toshkent vohasi: Chirchiq va Ohangaron havzalari",
     [(68.7, 40.9), (68.8, 41.5), (69.5, 42.1), (70.2, 41.9), (70.4, 41.3), (70.1, 40.85), (69.6, 40.65)]),
    ("Farg'ona", "Farg'ona vodiysi. Shaharlari: Koson, Axsikat, Quva",
     [(69.9, 40.3), (70.4, 40.95), (71.2, 41.25), (72.2, 41.5), (73.0, 41.4), (73.6, 40.9), (73.3, 40.4), (72.4, 40.0),
      (71.3, 39.9), (70.5, 40.0)]),
    ("Toxariston", "Shimolda Hisor tog'lari, janubda Hindikush. Poytaxti Balx",
     [(65.2, 37.8), (65.4, 37.9), (66.2, 38.3), (66.6, 38.55), (67.2, 38.8), (67.6, 39.15), (68.5, 39.1), (69.4, 39.05),
      (70.6, 38.9), (71.5, 38.4), (71.4, 37.3), (70.9, 36.3), (69.8, 35.6), (68.0, 35.2), (66.0, 35.3), (64.2, 35.4),
      (63.4, 35.9), (64.0, 36.8), (64.6, 37.4)]),
    ("Xuroson", "Marv, Nishopur va Hirot shaharlari joylashgan o'lka",
     [(55.8, 35.0), (56.4, 37.3), (58.3, 38.3), (60.4, 38.2), (61.5, 38.7), (62.6, 39.4), (63.6, 39.0), (64.5, 38.3),
      (65.2, 37.8), (64.6, 37.4), (64.0, 36.8), (63.4, 35.9), (62.8, 34.6), (60.5, 33.6), (57.5, 33.8)]),
    ("Yettisuv", "Balxash ko'lidan janubdagi o'lka. Bolasog'un shahri shu yerda",
     [(73.0, 42.6), (74.5, 43.4), (76.0, 44.6), (78.5, 45.5), (80.0, 45.0), (80.0, 42.8), (78.5, 42.2), (76.5, 42.2), (74.5, 42.3)]),
]

# (nomi, izoh, uzunlik, kenglik)
TARIX_SHAHARLAR = [
    ("Samarqand", "Sug'dning poytaxti, qadimgi qismi — Afrosiyob", 66.98, 39.67),
    ("Buxoro", "Sug'd, Zarafshon vohasi", 64.42, 39.77),
    ("Panjikent", "Hozirgi Tojikiston", 67.61, 39.49),
    ("Kesh", "Hozirgi Shahrisabz", 66.83, 39.06),
    ("Nasaf", "Hozirgi Qarshi", 65.80, 38.87),
    ("Termiz", "Hozirgi Surxondaryo viloyati", 67.27, 37.23),
    ("Balx", "Toxariston poytaxti, hozirgi Afg'oniston", 66.90, 36.76),
    ("Marv", "Xuroson, hozirgi Turkmaniston", 61.84, 37.66),
    ("Nishopur", "Xuroson, hozirgi Eron", 58.80, 36.21),
    ("Hirot", "Xuroson, hozirgi Afg'oniston", 62.20, 34.35),
    ("Amul", "Amudaryo bo'yida, hozirgi Turkmanobod", 63.58, 39.08),
    ("Kat", "Xorazm, hozirgi Beruniy shahri yonida", 60.75, 41.69),
    ("Gurganj", "Xorazm, hozirgi Ko'hna Urganch", 59.15, 42.33),
    ("Xiva", "Xorazm", 60.36, 41.38),
    ("Binkat", "Choch poytaxti, hozirgi Toshkent", 69.27, 41.31),
    ("Isfijob", "Hozirgi Sayram (Qozog'iston)", 69.77, 42.30),
    ("O'tror", "Forob, hozirgi Qozog'iston", 68.30, 42.85),
    ("Taroz", "Hozirgi Qozog'iston", 71.37, 42.90),
    ("Axsikat", "Farg'ona, hozirgi Namangan viloyati", 71.53, 40.88),
    ("Quva", "Farg'ona, hozirgi Farg'ona viloyati", 72.08, 40.52),
    ("O'zgand", "Farg'ona sharqi, hozirgi Qirg'iziston", 73.30, 40.77),
    ("Bolasog'un", "Yettisuv, hozirgi Qirg'iziston", 75.25, 42.75),
    ("G'azna", "Hozirgi Afg'oniston", 68.42, 33.55),
]

# ---------- Davlatlar xaritasi: har davr alohida qatlam ----------
# Chegaralar TAXMINIY (7-sinf darsligidagi tavsif va umumiy tarixiy xaritalar asosida).
# davr: (kalit, nomi, ko'rinish (lon0, lon1, lat0, lat1))
DAVRLAR = [
    ("x", "X asr", (44, 90, 25, 50)),
    ("xi", "XI asr boshi", (44, 90, 25, 50)),
    ("xiii", "XIII asr boshi", (34, 92, 23, 50)),
    ("xix", "XIX asr o'rtasi", (51, 80, 35, 47)),
]
# (davr, nomi, izoh, [(uzunlik, kenglik), ...])
DAVLAT_HUDUDLARI = [
    ("x", "Somoniylar", "Poytaxti Buxoro. Movarounnahr va Xurosonni birlashtirgan",
     [(50.0, 36.0), (51.5, 36.8), (53.5, 37.0), (55.5, 38.3), (57.0, 40.0), (57.8, 42.0), (58.5, 43.4), (59.5, 43.6),
      (60.5, 43.5), (61.5, 42.5), (62.5, 42.0), (64.5, 41.5), (66.5, 41.5), (68.0, 42.6), (69.3, 43.1), (71.5, 43.2),
      (72.6, 42.6), (72.4, 41.8), (73.6, 41.2), (73.6, 40.2), (72.5, 39.6), (71.5, 39.0), (71.5, 37.3), (70.5, 36.0),
      (69.5, 34.5), (69.0, 32.5), (66.5, 31.0), (63.0, 30.5), (61.5, 30.8), (60.0, 29.5), (58.0, 30.5), (56.5, 32.0),
      (54.5, 33.5), (51.5, 34.0), (50.0, 35.0)]),
    ("x", "O'g'uzlar davlati", "Sirdaryo quyi oqimi va Orol bo'yi. Poytaxti Yangikent",
     [(52.5, 44.3), (53.5, 46.8), (57.0, 48.0), (61.0, 48.2), (64.5, 47.5), (67.5, 46.0), (69.0, 44.5), (69.0, 43.4),
      (67.8, 43.0), (66.3, 43.8), (64.5, 44.2), (62.5, 44.3), (60.5, 44.2), (58.3, 43.9), (56.0, 43.5), (53.5, 43.6)]),
    ("x", "Qoraxoniylar", "Tyan-Shan va Yettisuvni egallagan, Qoshg'ar atrofi",
     [(73.0, 42.5), (73.8, 43.8), (75.5, 45.3), (78.0, 46.5), (80.5, 46.0), (82.5, 44.5), (84.0, 42.5), (86.0, 40.5),
      (86.0, 38.5), (82.0, 37.5), (79.0, 37.0), (76.5, 37.5), (74.5, 38.5), (74.0, 39.6), (74.0, 40.6), (73.9, 41.5)]),

    ("xi", "Qoraxoniylar", "Qoshg'ardan Amudaryogacha",
     [(62.5, 40.5), (63.8, 41.8), (66.0, 42.2), (68.0, 43.3), (70.0, 43.8), (72.5, 43.6), (74.0, 44.5), (75.5, 45.5),
      (78.0, 46.6), (80.5, 46.0), (82.5, 44.5), (84.0, 42.5), (86.0, 40.5), (86.0, 38.5), (82.0, 37.5), (79.0, 36.8),
      (76.5, 37.3), (74.5, 38.0), (72.5, 38.3), (71.0, 37.5), (69.5, 37.1), (68.3, 37.1), (67.3, 37.2), (66.3, 37.5),
      (65.2, 37.9), (64.4, 38.6), (63.6, 39.1), (62.8, 39.8)]),
    ("xi", "G'aznaviylar", "Shimoliy Hindistondan Kaspiy dengizi janubigacha. Poytaxti G'azna",
     [(50.5, 35.5), (51.5, 36.7), (54.0, 37.2), (56.0, 38.0), (58.5, 38.3), (61.0, 38.6), (62.5, 39.6), (62.8, 39.8),
      (63.6, 39.1), (64.4, 38.6), (65.2, 37.9), (66.3, 37.5), (67.3, 37.2), (68.3, 37.1), (69.5, 37.1), (71.0, 37.5),
      (72.0, 36.6), (73.5, 35.3), (74.5, 34.0), (75.5, 32.5), (76.5, 31.0), (75.0, 29.5), (72.0, 28.0), (69.5, 27.0),
      (68.0, 28.5), (66.5, 29.5), (63.5, 29.0), (61.0, 29.0), (58.5, 30.5), (56.5, 32.0), (54.0, 33.5), (51.5, 34.5)]),
    ("xi", "Xorazm (Ma'muniylar)", "Amudaryoning quyi oqimi. Poytaxti Gurganj",
     [(58.5, 43.6), (59.5, 43.9), (60.6, 43.6), (61.6, 42.4), (62.4, 41.4), (62.3, 40.6), (61.5, 40.6), (60.2, 40.9),
      (59.2, 41.4), (58.6, 42.3)]),

    ("xiii", "Xorazmshohlar", "Ozarbayjon, Eron, Xurosondan Hindistongacha. Movarounnahr ham tarkibida",
     [(44.6, 38.8), (46.5, 39.5), (48.5, 39.4), (49.3, 38.0), (50.5, 37.0), (53.0, 37.0), (53.6, 39.0), (54.5, 41.5),
      (56.0, 43.0), (58.5, 44.5), (61.5, 45.7), (64.5, 45.0), (67.5, 44.3), (68.8, 43.3), (69.9, 42.5), (71.0, 42.0),
      (71.5, 41.0), (72.5, 40.4), (71.5, 39.6), (70.5, 39.0), (71.5, 37.5), (72.5, 36.5), (73.5, 35.5), (72.5, 34.0),
      (71.5, 33.0), (71.0, 31.0), (69.0, 29.0), (66.0, 27.5), (62.0, 26.0), (58.0, 25.5), (56.5, 27.0), (54.0, 27.0),
      (52.0, 28.0), (50.5, 30.0), (48.5, 31.5), (47.5, 33.5), (46.0, 35.0), (45.0, 36.5)]),
    ("xiii", "Qoraxitoylar", "Yettisuv va Sharqiy Turkiston",
     [(70.0, 43.3), (71.2, 42.3), (72.0, 41.3), (73.0, 40.6), (73.6, 39.6), (74.5, 38.5), (76.5, 37.3), (79.0, 36.8),
      (82.0, 37.5), (86.0, 38.5), (88.5, 40.5), (89.0, 42.5), (87.5, 44.5), (84.0, 46.5), (80.0, 47.0), (76.0, 46.5),
      (73.5, 44.5)]),
    ("xiii", "Abbosiylar xalifaligi", "Poytaxti Bag'dod",
     [(42.2, 35.0), (44.0, 35.5), (45.5, 35.0), (46.0, 34.0), (47.5, 33.5), (48.5, 31.5), (49.0, 30.0), (48.0, 29.5),
      (46.5, 29.5), (44.5, 30.5), (42.5, 31.5), (42.2, 33.0)]),

    ("xix", "Xiva xonligi", "Poytaxti Xiva",
     [(53.0, 42.0), (54.0, 44.5), (56.0, 45.0), (58.0, 44.5), (59.5, 44.0), (61.0, 43.5), (61.8, 42.3), (62.3, 41.0),
      (62.0, 40.3), (60.5, 39.5), (58.5, 39.3), (56.0, 39.3), (54.0, 40.0), (53.0, 40.5)]),
    ("xix", "Buxoro amirligi", "Poytaxti Buxoro",
     [(62.3, 41.0), (63.5, 42.0), (65.0, 42.2), (66.5, 41.2), (67.8, 40.6), (68.6, 40.2), (69.2, 39.7), (69.6, 39.0),
      (70.8, 38.6), (71.3, 37.9), (70.5, 37.4), (69.5, 37.2), (68.3, 37.1), (67.3, 37.2), (66.3, 37.4), (65.2, 37.85),
      (64.3, 38.5), (63.5, 39.0), (62.6, 39.6), (62.0, 40.3)]),
    ("xix", "Qo'qon xonligi", "Poytaxti Qo'qon",
     [(68.6, 40.2), (69.2, 39.7), (69.6, 39.0), (70.8, 38.6), (72.5, 38.8), (73.6, 38.6), (74.0, 39.4), (75.5, 40.0),
      (76.5, 40.5), (77.8, 41.3), (78.4, 42.2), (76.5, 42.9), (74.5, 43.2), (72.0, 43.4), (70.0, 43.6), (68.5, 44.1),
      (67.0, 44.8), (65.8, 45.3), (64.9, 45.2), (65.3, 44.4), (66.5, 43.4), (67.5, 42.2), (68.0, 41.3), (67.8, 40.6)]),
]
