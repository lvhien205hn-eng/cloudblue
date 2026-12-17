(function () {
  if (document.documentElement.classList.contains('tt33')) return;
  document.documentElement.classList.add('tt33');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"0\" y=\"0\" width=\"300\" height=\"150\" fill=\"none\"/><line x1=\"150\" y1=\"140\" x2=\"38.5\" y2=\"39.6\" stroke=\"#dc2626\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"61.8\" y2=\"18.6\" stroke=\"#fbbf24\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"89.0\" y2=\"3.0\" stroke=\"#dc2626\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"118.8\" y2=\"-6.7\" stroke=\"#fbbf24\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"150.0\" y2=\"-10.0\" stroke=\"#dc2626\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"181.2\" y2=\"-6.7\" stroke=\"#fbbf24\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"211.0\" y2=\"3.0\" stroke=\"#dc2626\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"238.2\" y2=\"18.6\" stroke=\"#fbbf24\" stroke-width=\"6\" opacity=\"0.8\"/><line x1=\"150\" y1=\"140\" x2=\"261.5\" y2=\"39.6\" stroke=\"#dc2626\" stroke-width=\"6\" opacity=\"0.8\"/><circle cx=\"150\" cy=\"140\" r=\"16\" fill=\"#dc2626\" stroke=\"#fbbf24\" stroke-width=\"3\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fbbf24\" stroke-width=\"1.6\"/><line x1=\"21.5\" y1=\"18.0\" x2=\"28.5\" y2=\"18.0\" stroke=\"#fbbf24\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"20.5\" x2=\"25.4\" y2=\"25.4\" stroke=\"#dc2626\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"21.5\" x2=\"18.0\" y2=\"28.5\" stroke=\"#fbbf24\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"20.5\" x2=\"10.6\" y2=\"25.4\" stroke=\"#dc2626\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"14.5\" y1=\"18.0\" x2=\"7.5\" y2=\"18.0\" stroke=\"#fbbf24\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"15.5\" x2=\"10.6\" y2=\"10.6\" stroke=\"#dc2626\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"14.5\" x2=\"18.0\" y2=\"7.5\" stroke=\"#fbbf24\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"15.5\" x2=\"25.4\" y2=\"10.6\" stroke=\"#dc2626\" stroke-width=\"2\" stroke-linecap=\"round\"/><circle cx=\"18\" cy=\"18\" r=\"3\" fill=\"#ffffff\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt33-layer');
    layer.appendChild(el('div', 'tt33-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt33-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt33-title-ic', MINI_SVG);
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
      if (card.dataset.tt33) return;
      card.dataset.tt33 = '1';
      card.appendChild(el('div', 'tt33-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
