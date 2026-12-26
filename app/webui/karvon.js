/* Karvon testi (<manzil>/test): brauzerda ochiladigan test sahifasi.
   To'g'ri javob serverda: sahifa uni faqat javob berilgandan keyin (imtihon rejimida test tugagach) oladi.
   Savol turlari: one (ro'yxat, darvozalar, yillar chizig'i yoki xarita), multi (hukmlar), seq, match,
   year, text, pick, open, place, suhbat, kim, guvohnoma, soat, nom. window.KV_DEMO bo'lsa, server o'rniga namuna ishlaydi. */
(function () {
  "use strict";
  const DEMO = window.KV_DEMO, M = window.MANZARA, ODAM = window.ODAM;
  const $ = (i) => document.getElementById(i), app = $("app");
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
  const still = matchMedia("(prefers-reduced-motion:reduce)").matches;
  const LS = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} } };
  let TOKEN = LS.get("kv"), ME = null, S = null, C = null, i = 0, idle = 0, clock = 0, busy = false, scene = "", tt = 0;
  const toast = (t) => { $("toast").textContent = t; clearTimeout(tt); tt = setTimeout(() => ($("toast").textContent = ""), 4200); };

  /* ---------- server ---------- */
  async function api(path, body) {
    if (DEMO) return DEMO.api(path, body);
    let r, d;
    try {
      r = await fetch(path, { method: body ? "POST" : "GET", headers: { "X-Kv-Token": TOKEN || "", "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
      d = await r.json();
    } catch (e) { throw Object.assign(new Error("Internet uzildi. Qayta urinib ko'ring."), { status: 0 }); }
    if (!r.ok) {
      if (r.status === 401) { TOKEN = null; LS.set("kv", null); }
      throw Object.assign(new Error(d.error || "Xatolik yuz berdi."), { status: r.status });
    }
    return d;
  }
  const fail = (e) => { toast(e.message); if (e.status === 401) login(); else if (e.status === 410) home(); };
  /* bir vaqtda bitta so'rov: tugma ikki marta bosilsa ham javob bir marta ketadi */
  const once = async (f) => { if (busy) return; busy = true; try { await f(); } catch (e) { if (e.status === undefined) console.error(e); fail(e); } finally { busy = false; } };

  /* ---------- ovoz ---------- */
  let AC = null, mute = LS.get("kv_mute") === "1";
  function beep(list) {
    if (mute) return;
    try {
      AC = AC || new (window.AudioContext || window.webkitAudioContext)();
      list.forEach(([f, at, len]) => { const o = AC.createOscillator(), g = AC.createGain(), t = AC.currentTime + at; o.type = "triangle"; o.frequency.value = f; g.gain.setValueAtTime(.13, t); g.gain.exponentialRampToValueAtTime(.001, t + len); o.connect(g).connect(AC.destination); o.start(t); o.stop(t + len); });
    } catch (e) {}
  }
  const GOOD = [[523, 0, .18], [659, .1, .18], [784, .2, .3]], BAD = [[220, 0, .22], [174, .16, .34]];

  /* ---------- yo'l: shahar va uning manzarasi ---------- */
  const TOUR = [["Gurganj", "tong"], ["Xiva", "buxoro"], ["Kat", "daryo"], ["Amul", "tong"], ["Marv", "shom"], ["Nishopur", "tog"], ["Hirot", "bahor"], ["Balx", "shom"], ["Termiz", "daryo"], ["Kesh", "tog"],
    ["Nasaf", "dasht"], ["Buxoro", "buxoro"], ["Samarqand", "tun"], ["Panjikent", "tog"], ["Binkat", "bahor"], ["Isfijob", "dasht"], ["O'tror", "shom"], ["Taroz", "tog"], ["Bolasog'un", "dasht"], ["Quva", "bahor"]];
  const PICK = { 10: [0, 2, 4, 5, 8, 11, 12, 14, 16, 18], 12: [0, 1, 2, 4, 5, 11, 12, 14, 15, 16, 17, 19], 15: [0, 1, 2, 4, 5, 6, 8, 9, 11, 12, 14, 15, 16, 17, 19] };
  const stops = (n) => (PICK[n] || Array.from({ length: n }, (_, k) => Math.round(k * 19 / Math.max(1, n - 1)))).map((k) => TOUR[k % 20]);
  function paint(name) {
    scene = name;
    for (const [k, v] of Object.entries(M.ui[name])) document.documentElement.style.setProperty("--" + k, v);
  }
  const good = () => S.questions.filter((q) => S.a[q.id] && S.a[q.id].ok).length;
  const camels = () => (S && S.mode === "mashq" ? 1 + Math.min(3, Math.floor(good() / 3)) : 1);

  /* ---------- xarita ---------- */
  let MAP = null;
  const plain = (t) => String(t).replace(/[‘’ʻʼ`]/g, "'");   /* shahar nomlari turli tutuq belgisi bilan yozilgan */
  async function map() {
    if (!MAP) {
      const d = DEMO ? DEMO.map : await api("/api/x/map/tarix");
      MAP = { rivers: d.rivers, dots: Object.fromEntries(d.dots.map((x) => [plain(x.name), [x.x, x.y]])), img: DEMO ? DEMO.img : (d.img || "/app/x/tarix.jpg") };
    }
    return MAP;
  }
  function mapSVG(pts, inner) {
    const v = $("view"), W = v.clientWidth, H = v.clientHeight, r = W / H;
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const x0 = Math.min(...xs) - 85, x1 = Math.max(...xs) + 85, y0 = Math.min(...ys) - 75, y1 = Math.max(...ys) + 85;
    let w = Math.max(x1 - x0, (y1 - y0) * r, 260), h = w / r;
    /* oyna xaritadan bo'yi yoki eni katta bo'lsa, xarita o'rtada turadi: birorta shahar ham kesilib qolmaydi */
    const fit = (len, full, mid) => (len >= full ? (full - len) / 2 : Math.max(0, Math.min(full - len, mid - len / 2)));
    const x = fit(w, 1000, (x0 + x1) / 2), u = w / W, y = fit(h, 634, (y0 + y1) / 2) + (innerWidth <= 820 ? 12 * u : 0);   /* telefonda pastini savol paneli yopadi */
    return `<svg style="--u:${u}" viewBox="${x} ${y} ${w} ${h}" preserveAspectRatio="xMidYMid slice"><image href="${MAP.img}" width="1000" height="634" preserveAspectRatio="none"/><path class="riv" d="${MAP.rivers}"/>${inner(u)}</svg>`;
  }

  /* ---------- umumiy joylashuv ---------- */
  function shell(isMap) {
    if (!$("view")) app.innerHTML = `<main class="game"><section id="view"></section><section id="q"></section></main>`;
    app.firstElementChild.classList.toggle("map", !!isMap);
  }
  function view(name, city, sub, right, n) {
    paint(name);
    const v = $("view"), key = name + n + (city || "");
    if (v.dataset.k !== key) {
      v.className = ""; v.dataset.k = key;
      v.innerHTML = `<div class="sc in">${M.draw(name, n)}</div><div class="hud"></div>`;
    }
    hud(city, sub, right);
  }
  function hud(city, sub, right) {
    const h = $("view").querySelector(".hud");
    if (h) h.innerHTML = (city ? `<div class="city">${esc(city)}<small>${esc(sub || "")}</small></div>` : "<span hidden></span>") + (right ? `<div class="side"><div id="pts">${esc(right)}</div><button id="snd">${mute ? "Ovoz yo'q" : "Ovoz bor"}</button></div>` : "");
  }
  function gems() {
    if (still) return;
    const col = ["#ffd23f", "#ff5d7d", "#33c1d6", "#7be36f", "#fff"];
    for (let k = 0; k < 16; k++) { const e = document.createElement("i"); e.className = "gem"; e.style.cssText = `background:${col[k % 5]};--x:${Math.round(Math.cos(k * .8) * 170)}px;--y:${-90 - (k * 47) % 190}px`; $("view").append(e); setTimeout(() => e.remove(), 1200); }
  }

  /* ---------- kirish ---------- */
  function login(msg) {
    clearInterval(clock); S = null; shell(); view("buxoro", "", "", "", 3);
    $("q").innerHTML = `<div class="pg"><h1>Karvon testi</h1><p>Tarix bo'ylab safar: har savol yangi shahar. Doniyor Academy o'quvchilari uchun.</p><button class="main" id="tg">Telegram orqali kirish</button><div class="box" id="st">${esc(msg || "Tugmani bosing, Telegram'da botga «Start» bosing. Keyin shu sahifaga qayting, u o'zi ochiladi.")}</div></div>`;
    let timer = 0;
    $("tg").onclick = async () => {
      const st = (t) => { if ($("st")) $("st").textContent = t; };
      const w = window.open("", "_blank");
      let r; try { r = await (await fetch("/kvl/new", { method: "POST" })).json(); } catch (e) { r = { error: "Internetni tekshiring." }; }
      if (r.error) { if (w) w.close(); return st(r.error); }
      if (w) w.location = r.url; else location.href = r.url;
      st("Telegram'da botga «Start» bosing. Kutyapman…");
      const t0 = Date.now(); clearInterval(timer);
      timer = setInterval(async () => {
        if (Date.now() - t0 > 6e5) { clearInterval(timer); return st("Vaqt tugadi. Tugmani qayta bosing."); }
        const c = await code(r.code); if (c === true) { clearInterval(timer); home(); } else if (c) { clearInterval(timer); st(c); }
      }, 2000);
    };
  }
  async function code(n) {
    try {
      const c = await (await fetch("/kvl/check?n=" + encodeURIComponent(n))).json();
      if (c.token) { TOKEN = c.token; LS.set("kv", TOKEN); return true; }
      return c.expired ? "Kod eskirdi. Tugmani qayta bosing." : "";
    } catch (e) { return ""; }
  }

  /* ---------- fan, mavzu, sozlash ---------- */
  async function home() {
    clearInterval(clock); clearTimeout(idle); S = null; shell(); view("tong", "", "", "", 3);
    try { ME = await api("/api/kv/me"); const d = await api("/api/s/subjects"); subjects(d); } catch (e) { e.status === 401 || e.status === 403 ? login(e.message) : ($("q").innerHTML = `<div class="pg"><div class="box bad">${esc(e.message)}</div><button class="main" id="re">Qayta urinish</button></div>`, $("re").onclick = home); }
  }
  function subjects(d) {
    const a = ME.active;
    $("q").innerHTML = `<div class="pg"><h1>Salom, ${esc((ME.name || "").split(" ")[0])}!</h1><p>Karvon yo'lga tayyor. Qaysi fandan boshlaymiz?</p><div class="list">` +
      (a ? `<button class="it main" id="res"><span>Davom ettirish: ${esc(a.topic)}<small style="color:inherit">${a.done} / ${a.total} savol ishlangan</small></span><span>→</span></button>` : "") +
      d.subjects.map((s) => `<button class="it" data-s="${s.id}" ${s.count ? "" : "disabled"}><span>${esc(s.name)}<small>${s.locked ? "Limit kerak: botdagi «Fanlar» bo'limidan olinadi" : s.count + " ta savol"}</small></span><span>→</span></button>`).join("") + "</div></div>";
    if ($("res")) $("res").onclick = () => once(async () => begin(await api("/api/kv/state")));
    each("[data-s]", (b) => (b.onclick = () => once(() => topics(+b.dataset.s))));
  }
  const each = (sel, f) => $("q").querySelectorAll(sel).forEach(f);
  async function topics(sid) {
    const d = await api("/api/kv/topics/" + sid);
    view("daryo", "", "", "", 3);
    $("q").innerHTML = `<div class="pg"><button id="bk">← Fanlar</button><h1>${esc(d.subject.name)}</h1><p>Mavzuni tanlang.</p><div class="list">${d.topics.map((t, k) => `<button class="it" data-t="${k}" ${t.count || t.inter ? "" : "disabled"}><span>${esc(t.name)}<small>${t.inter ? `${t.inter} ta interaktiv, ` : ""}${t.count} ta test savoli</small></span><span>→</span></button>`).join("")}</div></div>`;
    $("q").scrollTop = 0; $("bk").onclick = home;
    each("[data-t]", (b) => (b.onclick = () => setup(d.topics[+b.dataset.t], () => once(() => topics(sid)))));
  }
  function setup(t, back) {
    /* mavzu ichida ikki bo'lim: «Interaktiv» (maxsus savollar) va «Test» (A–D savollar) */
    let mode = "mashq", size = DEMO ? ME.sizes[1] : ME.sizes[0], part = t.inter ? "inter" : "test";
    view("bahor", "", "", "", 3);
    const draw = () => {
      const all = part === "inter" ? t.inter : t.count, sz = ME.sizes.filter((n, k) => !k || all > ME.sizes[k - 1]);
      if (!sz.includes(size)) size = sz[0];
      const card = (p, name, n, sub) => `<button data-part="${p}" aria-pressed="${part === p}" ${n ? "" : "disabled"}><b>${name}</b><span>${n ? sub : "bu mavzuda hali yo'q"}</span><small>${n ? n + " ta savol" : ""}</small></button>`;
      $("q").innerHTML = `<div class="pg"><button id="bk">← Orqaga</button><h1>${esc(t.name)}</h1>` + (DEMO ? "" : `<div class="parts">${card("inter", "Interaktiv", t.inter, "suhbat, xaritaga sudrash, yilni chamalash, matnni to'ldirish")}${card("test", "Test", t.count, "A–D variantli savollar")}</div>`) + `<p>${mode === "mashq" ? "50/50, dalil va yana bir imkon bor. Javob darrov tekshiriladi." : "Yordam yo'q, har savolga 2 daqiqa. Natija oxirida chiqadi."}</p>` +
        `<b>Rejim</b><div class="seg"><button data-m="mashq" aria-pressed="${mode === "mashq"}">Mashq</button><button data-m="imtihon" aria-pressed="${mode === "imtihon"}">Imtihon</button></div>` +
        `<b>Nechta shahar (savol)</b><div class="seg">${sz.map((n) => `<button data-n="${n}" aria-pressed="${n === size}">${Math.min(n, all)}</button>`).join("")}</div><button class="main" id="go" style="width:100%;min-height:58px;font-size:20px">Karvonni yo'lga chiqarish</button></div>`;
      $("bk").onclick = back;
      each("[data-part]", (b) => (b.onclick = () => { part = b.dataset.part; draw(); }));
      each("[data-m]", (b) => (b.onclick = () => { mode = b.dataset.m; draw(); }));
      each("[data-n]", (b) => (b.onclick = () => { size = +b.dataset.n; draw(); }));
      $("go").onclick = () => once(async () => begin(await api("/api/kv/start", { topic_id: t.id, size, mode, bolim: part })));
    };
    draw(); $("q").scrollTop = 0;
  }

  /* ---------- test ---------- */
  function begin(d) {
    S = d; S.d = S.d || {}; S.stops = stops(S.questions.length); C = null;
    i = S.questions.findIndex((q) => !S.a[q.id]);
    if (S.sec != null) { S.until = Date.now() + S.sec * 1000; clearInterval(clock); clock = setInterval(tick, 1000); }
    if (i < 0) return finish();
    draw(); quiet();
  }
  const mmss = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  function tick() {
    if (!S || !S.until) return clearInterval(clock);
    const s = Math.max(0, Math.round((S.until - Date.now()) / 1000));
    if ($("pts")) $("pts").textContent = mmss(s);
    if (!s) { clearInterval(clock); toast("Vaqt tugadi."); once(finish); }
  }
  const Qn = () => S.questions[i], H = () => S.h[Qn().id] || {};
  const slotty = (k) => k === "seq" || k === "match" || k === "text";
  const pool = (q) => (q.k === "seq" ? q.items : q.k === "match" ? q.right : q.bank);
  const onMap = (q) => q.k === "place" || q.k === "nom";
  const ROM = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
  const slotN = (q) => (q.k === "text" ? q.txt.length - 1 : q.items.length);
  const letters = (q) => { const e = ["A", "B", "C", "D"]; return e.some((l) => (q.o[l] || "").trim()) ? e.filter((l) => (q.o[l] || "").trim()) : e; };
  function look(q) {   /* bitta javobli savolning ko'rinishi */
    if (q.pins && MAP) return "pins";
    const t = letters(q).map((l) => (q.o[l] || "").trim());
    if (q.img || t.some((x) => !x)) return "list";
    const y = t.map((x) => (x.match(/\d{3,4}/g) || []));
    if (t.length === 4 && y.every((x) => x.length === 1) && t.every((x) => x.length <= 12) && new Set(y.map(String)).size === 4) return "years";
    return t.every((x) => x.length <= 34) ? "doors" : "list";
  }
  const isTF = (q) => q.k === "multi" && /hukm|fikr|ma[‘’'ʼ`]?lumot|to[‘’'ʻ`]g[‘’'ʻ`]ri/i.test(q.t);
  const fresh = (q) => Object.assign({ v: q.k === "multi" ? [] : slotty(q.k) ? Array(slotN(q)).fill(null) : q.k === "place" ? q.items.map(() => null) : q.k === "nom" ? q.pts.map(() => null) : q.k === "soat" ? [null, null] : q.k === "pick" || q.k === "guvohnoma" ? q.sel.map(() => null) : q.k === "open" ? q.f.map(() => "") : q.k === "year" ? q.lo : q.k === "suhbat" ? [] : null,
    tf: q.k === "multi" ? q.items.map(() => null) : null, sel: null, sure: false, done: false, offer: false, log: [] }, S.d[q.id]);
  function ready(q) {
    const v = C.v;
    if (q.k === "one" || q.k === "kim") return v != null;
    if (q.k === "year") return v !== ((H().half || {}).range || [q.lo])[0];   /* chiziq hali surilmagan */
    if (q.k === "multi") return isTF(q) ? C.tf.every((x) => x !== null) && v.length > 0 : v.length > 0;
    if (q.k === "open") return v.every((x) => x.trim());
    if (q.k === "suhbat") return v.length === q.n;
    return v.every((x) => x !== null);
  }
  function applyHelp(q) {
    const h = H().half; if (!h) return;
    if (h.cut) {
      if ((q.k === "one" || q.k === "kim") && h.cut.includes(C.v)) C.v = null;
      if (q.k === "soat" && h.cut.includes(C.v[0])) C.v[0] = null;
      if (q.k === "multi") { C.v = C.v.filter((x) => !h.cut.includes(x)); h.cut.forEach((x) => (C.tf[x] = false)); }
    }
    if (h.range) C.v = Math.max(h.range[0], Math.min(h.range[1], C.v));
    if (h.lock) { C.v = C.v.map((x, k) => (k < h.lock.length ? h.lock[k] : q.k === "pick" || q.k === "guvohnoma" || q.k === "open" ? x : h.lock.includes(x) ? null : x)); }
  }
  const locked = (k) => { const h = H().half; return !!(h && h.lock && k < h.lock.length); };
  const KIND = { one: "Bitta javob", multi: "Bir nechta javob", seq: "Ketma-ketlik", match: "Moslashtirish", year: "Yilni chamalash", text: "So'zlarni joyiga qo'yish", pick: "Matn ichida tanlash", open: "Qisqa javob", place: "Sudrab joyiga qo'yish", suhbat: "Suhbat sahnasi", kim: "O'ramni egasiga berish", guvohnoma: "Guvohnoma", soat: "Asrlar soati", nom: "Xaritaga nom qo'yish" };
  const HALF = { one: "ikkita xato ketadi", multi: "xatolar kamayadi", seq: "boshi joylanadi", match: "yarmi ulanadi", year: "oraliq qisqaradi", text: "yarmi to'ladi", pick: "yarmi tanlanadi", open: "biri ochiladi", place: "yarmi joylanadi", suhbat: "", kim: "ikkita xato ketadi", guvohnoma: "bir satr to'ladi", soat: "olti asr ketadi", nom: "bittasi qo'yiladi" };

  const mark = (D, ok) => (D ? (ok ? "good" : "bad") : "");
  function slot(q, k) {
    const v = C.v[k], p = pool(q), D = C.r, g = D && D.c[k] === v;
    return `<button class="slot ${v != null ? "full" : ""} ${C.sel === "s" + k ? "sel" : ""} ${mark(D, g)}" data-s="${k}" ${C.done || locked(k) ? "disabled" : ""} aria-label="${k + 1}-joy">${v != null ? esc(p[v]) : "…"}${D && !g ? `<small>To'g'risi: ${esc(p[D.c[k]])}</small>` : ""}</button>`;
  }
  function bankHTML(q, p) {
    if (C.done) return "";
    return `<div class="bank">${p.map((t, k) => `<button class="chip ${C.v.includes(k) && q.k !== "place" || (q.k === "place" && C.v[k] !== null) ? "off" : ""} ${C.sel === k ? "sel" : ""}" data-c="${k}">${esc(t)}</button>`).join("")}</div>`;
  }
  const FACE = { amaldor: ["#2b6cb0", "#c98a5e", "#fff", 0], karvonboshi: ["#8a5200", "#b97a4e", "#e39a1d", 0], podsho: ["#0f8f98", "#c98a5e", "#ffd23f", 1] };
  const face = (n) => { const [a, b, c, crown] = FACE[n] || FACE.amaldor; return `<svg viewBox="0 0 76 88" aria-hidden="true"><path d="M4 88 Q6 58 38 56 Q70 58 72 88Z" fill="${a}"/><path d="M30 58 L38 74 L46 58Z" fill="#fff4dc"/><rect x="31" y="46" width="14" height="14" fill="${b}"/><ellipse cx="38" cy="36" rx="16" ry="18" fill="${b}"/><path d="M23 40 Q26 62 38 62 Q50 62 53 40 Q48 50 38 48 Q28 50 23 40Z" fill="#33221a"/><circle cx="32" cy="35" r="2" fill="#1c100a"/><circle cx="44" cy="35" r="2" fill="#1c100a"/>${crown ? `<path d="M20 26 L18 6 L28 15 L38 2 L48 15 L58 6 L56 26 Q38 20 20 26Z" fill="${c}"/><circle cx="38" cy="16" r="3.4" fill="#c62f3e"/>` : `<path d="M18 27 Q16 8 38 7 Q60 8 58 27 Q38 19 18 27Z" fill="${c}"/><path d="M19 25 Q38 14 57 21" stroke="#0002" stroke-width="3" fill="none"/>`}</svg>`; };

  /* asrlar soati: v = [asr, asrning qismi] */
  const asr = (q, v) => (v[0] ? `${ROM[v[0]]} asr${v[1] === null ? "" : " " + q.sel[v[1]]}` : "Milni asrga suring");
  function clockHTML(q, cut) {
    const D = C.r, P = (n, r) => { const a = (n * 30 - 90) * Math.PI / 180; return [150 + r * Math.cos(a), 150 + r * Math.sin(a)]; };
    return `<div class="soat"><svg viewBox="0 0 300 300" id="sz" ${C.done ? "" : `tabindex="0" role="slider" aria-label="Asr" aria-valuemin="1" aria-valuemax="12" aria-valuenow="${C.v[0] || 12}" aria-valuetext="${esc(asr(q, C.v))}"`}><circle class="rim" cx="150" cy="150" r="147"/><circle class="face" cx="150" cy="150" r="134"/>` +
      ROM.slice(1).map((t, k) => { const n = k + 1, [x, y] = P(n, 108); return `<text data-n="${n}" class="${cut.includes(n) ? "cut" : ""} ${D && D.c[0] === n ? "good" : C.v[0] === n ? "on" : ""}" x="${x}" y="${y + 8}">${t}</text>`; }).join("") +
      `<g id="mil" style="transform:rotate(${(C.v[0] || 12) * 30}deg)"><path d="M143 164 L150 78 L157 164Z"/><circle cx="150" cy="78" r="8"/></g><circle class="rim" cx="150" cy="150" r="11"/></svg><p id="asr" aria-live="polite">${esc(asr(q, C.v))}</p></div>` +
      `<div class="qism">${q.sel.map((t, k) => `<button data-qi="${k}" aria-pressed="${C.v[1] === k}" class="${D ? (D.c[1] === k ? "good" : C.v[1] === k ? "bad" : "") : ""}" ${C.done ? "disabled" : ""}>${esc(t)}</button>`).join("")}</div>` + (D && !D.ok ? `<div class="box good"><b>To'g'risi: ${esc(asr(q, D.c))}</b></div>` : "");
  }

  function body(q) {
    const D = C.r, h = H().half || {}, cut = h.cut || [];
    if (q.k === "kim") return `<div class="kim4">${q.items.map((t, k) => `<button class="kim ${cut.includes(k) ? "cut" : ""} ${D ? (D.c === k ? "good" : C.v === k ? "bad" : "") : ""}" data-kim="${k}" aria-pressed="${C.v === k}" ${C.done ? "disabled" : ""}>${ODAM(...q.pic[k])}<b>${esc(t)}</b><span>${C.v === k ? esc(q.tok) : ""}</span></button>`).join("")}</div>` +
      (C.done ? "" : `<div class="bank oram"><button class="chip" data-or="1">${esc(q.tok)}</button><span>O'ramni olimga sudrang yoki olimni bosing.</span></div>`);
    if (q.k === "guvohnoma") return `<div class="guv"><div class="surat">${ODAM(...q.pic)}</div><div>${q.f.map((t, k) => `<div class="satr" role="group" aria-label="${esc(t)}"><b>${esc(t)}</b><div>${q.sel[k].map((x, n) => `<button data-g="${k}-${n}" aria-pressed="${C.v[k] === n}" class="${D ? (D.c[k] === n ? "good" : C.v[k] === n ? "bad" : "") : ""}" ${C.done || locked(k) ? "disabled" : ""}>${esc(x)}</button>`).join("")}</div></div>`).join("")}</div></div>`;
    if (q.k === "soat") return clockHTML(q, cut);
    if (q.k === "nom") return C.done ? `<div class="list">${D.c.map((x, k) => `<div class="opt ${mark(D, x === C.v[k])}"><b>${k + 1}</b><span>${esc(q.items[C.v[k]])}${x === C.v[k] ? "" : `. To'g'risi: ${esc(q.items[x])}`}</span></div>`).join("")}</div>` : `<p>Nomni xaritadagi raqamli joyga sudrang. Telefonda: nomni, keyin joyni bosing. Qaytarish uchun joyning ustiga bosing.</p>` + bankHTML(q, q.items);
    if (q.k === "one") {
      const L = letters(q), lk = look(q), cls = (l) => `${cut.includes(l) ? "cut" : ""} ${D ? (D.c === l ? "good" : C.v === l ? "bad" : "") : ""}`;
      const at = (l) => `data-o="${l}" aria-pressed="${C.v === l}" ${C.done ? "disabled" : ""}`;
      if (lk === "doors") return `<div class="doors ${L.every((l) => q.o[l].length <= 14) ? "tall" : ""}">${L.map((l) => `<button class="door ${cls(l)}" ${at(l)}>${esc(q.o[l])}</button>`).join("")}</div>`;
      if (lk === "years") return `<div class="years">${[...L].sort((a, b) => q.o[a].match(/\d{3,4}/)[0] - q.o[b].match(/\d{3,4}/)[0]).map((l) => `<button class="yr ${cls(l)}" ${at(l)}>${esc(q.o[l])}</button>`).join("")}</div>`;
      return (lk === "pins" ? `<p class="box" style="margin:0 0 10px">Xaritadagi shaharni bosing yoki ro'yxatdan tanlang.</p>` : "") + `<div class="list">${L.map((l) => `<button class="opt ${cls(l)}" ${at(l)}><b>${l}</b><span>${esc(q.o[l])}</span></button>`).join("")}</div>`;
    }
    if (q.k === "multi") {
      if (isTF(q)) {
        const k = C.tf.indexOf(null);
        if (k >= 0 && !C.done) return `<div class="deck"><div class="tfc" id="tfc" tabindex="0">${esc(q.items[k])}</div></div><div class="tfb"><button class="n" data-tf="0">← Noto'g'ri</button><button class="y" data-tf="1">To'g'ri →</button></div><p class="ends" style="margin-top:12px"><span>${k + 1} / ${q.items.length} hukm</span><span>kartani suring yoki tugmani bosing</span></p>`;
        return `<div class="tfl">${q.items.map((t, n) => { const y = C.v.includes(n), g = D && D.c.includes(n) === y; return `<button data-fl="${n}" class="${mark(D, g)}" ${C.done || cut.includes(n) ? "disabled" : ""}><span>${esc(t)}${D && !g ? `<small>Aslida ${D.c.includes(n) ? "to'g'ri" : "noto'g'ri"}</small>` : ""}</span><em class="${y ? "y" : ""}">${y ? "To'g'ri" : "Noto'g'ri"}</em></button>`; }).join("")}</div>`;
      }
      return `<div class="list">${q.items.map((t, n) => `<button class="opt ${cut.includes(n) ? "cut" : ""} ${D ? (D.c.includes(n) ? "good" : C.v.includes(n) ? "bad" : "") : ""}" data-mu="${n}" aria-pressed="${C.v.includes(n)}" ${C.done ? "disabled" : ""}><b>${n + 1}</b><span>${esc(t)}</span></button>`).join("")}</div>`;
    }
    if (q.k === "seq") return `<div class="rows">${q.items.map((_, k) => `<div class="row seq"><span>${k + 1}</span>${slot(q, k)}</div>`).join("")}</div>` + bankHTML(q, q.items);
    if (q.k === "match") return `<div class="rows">${q.items.map((t, k) => `<div class="row"><span>${esc(t)}</span>${slot(q, k)}</div>`).join("")}</div>` + bankHTML(q, q.right);
    if (q.k === "text") return `<div class="txt">${q.txt.map((t, k) => esc(t) + (k < q.txt.length - 1 ? slot(q, k) : "")).join("")}</div>` + bankHTML(q, q.bank);
    if (q.k === "pick") return `<div class="txt">${q.txt.map((t, k) => esc(t) + (k < q.sel.length ? `<select data-p="${k}" aria-label="${k + 1}-tanlov" class="${mark(D, D && D.c[k] === C.v[k])}" ${C.done || locked(k) ? "disabled" : ""}><option value="">tanlang</option>${q.sel[k].map((x, n) => `<option value="${n}" ${C.v[k] === n ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>${D && D.c[k] !== C.v[k] ? `<small>${esc(q.sel[k][D.c[k]])}</small>` : ""}` : "")).join("")}</div>`;
    if (q.k === "year") { const [a, b] = h.range || [q.lo, q.hi]; return `<div class="year" id="yy">${C.v}</div><input type="range" id="yr" aria-label="Yil" min="${a}" max="${b}" value="${C.v}" ${C.done ? "disabled" : ""}><div class="ends"><span>${a}</span><span>${b}</span></div>` + (D ? `<div class="box ${D.ok ? "good" : "bad"}"><b>Aniq yil: ${D.c}</b></div>` : ""); }
    if (q.k === "open") return q.f.map((t, k) => `<label class="f">${esc(t)}<input type="text" id="in${k}" data-i="${k}" autocomplete="off" class="${D ? mark(1, D.each[k]) : ""}" ${C.done || locked(k) ? "disabled" : ""}>${D && !D.each[k] ? `<span>To'g'risi: ${esc(D.c[k])}</span>` : ""}</label>`).join("");
    if (q.k === "place") return (C.done ? `<div class="list">${q.items.map((t, k) => `<div class="opt ${mark(D, D && D.c[k] === C.v[k])}"><span>${esc(t)}: <b style="all:unset;font-weight:700">${esc(q.dots[D ? D.c[k] : C.v[k]])}</b></span></div>`).join("")}</div>` : `<p>Yorliqni xaritadagi nuqtaga olib boring. Telefonda: yorliqni, keyin nuqtani bosing. Qo'yilganini qaytarish uchun ustiga bosing.</p>` + bankHTML(q, q.items) + `<div class="list" style="margin-top:10px">${q.items.map((t, k) => (C.v[k] === null ? "" : `<button class="opt" data-b="${k}" ${locked(k) ? "disabled" : ""}><span>${esc(t)}: ${esc(q.dots[C.v[k]])}</span></button>`)).join("")}</div>`);
    /* suhbat */
    const st = C.log, now = C.step || q.first;
    return `<div class="trust"><span>Suhbatdagi ishonch</span>${Array.from({ length: q.n }, (_, k) => `<i class="${st[k] ? (st[k].ok ? "on" : "off") : ""}"></i>`).join("")}</div><div class="talk">` +
      (st.length ? `<div class="me ${"old"}">${esc(st[st.length - 1].me)}</div>` : "") +
      `<div class="say">${face(now.who)}<div><b>${esc(now.name)}</b>${esc(now.t)}</div></div>` +
      (C.done || !now.o ? "" : `<div class="list">${now.o.map((t, k) => `<button class="opt" data-d="${k}"><b>${k + 1}</b><span>${esc(t)}</span></button>`).join("")}</div>`) + `</div>`;
  }

  function draw(msg) {
    const q = Qn(); if (!C) { C = fresh(q); applyHelp(q); }
    const needMap = !!q.pins || onMap(q);
    if (needMap && !MAP) { map().then(() => S && Qn() === q && draw(msg)).catch(() => { if (q.pins) { delete q.pins; draw(msg); } else toast("Xarita ochilmadi."); }); if (onMap(q)) return; }
    const isMap = needMap && MAP, exam = S.mode === "imtihon", [city, sc] = S.stops[i], h = H(), n = S.questions.length;
    shell(isMap);
    const right = exam ? mmss(Math.max(0, Math.round((S.until - Date.now()) / 1000))) : `${S.pts} ball`;
    if (isMap) { paint(sc); $("view").dataset.k = "map"; $("view").className = ""; drawMap(q); hud(C.done || q.k !== "one" ? "Xarita" : "Xarita", KIND[q.k], right); }
    else view(sc, city, `${i + 1}-manzil`, right, camels());
    const help = !exam && !C.done && q.k !== "suhbat", keep = $("q").scrollTop, left = S.left;
    const rest = S.questions.filter((x) => !S.a[x.id]).length;
    $("q").innerHTML = `<div class="way" aria-label="${i + 1} / ${n}">${S.questions.map((x, k) => { const a = S.a[x.id]; return `<i class="${a ? (exam ? "done" : a.ok ? "ok" : "no") : k === i ? "now" : ""}"></i>`; }).join("")}</div>` +
      `<div class="top"><span>${i + 1} / ${n}. ${q.k === "multi" && isTF(q) ? "To'g'ri yoki noto'g'ri" : KIND[q.k]}</span><span class="act">${!C.done && rest > 1 ? `<button id="skip">Keyinroq</button>` : ""}<button id="end">Tugatish</button></span></div>` +
      (q.t ? `<h2>${esc(q.t)}</h2>` : "") + (q.img ? `<img class="qi" id="qi" alt="Savol rasmi">` : "") + body(q) + `<div id="say" aria-live="polite">${sayHTML(q, msg)}</div>` +
      (help ? `<div class="help"><button id="h1" ${q.half && left.half && !h.half ? "" : "disabled"}>50/50 (${left.half})<small>${HALF[q.k]}</small></button><button id="h2" ${q.clue && left.clue && !h.clue ? "" : "disabled"}>Dalil (${left.clue})<small>${q.clue || h.clue ? "yo'l ko'rsatadi" : "bu savolda yo'q"}</small></button><button id="h3" ${left.again && !h.again ? "" : "disabled"}>Yana imkon (${left.again})<small>${h.again === "on" ? "yoqildi" : h.again ? "ishlatildi" : "xato kechiriladi"}</small></button></div>` : "") + `<div class="bot">` +
      (C.done ? `<button class="main" id="next">${rest ? "Karvon yo'lga!" : (DEMO && DEMO.oxiri) || "Manzilga yetdik: natija"}</button>` :
        `<div class="go"><button id="sure" aria-pressed="${C.sure}">Aniq bilaman<small>topsa +50, xato −50</small></button><button class="main" id="ck" ${ready(q) ? "" : "disabled"}>${exam ? "Javobni topshirish" : "Tekshirish"}</button></div>`) + "</div>";
    $("q").scrollTop = keep; bind(q);
    if (q.img && !DEMO) image(q.id);
  }
  function sayHTML(q, msg) {
    const h = H(), D = C.r; let s = "";
    if (C.offer && !C.done) s += `<div class="box"><b>Qiynalyapsizmi? 50/50 qilib beraymi?</b><br><button class="main" id="yes">Ha, yordam bering</button><button class="alt" id="no">O'zim topaman</button></div>`;
    if (h.clue && !C.done) s += `<div class="box"><b>Dalil</b>\n${esc(h.clue)}</div>`;
    if (msg) s += `<div class="box bad"><b>${esc(msg)}</b></div>`;
    if (D) s += `<div class="box ${D.ok ? "good" : "bad"}"><b>${D.ok ? "To'g'ri!" : "Bu safar xato."} ${D.pt > 0 ? "+" + D.pt + " ball" : D.pt < 0 ? "−" + -D.pt + " ball" : ""}</b>${D.e ? "\n" + esc(D.e) : ""}</div>`;
    return s;
  }
  const IMG = {};
  async function image(id) {
    try { if (!IMG[id]) { const r = await fetch("/api/s/qimg/" + id, { headers: { "X-Kv-Token": TOKEN || "" } }); if (!r.ok) throw 0; IMG[id] = URL.createObjectURL(await r.blob()); } if ($("qi")) $("qi").src = IMG[id]; } catch (e) { if ($("qi")) $("qi").replaceWith("Rasm ochilmadi."); }
  }
  function drawMap(q) {
    const D = C.r, cut = (H().half || {}).cut || [];
    if (q.k === "nom") return drawNom(q);
    const pts = q.k === "place" ? q.dots.map((d) => MAP.dots[plain(d)]) : ["A", "B", "C", "D"].map((l) => q.pins[l]);
    const svg = mapSVG(pts, (u) => pts.map((p, k) => {
      const l = "ABCD"[k];
      if (q.k === "one") {
        if (cut.includes(l)) return "";
        return `<circle class="pin ${D ? (D.c === l ? "good" : C.v === l ? "bad" : "") : C.v === l ? "sel" : ""}" cx="${p[0]}" cy="${p[1]}" r="${11 * u}"/><text x="${p[0]}" y="${p[1] + 29 * u}">${esc(q.o[l])}</text><circle class="hit" data-m="${l}" tabindex="0" role="button" aria-label="${esc(q.o[l])}" cx="${p[0]}" cy="${p[1]}" r="${22 * u}"/>`;
      }
      const it = C.v.indexOf(k), okk = D && it >= 0 && D.c[it] === k;
      return `<circle class="pin ${D ? (it < 0 ? "" : okk ? "good" : "bad") : it >= 0 ? "sel" : ""}" cx="${p[0]}" cy="${p[1]}" r="${11 * u}"/><text x="${p[0]}" y="${p[1] + 29 * u}">${esc(q.dots[k])}</text>${it >= 0 ? `<text x="${p[0]}" y="${p[1] - 18 * u}" style="fill:#ffe27a">${esc(q.short[it])}</text>` : ""}<circle class="hit" data-m="${k}" tabindex="0" role="button" aria-label="${esc(q.dots[k])}" cx="${p[0]}" cy="${p[1]}" r="${26 * u}"/>`;
    }).join(""));
    $("view").innerHTML = `<div class="sc">${svg}</div><div class="hud"></div>`;
    if (!C.done) $("view").querySelectorAll(".hit").forEach((e) => {
      const f = () => { if (q.k === "one") C.v = e.dataset.m; else { const k = +e.dataset.m, it = C.v.indexOf(k); if (C.sel !== null) put(q, C.sel, k); else if (it >= 0 && !locked(it)) C.v[it] = null; } touch(); draw(); };
      e.onclick = f; e.onkeydown = (v) => { if (v.key === "Enter" || v.key === " ") { v.preventDefault(); v.stopPropagation(); f(); } };
    });
  }
  /* hududga nom qo'yish: nuqtalar shahar emas, xaritadagi joy */
  function drawNom(q) {
    const D = C.r, yoz = q.yozuv || [];
    $("view").innerHTML = `<div class="sc">${mapSVG([...q.pts, ...yoz.map((t) => [t[1], t[2]])], (u) => yoz.map(([t, x, y, a]) => `<text class="daryo" x="${x}" y="${y}" transform="rotate(${a || 0} ${x} ${y})">${esc(t)}</text>`).join("") + q.pts.map(([x, y], k) => {
      const v = C.v[k], g = D && D.c[k] === v;
      return `<circle class="pin ${D ? (g ? "good" : "bad") : v !== null || C.sel === "s" + k ? "sel" : ""}" cx="${x}" cy="${y}" r="${15 * u}"/><text class="raqam" x="${x}" y="${y + 5 * u}">${k + 1}</text>${v !== null ? `<text class="nom" x="${x}" y="${y + 38 * u}">${esc(q.items[v])}</text>` : ""}<circle class="hit" data-m="${k}" tabindex="0" role="button" aria-label="${k + 1}-joy${v !== null ? ": " + esc(q.items[v]) : ""}" cx="${x}" cy="${y}" r="${32 * u}"/>`;
    }).join(""))}</div><div class="hud"></div>`;
    if (!C.done) $("view").querySelectorAll(".hit").forEach((e) => {
      const f = () => { const k = +e.dataset.m; if (locked(k)) return; if (typeof C.sel === "number") put(q, C.sel, k); else if (C.v[k] !== null) C.v[k] = null; else C.sel = C.sel === "s" + k ? null : "s" + k; touch(); draw(); };
      e.onclick = f; e.onkeydown = (v) => { if (v.key === "Enter" || v.key === " ") { v.preventDefault(); v.stopPropagation(); f(); } };
    });
  }
  /* yorliqni joyiga qo'yish: slotlarda qiymat — yorliq raqami, xaritada — nuqta raqami */
  function put(q, chip, to) {
    if (q.k === "place") { const was = C.v.indexOf(to); if (was >= 0) { if (locked(was)) return; C.v[was] = null; } C.v[chip] = to; }
    else { if (to == null) to = C.v.indexOf(null); if (to < 0 || locked(to)) return; C.v[to] = chip; }
    C.sel = null;
  }
  function touch() { C.offer = false; quiet(); }
  function quiet() {
    clearTimeout(idle);
    if (!S || S.mode !== "mashq" || !C || C.done) return;
    idle = setTimeout(() => { const q = S && Qn(); if (!q || !C || C.done || !q.half || !S.left.half || H().half || C.asked || document.hidden) return; C.offer = C.asked = true; $("say").innerHTML = sayHTML(q); offer(); $("say").scrollIntoView({ block: "nearest", behavior: still ? "auto" : "smooth" }); }, 15000);
  }
  const offer = () => { if ($("yes")) { $("yes").onclick = () => help("half"); $("no").onclick = () => { C.offer = false; $("say").innerHTML = sayHTML(Qn()); }; } };
  const help = (what) => once(async () => {
    const q = Qn(), r = await api("/api/kv/help", { sid: S.sid, qid: q.id, what });
    S.h[q.id] = r.h; S.left = r.left; C.offer = false; if (what === "half") applyHelp(q); beep([[440, 0, .12], [554, .08, .2]]); draw(); quiet();
  });

  function bind(q) {
    $("end").onclick = () => { $("say").innerHTML = `<div class="box"><b>Safarni shu yerda tugatasizmi?</b><br>Ishlanmagan savollar javobsiz hisoblanadi.<br><button class="main" id="yq">Ha, natijani ko'rish</button><button class="alt" id="nq">Davom etaman</button></div>`; $("say").scrollIntoView({ block: "nearest" }); $("yq").onclick = () => once(finish); $("nq").onclick = () => draw(); };
    each("[data-i]", (n) => { n.value = C.v[n.dataset.i]; n.oninput = () => { C.v[n.dataset.i] = n.value; $("ck").disabled = !ready(q); quiet(); }; });
    offer();
    if (C.done) return ($("next").onclick = next);
    $("sure").onclick = () => { C.sure = !C.sure; $("sure").setAttribute("aria-pressed", C.sure); };
    $("ck").onclick = check; if ($("skip")) $("skip").onclick = () => { const k = nextOf(); if (k >= 0) travel(k); };
    if ($("h1")) { $("h1").onclick = () => help("half"); $("h2").onclick = () => help("clue"); $("h3").onclick = () => help("again"); }
    each("[data-o]", (b) => (b.onclick = () => { C.v = b.dataset.o; touch(); draw(); }));
    each("[data-mu]", (b) => (b.onclick = () => { const n = +b.dataset.mu; C.v = C.v.includes(n) ? C.v.filter((x) => x !== n) : [...C.v, n]; touch(); draw(); }));
    each("[data-fl]", (b) => (b.onclick = () => { const n = +b.dataset.fl; tf(q, n, !C.tf[n]); }));
    each("[data-tf]", (b) => (b.onclick = () => tf(q, C.tf.indexOf(null), b.dataset.tf === "1")));
    each("[data-p]", (s) => (s.onchange = () => { C.v[s.dataset.p] = s.value === "" ? null : +s.value; $("ck").disabled = !ready(q); quiet(); }));
    each("[data-b]", (b) => (b.onclick = () => { C.v[b.dataset.b] = null; touch(); draw(); }));
    each("[data-d]", (b) => (b.onclick = () => step(q, +b.dataset.d)));
    each("[data-kim]", (b) => (b.onclick = () => { C.v = +b.dataset.kim; touch(); draw(); }));
    each("[data-g]", (b) => (b.onclick = () => { const [k, n] = b.dataset.g.split("-"); C.v[+k] = +n; touch(); draw(); }));
    each("[data-qi]", (b) => (b.onclick = () => { C.v[1] = +b.dataset.qi; touch(); draw(); }));
    if ($("sz")) spin(q, $("sz"));
    if ($("yr")) $("yr").oninput = (e) => { C.v = +e.target.value; $("yy").textContent = C.v; $("ck").disabled = !ready(q); quiet(); };
    each(".slot", (b) => (b.onclick = () => { const k = +b.dataset.s; if (C.v[k] != null) C.v[k] = null; else C.sel = C.sel === "s" + k ? null : "s" + k; touch(); draw(); }));
    each(".chip", (b) => drag(q, b));
    if ($("tfc")) swipe(q, $("tfc"));
  }
  /* soat mili: barmoq bilan aylantirish, raqamni bosish yoki strelka tugmalari */
  function spin(q, z) {
    const cut = (H().half || {}).cut || []; let on = false;
    const set = (n) => {
      if (cut.includes(n) || n === C.v[0]) return;
      C.v[0] = n; $("mil").style.transform = `rotate(${n * 30}deg)`; $("asr").textContent = asr(q, C.v); $("ck").disabled = !ready(q);
      z.setAttribute("aria-valuenow", n); z.setAttribute("aria-valuetext", asr(q, C.v));
      z.querySelectorAll("[data-n]").forEach((t) => t.classList.toggle("on", +t.dataset.n === n)); quiet();
    };
    const at = (e) => { const r = z.getBoundingClientRect(), a = Math.atan2(e.clientX - r.left - r.width / 2, r.top + r.height / 2 - e.clientY) * 180 / Math.PI; set((Math.round(a / 30) + 12) % 12 || 12); };
    z.onpointerdown = (e) => { on = true; z.setPointerCapture(e.pointerId); at(e); };
    z.onpointermove = (e) => on && at(e);
    z.onpointerup = z.onpointercancel = () => (on = false);
    z.onkeydown = (e) => { const d = { ArrowLeft: 11, ArrowDown: 11, ArrowRight: 1, ArrowUp: 1 }[e.key]; if (!d) return; e.preventDefault(); let n = C.v[0] || 12; do n = (n + d) % 12 || 12; while (cut.includes(n)); set(n); };
  }
  function tf(q, n, yes) { if (n < 0) return; C.tf[n] = yes; C.v = q.items.map((_, k) => k).filter((k) => C.tf[k]); beep([[yes ? 620 : 380, 0, .08]]); touch(); draw(); }
  function swipe(q, e) {
    let x0 = null, dx = 0;
    e.onpointerdown = (v) => { x0 = v.clientX; e.setPointerCapture(v.pointerId); };
    e.onpointermove = (v) => { if (x0 === null) return; dx = v.clientX - x0; e.style.transform = `translateX(${dx}px) rotate(${dx / 22}deg)`; e.style.background = Math.abs(dx) > 70 ? (dx > 0 ? "var(--okb)" : "var(--nob)") : ""; };
    e.onpointerup = e.onpointercancel = (v) => { const go = v.type === "pointerup" && Math.abs(dx) > 70; const y = dx > 0; x0 = null; dx = 0; if (go) tf(q, C.tf.indexOf(null), y); else { e.style.transform = ""; e.style.background = ""; } };
  }
  function drag(q, b) {
    const id = +b.dataset.c, one = b.dataset.or; let g = null, p = null, moved = false;
    b.onpointerdown = (e) => { p = [e.clientX, e.clientY]; moved = false; b.setPointerCapture(e.pointerId); };
    b.onpointermove = (e) => {
      if (!p) return;
      if (!g && Math.hypot(e.clientX - p[0], e.clientY - p[1]) > 7) { g = document.createElement("div"); g.className = "chip ghost"; g.textContent = b.textContent; document.body.append(g); b.style.opacity = .3; moved = true; }
      if (g) { g.style.left = e.clientX + "px"; g.style.top = e.clientY + "px"; }
    };
    const end = (e) => {
      p = null; if (!g) return; g.remove(); g = null; b.style.opacity = "";
      const t = e.type === "pointerup" && document.elementFromPoint(e.clientX, e.clientY); if (!t) return;
      const s = t.closest(one ? ".kim" : onMap(q) ? ".hit" : ".slot");
      if (s && one) { if (!s.classList.contains("cut")) { C.v = +s.dataset.kim; touch(); draw(); } return; }
      if (s && !s.disabled) { put(q, id, +(onMap(q) ? s.dataset.m : s.dataset.s)); touch(); draw(); }
    };
    b.onpointerup = end; b.onpointercancel = end;
    b.onclick = () => { if (moved || one) return; if (q.k === "place" || (q.k === "nom" && typeof C.sel !== "string")) C.sel = C.sel === id ? null : id; else put(q, id, typeof C.sel === "string" ? +C.sel.slice(1) : null); touch(); draw(); };
  }
  const step = (q, k) => once(async () => {
    const r = await api("/api/kv/step", { sid: S.sid, qid: q.id, step: C.v.length, v: k }), now = C.step || q.first;
    if (r.late) { toast("Vaqt tugadi."); return finish(); }
    const got = r.v == null ? k : r.v;   /* javob boshqa oynada berilgan bo'lsa, o'shanisi qoladi */
    C.v.push(got); C.log.push({ me: now.o[got], ok: r.ok }); C.step = r.next; S.d[q.id] = { v: C.v, log: C.log, step: C.step }; beep(r.ok ? GOOD : BAD); draw();
  });

  const check = () => {
    const q = Qn(); if (!C || C.done || !ready(q)) return;
    return once(async () => {
      const r = await api("/api/kv/answer", { sid: S.sid, qid: q.id, v: C.v, sure: C.sure });
      if (r.late) { toast("Vaqt tugadi."); return finish(); }
      if (r.again) { S.h[q.id] = r.h; beep(BAD); return draw("Xato, lekin yana bir imkoningiz bor. Javobni o'zgartiring."); }
      clearTimeout(idle);
      if (r.saved) { S.a[q.id] = { v: C.v }; return next(); }
      const was = camels();
      S.a[q.id] = { v: r.v, ok: r.ok, pt: r.pt }; S.pts = r.pts; C.done = true; C.r = r; draw();
      beep(r.ok ? GOOD : BAD);
      if (r.ok) { gems(); $("view").classList.add("jump"); setTimeout(() => $("view") && $("view").classList.remove("jump"), 1100); if (camels() > was) toast("Karvoningizga yana bir tuya qo'shildi!"); }
      $("say").scrollIntoView({ block: "nearest", behavior: still ? "auto" : "smooth" });
    });
  };
  const nextOf = () => { const n = S.questions.length; for (let k = 1; k <= n; k++) { const j = (i + k) % n; if (!S.a[S.questions[j].id] && j !== i) return j; } return -1; };
  function next() { const k = nextOf(); if (k < 0) return busy ? finish() : once(finish); travel(k); }
  function travel(k) {
    const go = () => { if (!S) return; $("toast").textContent = ""; i = k; C = null; draw(); $("q").scrollTop = 0; quiet(); };
    if (still || $("view").dataset.k === "map") return go();
    $("view").classList.add("walk"); each("button", (b) => (b.disabled = true)); beep([[196, 0, .06], [196, .22, .06], [196, .44, .06]]);
    setTimeout(go, 850);
  }

  /* ---------- natija ---------- */
  async function finish() {
    const r = await api("/api/kv/finish", { sid: S.sid }), old = S;
    clearInterval(clock); clearTimeout(idle);
    if (r.empty) { toast("Hali birorta savolga javob berilmadi."); return home(); }
    const by = Object.fromEntries(old.questions.map((q) => [q.id, q])), n = (f) => r.items.filter(f).length;
    S = null; C = null;
    shell(); await map().catch(() => {});
    const drawEnd = () => {
      paint(r.correct / r.total >= .7 ? "bahor" : "shom");
      if (!MAP) return view("bahor", "Safar tugadi", "", `${r.pts} ball`, 3);
      const P = old.stops.map((s) => [s[0], ...(MAP.dots[s[0]] || [500, 300])]);
      $("view").dataset.k = "end"; $("view").innerHTML = `<div class="sc in route">${mapSVG(P.map((p) => [p[1], p[2]]), (u) => `<path class="road" d="M${P.map((p) => p[1] + " " + p[2]).join("L")}"/>` + P.map((p, k) => `<circle class="pin ${r.items[k] && r.items[k].ok ? "good" : "bad"}" cx="${p[1]}" cy="${p[2]}" r="${9 * u}"/><text x="${p[1]}" y="${p[2] + 26 * u}">${esc(p[0])}</text>`).join(""))}</div><div class="hud"></div>`;
      hud("Safar tugadi", old.topic.name, `${r.pts} ball`);
    };
    app.firstElementChild.classList.add("map"); drawEnd();
    const bad = n((x) => !x.clean && x.v !== null);
    $("q").innerHTML = `<div class="pg"><span class="big">${r.correct} / ${r.total}</span><h2>${esc(r.grade)}, ${r.pct}%${r.pct >= 50 && r.best && r.best <= r.pts ? ". Bu mavzudagi eng yaxshi ballingiz!" : ""}</h2>` +
      `<div class="tri"><div><b>${n((x) => x.clean && !x.used)}</b>yordamsiz topdingiz</div><div><b>${n((x) => x.ok && !(x.clean && !x.used))}</b>yordam bilan topdingiz</div><div><b>${n((x) => !x.ok)}</b>topilmadi</div></div>` + (n((x) => !x.ok && x.sure) ? `<p>«Aniq bilaman» deb adashgan savollaringiz: ${n((x) => !x.ok && x.sure)}. Avval shularni qayta o'qing.</p>` : "") +
      (bad ? `<button class="main" id="redo" style="width:100%">Faqat xatolarni qayta ishlash (${bad})</button>` : "") + `<div class="res">${r.items.map((x, k) => { const q = by[x.id]; return `<details class="${x.ok ? "" : "x"}"><summary>${esc(old.stops[k][0])}: ${esc(q.t || KIND[q.k])}</summary>${q.k === "suhbat" ? "" : `<p><b>To'g'ri javob:</b> ${esc(answer(q, x.c))}</p>`}${x.e ? `<p>${esc(x.e)}</p>` : ""}</details>`; }).join("")}</div>` +
      `<p>${DEMO ? esc(DEMO.after) : r.bolim === "inter" ? "Natija Karvon hisobingizga yozildi. U testlar statistikasi va reytingga qo'shilmaydi." : r.retry ? "To'g'ri topilganlari «Mening xatolarim»dan chiqarildi." : "Natija botdagi «Testlar tarixi»ga yozildi, xatolar «Mening xatolarim»ga tushdi."}</p><div class="bot"><button id="hm">Boshqa mavzu tanlash</button></div></div>`;
    $("q").scrollTop = 0; if (!bad) gems();
    if ($("redo")) $("redo").onclick = () => once(async () => begin(await api("/api/kv/start", r.result ? { retry_i: r.result } : { retry: r.attempt, ids: r.items.filter((x) => !x.clean && x.v !== null).map((x) => x.id) })));
    if ($("redo") && r.attempt == null && !r.result) $("redo").remove();
    $("hm").onclick = home;
    END = drawEnd;
  }
  let END = null;
  function answer(q, c) {
    if (q.k === "one") return (q.o[c] || "").trim() ? q.o[c] : c;
    if (q.k === "multi") return c.map((x) => q.items[x]).join("; ");
    if (q.k === "seq") return c.map((x, k) => `${k + 1}. ${q.items[x]}`).join("; ");
    if (q.k === "match") return c.map((x, k) => `${q.items[k]} — ${q.right[x]}`).join("; ");
    if (q.k === "text") return c.map((x) => q.bank[x]).join(", ");
    if (q.k === "pick") return c.map((x, k) => q.sel[k][x]).join(", ");
    if (q.k === "kim") return q.items[c];
    if (q.k === "guvohnoma") return c.map((x, k) => `${q.f[k]}: ${q.sel[k][x]}`).join("; ");
    if (q.k === "soat") return asr(q, c);
    if (q.k === "nom") return c.map((x, k) => `${k + 1}. ${q.items[x]}`).join("; ");
    if (q.k === "place") return c.map((x, k) => `${q.items[k]} — ${q.dots[x]}`).join("; ");
    return Array.isArray(c) ? c.join("; ") : String(c);
  }

  document.addEventListener("click", (e) => { if (e.target.id !== "snd") return; mute = !mute; LS.set("kv_mute", mute ? "1" : null); e.target.textContent = mute ? "Ovoz yo'q" : "Ovoz bor"; });
  document.addEventListener("keydown", (e) => {
    if (!S || !C) return;
    const typing = /^(INPUT|SELECT)$/.test(e.target.tagName), btn = e.target.closest && e.target.closest("button,[role=button],summary");
    if (e.key === "Enter" && !btn) { e.preventDefault(); C.done ? next() : check(); }
    if (typing || C.done || e.ctrlKey || e.metaKey || e.altKey) return;
    if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && $("tfc")) { e.preventDefault(); return tf(Qn(), C.tf.indexOf(null), e.key === "ArrowRight"); }
    const L = e.key.length === 1 ? e.key.toUpperCase() : "", b = /[1-8]/.test(L) ? $("q").querySelectorAll("[data-o],[data-mu],[data-d],[data-kim]")[+L - 1] : /[A-D]/.test(L) ? $("q").querySelector(`[data-o="${L}"]`) : null;
    if (b && !b.classList.contains("cut")) b.click();
  });
  let rz = 0; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { const k = $("view") && $("view").dataset.k; if (k === "map" && S && C) { const h = $("view").querySelector(".hud").innerHTML; drawMap(Qn()); $("view").querySelector(".hud").innerHTML = h; } else if (k === "end" && END) END(); }, 150); });

  /* ---------- boshlash: ?n=<kod> — botdagi yoki Mini App'dagi tugmadan ---------- */
  (async function () {
    if (DEMO) { shell(); ME = await api("/api/kv/me"); return DEMO.intro((t) => setup(t, home), (name) => view(name, "", "", "", 3), begin); }
    const p = new URLSearchParams(location.search), n = p.get("n"), t = +p.get("t");
    if (n || t) history.replaceState(null, "", location.pathname);
    if (n) await code(n);
    if (!TOKEN) return login();
    await home();
    if (t && ME) { try { const x = await api("/api/kv/topic/" + t); setup(x, home); } catch (e) { toast(e.message); } }
  })();
})();
