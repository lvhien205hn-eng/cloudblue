(function () {
  if (document.documentElement.classList.contains('tt19')) return;
  document.documentElement.classList.add('tt19');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(142,106) scale(0.6866559656975211)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(59,51) scale(0.9332809249931706)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(25,71) scale(0.7513910400261041)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(253,105) scale(0.5404073235915006)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(165,106) scale(0.8500491493973723)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(210,76) scale(0.5847071025650217)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(266,85) scale(0.9756355983207574)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(132,48) scale(0.5842139878795005)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g><g transform=\"translate(37,42) scale(0.5662127863849291)\"><path d=\"M0 0 L16 0 L20 26 L-4 26 Z\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"8\" cy=\"28\" rx=\"9\" ry=\"4\" fill=\"#fde047\" opacity=\"0.8\"/><circle cx=\"8\" cy=\"30\" r=\"3\" fill=\"#fff\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#1e1b4b\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"18\" y1=\"4\" x2=\"18\" y2=\"9\" stroke=\"#fde047\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"18\" rx=\"8\" ry=\"9\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M11 18 H25 M13 13 H23 M13 23 H23\" stroke=\"#fde047\" stroke-width=\"1\" opacity=\"0.85\"/><rect x=\"15\" y=\"26\" width=\"6\" height=\"3\" rx=\"1\" fill=\"#fde047\"/><path d=\"M18 29 v4\" stroke=\"#fde047\" stroke-width=\"1.4\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt19-layer');
    layer.appendChild(el('div', 'tt19-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt19-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt19-title-ic', MINI_SVG);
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
      if (card.dataset.tt19) return;
      card.dataset.tt19 = '1';
      card.appendChild(el('div', 'tt19-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
