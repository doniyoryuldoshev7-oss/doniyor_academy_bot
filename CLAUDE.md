# Doniyor Academy bot — loyiha qoidalari (Claude uchun)

## Foydalanuvchi va muloqot
- Egasi: Doniyor Yo'ldoshev, tarix o'qituvchisi. Dasturchi emas.
- **Javoblar har doim o'zbek tilida (lotin)** bo'lsin: tarjima qilish unga qiyin.
- Ko'p qadamli texnik ko'rsatmalar bermang. Ishni o'zingiz qiling (kod, tekshiruv, push, Railway'da tekshirish), unga natijani va kerak bo'lsa bitta aniq sinov qadamini ayting.
- Ishni boshlashdan oldin barcha holatlarni chuqur tahlil qiling. Qayta-qayta urinish va kamchilik qoldirmang.
- U ishni bosqichma-bosqich paketlarda qabul qiladi va har birini o'zi sinaydi.
- GitHub'ga push qilishdan oldin **har safar ruxsat so'rang**.
- Token va kalitlarni so'ramang va kodga yozmang: ular faqat Railway Variables'da.

## Deploy
- GitHub: `doniyoryuldoshev7-oss/doniyor_academy_bot`. Ishchi tarmoq **`master`**. (`main` tarmog'i eski, ishlatilmaydi.)
- Railway: loyiha `unique-cooperation`, servis `doniyor_academy_bot` (start: `python -u -m app`), `Postgres`. Rasm savollar uchun volume: `/app/app/question_images`. `master` ga push bo'lsa, o'zi deploy qiladi.
- Pushdan keyin Railway ulagichi orqali deploy holati va loglarini tekshiring.
- Foydalanuvchi o'z kompyuterida ham `.bat` + `patch_*.py` usulida o'zgarish kiritadi (`O_RNAT.bat`, `DEPLOY.bat` va h.k.). Ishni boshlashdan oldin `git pull` qiling.

## Arxitektura (qisqa)
- Python, aiogram 3, SQLAlchemy 2 async, PostgreSQL (lokal SQLite ham ishlaydi). Bot va veb-ilova (Telegram Mini App, aiohttp) bitta jarayonda.
- `app/__main__.py`: routerlar tartibi (`start.router` birinchi), middlewarelar, webhook.
- `app/handlers/`: bot ekranlari; `app/handlers/admin/`: admin panel.
- `app/handlers/royxat.py`: ro'yxatdan o'tish, ariza tekshiruvi va rad etish shablonlari, guruhlar paneli (`/guruhlar`). `start.py` oxirida `setup(router)` bilan ulanadi.
- Veb-ilova: `app/webapp*.py` (API) + `app/webui/*.js`. Yangi modul `webapp_oquvchi.py` dagi `MODULES` ro'yxatiga va `oquvchi.js` dagi yuklash ro'yxatiga qo'shiladi. Admin menyusi: `webui/admin.js`.
- Veb-ilova o'quvchi ekranlarining tarjimasi: `webui/til.js` dagi `DICT` (uz/ru/en). Botning o'zi faqat o'zbekcha; tanlangan til savollar tiliga ta'sir qiladi (`qlang.py`, `qtrans.py`).
- Baza migratsiyalari: `app/db.py` dagi `init_db()` (ALTER TABLE ... ). `royxat.py` o'z jadvalini (`reg_groups`) va `users.exam_goal` ustunini o'zi yaratadi.
- Fan va mavzular tartibi hamma joyda bitta: `app/tartib.py` (`skey`, `tkey`): fanlar sinf bo'yicha (5…11), bir sinfda katalogdagidek O'zbekiston tarixi, keyin Jahon tarixi, sinfsizlari oxirida; mavzular darslikdagi raqam bo'yicha, raqamsizlari oxirida qo'shilgan tartibda. Yangi ro'yxat qo'shsangiz, shu kalitlar bilan saralang.
- «📖 Faktlar» → «🧩 Interaktiv va testlar» (`services/tanlov.py`, `webapp_tanlov.py`, `webui/tanlov.js`): Claude har tasdiqlangan faktga interaktiv va testlarni tanlab qo'yadi (`tanlov`), egasi bitta ro'yxatda keraksiziga ❌ bosadi yoki «Boshqasini tanlash»da o'zi tanlaydi (egasi qarori, 2026-12-26), «Hammasini joylash» testlarni savollar bazasiga, interaktivlarni Karvon testiga (`karvon_savollar`) qo'shadi. To'plam ZIP (`tanlov.json`) bo'lib sahifadan yuklanadi: ombor ochiq, savollar kodga qo'shilmaydi. Joylangan mavzuda `assets/karvon` dagi savollar o'rniga bazadagilar chiqadi.
- «🛠 Yordamchi» (Admin panel ichida, faqat `SUPERADMIN_IDS`; `/yordamchi`): tayyor videoni YouTube / Instagram Reels'ga chiqarish va Academy savollaridan kanalga anonim viktorina. `handlers/yordamchi.py`, `webapp_yordamchi.py`, `webui/yordamchi.js`, mantiq `services/yordamchi.py` va `services/ijtimoiy.py`. Hammasi egasi tasdig'i bilan. Video saqlanmaydi: diskka olinib, chiqqach darhol o'chadi. 20 MB dan kattasi `services/katta_fayl.py` alohida jarayonida (Telethon) olinadi. Akkaunt kalitlari `yor_social_accounts` jadvalida, zaxira fayliga kirmaydi. Railway o'zgaruvchilari: `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `INSTAGRAM_CONFIG_ID`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `TG_API_ID`, `TG_API_HASH`. Bu yerda video yasash, AI post va eslatmalar yo'q (egasi qarori, 2026-12-23).
- Fayllarda qator oxirlari aralash (CRLF va LF): tahrirlaganda faylning mavjud uslubini saqlang.

## Doimiy qoidalar
- **Botdagi har bir funksiya veb-ilovada ham bo'lsin**, menyu tartibi bir xil (Profil, Sinov va imtihon, Mening xatolarim, Smart Takrorlash, Topshiriqlar). Har bir ichki ekranda orqaga tugmasi.
- Admin menyusi tuzilishini foydalanuvchi o'zi belgilaydi: menyuni o'zboshimchalik bilan o'zgartirmang.
- Statistika, bilim xaritasi, foizlar juda aniq bo'lsin.
- **Shaxsiy ma'lumot:** o'quvchidan telefon raqam so'ralmaydi va saqlanmaydi. Reytinglarda (bot, veb-ilova, imtihon) o'quvchi faqat o'z ismi, o'rni va balini ko'radi; guruh testi natijasi guruhda ismsiz, har kimga shaxsiy xabarda. Admin to'liq ro'yxatni ko'radi.
- Ro'yxatdan o'tish: ism, familiya, guruh (admin ro'yxatidan yoki o'zi yozadi), tarix qaysi imtihon uchun (Milliy sertifikat / Majburiy fanlar / Kasb imtihoni / o'z javobi). Rad etish xabarida «jazo» so'zi ishlatilmaydi: «Ustoz sizni tanib olishi uchun to'liq ma'lumotlaringiz kerak».
- Imtihon yopilgach, xatolar «Mening xatolarim», Smart Takrorlash va statistikaga tushadi. Savol va A–D variantlarni aralashtirish yoki bir xil tartib — istalgan vaqtda tanlanadi.
- Milliy sertifikat: 55 savollik fayldan 1–35 yopiq, 36–55 alohida yozma javobli savollar. Har savolda izoh va manba (talabaga ko'rsatiladi).

## Test savollari yozish qoidalari (master qoidalar)
- Savollar faqat berilgan darslikdan, bet-bet; sun'iy son chegarasi yo'q.
- Bitta aniq to'g'ri javob, ishonarli chalg'ituvchi variantlar, A/B/C/D muvozanatli.
- «Darslikka ko'ra» kabi iboralar ishlatilmaydi. To'g'ri javob oxirida `++` bilan belgilanadi.
- Asosiy format: Word. Oxirida qamrov tekshiruvi. Tugallanmagan ish «working copy» deb belgilanadi.
- Uch tilga tarjimada savol qiyinligi va tarixiy mazmun o'zgarmasin.
