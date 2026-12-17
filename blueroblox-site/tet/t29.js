(function () {
  if (document.documentElement.classList.contains('tt29')) return;
  document.documentElement.classList.add('tt29');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"70\" cy=\"60\" r=\"30\" fill=\"#fb7185\" opacity=\"0.55\"/><circle cx=\"170\" cy=\"44\" r=\"24\" fill=\"#f59e0b\" opacity=\"0.55\"/><circle cx=\"230\" cy=\"86\" r=\"28\" fill=\"#fecdd3\" opacity=\"0.55\"/><circle cx=\"120\" cy=\"100\" r=\"20\" fill=\"#fbcfe8\" opacity=\"0.55\"/><ellipse cx=\"101.4\" cy=\"70.0\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(0 101.4 70.0)\"/><ellipse cx=\"93.5\" cy=\"80.8\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(72 93.5 80.8)\"/><ellipse cx=\"80.8\" cy=\"76.7\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(144 80.8 76.7)\"/><ellipse cx=\"80.8\" cy=\"63.3\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(216 80.8 63.3)\"/><ellipse cx=\"93.5\" cy=\"59.2\" rx=\"7.4\" ry=\"5.5\" fill=\"#fff\" transform=\"rotate(288 93.5 59.2)\"/><circle cx=\"90\" cy=\"70\" r=\"4.0\" fill=\"#f59e0b\"/><ellipse cx=\"189.5\" cy=\"56.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(0 189.5 56.0)\"/><ellipse cx=\"182.9\" cy=\"65.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(72 182.9 65.0)\"/><ellipse cx=\"172.3\" cy=\"61.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(144 172.3 61.6)\"/><ellipse cx=\"172.3\" cy=\"50.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(216 172.3 50.4)\"/><ellipse cx=\"182.9\" cy=\"47.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fff\" transform=\"rotate(288 182.9 47.0)\"/><circle cx=\"180\" cy=\"56\" r=\"3.3\" fill=\"#f59e0b\"/><ellipse cx=\"240.4\" cy=\"90.0\" rx=\"6.8\" ry=\"5.1\" fill=\"#fff\" transform=\"rotate(0 240.4 90.0)\"/><ellipse cx=\"233.2\" cy=\"99.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#fff\" transform=\"rotate(72 233.2 99.9)\"/><ellipse cx=\"221.5\" cy=\"96.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#fff\" transform=\"rotate(144 221.5 96.1)\"/><ellipse cx=\"221.5\" cy=\"83.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#fff\" transform=\"rotate(216 221.5 83.9)\"/><ellipse cx=\"233.2\" cy=\"80.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#fff\" transform=\"rotate(288 233.2 80.1)\"/><circle cx=\"230\" cy=\"90\" r=\"3.6\" fill=\"#f59e0b\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#fda4af\" stroke=\"#f59e0b\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#ffffff\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#f59e0b\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt29-layer');
    layer.appendChild(el('div', 'tt29-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt29-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt29-title-ic', MINI_SVG);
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
      if (card.dataset.tt29) return;
      card.dataset.tt29 = '1';
      card.appendChild(el('div', 'tt29-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
