/* Veb-ilova: Shaxs/Davlat o'yini. Milliy sertifikatdagi «Tarixiy shaxsni aniqlang» va «Davlatni aniqlang» savollari shaklida.
   Rejimlar:
   - 🕵️ Belgilar o'yini: avval eng qiyin belgi chiqadi; kerak bo'lsa «Yana belgi» (har biri −1 ball). 1-belgida topsa 5 ball.
   - 🎓 Sertifikat uslubi: I, II, III nomlar va a, b, c ta'riflar — to'g'ri moslikni toping (imtihondagidek).
   - 🎯 Qiyin kartalarim: o'quvchi adashgan kartalar (serverda saqlanadi).
   - 📖 Pasportlar: har shaxs/davlatning barcha belgilari darslik beti bilan (o'quvchi o'zi tekshiradi).
   Kartalar: /api/sd/book/<kitob> (app/assets/shaxs/<kitob>.json). oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.shaxs) return;
  const { screen, pc, wait, toOrigin } = OQ.u;

  (function css() {
    if (document.getElementById("sd-css")) return;
    const st = document.createElement("style");
    st.id = "sd-css";
    st.textContent = `
      .sd-tabs { display:flex; gap:8px; margin:10px 0 2px; }
      .sd-tabs button { flex:1; border:1.5px solid var(--line2); background:#ffffff0a; color:var(--t); border-radius:16px; padding:12px 8px;
        font:inherit; font-size:15px; font-weight:800; cursor:pointer; }
      .sd-tabs button.on { background:linear-gradient(90deg,#1d63e0,#3b8cff); border-color:#3b8cff; color:#fff; box-shadow:0 8px 22px #2f6fe044; }
      .sd-clue { display:flex; gap:10px; align-items:flex-start; padding:11px 12px; margin:8px 0; border-radius:14px;
        background:var(--s1); border:1px solid var(--line); font-size:15.5px; line-height:1.42; animation:sdIn .3s; }
      .sd-clue em { font-style:normal; flex:none; min-width:26px; height:26px; border-radius:9px; display:grid; place-items:center;
        background:#f5c04e22; color:var(--gold); font-weight:800; font-size:13px; }
      .sd-clue.new { border-color:#f5c04e88; box-shadow:0 0 0 3px #f5c04e1f; }
      .sd-clue small { display:block; color:var(--h); font-size:11.5px; margin-top:3px; }
      @keyframes sdIn { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }
      .sd-ball { font-weight:800; font-size:13px; padding:6px 11px; border-radius:99px; background:#f5c04e22; color:var(--gold); border:1px solid #f5c04e55; white-space:nowrap; }
      .sd-more { width:100%; margin-top:6px; border:1.5px dashed #f5c04e88; background:#f5c04e10; color:var(--gold2); border-radius:14px; padding:11px;
        font:inherit; font-size:14.5px; font-weight:800; cursor:pointer; }
      .sd-more[disabled] { opacity:.45; cursor:default; }
      .sd-pass { border-radius:16px; border:1px solid var(--line2); background:linear-gradient(180deg,#ffffff0c,#ffffff04); padding:13px 14px; margin-top:10px; }
      .sd-pass h3 { margin:0 0 2px; font-size:18px; }
      .sd-pass .meta { color:var(--h); font-size:12.5px; margin-bottom:6px; }
      .sd-pass ol { margin:6px 0 0; padding-left:20px; } .sd-pass li { margin:5px 0; font-size:14.5px; line-height:1.4; }
      .sd-pass li small, .sd-pg { color:var(--h); font-size:11.5px; font-weight:700; white-space:nowrap; }
      .sd-pass .adash { margin-top:8px; font-size:13px; color:#ffd8a8; }
      .sd-cert { font-size:15px; line-height:1.45; }
      .sd-cert div { margin:4px 0; }
      .sd-search { margin:8px 0; }
      .sd-map { margin-top:10px; border-radius:12px; overflow:hidden; border:1px solid var(--line); background:#0b2238; aspect-ratio:16/10; }
      .sd-map svg { display:block; width:100%; height:100%; }
      .sd-map-note { color:var(--h); font-size:11px; margin-top:4px; }
      .sd-ex { display:inline-block; margin-left:4px; font-size:11px; font-weight:800; color:#9fd3ff; white-space:nowrap; }`;
    document.head.append(st);
  })();

  /* ---------- ma'lumot ---------- */
  let IDX = null, TUR = "shaxs";
  const BOOKS = {};
  async function loadIndex() { IDX = await api("/api/sd/index"); }
  async function loadBook(code) {
    if (!BOOKS[code]) {
      const v = IDX && IDX.ver ? IDX.ver[code] : "";
      BOOKS[code] = await api(`/api/sd/book/${code}` + (v ? `?v=${v}` : ""));
    }
    return BOOKS[code];
  }
  /* to'plam kartalari: bitta kitob yoki hammasi («all») */
  async function cardsOf(code, tur) {
    const codes = code === "all" ? IDX.books.map((b) => b.kitob) : [code];
    const out = [];
    for (const c of codes) {
      const bk = await loadBook(c);
      for (const k of bk.kartalar) if (k.tur === tur) out.push(Object.assign({ _kitob: bk.nom }, k));
    }
    return out;
  }
  const setKey = (code, tur) => `sd:${tur}:${code}`;
  const TITLE = { shaxs: "👤 Shaxsni toping", davlat: "🏛 Davlatni toping" };
  const WHO = { shaxs: "shaxs", davlat: "davlat" };
  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  const pg = (b) => (b ? `${b}-bet` : "");

  /* ---------- davlat xaritasi (app/assets/shaxs/_xarita.json; chegaralar taxminiy) ---------- */
  let MAP = null, MAPP = null;
  function loadMap() {
    if (MAP) return Promise.resolve(MAP);
    if (!MAPP) {
      const v = IDX && IDX.xver ? `?v=${IDX.xver}` : "";
      MAPP = api("/api/sd/xarita" + v).then((m) => {
        MAP = m;
        // umumiy fon (quruqlik, ko'llar, daryolar) bir marta — har kartada <use> bilan
        const NS = "http://www.w3.org/2000/svg";
        const defs = document.createElementNS(NS, "svg");
        defs.setAttribute("style", "position:absolute;width:0;height:0;overflow:hidden");
        defs.setAttribute("aria-hidden", "true");
        const g = document.createElementNS(NS, "g"); g.id = "sd-base";
        const mk = (d, a) => { const e = document.createElementNS(NS, "path"); e.setAttribute("d", d); for (const k in a) e.setAttribute(k, a[k]); g.append(e); };
        mk(m.land, { fill: "#2a3d52", stroke: "#4a6178", "stroke-width": ".35" });
        if (m.water) mk(m.water, { fill: "#0b2238" });
        if (m.rivers) mk(m.rivers, { fill: "none", stroke: "#3f86c4", "stroke-width": ".5", "stroke-linejoin": "round" });
        if (m.uz) mk(m.uz, { fill: "none", stroke: "#cfe3ff", "stroke-width": ".5", "stroke-dasharray": "2 1.5", opacity: ".6" });
        const d2 = document.createElementNS(NS, "defs"); d2.append(g); defs.append(d2);
        document.body.append(defs);
        return m;
      }).catch(() => { MAPP = null; return null; });
    }
    return MAPP;
  }
  function mapBox(c) {
    const box = el("div", {});
    loadMap().then((m) => {
      const it = m && m.items && m.items[c.nom];
      if (!it) return;
      const NS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", it.vb.join(" "));
      svg.setAttribute("preserveAspectRatio", "xMidYMid slice");
      const u = document.createElementNS(NS, "use"); u.setAttribute("href", "#sd-base"); svg.append(u);
      const w = it.vb[2];
      const p = document.createElementNS(NS, "path");
      p.setAttribute("d", it.d); p.setAttribute("fill", "#f5c04e55"); p.setAttribute("stroke", "#f5c04e");
      p.setAttribute("stroke-width", String(w / 260)); p.setAttribute("stroke-linejoin", "round"); svg.append(p);
      const t = document.createElementNS(NS, "text");
      t.setAttribute("x", it.lx); t.setAttribute("y", it.ly); t.setAttribute("text-anchor", "middle");
      t.setAttribute("font-size", String(w / 22)); t.setAttribute("font-weight", "800"); t.setAttribute("fill", "#fff");
      t.setAttribute("stroke", "#0b2238"); t.setAttribute("stroke-width", String(w / 160)); t.setAttribute("paint-order", "stroke");
      t.textContent = c.nom.replace(/\s*\(.*\)\s*$/, "");
      svg.append(t);
      const frame = el("div", { class: "sd-map" }); frame.append(svg);
      box.replaceChildren(frame, el("div", { class: "sd-map-note" }, "🗺 " + (m.note || "Chegaralar taxminiy.") + " Punktir — hozirgi O'zbekiston chegarasi."));
    });
    return box;
  }

  /* ---------- bosh ekran ---------- */
  async function hub(tur) {
    if (tur === "shaxs" || tur === "davlat") TUR = tur;
    stopTimer(); closing(false);
    wait();
    try { await loadIndex(); } catch (e) { toast(e.message); return toOrigin(); }
    const tabs = el("div", { class: "sd-tabs" },
      ["shaxs", "davlat"].map((t) => el("button", { class: t === TUR ? "on" : "", onclick: () => { if (TUR !== t) { TUR = t; render(); } } },
        t === "shaxs" ? "👤 Shaxs" : "🏛 Davlat")));
    const list = el("div", {});
    function render() {
      for (const b of tabs.children) b.classList.toggle("on", b.textContent.includes(TUR === "shaxs" ? "Shaxs" : "Davlat"));
      const rows = [];
      const books = IDX.books.filter((b) => b.soni[TUR] > 0);
      if (!books.length) rows.push(el("div", { class: "card empty" }, "Hozircha kartalar yo'q."));
      const total = books.reduce((s, b) => s + b.soni[TUR], 0);
      if (books.length > 1) rows.push(bookRow("all", "🔀 Hamma darsliklar aralash", total));
      if (books.length) rows.push(el("div", { class: "sec" }, "Darsliklar"));
      for (const b of books) rows.push(bookRow(b.kitob, b.nom, b.soni[TUR]));
      list.replaceChildren(...rows);
    }
    function bookRow(code, name, n) {
      const best = IDX.best[setKey(code, TUR)];
      const weak = (IDX.weak[setKey(code, TUR)] || []).length;
      return el("div", { class: "card tap", onclick: () => choose(code, name) },
        el("div", { class: "row" },
          el("div", { style: "font-size:24px;width:34px;text-align:center;flex:none" }, code === "all" ? "🔀" : "📘"),
          el("div", { class: "grow" }, el("b", {}, name),
            el("div", { class: "hint" }, `${n} ta ${WHO[TUR]}` + (weak ? ` · 🎯 ${weak} ta qiyin` : ""))),
          best === undefined ? el("span", { class: "tag" }, "Yangi") : el("b", { style: `color:${pc(best)}` }, `${best}%`),
          icon("chev")));
    }
    render();
    screen("🕵️ Shaxs/Davlat o'yini", "Sertifikatdagidek: ta'rif va belgilar bo'yicha tarixiy shaxsni yoki davlatni toping.", toOrigin, tabs, list);
  }

  function choose(code, name) {
    const key = setKey(code, TUR);
    const weak = IDX.weak[key] || [];
    const close = () => m.remove();
    const go = (fn) => () => { close(); fn(); };
    const m = el("div", { class: "modal", onclick: (e) => { if (e.target === m) close(); } },
      el("div", { class: "sheet" }, el("h2", {}, TITLE[TUR]), el("div", { class: "hint" }, name),
        el("button", { class: "btn", onclick: go(() => playClues(code, name)) }, "🕵️ Belgilar o'yini (10 ta)"),
        el("div", { class: "hint", style: "margin:4px 2px 0" }, "Avval eng qiyin belgi. 1-belgida topsangiz 5 ball, har yangi belgi −1 ball."),
        el("button", { class: "btn alt", onclick: go(() => playCert(code, name)) }, "🎓 Sertifikat uslubi (moslash)"),
        weak.length ? el("button", { class: "btn alt", onclick: go(() => playClues(code, name, { ids: weak, practice: true })) }, `🎯 Qiyin kartalarim (${weak.length} ta)`) : null,
        el("button", { class: "btn alt", onclick: go(() => learn(code, name)) }, "📖 Pasportlar (o'rganish)"),
        el("button", { class: "btn alt", onclick: close }, "Bekor qilish")));
    document.body.append(m);
  }

  /* ---------- variantlar: avval «adashtirmang», keyin shu toifa, keyin boshqalar ---------- */
  function options(card, pool, n) {
    const names = new Set([card.nom]);
    const out = [];
    const add = (x) => { if (x && !names.has(x) && out.length < n - 1) { names.add(x); out.push(x); } };
    shuffle((card.adash || []).slice()).forEach(add);
    const same = shuffle(pool.filter((c) => c.id !== card.id && c.toifa === card.toifa).map((c) => c.nom));
    const other = shuffle(pool.filter((c) => c.id !== card.id && c.toifa !== card.toifa).map((c) => c.nom));
    same.forEach(add); other.forEach(add);
    return shuffle([card.nom, ...out]);
  }

  /* ---------- pasport ---------- */
  function passport(c, opts) {
    opts = opts || {};
    return el("div", { class: "sd-pass" },
      el("h3", {}, (c.tur === "davlat" ? "🏛 " : "👤 ") + c.nom),
      el("div", { class: "meta" }, [c.davr, c.toifa, c._kitob ? `${c._kitob}${c.mavzu ? ", " + c.mavzu + "-mavzu" : ""}` : null].filter(Boolean).join(" · ")),
      c.boshqa && c.boshqa.length ? el("div", { class: "hint" }, "Boshqa nomlari: " + c.boshqa.join(", ")) : null,
      el("ol", {}, c.belgi.map((b, i) => el("li", { style: opts.upto !== undefined && i < opts.upto ? "color:var(--gold2)" : "" },
        b.t + " ", el("small", {}, `(${pg(b.b)})`), b.s ? el("span", { class: "sd-ex" }, "📝 imtihonda kelgan") : null))),
      c.adash && c.adash.length ? el("div", { class: "adash" }, "⚠️ Adashtirmang: " + c.adash.join(", ")) : null,
      c.tur === "davlat" ? mapBox(c) : null);
  }

  async function learn(code, name) {
    wait();
    let cards;
    try { cards = await cardsOf(code, TUR); } catch (e) { toast(e.message); return hub(); }
    cards.sort((a, b) => a.nom.localeCompare(b.nom, "uz"));
    const box = el("div", {});
    const inp = el("input", { class: "ans sd-search", type: "search", placeholder: "Qidirish: nom yoki belgi", autocomplete: "off" });
    const draw = () => {
      const q = inp.value.trim().toLowerCase();
      const f = q ? cards.filter((c) => (c.nom + " " + (c.boshqa || []).join(" ") + " " + c.belgi.map((b) => b.t).join(" ")).toLowerCase().includes(q)) : cards;
      box.replaceChildren(...(f.length ? f.slice(0, 300).map((c) => passport(c)) : [el("div", { class: "card empty" }, "Topilmadi.")]));
    };
    inp.addEventListener("input", draw);
    draw();
    screen("📖 Pasportlar", `${name} · ${cards.length} ta ${WHO[TUR]}. Har belgi yonida darslik beti — o'zingiz tekshiring.`, hub, inp, box);
  }

  /* ---------- 🕵️ Belgilar o'yini ---------- */
  const G = {};
  async function playClues(code, name, opt) {
    opt = opt || {};
    wait();
    let pool;
    try { pool = await cardsOf(code, TUR); } catch (e) { toast(e.message); return hub(); }
    // Ko'p belgili kartalar o'yinning asosi (7 ta), bitta belgililar qo'shimcha (3 ta).
    const many = shuffle(pool.filter((c) => c.belgi.length > 1)), one = shuffle(pool.filter((c) => c.belgi.length < 2));
    const nOne = Math.max(3, 10 - many.length);
    let order = opt.ids ? pool.filter((c) => opt.ids.includes(c.id)) : shuffle(many.slice(0, 10 - Math.min(nOne, one.length)).concat(one.slice(0, nOne))).slice(0, 10);
    if (opt.ids) order = shuffle(order).slice(0, 10);
    if (!order.length) { toast("Kartalar topilmadi."); return hub(); }
    Object.assign(G, { code, name, pool, order, i: 0, shown: 1, ball: 0, max: 0, res: {}, log: [], start: Date.now(), practice: !!opt.practice, mode: "clue" });
    closing(true);
    stopTimer();
    renderClue();
    S.timer = setInterval(() => { const t = document.getElementById("sd-clk"); if (t) t.textContent = clock(Date.now() - G.start); }, 500);
  }
  const quit = () => (G.i === 0 && !G.answered ? hub() : confirmSheet("O'yindan chiqasizmi?", "Natija saqlanmaydi.", "Ha, chiqish", hub));

  function header(sub) {
    backTo(quit);
    return [el("div", { class: "qbar" },
      el("div", { class: "row" },
        el("button", { class: "x", onclick: quit, "aria-label": "Chiqish" }, icon("x")),
        el("div", { class: "grow" }, el("b", {}, G.practice ? "🎯 Qiyin kartalar" : TITLE[TUR]), el("div", { class: "hint" }, sub)),
        el("span", { class: "sd-ball" }, `⭐ ${G.ball}`), el("span", { class: "timer", id: "sd-clk" }, clock(Date.now() - G.start))),
      el("div", { class: "pbar", style: "margin-top:10px" }, el("i", { style: `width:${G.i / G.order.length * 100}%` })))];
  }

  function renderClue(answer) {
    const c = G.order[G.i];
    const n = c.belgi.length;
    if (!answer) { G.answered = false; if (!G.opts || G.optFor !== c.id) { G.opts = options(c, G.pool, 4); G.optFor = c.id; } }
    const worth = Math.max(1, 5 - (G.shown - 1));
    const nodes = header(`${G.i + 1} / ${G.order.length}-karta`);
    nodes.push(el("div", { class: "q" }, TUR === "shaxs" ? "Bu qaysi tarixiy shaxs?" : "Bu qaysi davlat?"));
    const upto = answer ? n : G.shown;
    for (let k = 0; k < upto; k++) {
      const b = c.belgi[k];
      nodes.push(el("div", { class: "sd-clue" + (!answer && k === G.shown - 1 && k > 0 ? " new" : "") },
        el("em", {}, String(k + 1)), el("div", { class: "grow" }, b.t, answer ? el("small", {}, pg(b.b)) : null,
          b.s ? el("span", { class: "sd-ex", style: "margin-left:0;display:block;margin-top:3px" }, "📝 imtihonda kelgan") : null)));
    }
    if (!answer && G.shown < n) {
      nodes.push(el("button", { class: "sd-more", onclick: () => { G.shown++; haptic("light"); renderClue(); } },
        `💡 Yana belgi (${G.shown + 1}/${n}) · hozir ${worth} ball, keyin ${Math.max(1, worth - 1)}`));
    }
    G.opts.forEach((o, k) => {
      let cls = "opt";
      if (answer) { cls += " static"; if (o === c.nom) cls += " right"; else if (o === answer.sel) cls += " wrong"; }
      nodes.push(el("button", { class: cls, onclick: () => { if (!answer) pick(o); } }, el("em", {}, "ABCD"[k]), el("span", { class: "pre grow" }, o)));
    });
    if (answer) {
      nodes.push(answer.ok ? el("div", { class: "expl" }, `✓ To'g'ri! +${answer.got} ball`)
        : el("div", { class: "expl", style: "background:#ff6b7812;border-color:#ff6b7833;color:#ffd0d4" }, `✗ To'g'ri javob: ${c.nom}`));
      nodes.push(passport(c, { upto: answer.shown }));
      const last = G.i + 1 >= G.order.length;
      nodes.push(el("div", { class: "nav" }, el("button", { class: "btn", onclick: nextCard }, last ? "Natija" : "Keyingi", icon(last ? "flag" : "right"))));
    } else nodes.push(el("div", { class: "hint", style: "text-align:center;margin-top:8px" }, `Hozir topsangiz: ${worth} ball`));
    show({ focus: true }, ...nodes);
  }

  function pick(o) {
    const c = G.order[G.i];
    const ok = o === c.nom;
    const got = ok ? Math.max(1, 5 - (G.shown - 1)) : 0;
    G.ball += got; G.max += 5; G.answered = true;
    G.res[c.id] = !ok ? 3 : G.shown <= 1 ? 0 : G.shown <= 3 ? 1 : 2;
    G.log.push({ c, ok, shown: G.shown });
    notify(ok ? "success" : "error");
    renderClue({ sel: o, ok, got, shown: G.shown });
  }

  function nextCard() {
    G.i++; G.shown = 1; G.opts = null;
    if (G.i >= G.order.length) return finish();
    renderClue();
  }

  /* ---------- 🎓 Sertifikat uslubi: I–III nomlar, a–c ta'riflar ---------- */
  const ROMAN = ["I", "II", "III"];
  async function playCert(code, name) {
    wait();
    let pool;
    try { pool = await cardsOf(code, TUR); } catch (e) { toast(e.message); return hub(); }
    if (pool.length < 3) { toast("Bu rejim uchun kamida 3 ta karta kerak."); return hub(); }
    const rounds = [];
    const used = new Set();
    for (let r = 0; r < 5; r++) {
      const left = shuffle(pool.filter((c) => !used.has(c.id)));
      const src = left.length >= 3 ? left : shuffle(pool.slice());
      const first = src[0];
      /* bir toifadagilar (hukmdor bilan hukmdor) — imtihondagidek qiyinroq */
      const mates = src.slice(1).filter((c) => c.toifa === first.toifa);
      const rest = src.slice(1).filter((c) => c.toifa !== first.toifa);
      const three = [first, ...mates, ...rest].slice(0, 3);
      three.forEach((c) => used.add(c.id));
      const clue = three.map((c) => c.belgi[Math.floor(Math.random() * c.belgi.length)]);
      const perm = shuffle([0, 1, 2]); /* perm[k] = k-chi ta'rif qaysi kartaniki */
      const letters = ["a", "b", "c"];
      const correct = three.map((_, ci) => letters[perm.indexOf(ci)]).join("");
      const opts = new Set([correct]);
      const all = ["abc", "acb", "bac", "bca", "cab", "cba"];
      for (const x of shuffle(all.slice())) { if (opts.size >= 4) break; opts.add(x); }
      rounds.push({ three, clue, perm, correct, opts: shuffle([...opts]) });
    }
    Object.assign(G, { code, name, pool, order: rounds, i: 0, ball: 0, max: 0, res: {}, log: [], start: Date.now(), practice: false, mode: "cert", answered: false });
    closing(true);
    stopTimer();
    renderCert();
    S.timer = setInterval(() => { const t = document.getElementById("sd-clk"); if (t) t.textContent = clock(Date.now() - G.start); }, 500);
  }

  const fmtOpt = (s) => s.split("").map((l, k) => `${ROMAN[k]}–${l}`).join(", ");
  function renderCert(answer) {
    const R = G.order[G.i];
    if (!answer) G.answered = false;
    const nodes = header(`${G.i + 1} / ${G.order.length}-savol`);
    nodes.push(el("div", { class: "q" }, TUR === "shaxs"
      ? "Quyidagi tarixiy shaxslar faoliyati bilan bog'liq ma'lumotlar to'g'ri ko'rsatilgan javobni aniqlang."
      : "Quyidagi davlatlar bilan bog'liq ma'lumotlar to'g'ri ko'rsatilgan javobni aniqlang."));
    nodes.push(el("div", { class: "card sd-cert" },
      R.three.map((c, k) => el("div", {}, el("b", {}, `${ROMAN[k]}. `), c.nom)),
      el("hr", { style: "border:none;border-top:1px solid var(--line);margin:8px 0" }),
      R.perm.map((ci, k) => el("div", {}, el("b", {}, `${"abc"[k]}) `), R.clue[ci].t, answer ? el("span", { class: "sd-pg" }, ` (${pg(R.clue[ci].b)})`) : null))));
    R.opts.forEach((o, k) => {
      let cls = "opt";
      if (answer) { cls += " static"; if (o === R.correct) cls += " right"; else if (o === answer.sel) cls += " wrong"; }
      nodes.push(el("button", { class: cls, onclick: () => { if (!answer) pickCert(o); } }, el("em", {}, "ABCD"[k]), el("span", { class: "grow" }, fmtOpt(o))));
    });
    if (answer) {
      nodes.push(answer.ok ? el("div", { class: "expl" }, "✓ To'g'ri! +5 ball")
        : el("div", { class: "expl", style: "background:#ff6b7812;border-color:#ff6b7833;color:#ffd0d4" }, `✗ To'g'ri javob: ${fmtOpt(R.correct)}`));
      const last = G.i + 1 >= G.order.length;
      nodes.push(el("div", { class: "nav" }, el("button", { class: "btn", onclick: () => { G.i++; if (G.i >= G.order.length) finish(); else renderCert(); } },
        last ? "Natija" : "Keyingi", icon(last ? "flag" : "right"))));
    }
    show({ focus: true }, ...nodes);
  }

  function pickCert(o) {
    const R = G.order[G.i];
    const ok = o === R.correct;
    G.ball += ok ? 5 : 0; G.max += 5; G.answered = true;
    R.three.forEach((c, k) => {
      const wrongHere = o[k] !== R.correct[k];
      G.res[c.id] = Math.max(G.res[c.id] === undefined ? 0 : G.res[c.id], wrongHere ? 3 : 0);
      if (wrongHere) G.log.push({ c, ok: false });
    });
    notify(ok ? "success" : "error");
    renderCert({ sel: o, ok });
  }

  /* ---------- natija ---------- */
  async function finish() {
    stopTimer(); closing(false);
    const ms = Date.now() - G.start;
    const key = setKey(G.code, TUR);
    let r = null;
    try {
      r = await api("/api/sd/finish", { method: "POST", body: JSON.stringify({ set: key, ball: G.ball, max: G.max, ms, res: G.res, practice: G.practice }) });
      if (r && r.weak && IDX) IDX.weak[key] = r.weak;
    } catch (e) { toast(e.message); }
    const pct = !G.practice && r && r.pct !== undefined ? r.pct : Math.round(G.ball * 100 / Math.max(1, G.max));
    const missed = [...new Map(G.log.filter((x) => !x.ok).map((x) => [x.c.id, x.c])).values()];
    const again = () => (G.mode === "cert" ? playCert(G.code, G.name) : playClues(G.code, G.name));
    const nodes = [
      el("div", { class: "big" }, el("div", { class: "score", style: `--p:${pct}` },
        el("i", {}, el("b", {}, `${pct}%`), el("small", {}, `${G.ball} / ${G.max} ball`)))),
      !G.practice && r && r.record ? el("div", { style: "text-align:center;margin-bottom:8px" }, el("span", { class: "lvl" }, "🏆 Yangi shaxsiy rekord!")) : null,
      G.practice ? el("div", { class: "hint", style: "text-align:center;margin-bottom:8px" }, "Mashq natijasi reytingga kirmaydi.") : null,
      el("div", { class: "stats" },
        el("div", {}, clock(ms), el("small", {}, "Vaqt")),
        el("div", {}, !G.practice && r && r.best ? `${r.best.rank}` : "—", el("small", {}, r && r.players ? `O'rningiz (${r.players} kishi)` : "O'rningiz")),
        el("div", {}, !G.practice && r && r.best ? `${r.best.pct}%` : "—", el("small", {}, "Eng yaxshi natija"))),
    ];
    if (missed.length) {
      nodes.push(el("div", { class: "sec" }, "🔴 Adashganlaringiz — pasporti bilan"));
      missed.forEach((c) => nodes.push(passport(c)));
    }
    const weak = (IDX && IDX.weak[key]) || [];
    if (weak.length) nodes.push(el("button", { class: "btn", onclick: () => playClues(G.code, G.name, { ids: weak, practice: true }) }, `🎯 Qiyin kartalarim (${weak.length} ta)`));
    nodes.push(el("button", { class: weak.length ? "btn alt" : "btn", onclick: again }, icon("refresh"), "Qayta o'ynash"),
      el("button", { class: "btn alt", onclick: () => hub() }, "🕵️ Boshqa to'plam"));
    screen(TITLE[TUR], G.name, () => hub(), ...nodes);
  }

  OQ.shaxs = hub;
  if (window.SD_GO) { const t = window.SD_GO; window.SD_GO = null; hub(t); }
})();
