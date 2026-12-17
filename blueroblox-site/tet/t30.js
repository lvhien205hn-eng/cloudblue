(function () {
  if (document.documentElement.classList.contains('tt30')) return;
  document.documentElement.classList.add('tt30');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"20\" y=\"24\" width=\"260\" height=\"104\" rx=\"14\" fill=\"none\" stroke=\"#ec4899\" stroke-width=\"3\"/><text x=\"150\" y=\"70\" font-size=\"30\" text-anchor=\"middle\" fill=\"#22d3ee\" font-family=\"sans-serif\" font-weight=\"800\">TẾT 2027</text><text x=\"150\" y=\"104\" font-size=\"18\" text-anchor=\"middle\" fill=\"#ec4899\" font-family=\"sans-serif\">ĐINH MÙI</text><circle cx=\"44\" cy=\"24\" r=\"4\" fill=\"#22d3ee\"/><circle cx=\"150\" cy=\"24\" r=\"4\" fill=\"#22d3ee\"/><circle cx=\"256\" cy=\"24\" r=\"4\" fill=\"#22d3ee\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0f172a\" stroke=\"#22d3ee\" stroke-width=\"1.6\"/><polygon points=\"18,7 21,15 29,15 22.5,20 25,28 18,23 11,28 13.5,20 7,15 15,15\" fill=\"none\" stroke=\"#22d3ee\" stroke-width=\"1.8\"/><circle cx=\"18\" cy=\"18\" r=\"3\" fill=\"#ec4899\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt30-layer');
    layer.appendChild(el('div', 'tt30-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt30-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt30-title-ic', MINI_SVG);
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
      if (card.dataset.tt30) return;
      card.dataset.tt30 = '1';
      card.appendChild(el('div', 'tt30-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
