(function () {
  if (document.documentElement.classList.contains('tt23')) return;
  document.documentElement.classList.add('tt23');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"150\" cy=\"40\" r=\"26\" fill=\"#fde047\"/><line x1=\"180.0\" y1=\"40.0\" x2=\"190.0\" y2=\"40.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"176.0\" y1=\"55.0\" x2=\"184.6\" y2=\"60.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"165.0\" y1=\"66.0\" x2=\"170.0\" y2=\"74.6\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"150.0\" y1=\"70.0\" x2=\"150.0\" y2=\"80.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"135.0\" y1=\"66.0\" x2=\"130.0\" y2=\"74.6\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"124.0\" y1=\"55.0\" x2=\"115.4\" y2=\"60.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"120.0\" y1=\"40.0\" x2=\"110.0\" y2=\"40.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"124.0\" y1=\"25.0\" x2=\"115.4\" y2=\"20.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"135.0\" y1=\"14.0\" x2=\"130.0\" y2=\"5.4\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"150.0\" y1=\"10.0\" x2=\"150.0\" y2=\"0.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"165.0\" y1=\"14.0\" x2=\"170.0\" y2=\"5.4\" stroke=\"#fde047\" stroke-width=\"2.4\"/><line x1=\"176.0\" y1=\"25.0\" x2=\"184.6\" y2=\"20.0\" stroke=\"#fde047\" stroke-width=\"2.4\"/><g transform=\"translate(40,36) scale(0.8)\"><ellipse cx=\"40\" cy=\"60\" rx=\"38\" ry=\"26\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/><circle cx=\"78\" cy=\"42\" r=\"18\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/><path d=\"M70 28 Q60 8 48 20\" stroke=\"#451a03\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M86 28 Q96 8 104 22\" stroke=\"#451a03\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"84\" cy=\"40\" r=\"2.6\" fill=\"#451a03\"/><path d=\"M88 50 Q96 52 92 58\" stroke=\"#451a03\" stroke-width=\"2\" fill=\"none\"/><path d=\"M78 52 q-4 10 0 14\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\"/><rect x=\"18\" y=\"82\" width=\"7\" height=\"20\" fill=\"#451a03\"/><rect x=\"54\" y=\"82\" width=\"7\" height=\"20\" fill=\"#451a03\"/></g><g transform=\"translate(150,56) scale(0.62)\"><ellipse cx=\"40\" cy=\"60\" rx=\"38\" ry=\"26\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/><circle cx=\"78\" cy=\"42\" r=\"18\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/><path d=\"M70 28 Q60 8 48 20\" stroke=\"#451a03\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M86 28 Q96 8 104 22\" stroke=\"#451a03\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"84\" cy=\"40\" r=\"2.6\" fill=\"#451a03\"/><path d=\"M88 50 Q96 52 92 58\" stroke=\"#451a03\" stroke-width=\"2\" fill=\"none\"/><path d=\"M78 52 q-4 10 0 14\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\"/><rect x=\"18\" y=\"82\" width=\"7\" height=\"20\" fill=\"#451a03\"/><rect x=\"54\" y=\"82\" width=\"7\" height=\"20\" fill=\"#451a03\"/></g><g transform=\"translate(228,66) scale(0.5)\"><ellipse cx=\"40\" cy=\"60\" rx=\"38\" ry=\"26\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/><circle cx=\"78\" cy=\"42\" r=\"18\" fill=\"#f59e0b\" stroke=\"#451a03\" stroke-width=\"2\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><path d=\"M12 13 Q9 6 6 10\" stroke=\"#fde047\" stroke-width=\"2.2\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M24 13 Q27 6 30 10\" stroke=\"#fde047\" stroke-width=\"2.2\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"18\" cy=\"19\" r=\"7.5\" fill=\"#f59e0b\" stroke=\"#fde047\" stroke-width=\"1.4\"/><circle cx=\"15.5\" cy=\"18\" r=\"1.3\" fill=\"#451a03\"/><circle cx=\"20.5\" cy=\"18\" r=\"1.3\" fill=\"#451a03\"/><path d=\"M16 22 Q18 24 20 22\" stroke=\"#451a03\" stroke-width=\"1.3\" fill=\"none\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt23-layer');
    layer.appendChild(el('div', 'tt23-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt23-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt23-title-ic', MINI_SVG);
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
      if (card.dataset.tt23) return;
      card.dataset.tt23 = '1';
      card.appendChild(el('div', 'tt23-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
