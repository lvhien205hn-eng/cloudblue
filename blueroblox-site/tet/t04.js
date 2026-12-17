(function () {
  if (document.documentElement.classList.contains('tt04')) return;
  document.documentElement.classList.add('tt04');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"42\" y=\"20\" width=\"36\" height=\"112\" rx=\"5\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"2.5\"/><circle cx=\"60\" cy=\"40\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"60\" cy=\"62\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"60\" cy=\"84\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"60\" cy=\"106\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><rect x=\"222\" y=\"20\" width=\"36\" height=\"112\" rx=\"5\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"2.5\"/><circle cx=\"240\" cy=\"40\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"240\" cy=\"62\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"240\" cy=\"84\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><circle cx=\"240\" cy=\"106\" r=\"7\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><rect x=\"120\" y=\"30\" width=\"60\" height=\"60\" rx=\"8\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"3\" transform=\"rotate(45 150 60)\"/><text x=\"150\" y=\"70\" font-size=\"30\" text-anchor=\"middle\" fill=\"#fcd34d\" font-family=\"serif\" font-weight=\"700\">福</text></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fcd34d\" stroke-width=\"1.6\"/><rect x=\"10\" y=\"10\" width=\"16\" height=\"16\" rx=\"2\" fill=\"#dc2626\" stroke=\"#fcd34d\" stroke-width=\"1.6\" transform=\"rotate(45 18 18)\"/><circle cx=\"18\" cy=\"18\" r=\"3.2\" fill=\"#fcd34d\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt04-layer');
    layer.appendChild(el('div', 'tt04-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt04-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt04-title-ic', MINI_SVG);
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
      if (card.dataset.tt04) return;
      card.dataset.tt04 = '1';
      card.appendChild(el('div', 'tt04-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
