/* Veb-ilova: admin paneli — Saralash. Yangi yuklangan savollar shu yerda birma-bir ko'riladi:
   🟢🟡🔴 avto-tekshiruv, ✅ tasdiqlash, ✏️ tahrirlash, ⏭ keyinroq, 🗑 o'chirish. Faqat ✅ bosilgani o'quvchilarga chiqadi.
   Ikki tur: A–D savol (kind "q") va yozma javobli savol (kind "o").
   🌐 Tarjimalar: o'zbekcha matni o'zgargan (eskirgan) yoki tekin AI taklif qilgan ru/en tarjimalar — ✅ bosilguncha
   o'quvchiga chiqmaydi (o'quvchi o'zbekchasini ko'radi).
   oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. Har ekranda orqaga tugmasi bor. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.saralash) return;
  const { screen, wait, good } = OQ.u;
  const fail = (e, back) => { toast(e.message); if (back) back(); };
  const btn = (cls, label, fn, ic) => el("button", { class: "btn " + cls, onclick: fn }, ic ? icon(ic) : null, label);
  const row = (title, hint, fn) => el("div", { class: "card tap", onclick: fn },
    el("div", { class: "row" }, el("div", { class: "grow" }, el("b", {}, title), hint ? el("div", { class: "hint" }, hint) : null), icon("chev")));
  const taField = (value, ph, h) => { const t = el("textarea", { class: "imp", placeholder: ph, style: `height:${h || 90}px;font-family:inherit;font-size:15px` }); t.value = value || ""; return t; };
  const inField = (value, ph) => el("input", { class: "ans", type: "text", maxlength: "500", placeholder: ph, value: value || "", autocomplete: "off", style: "margin:6px 0" });
  const DOT = { green: "🟢", yellow: "🟡", red: "🔴" };
  const LN = { ru: "🇷🇺 RU", en: "🇬🇧 EN" };
  const HOLAT = { ok: "✅ tasdiqlangan", stale: "⚠️ eskirgan — o'quvchiga chiqmaydi", ai: "🤖 AI taklifi — ✅ bosilmaguncha chiqmaydi" };
  const post = (url, body) => api(url, { method: "POST", body: JSON.stringify(body) });
  const ok = () => { if (typeof notify === "function") notify("success"); };
  let AI = false;
  let busy = false;

  /* ---------- keng rejim (kompyuter): katta yozuv, ikki ustun, klaviatura, to'liq ekran.
     Saralash ichida pastki menyu yashiriladi (tugmalarni yopmaydi). Telefonda bitta ustun qoladi.
     Alohida sahifa <manzil>/saralash: Telegram orqali bir bosishda kirish, 30 kun; faqat Saralash ochiladi. ---------- */
  const TG = window.Telegram && window.Telegram.WebApp;
  const BROWSER = !!window.SR_TOKEN;
  const DESK = !!TG && ["tdesktop", "macos", "weba", "webk", "web", "unigram"].includes(TG.platform);
  const canFull = () => { try { return !BROWSER && !!(TG && TG.requestFullscreen && TG.isVersionAtLeast && TG.isVersionAtLeast("8.0")); } catch (e) { return false; } };
  const goFull = () => { try { if (canFull() && !TG.isFullscreen) TG.requestFullscreen(); } catch (e) {} };
  (function () {
    const st = document.createElement("style");
    st.textContent = `
      body.sr-wide .tabs { display:none !important; }
      body.sr-wide #app { padding-bottom:calc(28px + env(safe-area-inset-bottom)); }
      .sr-keys { display:none; }
      .sr-optrow { padding:6px 10px 6px 12px; }
      .sr-optrow em { cursor:pointer; }
      .sr-optin { flex:1; min-width:0; background:transparent; border:0; outline:0; color:inherit; font:inherit; padding:8px 4px; }
      .sr-optrow:focus-within { border-color:var(--b); }
      textarea.sr-edit { font-size:17px !important; }
      @media (min-width: 900px) {
        body.sr-wide #app { max-width:1380px; padding-left:28px; padding-right:28px; }
        body.sr-wide #app h1 { font-size:27px; }
        body.sr-wide #app .hint { font-size:15.5px; }
        body.sr-wide #app .card, body.sr-wide #app .opt { font-size:19.5px; line-height:1.5; }
        body.sr-wide #app .opt { min-height:62px; padding:12px 16px; }
        body.sr-wide #app .opt em { width:36px; height:36px; font-size:16px; }
        body.sr-wide #app textarea.imp, body.sr-wide #app input.ans { font-size:18px !important; }
        body.sr-wide #app textarea.sr-edit { font-size:20px !important; line-height:1.45; }
        body.sr-wide .sr-grid { display:grid; grid-template-columns:minmax(0, 1.75fr) minmax(320px, 1fr); gap:24px; align-items:start; }
        body.sr-wide .sr-side { position:sticky; top:12px; }
        body.sr-wide .sr-side .btn { font-size:17.5px; min-height:54px; }
        body.sr-wide #app img.q { max-height:62vh; object-fit:contain; }
        body.sr-wide .sr-keys { display:block; margin-top:12px; line-height:1.7; }
      }`;
    document.head.appendChild(st);
  })();
  let KEYS = null;
  document.addEventListener("keydown", (e) => {
    if (!KEYS || !document.body.classList.contains("sr-wide") || busy || document.querySelector(".modal")) return;
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && KEYS["ctrl+Enter"]) { e.preventDefault(); return KEYS["ctrl+Enter"](); }
    const t = e.target;
    const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
    if (e.key === "Escape" && typing) { e.preventDefault(); return t.blur(); }
    if (e.key === "Escape" && KEYS.Escape) { e.preventDefault(); return KEYS.Escape(); }
    if (typing) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const fn = KEYS[e.key.length === 1 ? e.key.toLowerCase() : e.key];
    if (fn) { e.preventDefault(); fn(); }
  });
  const leave = () => {
    KEYS = null;
    document.body.classList.remove("sr-wide");
    try { if (TG && TG.isFullscreen && TG.exitFullscreen) TG.exitFullscreen(); } catch (e) {}
  };
  const S = (title, sub, back, ...nodes) => { KEYS = null; document.body.classList.add("sr-wide"); screen(title, sub, back, ...nodes); };
  const fullBtn = () => (canFull() && !TG.isFullscreen ? btn("alt small", "⛶ To'liq ekran", goFull) : null);
  const split = (top, left, right) => [...top, el("div", { class: "sr-grid" }, el("div", { class: "sr-main" }, ...left), el("div", { class: "sr-side" }, ...right))];
  const keyHint = (t) => el("div", { class: "hint sr-keys" }, "⌨️ Klaviatura: " + t);
  let autoFull = false;
  async function openInBrowser() {
    let r;
    try { r = await post("/api/sr/link", {}); } catch (e) { return toast(e.message); }
    try { if (TG && TG.openLink) TG.openLink(r.url); else window.open(r.url, "_blank"); } catch (e) { window.open(r.url, "_blank"); }
    confirmSheet("💻 Kompyuterdagi Saralash sahifasi", "Sahifa brauzerda ochildi va shu kompyuterda " + r.days + " kun kirilgan holda turadi.\n\n" +
      "Doimiy manzil (brauzerda saqlab qo'ying):\n" + r.address +
      "\n\nBoshqa kompyuterda bu manzilni ochib, «Telegram orqali kirish»ni bosasiz. Agar brauzer o'zi ochilmagan bo'lsa, manzilni nusxalang.", "Manzilni nusxalash", () => {
      try { navigator.clipboard.writeText(r.address).then(() => toast("📋 Nusxalandi")); } catch (e) { toast(r.address); }
    });
  }

  /* ---------- bosh ekran: fanlar ---------- */
  async function home(back) {
    const out = back || (() => OQ.admin && OQ.admin());
    back = () => { leave(); out(); };
    if (DESK && !autoFull && !BROWSER) { autoFull = true; goFull(); }
    wait();
    let d;
    try { d = await api("/api/sr/home"); } catch (e) { return fail(e, back); }
    AI = !!d.ai;
    const nodes = [BROWSER
      ? el("div", { class: "row" }, btn("alt small", "🚪 Chiqish", () => confirmSheet("Bu kompyuterdan chiqasizmi?", "Keyingi safar yana «Telegram orqali kirish» bosiladi.", "Ha, chiqish",
        () => { try { localStorage.removeItem("sr"); } catch (e) {} location.replace("/saralash"); })))
      : el("div", { class: "row" }, fullBtn(), btn("alt small", "💻 Kompyuter brauzerida ochish", openInBrowser))];
    nodes.push(el("div", { class: "glass" },
      el("b", {}, d.on ? "✅ Saralash yoqilgan" : "⏸ Saralash o'chirilgan"),
      el("div", { class: "hint" }, d.on
        ? "Yangi yuklangan savollar avval shu yerga tushadi. O'quvchilar ularni siz ✅ bosganingizdan keyin ko'radi."
        : "Yangi yuklangan savollar darhol o'quvchilarga chiqadi (tekshiruvsiz)."),
      btn("alt small", d.on ? "O'chirish" : "Yoqish", () => {
        const go = async () => { try { await post("/api/sr/toggle", { on: !d.on }); home(back); } catch (e) { toast(e.message); } };
        if (d.on) confirmSheet("Saralashni o'chirasizmi?", "Shundan keyin yuklangan savollar tekshiruvsiz darhol o'quvchilarga chiqadi. Hozir kutayotganlari shu yerda qoladi.", "Ha, o'chirish", go);
        else go();
      })));
    if (OQ.faktlar) nodes.push(row("📖 Faktlar", "Savol tuzishdan oldin darslik faktlarini kitob beti yonida ko'rib chiqish", () => OQ.faktlar(() => home(back))));
    nodes.push(row("🔁 Qayta ko'rish", "Saralashdan o'tgan savollarni yana birma-bir ko'rib, yoqmaganini olib tashlash", () => qkHome(() => home(back))));
    if (d.tr_total) nodes.push(row(`🌐 Tarjimalar (${d.tr_total})`, "Eskirgan yoki AI taklif qilgan ru/en tarjimalar", () => trScreen(() => home(back), [])));
    if (!d.total) nodes.push(good("Saralashni kutayotgan savol yo'q."));
    for (const s of d.subjects) nodes.push(row(s.name, `${s.pending} ta savol kutmoqda` + (s.check ? ` · ⚠️ ${s.check} tasi qayta tekshiruvga qaytgan` : ""), () => subject(s, () => home(back))));
    S("🔎 Saralash", d.total ? `Kutayotgan savollar: ${d.total} ta` : null, back, ...nodes);
  }

  function subject(s, back) {
    const nodes = s.topics.map((t) => row(t.name,
      `${t.new} ta yangi` + (t.check ? ` (⚠️ ${t.check} tasi qaytgan)` : "") + (t.later ? ` · ${t.later} ta keyinroqqa qoldirilgan` : ""), () => topic(t.id, back)));
    nodes.unshift(btn("alt small", "🟢 Butun fan bo'yicha shubhasizlarini tasdiqlash", () => confirmSheet(
      "Butun fan bo'yicha tasdiqlaysizmi?",
      `«${s.name}» fanining barcha mavzularida avto-tekshiruv muammo topmagan (🟢) yangi savollar o'quvchilarga chiqadi. 🟡 va 🔴 lar shu yerda qoladi — faqat shularni birma-bir ko'rasiz.\n\nEslatma: avto-tekshiruv faqat tuzilishni ko'radi, faktning to'g'riligini tekshira olmaydi.`,
      "Ha, tasdiqlash", async () => {
        if (busy) return; busy = true;
        toast("⏳ Tekshirilmoqda…");
        try { const r = await post("/api/sr/green_subject", { subject_id: s.id }); ok(); toast(`✅ ${r.done} ta savol tasdiqlandi · qoldi: ${r.left} ta`); }
        catch (e) { toast(e.message); }
        busy = false;
        back();
      })));
    S(s.name, "Mavzuni tanlang:", back, ...nodes);
  }

  /* ---------- savol ko'rinishi (A–D yoki yozma) ---------- */
  function qBody(q, nodes) {
    if (q.kind === "o") {
      if (q.stem) nodes.push(el("div", { class: "card pre" }, "✍️ " + q.stem));
      if (q.img) nodes.push(el("div", { class: "hint" }, "🖼 Savolda rasm bor"));
      q.parts.forEach((p, i) => nodes.push(el("div", { class: "card" },
        el("b", {}, `${"abcd"[i]}) `), p.q, el("div", { class: "hint", style: "margin-top:4px" }, "✅ Javob: " + (p.a || "—")))));
    } else {
      if (q.text) nodes.push(el("div", { class: "card pre" }, q.text));
      if (q.img) nodes.push(OQ.u.qimage(q.id));
      for (const l of "abcd") {
        if (!q[l] && q.img) continue;
        nodes.push(el("div", { class: "opt static" + (q.correct === l.toUpperCase() ? " right" : "") },
          el("em", {}, l.toUpperCase()), el("span", { class: "pre grow" }, q[l] || "—")));
      }
      if (q.img && !q.text) nodes.push(el("div", { class: "hint" }, `To'g'ri javob: ${q.correct || "—"}`));
    }
    if (q.explanation) nodes.push(el("div", { class: "card pre hint" }, "💡 " + q.explanation));
    if (q.source) nodes.push(el("div", { class: "hint", style: "margin:4px 0 8px" }, "📚 " + q.source));
  }

  /* ---------- tarjima bloki: ko'rish, AI taklifi, tahrirlash, tasdiqlash ---------- */
  function trBlock(q, refresh) {
    if (q.kind === "o" || (q.img && !q.text)) return null;
    const box = el("div", { class: "glass" }, el("b", {}, "🌐 Tarjimalar"));
    for (const L of ["ru", "en"]) {
      const t = (q.tr || {})[L];
      box.append(el("div", { style: "margin-top:8px" }, el("b", {}, LN[L] + ": "), t ? HOLAT[t.holat] || t.holat : "yo'q (o'quvchi o'zbekchasini ko'radi)"));
      if (t && t.holat !== "ok") {
        box.append(el("div", { class: "hint pre", style: "margin:4px 0" },
          `${t.text}\nA) ${t.a}\nB) ${t.b}\nC) ${t.c}\nD) ${t.d}` + (t.explanation ? `\n💡 ${t.explanation}` : "")));
      }
      const r = el("div", { class: "row", style: "flex-wrap:wrap;margin-top:4px" });
      if (t && t.holat !== "ok") r.append(btn("small grow", "✅ To'g'ri", () => trAct("/api/sr/tr_ok", { id: q.id, lang: L }, refresh, "✅ Tarjima tasdiqlandi")));
      if (AI) r.append(btn("alt small grow", t ? "🤖 AI yangilasin" : "🤖 AI tarjima", () => trAct("/api/sr/tr_ai", { id: q.id, lang: L }, refresh, "🤖 Taklif tayyor — tekshirib ✅ bosing")));
      r.append(btn("alt small grow", t ? "✏️ Tuzatish" : "✏️ O'zim yozaman", () => trForm(q, L, t, refresh)));
      box.append(r);
    }
    if (!AI) box.append(el("div", { class: "hint", style: "margin-top:6px" }, "🤖 Tekin AI tarjima uchun Railway'da GEMINI_API_KEY kerak."));
    return box;
  }

  async function trAct(url, body, refresh, msg) {
    if (busy) return; busy = true;
    if (url.endsWith("tr_ai")) toast("🤖 Tarjima qilinmoqda…");
    try { const r = await post(url, body); toast(msg); ok(); busy = false; return refresh(r.item); }
    catch (e) { toast(e.message); }
    busy = false;
  }

  function trForm(q, L, t, refresh) {
    t = t || {};
    const text = taField(t.text, `Savol (${LN[L]})`, 90);
    const opt = {};
    for (const l of "abcd") opt[l] = inField(t[l], `${l.toUpperCase()} variant (${LN[L]})`);
    const expl = taField(t.explanation, `Izoh (${LN[L]}, ixtiyoriy)`, 70);
    const back2 = () => refresh(null);
    S(`✏️ Tarjima ${LN[L]}`, "To'g'ri javob harfi o'zbekchasidagi bilan bir xil: " + (q.correct || "—"), back2,
      el("div", { class: "card pre hint" }, `🇺🇿 ${q.text}\nA) ${q.a}\nB) ${q.b}\nC) ${q.c}\nD) ${q.d}` + (q.explanation ? `\n💡 ${q.explanation}` : "")),
      text, ..."abcd".split("").map((l) => opt[l]), expl,
      btn("", "✅ Saqlash va tasdiqlash", async () => {
        const body = { id: q.id, lang: L, text: text.value, explanation: expl.value };
        for (const l of "abcd") body[l] = opt[l].value;
        await trAct("/api/sr/tr_save", body, refresh, "✅ Tarjima saqlandi");
      }, "check"),
      t.holat ? btn("alt", "🗑 Tarjimani o'chirish", () => confirmSheet("Tarjimani o'chirasizmi?", `${LN[L]} tarjimasi o'chiriladi, o'quvchi o'zbekchasini ko'radi.`, "Ha, o'chirish",
        () => trAct("/api/sr/tr_del", { id: q.id, lang: L }, refresh, "🗑 Tarjima o'chirildi"))) : null,
      btn("alt", "Bekor qilish", back2));
  }

  /* ---------- joyida tahrirlash: savol ekranda darrov tahrirlanadigan bo'lib chiqadi ----------
     A–D savol (matnli yoki faqat rasmli). Yozma javobli savol eski «✏️ Tahrirlash» oynasida qoladi.
     Yozayotganda Enter/E/→/Delete hech narsa qilmaydi; Ctrl+Enter — saqlab tasdiqlash, Esc — maydondan chiqish. */
  const canInline = (q) => q.kind === "q" && (q.mode === "closed" || q.mode === "image") &&
    ((q.img && !q.text) || "abcd".split("").every((l) => (q[l] || "").trim()));
  const autoH = (t) => { const f = () => { t.style.height = "auto"; t.style.height = Math.max(54, t.scrollHeight + 2) + "px"; }; t.addEventListener("input", f); setTimeout(f, 0); return t; };
  function inlineEditor(q) {
    const imageOnly = q.img && !q.text;
    let correct = q.correct;
    const nodes = [];
    const opt = {};
    const marks = {};
    const paint = () => { for (const L of "ABCD") if (marks[L]) marks[L].parentNode.classList.toggle("right", correct === L); };
    const expl = autoH(taField(q.explanation, "💡 Izoh (ixtiyoriy)", 54));
    const src = inField(q.source, "📚 Manba (ixtiyoriy): sinf, darslik, yil, bet");
    let text = null;
    if (imageOnly) {
      nodes.push(OQ.u.qimage(q.id), el("div", { class: "hint" }, "Savol va variantlar rasmda. To'g'ri javobni bosing:"));
      const chips = el("div", { class: "row", style: "margin:8px 0" });
      const draw = () => chips.replaceChildren(...["A", "B", "C", "D"].map((L) =>
        el("button", { class: "btn small grow" + (correct === L ? "" : " alt"), onclick: () => { correct = L; draw(); } }, L)));
      draw();
      nodes.push(chips);
    } else {
      text = autoH(taField(q.text, "Savol matni", 60));
      text.classList.add("sr-edit");
      if (q.img) nodes.push(OQ.u.qimage(q.id));
      nodes.push(text);
      for (const l of "abcd") {
        const L = l.toUpperCase();
        opt[l] = el("input", { class: "sr-optin", type: "text", maxlength: "500", value: q[l] || "", autocomplete: "off", placeholder: `${L} variant` });
        opt[l].value = q[l] || "";
        marks[L] = el("em", { title: "To'g'ri javob qilish", onclick: () => { correct = L; paint(); } }, L);
        nodes.push(el("div", { class: "opt static sr-optrow" + (correct === L ? " right" : "") }, marks[L], opt[l]));
      }
      nodes.push(el("div", { class: "hint", style: "margin:-2px 0 6px" }, "To'g'ri javobni o'zgartirish uchun harfni (A, B, C, D) bosing."));
    }
    nodes.push(expl, src);
    const collect = () => {
      const b = { correct, explanation: expl.value.trim(), source: src.value.trim() };
      if (text) { b.text = text.value; for (const l of "abcd") b[l] = opt[l].value; }
      return b;
    };
    const norm = (v) => String(v || "").replace(/\s+/g, " ").trim();
    const dirty = () => {
      const c = collect();
      if (c.correct !== q.correct || norm(c.explanation) !== norm(q.explanation) || norm(c.source) !== norm(q.source)) return true;
      return !!text && (norm(c.text) !== norm(q.text) || "abcd".split("").some((l) => norm(c[l]) !== norm(q[l])));
    };
    return { nodes, collect, dirty, focus: () => (text || expl).focus() };
  }

  /* ---------- 🌐 Tarjimalar bo'limi ---------- */
  async function trScreen(back, skip, cur) {
    if (!cur) {
      wait();
      let d;
      try { d = await api("/api/sr/tr" + (skip.length ? "?skip=" + skip.join(",") : "")); } catch (e) { return fail(e, back); }
      if (!d.item) return S("🌐 Tarjimalar", null, back, good("Tekshirilishi kerak bo'lgan tarjima qolmadi. ✅"), btn("alt", "Orqaga", back));
      cur = { total: d.total, item: d.item };
    }
    const q = { kind: "q", ...cur.item };
    const refresh = (item) => {
      if (!item) return trScreen(back, skip, cur);
      const left = Object.values(item.tr || {}).some((t) => t.holat !== "ok");
      return left ? trScreen(back, skip, { total: cur.total, item }) : trScreen(back, skip);
    };
    const nodes = [el("div", { class: "hint" }, `Qoldi: ${cur.total} ta savol · ${q.subject} · ${q.topic}`)];
    qBody(q, nodes);
    nodes.push(trBlock(q, refresh));
    nodes.push(btn("alt", "⏭ Keyingisi", () => trScreen(back, skip.concat([q.id]))));
    S("🌐 Tarjimalar", null, back, ...nodes);
  }

  /* ---------- mavzu: birma-bir ko'rish ---------- */
  async function topic(tid, back, d, laterMode) {
    if (!d) {
      wait();
      try { d = await api(`/api/sr/topic/${tid}`); } catch (e) { return fail(e, back); }
    }
    const here = (nd, lm) => topic(tid, back, nd, lm === undefined ? laterMode : lm);
    const fresh = d.questions.filter((q) => q.review === "new" || q.review === "check");
    const later = d.questions.filter((q) => q.review === "later");
    const cnt = { green: 0, yellow: 0, red: 0 };
    for (const q of fresh) if (q.review === "new") cnt[q.level]++;
    const sub = `${d.subject} · ${d.name}`;
    const act = async (url, body, msg) => {
      if (busy) return; busy = true;
      try {
        const nd = await post(url, body);
        if (msg) toast(typeof msg === "function" ? msg(nd) : msg);
        if (nd.note) setTimeout(() => toast(nd.note), 1800);
        ok();
        busy = false;
        return here(nd);
      } catch (e) { toast(e.message); }
      busy = false;
    };

    const list = laterMode ? later : fresh;
    if (!list.length) {
      const nodes = [];
      if (later.length) {
        nodes.push(el("div", { class: "glass" },
          el("b", {}, `⏭ Keyinroqqa qoldirilgan: ${later.length} ta`),
          el("div", { class: "hint" }, "Ularni birdan tasdiqlaysizmi yoki birma-bir yana ko'rasizmi?")),
          btn("", `Hammasini tasdiqlash (${later.length})`, () => confirmSheet("Hammasini tasdiqlaysizmi?",
            `${later.length} ta savol o'quvchilarga chiqadi.`, "Ha, tasdiqlash",
            () => act("/api/sr/later_ok", { topic_id: tid }, (nd) => `✅ ${nd.done} ta savol tasdiqlandi`)), "check"),
          btn("alt", "Birma-bir ko'rish", () => here(d, true)));
      } else nodes.push(good("Bu mavzuda saralanmagan savol qolmadi. ✅"));
      nodes.push(btn("alt", "Orqaga", back));
      return S("🔎 Saralash", sub, back, ...nodes);
    }

    const q = list[0];
    const nodes = [];
    const side = [];
    if (!laterMode) {
      nodes.push(el("div", { class: "hint" }, `Qoldi: ${fresh.length} ta  ·  🟢 ${cnt.green}  🟡 ${cnt.yellow}  🔴 ${cnt.red}` + (later.length ? `  ·  ⏭ ${later.length}` : "")));
      if (cnt.green) nodes.push(btn("alt small", `🟢 larning hammasini tasdiqlash (${cnt.green})`, () => confirmSheet(
        "Shubhasizlarni birdan tasdiqlaysizmi?",
        `${cnt.green} ta savolda avto-tekshiruv hech qanday muammo topmadi. Ular o'quvchilarga chiqadi.\n\nEslatma: avto-tekshiruv faqat tuzilishni ko'radi, faktning to'g'riligini tekshira olmaydi.`,
        "Ha, tasdiqlash", () => act("/api/sr/green", { topic_id: tid }, (nd) => `✅ ${nd.done} ta savol tasdiqlandi`))));
    } else nodes.push(el("div", { class: "hint" }, `Keyinroqqa qoldirilganlar: ${later.length} ta`));

    nodes.push(el("div", { class: "glass" },
      el("b", {}, `${DOT[q.level]} ${q.n}-savol` + (q.kind === "o" ? " · ✍️ yozma javobli" : "")),
      q.flags.length ? el("div", { class: "hint pre", style: "margin-top:6px" }, q.flags.map((f) => "• " + f).join("\n"))
        : el("div", { class: "hint", style: "margin-top:6px" }, "Avto-tekshiruv muammo topmadi.")));
    if (q.review === "check") side.push(el("div", { class: "card hint pre" },
      q.sabab ? "🔗 Bu savol tuzilgan fakt o'zgardi, shuning uchun savol tekshiruvga qaytdi. Siz tasdiqlaguningizcha u testlarda chiqmaydi.\n\n" + q.sabab + (q.stats ? "\n\n" + q.stats : "") :
      "⚠️ Bu savol o'quvchilar javobiga ko'ra qaytarildi: ko'pchilik bitta xato variantni tanlayapti. To'g'ri javob (kalit) to'g'ri belgilanganini tekshiring. Siz tasdiqlaguningizcha savol testlarda chiqmaydi." +
      (q.stats ? "\n\n" + q.stats : "")));
    else if (q.stats) side.push(el("div", { class: "hint" }, q.stats));
    const main = [];
    const ed = canInline(q) ? inlineEditor(q) : null;
    if (ed) main.push(...ed.nodes); else qBody(q, main);
    main.push(trBlock(q, () => here(null)));

    const body = (action, edit) => ({ kind: q.kind, id: q.id, action, edit });
    const edits = () => (ed && ed.dirty() ? ed.collect() : undefined);
    const doOk = () => { const e = edits(); return act("/api/sr/act", body("ok", e), e ? "✅ Saqlandi va tasdiqlandi" : "✅ Tasdiqlandi"); };
    const doEdit = ed ? ed.focus : () => editForm(q, tid, back, d, laterMode);
    const doLater = laterMode ? null : () => act("/api/sr/act", body("later", edits()));
    const doDel = () => confirmSheet("Savolni o'chirasizmi?", q.review === "check" ? "Savol testlardan olib tashlanadi. O'quvchilarning eski natijalari saqlanib qoladi." : "Savol butunlay o'chiriladi (o'quvchilar uni hali ko'rmagan).",
      "Ha, o'chirish", () => act("/api/sr/act", body("delete"), "🗑 O'chirildi"));
    side.push(el("div", { class: "row", style: "margin-top:8px" },
      btn("grow", "✅ Tasdiqlash", doOk), ed ? null : btn("alt grow", "✏️ Tahrirlash", doEdit)));
    side.push(el("div", { class: "row" },
      doLater ? btn("alt grow", "⏭ Keyinroq", doLater) : null, btn("alt grow", "🗑 O'chirish", doDel)));
    if (ed) side.push(el("div", { class: "hint", style: "margin-top:6px" }, "✏️ Savolni shu yerning o'zida tuzating — «Tasdiqlash» o'zgarishlarni ham saqlaydi."));
    side.push(keyHint("Enter — tasdiqlash · E — " + (ed ? "matnga o'tish" : "tahrirlash") + (doLater ? " · → — keyinroq" : "") + " · Delete — o'chirish" +
      (ed ? " · Yozayotganda: Ctrl+Enter — saqlab tasdiqlash, Esc — maydondan chiqish" : "")));
    S("🔎 Saralash", sub, laterMode ? () => here(d, false) : back, ...split(nodes, main, side));
    KEYS = { Enter: doOk, "ctrl+Enter": doOk, e: doEdit, "у": doEdit, Delete: doDel };
    if (doLater) KEYS.ArrowRight = doLater;
  }

  /* ---------- tahrirlash: A–D (matnli yoki rasmli) va yozma savol ---------- */
  function editForm(q, tid, back, d, laterMode, custom) {
    const back2 = custom ? custom.back : () => topic(tid, back, d, laterMode);
    const expl = taField(q.explanation, "Izoh: nega bu javob to'g'ri", 70);
    const src = inField(q.source, "Manba: sinf, darslik, yil, bet");
    const fields = [];
    let collect;
    if (q.kind === "o") {
      const stem = taField(q.stem, "Savol matni (kirish qismi)", 90);
      const parts = [0, 1, 2, 3].map((i) => {
        const p = q.parts[i] || { q: "", a: "" };
        return { q: inField(p.q, `${"abcd"[i]}) savol (bo'sh qoldirsa bo'ladi)`), a: inField(p.a, `${"abcd"[i]}) javob — bir necha yozilish | bilan`) };
      });
      fields.push(stem, ...parts.flatMap((p) => [p.q, p.a]));
      collect = () => ({ stem: stem.value, parts: parts.map((p) => ({ q: p.q.value, a: p.a.value })), explanation: expl.value, source: src.value });
    } else {
      let correct = q.correct;
      const chips = el("div", { class: "row", style: "margin:8px 0" });
      const paint = () => chips.replaceChildren(...["A", "B", "C", "D"].map((l) =>
        el("button", { class: "btn small grow" + (correct === l ? "" : " alt"), onclick: () => { correct = l; paint(); } }, l)));
      paint();
      if (q.img && !q.text) {
        fields.push(OQ.u.qimage(q.id), el("div", { class: "hint" }, "Rasmli savol: to'g'ri javob harfi:"), chips);
        collect = () => ({ correct, explanation: expl.value, source: src.value });
      } else {
        const text = taField(q.text, "Savol matni", 100);
        const opt = {};
        for (const l of "abcd") opt[l] = inField(q[l], `${l.toUpperCase()} variant`);
        fields.push(text, ..."abcd".split("").map((l) => opt[l]), el("div", { class: "hint" }, "To'g'ri javob:"), chips);
        collect = () => { const b = { text: text.value, correct, explanation: expl.value, source: src.value }; for (const l of "abcd") b[l] = opt[l].value; return b; };
      }
    }
    const save = async (action) => {
      if (custom) return custom.save(collect());
      if (busy) return; busy = true;
      try {
        const nd = await post("/api/sr/act", { kind: q.kind, id: q.id, action, edit: collect() });
        toast(action === "ok" ? "✅ Saqlandi va tasdiqlandi" : "Saqlandi");
        if (nd.note) setTimeout(() => toast(nd.note), 1800);
        ok();
        busy = false;
        return topic(tid, back, nd, laterMode);
      } catch (e) { toast(e.message); }
      busy = false;
    };
    S("✏️ Tahrirlash", `${q.n}-savol`, back2, ...split([], [...fields, expl, src], [
      btn("", custom ? "✅ Saqlash" : "✅ Saqlash va tasdiqlash", () => save("ok"), "check"),
      laterMode || custom ? null : btn("alt", "Saqlash, keyinroq ko'raman", () => save("later")),
      btn("alt", "Bekor qilish", back2),
      keyHint("Ctrl+Enter — saqlash · Esc — bekor qilish")]));
    KEYS = { "ctrl+Enter": () => save("ok"), Escape: back2 };
  }

  /* ---------- 🔁 Qayta ko'rish: saralashdan o'tgan savollar (o'quvchilarga ko'rinib turadi) ---------- */
  async function qkHome(back) {
    wait();
    let d;
    try { d = await api("/api/sr/qk/home"); } catch (e) { return fail(e, back); }
    const nodes = [el("div", { class: "glass" },
      el("b", {}, `Qayta ko'rilmagan: ${d.left} ta (jami ${d.total} ta)`),
      el("div", { class: "hint" }, "Bu savollar hozir o'quvchilarga ko'rinib turibdi. ✅ Qoldirsangiz, belgilanadi va yana chiqmaydi. 🗑 Olib tashlasangiz, testlardan yo'qoladi (o'quvchilarning eski natijalari saqlanadi)."))];
    if (!d.subjects.length) nodes.push(good("Bazada savol yo'q."));
    for (const s of d.subjects) nodes.push(row(s.name, s.left ? `${s.left} ta qayta ko'rilmagan · jami ${s.total}` : `✅ Hammasi qayta ko'rildi · jami ${s.total}`, () => qkSubject(s.id, () => qkHome(back))));
    S("🔁 Qayta ko'rish", null, back, ...nodes);
  }

  async function qkSubject(sid, back) {
    wait();
    let s;
    try { s = (await api("/api/sr/qk/home")).subjects.find((x) => x.id === sid); } catch (e) { return fail(e, back); }
    if (!s) return back();
    const here = () => qkSubject(sid, back);
    const nodes = s.topics.map((t) => row(t.name, t.left ? `${t.left} ta qayta ko'rilmagan · jami ${t.total}` : `✅ Qayta ko'rildi · jami ${t.total}`,
      () => qkTopic(t.id, here)));
    S(s.name, "Mavzuni tanlang:", back, ...nodes);
  }

  async function qkTopic(tid, back, d, skip, undo) {
    skip = skip || [];
    if (!d) {
      wait();
      try { d = await api(`/api/sr/qk/topic/${tid}` + (skip.length ? "?skip=" + skip.join(",") : "")); } catch (e) { return fail(e, back); }
    }
    const sub = `${d.subject} · ${d.name}`;
    const act = async (body, msg, nextUndo) => {
      if (busy) return; busy = true;
      try {
        const nd = await post("/api/sr/qk/act", { ...body, skip });
        if (msg) toast(msg);
        if (nd.note) setTimeout(() => toast(nd.note), 1800);
        ok();
        busy = false;
        return qkTopic(tid, back, nd, skip, nextUndo || null);
      } catch (e) { toast(e.message); }
      busy = false;
    };
    const undoBtn = undo ? btn("alt small", "↩️ Olib tashlanganni qaytarish", () => act({ kind: undo.kind, id: undo.id, action: "restore" }, "↩️ Savol qaytarildi")) : null;
    const q = d.questions[0];
    if (!q) {
      const nodes = [undoBtn];
      if (d.left) {
        nodes.push(el("div", { class: "glass" }, el("b", {}, `⏭ O'tkazib yuborilgan: ${d.left} ta`),
          el("div", { class: "hint" }, "Ularni yana ko'rasizmi?")),
          btn("", "O'tkazilganlarni ko'rish", () => qkTopic(tid, back)));
      } else {
        nodes.push(good(`Bu mavzudagi ${d.total} ta savolning hammasi qayta ko'rildi. ✅`),
          btn("alt", "🔁 Boshidan yana ko'rish", () => confirmSheet("Boshidan boshlaysizmi?",
            "Bu mavzudagi hamma savol yana «qayta ko'rilmagan» bo'ladi. Savollar o'chmaydi.", "Ha, boshidan",
            async () => { try { const nd = await post("/api/sr/qk/reset", { topic_id: tid }); qkTopic(tid, back, nd); } catch (e) { toast(e.message); } })));
      }
      nodes.push(btn("alt", "Orqaga", back));
      return S("🔁 Qayta ko'rish", sub, back, ...nodes);
    }
    const nodes = [undoBtn, el("div", { class: "hint" }, `Qoldi: ${d.left} ta · jami ${d.total} ta` + (skip.length ? ` · ⏭ ${skip.length}` : ""))];
    const side = [];
    nodes.push(el("div", { class: "glass" },
      el("b", {}, `${DOT[q.level]} ${q.n}-savol` + (q.kind === "o" ? " · ✍️ yozma javobli" : "")),
      q.flags.length ? el("div", { class: "hint pre", style: "margin-top:6px" }, q.flags.map((f) => "• " + f).join("\n"))
        : el("div", { class: "hint", style: "margin-top:6px" }, "Avto-tekshiruv muammo topmadi.")));
    if (q.stats) side.push(el("div", { class: "hint" }, q.stats));
    const main = [];
    const ed = canInline(q) ? inlineEditor(q) : null;
    if (ed) main.push(...ed.nodes); else qBody(q, main);
    const base = { kind: q.kind, id: q.id };
    const doKeep = () => {
      const e = ed && ed.dirty() ? ed.collect() : undefined;
      return act({ ...base, action: "keep", edit: e }, e ? "✅ Saqlandi" : "✅ Qoldirildi");
    };
    const doEdit = ed ? ed.focus : () => editForm(q, tid, back, d, false, {
      back: () => qkTopic(tid, back, d, skip, undo),
      save: (edit) => act({ ...base, action: "keep", edit }, "✅ Saqlandi"),
    });
    const go = () => qkTopic(tid, back, null, skip.concat([`${q.kind}:${q.id}`]));
    const doSkip = () => (ed && ed.dirty()
      ? confirmSheet("O'zgarishlar saqlanmaydi", "Savolga kiritgan tuzatishlaringiz saqlanmagan. Baribir o'tkazib yuborasizmi?", "Ha, o'tkazish", go)
      : go());
    const doDel = () => confirmSheet("Savolni olib tashlaysizmi?",
      "Savol testlardan yo'qoladi. O'quvchilarning eski natijalari saqlanadi. Adashsangiz, keyingi ekranda «↩️ qaytarish» bor.",
      "Ha, olib tashlash", () => act({ ...base, action: "delete" }, "🗑 Olib tashlandi", { kind: q.kind, id: q.id }));
    side.push(el("div", { class: "row", style: "margin-top:8px" },
      btn("grow", "✅ Qoldirish", doKeep), ed ? null : btn("alt grow", "✏️ Tahrirlash", doEdit)));
    side.push(el("div", { class: "row" },
      btn("alt grow", "⏭ O'tkazish", doSkip), btn("alt grow", "🗑 Olib tashlash", doDel)));
    if (ed) side.push(el("div", { class: "hint", style: "margin-top:6px" }, "✏️ Savolni shu yerning o'zida tuzating — «Qoldirish» o'zgarishlarni ham saqlaydi."));
    side.push(keyHint("Enter — qoldirish · E — " + (ed ? "matnga o'tish" : "tahrirlash") + " · → — o'tkazish · Delete — olib tashlash" + (undo ? " · Z — qaytarish" : "") +
      (ed ? " · Yozayotganda: Ctrl+Enter — saqlash, Esc — maydondan chiqish" : "")));
    S("🔁 Qayta ko'rish", sub, back, ...split(nodes, main, side));
    KEYS = { Enter: doKeep, "ctrl+Enter": doKeep, e: doEdit, "у": doEdit, ArrowRight: doSkip, Delete: doDel };
    if (undo) { KEYS.z = () => act({ kind: undo.kind, id: undo.id, action: "restore" }, "↩️ Savol qaytarildi"); KEYS["я"] = KEYS.z; }
  }

  OQ.saralash = home;
  /* faktlar.js shu qismlardan foydalanadi (keng rejim va klaviatura umumiy) */
  OQ.srKit = { S, btn, row, taField, post, ok, autoH, keyHint, setKeys: (k) => { KEYS = k; } };
})();
