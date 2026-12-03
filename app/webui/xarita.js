/* Veb-ilova: Xarita o'yini. Xaritada so'ralgan joyni topib bosish: vaqt, foiz, shaxsiy rekord va o'rin.
   Xaritalar: /api/x/map/{uzb|dunyo} (Natural Earth asosida). oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.xarita) return;
  const { screen, empty, pc, wait, toOrigin } = OQ.u;
  const NS = "http://www.w3.org/2000/svg";
  const sv = (tag, attrs) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    return n;
  };

  /* ---------- uslub (bir marta) ---------- */
  (function css() {
    if (document.getElementById("xr-css")) return;
    const st = document.createElement("style");
    st.id = "xr-css";
    st.textContent = `
      .xr-wrap { position:relative; margin:8px -16px 0; border-top:1px solid var(--line); border-bottom:1px solid var(--line);
        background:radial-gradient(120% 90% at 50% 40%,#0f2a55,#081631); overflow:hidden; }
      .xr-wrap svg.xr { display:block; width:100%; touch-action:none; user-select:none; -webkit-user-select:none; cursor:grab; }
      .xr path, .xr circle { vector-effect:non-scaling-stroke; stroke-linejoin:round; }
      .xr .ctx { fill:#1b2c4f; stroke:#2b416d; stroke-width:.6; }
      .xr .it { fill:#2a4a85; stroke:#7fa6e8; stroke-width:.9; transition:fill .2s; cursor:pointer; }
      .xr .it.bg { fill:#22406f; cursor:default; }
      .xr .it.out { fill:#1b2c4f; stroke:#2b416d; stroke-width:.6; }
      .xr .water { fill:#0c2a5c; stroke:#4f8fe0; stroke-width:.7; pointer-events:none; }
      .xr .riv { fill:none; stroke:#5aa8ff; stroke-width:1.5; opacity:.85; pointer-events:none; }
      .xr .hl { fill:none; stroke:#f5c04e; stroke-width:1.5; stroke-dasharray:5 4; opacity:.75; pointer-events:none; }
      .xr .it.dot { fill:#f1f5ff; stroke:#0b1730; stroke-width:1.5; }
      .xr .it.ok1 { fill:#2fd38c; } .xr .it.ok2 { fill:#c9d94a; } .xr .it.ok3 { fill:#ffb84a; } .xr .it.miss { fill:#ff6b78; }
      .xr .it.hit { fill:#ff6b78; } .xr .it.show { animation:xrBlink .45s 4 alternate; }
      .xr .it.learn { fill:#f5c04e; }
      @keyframes xrBlink { from { fill:#ff6b78; } to { fill:#ffe19a; } }
      .xr text.lb { font-weight:800; fill:#fff; paint-order:stroke; stroke:#060e22; stroke-width:3px; text-anchor:middle; pointer-events:none; }
      .xr-ask { display:flex; align-items:center; gap:10px; margin-top:8px; padding:12px 14px; border-radius:16px;
        background:linear-gradient(90deg,#1d63e0,#3b8cff); box-shadow:0 8px 22px #2f6fe044; }
      .xr-ask small { display:block; color:#d9e9ff; font-size:12px; } .xr-ask b { font-size:18px; line-height:1.2; }
      .xr-zoom { position:absolute; left:10px; bottom:10px; display:flex; flex-direction:column; gap:6px; }
      .xr-zoom button { width:38px; height:38px; border-radius:12px; border:1px solid var(--line2); background:#0b1730dd; color:var(--t);
        font-size:20px; font-weight:800; cursor:pointer; }
      .xr-say { position:absolute; left:50%; top:10px; transform:translateX(-50%); background:#0b1730ee; border:1px solid var(--line2);
        padding:7px 14px; border-radius:16px; font-size:13.5px; font-weight:700; width:max-content; max-width:92%; text-align:center;
        pointer-events:none; opacity:0; transition:opacity .2s; }
      .xr-say.on { opacity:1; } .xr-say.bad { color:#ffd0d4; border-color:#ff6b7866; } .xr-say.good { color:#c8f5e0; border-color:#2fd38c66; }
      .xr-era { display:none; position:absolute; right:10px; bottom:10px; background:#f5c04e; color:#3a2600; font-weight:800;
        font-size:13px; padding:6px 12px; border-radius:99px; pointer-events:none; box-shadow:0 4px 14px #0008; }
      .xr-eras { display:flex; gap:6px; overflow-x:auto; margin-top:8px; padding-bottom:2px; }
      .xr-eras button { flex:none; border:1px solid var(--line2); background:#ffffff0a; color:var(--t); border-radius:99px; padding:7px 12px;
        font:inherit; font-size:13px; font-weight:700; cursor:pointer; }
      .xr-eras button.on { background:#f5c04e22; border-color:#f5c04e88; color:var(--gold); }
      .xr-legend { display:flex; flex-wrap:wrap; gap:6px 12px; margin:10px 0 0; font-size:12px; color:var(--h); }
      .xr-legend i { display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:5px; vertical-align:-1px; }`;
    document.head.append(st);
  })();

  /* ---------- ma'lumot ---------- */
  const MAPS = {};
  async function loadMap(name) {
    if (!MAPS[name]) MAPS[name] = await api(`/api/x/map/${name}`);
    return MAPS[name];
  }
  /* [sarlavha, [[xarita fayli, to'plam], ...]] */
  const GROUPS = [
    ["🇺🇿 O'zbekiston", [["uzb", "viloyat"], ["uzb", "shahar"]]],
    ["🌍 Dunyo", ["markaziy", "osiyo", "yevropa", "afrika", "shamerika", "jamerika", "okeaniya", "dunyo"].map((k) => ["dunyo", k])],
    ["📜 Tarixiy xaritalar", [["tarix", "tviloyat"], ["tarix", "tshahar"], ["davlat", "davlat"]]],
  ];
  const ICON = { viloyat: "🗺", shahar: "🏙", markaziy: "🏔", osiyo: "🌏", yevropa: "🏰", afrika: "🌍", shamerika: "🗽", jamerika: "🌎", okeaniya: "🏝", dunyo: "🌐", tviloyat: "🏛", tshahar: "🏺", davlat: "👑" };
  const fmt = (ms) => clock(ms);

  /* ---------- bosh ekran ---------- */
  async function hub() {
    stopTimer(); closing(false);
    wait();
    let maps, best = {};
    try {
      const files = [...new Set(GROUPS.flatMap(([, list]) => list.map(([m]) => m)))];
      await Promise.all(files.map(loadMap));
      maps = true;
      best = (await api("/api/x/best")).best || {};
    } catch (e) { toast(e.message); if (!maps) return toOrigin(); }
    const nodes = [];
    GROUPS.forEach(([title, list]) => {
      nodes.push(el("div", { class: "sec" }, title));
      for (const [file, key] of list) {
        const set = MAPS[file] && MAPS[file].sets.find((s) => s.key === key);
        if (!set) continue;
        const b = best[key];
        nodes.push(el("div", { class: "card tap", onclick: () => choose(file, key) },
          el("div", { class: "row" },
            el("div", { style: "font-size:24px;width:34px;text-align:center;flex:none" }, ICON[key] || "🗺"),
            el("div", { class: "grow" }, el("b", {}, set.title), el("div", { class: "hint" }, set.eras ? `${set.ids.length} ta davlat, ${MAPS[file].eras.length} ta davr` : `${set.ids.length} ta joy`)),
            b === undefined ? el("span", { class: "tag" }, "Yangi") : el("b", { style: `color:${pc(b)}` }, `${b}%`),
            icon("chev"))));
      }
    });
    screen("🗺 Xarita o'yini", "Xaritada so'ralgan joyni toping. Birinchi urinishda topilganlari hisoblanadi.", toOrigin, ...nodes);
  }

  function choose(mapName, key) {
    const set = MAPS[mapName].sets.find((s) => s.key === key);
    const close = () => m.remove();
    const m = el("div", { class: "modal", onclick: (e) => { if (e.target === m) close(); } },
      el("div", { class: "sheet" }, el("h2", {}, `${ICON[key] || "🗺"} ${set.title}`),
        el("div", { class: "hint" }, `${set.ids.length} ta joy. O'yinda vaqt va natija hisoblanadi, o'rganishda esa joyni bosib nomini ko'rasiz.`),
        set.note ? el("div", { class: "hint", style: "margin-top:6px;color:var(--gold2)" }, "ℹ️ " + set.note) : null,
        el("button", { class: "btn", onclick: () => { close(); play(mapName, key, false); } }, icon("play"), "O'yinni boshlash"),
        el("button", { class: "btn alt", onclick: () => { close(); play(mapName, key, true); } }, "📖 O'rganish"),
        el("button", { class: "btn alt", onclick: close }, "Bekor qilish")));
    document.body.append(m);
  }

  /* ---------- xarita chizish va surish/kattalashtirish ---------- */
  function buildMap(data, set, onTap) {
    const isDots = !!set.dots;
    const toBox = (a) => ({ x: a[0], y: a[1], w: a[2], h: a[3] });
    let base = toBox(set.vb);
    const svg = sv("svg", { class: "xr" });
    const gCtx = sv("g"), gIt = sv("g"), gWat = sv("g"), gDot = sv("g"), gLb = sv("g");
    svg.append(gCtx, gIt, gWat, gDot, gLb);
    if (data.ctx) gCtx.append(sv("path", { class: "ctx", d: data.ctx }));
    /* tarixiy xaritada: suvlar, daryolar va hozirgi O'zbekiston chegarasi (bosilmaydi) */
    if (data.water) gWat.append(sv("path", { class: "water", d: data.water }));
    if (data.rivers) gWat.append(sv("path", { class: "riv", d: data.rivers }));
    if (data.hl) gWat.append(sv("path", { class: "hl", d: data.hl }));
    const nodes = {}, dots = [];
    const want = new Set(set.ids);
    for (const it of data.items) {
      const p = sv("path", { class: "it" + (isDots ? " bg" : !want.has(it.id) ? " bg out" : ""), d: it.d });
      gIt.append(p);
      if (!isDots && want.has(it.id)) { p.dataset.id = it.id; nodes[it.id] = [p]; }
    }
    if (isDots) {
      for (const d of data.dots) {
        const c = sv("circle", { class: "it dot", cx: d.x, cy: d.y, r: 1 });
        c.dataset.id = d.id; c.dataset.dot = "1"; nodes[d.id] = [c]; dots.push(c); gDot.append(c);
      }
    }
    const wrap = el("div", { class: "xr-wrap" });
    const say = el("div", { class: "xr-say" });
    const eraChip = el("div", { class: "xr-era" });
    let vb = Object.assign({}, base), tiny = [];
    const zoomBtns = el("div", { class: "xr-zoom" },
      el("button", { onclick: () => zoomAt(0.6) }, "+"), el("button", { onclick: () => zoomAt(1 / 0.6) }, "−"),
      el("button", { onclick: () => { fitBase(); apply(); }, style: "font-size:15px" }, "⤢"));
    wrap.append(svg, say, zoomBtns, eraChip);

    function fitBase() {
      const r = wrap.getBoundingClientRect();
      const W = r.width || 360;
      /* telefonda xarita balandroq bo'lsin: bir oz kattalashtiriladi, chetlarini surib ko'rish mumkin */
      const H = Math.min(window.innerHeight * 0.6, Math.max(W * base.h / base.w, W * 0.8));
      svg.style.height = H + "px";
      const asp = W / H;
      vb = Object.assign({}, base);
      if (vb.w / vb.h < asp) { const nw = vb.h * asp; vb.x -= (nw - vb.w) / 2; vb.w = nw; }
      else { const nh = vb.w / asp; vb.y -= (nh - vb.h) / 2; vb.h = nh; }
      vb.min = vb.w / 14; vb.max = vb.w * 1.3; vb.asp = asp;
      const cover = Math.max(vb.w / base.w, vb.h / base.h);
      if (cover > 1) {
        const k = 1 / Math.min(set.zoom || 1.2, cover), cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2;
        vb.w *= k; vb.h *= k; vb.x = cx - vb.w / 2; vb.y = cy - vb.h / 2;
      }
    }
    function apply() {
      svg.setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
      const r = wrap.getBoundingClientRect().width || 360;
      const u = vb.w / r; /* 1 ekran pikselining xaritadagi o'lchami */
      for (const c of dots) c.setAttribute("r", 7 * u);
      for (const c of tiny) c.setAttribute("r", 6 * u);
      for (const t of gLb.children) { t.setAttribute("font-size", 13 * u); }
    }
    function zoomAt(f, cx, cy) {
      const nw = Math.min(vb.max, Math.max(vb.min, vb.w * f));
      const k = nw / vb.w;
      if (cx === undefined) { cx = vb.x + vb.w / 2; cy = vb.y + vb.h / 2; }
      vb.x = cx - (cx - vb.x) * k; vb.y = cy - (cy - vb.y) * k; vb.w = nw; vb.h = nw / vb.asp;
      apply();
    }
    const toMap = (clientX, clientY) => {
      const r = svg.getBoundingClientRect();
      return [vb.x + (clientX - r.left) * vb.w / r.width, vb.y + (clientY - r.top) * vb.h / r.height];
    };

    /* sensor: bitta barmoq — surish, ikki barmoq — kattalashtirish, qimirlamay bosish — tanlash */
    const pts = new Map();
    let moved = 0, pinch = null, downTarget = null;
    svg.addEventListener("pointerdown", (e) => {
      try { svg.setPointerCapture(e.pointerId); } catch (err) {}
      pts.set(e.pointerId, [e.clientX, e.clientY]);
      if (pts.size === 1) { moved = 0; downTarget = e.target; }
      if (pts.size === 2) {
        const [a, b] = [...pts.values()];
        pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), w: vb.w };
        moved = 99;
      }
    });
    svg.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      const prev = pts.get(e.pointerId);
      pts.set(e.pointerId, [e.clientX, e.clientY]);
      if (pts.size === 1) {
        const dx = e.clientX - prev[0], dy = e.clientY - prev[1];
        moved += Math.abs(dx) + Math.abs(dy);
        if (moved > 6) {
          const r = svg.getBoundingClientRect();
          vb.x -= dx * vb.w / r.width; vb.y -= dy * vb.h / r.height; apply();
        }
      } else if (pts.size === 2 && pinch) {
        const [a, b] = [...pts.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
        const [cx, cy] = toMap((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        zoomAt((pinch.w * pinch.d / d) / vb.w, cx, cy);
      }
    });
    const up = (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.delete(e.pointerId);
      if (pts.size < 2) pinch = null;
      if (pts.size === 0 && moved <= 6 && downTarget && downTarget.dataset && downTarget.dataset.id) onTap(downTarget.dataset.id);
      if (pts.size === 0) downTarget = null;
    };
    svg.addEventListener("pointerup", up);
    svg.addEventListener("pointercancel", (e) => { pts.delete(e.pointerId); moved = 99; pinch = null; });
    svg.addEventListener("wheel", (e) => {
      e.preventDefault();
      const [cx, cy] = toMap(e.clientX, e.clientY);
      zoomAt(e.deltaY > 0 ? 1.18 : 1 / 1.18, cx, cy);
    }, { passive: false });

    let sayT = null;
    const api_ = {
      wrap, nodes,
      mount() {
        fitBase();
        /* juda kichik davlatlar uchun bosiladigan doiracha */
        if (!isDots) {
          const lim = base.w * 0.011;
          for (const it of data.items) {
            if (!want.has(it.id)) continue;
            const bb = nodes[it.id][0].getBBox();
            if (Math.max(bb.width, bb.height) < lim) {
              const c = sv("circle", { class: "it", cx: it.lx, cy: it.ly, r: 1, "fill-opacity": ".85" });
              c.dataset.id = it.id; nodes[it.id].push(c); tiny.push(c); gDot.append(c);
            }
          }
        }
        /* kichik joylar kattalari ostida qolmasin: kattadan kichikka qarab chiziladi */
        const parts = [...gIt.children].map((n) => { const b = n.getBBox(); return [b.width * b.height, n]; });
        parts.sort((a, b) => b[0] - a[0]).forEach(([, n]) => gIt.append(n));
        apply();
      },
      mark(id, cls) { for (const n of nodes[id] || []) { n.classList.remove("hit", "show", "learn"); if (cls) n.classList.add(...cls.split(" ")); } },
      flash(id, cls, ms) {
        for (const n of nodes[id] || []) n.classList.add(cls);
        setTimeout(() => { for (const n of nodes[id] || []) n.classList.remove(cls); }, ms || 600);
      },
      label(id, text) {
        const it = isDots ? data.dots.find((d) => d.id === id) : data.items.find((d) => d.id === id);
        if (!it) return;
        const t = sv("text", { class: "lb", x: isDots ? it.x : it.lx, y: (isDots ? it.y : it.ly) - (isDots ? 10 * vb.w / (wrap.getBoundingClientRect().width || 360) : 0) });
        t.textContent = text; gLb.append(t); apply();
      },
      clearLabels() { gLb.replaceChildren(); },
      say(text, kind) {
        say.textContent = text; say.className = "xr-say on" + (kind ? " " + kind : "");
        clearTimeout(sayT); sayT = setTimeout(() => (say.className = "xr-say"), Math.max(1800, text.length * 55));
      },
      /* davlatlar xaritasi: faqat shu davr davlatlari ko'rinadi */
      showEra(era) {
        for (const it of data.items) for (const n of nodes[it.id] || []) n.style.display = it.era === era.key ? "" : "none";
        eraChip.textContent = "🕰 " + era.title; eraChip.style.display = "block";
        base = toBox(era.vb); fitBase(); apply();
      },
      focus(id) {
        const n = (nodes[id] || [])[0];
        if (!n) return;
        const bb = n.getBBox();
        const cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2;
        const w = Math.min(vb.w, Math.max(vb.min * 2, bb.width * 4));
        vb.w = w; vb.h = w / vb.asp; vb.x = cx - w / 2; vb.y = cy - vb.h / 2; apply();
      },
    };
    return api_;
  }

  /* ---------- o'yin ---------- */
  const G = {};
  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }

  async function play(mapName, key, learn) {
    wait();
    let data;
    try { data = await loadMap(mapName); } catch (e) { toast(e.message); return hub(); }
    const set = data.sets.find((s) => s.key === key);
    const names = {}, info = {};
    for (const it of set.dots ? data.dots : data.items) { names[it.id] = it.name; if (it.info) info[it.id] = it.info; }
    /* davlatlar xaritasi: savollar davrlar tartibida, har davr ichida aralash */
    const eras = set.eras ? data.eras : null;
    const eraOf = {};
    if (eras) for (const it of data.items) eraOf[it.id] = eras.find((e) => e.key === it.era);
    const order = eras ? eras.flatMap((e) => shuffle(set.ids.filter((id) => eraOf[id] === e))) : shuffle(set.ids.slice());
    Object.assign(G, { mapName, key, learn, set, names, info, eraOf, order, i: 0, tries: 0, era: null,
      first: 0, missed: [], start: Date.now(), done: false, doneIds: new Set() });
    const hlNote = data.hl ? el("span", {}, el("i", { style: "background:none;border:1.5px dashed #f5c04e" }), "hozirgi O'zbekiston chegarasi") : null;

    const ask = el("div", { class: "xr-ask" });
    const prog = el("div", { class: "pbar", style: "margin-top:10px" }, el("i", { style: "width:0%" }));
    const clk = el("span", { class: "timer" }, "00:00");
    const map = buildMap(data, set, learn ? onLearn : onTap);
    G.map = map;
    const eraTabs = eras ? el("div", { class: "xr-eras" }, eras.map((e, k) => el("button", { class: k ? "" : "on", onclick: (ev) => {
      for (const b of eraTabs.children) b.classList.toggle("on", b === ev.currentTarget);
      map.clearLabels(); map.showEra(e);
    } }, e.title))) : null;
    const quit = () => (learn || G.i === 0 ? hub() : confirmSheet("O'yindan chiqasizmi?", "Natija saqlanmaydi.", "Ha, chiqish", hub));
    backTo(quit);
    show({ focus: true },
      el("div", { class: "row" },
        el("button", { class: "x", onclick: quit, "aria-label": "Chiqish" }, icon("x")),
        el("div", { class: "grow" }, el("b", {}, set.title), el("div", { class: "hint", id: "xr-cnt" }, learn ? "O'rganish: joyni bosing" : `0 / ${set.ids.length}`)),
        learn ? null : clk),
      learn ? null : prog,
      learn ? el("div", { class: "xr-ask" }, el("div", { class: "grow" }, el("small", {}, "📖 O'rganish"), el("b", {}, "Joyni bosing — nomi chiqadi"))) : ask,
      learn && eras ? eraTabs : null,
      map.wrap,
      learn ? el("div", { class: "xr-legend" }, hlNote) : null,
      learn ? el("div", { class: "nav" }, el("button", { class: "btn", onclick: () => play(mapName, key, false) }, icon("play"), "Endi o'yinni boshlash"))
        : el("div", { class: "xr-legend" }, hlNote,
          el("span", {}, el("i", { style: "background:#2fd38c" }), "1-urinishda"),
          el("span", {}, el("i", { style: "background:#c9d94a" }), "2-urinishda"),
          el("span", {}, el("i", { style: "background:#ffb84a" }), "3-urinishda"),
          el("span", {}, el("i", { style: "background:#ff6b78" }), "topilmadi")));
    map.mount();
    if (eras) map.showEra(eras[0]);
    if (learn) return;
    closing(true);
    const cnt = document.getElementById("xr-cnt");
    function render() {
      const id = G.order[G.i];
      const era = G.eraOf[id];
      if (era && G.era !== era) { G.era = era; map.showEra(era); }
      const lead = G.tries ? `Yana urinib ko'ring (${3 - G.tries} ta qoldi)` : era ? `Toping · ${era.title}:` : "Toping:";
      ask.replaceChildren(el("div", { class: "grow" }, el("small", {}, lead), el("b", {}, names[id])));
      cnt.textContent = `${G.i} / ${G.order.length}`;
      prog.firstChild.style.width = `${G.i / G.order.length * 100}%`;
    }
    G.render = render;
    render();
    stopTimer();
    S.timer = setInterval(() => (clk.textContent = fmt(Date.now() - G.start)), 500);
  }

  function onLearn(id) {
    const m = G.map;
    m.clearLabels();
    for (const k of Object.keys(m.nodes)) m.mark(k, null);
    m.mark(id, "learn");
    m.label(id, G.names[id]);
    if (G.info[id]) m.say(G.info[id]);
    haptic("light");
  }

  function onTap(id) {
    if (G.done) return;
    const m = G.map, target = G.order[G.i];
    const doneIds = G.doneIds;
    if (doneIds.has(id)) { m.say(G.names[id]); return; }
    if (id === target) {
      G.tries === 0 && G.first++;
      m.mark(id, ["ok1", "ok2", "ok3"][G.tries]);
      notify("success");
      m.say("✓ " + G.names[id] + (G.info[id] ? " — " + G.info[id] : ""), "good");
      return next();
    }
    G.tries++;
    notify("error");
    m.flash(id, "hit", 500);
    m.say(`✗ Bu — ${G.names[id]}`, "bad");
    if (G.tries >= 3) {
      G.missed.push(target);
      m.mark(target, "miss show");
      return next();
    }
    G.render();
  }

  function next() {
    G.doneIds.add(G.order[G.i]);
    G.i++; G.tries = 0;
    if (G.i >= G.order.length) return finish();
    G.render();
  }

  async function finish() {
    G.done = true; stopTimer(); closing(false);
    const ms = Date.now() - G.start;
    const total = G.order.length;
    G.render && (document.getElementById("xr-cnt").textContent = `${total} / ${total}`);
    let r = null;
    try {
      r = await api("/api/x/finish", { method: "POST", body: JSON.stringify({ set: G.key, first_try: G.first, ms }) });
    } catch (e) { toast(e.message); }
    const pct = r ? r.pct : Math.round(G.first * 100 / total);
    const again = () => play(G.mapName, G.key, false);
    const nodes = [
      el("div", { class: "big" }, el("div", { class: "score", style: `--p:${pct}` },
        el("i", {}, el("b", {}, `${pct}%`), el("small", {}, `${G.first} / ${total} birinchi urinishda`)))),
      r && r.record ? el("div", { style: "text-align:center;margin-bottom:8px" }, el("span", { class: "lvl" }, "🏆 Yangi shaxsiy rekord!")) : null,
      el("div", { class: "stats" },
        el("div", {}, fmt(ms), el("small", {}, "Vaqt")),
        el("div", {}, r && r.best ? `${r.best.rank}` : "—", el("small", {}, r ? `O'rningiz (${r.players} kishi)` : "O'rningiz")),
        el("div", {}, r && r.best ? `${r.best.pct}%` : "—", el("small", {}, "Eng yaxshi natija"))),
    ];
    if (G.missed.length) {
      nodes.push(el("div", { class: "card" }, el("b", {}, "🔴 Topilmaganlar"),
        el("div", { class: "hint pre", style: "margin-top:6px" }, G.missed.map((id) => G.names[id] + (G.eraOf[id] ? ` (${G.eraOf[id].title})` : "")).join(", "))));
    }
    nodes.push(el("button", { class: "btn", onclick: again }, icon("refresh"), "Qayta o'ynash"),
      el("button", { class: "btn alt", onclick: () => play(G.mapName, G.key, true) }, "📖 O'rganish"),
      el("button", { class: "btn alt", onclick: hub }, "🗺 Boshqa xarita"));
    screen(G.set.title, null, hub, ...nodes);
  }

  OQ.xarita = hub;
  if (window.XR_GO) { window.XR_GO = false; hub(); }
})();
