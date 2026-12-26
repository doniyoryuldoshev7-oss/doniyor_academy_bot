/* Veb-ilova: Saralash → 📖 Faktlar. Chapda fakt, o'ngda darslikning o'sha beti (fakt joyi belgilangan).
   Matn joyida tahrirlanadi. ✅ Qolsin / ✏️ Tuzatilsin / 🗑 Olib tashlansin; tushib qolgan fakt shu yerda qo'shiladi.
   Savollar faqat tasdiqlangan faktlardan tuziladi (server: webapp_faktlar.py, services/faktlar.py).
   Umumiy qismlar saralash.js dan olinadi (OQ.srKit). */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.faktlar) return;
  const { wait, good } = OQ.u;
  const K = () => OQ.srKit;
  const DARAJA = { A: ["Asosiy", "b"], Q: ["Qo'shimcha", "f-q"], S: ["⚠️ Shubhali", "f-s"] };
  const holat = (f) => (!f.baho ? "" : f.baho === "o" ? "o" : f.tasdiq ? (f.tuzatma ? "t" : "q") : "k");
  const HOLAT = { "": "Hali ko'rilmagan", q: "✅ Qoldi", t: "✏️ Siz tuzatdingiz, tasdiqlangan", k: "⏳ Claude tuzatadi", o: "🗑 Olib tashlangan" };
  const drafts = new Map(); /* fakt id → {matn, izoh}: saqlanmagan yozuv boshqa faktga o'tganda yo'qolmaydi */
  let busy = false;
  let zoom = false;
  let uyga = null; /* mavzular ro'yxatidan orqaga qaytish joyi */
  let tanlov = null; /* ochilgan mavzuda qolip va test tanlash holati (bo'lsa) */

  const st = document.createElement("style");
  st.textContent = `
    #app:has(.fk) .x { float:left; margin:0 12px 0 0 !important; }
    #app:has(.fk) h1 { font-size:20px !important; margin:0; }
    .fk { clear:both; padding-top:10px; display:grid; gap:16px; }
    .fk .btn { margin-top:0; }
    .fk-top { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
    .fk-top b { font-size:19px; }
    .fk .tag.f-q { background:#ffffff12; color:var(--h); } .fk .tag.f-s { background:#ffb84a22; color:var(--o); }
    .fk .tag.f-im { background:#ff6b7822; color:#ff98a2; }
    .fk textarea.fk-matn { font-size:18px !important; line-height:1.45; font-weight:600; margin:10px 0; }
    .fk-b { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin:0 0 10px; }
    .fk-b .btn { padding:10px 6px; font-size:15px; }
    .fk-b .btn.on { background:var(--g); color:#06210f; } .fk-b .btn.on.f-t { background:var(--o); color:#2b1a00; } .fk-b .btn.on.f-o { background:var(--r); color:#2a0509; }
    .fk-q { border-left:3px solid var(--o); padding:4px 0 4px 12px; margin:10px 0; }
    .fk-im { margin:10px 0; } .fk-im summary { cursor:pointer; font-weight:700; padding:6px 0; }
    .fk-im section { max-height:32vh; overflow:auto; } .fk-im div { padding:8px 0; border-top:1px solid var(--line); }
    .fk-n { display:flex; flex-wrap:wrap; gap:5px; align-items:center; margin-top:12px; }
    .fk-n span { color:var(--h); font-size:12.5px; margin:0 2px 0 6px; }
    .fk-n button { width:32px; height:32px; border-radius:9px; border:1.5px solid var(--line2); background:transparent; color:var(--t); font:700 13px inherit; cursor:pointer; padding:0; }
    .fk-n .f-q { background:#2fd38c33; border-color:var(--g); } .fk-n .f-t { background:#ffb84a33; border-color:var(--o); }
    .fk-n .f-k { border-color:var(--o); border-style:dashed; } .fk-n .f-o { background:#ff6b7833; border-color:var(--r); text-decoration:line-through; }
    .fk-n .cur { box-shadow:0 0 0 3px var(--b); }
    .fk-add { display:flex; gap:8px; align-items:flex-end; margin-top:12px; } .fk-add textarea { flex:1; margin:0; } .fk-add .btn { flex:none; }
    .fk-kitob { height:70vh; overflow:auto; border-radius:14px; border:1px solid var(--line2); background:#fff; }
    .fk-kitob.yoq { height:auto; background:transparent; padding:14px; }
    .fk-betlar { display:flex; } .fk-bet { position:relative; flex:1 1 0; min-width:0; cursor:zoom-in; }
    .fk-kitob.zoom .fk-betlar { width:170%; } .fk-kitob.zoom .fk-bet { cursor:zoom-out; }
    .fk-bet img { display:block; width:100%; }
    .fk-bet i { position:absolute; background:#ffd60066; mix-blend-mode:multiply; border-radius:3px; box-shadow:0 0 0 2px #ffb30055; pointer-events:none; }
    @media (min-width:900px) {
      body.sr-wide #app:has(.fk) { max-width:1720px; padding-top:10px; padding-bottom:10px; }
      .fk { grid-template-columns:minmax(0,1fr) minmax(0,1fr); align-items:start; }
      body.sr-wide #app .fk textarea.fk-matn { font-size:22px !important; }
      body.sr-wide #app .fk .fk-b .btn { font-size:17px; min-height:54px; }
      .fk-kitob { height:calc(100vh - 88px); min-height:420px; position:sticky; top:10px; }
    }`;
  document.head.appendChild(st);

  /* ---------- darsliklar va mavzular ---------- */
  async function home(back) {
    const { S, row } = K();
    uyga = back;
    wait();
    let d;
    try { d = await api("/api/sr/f/home"); } catch (e) { toast(e.message); return back(); }
    const again = () => home(back);
    const nodes = [];
    if (!d.kitoblar.length) nodes.push(el("div", { class: "glass" }, el("b", {}, "Hali fakt yuklanmagan"),
      el("div", { class: "hint" }, "Claude bergan ZIP faylni quyidagi tugma bilan yuklang.")));
    for (const k of d.kitoblar) {
      nodes.push(el("h2", { style: "margin:18px 0 4px" }, k.nom));
      for (const m of k.mavzular) nodes.push(row(m.nom, (m.qoldi ? `${m.qoldi} ta fakt ko'rilmagan · jami ${m.jami}` : `✅ Hammasi ko'rildi · jami ${m.jami}`) +
        (!m.tanlov ? "" : m.tanlov.joylangan ? " · 🧩 Academy'ga joylangan" : ` · 🧩 qolip va test: ${m.tanlov.tanlandi} / ${m.tanlov.jami}`), () => mavzu(m.id, again, m.tanlov)));
    }
    const inp = el("input", { type: "file", accept: ".zip,application/zip", style: "display:none", onchange: () => inp.files[0] && yukla(inp.files[0], again) });
    nodes.push(inp, el("div", { style: "margin-top:16px" }, K().btn("alt small", "📥 Fakt faylini yuklash (ZIP)", () => inp.click())));
    S("📖 Faktlar", d.kitoblar.length ? "Savollar faqat siz tasdiqlagan faktlardan tuziladi" : null, back, ...nodes);
  }

  async function yukla(file, again) {
    if (busy) return; busy = true;
    toast("⏳ Yuklanmoqda…");
    try {
      const tg = window.Telegram && window.Telegram.WebApp;
      const r = await api("/api/sr/f/yukla", { method: "POST", body: file, headers: {
        "X-Init-Data": (tg && tg.initData) || "", "X-Sr-Token": window.SR_TOKEN || "", "Content-Type": "application/zip" } });
      K().ok();
      if (r.tanlov) toast(`🧩 ${r.tanlov} ta mavzuga qolip va testlar yuklandi. Mavzuni oching.`);
      else toast(`✅ ${r.yangi} ta yangi fakt` + (r.yangilandi ? `, ${r.yangilandi} tasi yangilandi` : "") + (r.qayta ? `, ${r.qayta} tasi tuzatildi, qayta ko'ring` : ""));
    } catch (e) { toast(e.message); }
    busy = false;
    again();
  }

  async function mavzu(id, back, t) {
    tanlov = t;
    wait();
    let d;
    try { d = await api("/api/sr/f/mavzu/" + id); } catch (e) { toast(e.message); return back(); }
    const f = d.faktlar.find((x) => !x.baho);
    return f || !d.faktlar.length ? korsat(d, f ? f.id : null, back) : yakun(d, back);
  }

  /* ---------- hammasi ko'rilganda ---------- */
  function yakun(d, back) {
    const { S, btn } = K();
    const n = { q: 0, t: 0, k: 0, o: 0 };
    d.faktlar.forEach((f) => { n[holat(f)]++; });
    S("📖 Faktlar", d.nom, back,
      good(`${d.faktlar.length} ta faktning hammasi ko'rildi. ✅`),
      el("div", { class: "glass" },
        el("div", {}, `✅ Qoldi: ${n.q} ta`), el("div", {}, `✏️ Siz tuzatdingiz: ${n.t} ta`),
        n.k ? el("div", {}, `⏳ Claude tuzatadi: ${n.k} ta`) : null, el("div", {}, `🗑 Olib tashlandi: ${n.o} ta`),
        tanlov && OQ.tanlov ? null : el("div", { class: "hint", style: "margin-top:8px" }, "Endi natijani Claude'ga bering: quyidagi tugma ro'yxatni botga fayl qilib yuboradi, uni suhbatga tashlaysiz.")),
      tanlov && OQ.tanlov ? btn("", `🧩 Interaktiv va test tanlash (${tanlov.tanlandi} / ${tanlov.jami})`, () => OQ.tanlov(d.id, () => home(uyga))) : null,
      eksportBtn(d, tanlov ? "alt" : ""), btn("alt", "Faktlarni yana ko'rish", () => korsat(d, d.faktlar[0].id, back)), btn("alt", "Orqaga", back));
  }
  const eksportBtn = (d, cls) => K().btn(cls || "", "📤 Natijani botga yuborish", async () => {
    if (busy) return; busy = true;
    try { await K().post("/api/sr/f/eksport/" + d.id, {}); K().ok(); toast("📤 Botga yuborildi"); } catch (e) { toast(e.message); }
    busy = false;
  });

  /* ---------- darslik beti: fakt joyi sariq bilan belgilanadi, o'zi o'sha joyga suriladi ---------- */
  function kitobBeti(d, f) {
    const [a, b] = (f.bet.match(/\d+/g) || []).map(Number);
    const box = el("div", { class: "fk-kitob" + (zoom ? " zoom" : "") });
    if (!a) { box.className = "fk-kitob yoq"; box.append("Bet ko'rsatilmagan"); return box; }
    const list = el("div", { class: "fk-betlar" });
    const boril = () => {
      const m = list.querySelector("i");
      if (!m) return;
      const bet = m.parentNode;
      box.scrollTop = Math.max(0, bet.offsetTop + m.offsetTop - box.clientHeight / 3);
      box.scrollLeft = Math.max(0, bet.offsetLeft + m.offsetLeft - 30);
    };
    for (let p = a; p <= (b && b >= a && b - a < 4 ? b : a); p++) {
      const img = el("img", { alt: p + "-bet" });
      const w = el("div", { class: "fk-bet", title: "Kattalashtirish yoki kichraytirish", onclick: () => { zoom = !zoom; box.classList.toggle("zoom", zoom); boril(); } }, img);
      for (const r of (f.joy || {})[p] || []) w.append(el("i", { style: `left:${r[0] * 100 - 0.4}%;top:${r[1] * 100 - 0.2}%;width:${r[2] * 100 + 0.8}%;height:${r[3] * 100 + 0.4}%` }));
      img.addEventListener("load", boril);
      blobUrl(`/api/sr/f/bet/${d.kitob}/${p}`).then((u) => { img.src = u; }).catch(() => { box.className = "fk-kitob yoq"; box.replaceChildren(`${p}-bet rasmi yuklanmagan. Kitobning ${p}-betiga qarang.`); });
      list.append(w);
    }
    box.append(list);
    return box;
  }

  /* ---------- bitta fakt ---------- */
  function korsat(d, id, back) {
    const { S, btn, taField, post, ok, autoH, keyHint, setKeys } = K();
    const F = d.faktlar;
    if (!F.length) return S("📖 Faktlar", d.nom, back, good("Bu mavzuda fakt yo'q."));
    const i = Math.max(0, F.findIndex((x) => x.id === id));
    const f = F[i];
    const h = holat(f);
    const asl = f.tuzatma || f.matn;
    const dr = drafts.get(f.id) || { matn: asl, izoh: f.izoh };
    const matn = autoH(taField(dr.matn, "Fakt matni", 60));
    matn.classList.add("sr-edit", "fk-matn");
    const izoh = el("input", { class: "ans", type: "text", maxlength: "500", placeholder: "Nima noto'g'ri? (matnni o'zingiz tuzatmasangiz, shu yerga yozing)", autocomplete: "off" });
    izoh.value = dr.izoh;
    const eslab = () => { if (matn.value.trim() !== asl || izoh.value.trim() !== f.izoh) drafts.set(f.id, { matn: matn.value, izoh: izoh.value }); else drafts.delete(f.id); };
    matn.addEventListener("input", eslab); izoh.addEventListener("input", eslab);
    const och = (x) => korsat(d, x.id, back);
    const siljit = (n) => { const x = F[i + n]; if (x) och(x); };

    const yubor = async (url, body, keyin) => {
      if (busy) return; busy = true;
      try { const nd = await post(url, body); busy = false; ok(); keyin(nd); }
      catch (e) { busy = false; toast(e.message); }
    };
    const keyingi = (nd) => {
      drafts.delete(f.id);
      if (nd.qaytdi) toast(`🔗 Bu faktdan tuzilgan ${nd.qaytdi} ta savol tekshiruvga qaytdi`);
      const L = nd.faktlar, j = L.findIndex((x) => x.id === f.id);
      const x = L.slice(j + 1).find((y) => !y.baho) || L.find((y) => !y.baho);
      if (x) return korsat(nd, x.id, back);
      return f.baho && L[j + 1] ? korsat(nd, L[j + 1].id, back) : yakun(nd, back);
    };
    const baho = (b) => {
      const m = matn.value.trim(), z = izoh.value.trim();
      if (!m) { matn.focus(); return toast("Fakt matni bo'sh qolmasin"); }
      if (b === "t" && m === f.matn && !z) { matn.focus(); return toast("Matnni shu yerda to'g'rilang yoki nima noto'g'riligini yozing, keyin yana bosing"); }
      const go = () => yubor("/api/sr/f/baho", { id: f.id, baho: b, matn: m, izoh: z }, keyingi);
      const ozgardi = f.tasdiq && (b === "o" || m !== asl);
      return f.savol && ozgardi ? confirmSheet("Bu faktdan savol tuzilgan", `${f.savol} ta savol testlardan vaqtincha olinadi va Saralashga tekshirishga qaytadi.`, "Ha, davom etish", go) : go();
    };

    const T = (b, cls, on, label) => btn((on ? "on " : "alt ") + cls, label, () => baho(b));
    const qoldi = F.filter((x) => !x.baho).length;
    const left = el("div", {},
      el("div", { class: "fk-top" }, el("b", {}, `${i + 1}-fakt`), el("span", { class: "tag" }, `${f.bet}-bet`),
        f.ozi ? el("span", { class: "tag" }, "Siz qo'shgan") : el("span", { class: "tag " + DARAJA[f.daraja][1] }, DARAJA[f.daraja][0]),
        f.imtihon.length ? el("span", { class: "tag f-im" }, `🎯 Imtihonda: ${f.imtihon.length}`) : null,
        f.savol ? el("span", { class: "tag" }, `🔗 ${f.savol} ta savol`) : null,
        el("span", { class: "hint" }, HOLAT[h])),
      matn,
      el("div", { class: "fk-b" }, T("q", "f-q", h === "q", "✅ Qolsin"), T("t", "f-t", h === "t" || h === "k", "✏️ Tuzatilsin"), T("o", "f-o", h === "o", "🗑 Olib tashlansin")),
      izoh,
      f.darslik ? el("div", { class: "fk-q hint" }, "Kitobda: " + f.darslik) : null,
      f.eslatma ? el("div", { class: "hint" }, "💬 " + f.eslatma) : null);
    if (f.imtihon.length) left.append(el("details", { class: "fk-im hint" },
      el("summary", {}, `🎯 Shu davlat, shaxs yoki voqea ${f.imtihon.length} ta sertifikat savolida uchragan`),
      el("section", {}, ...f.imtihon.map((x) => el("div", {}, el("b", {}, x.s + ". "), x.q)))));

    /* hamma faktlar: raqamini bosib istalganiga o'tiladi */
    const nav = el("div", { class: "fk-n" });
    let bet = null;
    F.forEach((x, k) => {
      if (x.bet !== bet) { bet = x.bet; nav.append(el("span", {}, bet + "-bet")); }
      nav.append(el("button", { class: "f-" + holat(x) + (x.id === f.id ? " cur" : ""), title: x.tuzatma || x.matn, onclick: () => och(x) }, String(k + 1)));
    });
    left.append(nav);

    const yangi = autoH(taField("", `➕ ${f.bet}-betdan tushib qolgan fakt bo'lsa, shu yerga yozing`, 54));
    const qosh = () => yubor("/api/sr/f/qosh", { id: f.id, matn: yangi.value }, (nd) => { toast("➕ Qo'shildi"); korsat(nd, f.id, back); });
    yangi.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); e.stopPropagation(); qosh(); } });
    left.append(el("div", { class: "fk-add" }, yangi, btn("alt small", "Qo'shish", qosh)));

    const betda = F.filter((x) => x.bet === f.bet && !x.baho).length;
    left.append(el("div", { class: "row", style: "flex-wrap:wrap;margin-top:12px" },
      btn("alt small", "◀ Oldingi", () => siljit(-1)), btn("alt small", "Keyingi ▶", () => siljit(1)),
      betda > 1 ? btn("alt small", `✅ ${f.bet}-betning qolgan ${betda} tasi ham to'g'ri`, () => confirmSheet("Hammasi qolsinmi?", `${f.bet}-betdagi hali ko'rilmagan ${betda} ta fakt «Qolsin» deb belgilanadi.`, "Ha, qolsin",
        () => yubor("/api/sr/f/bet_qolsin", { id: f.id }, keyingi))) : null,
      f.ozi && !f.savol ? btn("alt small", "O'chirish", () => confirmSheet("Faktni o'chirasizmi?", "Siz qo'shgan bu fakt ro'yxatdan butunlay o'chadi.", "Ha, o'chirish",
        () => yubor("/api/sr/f/ochir", { id: f.id }, (nd) => { drafts.delete(f.id); korsat(nd, (F[i + 1] || F[i - 1] || f).id, back); }))) : null,
      qoldi ? null : eksportBtn(d, "alt small")));
    left.append(keyHint("Enter: qolsin · T: tuzatilsin · Delete: olib tashlansin · ← →: oldingi, keyingi · Yozayotganda Ctrl+Enter: saqlash, Esc: maydondan chiqish"));

    S("📖 " + d.nom, `${d.kitob_nom} · ${qoldi ? `${F.length} ta faktdan ${qoldi} tasi qoldi` : "hammasi ko'rildi"}`, back, el("div", { class: "fk" }, left, kitobBeti(d, f)));
    const tuzat = () => baho("t");
    setKeys({ Enter: () => baho("q"), "ctrl+Enter": () => baho(izoh.value.trim() && matn.value.trim() === f.matn ? "t" : "q"), t: tuzat, "т": tuzat, e: () => matn.focus(), Delete: () => baho("o"),
      ArrowLeft: () => siljit(-1), ArrowRight: () => siljit(1) });
  }

  OQ.faktlar = home;
})();
