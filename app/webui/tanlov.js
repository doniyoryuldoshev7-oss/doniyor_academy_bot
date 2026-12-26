/* Veb-ilova: 📖 Faktlar → 🧩 Interaktiv va test tanlash. Har faktga: 1) bir yoki bir nechta interaktiv qolip, 2) bir yoki bir nechta A–D test;
   oxirida murakkab testlar, keyin «Academy'ga joylash»: testlar savollar bazasiga, interaktivlar Karvon testiga tushadi.
   Har bosish darrov saqlanadi (server: webapp_tanlov.py, services/tanlov.py). Namuna haqiqiy Karvon sahifasida o'ynaladi. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.tanlov) return;
  const { wait, good } = OQ.u;
  const K = () => OQ.srKit;
  const H = "ABCD";
  const st = document.createElement("style");
  st.textContent = `
    #app:has(.tq) .x { float:left; margin:0 12px 0 0 !important; } #app:has(.tq) h1 { font-size:20px !important; margin:0; }
    .tq { clear:both; padding-top:12px; }
    .tq h2 { margin:18px 0 4px; font-size:20px; }
    .tq-f { font-size:20px; line-height:1.4; font-weight:700; margin:8px 0 10px; }
    .tq-g { display:grid; gap:12px; margin-top:12px; align-items:start; }
    .tq-k { border:2px solid var(--line2); border-radius:18px; overflow:hidden; background:var(--s1); display:flex; flex-direction:column; }
    .tq-k > button:not(.btn) { all:unset; box-sizing:border-box; cursor:pointer; display:flex; flex-direction:column; justify-content:flex-start; width:100%; }
    .tq-k img, .tq-yq { display:block; width:100%; aspect-ratio:2/1; object-fit:cover; object-position:50% 0; background:var(--s2); }
    .tq-yq { display:grid; place-items:center; text-align:center; font-weight:700; font-size:20px; padding:14px; }
    .tq-k .m { padding:12px 14px; } .tq-k .m b { display:block; font-size:17px; } .tq-k .btn { margin:0 14px 14px; width:auto; align-self:flex-start; }
    .tq-k:has([aria-pressed=true]), .tq-t[aria-pressed=true] { border-color:var(--b); background:#3b8cff1c; }
    .tq-k > button:not(.btn):focus-visible, .tq-t:focus-visible, .tq-n button:focus-visible { outline:3px solid var(--b2); outline-offset:2px; }
    .tq-t { font:inherit; color:inherit; text-align:left; border:2px solid var(--line2); border-radius:18px; background:var(--s1); padding:14px 16px; cursor:pointer; width:100%; }
    .tq-t .hint { margin-bottom:8px; } .tq-t strong { display:block; white-space:pre-line; margin-bottom:8px; line-height:1.4; }
    .tq-t span.v { display:block; padding:2px 0; } .tq-t span.v.ok { color:var(--g); font-weight:700; }
    .tq .tag.ol { display:none; background:var(--b); color:#fff; } .tq [aria-pressed=true] .tag.ol { display:inline-block; }
    .tq-w { background:#ffb84a22; border-radius:14px; padding:10px 14px; margin:10px 0; }
    .tq-b { display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; } .tq-b .btn { margin:0; }
    .tq .btn[aria-pressed=true] { background:var(--b); color:#fff; }
    .tq-p { position:sticky; bottom:calc(86px + env(safe-area-inset-bottom)); display:grid; grid-template-columns:auto 1fr; gap:8px; padding:10px 0; background:var(--bg); z-index:3; margin-top:14px; } .tq-p .btn { margin:0; }
    body.sr-wide .tq-p { bottom:0; }
    .tq-n { display:flex; flex-wrap:wrap; gap:5px; }
    .tq-n button { width:32px; height:32px; border-radius:9px; border:1.5px solid var(--line2); background:transparent; color:var(--t); font:700 13px inherit; cursor:pointer; padding:0; }
    .tq-n .ok { background:#2fd38c33; border-color:var(--g); } .tq-n .x0 { background:#ff6b7833; border-color:var(--r); text-decoration:line-through; } .tq-n .cur { box-shadow:0 0 0 3px var(--b); }
    .tq-o { position:fixed; inset:0; z-index:60; background:var(--bg); display:flex; flex-direction:column; padding-top:env(safe-area-inset-top); }
    .tq-o div { display:flex; gap:10px; align-items:center; padding:8px 12px; } .tq-o .btn { margin:0; } .tq-o iframe { flex:1; border:0; width:100%; background:#fff; }
    @media (min-width:900px) {
      body.sr-wide #app .tq-f { font-size:26px; } body.sr-wide #app .tq h2 { font-size:23px; }
      .tq-g.q { grid-template-columns:repeat(3,minmax(0,1fr)); align-items:stretch; } .tq-k > button:not(.btn) { flex:1; } .tq-g.t { grid-template-columns:repeat(2,minmax(0,1fr)); }
      .tq-t strong { font-size:18.5px; } .tq-k img, .tq-yq { aspect-ratio:16/10; }
    }`;
  document.head.appendChild(st);

  let D = null;      /* mavzu to'plami */
  let back = null;
  let kut = new Set(); /* serverga yetib bormagan tanlovlar: fakt kodi yoki "bog" */
  let zanjir = Promise.resolve();
  let busy = false;
  const NOM = (k) => D.qolip[k] || k;
  const tur = (id) => D.tur[id.slice(0, 2)];   /* BI2 — «Bilish»ning yana bir varianti */
  const W = (f) => D.tanlov[f.kod];

  /* tanlovlar navbat bilan yuboriladi; internet uzilsa, keyingi bosishda qayta yuboriladi */
  function saqla(kod) {
    kut.add(kod);
    const mid = D.id, T = D.tanlov, q = kut;
    zanjir = zanjir.then(async () => {
      for (const k of [...q]) { q.delete(k); try { await K().post("/api/sr/t/tanla", { mavzu: mid, kod: k, w: T[k] }); } catch (e) { q.add(k); throw e; } }
    }).catch((e) => toast("Saqlanmadi: " + e.message));
    return zanjir;
  }

  async function ochish(mid, orqaga) {
    wait();
    try { const d = await api("/api/sr/t/mavzu/" + mid); await zanjir; D = d; kut = new Set(); } catch (e) { toast(e.message); return orqaga(); }
    back = orqaga;
    const i = D.faktlar.findIndex((f) => !W(f).ok);
    if (i >= 0) return qolip(i);
    return D.tanlov.bog.ok ? yakun() : bogla();
  }

  const press = (n, on) => n.setAttribute("aria-pressed", on ? "true" : "false");
  const raqam = (kod) => D.faktlar.findIndex((f) => f.kod === kod) + 1;
  function nav(cur) {
    return el("div", { class: "tq-n" }, D.faktlar.map((f, k) => el("button", { class: (W(f).x ? "x0" : W(f).ok ? "ok" : "") + (k === cur ? " cur" : ""), title: f.matn, onclick: () => qolip(k) }, String(k + 1))));
  }
  const pastki = (orqa, matn, fn) => { const b = K().btn("", matn, fn); return [el("div", { class: "tq-p" }, K().btn("alt", "◀", orqa), b), b]; };
  /* keyingi tanlanmagan fakt; qolmagan bo'lsa murakkab testlar, ular ham ko'rilgan bo'lsa navbatdagi fakt */
  const keyingi = (i) => { const qoldi = (f) => !W(f).ok, k = D.faktlar.findIndex((f, n) => n > i && qoldi(f)), a = k < 0 ? D.faktlar.findIndex(qoldi) : k; return a >= 0 ? qolip(a) : !D.tanlov.bog.ok || i + 1 >= D.faktlar.length ? bogla() : qolip(i + 1); };
  function sarlavha(i, ...ichi) {
    const f = D.faktlar[i];
    K().S("🧩 " + D.nom, `${D.kitob_nom} · ${D.faktlar.filter((x) => W(x).ok).length} / ${D.faktlar.length} ta fakt tanlandi`, back,
      el("div", { class: "tq" }, nav(i), el("div", { class: "tq-f" }, f.matn), el("div", { class: "tq-b", style: "align-items:center;margin-top:0" },
        el("span", { class: "tag" }, `${i + 1}-fakt`), el("span", { class: "tag" }, `${f.bet}-bet`),
        K().btn("alt small", W(f).x ? "Faktni qaytarish" : "Bu fakt kerak emas", () => {
          const w = W(f); w.x = !w.x; w.ok = w.x; saqla(f.kod); return w.x ? keyingi(i) : qolip(i);
        })),
      f.z ? el("div", { class: "tq-w" }, "💬 " + f.z) : null,
      f.ozgargan ? el("div", { class: "tq-w" }, "Siz bu fakt matnini tuzatgansiz, testlar esa eski matnga tuzilgan. Testni diqqat bilan o'qing.") : null, ...ichi));
  }

  /* ---------- 1: interaktiv qolip ---------- */
  function qolip(i) {
    const f = D.faktlar[i], w = W(f);
    const orqa = () => (i ? test(i - 1) : back());
    if (w.x) return sarlavha(i, good("Bu fakt olib tashlangan. Unga interaktiv ham, test ham tuzilmaydi."), pastki(orqa, "Keyingisi", () => keyingi(i))[0]);
    const T = [];   /* [tugma, kalit]; kalit "" — interaktivsiz */
    const yangila = () => { T.forEach(([n, k]) => press(n, k ? w.qs.includes(k) : !w.qs.length)); b.textContent = `${w.qs.length ? w.qs.length + " ta interaktiv" : "Interaktivsiz"}, endi testlar`; };
    const tanla = (v) => { w.qs = !v ? [] : w.qs.includes(v) ? w.qs.filter((x) => x !== v) : [...w.qs, v]; saqla(f.kod); yangila(); };
    const tg = (n, k) => { T.push([n, k]); return n; };
    const [past, b] = pastki(orqa, "", () => test(i));
    const karta = f.q.map((q, k) => {
      const olib = q.birga.filter((x) => D.tanlov[x] && D.tanlov[x].x);
      return el("div", { class: "tq-k" }, tg(el("button", { onclick: () => tanla(q.kalit) }, el("img", { src: `/app/qolip/${q.k}.jpg`, alt: "" }),
        el("div", { class: "m" }, el("b", {}, NOM(q.k)), k ? null : el("span", { class: "tag active" }, "Tavsiyam"), " ", el("span", { class: "tag ol" }, "Olindi"),
          el("div", { class: "hint" }, q.s, q.birga.length > 1 ? ` Bitta interaktivda ${q.birga.map(raqam).filter(Boolean).join(", ")}-faktlar birga.` : ""),
          olib.length ? el("div", { class: "hint", style: "color:var(--o)" }, `Unda siz olib tashlagan ${olib.map(raqam).join(", ")}-fakt ham bor: tanlasangiz, uni Claude qayta tuzadi.`) : null)), q.kalit),
        K().btn("alt small", "▶ O'ynab ko'rish", () => namuna(f, q)));
    });
    /* egasi tanlagan hamma tur ko'rinib turadi: bu faktga tuzilmagani ham shunday kartochka, tanlansa Claude tuzadi */
    const boshqa = Object.keys(D.qolip).filter((k) => !f.q.some((q) => q.k === k)).map((k) => {
      const g = D.faktlar.find((x) => x.q.some((q) => q.k === k));
      return el("div", { class: "tq-k" }, tg(el("button", { onclick: () => tanla("t:" + k) }, el("img", { src: `/app/qolip/${k}.jpg`, alt: "" }),
        el("div", { class: "m" }, el("b", {}, NOM(k)), el("span", { class: "tag" }, "Hali tuzilmagan"), " ", el("span", { class: "tag ol" }, "Olindi"),
          el("div", { class: "hint" }, "Tanlasangiz, Claude shu faktga tuzadi."))), "t:" + k),
        g ? K().btn("alt small", "▶ Boshqa faktdagi namunasi", () => namuna(g, g.q.find((q) => q.k === k))) : null);
    });
    sarlavha(i, el("h2", {}, "Qaysi interaktivlarni olamiz?"),
      el("div", { class: "hint" }, "Hamma qoliplaringiz shu yerda. Yoqqanlarini bosing, soni cheklanmagan. Kerak emasini qayta bosing."),
      el("div", { class: "tq-g q" }, ...karta, ...boshqa), el("div", { class: "tq-b" }, tg(K().btn("alt small", "Interaktiv kerak emas", () => tanla("")), "")), past);
    yangila();
    K().setKeys({ Enter: () => test(i), ArrowRight: () => test(i), ArrowLeft: orqa });
  }

  /* ---------- 2: oddiy test ---------- */
  const testKarta = (t, tepa, on, fn) => {
    const n = el("button", { class: "tq-t", onclick: () => press(n, fn()) }, el("div", { class: "hint" }, ...tepa, " ", el("span", { class: "tag ol" }, "Olindi")),
      el("strong", {}, t.s), ...t.v.map((v, k) => el("span", { class: "v" + (k === t.c ? " ok" : "") }, `${H[k]}) ${v}`)));
    press(n, on);
    return n;
  };
  function test(i) {
    const f = D.faktlar[i], w = W(f);
    if (w.x) return qolip(i);
    const soni = () => w.ts.length + (w.oz && w.m.trim() ? 1 : 0);
    const yoz = () => { if (!soni()) w.ok = false; saqla(f.kod); tugma(); };
    const ta = K().autoH(K().taField(w.m, "Testni o'zingiz yozing: savol, A) B) C) D), to'g'risining oxiriga ++. Yoki qanday bo'lishini ayting, Claude tuzadi.", 110));
    ta.style.display = w.oz ? "" : "none";
    ta.addEventListener("input", () => { w.m = ta.value; tugma(); });
    ta.addEventListener("change", yoz);
    const oz = K().btn("alt small", "O'zim ham yozaman", () => { w.oz = !w.oz; press(oz, w.oz); ta.style.display = w.oz ? "" : "none"; yoz(); if (w.oz) ta.focus(); });
    press(oz, w.oz);
    const davom = () => {
      if (w.oz && !w.m.trim()) { ta.focus(); return toast("Testingizni yozing yoki «O'zim ham yozaman»ni qayta bosing"); }
      if (!soni()) return toast("Kamida bitta test tanlang yoki «Bu fakt kerak emas»ni bosing");
      w.ok = true; saqla(f.kod); keyingi(i);
    };
    const [past, b] = pastki(() => qolip(i), "", davom);
    const tugma = () => { b.textContent = soni() ? `${soni()} ta test, ${(D.tanlov.bog.ok ? i + 1 < D.faktlar.length : D.faktlar.some((x, n) => n !== i && !W(x).ok)) ? "keyingi fakt" : "murakkab testlar"}` : "Kamida bitta test tanlang"; };
    tugma();
    sarlavha(i, el("h2", {}, "Oddiy testi qanday bo'lsin?"), el("div", { class: "hint" }, "Yoqqanlarining hammasini bosing, soni cheklanmagan. Kerak emasini qayta bosing."),
      el("div", { class: "tq-g t" }, ...f.t.map((t, k) => testKarta(t, [el("b", { style: "color:var(--t)" }, tur(t.id)[0] + ". "), tur(t.id)[1], k ? null : " ", k ? null : el("span", { class: "tag active" }, "Tavsiyam")], w.ts.includes(t.id), () => {
        const on = !w.ts.includes(t.id);
        w.ts = f.t.map((x) => x.id).filter((x) => (x === t.id ? on : w.ts.includes(x)));
        yoz();
        return on;
      }))), el("div", { class: "tq-b" }, oz), ta, past);
    K().setKeys({ Enter: davom, ArrowRight: davom, ArrowLeft: () => qolip(i) });
  }

  /* ---------- 3: murakkab testlar (bir nechta faktni bog'laydi) ---------- */
  function bogla() {
    if (!D.bog.length) return yakun();
    const B = D.tanlov.bog, oxir = D.faktlar.length - 1;
    const orqa = () => (oxir < 0 ? back() : test(oxir));
    const davom = () => { B.ok = true; saqla("bog"); yakun(); };
    const [past, b] = pastki(orqa, "", davom);
    const yangila = () => { const n = B.v.filter(Boolean).length; b.textContent = n ? `${n} ta murakkab test, davom etish` : "Murakkab testsiz davom etish"; };
    yangila();
    K().S("🧩 " + D.nom, "Murakkab testlar", back, el("div", { class: "tq" }, nav(-1),
      el("h2", {}, "Qaysilarini olamiz?"), el("div", { class: "hint" }, "Har biri bir nechta faktni birga so'raydi, imtihondagidek. Keraklilarini bosing, soni cheklanmagan."),
      el("div", { class: "tq-g t" }, ...D.bog.map((t, k) => testKarta(t, [t.z, t.f.some((x) => D.tanlov[x] && D.tanlov[x].x) ? " Unda siz olib tashlagan fakt ham bor." : ""], B.v[k], () => { B.v[k] = B.v[k] ? 0 : 1; saqla("bog"); yangila(); return B.v[k]; }))),
      past));
    K().setKeys({ Enter: davom, ArrowLeft: orqa });
  }

  /* ---------- 4: hammasi va joylash ---------- */
  function yakun(natija) {
    const F = D.faktlar, qoldi = F.filter((f) => !W(f).ok).length, olingan = F.filter((f) => W(f).ok && !W(f).x);
    const testlar = olingan.reduce((n, f) => n + W(f).ts.length + (W(f).oz ? 1 : 0), 0) + D.tanlov.bog.v.filter(Boolean).length;
    const inter = new Set(olingan.flatMap((f) => W(f).qs.filter((q) => !q.startsWith("t:")))).size;
    const qnom = (f) => W(f).qs.map((q) => (q.startsWith("t:") ? NOM(q.slice(2)) + " (tuziladi)" : NOM(f.q.find((x) => x.kalit === q).k))).join(", ") || "Interaktivsiz";
    const joyla = () => confirmSheet("Academy'ga joylaymizmi?", `${testlar} ta test savollar bazasiga, ${inter} ta interaktiv Karvon testiga qo'shiladi.` + (D.joylangan ? " Tanlovdan chiqargan savollaringiz testlardan olinadi, qolganlariga tegilmaydi." : ""), "Ha, joylash", async () => {
      if (busy) return; busy = true;
      try {
        await (kut.size ? saqla([...kut][0]) : zanjir);
        if (kut.size) throw new Error("Tanlov saqlanmagan, internetni tekshiring.");
        toast("⏳ Joylanmoqda…");
        const r = await K().post("/api/sr/t/joyla", { mavzu: D.id }); D.joylangan = true; K().ok(); yakun(r);
      } catch (e) { toast(e.message); }
      busy = false;
    });
    const ish = qoldi ? K().btn("", `Tanlanmaganiga o'tish (${qoldi} ta)`, () => qolip(F.findIndex((f) => !W(f).ok)))
      : !D.tanlov.bog.ok ? K().btn("", "Murakkab testlarni tanlash", bogla) : K().btn(natija ? "alt" : "", D.joylangan ? "✅ O'zgarishlarni joylash" : "✅ Academy'ga joylash", joyla);
    K().S("🧩 " + D.nom, "Tanlovingiz", back, el("div", { class: "tq" }, nav(-1),
      natija ? good(`Joylandi: «${natija.topic}» mavzusida ${natija.test} ta test va ${natija.inter} ta interaktiv.` +
        (natija.olindi ? ` ${natija.olindi} ta savol olindi.` : "") + (natija.bor_edi ? ` ${natija.bor_edi} tasi bazada bor edi, takrorlanmadi.` : "")) : null,
      natija && natija.qoldi.length ? el("div", { class: "tq-w" }, el("b", {}, "Buni Claude tuzadi:"), ...natija.qoldi.map((x) => el("div", {}, `${raqam(x.kod)}-fakt: ${x.nima}`)),
        el("div", { class: "hint" }, "«Orqaga» qaytib, mavzuni oching va «📤 Natijani botga yuborish»ni bosing, keyin faylni Claude'ga bering.")) : null,
      el("div", { class: "glass" }, el("div", {}, `Olingan faktlar: ${olingan.length} ta, olib tashlangan: ${F.filter((f) => W(f).x).length} ta`), el("div", {}, `Oddiy testlar: ${testlar} ta`), el("div", {}, `Interaktivlar: ${inter} ta`),
        D.paketsiz ? el("div", { class: "hint" }, `Yana ${D.paketsiz} ta tasdiqlangan faktga qolip va test hali tayyorlanmagan.`) : null),
      ish, K().btn("alt", "Murakkab testlarni ko'rish", bogla),
      el("div", { style: "margin-top:14px" }, ...F.map((f, i) => K().row(`${i + 1}. ${f.matn}`, W(f).x ? "🗑 Olib tashlandi" : !W(f).ok ? "Hali tanlanmagan" : `${qnom(f)} · test: ${[...W(f).ts.map((t) => tur(t)[0].toLowerCase()), ...(W(f).oz ? ["o'zingiz yozgan"] : [])].join(", ")}`, () => qolip(i))))));
  }

  /* ---------- interaktivni o'ynab ko'rish: Karvon sahifasi shu oynaning ichida, tekshiruv serverda ---------- */
  async function namuna(f, q) {
    if (busy) return; busy = true;
    const so = (a, o) => K().post("/api/sr/t/namuna", { mavzu: D.id, kod: f.kod, q: q.kalit, a, ...o });
    try {
      const b = await so("start"), h = {}, left = { half: 3, clue: 3, again: 2 };
      const html = await (await fetch("/test")).text();
      const yop = () => { oyna.remove(); document.removeEventListener("keydown", esc, true); };
      const esc = (e) => { if (e.key === "Escape") { e.stopPropagation(); yop(); } };
      let pts = 0;
      window.KV_NAMUNA = {
        map: b.map, img: "/app/x/tarix.jpg", oxiri: "Tanlovga qaytish",
        intro: (a, c, begin) => begin({ sid: "n", mode: "mashq", topic: { id: 0, name: D.nom }, questions: [b.savol], a: {}, h: {}, left, pts: 0, sec: null }),
        async api(yol, x) {
          const a = yol.split("/").pop();
          if (a === "me") return { name: "", active: null, sizes: [1] };
          if (a === "finish") { yop(); return new Promise(() => {}); }
          if (a === "help") { h[x.what] = x.what === "again" ? "on" : (await so(x.what)).v; left[x.what]--; return { h: { ...h }, left: { ...left } }; }
          if (a === "step") return so("step", { step: x.step, v: x.v });
          const r = await so("answer", { v: x.v });
          if (!r.ok && h.again === "on") { h.again = "used"; return { again: true, h: { ...h } }; }
          const pt = r.ok ? Math.max(25, 100 - 25 * Object.keys(h).length) + (x.sure ? 50 : 0) : x.sure ? -50 : 0;
          pts = Math.max(0, pts + pt);
          return { ...r, pt, pts };
        },
      };
      const fr = el("iframe", { title: NOM(q.k) });
      fr.srcdoc = html.replace("<!--DEMO-->", "<script>window.KV_DEMO = parent.KV_NAMUNA;<\/script>");
      const x = K().btn("alt small", "✕ Tanlovga qaytish", yop);
      const oyna = el("div", { class: "tq-o", role: "dialog", "aria-label": NOM(q.k) }, el("div", {}, x, el("b", {}, NOM(q.k))), fr);
      document.addEventListener("keydown", esc, true);
      document.body.append(oyna); x.focus();
    } catch (e) { toast(e.message); }
    busy = false;
  }

  OQ.tanlov = ochish;
})();
