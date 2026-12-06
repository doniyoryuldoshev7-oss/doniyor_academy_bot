/* Veb-ilova: admin paneli — Saralash. Yangi yuklangan savollar shu yerda birma-bir ko'riladi:
   🟢🟡🔴 avto-tekshiruv, ✅ tasdiqlash, ✏️ tahrirlash, ⏭ keyinroq, 🗑 o'chirish. Faqat ✅ bosilgani o'quvchilarga chiqadi.
   oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. Har ekranda orqaga tugmasi bor. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.saralash) return;
  const { screen, empty, wait, good } = OQ.u;
  const fail = (e, back) => { toast(e.message); if (back) back(); };
  const btn = (cls, label, fn, ic) => el("button", { class: "btn " + cls, onclick: fn }, ic ? icon(ic) : null, label);
  const row = (title, hint, fn) => el("div", { class: "card tap", onclick: fn },
    el("div", { class: "row" }, el("div", { class: "grow" }, el("b", {}, title), hint ? el("div", { class: "hint" }, hint) : null), icon("chev")));
  const taField = (value, ph, h) => { const t = el("textarea", { class: "imp", placeholder: ph, style: `height:${h || 90}px;font-family:inherit;font-size:15px` }); t.value = value || ""; return t; };
  const inField = (value, ph) => el("input", { class: "ans", type: "text", maxlength: "500", placeholder: ph, value: value || "", autocomplete: "off", style: "margin:6px 0" });
  const DOT = { green: "🟢", yellow: "🟡", red: "🔴" };
  const post = (url, body) => api(url, { method: "POST", body: JSON.stringify(body) });

  /* ---------- bosh ekran: fanlar ---------- */
  async function home(back) {
    back = back || (() => OQ.admin && OQ.admin());
    wait();
    let d;
    try { d = await api("/api/sr/home"); } catch (e) { return fail(e, back); }
    const nodes = [];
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
    if (!d.total) nodes.push(good("Saralashni kutayotgan savol yo'q."));
    for (const s of d.subjects) nodes.push(row(s.name, `${s.pending} ta savol kutmoqda`, () => subject(s, () => home(back))));
    screen("🔎 Saralash", d.total ? `Kutayotgan savollar: ${d.total} ta` : null, back, ...nodes);
  }

  function subject(s, back) {
    const nodes = s.topics.map((t) => row(t.name,
      `${t.new} ta yangi` + (t.later ? ` · ${t.later} ta keyinroqqa qoldirilgan` : ""), () => topic(t.id, back)));
    screen(s.name, "Mavzuni tanlang:", back, ...nodes);
  }

  /* ---------- mavzu: birma-bir ko'rish ---------- */
  let busy = false;
  async function topic(tid, back, d, laterMode) {
    if (!d) {
      wait();
      try { d = await api(`/api/sr/topic/${tid}`); } catch (e) { return fail(e, back); }
    }
    const here = (nd, lm) => topic(tid, back, nd, lm === undefined ? laterMode : lm);
    const fresh = d.questions.filter((q) => q.review === "new");
    const later = d.questions.filter((q) => q.review === "later");
    const cnt = { green: 0, yellow: 0, red: 0 };
    for (const q of fresh) cnt[q.level]++;
    const sub = `${d.subject} · ${d.name}`;
    const act = async (url, body, msg) => {
      if (busy) return; busy = true;
      try {
        const nd = await post(url, body);
        if (msg) toast(typeof msg === "function" ? msg(nd) : msg);
        if (nd.note) toast(nd.note);
        if (typeof notify === "function") notify("success");
        here(nd);
      } catch (e) { toast(e.message); } finally { busy = false; }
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
      return screen("🔎 Saralash", sub, back, ...nodes);
    }

    const q = list[0];
    const nodes = [];
    if (!laterMode) {
      nodes.push(el("div", { class: "hint" }, `Qoldi: ${fresh.length} ta  ·  🟢 ${cnt.green}  🟡 ${cnt.yellow}  🔴 ${cnt.red}` + (later.length ? `  ·  ⏭ ${later.length}` : "")));
      if (cnt.green) nodes.push(btn("alt small", `🟢 larning hammasini tasdiqlash (${cnt.green})`, () => confirmSheet(
        "Shubhasizlarni birdan tasdiqlaysizmi?",
        `${cnt.green} ta savolda avto-tekshiruv hech qanday muammo topmadi. Ular o'quvchilarga chiqadi.\n\nEslatma: avto-tekshiruv faqat tuzilishni ko'radi, faktning to'g'riligini tekshira olmaydi.`,
        "Ha, tasdiqlash", () => act("/api/sr/green", { topic_id: tid }, (nd) => `✅ ${nd.done} ta savol tasdiqlandi`))));
    } else nodes.push(el("div", { class: "hint" }, `Keyinroqqa qoldirilganlar: ${later.length} ta`));

    nodes.push(el("div", { class: "glass" },
      el("b", {}, `${DOT[q.level]} ${q.n}-savol`),
      q.flags.length ? el("div", { class: "hint pre", style: "margin-top:6px" }, q.flags.map((f) => "• " + f).join("\n"))
        : el("div", { class: "hint", style: "margin-top:6px" }, "Avto-tekshiruv muammo topmadi."),
      q.tr ? el("div", { class: "hint", style: "margin-top:6px" }, "🌐 ru/en tarjimasi bor") : null));
    if (q.text) nodes.push(el("div", { class: "card pre" }, q.text));
    if (q.img) nodes.push(OQ.u.qimage(q.id));
    if (q.mode === "open") nodes.push(el("div", { class: "card" }, el("b", {}, "Javob: "), q.answer || "—"));
    else for (const l of "abcd") {
      if (!q[l] && q.img) continue;
      nodes.push(el("div", { class: "opt static" + (q.correct === l.toUpperCase() ? " right" : "") },
        el("em", {}, l.toUpperCase()), el("span", { class: "pre grow" }, q[l] || "—")));
    }
    if (q.img && !q.text && q.mode !== "open") nodes.push(el("div", { class: "hint" }, `To'g'ri javob: ${q.correct || "—"}`));
    if (q.explanation) nodes.push(el("div", { class: "card pre hint" }, "💡 " + q.explanation));
    if (q.source) nodes.push(el("div", { class: "hint", style: "margin:4px 0 8px" }, "📚 " + q.source));

    const canEdit = q.mode === "closed" && !(q.img && !q.text);
    nodes.push(el("div", { class: "row", style: "margin-top:8px" },
      btn("grow", "✅ Tasdiqlash", () => act("/api/sr/act", { id: q.id, action: "ok" }, "✅ Tasdiqlandi")),
      canEdit ? btn("alt grow", "✏️ Tahrirlash", () => editForm(q, tid, back, d, laterMode)) : null));
    nodes.push(el("div", { class: "row" },
      laterMode ? null : btn("alt grow", "⏭ Keyinroq", () => act("/api/sr/act", { id: q.id, action: "later" })),
      btn("alt grow", "🗑 O'chirish", () => confirmSheet("Savolni o'chirasizmi?", "Savol butunlay o'chiriladi (o'quvchilar uni hali ko'rmagan).",
        "Ha, o'chirish", () => act("/api/sr/act", { id: q.id, action: "delete" }, "🗑 O'chirildi")))));
    screen("🔎 Saralash", sub, laterMode ? () => here(d, false) : back, ...nodes);
  }

  function editForm(q, tid, back, d, laterMode) {
    let correct = q.correct;
    const text = taField(q.text, "Savol matni", 100);
    const opt = {};
    for (const l of "abcd") opt[l] = inField(q[l], `${l.toUpperCase()} variant`);
    const expl = taField(q.explanation, "Izoh: nega bu javob to'g'ri", 70);
    const src = inField(q.source, "Manba: sinf, darslik, yil, bet");
    const chips = el("div", { class: "row", style: "margin:8px 0" });
    const paint = () => chips.replaceChildren(...["A", "B", "C", "D"].map((l) =>
      el("button", { class: "btn small grow" + (correct === l ? "" : " alt"), onclick: () => { correct = l; paint(); } }, l)));
    paint();
    const back2 = () => topic(tid, back, d, laterMode);
    const save = async (action) => {
      if (busy) return; busy = true;
      const edit = { text: text.value, correct, explanation: expl.value, source: src.value };
      for (const l of "abcd") edit[l] = opt[l].value;
      try {
        const nd = await post("/api/sr/act", { id: q.id, action, edit });
        toast(action === "ok" ? "✅ Saqlandi va tasdiqlandi" : "Saqlandi");
        if (nd.note) toast(nd.note);
        topic(tid, back, nd, laterMode);
      } catch (e) { toast(e.message); } finally { busy = false; }
    };
    screen("✏️ Tahrirlash", `${q.n}-savol`, back2,
      text, ..."abcd".split("").map((l) => opt[l]),
      el("div", { class: "hint" }, "To'g'ri javob:"), chips, expl, src,
      btn("", "✅ Saqlash va tasdiqlash", () => save("ok"), "check"),
      laterMode ? null : btn("alt", "Saqlash, keyinroq ko'raman", () => save("later")),
      btn("alt", "Bekor qilish", back2));
  }

  OQ.saralash = home;
})();
