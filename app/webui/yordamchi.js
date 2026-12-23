/* Veb-ilova: «🛠 Yordamchi» (faqat bosh admin). Har ekranda orqaga tugmasi bor. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.yordamchi) return;
  const { screen, tiles, empty, wait, good } = OQ.u;
  const btn = (cls, label, fn) => el("button", { class: "btn " + cls, onclick: fn }, label);
  const post = (path, data) => api(path, { method: "POST", body: JSON.stringify(data) });
  const app = window.Telegram && Telegram.WebApp;
  const SONLAR = [5, 10, 15, 20, 30], MAVZU_SONLAR = [1, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 30], JAMI = 40;
  let savat = new Map();   // tanlangan mavzular: id -> soni (tanlangan tartibda)
  const jami = (except) => [...savat].reduce((a, [id, n]) => a + (id === except ? 0 : n), 0);
  let back0 = null;
  const toAdmin = () => (back0 ? back0() : OQ.admin && OQ.admin());
  const toBot = (d) => (app && app.openTelegramLink ? app.openTelegramLink(`https://t.me/${d.bot}`) : window.open(`https://t.me/${d.bot}`));
  const row = (title, hint, fn) => el("div", { class: "card tap", onclick: fn },
    el("div", { class: "row" }, el("div", { class: "grow" }, el("b", {}, title), hint ? el("div", { class: "hint" }, hint) : null), icon("chev")));

  async function load(back) {
    wait();
    try { return await api("/api/yor/home"); } catch (e) { toast(e.message); back(); return null; }
  }

  async function home(back) {
    if (typeof back === "function") back0 = back;
    screen("Yordamchi", "Bu bo'lim faqat sizga ko'rinadi.", toAdmin, tiles(
      menuTile("play", "b", "Video chiqarish", "YouTube va Instagram", video),
      menuTile("list", "g", "Kanalga viktorina", "Academy savollaridan", quiz),
      menuTile("gear", "o", "Ulanishlar", "Akkauntlar va kanallar", links)));
  }

  async function video() {
    const d = await load(home);
    if (!d) return;
    const on = d.accounts.filter((a) => a.account);
    screen("Video chiqarish", null, () => home(),
      on.length ? good("Ulangan: " + on.map((a) => `${a.name} (${a.account})`).join(", ")) : empty("Avval YouTube yoki Instagram'ni ulang."),
      on.length ? el("div", { class: "hint", style: "margin:10px 0" }, "Videoni botga yuborasiz: /yordamchi → «🎬 Video chiqarish».") : null,
      on.length ? btn("", "Botni ochish", () => { toBot(d); if (app && app.close) app.close(); }) : btn("", "Ulanishlar", links));
  }

  async function links() {
    const d = await load(home);
    if (!d) return;
    const nodes = d.accounts.map((a) => el("div", { class: "card" }, el("b", {}, a.name),
      el("div", { class: "hint" }, a.account ? `✅ ${a.account}` : a.ready ? "Ulanmagan" : "Hali sozlanmagan"),
      a.account ? btn("alt small", "Uzish", () => confirmSheet(`${a.name} uzilsinmi?`, "Keyin yana ulash mumkin.", "Ha, uzilsin", () => off({ platform: a.id })))
        : a.ready ? btn("small", "Ulash", async () => {
          try { const r = await post("/api/yor/login", { platform: a.id }); if (app && app.openLink) app.openLink(r.url); else window.open(r.url); }
          catch (e) { toast(e.message); }
        }) : null));
    for (const c of d.channels) nodes.push(el("div", { class: "card" }, el("b", {}, "📢 " + c.title),
      btn("alt small", "Olib tashlash", () => confirmSheet("Kanal olib tashlansinmi?", c.title, "Ha", () => off({ channel: c.id })))));
    nodes.push(el("div", { class: "hint", style: "margin:10px 0" }, "Kanal qo'shish: botda /yordamchi → «🔗 Ulanishlar» → «➕ Kanal qo'shish»."),
      btn("alt", "Yangilash", links));
    screen("Ulanishlar", null, () => home(), ...nodes);
  }

  async function off(data) {
    try { await post("/api/yor/off", data); } catch (e) { toast(e.message); }
    links();
  }

  async function quiz() {
    savat = new Map();
    const d = await load(home);
    if (!d) return;
    if (d.channels.length === 1) return subjects(d.channels[0], () => home());
    screen("Kanalga viktorina", d.channels.length ? "Qaysi kanalga?" : null, () => home(),
      ...(d.channels.length ? d.channels.map((c) => row(c.title, "", () => subjects(c, quiz))) : [empty("Avval kanal qo'shing."), btn("", "Ulanishlar", links)]));
  }

  async function subjects(ch, back) {
    wait();
    let d;
    try { d = await api(`/api/yor/subjects/${ch.id}`); } catch (e) { toast(e.message); return home(); }
    screen("Fanni tanlang", ch.title, back, davom(ch, () => subjects(ch, back)),
      ...(d.items.length ? d.items.map((s) => row(s.name, `${s.count} ta yangi savol`, () => topics(ch, s, () => subjects(ch, back)))) : [empty("Yangi savol qolmagan.")]));
  }

  async function topics(ch, s, back) {
    wait();
    let d;
    try { d = await api(`/api/yor/topics/${ch.id}/${s.id}`); } catch (e) { toast(e.message); return back(); }
    const here = () => topics(ch, s, back);
    const all = { id: 0, name: "Aralash (butun fan)", count: d.items.reduce((a, t) => a + t.count, 0) };
    const items = savat.size ? d.items : [all, ...d.items];
    screen("Mavzuni tanlang", `${s.name}. Bir nechta mavzu tanlasa ham bo'ladi.`, back, davom(ch, here),
      savat.size ? btn("alt small", "🗑 Tanlovni tozalash", () => { savat = new Map(); here(); }) : null,
      ...(d.items.length ? items.map((t) => row(savat.has(t.id) ? `✅ ${savat.get(t.id)} ta · ${t.name}` : t.name, `${t.count} ta yangi savol`, () => count(ch, s, t, here)))
        : [empty("Yangi savol qolmagan.")]));
  }

  const davom = (ch, back) => (savat.size
    ? btn("", `▶️ Davom etish · ${savat.size} mavzu, ${jami()} savol`, () => draft({ channel: ch.id, picks: [...savat].map(([topic, count]) => ({ topic, count })) }, back)) : null);

  function count(ch, s, t, back) {
    const list = t.id ? MAVZU_SONLAR : SONLAR;
    const joy = Math.min(t.count, t.id ? JAMI - jami(t.id) : 30, list[list.length - 1]);
    const nums = joy > 0 ? [...list.filter((n) => n < joy), joy] : [];
    const pick = (n) => {
      if (!t.id) return draft({ channel: ch.id, subject: s.id, count: n }, () => count(ch, s, t, back));
      if (n) savat.set(t.id, n); else savat.delete(t.id);
      back();
    };
    screen("Nechta savol?", t.name, back,
      nums.length ? el("div", { style: "display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px" }, ...nums.map((n) => el("button", { class: "btn alt", style: "margin:0", onclick: () => pick(n) }, `${n} ta`)))
        : empty(`Bitta viktorinada ko'pi bilan ${JAMI} ta savol bo'ladi.`),
      savat.has(t.id) ? btn("alt", "❌ Bu mavzuni olib tashlash", () => pick(0)) : null);
  }

  async function draft(req, back) {
    wait();
    let d;
    try { d = await post("/api/yor/draft", req); } catch (e) { toast(e.message); return back(); }
    let busy = false, i = 0;
    screen("Tekshiring", `${d.count} ta savol`, back,
      ...d.groups.flatMap((g) => [el("div", { class: "hint", style: "margin:12px 0 6px" }, `${g.subject} · ${g.topic} · ${g.texts.length} ta`),
        ...g.texts.map((x) => el("div", { class: "card pre" }, `${++i}. ${x}`))]),
      btn("", `✅ «${d.channel}» ga chiqarish (${d.count} ta)`, async () => {
        if (busy) return;
        busy = true;
        try { await post("/api/yor/send", { key: d.key }); } catch (e) { busy = false; return toast(e.message); }
        savat = new Map();
        screen("Viktorina chiqmoqda", null, () => home(), good("⏳ Savollar kanalga birma-bir chiqmoqda. Tugagach botga xabar keladi."));
      }),
      btn("alt", "🔀 Boshqa savollar", () => draft(req, back)));
  }

  OQ.yordamchi = home;
})();
