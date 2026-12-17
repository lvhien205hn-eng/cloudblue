(function () {
  if (document.documentElement.classList.contains('tt32')) return;
  document.documentElement.classList.add('tt32');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"150\" cy=\"70\" r=\"46\" fill=\"none\" stroke=\"#1c1917\" stroke-width=\"6\"/><path d=\"M110 100 Q150 60 210 54\" stroke=\"#1c1917\" stroke-width=\"5\" fill=\"none\" stroke-linecap=\"round\"/><ellipse cx=\"178.6\" cy=\"58.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#dc2626\" transform=\"rotate(0 178.6 58.0)\"/><ellipse cx=\"172.6\" cy=\"66.1\" rx=\"5.6\" ry=\"4.1\" fill=\"#dc2626\" transform=\"rotate(72 172.6 66.1)\"/><ellipse cx=\"163.1\" cy=\"63.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#dc2626\" transform=\"rotate(144 163.1 63.0)\"/><ellipse cx=\"163.1\" cy=\"53.0\" rx=\"5.6\" ry=\"4.1\" fill=\"#dc2626\" transform=\"rotate(216 163.1 53.0)\"/><ellipse cx=\"172.6\" cy=\"49.9\" rx=\"5.6\" ry=\"4.1\" fill=\"#dc2626\" transform=\"rotate(288 172.6 49.9)\"/><circle cx=\"170\" cy=\"58\" r=\"3.0\" fill=\"#b45309\"/><ellipse cx=\"204.7\" cy=\"52.0\" rx=\"4.3\" ry=\"3.2\" fill=\"#dc2626\" transform=\"rotate(0 204.7 52.0)\"/><ellipse cx=\"200.1\" cy=\"58.3\" rx=\"4.3\" ry=\"3.2\" fill=\"#dc2626\" transform=\"rotate(72 200.1 58.3)\"/><ellipse cx=\"192.6\" cy=\"55.9\" rx=\"4.3\" ry=\"3.2\" fill=\"#dc2626\" transform=\"rotate(144 192.6 55.9)\"/><ellipse cx=\"192.6\" cy=\"48.1\" rx=\"4.3\" ry=\"3.2\" fill=\"#dc2626\" transform=\"rotate(216 192.6 48.1)\"/><ellipse cx=\"200.1\" cy=\"45.7\" rx=\"4.3\" ry=\"3.2\" fill=\"#dc2626\" transform=\"rotate(288 200.1 45.7)\"/><circle cx=\"198\" cy=\"52\" r=\"2.3\" fill=\"#b45309\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#f8fafc\" stroke=\"#b45309\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#dc2626\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#dc2626\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#dc2626\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#dc2626\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#dc2626\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#b45309\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt32-layer');
    layer.appendChild(el('div', 'tt32-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt32-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt32-title-ic', MINI_SVG);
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
      if (card.dataset.tt32) return;
      card.dataset.tt32 = '1';
      card.appendChild(el('div', 'tt32-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
