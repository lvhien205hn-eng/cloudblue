(function () {
  if (document.documentElement.classList.contains('tt01')) return;
  document.documentElement.classList.add('tt01');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M30 150 Q70 90 130 70 Q210 48 290 40\" stroke=\"#78350f\" stroke-width=\"6\" fill=\"none\" stroke-linecap=\"round\"/><ellipse cx=\"143.3\" cy=\"70.0\" rx=\"8.7\" ry=\"6.4\" fill=\"#f59e0b\" transform=\"rotate(0 143.3 70.0)\"/><ellipse cx=\"134.1\" cy=\"82.6\" rx=\"8.7\" ry=\"6.4\" fill=\"#f59e0b\" transform=\"rotate(72 134.1 82.6)\"/><ellipse cx=\"119.2\" cy=\"77.8\" rx=\"8.7\" ry=\"6.4\" fill=\"#f59e0b\" transform=\"rotate(144 119.2 77.8)\"/><ellipse cx=\"119.2\" cy=\"62.2\" rx=\"8.7\" ry=\"6.4\" fill=\"#f59e0b\" transform=\"rotate(216 119.2 62.2)\"/><ellipse cx=\"134.1\" cy=\"57.4\" rx=\"8.7\" ry=\"6.4\" fill=\"#f59e0b\" transform=\"rotate(288 134.1 57.4)\"/><circle cx=\"130\" cy=\"70\" r=\"4.6\" fill=\"#fde047\"/><ellipse cx=\"201.4\" cy=\"56.0\" rx=\"7.4\" ry=\"5.5\" fill=\"#f59e0b\" transform=\"rotate(0 201.4 56.0)\"/><ellipse cx=\"193.5\" cy=\"66.8\" rx=\"7.4\" ry=\"5.5\" fill=\"#f59e0b\" transform=\"rotate(72 193.5 66.8)\"/><ellipse cx=\"180.8\" cy=\"62.7\" rx=\"7.4\" ry=\"5.5\" fill=\"#f59e0b\" transform=\"rotate(144 180.8 62.7)\"/><ellipse cx=\"180.8\" cy=\"49.3\" rx=\"7.4\" ry=\"5.5\" fill=\"#f59e0b\" transform=\"rotate(216 180.8 49.3)\"/><ellipse cx=\"193.5\" cy=\"45.2\" rx=\"7.4\" ry=\"5.5\" fill=\"#f59e0b\" transform=\"rotate(288 193.5 45.2)\"/><circle cx=\"190\" cy=\"56\" r=\"4.0\" fill=\"#fde047\"/><ellipse cx=\"264.2\" cy=\"46.0\" rx=\"9.3\" ry=\"6.9\" fill=\"#f59e0b\" transform=\"rotate(0 264.2 46.0)\"/><ellipse cx=\"254.4\" cy=\"59.6\" rx=\"9.3\" ry=\"6.9\" fill=\"#f59e0b\" transform=\"rotate(72 254.4 59.6)\"/><ellipse cx=\"238.5\" cy=\"54.4\" rx=\"9.3\" ry=\"6.9\" fill=\"#f59e0b\" transform=\"rotate(144 238.5 54.4)\"/><ellipse cx=\"238.5\" cy=\"37.6\" rx=\"9.3\" ry=\"6.9\" fill=\"#f59e0b\" transform=\"rotate(216 238.5 37.6)\"/><ellipse cx=\"254.4\" cy=\"32.4\" rx=\"9.3\" ry=\"6.9\" fill=\"#f59e0b\" transform=\"rotate(288 254.4 32.4)\"/><circle cx=\"250\" cy=\"46\" r=\"5.0\" fill=\"#fde047\"/><ellipse cx=\"105.5\" cy=\"92.0\" rx=\"6.8\" ry=\"5.1\" fill=\"#f59e0b\" transform=\"rotate(0 105.5 92.0)\"/><ellipse cx=\"98.2\" cy=\"101.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#f59e0b\" transform=\"rotate(72 98.2 101.9)\"/><ellipse cx=\"86.5\" cy=\"98.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#f59e0b\" transform=\"rotate(144 86.5 98.1)\"/><ellipse cx=\"86.5\" cy=\"85.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#f59e0b\" transform=\"rotate(216 86.5 85.9)\"/><ellipse cx=\"98.2\" cy=\"82.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#f59e0b\" transform=\"rotate(288 98.2 82.1)\"/><circle cx=\"95\" cy=\"92\" r=\"3.6\" fill=\"#fde047\"/><ellipse cx=\"239.5\" cy=\"78.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f59e0b\" transform=\"rotate(0 239.5 78.0)\"/><ellipse cx=\"232.9\" cy=\"87.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f59e0b\" transform=\"rotate(72 232.9 87.0)\"/><ellipse cx=\"222.3\" cy=\"83.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#f59e0b\" transform=\"rotate(144 222.3 83.6)\"/><ellipse cx=\"222.3\" cy=\"72.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#f59e0b\" transform=\"rotate(216 222.3 72.4)\"/><ellipse cx=\"232.9\" cy=\"69.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f59e0b\" transform=\"rotate(288 232.9 69.0)\"/><circle cx=\"230\" cy=\"78\" r=\"3.3\" fill=\"#fde047\"/><ellipse cx=\"297.4\" cy=\"40.0\" rx=\"8.1\" ry=\"6.0\" fill=\"#f59e0b\" transform=\"rotate(0 297.4 40.0)\"/><ellipse cx=\"288.8\" cy=\"51.7\" rx=\"8.1\" ry=\"6.0\" fill=\"#f59e0b\" transform=\"rotate(72 288.8 51.7)\"/><ellipse cx=\"275.0\" cy=\"47.3\" rx=\"8.1\" ry=\"6.0\" fill=\"#f59e0b\" transform=\"rotate(144 275.0 47.3)\"/><ellipse cx=\"275.0\" cy=\"32.7\" rx=\"8.1\" ry=\"6.0\" fill=\"#f59e0b\" transform=\"rotate(216 275.0 32.7)\"/><ellipse cx=\"288.8\" cy=\"28.3\" rx=\"8.1\" ry=\"6.0\" fill=\"#f59e0b\" transform=\"rotate(288 288.8 28.3)\"/><circle cx=\"285\" cy=\"40\" r=\"4.3\" fill=\"#fde047\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#f59e0b\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#f59e0b\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#f59e0b\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#f59e0b\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#f59e0b\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt01-layer');
    layer.appendChild(el('div', 'tt01-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt01-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt01-title-ic', MINI_SVG);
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
      if (card.dataset.tt01) return;
      card.dataset.tt01 = '1';
      card.appendChild(el('div', 'tt01-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
