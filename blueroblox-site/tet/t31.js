(function () {
  if (document.documentElement.classList.contains('tt31')) return;
  document.documentElement.classList.add('tt31');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 50 Q75 32 150 50 T300 50 V150 H0 Z\" fill=\"#f9a8d4\" opacity=\"0.5\"/><path d=\"M0 72 Q75 54 150 72 T300 72 V150 H0 Z\" fill=\"#fde047\" opacity=\"0.5\"/><path d=\"M0 94 Q75 76 150 94 T300 94 V150 H0 Z\" fill=\"#db2777\" opacity=\"0.5\"/><path d=\"M0 116 Q75 98 150 116 T300 116 V150 H0 Z\" fill=\"#f9a8d4\" opacity=\"0.5\"/><ellipse cx=\"121.4\" cy=\"44.0\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(0 121.4 44.0)\"/><ellipse cx=\"113.5\" cy=\"54.8\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(72 113.5 54.8)\"/><ellipse cx=\"100.8\" cy=\"50.7\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(144 100.8 50.7)\"/><ellipse cx=\"100.8\" cy=\"37.3\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(216 100.8 37.3)\"/><ellipse cx=\"113.5\" cy=\"33.2\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(288 113.5 33.2)\"/><circle cx=\"110\" cy=\"44\" r=\"4.0\" fill=\"#fde047\"/><ellipse cx=\"219.5\" cy=\"36.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(0 219.5 36.0)\"/><ellipse cx=\"212.9\" cy=\"45.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(72 212.9 45.0)\"/><ellipse cx=\"202.3\" cy=\"41.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(144 202.3 41.6)\"/><ellipse cx=\"202.3\" cy=\"30.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(216 202.3 30.4)\"/><ellipse cx=\"212.9\" cy=\"27.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(288 212.9 27.0)\"/><circle cx=\"210\" cy=\"36\" r=\"3.3\" fill=\"#fde047\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#be185d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt31-layer');
    layer.appendChild(el('div', 'tt31-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt31-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt31-title-ic', MINI_SVG);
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
      if (card.dataset.tt31) return;
      card.dataset.tt31 = '1';
      card.appendChild(el('div', 'tt31-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
