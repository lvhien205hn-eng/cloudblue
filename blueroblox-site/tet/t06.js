(function () {
  if (document.documentElement.classList.contains('tt06')) return;
  document.documentElement.classList.add('tt06');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"150\" cy=\"118\" rx=\"96\" ry=\"18\" fill=\"#78350f\" stroke=\"#fbbf24\" stroke-width=\"2.5\"/><path d=\"M96 110 Q150 70 210 110 Q180 92 120 92 Z\" fill=\"#fbbf24\" stroke=\"#b45309\" stroke-width=\"1.5\"/><circle cx=\"150\" cy=\"80\" r=\"22\" fill=\"#4d7c0f\" stroke=\"#365314\" stroke-width=\"2\"/><circle cx=\"108\" cy=\"100\" r=\"13\" fill=\"#f97316\" stroke=\"#7c2d12\" stroke-width=\"1.2\"/><circle cx=\"192\" cy=\"100\" r=\"14\" fill=\"#dc2626\" stroke=\"#7c2d12\" stroke-width=\"1.2\"/><circle cx=\"126\" cy=\"104\" r=\"11\" fill=\"#fb923c\" stroke=\"#7c2d12\" stroke-width=\"1.2\"/><circle cx=\"174\" cy=\"104\" r=\"12\" fill=\"#e11d48\" stroke=\"#7c2d12\" stroke-width=\"1.2\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#14532d\" stroke=\"#fbbf24\" stroke-width=\"1.6\"/><ellipse cx=\"18\" cy=\"24\" rx=\"9\" ry=\"4\" fill=\"#052e16\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/><circle cx=\"18\" cy=\"15\" r=\"5.5\" fill=\"#dc2626\" stroke=\"#fbbf24\" stroke-width=\"1.2\"/><circle cx=\"12\" cy=\"19\" r=\"3.6\" fill=\"#fbbf24\"/><circle cx=\"24\" cy=\"19\" r=\"3.6\" fill=\"#fbbf24\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt06-layer');
    layer.appendChild(el('div', 'tt06-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt06-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt06-title-ic', MINI_SVG);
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
      if (card.dataset.tt06) return;
      card.dataset.tt06 = '1';
      card.appendChild(el('div', 'tt06-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
