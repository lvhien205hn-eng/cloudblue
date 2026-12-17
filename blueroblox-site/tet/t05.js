(function () {
  if (document.documentElement.classList.contains('tt05')) return;
  document.documentElement.classList.add('tt05');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(96,34)\"><path d=\"M20 80 Q0 40 40 30 Q44 10 60 18 Q58 2 74 10 Q86 2 86 18 Q110 20 104 44 Q120 60 96 72 L104 96 L88 96 L84 80 L52 84 L56 100 L40 100 L38 82 Q24 86 20 80 Z\" fill=\"#ea580c\" stroke=\"#7c2d12\" stroke-width=\"2.4\"/><circle cx=\"60\" cy=\"30\" r=\"3\" fill=\"#7c2d12\"/><path d=\"M78 36 l16 -4 l-14 10 Z\" fill=\"#fde68a\"/><path d=\"M96 72 q20 10 30 -6 q-6 22 -30 14\" fill=\"#fde68a\" stroke=\"#7c2d12\" stroke-width=\"1.5\"/></g><rect x=\"8\" y=\"8\" width=\"284\" height=\"134\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"2\" rx=\"6\" opacity=\"0.6\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#9a3412\" stroke=\"#fde68a\" stroke-width=\"1.6\"/><rect x=\"10\" y=\"10\" width=\"16\" height=\"16\" rx=\"2\" fill=\"#ea580c\" stroke=\"#fde68a\" stroke-width=\"1.6\" transform=\"rotate(45 18 18)\"/><circle cx=\"18\" cy=\"18\" r=\"3.2\" fill=\"#fde68a\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt05-layer');
    layer.appendChild(el('div', 'tt05-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt05-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt05-title-ic', MINI_SVG);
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
      if (card.dataset.tt05) return;
      card.dataset.tt05 = '1';
      card.appendChild(el('div', 'tt05-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
