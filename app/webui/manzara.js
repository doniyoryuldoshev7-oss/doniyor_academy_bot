/* Karvon testi: har shahar uchun chizilgan manzara va shu manzaraga mos sahifa ranglari.
   MANZARA.draw(nom) -> SVG matni; MANZARA.ui[nom] -> CSS o'zgaruvchilari. Rasm fayli kerak emas. */
(function () {
  "use strict";
  const R = (n) => Math.round(n * 10) / 10;
  /* silliq tepaliklar: nuqtalar orasida egri chiziq */
  const hill = (pts, fill, extra) => {
    let d = `M-60 820 L-60 ${pts[0]}`;
    const w = 1320 / (pts.length - 1);
    for (let i = 1; i < pts.length; i++) {
      const x0 = -60 + (i - 1) * w, x1 = -60 + i * w, m = (x0 + x1) / 2;
      d += ` C${R(m)} ${pts[i - 1]} ${R(m)} ${pts[i]} ${R(x1)} ${pts[i]}`;
    }
    return `<path d="${d} L1260 820Z" fill="${fill}" ${extra || ""}/>`;
  };
  const poly = (p, f) => `<path d="M${p}Z" fill="${f}"/>`;
  const box = (x, y, w, h, f, r) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}" rx="${r || 0}"/>`;
  const circ = (x, y, r, f, o) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" opacity="${o || 1}"/>`;
  const cloud = (x, y, s, f, o) => `<g transform="translate(${x} ${y}) scale(${s})" fill="${f}" opacity="${o || .9}"><path d="M0 30 Q-4 8 22 10 Q32-14 60-4 Q84-18 100 8 Q132 6 130 30Z"/></g>`;
  /* gumbaz: asos, soya, yorug' qirra, qubba */
  const dome = (x, y, r, c, sh, li) => `<path d="M${x - r} ${y} C${x - r * 1.18} ${y - r * .75} ${x - r * .55} ${y - r * 1.15} ${x} ${y - r * 1.55} C${x + r * .55} ${y - r * 1.15} ${x + r * 1.18} ${y - r * .75} ${x + r} ${y}Z" fill="${c}"/>` +
    `<path d="M${x + r * .15} ${y} C${x + r * .45} ${y - r * .7} ${x + r * .3} ${y - r * 1.1} ${x} ${y - r * 1.55} C${x + r * .55} ${y - r * 1.15} ${x + r * 1.18} ${y - r * .75} ${x + r} ${y}Z" fill="${sh}"/>` +
    `<path d="M${x - r * .72} ${y - 4} C${x - r * .82} ${y - r * .7} ${x - r * .5} ${y - r} ${x - r * .22} ${y - r * 1.22}" fill="none" stroke="${li}" stroke-width="${R(r * .07)}" stroke-linecap="round"/>` +
    `<path d="M${x} ${y - r * 1.5} v${-r * .32}" stroke="${li}" stroke-width="${R(r * .06)}"/>${circ(x, y - r * 1.84, r * .07, li)}`;
  /* peshtoq: ravoqli darvoza, koshin hoshiya */
  const portal = (x, y, w, h, c, sh, tile, dark) => box(x, y - h, w, h, c) + box(x + w * .8, y - h, w * .2, h, sh) +
    `<rect x="${x + w * .09}" y="${y - h * .93}" width="${w * .82}" height="${h * .93}" fill="none" stroke="${tile}" stroke-width="${R(w * .06)}"/>` +
    `<path d="M${x + w * .24} ${y} V${y - h * .48} Q${x + w * .26} ${y - h * .68} ${x + w * .5} ${y - h * .8} Q${x + w * .74} ${y - h * .68} ${x + w * .76} ${y - h * .48} V${y}Z" fill="${dark}"/>`;
  const minaret = (x, y, w, h, c, sh, tile) => poly(`${x - w / 2} ${y} L${x - w * .34} ${y - h} L${x + w * .34} ${y - h} L${x + w / 2} ${y}`, c) +
    poly(`${x + w * .08} ${y} L${x + w * .06} ${y - h} L${x + w * .34} ${y - h} L${x + w / 2} ${y}`, sh) +
    [.22, .45, .68].map((k) => box(x - w * .43, y - h * k, w * .86, h * .025, tile)).join("") +
    box(x - w * .5, y - h - w * .7, w, w * .75, c, 3) + box(x + w * .1, y - h - w * .7, w * .4, w * .75, sh, 3) +
    [-.32, -.06, .2].map((k) => box(x + w * k, y - h - w * .52, w * .14, w * .42, tile, 3)).join("") +
    `<path d="M${x - w * .45} ${y - h - w * .7} Q${x} ${y - h - w * 1.6} ${x + w * .45} ${y - h - w * .7}Z" fill="${tile}"/>`;
  /* qal'a devori: kungura va burjlar */
  const fort = (x, y, w, h, c, sh, n) => {
    let s = box(x, y - h, w, h, c), k = Math.floor(w / 26);
    for (let i = 0; i < k; i++) s += `<path d="M${x + i * 26 + 3} ${y - h} v-12 q9 -9 18 0 v12Z" fill="${c}"/>`;
    for (let i = 0; i <= n; i++) {
      const tx = x + (w / n) * i;
      s += `<path d="M${tx - 30} ${y} L${tx - 23} ${y - h - 34} H${tx + 23} L${tx + 30} ${y}Z" fill="${c}"/><path d="M${tx + 4} ${y} V${y - h - 34} H${tx + 23} L${tx + 30} ${y}Z" fill="${sh}"/>` +
        [-19, -4, 11].map((q) => `<path d="M${tx + q} ${y - h - 33} v-11 q4 -5 9 0 v11Z" fill="${q > 5 ? sh : c}"/>`).join("");
    }
    return s;
  };
  const yurt = (x, y, s, c, sh, red) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M-70 0 V-44 Q-52 -92 0 -98 Q52 -92 70 -44 V0Z" fill="${c}"/><path d="M18 0 V-96 Q56 -88 70 -44 V0Z" fill="${sh}"/><path d="M-70 -44 H70 v10 H-70Z" fill="${red}"/><path d="M-22 0 V-40 H12 V0Z" fill="${red}"/><path d="M-16 0 V-34 H6 V0Z" fill="#7a2a1a"/><path d="M-14 -97 Q0 -108 14 -97Z" fill="${red}"/></g>`;
  const tree = (x, y, s, a, b, c) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M-7 0 Q-3 -50 -20 -88 L-12 -92 Q0 -66 2 -92 L10 -92 Q8 -50 9 0Z" fill="#6d4034"/>${circ(-30, -108, 34, a)}${circ(22, -116, 38, a)}${circ(-4, -142, 36, a)}${circ(30, -102, 26, b)}${circ(6, -112, 26, b)}${[[-40, -120], [-18, -150], [4, -160], [26, -140], [44, -112], [-14, -112], [-34, -92]].map((p) => circ(p[0], p[1], 6, c)).join("")}</g>`;
  const poplar = (x, y, h, c, sh) => `<path d="M${x} ${y} Q${x - h * .15} ${y - h * .4} ${x} ${y - h} Q${x + h * .15} ${y - h * .4} ${x} ${y}Z" fill="${c}"/><path d="M${x} ${y} V${y - h} Q${x + h * .15} ${y - h * .4} ${x} ${y}Z" fill="${sh}"/>`;
  const peak = (x, y, w, h, c, sh, sn) => poly(`${x - w} ${y} L${x} ${y - h} L${x + w} ${y}`, c) + poly(`${x} ${y - h} L${x + w} ${y} L${x + w * .12} ${y} L${x + w * .18} ${y - h * .45}`, sh) +
    poly(`${x} ${y - h} L${x - w * .3} ${y - h * .7} L${x - w * .16} ${y - h * .74} L${x - w * .06} ${y - h * .62} L${x + w * .07} ${y - h * .72} L${x + w * .17} ${y - h * .66} L${x + w * .3} ${y - h * .7}`, sn);
  const boat = (x, y, s, c, sail, sh) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M-70 -14 Q0 10 74 -20 Q58 20 0 20 Q-50 20 -70 -14Z" fill="${c}"/><path d="M-2 -8 V-128" stroke="${c}" stroke-width="6"/><path d="M4 -126 Q66 -78 56 -24 L4 -20Z" fill="${sail}"/><path d="M34 -98 Q66 -66 56 -24 L36 -22 Q46 -60 34 -98Z" fill="${sh}"/></g>`;
  const stars = () => { let s = "", a = 7; for (let i = 0; i < 70; i++) { a = (a * 73 + 41) % 9973; const x = a % 1200, y = (a * 7) % 430; s += circ(x, y, 1 + (a % 3) * .8, "#fff", .5 + (a % 5) / 10); } return s; };
  const G = (cls, ...x) => `<g class="${cls}">${x.join("")}</g>`;

  const S = {
    tong: ["#f58a5c", "#ffe2b0", () => G("far", circ(640, 430, 92, "#fff3cf"), circ(640, 430, 140, "#fff3cf", .35), cloud(230, 170, 1.3, "#ffd2ad"), cloud(840, 120, 1.6, "#ffc39c"), hill([520, 470, 530, 480, 540, 500], "#e98a63")) +
      G("mid", hill([600, 560, 580, 560, 600, 570], "#cf6845"), fort(380, 590, 440, 96, "#e8a56c", "#bd6d43", 4), portal(555, 592, 90, 150, "#f0b67d", "#c6784a", "#1f8f95", "#6b2c22")) + G("near", hill([650, 620, 660, 630, 670, 640], "#a4482f"), hill([740, 700, 730, 700, 740, 710], "#7f3324"))],
    daryo: ["#6fc6e8", "#e5f8ef", () => G("far", circ(860, 180, 54, "#fff7d1"), cloud(260, 130, 1.5, "#fff"), cloud(690, 210, 1.1, "#fff"), hill([480, 440, 470, 430, 480, 450], "#a8d5c3"), hill([510, 500, 480, 505, 490, 510], "#7fbca6")) +
      G("mid", box(-60, 520, 1320, 300, "#1b86ad"), `<path d="M-60 520 H1260 V545 Q900 560 600 545 T-60 550Z" fill="#54b4d1"/>`, [[300, 585, 120], [720, 575, 150], [520, 612, 170], [880, 625, 110], [160, 635, 140]].map((p) => `<path d="M${p[0]} ${p[1]} h${p[2]}" stroke="#8fd6e6" stroke-width="5" stroke-linecap="round"/>`).join(""), boat(720, 580, 1.25, "#7a3e23", "#fff4dc", "#e5cfa4"), boat(410, 550, .75, "#7a3e23", "#ffb74a", "#e08f22")) +
      G("near", hill([690, 660, 670, 655, 680, 660], "#e3bf78"), [330, 350, 366, 850, 872, 890, 908].map((x, i) => `<path d="M${x} 690 q-6 -50 ${i % 2 ? 10 : -12} -${80 + i * 7}" stroke="#3f7f4c" stroke-width="6" fill="none" stroke-linecap="round"/>`).join(""), hill([745, 720, 735, 715, 740, 725], "#bd8f49"))],
    shom: ["#51205f", "#ff8a5c", () => G("far", circ(520, 440, 110, "#ffd27a"), cloud(700, 190, 1.8, "#8b356e", .8), cloud(180, 250, 1.4, "#a8406f", .8), hill([500, 480, 510, 470, 500, 480], "#a83c64")) +
      G("mid", hill([590, 570, 580, 565, 590, 575], "#742653"), box(500, 440, 220, 140, "#53193f"), box(660, 440, 60, 140, "#3d112f"), dome(610, 440, 88, "#5f1f49", "#431535", "#ffb27a"), [530, 590, 650].map((x) => `<path d="M${x} 580 v-54 q16 -30 32 0 v54Z" fill="#ffb35c"/>`).join(""), minaret(420, 582, 46, 220, "#53193f", "#3d112f", "#ff9d62"), poplar(790, 590, 150, "#4a1739", "#360f2a"), poplar(840, 592, 120, "#4a1739", "#360f2a")) + G("near", hill([660, 640, 650, 630, 660, 650], "#48163a"), hill([745, 715, 730, 710, 735, 720], "#2f0d28"))],
    tog: ["#8f86ee", "#f6e3ff", () => G("far", cloud(180, 150, 1.4, "#fff"), cloud(780, 110, 1.7, "#fff"), peak(250, 600, 260, 300, "#b3a4ec", "#9382d6", "#fff"), peak(900, 600, 300, 340, "#a999e8", "#8b79d0", "#fff"), peak(590, 620, 330, 430, "#8b78d6", "#6b57b8", "#fff")) +
      G("mid", hill([600, 560, 600, 570, 610, 580], "#5d49a6"), [330, 372, 800, 846, 888].map((x, i) => poplar(x, 622, 110 + (i % 3) * 26, "#3f7d6b", "#2d6154")).join(""), box(520, 560, 150, 62, "#f0d7b4"), box(630, 560, 40, 62, "#c9a682"), dome(595, 560, 46, "#ff9f5a", "#dc7a38", "#ffe0b8")) + G("near", hill([670, 640, 660, 635, 670, 650], "#47378a"), hill([745, 715, 735, 712, 740, 720], "#34276b"))],
    buxoro: ["#33b8c4", "#fdf0cd", () => G("far", circ(320, 190, 50, "#fff8d8"), cloud(620, 130, 1.5, "#fff"), cloud(60, 250, 1.1, "#fff"), hill([520, 505, 520, 500, 515, 505], "#eccf95")) +
      G("mid", hill([600, 595, 600, 592, 600, 596], "#dfb673"), box(300, 500, 600, 100, "#e9c07e"), Array.from({ length: 9 }, (_, i) => `<path d="M${316 + i * 65} 600 v-50 q23 -36 46 0 v50Z" fill="#b8824a"/>`).join(""), dome(430, 500, 66, "#0f9aa0", "#0a7379", "#a6f0e8"), dome(800, 500, 66, "#0f9aa0", "#0a7379", "#a6f0e8"), portal(520, 600, 190, 230, "#efcb8d", "#cf9f60", "#0f8f98", "#7a4a28"), minaret(870, 602, 62, 330, "#e3b46f", "#bd8848", "#0f8f98")) +
      G("near", hill([670, 650, 662, 648, 665, 655], "#c98d49"), hill([745, 722, 735, 718, 742, 724], "#a56a31"))],
    tun: ["#0b1440", "#3b4fa8", () => G("far", stars(), circ(820, 170, 58, "#fff1c4"), circ(846, 156, 52, "#152059"), hill([530, 500, 525, 495, 520, 505], "#25337a")) +
      G("mid", hill([600, 592, 600, 590, 602, 595], "#1b2662"), box(340, 480, 520, 122, "#2b3b8c"), dome(600, 440, 104, "#1f9fc6", "#12709a", "#b4f1ff"), box(520, 438, 160, 50, "#33469c"), portal(505, 602, 190, 176, "#4054b4", "#2c3c8b", "#25b7d3", "#ffcf6b"), [370, 430, 740, 800].map((x) => `<path d="M${x} 602 v-54 q17 -28 34 0 v54Z" fill="#ffcf6b"/>`).join(""), minaret(330, 604, 44, 250, "#4054b4", "#2c3c8b", "#25b7d3"), minaret(872, 604, 44, 250, "#4054b4", "#2c3c8b", "#25b7d3")) +
      G("near", hill([670, 655, 665, 650, 668, 655], "#141d50"), [[260, 660], [450, 672], [760, 668], [950, 660]].map((p) => circ(p[0], p[1], 26, "#ffcf6b", .22) + circ(p[0], p[1], 7, "#ffe6a8")).join(""), hill([748, 722, 738, 720, 744, 726], "#0c1338"))],
    bahor: ["#8fdcf2", "#fff0f4", () => G("far", cloud(240, 130, 1.4, "#fff"), cloud(800, 180, 1.2, "#fff"), peak(420, 560, 320, 230, "#a9c8ea", "#8aaeda", "#fff"), peak(860, 560, 340, 270, "#9bbde4", "#7ca1d1", "#fff"), hill([520, 490, 520, 495, 515, 500], "#a7d98c")) +
      G("mid", hill([590, 565, 585, 560, 590, 570], "#74bf5f"), box(520, 520, 170, 70, "#fbe3c4"), box(650, 520, 40, 70, "#dcb98f"), poly("505 522 L605 470 L705 522", "#d95f43"), box(585, 548, 32, 42, "#8a4b2c"), tree(380, 610, 1.15, "#ff9dbd", "#ff7ea9", "#fff"), tree(820, 612, 1.25, "#ffb3cb", "#ff8fb2", "#fff")) +
      G("near", hill([665, 645, 660, 640, 662, 650], "#4c9f4a"), [[300, 680], [390, 700], [560, 676], [700, 694], [860, 680], [930, 700]].map((p) => circ(p[0], p[1], 7, "#e8315b") + circ(p[0], p[1], 2.5, "#3a0d18")).join(""), hill([745, 718, 735, 716, 740, 722], "#2f7a3a"))],
    dasht: ["#ffc93c", "#fff6cf", () => G("far", circ(700, 250, 74, "#fff"), circ(700, 250, 110, "#fff", .35), cloud(200, 170, 1.4, "#fff3c0"), hill([520, 480, 510, 470, 515, 490], "#e7a92f")) +
      G("mid", hill([600, 575, 595, 572, 598, 580], "#cf8620"), yurt(440, 612, 1.2, "#fffaf0", "#e6d5b8", "#c62f3e"), yurt(700, 604, .95, "#fffaf0", "#e6d5b8", "#1572a1"), yurt(860, 614, .8, "#fffaf0", "#e6d5b8", "#c62f3e")) +
      G("near", hill([668, 648, 662, 642, 665, 652], "#a9641a"), [280, 300, 560, 580, 600, 900, 925].map((x, i) => `<path d="M${x} ${690 + i % 3 * 4} q-4 -24 ${i % 2 ? 14 : -14} -${38 + i * 3}" stroke="#f6cf5e" stroke-width="5" fill="none" stroke-linecap="round"/>`).join(""), hill([748, 720, 738, 718, 742, 724], "#7c430f"))],
  };
  /* sahifa ranglari: bg — fon, card — kartochka, ink — matn, mut — kichik matn, pri — asosiy tugma, on — undagi matn, soft — yumshoq fon, line — chiziq */
  const U = (bg, card, ink, mut, pri, on, soft, line, dark) => ({ bg, card, ink, mut, pri, on, soft, line, ok: dark ? "#7be3a2" : "#0b7a3e", okb: dark ? "#163f2c" : "#dbf6e4", no: dark ? "#ff9db0" : "#b8173f", nob: dark ? "#54182b" : "#fde1e7" });
  const ui = {
    tong: U("#ffeedd", "#fffaf5", "#3b1a0c", "#80543f", "#c2410c", "#fff", "#ffdcc0", "#f2b996"),
    daryo: U("#dff4fb", "#f8fdff", "#08303f", "#3f6775", "#0b6a94", "#fff", "#c5e8f5", "#93cde2"),
    shom: U("#341335", "#451b45", "#ffeef0", "#e2b6cb", "#ff9a6e", "#33101f", "#5c2857", "#864177", 1),
    tog: U("#ece6ff", "#fbf9ff", "#241850", "#5e5288", "#5b3fc4", "#fff", "#ddd3ff", "#b9a9f0"),
    buxoro: U("#dcf5f1", "#f9fffd", "#0a3334", "#456a69", "#00756f", "#fff", "#bfeae3", "#8bd0c8"),
    tun: U("#111a4a", "#1b2660", "#eef1ff", "#b3bee8", "#ffcf6b", "#241a00", "#2a3880", "#4659ac", 1),
    bahor: U("#ffe6ee", "#fffafb", "#401124", "#80505f", "#b8285c", "#fff", "#ffd0de", "#f3a3bd"),
    dasht: U("#fff0bf", "#fffdf3", "#3b2500", "#765b28", "#8a5200", "#fff", "#ffe08a", "#e6bd58"),
  };
  /* bitta tuya (oyoqlari alohida guruh: yurganda harakatlanadi); yuk rangi har xil */
  const LOAD = ["#c62f3e", "#1572a1", "#e39a1d", "#6a3fb5", "#17806d"];
  const camel = (x, y, i) => `<g transform="translate(${x} ${y}) scale(1.55)"><g class="cam" style="animation-delay:-${i * .17}s">` +
    `<g class="l1"><path d="M-23 -32 l-4 32 h6 l6 -30Z M17 -32 l3 32 h6 l-1 -32Z" fill="#a9713c"/></g><g class="l2"><path d="M-15 -32 l5 32 h6 l0 -32Z M9 -32 l-5 32 h6 l7 -31Z" fill="#c98d50"/></g>` +
    `<path d="M-30 -34 Q-32 -50 -22 -54 Q-17 -74 -8 -56 Q-3 -51 2 -56 Q10 -74 17 -55 Q24 -50 29 -58 L35 -78 Q37 -87 47 -86 L57 -80 Q58 -73 50 -73 L45 -73 L38 -46 Q34 -33 22 -31 L-22 -29 Q-29 -29 -30 -34Z" fill="#d99b5c"/>` +
    `<path d="M-30 -34 Q-20 -38 0 -37 Q24 -37 38 -46 Q34 -33 22 -31 L-22 -29 Q-29 -29 -30 -34Z" fill="#b57a42"/><path d="M-31 -46 q-7 8 -3 20" stroke="#a9713c" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M39 -86 l2 -7 5 7Z" fill="#b57a42"/>${circ(47, -81, 1.6, "#2a1608")}` +
    `<path d="M-15 -61 Q-3 -50 11 -62 L15 -33 Q-2 -27 -18 -33Z" fill="${LOAD[i % 5]}"/><path d="M-17 -42 Q-2 -36 14 -42" stroke="#ffe3a0" stroke-width="3.4" fill="none"/><path d="M-12 -61 Q-3 -78 8 -62Z" fill="#fff1d6"/></g></g>`;
  /* yetakchi odam */
  const guide = (x, y) => `<g transform="translate(${x} ${y}) scale(1.55)"><g class="cam"><path d="M-7 0 l2 -20 h5 l1 20Z M1 0 l0 -20 h6 l1 20Z" fill="#4a2b1c"/><path d="M-10 -14 L-6 -46 Q0 -51 7 -46 L11 -14Z" fill="#fff4dc"/><path d="M-9 -28 H9 v5 H-9Z" fill="#c62f3e"/>${circ(1, -54, 6.5, "#c98a5e")}<path d="M-8 -57 Q0 -71 9 -57Z" fill="#fff"/><path d="M15 0 L12 -50" stroke="#6b4022" stroke-width="2.5"/></g></g>`;
  window.MANZARA = {
    ui, camel, names: Object.keys(S),
    draw(name, n) {
      const [a, b, f] = S[name] || S.tong;
      let c = "";
      for (let i = 0; i < n; i++) c += camel(590 - i * 128, 742 + (i % 2) * 5, i);
      return `<svg viewBox="0 0 1200 800" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><defs><linearGradient id="sky-${name}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${a}"/><stop offset=".72" stop-color="${b}"/></linearGradient></defs>` +
        `<rect width="1200" height="800" fill="url(#sky-${name})"/>${f()}<g class="kar">${c}${guide(716, 744)}</g></svg>`;
    },
  };
})();
