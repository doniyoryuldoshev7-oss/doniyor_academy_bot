/* Veb-ilova: «🛠 Yordamchi» (faqat bosh admin). Har ekranda orqaga tugmasi bor. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.yordamchi) return;
  const { screen, tiles, empty, wait, good } = OQ.u;
  const btn = (cls, label, fn) => el("button", { class: "btn " + cls, onclick: fn }, label);
  const post = (path, data) => api(path, { method: "POST", body: JSON.stringify(data) });
  const app = window.Telegram && Telegram.WebApp;
  const SONLAR = [5, 10, 15, 20, 30];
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
    screen("Fanni tanlang", ch.title, back,
      ...(d.items.length ? d.items.map((s) => row(s.name, `${s.count} ta yangi savol`, () => topics(ch, s, () => subjects(ch, back)))) : [empty("Yangi savol qolmagan.")]));
  }

  async function topics(ch, s, back) {
    wait();
    let d;
    try { d = await api(`/api/yor/topics/${ch.id}/${s.id}`); } catch (e) { toast(e.message); return back(); }
    const here = () => topics(ch, s, back);
    const all = { id: 0, name: "Aralash (butun fan)", count: d.items.reduce((a, t) => a + t.count, 0) };
    screen("Mavzuni tanlang", s.name, back,
      ...(d.items.length ? [all, ...d.items].map((t) => row(t.name, `${t.count} ta yangi savol`, () => count(ch, s, t, here))) : [empty("Yangi savol qolmagan.")]));
  }

  function count(ch, s, t, back) {
    const nums = SONLAR.filter((n) => n < t.count);
    if (t.count <= 30) nums.push(t.count);
    screen("Nechta savol?", t.name, back, ...nums.map((n) => btn("alt", `${n} ta`, () => draft(ch, s, t, n, () => count(ch, s, t, back)))));
  }

  async function draft(ch, s, t, n, back) {
    wait();
    let d;
    try { d = await post("/api/yor/draft", { channel: ch.id, subject: s.id, topic: t.id, count: n }); } catch (e) { toast(e.message); return back(); }
    let busy = false;
    screen("Tekshiring", `${d.subject} · ${d.topic}`, back,
      ...d.texts.map((x, i) => el("div", { class: "card pre" }, `${i + 1}. ${x}`)),
      btn("", `✅ «${d.channel}» ga chiqarish (${d.texts.length} ta)`, async () => {
        if (busy) return;
        busy = true;
        try { await post("/api/yor/send", { key: d.key }); } catch (e) { busy = false; return toast(e.message); }
        screen("Viktorina chiqmoqda", null, () => home(), good("⏳ Savollar kanalga birma-bir chiqmoqda. Tugagach botga xabar keladi."));
      }),
      btn("alt", "🔀 Boshqa savollar", () => draft(ch, s, t, n, back)));
  }

  OQ.yordamchi = home;
})();
