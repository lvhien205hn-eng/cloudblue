(function () {
  if (document.documentElement.classList.contains('tt34')) return;
  document.documentElement.classList.add('tt34');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"250\" cy=\"34\" r=\"16\" fill=\"#fde047\" opacity=\"0.9\"/><circle cx=\"68\" cy=\"72\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"32\" cy=\"32\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"60\" cy=\"63\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"230\" cy=\"60\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"194\" cy=\"26\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"48\" cy=\"62\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"14\" cy=\"49\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"221\" cy=\"77\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"1\" cy=\"89\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"228\" cy=\"34\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"117\" cy=\"75\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"52\" cy=\"40\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"15\" cy=\"2\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"13\" cy=\"83\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"277\" cy=\"1\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><circle cx=\"195\" cy=\"87\" r=\"1.5\" fill=\"#fef9c3\" opacity=\"0.8\"/><ellipse cx=\"150\" cy=\"118\" rx=\"44\" ry=\"12\" fill=\"#1f2937\"/><rect x=\"112\" y=\"80\" width=\"76\" height=\"40\" rx=\"8\" fill=\"#374151\" stroke=\"#fde047\" stroke-width=\"2\"/><ellipse cx=\"150\" cy=\"80\" rx=\"40\" ry=\"8\" fill=\"#4b5563\" stroke=\"#fde047\" stroke-width=\"2\"/><path d=\"M136 78 q-5 -12 3 -20\" stroke=\"#fef3c7\" stroke-width=\"2.4\" fill=\"none\" opacity=\"0.7\"/><path d=\"M150 78 q-5 -12 3 -20\" stroke=\"#fef3c7\" stroke-width=\"2.4\" fill=\"none\" opacity=\"0.7\"/><path d=\"M164 78 q-5 -12 3 -20\" stroke=\"#fef3c7\" stroke-width=\"2.4\" fill=\"none\" opacity=\"0.7\"/><path d=\"M124 128 q-4 -10 0 -16 q4 6 0 16\" fill=\"#f97316\"/><path d=\"M150 128 q-4 -10 0 -16 q4 6 0 16\" fill=\"#f97316\"/><path d=\"M176 128 q-4 -10 0 -16 q4 6 0 16\" fill=\"#f97316\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0f172a\" stroke=\"#fde047\" stroke-width=\"1.6\"/><rect x=\"8\" y=\"8\" width=\"20\" height=\"20\" rx=\"3\" fill=\"#f97316\" stroke=\"#020617\" stroke-width=\"1.4\"/><path d=\"M10 14 H26 M10 22 H26 M14 10 V26 M22 10 V26\" stroke=\"#fde047\" stroke-width=\"2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt34-layer');
    layer.appendChild(el('div', 'tt34-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt34-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt34-title-ic', MINI_SVG);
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
      if (card.dataset.tt34) return;
      card.dataset.tt34 = '1';
      card.appendChild(el('div', 'tt34-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
