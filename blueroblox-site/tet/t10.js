(function () {
  if (document.documentElement.classList.contains('tt10')) return;
  document.documentElement.classList.add('tt10');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"40\" y=\"26\" width=\"52\" height=\"104\" rx=\"5\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"2\"/><text x=\"66\" y=\"66\" font-size=\"34\" text-anchor=\"middle\" fill=\"#fcd34d\" font-family=\"serif\">心</text><text x=\"66\" y=\"110\" font-size=\"34\" text-anchor=\"middle\" fill=\"#fcd34d\" font-family=\"serif\">安</text><ellipse cx=\"190\" cy=\"118\" rx=\"40\" ry=\"12\" fill=\"#1c1917\"/><ellipse cx=\"190\" cy=\"114\" rx=\"34\" ry=\"9\" fill=\"#1f2937\"/><line x1=\"214\" y1=\"58\" x2=\"200\" y2=\"110\" stroke=\"#7c2d12\" stroke-width=\"5\"/><path d=\"M214 56 q10 -4 10 8 q-10 2 -10 -8\" fill=\"#1c1917\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#431407\" stroke=\"#fcd34d\" stroke-width=\"1.6\"/><rect x=\"10\" y=\"10\" width=\"16\" height=\"16\" rx=\"2\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"1.6\" transform=\"rotate(45 18 18)\"/><circle cx=\"18\" cy=\"18\" r=\"3.2\" fill=\"#fcd34d\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt10-layer');
    layer.appendChild(el('div', 'tt10-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt10-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt10-title-ic', MINI_SVG);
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
      if (card.dataset.tt10) return;
      card.dataset.tt10 = '1';
      card.appendChild(el('div', 'tt10-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
