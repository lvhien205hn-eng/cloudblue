(function () {
  if (document.documentElement.classList.contains('tt24')) return;
  document.documentElement.classList.add('tt24');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(131,89) rotate(9) scale(0.8807329282398262)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(234,93) rotate(-8) scale(0.7738641375419506)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(147,78) rotate(20) scale(0.9455835336237457)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(63,30) rotate(8) scale(0.8213605050498102)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(39,86) rotate(20) scale(0.7167521345479384)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(267,68) rotate(8) scale(0.9615690134135362)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(173,101) rotate(-10) scale(0.949251380607488)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(228,85) rotate(-16) scale(0.7238204420675419)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(64,48) rotate(18) scale(0.7120330356899154)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(134,59) rotate(8) scale(0.936383777387223)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(66,84) rotate(-6) scale(0.9561166831676708)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g><g transform=\"translate(143,18) rotate(-15) scale(0.882931952639823)\"><rect width=\"30\" height=\"42\" rx=\"4\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"15\" cy=\"21\" r=\"8\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M15 16 v10 M10 21 h10\" stroke=\"#fde047\" stroke-width=\"1.4\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><rect x=\"11\" y=\"7\" width=\"14\" height=\"22\" rx=\"2.5\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.5\"/><circle cx=\"18\" cy=\"18\" r=\"4\" fill=\"none\" stroke=\"#fde047\" stroke-width=\"1.4\"/><path d=\"M18 15.5 v5 M15.5 18 h5\" stroke=\"#fde047\" stroke-width=\"1.2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt24-layer');
    layer.appendChild(el('div', 'tt24-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt24-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt24-title-ic', MINI_SVG);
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
      if (card.dataset.tt24) return;
      card.dataset.tt24 = '1';
      card.appendChild(el('div', 'tt24-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
