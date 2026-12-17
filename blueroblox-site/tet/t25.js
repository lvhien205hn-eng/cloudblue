(function () {
  if (document.documentElement.classList.contains('tt25')) return;
  document.documentElement.classList.add('tt25');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(150,78)\"><circle cx=\"0\" cy=\"-20\" r=\"20\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><path d=\"M-20 -30 Q0 -46 20 -30 L16 -36 H-16 Z\" fill=\"#dc2626\" stroke=\"#431407\" stroke-width=\"1.6\"/><circle cx=\"-7\" cy=\"-22\" r=\"2.4\" fill=\"#431407\"/><circle cx=\"7\" cy=\"-22\" r=\"2.4\" fill=\"#431407\"/><path d=\"M-9 -12 Q0 -6 9 -12\" stroke=\"#431407\" stroke-width=\"2\" fill=\"none\"/><path d=\"M-26 0 Q0 -8 26 0 L30 44 H-30 Z\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"2\"/><rect x=\"-14\" y=\"8\" width=\"28\" height=\"20\" rx=\"3\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"1.5\"/><text x=\"0\" y=\"24\" font-size=\"15\" text-anchor=\"middle\" fill=\"#431407\" font-family=\"serif\">財</text></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><rect x=\"11\" y=\"7\" width=\"14\" height=\"22\" rx=\"2.5\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.5\"/><circle cx=\"18\" cy=\"18\" r=\"4\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.4\"/><path d=\"M18 15.5 v5 M15.5 18 h5\" stroke=\"#fde047\" stroke-width=\"1.2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt25-layer');
    layer.appendChild(el('div', 'tt25-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt25-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt25-title-ic', MINI_SVG);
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
      if (card.dataset.tt25) return;
      card.dataset.tt25 = '1';
      card.appendChild(el('div', 'tt25-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
