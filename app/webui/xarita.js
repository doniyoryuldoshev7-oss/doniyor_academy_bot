/* Veb-ilova: Xarita o'yini. Xaritada so'ralgan joyni topib bosish: vaqt, foiz, shaxsiy rekord va o'rin.
   Xaritalar: /api/x/map/{uzb|dunyo|tarix|davlat} (Natural Earth asosida), relyef fon rasmi /app/x/{nom}.jpg.
   Aqlli yordam: xato bosilsa — qaysi tomonda va necha km uzoqda; 2-xatodan keyin maslahat doirasi;
   topilgan joy nomi xaritada qoladi; «Qiyin joylarim» — o'quvchi ko'p adashgan joylar (serverda saqlanadi).
   oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.xarita) return;
  const { screen, pc, wait, toOrigin } = OQ.u;
  const NS = "http://www.w3.org/2000/svg";
  const sv = (tag, attrs) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    return n;
  };
  /* Har hudud o'z rangida (qo'shnilar har xil). Natija ranglari (yashil, sariq, to'q sariq, qizil) bilan adashmasin. */
  const PAL = ["#4f8dff", "#a06cff", "#22b5d6", "#e0c48c", "#d68ff0", "#7f8cff"];

  /* ---------- uslub (bir marta) ---------- */
  (function css() {
    if (document.getElementById("xr-css")) return;
    const st = document.createElement("style");
    st.id = "xr-css";
    st.textContent = `
      .xr-wrap { position:relative; margin:8px -16px 0; border-top:1px solid var(--line); border-bottom:1px solid var(--line);
        background:#0a1631; overflow:hidden; }
      .xr-wrap svg.xr { display:block; width:100%; touch-action:none; user-select:none; -webkit-user-select:none; cursor:grab; }
      .xr path, .xr circle { vector-effect:non-scaling-stroke; stroke-linejoin:round; }
      .xr image { pointer-events:none; }
      .xr .ctx { fill:#050d24; fill-opacity:.42; stroke:#dfe9ff; stroke-opacity:.35; stroke-width:.6; pointer-events:none; }
      .xr .ctx.line { fill:none; stroke:#ffffff; stroke-opacity:.17; }
      .xr .it { fill-opacity:.34; stroke:#ffffff; stroke-opacity:.85; stroke-width:1; transition:fill .25s, fill-opacity .25s; cursor:pointer; }
      ${PAL.map((c, i) => `.xr .it.c${i} { fill:${c}; }`).join(" ")}
      .xr.vivid .it { fill-opacity:.56; }
      .xr .it.bg { fill-opacity:.24; stroke-opacity:.55; cursor:default; }
      .xr .it.out { fill:#050d24; fill-opacity:.42; stroke:#dfe9ff; stroke-opacity:.3; stroke-width:.6; cursor:default; }
      .xr .water { fill:#2c73b8; stroke:#a9d6ff; stroke-opacity:.55; stroke-width:.5; pointer-events:none; }
      .xr .riv { fill:none; stroke:#6cc4ff; stroke-width:1.4; opacity:.9; pointer-events:none; }
      .xr .hl { fill:none; stroke:#f5c04e; stroke-width:1.6; stroke-dasharray:5 4; opacity:.8; pointer-events:none; }
      .xr .it.dot { fill:#ffffff; fill-opacity:1; stroke:#0b1730; stroke-width:1.6; }
      .xr .it.ok1 { fill:#2fd38c; fill-opacity:.92; } .xr .it.ok2 { fill:#c9d94a; fill-opacity:.92; }
      .xr .it.ok3 { fill:#ffb84a; fill-opacity:.92; } .xr .it.miss { fill:#ff6b78; fill-opacity:.92; }
      .xr .it.hit { fill:#ff6b78; fill-opacity:.85; } .xr .it.show { animation:xrBlink .45s 4 alternate; }
      .xr .it.learn { fill:#f5c04e; fill-opacity:.92; }
      @keyframes xrBlink { from { fill:#ff6b78; } to { fill:#ffe19a; } }
      .xr text { pointer-events:none; text-anchor:middle; dominant-baseline:central; paint-order:stroke; stroke-linejoin:round; }
      .xr text.lb { font-weight:800; fill:#fff; stroke:#060e22; stroke-width:3px; }
      .xr text.pin { font-weight:700; fill:#fff; stroke:#06102acc; stroke-width:2.6px; }
      .xr text.geo { font-style:italic; font-weight:600; stroke:#06102a99; stroke-width:2.4px; letter-spacing:.03em; }
      .xr text.geo.sea, .xr text.geo.ocean { fill:#cbe6ff; } .xr text.geo.ocean { letter-spacing:.18em; font-weight:700; opacity:.8; }
      .xr text.geo.des { fill:#ffe4a8; } .xr text.geo.mtn { fill:#ffe3cc; } .xr text.geo.riv { fill:#a9e0ff; }
      .xr .hint { fill:#f5c04e1f; stroke:#f5c04e; stroke-width:2; stroke-dasharray:7 5; pointer-events:none; animation:xrPulse 1s infinite alternate; }
      @keyframes xrPulse { from { stroke-opacity:1; } to { stroke-opacity:.35; } }
      .xr .fx { fill:none; stroke:#2fd38c; stroke-width:3; pointer-events:none; transform-box:fill-box; transform-origin:center;
        animation:xrRip .75s ease-out forwards; }
      .xr .fx.bad { stroke:#ff6b78; }
      @keyframes xrRip { from { transform:scale(.15); opacity:1; } to { transform:scale(1.5); opacity:0; } }
      .xr-ask { display:flex; align-items:center; gap:10px; margin-top:8px; padding:12px 14px; border-radius:16px;
        background:linear-gradient(90deg,#1d63e0,#3b8cff); box-shadow:0 8px 22px #2f6fe044; }
      .xr-ask small { display:block; color:#d9e9ff; font-size:12px; } .xr-ask b { font-size:18px; line-height:1.2; }
      .xr-ask .fl { margin-right:6px; }
      .xr-ask button { flex:none; border:1px solid #ffffff55; background:#ffffff22; color:#fff; border-radius:99px; padding:7px 11px;
        font:inherit; font-size:13px; font-weight:700; cursor:pointer; }
      .xr-ask button.off { background:transparent; opacity:.75; }
      .xr-zoom { position:absolute; left:10px; bottom:10px; display:flex; flex-direction:column; gap:6px; }
      .xr-zoom button { width:38px; height:38px; border-radius:12px; border:1px solid var(--line2); background:#0b1730dd; color:var(--t);
        font-size:20px; font-weight:800; cursor:pointer; }
      .xr-say { position:absolute; left:50%; top:10px; transform:translateX(-50%); background:#0b1730ee; border:1px solid var(--line2);
        padding:7px 14px; border-radius:16px; font-size:13.5px; font-weight:700; width:max-content; max-width:92%; text-align:center;
        pointer-events:none; opacity:0; transition:opacity .2s; white-space:pre-line; }
      .xr-say.on { opacity:1; } .xr-say.bad { color:#ffd0d4; border-color:#ff6b7866; } .xr-say.good { color:#c8f5e0; border-color:#2fd38c66; }
      .xr-say.tip { color:#ffe7a8; border-color:#f5c04e88; }
      .xr-era { display:none; position:absolute; right:10px; bottom:10px; background:#f5c04e; color:#3a2600; font-weight:800;
        font-size:13px; padding:6px 12px; border-radius:99px; pointer-events:none; box-shadow:0 4px 14px #0008; }
      .xr-scale { position:absolute; left:58px; bottom:12px; pointer-events:none; font-size:11px; font-weight:700; color:#fff;
        text-shadow:0 1px 3px #000; }
      .xr-scale i { display:block; height:5px; border:2px solid #fff; border-top:none; margin-top:2px; box-shadow:0 1px 3px #0009; }
      .xr-eras { display:flex; gap:6px; overflow-x:auto; margin-top:8px; padding-bottom:2px; }
      .xr-eras button { flex:none; border:1px solid var(--line2); background:#ffffff0a; color:var(--t); border-radius:99px; padding:7px 12px;
        font:inherit; font-size:13px; font-weight:700; cursor:pointer; }
      .xr-eras button.on { background:#f5c04e22; border-color:#f5c04e88; color:var(--gold); }
      .xr-legend { display:flex; flex-wrap:wrap; gap:6px 12px; margin:10px 0 0; font-size:12px; color:var(--h); }
      .xr-legend i { display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:5px; vertical-align:-1px; }
      .xr-streak { display:none; margin-right:6px; padding:5px 9px; border-radius:99px; background:#ff8a3d22; border:1px solid #ff8a3d66;
        color:#ffb27a; font-weight:800; font-size:13px; }
      .xr-streak.on { display:inline-block; animation:xrPop .35s; }
      @keyframes xrPop { 0% { transform:scale(.6); } 60% { transform:scale(1.15); } 100% { transform:scale(1); } }`;
    document.head.append(st);
  })();

  /* ---------- ma'lumot ---------- */
  const MAPS = {};
  let BEST = {}, WEAK = {}, VER = {};
  /* ?v=<xesh>: xarita yangilansa, telefon eski nusxani xotiradan olmaydi */
  async function loadMap(name) {
    if (!MAPS[name]) MAPS[name] = await api(`/api/x/map/${name}` + (VER[name] ? `?v=${VER[name]}` : ""));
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

  /* ---------- masofa va yo'nalish ---------- */
  function km(a, b) {
    const r = Math.PI / 180, dl = (b.lat - a.lat) * r, dn = (b.lon - a.lon) * r;
    const h = Math.sin(dl / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dn / 2) ** 2;
    return 12742 * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  const DIRS = [["sharq", "➡"], ["shimoli-sharq", "↗"], ["shimol", "⬆"], ["shimoli-g'arb", "↖"], ["g'arb", "⬅"], ["janubi-g'arb", "↙"], ["janub", "⬇"], ["janubi-sharq", "↘"]];
  const roundKm = (d) => (d < 100 ? Math.round(d / 5) * 5 : d < 1000 ? Math.round(d / 10) * 10 : Math.round(d / 100) * 100);

  /* ---------- bosh ekran ---------- */
  async function hub() {
    stopTimer(); closing(false);
    wait();
    try {
      const r = await api("/api/x/best");
      BEST = r.best || {}; WEAK = r.weak || {}; VER = r.ver || {};
    } catch (e) { toast(e.message); }
    try {
      const files = [...new Set(GROUPS.flatMap(([, list]) => list.map(([m]) => m)))];
      await Promise.all(files.map(loadMap));
    } catch (e) { toast(e.message); return toOrigin(); }
    const nodes = [];
    GROUPS.forEach(([title, list]) => {
      nodes.push(el("div", { class: "sec" }, title));
      for (const [file, key] of list) {
        const set = MAPS[file] && MAPS[file].sets.find((s) => s.key === key);
        if (!set) continue;
        const b = BEST[key];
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

  function weakOf(key) {
    const set = Object.values(MAPS).flatMap((m) => m.sets).find((s) => s.key === key);
    const ok = new Set(set ? set.ids : []);
    return (WEAK[key] || []).filter((id) => ok.has(id));
  }

  function choose(mapName, key) {
    const set = MAPS[mapName].sets.find((s) => s.key === key);
    const weak = weakOf(key);
    const close = () => m.remove();
    const m = el("div", { class: "modal", onclick: (e) => { if (e.target === m) close(); } },
      el("div", { class: "sheet" }, el("h2", {}, `${ICON[key] || "🗺"} ${set.title}`),
        el("div", { class: "hint" }, `${set.ids.length} ta joy. O'yinda vaqt va natija hisoblanadi, o'rganishda esa joyni bosib nomini ko'rasiz.`),
        set.note ? el("div", { class: "hint", style: "margin-top:6px;color:var(--gold2)" }, "ℹ️ " + set.note) : null,
        el("button", { class: "btn", onclick: () => { close(); play(mapName, key, false); } }, icon("play"), "O'yinni boshlash"),
        weak.length ? el("button", { class: "btn alt", onclick: () => { close(); play(mapName, key, false, { ids: weak, practice: true }); } },
          `🎯 Qiyin joylarim (${weak.length} ta)`) : null,
        el("button", { class: "btn alt", onclick: () => { close(); play(mapName, key, true); } }, "📖 O'rganish"),
        el("button", { class: "btn alt", onclick: close }, "Bekor qilish")));
    document.body.append(m);
  }

  /* ---------- xarita chizish va surish/kattalashtirish ---------- */
  const measure = (() => {
    const c = document.createElement("canvas").getContext("2d");
    return (text, px, weight) => { c.font = `${weight || 700} ${px}px system-ui,-apple-system,"Segoe UI",Roboto,sans-serif`; return c.measureText(text).width; };
  })();

  function buildMap(data, set, onTap, opts) {
    opts = opts || {};
    const isDots = !!set.dots;
    const toBox = (a) => ({ x: a[0], y: a[1], w: a[2], h: a[3] });
    let base = toBox(set.vb);
    const svg = sv("svg", { class: "xr" + (opts.vivid ? " vivid" : "") });
    const gBg = sv("g"), gCtx = sv("g"), gIt = sv("g"), gWat = sv("g"), gGeo = sv("g"), gDot = sv("g"), gPin = sv("g"), gFx = sv("g"), gLb = sv("g");
    svg.append(gBg, gCtx, gIt, gWat, gGeo, gDot, gPin, gFx, gLb);
    if (data.img) gBg.append(sv("image", { href: data.img, x: 0, y: 0, width: data.w, height: data.h, preserveAspectRatio: "none" }));
    if (data.ctx) gCtx.append(sv("path", { class: "ctx" + (data.ctxLine ? " line" : ""), d: data.ctx }));
    if (data.water) gWat.append(sv("path", { class: "water", d: data.water }));
    if (data.rivers) gWat.append(sv("path", { class: "riv", d: data.rivers }));
    if (data.hl) gWat.append(sv("path", { class: "hl", d: data.hl }));
    const nodes = {}, dots = [], byId = {};
    const want = new Set(set.ids);
    for (const it of data.items) {
      const p = sv("path", { class: `it c${it.c || 0}` + (isDots ? " bg" : !want.has(it.id) ? " bg out" : ""), d: it.d });
      gIt.append(p);
      if (!isDots) byId[it.id] = it;
      if (!isDots && want.has(it.id)) { p.dataset.id = it.id; nodes[it.id] = [p]; }
    }
    if (isDots) {
      for (const d of data.dots) {
        byId[d.id] = d;
        const c = sv("circle", { class: "it dot", cx: d.x, cy: d.y, r: 1 });
        c.dataset.id = d.id; c.dataset.dot = "1"; nodes[d.id] = [c]; dots.push(c); gDot.append(c);
      }
    }
    const wrap = el("div", { class: "xr-wrap" });
    const say = el("div", { class: "xr-say" });
    const eraChip = el("div", { class: "xr-era" });
    const scale = data.km ? el("div", { class: "xr-scale" }) : null;
    let vb = Object.assign({}, base), tiny = [], era = null, lastW = 0;
    const zoomBtns = el("div", { class: "xr-zoom" },
      el("button", { onclick: () => zoomAt(0.6), "aria-label": "Kattalashtirish" }, "+"), el("button", { onclick: () => zoomAt(1 / 0.6), "aria-label": "Kichiklashtirish" }, "−"),
      el("button", { onclick: () => { fitBase(); apply(); }, style: "font-size:15px", "aria-label": "Butun xarita" }, "⤢"));
    wrap.append(svg, say, zoomBtns, eraChip);
    if (scale) wrap.append(scale);

    /* ---- nomlar: tabiiy joylar (geo) va topilgan/o'rganilayotgan joylar (pin) — bir-birini bosmasin ---- */
    const labels = [];
    for (const g of data.geo || []) {
      const px = g.k === "ocean" ? 12.5 : 11;
      const t = sv("text", { class: "geo " + g.k, x: g.x, y: g.y });
      t.textContent = g.t; gGeo.append(t);
      labels.push({ el: t, x: g.x, y: g.y, px, w: measure(g.t, px, 600) * (g.k === "ocean" ? 1.25 : 1.05), pri: -1 });
    }
    const pins = {};
    function pin(id, text, defer) {
      if (pins[id]) return;
      const it = byId[id];
      if (!it) return;
      const dot = isDots || it.x !== undefined;
      const t = sv("text", { class: "pin", x: dot ? it.x : it.lx, y: dot ? it.y : it.ly });
      t.textContent = text; gPin.append(t);
      const bb = !dot && nodes[id] && nodes[id][0] ? nodes[id][0].getBBox() : null;
      const px = dot ? 10.5 : 11;
      pins[id] = { el: t, id, x: dot ? it.x : it.lx, y: dot ? it.y : it.ly, dy: dot ? -11 : 0, px, w: measure(text, px, 700),
        bw: bb ? bb.width : 0, pri: bb ? bb.width * bb.height : 1e9, era: it.era };
      labels.push(pins[id]);
      if (!defer) layout();
    }
    function layout() {
      const r = wrap.getBoundingClientRect();
      const k = (r.width || 360) / vb.w;
      const placed = [];
      const list = labels.slice().sort((a, b) => b.pri - a.pri);
      for (const p of list) {
        const t = p.el;
        if (p.hidden || (p.era && era && p.era !== era.key)) { t.style.display = "none"; continue; }
        t.setAttribute("font-size", p.px / k);
        if (p.dy) t.setAttribute("y", p.y + p.dy / k);
        const sx = p.x * k, sy = p.y * k + (p.dy || 0);
        const rc = [sx - p.w / 2 - 3, sy - p.px * 0.6, sx + p.w / 2 + 3, sy + p.px * 0.6];
        let ok = !p.bw || p.force || p.bw * k >= p.w * 0.55;
        if (ok) for (const q of placed) if (!(rc[2] < q[0] || rc[0] > q[2] || rc[3] < q[1] || rc[1] > q[3])) { ok = false; break; }
        t.style.display = ok ? "" : "none";
        if (ok) placed.push(rc);
      }
    }

    function fitBase() {
      const r = wrap.getBoundingClientRect();
      const W = r.width || 360;
      /* telefonda xarita balandroq bo'lsin: bir oz kattalashtiriladi, chetlarini surib ko'rish mumkin */
      const H = Math.min(window.innerHeight * (opts.short ? 0.45 : 0.6), Math.max(W * base.h / base.w, W * (opts.short ? 0.62 : 0.85)));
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
      for (const t of gLb.children) t.setAttribute("font-size", 13 * u);
      if (Math.abs(vb.w - lastW) > 1e-6) { lastW = vb.w; layout(); }
      if (scale) {
        const want = data.km * u * 90;
        const nice = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000].reduce((a, b) => (Math.abs(b - want) < Math.abs(a - want) ? b : a));
        scale.replaceChildren(document.createTextNode(`${nice} `), el("span", {}, "km"), el("i", { style: `width:${nice / (data.km * u)}px` }));
      }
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

    let sayT = null, hintC = null;
    const pos = (id) => { const it = byId[id]; return it ? (it.x !== undefined ? [it.x, it.y] : [it.lx, it.ly]) : null; };
    const api_ = {
      wrap, nodes, byId,
      mount() {
        fitBase();
        /* juda kichik davlatlar uchun bosiladigan doiracha */
        if (!isDots) {
          const lim = base.w * 0.011;
          for (const it of data.items) {
            if (!want.has(it.id)) continue;
            const bb = nodes[it.id][0].getBBox();
            if (Math.max(bb.width, bb.height) < lim) {
              const c = sv("circle", { class: `it c${it.c || 0}`, cx: it.lx, cy: it.ly, r: 1, "fill-opacity": ".85" });
              c.dataset.id = it.id; nodes[it.id].push(c); tiny.push(c); gDot.append(c);
            }
          }
        }
        /* kichik joylar kattalari ostida qolmasin: kattadan kichikka qarab chiziladi */
        const parts = [...gIt.children].map((n) => { const b = n.getBBox(); return [b.width * b.height, n]; });
        parts.sort((a, b) => b[0] - a[0]).forEach(([, n]) => gIt.append(n));
        lastW = 0; apply();
      },
      mark(id, cls) { for (const n of nodes[id] || []) { n.classList.remove("hit", "show", "learn", "ok1", "ok2", "ok3", "miss"); if (cls) n.classList.add(...cls.split(" ")); } },
      flash(id, cls, ms) {
        for (const n of nodes[id] || []) n.classList.add(cls);
        setTimeout(() => { for (const n of nodes[id] || []) n.classList.remove(cls); }, ms || 600);
      },
      label(id, text) {
        const p = pos(id);
        if (!p) return;
        const t = sv("text", { class: "lb", x: p[0], y: p[1] - (isDots ? 12 * vb.w / (wrap.getBoundingClientRect().width || 360) : 0) });
        t.textContent = text; gLb.append(t);
        if (pins[id]) pins[id].hidden = true;   /* katta nom chiqqanda kichigi yashiriladi */
        lastW = 0; apply();
      },
      clearLabels() {
        gLb.replaceChildren();
        let any = false;
        for (const p of Object.values(pins)) if (p.hidden) { p.hidden = false; any = true; }
        if (any) layout();
      },
      pin, pins,
      relayout() { lastW = 0; apply(); },
      showPins(on) { gPin.style.display = on ? "" : "none"; },
      say(text, kind, ms) {
        say.textContent = text; say.className = "xr-say on" + (kind ? " " + kind : "");
        clearTimeout(sayT); sayT = setTimeout(() => (say.className = "xr-say"), ms || Math.max(1900, text.length * 60));
      },
      /* to'g'ri/xato javobda to'lqin */
      ripple(id, bad) {
        const p = pos(id);
        if (!p) return;
        const u = vb.w / (wrap.getBoundingClientRect().width || 360);
        const c = sv("circle", { class: "fx" + (bad ? " bad" : ""), cx: p[0], cy: p[1], r: 34 * u });
        gFx.append(c); setTimeout(() => c.remove(), 800);
      },
      /* maslahat: kerakli joy atrofida doira (aniq markazda emas) */
      hint(id) {
        api_.clearHint();
        const p = pos(id);
        if (!p) return;
        const n = (nodes[id] || [])[0];
        const bb = n && !isDots ? n.getBBox() : { width: 0, height: 0 };
        const R = Math.max(Math.hypot(bb.width, bb.height) * 0.9, base.w * 0.07);
        const a = Math.random() * Math.PI * 2, off = R * 0.4 * Math.random();
        hintC = sv("circle", { class: "hint", cx: p[0] + Math.cos(a) * off, cy: p[1] + Math.sin(a) * off, r: R });
        gFx.append(hintC);
      },
      clearHint() { if (hintC) { hintC.remove(); hintC = null; } },
      /* xato bosilganda: kerakli joy qaysi tomonda va qancha uzoqda */
      direction(fromId, toId) {
        const a = byId[fromId], b = byId[toId];
        if (!a || !b || a.lat === undefined || b.lat === undefined) return "";
        if ((a.nb || []).includes(toId)) return "📍 Juda yaqin: kerakli joy shu yerga qo'shni!";
        const d = km(a, b);
        if (d < 40) return "📍 Juda yaqin!";
        const pa = pos(fromId), pb = pos(toId);
        const ang = Math.atan2(-(pb[1] - pa[1]), pb[0] - pa[0]) * 180 / Math.PI;
        const [w, ar] = DIRS[((Math.round(ang / 45) % 8) + 8) % 8];
        return `${ar} Kerakli joy ${w} tomonda, ~${roundKm(d)} km`;
      },
      /* davlatlar xaritasi: faqat shu davr davlatlari ko'rinadi */
      showEra(e) {
        era = e;
        for (const it of data.items) for (const n of nodes[it.id] || []) n.style.display = it.era === e.key ? "" : "none";
        eraChip.textContent = "🕰 " + e.title; eraChip.style.display = "block";
        base = toBox(e.vb); fitBase(); lastW = 0; apply();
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
  const RES = ["ok1", "ok2", "ok3", "miss"];

  async function play(mapName, key, learn, opt) {
    opt = opt || {};
    wait();
    let data;
    try { data = await loadMap(mapName); } catch (e) { toast(e.message); return hub(); }
    const set = data.sets.find((s) => s.key === key);
    const names = {}, info = {}, flags = {};
    for (const it of set.dots ? data.dots : data.items) { names[it.id] = it.name; if (it.info) info[it.id] = it.info; if (it.fl) flags[it.id] = it.fl; }
    const ids = opt.ids && opt.ids.length ? opt.ids.filter((id) => set.ids.includes(id)) : set.ids.slice();
    /* davlatlar xaritasi: savollar davrlar tartibida, har davr ichida aralash */
    const eras = set.eras ? data.eras : null;
    const eraOf = {};
    if (eras) for (const it of data.items) eraOf[it.id] = eras.find((e) => e.key === it.era);
    const order = eras ? eras.flatMap((e) => shuffle(ids.filter((id) => eraOf[id] === e))) : shuffle(ids);
    Object.assign(G, { mapName, key, learn, set, names, info, flags, eraOf, order, i: 0, tries: 0, era: null, data,
      practice: !!opt.practice, first: 0, missed: [], res: {}, streak: 0, start: Date.now(), done: false, doneIds: new Set() });
    const hlNote = data.hl ? el("span", {}, el("i", { style: "background:none;border:1.5px dashed #f5c04e" }), "hozirgi O'zbekiston chegarasi") : null;

    const ask = el("div", { class: "xr-ask" });
    const prog = el("div", { class: "pbar", style: "margin-top:10px" }, el("i", { style: "width:0%" }));
    const clk = el("span", { class: "timer" }, "00:00");
    const streak = el("span", { class: "xr-streak" });
    const map = buildMap(data, set, learn ? onLearn : onTap, { vivid: learn });
    G.map = map; G.streakEl = streak;
    const eraTabs = eras ? el("div", { class: "xr-eras" }, eras.map((e, k) => el("button", { class: k ? "" : "on", onclick: (ev) => {
      for (const b of eraTabs.children) b.classList.toggle("on", b === ev.currentTarget);
      map.clearLabels(); map.showEra(e);
    } }, e.title))) : null;
    let namesOn = true;
    const tgl = el("button", { onclick: () => { namesOn = !namesOn; tgl.classList.toggle("off", !namesOn); map.showPins(namesOn); if (namesOn) map.clearLabels(); } }, "🏷 Nomlar");
    const quit = () => (learn || G.i === 0 ? hub() : confirmSheet("O'yindan chiqasizmi?", "Natija saqlanmaydi.", "Ha, chiqish", hub));
    backTo(quit);
    const title = G.practice ? `🎯 ${set.title}` : set.title;
    show({ focus: true },
      el("div", { class: "row" },
        el("button", { class: "x", onclick: quit, "aria-label": "Chiqish" }, icon("x")),
        el("div", { class: "grow" }, el("b", {}, title), el("div", { class: "hint", id: "xr-cnt" }, learn ? "O'rganish: joyni bosing" : `0 / ${order.length}`)),
        learn ? null : streak, learn ? null : clk),
      learn ? null : prog,
      learn ? el("div", { class: "xr-ask" }, el("div", { class: "grow" }, el("small", {}, "📖 O'rganish"), el("b", {}, "Joyni bosing — nomi chiqadi")), tgl) : ask,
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
    if (learn) { for (const id of set.ids) map.pin(id, names[id], true); map.relayout(); return; }
    closing(true);
    const cnt = document.getElementById("xr-cnt");
    function render() {
      const id = G.order[G.i];
      const era = G.eraOf[id];
      if (era && G.era !== era) { G.era = era; map.showEra(era); }
      const lead = G.tries ? `Yana urinib ko'ring (${3 - G.tries} ta qoldi)` : era ? `Toping · ${era.title}:` : "Toping:";
      ask.replaceChildren(el("div", { class: "grow" }, el("small", {}, lead),
        el("b", {}, G.flags[id] ? el("span", { class: "fl" }, G.flags[id]) : null, names[id])));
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
    m.say((G.flags[id] ? G.flags[id] + " " : "") + G.names[id] + (G.info[id] ? "\n" + G.info[id] : ""));
    haptic("light");
  }

  function setStreak(n) {
    G.streak = n;
    const s = G.streakEl;
    if (!s) return;
    if (n >= 3) {
      s.textContent = `🔥 ${n}`;
      s.classList.remove("on"); void s.offsetWidth; s.classList.add("on");
      if (n % 5 === 0) haptic("heavy");
    } else s.classList.remove("on");
  }

  function onTap(id) {
    if (G.done) return;
    const m = G.map, target = G.order[G.i];
    const doneIds = G.doneIds;
    if (doneIds.has(id)) { m.say(G.names[id]); return; }
    if (id === target) {
      if (G.tries === 0) { G.first++; setStreak(G.streak + 1); }
      G.res[id] = G.tries;
      m.mark(id, RES[G.tries]);
      m.clearHint();
      m.ripple(id);
      m.pin(id, G.names[id]);
      notify("success");
      m.say("✓ " + G.names[id] + (G.info[id] ? "\n" + G.info[id] : ""), "good");
      return next();
    }
    G.tries++;
    setStreak(0);
    notify("error");
    m.flash(id, "hit", 500);
    const dir = m.direction(id, target);
    if (G.tries >= 3) {
      G.missed.push(target);
      G.res[target] = 3;
      m.clearHint();
      m.mark(target, "miss show");
      m.ripple(target, true);
      m.pin(target, G.names[target]);
      m.say(`✗ Bu — ${G.names[id]}\nKerakli joy: ${G.names[target]}`, "bad", 2600);
      return next();
    }
    if (G.tries === 2) {
      m.hint(target);
      m.say(`✗ Bu — ${G.names[id]}` + (dir ? "\n" + dir : "") + "\n💡 Maslahat: kerakli joy sariq doira ichida", "tip", 3200);
    } else m.say(`✗ Bu — ${G.names[id]}` + (dir ? "\n" + dir : ""), "bad", 2600);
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
    const weak = G.order.filter((id) => G.res[id] > 0);
    let r = null;
    try {
      r = await api("/api/x/finish", { method: "POST", body: JSON.stringify({ set: G.key, first_try: G.first, ms, res: G.res, practice: G.practice }) });
      if (r && r.weak) WEAK[G.key] = r.weak;
    } catch (e) { toast(e.message); }
    const pct = !G.practice && r && r.pct !== undefined ? r.pct : Math.round(G.first * 100 / total);
    const again = () => play(G.mapName, G.key, false);
    const nodes = [
      el("div", { class: "big" }, el("div", { class: "score", style: `--p:${pct}` },
        el("i", {}, el("b", {}, `${pct}%`), el("small", {}, `${G.first} / ${total} birinchi urinishda`)))),
      !G.practice && r && r.record ? el("div", { style: "text-align:center;margin-bottom:8px" }, el("span", { class: "lvl" }, "🏆 Yangi shaxsiy rekord!")) : null,
      G.practice ? el("div", { class: "hint", style: "text-align:center;margin-bottom:8px" }, "Mashq natijasi reytingga kirmaydi.") : null,
      el("div", { class: "stats" },
        el("div", {}, fmt(ms), el("small", {}, "Vaqt")),
        G.practice ? el("div", {}, `${weak.length}`, el("small", {}, "Yana mashq kerak"))
          : el("div", {}, r && r.best ? `${r.best.rank}` : "—", el("small", {}, r ? `O'rningiz (${r.players} kishi)` : "O'rningiz")),
        G.practice ? el("div", {}, `${(WEAK[G.key] || []).length}`, el("small", {}, "Qiyin joylar"))
          : el("div", {}, r && r.best ? `${r.best.pct}%` : "—", el("small", {}, "Eng yaxshi natija"))),
    ];
    /* natija xaritasi: har joy o'z rangida va nomi bilan */
    nodes.push(el("div", { class: "sec" }, "🗺 Natija xaritasi"), resultMap());
    if (G.missed.length) {
      nodes.push(el("div", { class: "card" }, el("b", {}, "🔴 Topilmaganlar"),
        el("div", { class: "hint pre", style: "margin-top:6px" }, G.missed.map((id) => G.names[id] + (G.eraOf[id] ? ` (${G.eraOf[id].title})` : "")).join(", "))));
    }
    if (weak.length) nodes.push(el("button", { class: "btn", onclick: () => play(G.mapName, G.key, false, { ids: weak, practice: true }) },
      `🔁 Xatolar ustida ishlash (${weak.length} ta)`));
    nodes.push(el("button", { class: weak.length ? "btn alt" : "btn", onclick: again }, icon("refresh"), "Qayta o'ynash"),
      el("button", { class: "btn alt", onclick: () => play(G.mapName, G.key, true) }, "📖 O'rganish"),
      el("button", { class: "btn alt", onclick: hub }, "🗺 Boshqa xarita"));
    screen(G.practice ? `🎯 ${G.set.title}` : G.set.title, null, hub, ...nodes);
    if (G.review) G.review();
  }

  function resultMap() {
    const box = el("div", {});
    const m = buildMap(G.data, G.set, (id) => m.say(G.names[id] + (G.res[id] !== undefined ? ["", " · 2-urinishda", " · 3-urinishda", " · topilmadi"][G.res[id]] : "")), { short: true });
    const eras = G.set.eras ? G.data.eras.filter((e) => G.order.some((id) => G.eraOf[id] === e)) : null;
    const tabs = eras && eras.length > 1 ? el("div", { class: "xr-eras" }, eras.map((e, k) => el("button", { class: k ? "" : "on", onclick: (ev) => {
      for (const b of tabs.children) b.classList.toggle("on", b === ev.currentTarget);
      m.showEra(e);
    } }, e.title))) : null;
    box.append(...[tabs, m.wrap].filter(Boolean));
    G.review = () => {
      G.review = null;
      m.mount();
      for (const id of G.order) { m.mark(id, RES[G.res[id] === undefined ? 3 : G.res[id]]); m.pin(id, G.names[id], true); }
      if (eras && eras.length) m.showEra(eras[0]); else m.relayout();
    };
    return box;
  }

  OQ.xarita = hub;
  if (window.XR_GO) { window.XR_GO = false; hub(); }
})();
