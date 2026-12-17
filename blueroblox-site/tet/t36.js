(function () {
  if (document.documentElement.classList.contains('tt36')) return;
  document.documentElement.classList.add('tt36');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><line x1=\"150\" y1=\"6\" x2=\"150\" y2=\"22\" stroke=\"#fde047\" stroke-width=\"2\"/><path d=\"M110 30 H190 L178 24 H122 Z\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"2\"/><rect x=\"112\" y=\"30\" width=\"76\" height=\"76\" fill=\"#ef4444\" opacity=\"0.85\" stroke=\"#fde047\" stroke-width=\"2.5\"/><line x1=\"131\" y1=\"30\" x2=\"131\" y2=\"106\" stroke=\"#fde047\" stroke-width=\"1.2\" opacity=\"0.7\"/><line x1=\"150\" y1=\"30\" x2=\"150\" y2=\"106\" stroke=\"#fde047\" stroke-width=\"1.2\" opacity=\"0.7\"/><line x1=\"169\" y1=\"30\" x2=\"169\" y2=\"106\" stroke=\"#fde047\" stroke-width=\"1.2\" opacity=\"0.7\"/><g opacity=\"0.95\"><path d=\"M126 96 l6 -16 l6 16 Z\" fill=\"#fde047\"/><circle cx=\"150\" cy=\"70\" r=\"7\" fill=\"#fde047\"/><path d=\"M168 54 q8 6 0 14\" stroke=\"#fde047\" stroke-width=\"3\" fill=\"none\"/></g><path d=\"M118 106 L182 106 L172 118 H128 Z\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"2\"/><path d=\"M132 118 v10 M150 118 v12 M168 118 v10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7c2d12\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"18\" y1=\"4\" x2=\"18\" y2=\"9\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"18\" rx=\"8\" ry=\"9\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M11 18 H25 M13 13 H23 M13 23 H23\" stroke=\"#fde047\" stroke-width=\"1\" opacity=\"0.85\"/><rect x=\"15\" y=\"26\" width=\"6\" height=\"3\" rx=\"1\" fill=\"#fde047\"/><path d=\"M18 29 v4\" stroke=\"#fde047\" stroke-width=\"1.4\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt36-layer');
    layer.appendChild(el('div', 'tt36-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt36-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt36-title-ic', MINI_SVG);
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
      if (card.dataset.tt36) return;
      card.dataset.tt36 = '1';
      card.appendChild(el('div', 'tt36-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
