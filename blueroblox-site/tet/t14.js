(function () {
  if (document.documentElement.classList.contains('tt14')) return;
  document.documentElement.classList.add('tt14');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 150 Q150 110 300 150\" fill=\"#0f766e\" opacity=\"0.4\"/><g transform=\"translate(80,78) scale(0.9)\"><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-78) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(0) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(78) translate(0,-14)\" opacity=\"0.92\"/><circle cx=\"0\" cy=\"-10\" r=\"8\" fill=\"#fcd34d\"/></g><g transform=\"translate(150,78) scale(1.15)\"><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-78) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(0) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(78) translate(0,-14)\" opacity=\"0.92\"/><circle cx=\"0\" cy=\"-10\" r=\"8\" fill=\"#fcd34d\"/></g><g transform=\"translate(220,78) scale(0.85)\"><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-78) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(-26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(0) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(26) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(52) translate(0,-14)\" opacity=\"0.92\"/><ellipse cx=\"0\" cy=\"0\" rx=\"8\" ry=\"26\" fill=\"#fb7185\" transform=\"rotate(78) translate(0,-14)\" opacity=\"0.92\"/><circle cx=\"0\" cy=\"-10\" r=\"8\" fill=\"#fcd34d\"/></g><ellipse cx=\"60\" cy=\"120\" rx=\"40\" ry=\"10\" fill=\"none\" stroke=\"#15803d\" stroke-width=\"2.5\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#134e4a\" stroke=\"#fcd34d\" stroke-width=\"1.6\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(-52 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(-26 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(0 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(26 18 22)\" opacity=\"0.92\"/><ellipse cx=\"18\" cy=\"18\" rx=\"3.2\" ry=\"9\" fill=\"#fb7185\" transform=\"rotate(52 18 22)\" opacity=\"0.92\"/><circle cx=\"18\" cy=\"21\" r=\"3.2\" fill=\"#fcd34d\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt14-layer');
    layer.appendChild(el('div', 'tt14-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt14-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt14-title-ic', MINI_SVG);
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
      if (card.dataset.tt14) return;
      card.dataset.tt14 = '1';
      card.appendChild(el('div', 'tt14-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
