(function () {
  if (document.documentElement.classList.contains('tt28')) return;
  document.documentElement.classList.add('tt28');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M40 100 Q90 40 160 60 Q210 74 250 50\" stroke=\"#be123c\" stroke-width=\"3\" fill=\"none\" opacity=\"0.5\"/><g transform=\"translate(70,58)\"><path d=\"M0 30 Q50 -10 120 20 Q150 32 160 20 L150 44 Q150 56 160 50 Q120 78 40 60 Q0 50 0 30 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"2.5\"/><circle cx=\"28\" cy=\"34\" r=\"5\" fill=\"#fff\"/><circle cx=\"29\" cy=\"34\" r=\"2.5\" fill=\"#4c0519\"/><path d=\"M60 26 q10 10 0 22 M86 26 q10 10 0 24 M112 30 q8 8 0 18\" stroke=\"#fde047\" stroke-width=\"1.8\" fill=\"none\"/></g><circle cx=\"60\" cy=\"26\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"94\" cy=\"36\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"128\" cy=\"26\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"162\" cy=\"36\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"196\" cy=\"26\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"230\" cy=\"36\" r=\"3\" fill=\"#fde047\" opacity=\"0.8\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M9 21 Q13 10 24 14 Q28 16 29 12 L27 22 Q22 27 12 24 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><circle cx=\"15\" cy=\"18\" r=\"2.2\" fill=\"#ffffff\"/><circle cx=\"15.3\" cy=\"18\" r=\"1\" fill=\"#4c0519\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt28-layer');
    layer.appendChild(el('div', 'tt28-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt28-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt28-title-ic', MINI_SVG);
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
      if (card.dataset.tt28) return;
      card.dataset.tt28 = '1';
      card.appendChild(el('div', 'tt28-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
