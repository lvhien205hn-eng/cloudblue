(function () {
  if (document.documentElement.classList.contains('tt11')) return;
  document.documentElement.classList.add('tt11');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"130\" y=\"110\" width=\"40\" height=\"34\" rx=\"5\" fill=\"#b45309\" stroke=\"#fde047\" stroke-width=\"2\"/><path d=\"M150 110 V70\" stroke=\"#7c2d12\" stroke-width=\"6\"/><ellipse cx=\"150\" cy=\"62\" rx=\"78\" ry=\"52\" fill=\"#047857\" opacity=\"0.5\"/><ellipse cx=\"150\" cy=\"62\" rx=\"72\" ry=\"46\" fill=\"none\" stroke=\"#15803d\" stroke-width=\"3\"/><circle cx=\"131\" cy=\"47\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"140\" cy=\"34\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"99\" cy=\"96\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"102\" cy=\"74\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"164\" cy=\"35\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"206\" cy=\"92\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"117\" cy=\"32\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"101\" cy=\"83\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"143\" cy=\"36\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"120\" cy=\"39\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"160\" cy=\"82\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"97\" cy=\"43\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"118\" cy=\"35\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/><circle cx=\"163\" cy=\"78\" r=\"7\" fill=\"#f97316\" stroke=\"#c2410c\" stroke-width=\"1.2\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#064e3b\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"18\" cy=\"24\" rx=\"9\" ry=\"4\" fill=\"#022c22\" stroke=\"#fde047\" stroke-width=\"1.2\"/><circle cx=\"18\" cy=\"15\" r=\"5.5\" fill=\"#f97316\" stroke=\"#fde047\" stroke-width=\"1.2\"/><circle cx=\"12\" cy=\"19\" r=\"3.6\" fill=\"#fde047\"/><circle cx=\"24\" cy=\"19\" r=\"3.6\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt11-layer');
    layer.appendChild(el('div', 'tt11-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt11-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt11-title-ic', MINI_SVG);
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
      if (card.dataset.tt11) return;
      card.dataset.tt11 = '1';
      card.appendChild(el('div', 'tt11-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
