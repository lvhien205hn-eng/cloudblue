(function () {
  if (document.documentElement.classList.contains('tt03')) return;
  document.documentElement.classList.add('tt03');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><line x1=\"0\" y1=\"18\" x2=\"300\" y2=\"10\" stroke=\"#fbbf24\" stroke-width=\"2\"/><g transform=\"translate(55,16) scale(1)\"><line x1=\"0\" y1=\"0\" x2=\"0\" y2=\"8\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><ellipse cx=\"0\" cy=\"30\" rx=\"20\" ry=\"26\" fill=\"#ef4444\" stroke=\"#fbbf24\" stroke-width=\"2\"/><path d=\"M-20 30 H20 M-16 16 H16 M-16 44 H16\" stroke=\"#fbbf24\" stroke-width=\"1.3\" opacity=\"0.8\"/><rect x=\"-6\" y=\"54\" width=\"12\" height=\"7\" rx=\"2\" fill=\"#fbbf24\"/><path d=\"M-3 61 v12 M0 61 v14 M3 61 v12\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/></g><g transform=\"translate(120,16) scale(0.8)\"><line x1=\"0\" y1=\"0\" x2=\"0\" y2=\"8\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><ellipse cx=\"0\" cy=\"30\" rx=\"20\" ry=\"26\" fill=\"#fbbf24\" stroke=\"#fbbf24\" stroke-width=\"2\"/><path d=\"M-20 30 H20 M-16 16 H16 M-16 44 H16\" stroke=\"#fbbf24\" stroke-width=\"1.3\" opacity=\"0.8\"/><rect x=\"-6\" y=\"54\" width=\"12\" height=\"7\" rx=\"2\" fill=\"#fbbf24\"/><path d=\"M-3 61 v12 M0 61 v14 M3 61 v12\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/></g><g transform=\"translate(188,16) scale(1.1)\"><line x1=\"0\" y1=\"0\" x2=\"0\" y2=\"8\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><ellipse cx=\"0\" cy=\"30\" rx=\"20\" ry=\"26\" fill=\"#ef4444\" stroke=\"#fbbf24\" stroke-width=\"2\"/><path d=\"M-20 30 H20 M-16 16 H16 M-16 44 H16\" stroke=\"#fbbf24\" stroke-width=\"1.3\" opacity=\"0.8\"/><rect x=\"-6\" y=\"54\" width=\"12\" height=\"7\" rx=\"2\" fill=\"#fbbf24\"/><path d=\"M-3 61 v12 M0 61 v14 M3 61 v12\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/></g><g transform=\"translate(252,16) scale(0.85)\"><line x1=\"0\" y1=\"0\" x2=\"0\" y2=\"8\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><ellipse cx=\"0\" cy=\"30\" rx=\"20\" ry=\"26\" fill=\"#f97316\" stroke=\"#fbbf24\" stroke-width=\"2\"/><path d=\"M-20 30 H20 M-16 16 H16 M-16 44 H16\" stroke=\"#fbbf24\" stroke-width=\"1.3\" opacity=\"0.8\"/><rect x=\"-6\" y=\"54\" width=\"12\" height=\"7\" rx=\"2\" fill=\"#fbbf24\"/><path d=\"M-3 61 v12 M0 61 v14 M3 61 v12\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7c2d12\" stroke=\"#fbbf24\" stroke-width=\"1.6\"/><line x1=\"18\" y1=\"4\" x2=\"18\" y2=\"9\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"18\" rx=\"8\" ry=\"9\" fill=\"#ef4444\" stroke=\"#fbbf24\" stroke-width=\"1.5\"/><path d=\"M11 18 H25 M13 13 H23 M13 23 H23\" stroke=\"#fbbf24\" stroke-width=\"1\" opacity=\"0.85\"/><rect x=\"15\" y=\"26\" width=\"6\" height=\"3\" rx=\"1\" fill=\"#fbbf24\"/><path d=\"M18 29 v4\" stroke=\"#fbbf24\" stroke-width=\"1.4\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt03-layer');
    layer.appendChild(el('div', 'tt03-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt03-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt03-title-ic', MINI_SVG);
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
      if (card.dataset.tt03) return;
      card.dataset.tt03 = '1';
      card.appendChild(el('div', 'tt03-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
