/* Veb-ilova: fan testlari limiti (botdagi «💳 Limit sotib olish» va admin /limit bilan bir xil).
   O'quvchi: OQ.limit.buy(sid, back). Admin: OQ.limit.admin(back), OQ.limit.user(tg, back).
   oquvchi.js (window.OQ.u) dagi umumiy qismlar ishlatiladi. Har ekranda orqaga tugmasi bor. */
(function () {
  "use strict";
  const OQ = window.OQ;
  if (!OQ || !OQ.u || OQ.limit) return;
  const { screen, empty, wait, good, stat } = OQ.u;
  const btn = (cls, label, fn, ic) => el("button", { class: "btn " + cls, onclick: fn }, ic ? icon(ic) : null, label);
  const card = (...k) => el("div", { class: "card" }, ...k);
  const pre = (t) => el("div", { class: "card pre" }, t);

  /* ---------- o'quvchi: limit sotib olish ---------- */
  async function buy(sid, back) {
    back = back || (() => OQ.subjects());
    wait();
    let d;
    try { d = await api(`/api/lim/subject/${sid}`); } catch (e) { toast(e.message); return back(); }
    const nodes = [];
    if (d.until) nodes.push(good(`✅ Limitingiz faol: ${d.until_text} gacha. Yana to'lasangiz, muddat shu sanadan keyin uzayadi.`));
    else nodes.push(card(el("b", {}, "🔒 Bu fan testlaridan foydalanish uchun limit kerak.")));
    if (d.pending) {
      nodes.push(pre("⏳ Chekingiz adminga yuborilgan va tekshirilmoqda. Tasdiqlangach, botga xabar keladi."));
      return screen(d.name, "", back, ...nodes);
    }
    if (!d.card) {
      nodes.push(pre("To'lov hali sozlanmagan. Iltimos, ustoz bilan bog'laning."));
      return screen(d.name, "", back, ...nodes);
    }
    nodes.push(card(stat("Narxi", d.price_text), stat("Muddati", `${d.days} kun`)));
    const copy = () => { try { navigator.clipboard.writeText(d.card.replace(/\s/g, "")); toast("Karta raqami nusxalandi"); } catch (e) {} };
    nodes.push(card(
      el("div", { class: "hint" }, `1) Shu kartaga ${d.price_text} o'tkazing:`),
      el("div", { class: "row", style: "margin:8px 0" }, el("b", { class: "grow", style: "font-size:18px;letter-spacing:1px" }, "💳 " + d.card), btn("alt small", "Nusxa", copy)),
      d.owner ? el("div", { class: "hint" }, "👤 " + d.owner) : null,
      el("div", { class: "hint", style: "margin-top:8px" }, "2) To'lov chekining rasmini (skrinshot) pastdan yuboring."),
      el("div", { class: "hint" }, "3) Admin tasdiqlagach, fan ochiladi va botga xabar keladi.")));
    const inp = el("input", { type: "file", accept: "image/*,application/pdf", style: "display:none" });
    let busy = false;
    inp.addEventListener("change", async () => {
      const f = inp.files && inp.files[0];
      if (!f || busy) return;
      if (f.size > 8 * 1024 * 1024) return toast("Rasm 8 MB dan oshmasin.");
      busy = true; toast("Yuborilmoqda…");
      const fd = new FormData(); fd.append("file", f, f.name || "chek.jpg");
      try {
        const res = await fetch(`/api/lim/pay/${sid}`, { method: "POST", body: fd, headers: { "X-Init-Data": (tg && tg.initData) || "" } });
        let r = null; try { r = await res.json(); } catch (e) {}
        if (!res.ok) throw new Error((r && r.error) || "Xatolik yuz berdi");
        notify("success");
        screen(d.name, "", back, good(`✅ Chekingiz adminga yuborildi. Tasdiqlangach, fan ${r.days} kunga ochiladi va botga xabar keladi.`),
          btn("", "Fanlar", back));
      } catch (e) { toast(e.message); busy = false; }
    });
    nodes.push(inp, btn("", "Chekni yuborish", () => inp.click(), "upload"));
    screen(d.name, "", back, ...nodes);
  }

  /* ---------- admin: sozlamalar va cheklar ---------- */
  let back0 = null;
  async function admin(back) {
    if (typeof back === "function") back0 = back;
    const toAdmin = () => (back0 ? back0() : OQ.admin && OQ.admin());
    wait();
    let d;
    try { d = await api("/api/lim/admin"); } catch (e) { toast(e.message); return toAdmin(); }
    const nodes = [card(
      stat("Holat", d.on ? "🟢 Yoqilgan" : "⚪️ O'chiq (bepul)"),
      stat("Karta", d.card || "kiritilmagan"), d.owner ? stat("Egasi", d.owner) : null,
      stat("Narx", d.price_text), stat("Muddat", `${d.days} kun`))];
    nodes.push(el("div", { class: "hint", style: "margin:6px 0" }, "Har bir fan alohida to'lanadi. Adminlar, savol qo'shuvchilar va ustozlar limitsiz. Ustoz bergan topshiriq mavzusi limitsiz ochiladi."));
    nodes.push(btn(d.on ? "alt" : "", d.on ? "⚪️ O'chirish (hamma fan bepul)" : "🟢 Yoqish", async () => {
      try { await api("/api/lim/settings", { method: "POST", body: JSON.stringify({ on: !d.on }) }); toast(d.on ? "Limit o'chirildi" : "Limit yoqildi"); } catch (e) { toast(e.message); }
      admin();
    }));
    nodes.push(btn("alt", "Sozlamalarni o'zgartirish", () => settingsForm(d), "gear"));
    nodes.push(el("div", { class: "hint", style: "margin:16px 0 6px;font-weight:700" }, `Tekshirilmagan cheklar (${d.pending.length})`));
    if (!d.pending.length) nodes.push(empty("Tekshirilmagan chek yo'q."));
    for (const p of d.pending) nodes.push(pendingCard(p));
    screen("Fan limiti", "To'lovlar va sozlamalar", toAdmin, ...nodes);
  }

  function pendingCard(p) {
    const box = card(
      el("b", {}, `👤 ${p.name}${p.username ? " (@" + p.username + ")" : ""}`),
      el("div", { class: "hint" }, [p.group, p.created].filter(Boolean).join(" · ")),
      el("div", { style: "margin:6px 0" }, `📚 ${p.subject} — ${p.amount}, ${p.days} kun`));
    if (p.has_file && !p.doc) {
      const img = el("img", { class: "q", alt: "chek" });
      blobUrl(`/api/lim/receipt/${p.id}`).then((u) => (img.src = u)).catch(() => img.remove());
      box.append(img);
    } else if (p.doc) box.append(el("div", { class: "hint" }, "📎 Chek fayl (PDF) ko'rinishida: uni botdagi xabardan ko'ring."));
    let busy = false;
    const go = async (ok) => {
      if (busy) return; busy = true;
      try { const r = await api("/api/lim/decide", { method: "POST", body: JSON.stringify({ id: p.id, ok }) }); notify("success"); toast(ok ? `Tasdiqlandi: ${r.until} gacha` : "Rad etildi"); }
      catch (e) { toast(e.message); }
      admin();
    };
    box.append(el("div", { class: "row", style: "gap:6px;margin-top:8px" },
      btn("small grow", "✅ Tasdiqlash", () => go(true)),
      btn("alt small grow", "❌ Rad etish", () => confirmSheet("Chekni rad etasizmi?", `${p.name}ga chek tasdiqlanmagani haqida xabar boradi.`, "Ha, rad etish", () => go(false)))));
    return box;
  }

  function settingsForm(d) {
    const f = (v, ph, mode) => el("input", { class: "ans", type: "text", inputmode: mode || "text", maxlength: "80", placeholder: ph, value: v || "", autocomplete: "off", style: "margin:6px 0" });
    const card_ = f(d.card, "8600 1234 5678 9012", "numeric"), owner = f(d.owner, "Karta egasining ismi");
    const price = f(String(d.price), "10000", "numeric"), days = f(String(d.days), "7", "numeric");
    let busy = false;
    const save = async () => {
      if (busy) return; busy = true;
      const body = { price: price.value, days: days.value };
      if (card_.value.trim()) Object.assign(body, { card: card_.value, owner: owner.value });
      try { await api("/api/lim/settings", { method: "POST", body: JSON.stringify(body) }); toast("Saqlandi"); admin(); }
      catch (e) { toast(e.message); busy = false; }
    };
    screen("Limit sozlamalari", "", () => admin(),
      el("div", { class: "hint" }, "Karta raqami (16 ta raqam):"), card_,
      el("div", { class: "hint" }, "Karta egasi:"), owner,
      el("div", { class: "hint" }, "Narx (so'm):"), price,
      el("div", { class: "hint" }, "Muddat (kun):"), days,
      btn("", "Saqlash", save, "check"));
  }

  /* ---------- admin: bitta o'quvchining limitlari ---------- */
  async function user(tgId, back) {
    back = back || (() => admin());
    wait();
    let d;
    try { d = await api(`/api/lim/user/${tgId}`); } catch (e) { toast(e.message); return back(); }
    const here = () => user(tgId, back);
    const nodes = [];
    if (!d.limits.length) nodes.push(empty("Hali birorta fan uchun limit yo'q."));
    for (const x of d.limits) nodes.push(card(el("div", { class: "row" },
      el("div", { class: "grow" }, el("b", {}, `${x.active ? "✅" : "⌛️"} ${x.subject}`),
        el("div", { class: "hint" }, x.active ? `${x.until} gacha` : `tugagan: ${x.until}`)),
      x.active ? btn("alt small", "Olib tashlash", () => confirmSheet("Limitni olib tashlaysizmi?", `${d.name}: ${x.subject}`, "Ha", async () => {
        try { await api(`/api/lim/user/${tgId}/del`, { method: "POST", body: JSON.stringify({ sid: x.sid }) }); toast("Olib tashlandi"); } catch (e) { toast(e.message); }
        here();
      })) : null)));
    nodes.push(btn("", `Fan ochish (naqd to'lov), ${d.days} kun`, () => give(tgId, d, here), "check"));
    screen("Limitlar", d.name, back, ...nodes);
  }

  function give(tgId, d, back) {
    const nodes = d.subjects.length ? d.subjects.map((s) => el("div", { class: "card tap", onclick: () =>
      confirmSheet("Fanni ochasizmi?", `${d.name}\n📚 ${s.name}\n${d.days} kun (faol limit bo'lsa, ustiga qo'shiladi)`, "Ha, ochish", async () => {
        try { const r = await api(`/api/lim/user/${tgId}/give`, { method: "POST", body: JSON.stringify({ sid: s.id }) }); notify("success"); toast(`Ochildi: ${r.until} gacha`); } catch (e) { toast(e.message); }
        back();
      }) }, el("div", { class: "row" }, el("b", { class: "grow" }, "📚 " + s.name), icon("chev"))))
      : [empty("Fanlar yo'q.")];
    screen("Qaysi fan?", d.name, back, ...nodes);
  }

  OQ.limit = { buy, admin, user };
})();
