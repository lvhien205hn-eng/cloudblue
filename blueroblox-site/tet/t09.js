(function () {
  if (document.documentElement.classList.contains('tt09')) return;
  document.documentElement.classList.add('tt09');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(90,30)\"><path d=\"M0 60 Q-10 20 40 16 Q110 10 120 50 Q124 70 108 78 L20 86 Q-4 84 0 60 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"2.5\"/><circle cx=\"44\" cy=\"40\" r=\"13\" fill=\"#fff\" stroke=\"#450a0a\" stroke-width=\"2\"/><circle cx=\"44\" cy=\"40\" r=\"5\" fill=\"#450a0a\"/><circle cx=\"92\" cy=\"40\" r=\"13\" fill=\"#fff\" stroke=\"#450a0a\" stroke-width=\"2\"/><circle cx=\"92\" cy=\"40\" r=\"5\" fill=\"#450a0a\"/><path d=\"M30 70 Q68 88 100 70\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"3\"/><path d=\"M4 20 q14 -16 30 -6 M120 24 q14 -14 26 -2\" fill=\"#fde047\"/></g><path d=\"M30 150 q40 -20 80 0 q40 -20 80 0\" fill=\"none\" stroke=\"#f59e0b\" stroke-width=\"5\" opacity=\"0.6\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M9 21 Q13 10 24 14 Q28 16 29 12 L27 22 Q22 27 12 24 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><circle cx=\"15\" cy=\"18\" r=\"2.2\" fill=\"#ffffff\"/><circle cx=\"15.3\" cy=\"18\" r=\"1\" fill=\"#450a0a\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt09-layer');
    layer.appendChild(el('div', 'tt09-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt09-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt09-title-ic', MINI_SVG);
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
      if (card.dataset.tt09) return;
      card.dataset.tt09 = '1';
      card.appendChild(el('div', 'tt09-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
