(function () {
  if (document.documentElement.classList.contains('tt13')) return;
  document.documentElement.classList.add('tt13');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 40 Q150 28 300 40 L300 58 Q150 46 0 58 Z\" fill=\"#4d7c0f\" opacity=\"0.8\"/><path d=\"M0 58 Q150 46 300 58 L300 76 Q150 64 0 76 Z\" fill=\"#eab308\" opacity=\"0.8\"/><path d=\"M0 76 Q150 64 300 76 L300 94 Q150 82 0 94 Z\" fill=\"#fde047\" opacity=\"0.8\"/><path d=\"M0 94 Q150 82 300 94 L300 112 Q150 100 0 112 Z\" fill=\"#65a30d\" opacity=\"0.8\"/><path d=\"M0 112 Q150 100 300 112 L300 130 Q150 118 0 130 Z\" fill=\"#166534\" opacity=\"0.8\"/><path d=\"M0 130 Q150 118 300 130 L300 148 Q150 136 0 148 Z\" fill=\"#4d7c0f\" opacity=\"0.8\"/><circle cx=\"250\" cy=\"34\" r=\"20\" fill=\"#fde047\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#365314\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"14\" y1=\"29\" x2=\"17\" y2=\"7\" stroke=\"#fde047\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><line x1=\"22\" y1=\"29\" x2=\"24\" y2=\"9\" stroke=\"#eab308\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><path d=\"M15 15 Q9 12 7 16 Q12 18 15 15 Z\" fill=\"#eab308\"/><path d=\"M23 18 Q28 15 30 19 Q26 21 23 18 Z\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt13-layer');
    layer.appendChild(el('div', 'tt13-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt13-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt13-title-ic', MINI_SVG);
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
      if (card.dataset.tt13) return;
      card.dataset.tt13 = '1';
      card.appendChild(el('div', 'tt13-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
