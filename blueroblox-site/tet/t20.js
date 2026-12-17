(function () {
  if (document.documentElement.classList.contains('tt20')) return;
  document.documentElement.classList.add('tt20');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 20 Q150 44 300 20\" stroke=\"#fde047\" stroke-width=\"2\" fill=\"none\"/><path d=\"M10 34.0 l14 0 l-7 14 Z\" fill=\"#f472b6\"/><path d=\"M35 32.333333333333336 l14 0 l-7 14 Z\" fill=\"#fde047\"/><path d=\"M60 30.666666666666668 l14 0 l-7 14 Z\" fill=\"#7e22ce\"/><path d=\"M85 29.0 l14 0 l-7 14 Z\" fill=\"#f472b6\"/><path d=\"M110 27.333333333333332 l14 0 l-7 14 Z\" fill=\"#22c55e\"/><path d=\"M135 25.666666666666668 l14 0 l-7 14 Z\" fill=\"#f472b6\"/><path d=\"M160 24.0 l14 0 l-7 14 Z\" fill=\"#fde047\"/><path d=\"M185 25.666666666666668 l14 0 l-7 14 Z\" fill=\"#7e22ce\"/><path d=\"M210 27.333333333333332 l14 0 l-7 14 Z\" fill=\"#f472b6\"/><path d=\"M235 29.0 l14 0 l-7 14 Z\" fill=\"#22c55e\"/><path d=\"M260 30.666666666666668 l14 0 l-7 14 Z\" fill=\"#f472b6\"/><path d=\"M285 32.333333333333336 l14 0 l-7 14 Z\" fill=\"#fde047\"/><rect x=\"20\" y=\"92\" width=\"56\" height=\"44\" fill=\"#f472b6\" opacity=\"0.8\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M14 92 L48 74 L82 92 Z\" fill=\"#f472b6\"/><rect x=\"92\" y=\"92\" width=\"56\" height=\"44\" fill=\"#fde047\" opacity=\"0.8\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M86 92 L120 74 L154 92 Z\" fill=\"#f472b6\"/><rect x=\"164\" y=\"92\" width=\"56\" height=\"44\" fill=\"#7e22ce\" opacity=\"0.8\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M158 92 L192 74 L226 92 Z\" fill=\"#f472b6\"/><rect x=\"236\" y=\"92\" width=\"56\" height=\"44\" fill=\"#f472b6\" opacity=\"0.8\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M230 92 L264 74 L298 92 Z\" fill=\"#f472b6\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#581c87\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"21.5\" y1=\"18.0\" x2=\"28.5\" y2=\"18.0\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"20.5\" x2=\"25.4\" y2=\"25.4\" stroke=\"#f472b6\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"21.5\" x2=\"18.0\" y2=\"28.5\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"20.5\" x2=\"10.6\" y2=\"25.4\" stroke=\"#f472b6\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"14.5\" y1=\"18.0\" x2=\"7.5\" y2=\"18.0\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"15.5\" x2=\"10.6\" y2=\"10.6\" stroke=\"#f472b6\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"14.5\" x2=\"18.0\" y2=\"7.5\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"15.5\" x2=\"25.4\" y2=\"10.6\" stroke=\"#f472b6\" stroke-width=\"2\" stroke-linecap=\"round\"/><circle cx=\"18\" cy=\"18\" r=\"3\" fill=\"#ffffff\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt20-layer');
    layer.appendChild(el('div', 'tt20-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt20-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt20-title-ic', MINI_SVG);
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
      if (card.dataset.tt20) return;
      card.dataset.tt20 = '1';
      card.appendChild(el('div', 'tt20-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
