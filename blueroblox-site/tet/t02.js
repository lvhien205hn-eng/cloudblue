(function () {
  if (document.documentElement.classList.contains('tt02')) return;
  document.documentElement.classList.add('tt02');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M20 150 Q60 100 110 86 Q190 66 285 54\" stroke=\"#7f1d1d\" stroke-width=\"6\" fill=\"none\" stroke-linecap=\"round\"/><ellipse cx=\"122.3\" cy=\"86.0\" rx=\"8.1\" ry=\"6.0\" fill=\"#f472b6\" transform=\"rotate(0 122.3 86.0)\"/><ellipse cx=\"113.8\" cy=\"97.7\" rx=\"8.1\" ry=\"6.0\" fill=\"#f472b6\" transform=\"rotate(72 113.8 97.7)\"/><ellipse cx=\"100.0\" cy=\"93.3\" rx=\"8.1\" ry=\"6.0\" fill=\"#f472b6\" transform=\"rotate(144 100.0 93.3)\"/><ellipse cx=\"100.0\" cy=\"78.7\" rx=\"8.1\" ry=\"6.0\" fill=\"#f472b6\" transform=\"rotate(216 100.0 78.7)\"/><ellipse cx=\"113.8\" cy=\"74.3\" rx=\"8.1\" ry=\"6.0\" fill=\"#f472b6\" transform=\"rotate(288 113.8 74.3)\"/><circle cx=\"110\" cy=\"86\" r=\"4.3\" fill=\"#fbcfe8\"/><ellipse cx=\"175.4\" cy=\"72.0\" rx=\"6.8\" ry=\"5.1\" fill=\"#f472b6\" transform=\"rotate(0 175.4 72.0)\"/><ellipse cx=\"168.2\" cy=\"81.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#f472b6\" transform=\"rotate(72 168.2 81.9)\"/><ellipse cx=\"156.5\" cy=\"78.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#f472b6\" transform=\"rotate(144 156.5 78.1)\"/><ellipse cx=\"156.5\" cy=\"65.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#f472b6\" transform=\"rotate(216 156.5 65.9)\"/><ellipse cx=\"168.2\" cy=\"62.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#f472b6\" transform=\"rotate(288 168.2 62.1)\"/><circle cx=\"165\" cy=\"72\" r=\"3.6\" fill=\"#fbcfe8\"/><ellipse cx=\"238.3\" cy=\"60.0\" rx=\"8.7\" ry=\"6.4\" fill=\"#f472b6\" transform=\"rotate(0 238.3 60.0)\"/><ellipse cx=\"229.1\" cy=\"72.6\" rx=\"8.7\" ry=\"6.4\" fill=\"#f472b6\" transform=\"rotate(72 229.1 72.6)\"/><ellipse cx=\"214.2\" cy=\"67.8\" rx=\"8.7\" ry=\"6.4\" fill=\"#f472b6\" transform=\"rotate(144 214.2 67.8)\"/><ellipse cx=\"214.2\" cy=\"52.2\" rx=\"8.7\" ry=\"6.4\" fill=\"#f472b6\" transform=\"rotate(216 214.2 52.2)\"/><ellipse cx=\"229.1\" cy=\"47.4\" rx=\"8.7\" ry=\"6.4\" fill=\"#f472b6\" transform=\"rotate(288 229.1 47.4)\"/><circle cx=\"225\" cy=\"60\" r=\"4.6\" fill=\"#fbcfe8\"/><ellipse cx=\"289.4\" cy=\"52.0\" rx=\"7.4\" ry=\"5.5\" fill=\"#f472b6\" transform=\"rotate(0 289.4 52.0)\"/><ellipse cx=\"281.5\" cy=\"62.8\" rx=\"7.4\" ry=\"5.5\" fill=\"#f472b6\" transform=\"rotate(72 281.5 62.8)\"/><ellipse cx=\"268.8\" cy=\"58.7\" rx=\"7.4\" ry=\"5.5\" fill=\"#f472b6\" transform=\"rotate(144 268.8 58.7)\"/><ellipse cx=\"268.8\" cy=\"45.3\" rx=\"7.4\" ry=\"5.5\" fill=\"#f472b6\" transform=\"rotate(216 268.8 45.3)\"/><ellipse cx=\"281.5\" cy=\"41.2\" rx=\"7.4\" ry=\"5.5\" fill=\"#f472b6\" transform=\"rotate(288 281.5 41.2)\"/><circle cx=\"278\" cy=\"52\" r=\"4.0\" fill=\"#fbcfe8\"/><ellipse cx=\"94.5\" cy=\"108.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(0 94.5 108.0)\"/><ellipse cx=\"87.9\" cy=\"117.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(72 87.9 117.0)\"/><ellipse cx=\"77.3\" cy=\"113.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(144 77.3 113.6)\"/><ellipse cx=\"77.3\" cy=\"102.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(216 77.3 102.4)\"/><ellipse cx=\"87.9\" cy=\"99.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(288 87.9 99.0)\"/><circle cx=\"85\" cy=\"108\" r=\"3.3\" fill=\"#fbcfe8\"/><ellipse cx=\"208.6\" cy=\"92.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(0 208.6 92.0)\"/><ellipse cx=\"202.6\" cy=\"100.1\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(72 202.6 100.1)\"/><ellipse cx=\"193.1\" cy=\"97.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(144 193.1 97.0)\"/><ellipse cx=\"193.1\" cy=\"87.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(216 193.1 87.0)\"/><ellipse cx=\"202.6\" cy=\"83.9\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(288 202.6 83.9)\"/><circle cx=\"200\" cy=\"92\" r=\"3.0\" fill=\"#fbcfe8\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#9d174d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt02-layer');
    layer.appendChild(el('div', 'tt02-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt02-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt02-title-ic', MINI_SVG);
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
      if (card.dataset.tt02) return;
      card.dataset.tt02 = '1';
      card.appendChild(el('div', 'tt02-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
