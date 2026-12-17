(function () {
  if (document.documentElement.classList.contains('tt26')) return;
  document.documentElement.classList.add('tt26');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"150\" cy=\"130\" rx=\"120\" ry=\"14\" fill=\"#fde047\" opacity=\"0.25\"/><g transform=\"translate(96,92) scale(1.0)\"><path d=\"M-28 16 Q0 2 28 16 L20 30 H-20 Z\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.8\"/><ellipse cx=\"0\" cy=\"14\" rx=\"20\" ry=\"5\" fill=\"#fff\" opacity=\"0.35\"/></g><g transform=\"translate(150,74) scale(1.15)\"><path d=\"M-28 16 Q0 2 28 16 L20 30 H-20 Z\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.8\"/><ellipse cx=\"0\" cy=\"14\" rx=\"20\" ry=\"5\" fill=\"#fff\" opacity=\"0.35\"/></g><g transform=\"translate(204,92) scale(1.0)\"><path d=\"M-28 16 Q0 2 28 16 L20 30 H-20 Z\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.8\"/><ellipse cx=\"0\" cy=\"14\" rx=\"20\" ry=\"5\" fill=\"#fff\" opacity=\"0.35\"/></g><g transform=\"translate(128,110) scale(0.9)\"><path d=\"M-28 16 Q0 2 28 16 L20 30 H-20 Z\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.8\"/><ellipse cx=\"0\" cy=\"14\" rx=\"20\" ry=\"5\" fill=\"#fff\" opacity=\"0.35\"/></g><g transform=\"translate(176,110) scale(0.9)\"><path d=\"M-28 16 Q0 2 28 16 L20 30 H-20 Z\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.8\"/><ellipse cx=\"0\" cy=\"14\" rx=\"20\" ry=\"5\" fill=\"#fff\" opacity=\"0.35\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#713f12\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"18\" cy=\"18\" r=\"10\" fill=\"#fde047\" stroke=\"#422006\" stroke-width=\"1.5\"/><rect x=\"14.5\" y=\"14.5\" width=\"7\" height=\"7\" fill=\"#a16207\" stroke=\"#422006\" stroke-width=\"1.2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt26-layer');
    layer.appendChild(el('div', 'tt26-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt26-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt26-title-ic', MINI_SVG);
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
      if (card.dataset.tt26) return;
      card.dataset.tt26 = '1';
      card.appendChild(el('div', 'tt26-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
