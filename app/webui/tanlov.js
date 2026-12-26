/* Veb-ilova: 📖 Faktlar → 🧩 Interaktiv va testlar. Har faktga interaktiv va testlar tanlab qo'yilgan holda bitta ro'yxatda chiqadi: egasi keraksiziga ❌ bosadi
   va «Hammasini joylash» bilan tugatadi (testlar savollar bazasiga, interaktivlar Karvon testiga). «Boshqasini tanlash»: shu faktning hamma qolip va testlari.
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
    .tq-n .x0 { background:#ff6b7833; border-color:var(--r); text-decoration:line-through; } .tq-n .cur { box-shadow:0 0 0 3px var(--b); }
    .tq-o { position:fixed; inset:0; z-index:60; background:var(--bg); display:flex; flex-direction:column; padding-top:env(safe-area-inset-top); }
    .tq-o div { display:flex; gap:10px; align-items:center; padding:8px 12px; } .tq-o .btn { margin:0; } .tq-o iframe { flex:1; border:0; width:100%; background:#fff; }
    .tq-r { border:1.5px solid var(--line2); border-radius:18px; background:var(--s1); padding:14px; margin-top:14px; scroll-margin-top:12px; }
    .tq-rf { display:flex; flex-wrap:wrap; gap:10px; justify-content:space-between; align-items:flex-start; } .tq-rf > b, .tq-rf > span { flex:1 1 300px; font-size:18px; line-height:1.4; }
    .tq-ix { display:flex; gap:8px; flex-wrap:wrap; } .tq-ix .btn, .tq-rf .btn { margin:0; white-space:nowrap; width:auto; min-height:44px; }
    .tq-i { border-top:1px solid var(--line2); margin-top:12px; padding-top:12px; display:grid; grid-template-columns:1fr auto; gap:10px; align-items:start; }
    .tq-i.yoq .tq-ii { opacity:.4; text-decoration:line-through; } .tq-i strong { display:block; white-space:pre-line; line-height:1.4; }
    .tq-iq { display:flex; gap:12px; align-items:flex-start; } .tq-iq img { width:64px; aspect-ratio:16/10; object-fit:cover; border-radius:10px; flex:none; } .tq-i .tq-ix { flex-direction:column-reverse; align-items:stretch; }
    .tq-iv { display:flex; flex-wrap:wrap; gap:2px 18px; margin-top:6px; } .tq-iv .ok { color:var(--g); font-weight:700; } .tq-r summary { cursor:pointer; padding:6px 0; }
    @media (min-width:900px) {
      .tq-iq img { width:96px; } .tq-iz { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:0 24px; }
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
    royxat();
  }

  const press = (n, on) => n.setAttribute("aria-pressed", on ? "true" : "false");
  const raqam = (kod) => D.faktlar.findIndex((f) => f.kod === kod) + 1;
  function nav(cur) {
    return el("div", { class: "tq-n" }, D.faktlar.map((f, k) => el("button", { class: (W(f).x ? "x0" : "") + (k === cur ? " cur" : ""), title: f.matn, onclick: () => qolip(k) }, String(k + 1))));
  }
  const pastki = (orqa, matn, fn) => { const b = K().btn("", matn, fn); return [el("div", { class: "tq-p" }, K().btn("alt", "◀", orqa), b), b]; };
  function sarlavha(i, ...ichi) {
    const f = D.faktlar[i];
    K().S("🧩 " + D.nom, `${D.kitob_nom} · ${i + 1} / ${D.faktlar.length}-fakt`, royxat,
      el("div", { class: "tq" }, nav(i), el("div", { class: "tq-f" }, f.matn), el("div", { class: "tq-b", style: "align-items:center;margin-top:0" },
        el("span", { class: "tag" }, `${i + 1}-fakt`), el("span", { class: "tag" }, `${f.bet}-bet`),
        K().btn("alt small", W(f).x ? "Faktni qaytarish" : "Bu fakt kerak emas", () => {
          const w = W(f); w.x = !w.x; saqla(f.kod); joy = f.kod; return w.x ? royxat() : qolip(i);
        })),
      f.z ? el("div", { class: "tq-w" }, "💬 " + f.z) : null,
      f.ozgargan ? el("div", { class: "tq-w" }, "Siz bu fakt matnini tuzatgansiz, testlar esa eski matnga tuzilgan. Testni diqqat bilan o'qing.") : null, ...ichi));
  }

  /* ---------- 1: interaktiv qolip ---------- */
  function qolip(i) {
    const f = D.faktlar[i], w = W(f);
    const orqa = () => { joy = f.kod; royxat(); };
    if (w.x) return sarlavha(i, good("Bu fakt olib tashlangan. Unga interaktiv ham, test ham tuzilmaydi."), pastki(orqa, "Ro'yxatga qaytish", orqa)[0]);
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
    const yoz = () => { saqla(f.kod); tugma(); };
    const ta = K().autoH(K().taField(w.m, "Testni o'zingiz yozing: savol, A) B) C) D), to'g'risining oxiriga ++. Yoki qanday bo'lishini ayting, Claude tuzadi.", 110));
    ta.style.display = w.oz ? "" : "none";
    ta.addEventListener("input", () => { w.m = ta.value; tugma(); });
    ta.addEventListener("change", yoz);
    const oz = K().btn("alt small", "O'zim ham yozaman", () => { w.oz = !w.oz; press(oz, w.oz); ta.style.display = w.oz ? "" : "none"; yoz(); if (w.oz) ta.focus(); });
    press(oz, w.oz);
    const davom = () => {
      if (w.oz && !w.m.trim()) { ta.focus(); return toast("Testingizni yozing yoki «O'zim ham yozaman»ni qayta bosing"); }
      joy = f.kod; royxat();
    };
    const [past, b] = pastki(() => qolip(i), "", davom);
    const tugma = () => { b.textContent = `${soni()} ta test, ro'yxatga qaytish`; };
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

  /* ---------- hamma murakkab testlar (bir nechta faktni bog'laydi) ---------- */
  function bogla() {
    const B = D.tanlov.bog;
    const [past, b] = pastki(royxat, "", royxat);
    const yangila = () => { b.textContent = `${B.v.filter(Boolean).length} ta murakkab test, ro'yxatga qaytish`; };
    yangila();
    K().S("🧩 " + D.nom, "Murakkab testlar", royxat, el("div", { class: "tq" },
      el("h2", {}, "Qaysilarini olamiz?"), el("div", { class: "hint" }, "Har biri bir nechta faktni birga so'raydi, imtihondagidek. Keraklilarini bosing, soni cheklanmagan."),
      el("div", { class: "tq-g t" }, ...D.bog.map((t, k) => testKarta(t, [t.z, ...ogoh(t.f)], B.v[k], () => { B.v[k] = B.v[k] ? 0 : 1; saqla("bog"); yangila(); return B.v[k]; }))),
      past));
    K().setKeys({ Enter: royxat, ArrowLeft: royxat });
  }

  /* ---------- asosiy sahifa: tanlab qo'yilganlarning hammasi bitta ro'yxatda, keraksizi ❌ bilan olinadi ---------- */
  let joy = null;     /* ro'yxatda qaysi mavzuning qayerida turilgani: ichki sahifadan qaytganda o'sha joy ochiladi */
  const ogoh = (f) => (f.some((x) => D.tanlov[x] && D.tanlov[x].x) ? [" Unda siz olib tashlagan fakt ham bor."] : []);
  function royxat(natija) {
    natija = natija && natija.topic ? natija : null;
    const F = D.faktlar, B = D.tanlov.bog;
    const bekor = F.filter((f) => W(f).x);
    /* bitta interaktiv bir nechta faktniki bo'lsa, birinchisining ostida bir marta chiqadi */
    const egasi = {};
    F.forEach((f) => { if (!W(f).x) W(f).qs.forEach((k) => { if (!k.startsWith("t:") && !egasi[k]) egasi[k] = f.kod; }); });
    const sana = () => {
      const o = F.filter((f) => !W(f).x);
      const t = o.reduce((n, f) => n + W(f).ts.length + (W(f).oz && W(f).m.trim() ? 1 : 0), 0) + B.v.filter(Boolean).length;
      const q = new Set(o.flatMap((f) => W(f).qs.filter((k) => { const y = f.q.find((z) => z.kalit === k); return y && !ogoh(y.birga).length; }))).size;
      return [t, q];
    };
    const yangila = () => { const [t, q] = sana(); b.textContent = `✅ Hammasini joylash: ${t} ta test, ${q} ta interaktiv`; };
    /* ichi, ❌ tugmasi va bosilganda qaytarish; olib tashlangani joyida qoladi, xira ko'rinadi */
    const band = (nima, ichi, qosh, fn) => {
      const x = K().btn("alt small", "", () => { const y = n.classList.toggle("yoq"); fn(!y); holat(); yangila(); });
      const holat = () => { const y = n.classList.contains("yoq"); x.textContent = y ? "↩️ Qaytarish" : "❌"; x.setAttribute("aria-label", nima + (y ? "ni qaytarish" : "ni olib tashlash")); };
      const n = el("div", { class: "tq-i" }, el("div", { class: "tq-ii" }, ...ichi), el("div", { class: "tq-ix" }, ...qosh, x));
      holat();
      return n;
    };
    const testlar = (t, tepa) => [el("div", { class: "hint" }, ...tepa), el("strong", {}, t.s), el("div", { class: "tq-iv" }, ...t.v.map((v, k) => el("span", { class: "v" + (k === t.c ? " ok" : "") }, `${H[k]}) ${v}`)))];
    const almash = (f, joyi, kalit, tartib) => (bor) => { const w = W(f), s = new Set(w[joyi]); bor ? s.add(kalit) : s.delete(kalit); w[joyi] = tartib.filter((k) => s.has(k)); saqla(f.kod); };
    const fakt = (f, i) => {
      const w = W(f), qt = [...f.q.map((q) => q.kalit), ...Object.keys(D.qolip).map((k) => "t:" + k)];
      const inter = w.qs.filter((k) => k.startsWith("t:") || egasi[k] === f.kod).map((k) => {
        const q = f.q.find((x) => x.kalit === k), tur = q ? q.k : k.slice(2), birga = q ? q.birga.filter((x) => x !== f.kod && D.tanlov[x]) : [];
        return band(NOM(tur), [el("div", { class: "tq-iq" }, el("img", { src: `/app/qolip/${tur}.jpg`, alt: "" }), el("div", {}, el("div", { class: "hint" }, NOM(tur) + "."),
          el("strong", {}, q ? q.t : "Hali tuzilmagan, Claude tuzadi."),
          birga.length ? el("div", { class: "hint" }, `${birga.map(raqam).join(", ")}-fakt bilan birga.`, ...ogoh(q.birga)) : null))],
        q ? [K().btn("alt small", "▶ O'ynash", () => namuna(f, q))] : [],
        (bor) => (q && birga.length ? [f, ...F.filter((x) => birga.includes(x.kod) && !W(x).x)] : [f]).forEach((x) => { if (x === f || x.q.some((y) => y.kalit === k)) almash(x, "qs", k, x === f ? qt : [...x.q.map((y) => y.kalit), ...W(x).qs.filter((y) => y.startsWith("t:"))])(bor); }));
      });
      const test = w.ts.map((id) => { const t = f.t.find((x) => x.id === id); return band("Test", testlar(t, [tur(id)[0] + "."]), [], almash(f, "ts", id, f.t.map((x) => x.id))); });
      const oz = w.oz && w.m.trim() ? [band("O'z testingiz", [el("div", { class: "hint" }, "O'zingiz yozgan test."), el("strong", {}, w.m)], [], (bor) => { w.oz = bor; saqla(f.kod); })] : [];
      const ichki = el("div", { class: "tq-iz" }, el("div", {}, ...inter), el("div", {}, ...test, ...oz));
      return el("section", { class: "tq-r", id: "fakt" + f.kod }, el("div", { class: "tq-rf" }, el("b", {}, `${i + 1}. ${f.matn}`), el("div", { class: "tq-ix" },
        K().btn("alt small", "✏️ Boshqasini tanlash", () => { joy = f.kod; qolip(i); }),
        K().btn("alt small", "❌ Butun fakt", () => { w.x = true; saqla(f.kod); joy = f.kod; royxat(); }))),
      f.ozgargan ? el("div", { class: "tq-w" }, "Siz bu fakt matnini tuzatgansiz, testlar esa eski matnga tuzilgan. Testni diqqat bilan o'qing.") : null, ichki);
    };
    const joyla = () => confirmSheet("Academy'ga joylaymizmi?", `${sana()[0]} ta test savollar bazasiga, ${sana()[1]} ta interaktiv Karvon testiga qo'shiladi.` + (D.joylangan ? " Olib tashlagan savollaringiz testlardan olinadi, qolganlariga tegilmaydi." : ""), "Ha, joylash", async () => {
      if (busy) return; busy = true;
      try {
        await (kut.size ? saqla([...kut][0]) : zanjir);
        if (kut.size) throw new Error("Tanlov saqlanmagan, internetni tekshiring.");
        toast("⏳ Joylanmoqda…");
        const r = await K().post("/api/sr/t/joyla", { mavzu: D.id }); D.joylangan = true; joy = null; K().ok(); royxat(r);
      } catch (e) { toast(e.message); }
      busy = false;
    });
    const [past, b] = pastki(back, "", joyla);
    yangila();
    K().S("🧩 " + D.nom, `${D.kitob_nom} · ${F.length - bekor.length} ta fakt`, back, el("div", { class: "tq" },
      natija ? good(`Joylandi: «${natija.topic}» mavzusida ${natija.test} ta test va ${natija.inter} ta interaktiv.` +
        (natija.olindi ? ` ${natija.olindi} ta savol olindi.` : "") + (natija.bor_edi ? ` ${natija.bor_edi} tasi bazada bor edi, takrorlanmadi.` : "")) : null,
      natija && natija.qoldi.length ? el("div", { class: "tq-w" }, el("b", {}, "Buni Claude tuzadi:"), ...natija.qoldi.map((x) => el("div", {}, `${raqam(x.kod)}-fakt: ${x.nima}`)),
        el("div", { class: "hint" }, "«Orqaga» qaytib, mavzuni oching va «📤 Natijani botga yuborish»ni bosing, keyin faylni Claude'ga bering.")) : null,
      el("div", { class: "hint" }, "Hammasi tanlab qo'yilgan. Ko'zdan kechiring, yoqmaganiga ❌ bosing, keyin pastdagi tugma bilan joylang."),
      D.paketsiz ? el("div", { class: "tq-w" }, `Yana ${D.paketsiz} ta tasdiqlangan faktga interaktiv va test hali tayyorlanmagan.`) : null,
      ...F.map((f, i) => (W(f).x ? null : fakt(f, i))),
      D.bog.length ? el("section", { class: "tq-r", id: "faktbog" }, el("div", { class: "tq-rf" }, el("b", {}, "Murakkab testlar"), el("div", { class: "tq-ix" }, K().btn("alt small", `✏️ Hammasini ko'rish (${D.bog.length} ta)`, () => { joy = "bog"; bogla(); }))),
        el("div", { class: "tq-iz" }, ...D.bog.map((t, k) => (B.v[k] ? band("Murakkab test", testlar(t, [t.z, ...ogoh(t.f)]), [], (bor) => { B.v[k] = bor ? 1 : 0; saqla("bog"); }) : null)))) : null,
      bekor.length ? el("details", { class: "tq-r" }, el("summary", {}, `Olib tashlangan faktlar: ${bekor.length} ta`),
        ...bekor.map((f) => el("div", { class: "tq-rf" }, el("span", {}, `${raqam(f.kod)}. ${f.matn}`), K().btn("alt small", "↩️ Qaytarish", () => { W(f).x = false; saqla(f.kod); joy = f.kod; royxat(); })))) : null,
      past));
    K().setKeys({});
    if (joy) { const g = F.slice(Math.max(0, raqam(joy) - 1)).find((f) => !W(f).x), n = document.getElementById("fakt" + (joy !== "bog" && g ? g.kod : "bog")); if (n) n.scrollIntoView({ block: "start" }); joy = null; }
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
