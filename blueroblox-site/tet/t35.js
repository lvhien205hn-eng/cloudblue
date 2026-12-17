(function () {
  if (document.documentElement.classList.contains('tt35')) return;
  document.documentElement.classList.add('tt35');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"150\" y=\"18\" width=\"130\" height=\"120\" fill=\"#92400e\" opacity=\"0.3\"/><g transform=\"translate(70,70)\"><ellipse cx=\"0\" cy=\"24\" rx=\"40\" ry=\"30\" fill=\"#fb7185\" stroke=\"#fde68a\" stroke-width=\"2.5\"/><path d=\"M40 14 q22 2 20 24 q-2 16 -20 14\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"4\"/><ellipse cx=\"0\" cy=\"-2\" rx=\"20\" ry=\"7\" fill=\"#fde68a\"/><circle cx=\"0\" cy=\"-10\" r=\"5\" fill=\"#fb7185\"/><path d=\"M-10 -14 q-4 -12 4 -20\" stroke=\"#fef3c7\" stroke-width=\"2.4\" fill=\"none\" opacity=\"0.7\"/></g><g transform=\"translate(210,54)\"><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"10\" fill=\"#f9a8d4\" transform=\"rotate(-60) translate(0,-5)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"10\" fill=\"#f9a8d4\" transform=\"rotate(-30) translate(0,-5)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"10\" fill=\"#f9a8d4\" transform=\"rotate(0) translate(0,-5)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"10\" fill=\"#f9a8d4\" transform=\"rotate(30) translate(0,-5)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"10\" fill=\"#f9a8d4\" transform=\"rotate(60) translate(0,-5)\"/><circle r=\"4\" fill=\"#fde68a\"/></g><g transform=\"translate(246,70)\"><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"9\" fill=\"#f9a8d4\" transform=\"rotate(-60) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"9\" fill=\"#f9a8d4\" transform=\"rotate(-30) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"9\" fill=\"#f9a8d4\" transform=\"rotate(0) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"9\" fill=\"#f9a8d4\" transform=\"rotate(30) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"9\" fill=\"#f9a8d4\" transform=\"rotate(60) translate(0,-4)\"/><circle r=\"4\" fill=\"#fde68a\"/></g><g transform=\"translate(224,90)\"><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"8\" fill=\"#f9a8d4\" transform=\"rotate(-60) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"8\" fill=\"#f9a8d4\" transform=\"rotate(-30) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"8\" fill=\"#f9a8d4\" transform=\"rotate(0) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"8\" fill=\"#f9a8d4\" transform=\"rotate(30) translate(0,-4)\"/><ellipse cx=\"0\" cy=\"0\" rx=\"5\" ry=\"8\" fill=\"#f9a8d4\" transform=\"rotate(60) translate(0,-4)\"/><circle r=\"4\" fill=\"#fde68a\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#78350f\" stroke=\"#fde68a\" stroke-width=\"1.6\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(-52 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(-26 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(0 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(26 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(52 18 22)\" opacity=\"0.92\"/><circle cx=\"18\" cy=\"21\" r=\"3.2\" fill=\"#fde68a\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt35-layer');
    layer.appendChild(el('div', 'tt35-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt35-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt35-title-ic', MINI_SVG);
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
      if (card.dataset.tt35) return;
      card.dataset.tt35 = '1';
      card.appendChild(el('div', 'tt35-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
