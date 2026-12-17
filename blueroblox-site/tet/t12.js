(function () {
  if (document.documentElement.classList.contains('tt12')) return;
  document.documentElement.classList.add('tt12');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 118 Q150 100 300 118 L300 150 L0 150 Z\" fill=\"#0369a1\" opacity=\"0.5\"/><g transform=\"translate(90,70)\"><path d=\"M0 40 Q60 64 140 40 L124 58 Q60 74 16 58 Z\" fill=\"#7c2d12\" stroke=\"#fde047\" stroke-width=\"2\"/><ellipse cx=\"38.5\" cy=\"30.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(0 38.5 30.0)\"/><ellipse cx=\"32.6\" cy=\"38.1\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(72 32.6 38.1)\"/><ellipse cx=\"23.1\" cy=\"35.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(144 23.1 35.0)\"/><ellipse cx=\"23.1\" cy=\"25.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(216 23.1 25.0)\"/><ellipse cx=\"32.6\" cy=\"21.9\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(288 32.6 21.9)\"/><circle cx=\"30\" cy=\"30\" r=\"3.0\" fill=\"#fff\"/><ellipse cx=\"63.5\" cy=\"30.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fde047\" transform=\"rotate(0 63.5 30.0)\"/><ellipse cx=\"56.9\" cy=\"39.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fde047\" transform=\"rotate(72 56.9 39.0)\"/><ellipse cx=\"46.3\" cy=\"35.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#fde047\" transform=\"rotate(144 46.3 35.6)\"/><ellipse cx=\"46.3\" cy=\"24.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#fde047\" transform=\"rotate(216 46.3 24.4)\"/><ellipse cx=\"56.9\" cy=\"21.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fde047\" transform=\"rotate(288 56.9 21.0)\"/><circle cx=\"54\" cy=\"30\" r=\"3.3\" fill=\"#fff\"/><ellipse cx=\"86.5\" cy=\"30.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(0 86.5 30.0)\"/><ellipse cx=\"80.6\" cy=\"38.1\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(72 80.6 38.1)\"/><ellipse cx=\"71.1\" cy=\"35.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(144 71.1 35.0)\"/><ellipse cx=\"71.1\" cy=\"25.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(216 71.1 25.0)\"/><ellipse cx=\"80.6\" cy=\"21.9\" rx=\"5.6\" ry=\"4.1\" fill=\"#f472b6\" transform=\"rotate(288 80.6 21.9)\"/><circle cx=\"78\" cy=\"30\" r=\"3.0\" fill=\"#fff\"/><ellipse cx=\"111.5\" cy=\"30.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(0 111.5 30.0)\"/><ellipse cx=\"104.9\" cy=\"39.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(72 104.9 39.0)\"/><ellipse cx=\"94.3\" cy=\"35.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(144 94.3 35.6)\"/><ellipse cx=\"94.3\" cy=\"24.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(216 94.3 24.4)\"/><ellipse cx=\"104.9\" cy=\"21.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#f472b6\" transform=\"rotate(288 104.9 21.0)\"/><circle cx=\"102\" cy=\"30\" r=\"3.3\" fill=\"#fff\"/><ellipse cx=\"133.6\" cy=\"30.0\" rx=\"5.0\" ry=\"3.7\" fill=\"#fde047\" transform=\"rotate(0 133.6 30.0)\"/><ellipse cx=\"128.3\" cy=\"37.2\" rx=\"5.0\" ry=\"3.7\" fill=\"#fde047\" transform=\"rotate(72 128.3 37.2)\"/><ellipse cx=\"119.9\" cy=\"34.5\" rx=\"5.0\" ry=\"3.7\" fill=\"#fde047\" transform=\"rotate(144 119.9 34.5)\"/><ellipse cx=\"119.9\" cy=\"25.5\" rx=\"5.0\" ry=\"3.7\" fill=\"#fde047\" transform=\"rotate(216 119.9 25.5)\"/><ellipse cx=\"128.3\" cy=\"22.8\" rx=\"5.0\" ry=\"3.7\" fill=\"#fde047\" transform=\"rotate(288 128.3 22.8)\"/><circle cx=\"126\" cy=\"30\" r=\"2.6\" fill=\"#fff\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0c4a6e\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#f472b6\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt12-layer');
    layer.appendChild(el('div', 'tt12-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt12-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt12-title-ic', MINI_SVG);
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
      if (card.dataset.tt12) return;
      card.dataset.tt12 = '1';
      card.appendChild(el('div', 'tt12-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
