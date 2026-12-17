(function () {
  if (document.documentElement.classList.contains('tt07')) return;
  document.documentElement.classList.add('tt07');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"150\" cy=\"128\" rx=\"120\" ry=\"16\" fill=\"#052e16\" opacity=\"0.3\"/><g transform=\"translate(68,96) scale(1.0)\"><rect x=\"0\" y=\"0\" width=\"56\" height=\"56\" rx=\"7\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"2.4\"/><path d=\"M6 16 H50 M6 40 H50 M16 6 V50 M40 6 V50\" stroke=\"#fbbf24\" stroke-width=\"4\" opacity=\"0.9\"/></g><g transform=\"translate(119,78) scale(1.1)\"><rect x=\"0\" y=\"0\" width=\"56\" height=\"56\" rx=\"7\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"2.4\"/><path d=\"M6 16 H50 M6 40 H50 M16 6 V50 M40 6 V50\" stroke=\"#fbbf24\" stroke-width=\"4\" opacity=\"0.9\"/></g><g transform=\"translate(176,96) scale(1.0)\"><rect x=\"0\" y=\"0\" width=\"56\" height=\"56\" rx=\"7\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"2.4\"/><path d=\"M6 16 H50 M6 40 H50 M16 6 V50 M40 6 V50\" stroke=\"#fbbf24\" stroke-width=\"4\" opacity=\"0.9\"/></g><g transform=\"translate(118,112) scale(1.15)\"><rect x=\"0\" y=\"0\" width=\"56\" height=\"56\" rx=\"7\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"2.4\"/><path d=\"M6 16 H50 M6 40 H50 M16 6 V50 M40 6 V50\" stroke=\"#fbbf24\" stroke-width=\"4\" opacity=\"0.9\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#14532d\" stroke=\"#fbbf24\" stroke-width=\"1.6\"/><rect x=\"8\" y=\"8\" width=\"20\" height=\"20\" rx=\"3\" fill=\"#22c55e\" stroke=\"#052e16\" stroke-width=\"1.4\"/><path d=\"M10 14 H26 M10 22 H26 M14 10 V26 M22 10 V26\" stroke=\"#fbbf24\" stroke-width=\"2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt07-layer');
    layer.appendChild(el('div', 'tt07-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt07-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt07-title-ic', MINI_SVG);
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decTitle).observe(ct, { childList: true });
  }
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt07) return;
      card.dataset.tt07 = '1';
      card.appendChild(el('div', 'tt07-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
