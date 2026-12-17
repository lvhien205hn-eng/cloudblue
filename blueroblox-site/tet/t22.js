(function () {
  if (document.documentElement.classList.contains('tt22')) return;
  document.documentElement.classList.add('tt22');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(40,36) scale(0.8)\"><ellipse cx=\"40\" cy=\"60\" rx=\"38\" ry=\"26\" fill=\"#fbbf24\" stroke=\"#7c2d12\" stroke-width=\"2\"/><circle cx=\"78\" cy=\"42\" r=\"18\" fill=\"#fbbf24\" stroke=\"#7c2d12\" stroke-width=\"2\"/><path d=\"M70 28 Q60 8 48 20\" stroke=\"#7c2d12\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M86 28 Q96 8 104 22\" stroke=\"#7c2d12\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"84\" cy=\"40\" r=\"2.6\" fill=\"#7c2d12\"/><path d=\"M88 50 Q96 52 92 58\" stroke=\"#7c2d12\" stroke-width=\"2\" fill=\"none\"/><path d=\"M78 52 q-4 10 0 14\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\"/><rect x=\"18\" y=\"82\" width=\"7\" height=\"20\" fill=\"#7c2d12\"/><rect x=\"54\" y=\"82\" width=\"7\" height=\"20\" fill=\"#7c2d12\"/></g><g transform=\"translate(150,56) scale(0.62)\"><ellipse cx=\"40\" cy=\"60\" rx=\"38\" ry=\"26\" fill=\"#fbbf24\" stroke=\"#7c2d12\" stroke-width=\"2\"/><circle cx=\"78\" cy=\"42\" r=\"18\" fill=\"#fbbf24\" stroke=\"#7c2d12\" stroke-width=\"2\"/><path d=\"M70 28 Q60 8 48 20\" stroke=\"#7c2d12\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M86 28 Q96 8 104 22\" stroke=\"#7c2d12\" stroke-width=\"4\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"84\" cy=\"40\" r=\"2.6\" fill=\"#7c2d12\"/><path d=\"M88 50 Q96 52 92 58\" stroke=\"#7c2d12\" stroke-width=\"2\" fill=\"none\"/><path d=\"M78 52 q-4 10 0 14\" stroke=\"#fff\" stroke-width=\"3\" fill=\"none\"/><rect x=\"18\" y=\"82\" width=\"7\" height=\"20\" fill=\"#7c2d12\"/><rect x=\"54\" y=\"82\" width=\"7\" height=\"20\" fill=\"#7c2d12\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#9a3412\" stroke=\"#fef08a\" stroke-width=\"1.6\"/><path d=\"M12 13 Q9 6 6 10\" stroke=\"#fef08a\" stroke-width=\"2.2\" fill=\"none\" stroke-linecap=\"round\"/><path d=\"M24 13 Q27 6 30 10\" stroke=\"#fef08a\" stroke-width=\"2.2\" fill=\"none\" stroke-linecap=\"round\"/><circle cx=\"18\" cy=\"19\" r=\"7.5\" fill=\"#fbbf24\" stroke=\"#fef08a\" stroke-width=\"1.4\"/><circle cx=\"15.5\" cy=\"18\" r=\"1.3\" fill=\"#7c2d12\"/><circle cx=\"20.5\" cy=\"18\" r=\"1.3\" fill=\"#7c2d12\"/><path d=\"M16 22 Q18 24 20 22\" stroke=\"#7c2d12\" stroke-width=\"1.3\" fill=\"none\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt22-layer');
    layer.appendChild(el('div', 'tt22-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt22-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt22-title-ic', MINI_SVG);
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
      if (card.dataset.tt22) return;
      card.dataset.tt22 = '1';
      card.appendChild(el('div', 'tt22-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
