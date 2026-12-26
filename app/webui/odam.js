/* Odam surati: ODAM(kiyim, bosh kiyim, uning rangi, soqol, yoqa) */
window.ODAM = (function () {
  "use strict";
  const HAT = {
    salla: (c) => `<path d="M24 38 Q22 14 50 12 Q78 14 76 38 Q50 26 24 38Z" fill="${c}"/><path d="M27 32 Q50 12 74 24 M26 37 Q52 20 75 33" stroke="#0002" stroke-width="3" fill="none"/>`,
    qalpoq: (c) => `<path d="M28 36 L50 0 L72 36 Q50 28 28 36Z" fill="${c}"/><path d="M26 38 Q50 27 74 38 V31 Q50 21 26 31Z" fill="#fff8"/>`,
    toj: (c) => `<path d="M27 36 L23 10 L37 22 L50 6 L63 22 L77 10 L73 36 Q50 28 27 36Z" fill="${c}"/><circle cx="50" cy="22" r="4" fill="#d7263d"/>`,
    shlyapa: (c) => `<path d="M12 36 Q50 20 88 36 Q50 44 12 36Z" fill="${c}"/><path d="M30 32 Q32 8 50 8 Q68 8 70 32Z" fill="${c}"/><path d="M30 31 Q50 24 70 31 V26 Q50 19 30 26Z" fill="#0004"/>`,
    beret: (c) => `<path d="M22 32 Q20 10 52 10 Q88 10 80 30 Q50 22 22 32Z" fill="${c}"/><path d="M74 14 Q92 -4 88 20" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round"/>`,
    dubulga: (c) => `<path d="M26 40 Q24 10 50 8 Q76 10 74 40 L66 34 H34Z" fill="${c}"/><path d="M50 8 V-6" stroke="#d7263d" stroke-width="7" stroke-linecap="round"/>`,
    yoq: () => `<path d="M28 34 Q30 12 50 12 Q70 12 72 34 Q50 20 28 34Z" fill="#2b1a12"/>`,
  };
  const odam = (robe, hat, hc, beard, collar) => `<svg class="odam" viewBox="0 -8 100 128" aria-hidden="true"><path d="M4 120 Q6 78 50 74 Q94 78 96 120Z" fill="${robe}"/><path d="M50 74 Q94 78 96 120 H62Z" fill="#0002"/><path d="M36 76 L50 104 L64 76Z" fill="${collar || "#fff3dc"}"/><path d="M41 62 h18 v18 q-9 8 -18 0Z" fill="#b9794f"/><ellipse cx="50" cy="46" rx="22" ry="26" fill="#d39a6c"/>` +
    (beard ? `<path d="M29 50 Q30 86 50 88 Q70 86 71 50 Q62 62 50 60 Q38 62 29 50Z" fill="${beard}"/>` : `<path d="M43 61 q7 5 14 0" stroke="#8a4b33" stroke-width="2.5" fill="none" stroke-linecap="round"/>`) +
    `<circle cx="42" cy="45" r="2.8" fill="#2a1710"/><circle cx="58" cy="45" r="2.8" fill="#2a1710"/>${HAT[hat](hc)}</svg>`;

  return odam;
})();
