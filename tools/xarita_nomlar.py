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
