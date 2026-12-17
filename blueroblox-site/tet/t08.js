(function () {
  if (document.documentElement.classList.contains('tt08')) return;
  document.documentElement.classList.add('tt08');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"6\" y=\"70\" width=\"48\" height=\"64\" fill=\"#fb7185\" opacity=\"0.9\"/><path d=\"M0 70 L30 48 L60 70 Z\" fill=\"#4c0519\" opacity=\"0.8\"/><rect x=\"22\" y=\"96\" width=\"16\" height=\"38\" fill=\"#fcd34d\" opacity=\"0.7\"/><rect x=\"68\" y=\"70\" width=\"48\" height=\"64\" fill=\"#fcd34d\" opacity=\"0.9\"/><path d=\"M62 70 L92 48 L122 70 Z\" fill=\"#4c0519\" opacity=\"0.8\"/><rect x=\"84\" y=\"96\" width=\"16\" height=\"38\" fill=\"#fcd34d\" opacity=\"0.7\"/><rect x=\"130\" y=\"70\" width=\"48\" height=\"64\" fill=\"#be123c\" opacity=\"0.9\"/><path d=\"M124 70 L154 48 L184 70 Z\" fill=\"#4c0519\" opacity=\"0.8\"/><rect x=\"146\" y=\"96\" width=\"16\" height=\"38\" fill=\"#fcd34d\" opacity=\"0.7\"/><rect x=\"192\" y=\"70\" width=\"48\" height=\"64\" fill=\"#d97706\" opacity=\"0.9\"/><path d=\"M186 70 L216 48 L246 70 Z\" fill=\"#4c0519\" opacity=\"0.8\"/><rect x=\"208\" y=\"96\" width=\"16\" height=\"38\" fill=\"#fcd34d\" opacity=\"0.7\"/><rect x=\"254\" y=\"70\" width=\"48\" height=\"64\" fill=\"#fb7185\" opacity=\"0.9\"/><path d=\"M248 70 L278 48 L308 70 Z\" fill=\"#4c0519\" opacity=\"0.8\"/><rect x=\"270\" y=\"96\" width=\"16\" height=\"38\" fill=\"#fcd34d\" opacity=\"0.7\"/><ellipse cx=\"49.5\" cy=\"34.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fb7185\" transform=\"rotate(0 49.5 34.0)\"/><ellipse cx=\"42.9\" cy=\"43.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fb7185\" transform=\"rotate(72 42.9 43.0)\"/><ellipse cx=\"32.3\" cy=\"39.6\" rx=\"6.2\" ry=\"4.6\" fill=\"#fb7185\" transform=\"rotate(144 32.3 39.6)\"/><ellipse cx=\"32.3\" cy=\"28.4\" rx=\"6.2\" ry=\"4.6\" fill=\"#fb7185\" transform=\"rotate(216 32.3 28.4)\"/><ellipse cx=\"42.9\" cy=\"25.0\" rx=\"6.2\" ry=\"4.6\" fill=\"#fb7185\" transform=\"rotate(288 42.9 25.0)\"/><circle cx=\"40\" cy=\"34\" r=\"3.3\" fill=\"#fcd34d\"/><ellipse cx=\"161.4\" cy=\"26.0\" rx=\"7.4\" ry=\"5.5\" fill=\"#fb7185\" transform=\"rotate(0 161.4 26.0)\"/><ellipse cx=\"153.5\" cy=\"36.8\" rx=\"7.4\" ry=\"5.5\" fill=\"#fb7185\" transform=\"rotate(72 153.5 36.8)\"/><ellipse cx=\"140.8\" cy=\"32.7\" rx=\"7.4\" ry=\"5.5\" fill=\"#fb7185\" transform=\"rotate(144 140.8 32.7)\"/><ellipse cx=\"140.8\" cy=\"19.3\" rx=\"7.4\" ry=\"5.5\" fill=\"#fb7185\" transform=\"rotate(216 140.8 19.3)\"/><ellipse cx=\"153.5\" cy=\"15.2\" rx=\"7.4\" ry=\"5.5\" fill=\"#fb7185\" transform=\"rotate(288 153.5 15.2)\"/><circle cx=\"150\" cy=\"26\" r=\"4.0\" fill=\"#fcd34d\"/><ellipse cx=\"260.4\" cy=\"32.0\" rx=\"6.8\" ry=\"5.1\" fill=\"#fb7185\" transform=\"rotate(0 260.4 32.0)\"/><ellipse cx=\"253.2\" cy=\"41.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#fb7185\" transform=\"rotate(72 253.2 41.9)\"/><ellipse cx=\"241.5\" cy=\"38.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#fb7185\" transform=\"rotate(144 241.5 38.1)\"/><ellipse cx=\"241.5\" cy=\"25.9\" rx=\"6.8\" ry=\"5.1\" fill=\"#fb7185\" transform=\"rotate(216 241.5 25.9)\"/><ellipse cx=\"253.2\" cy=\"22.1\" rx=\"6.8\" ry=\"5.1\" fill=\"#fb7185\" transform=\"rotate(288 253.2 22.1)\"/><circle cx=\"250\" cy=\"32\" r=\"3.6\" fill=\"#fcd34d\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#9f1239\" stroke=\"#fcd34d\" stroke-width=\"1.6\"/><ellipse cx=\"24.4\" cy=\"18.0\" rx=\"4.4\" ry=\"3.3\" fill=\"#fb7185\" transform=\"rotate(0 24.4 18.0)\"/><ellipse cx=\"20.0\" cy=\"24.1\" rx=\"4.4\" ry=\"3.3\" fill=\"#fb7185\" transform=\"rotate(72 20.0 24.1)\"/><ellipse cx=\"12.8\" cy=\"21.8\" rx=\"4.4\" ry=\"3.3\" fill=\"#fb7185\" transform=\"rotate(144 12.8 21.8)\"/><ellipse cx=\"12.8\" cy=\"14.2\" rx=\"4.4\" ry=\"3.3\" fill=\"#fb7185\" transform=\"rotate(216 12.8 14.2)\"/><ellipse cx=\"20.0\" cy=\"11.9\" rx=\"4.4\" ry=\"3.3\" fill=\"#fb7185\" transform=\"rotate(288 20.0 11.9)\"/><circle cx=\"18\" cy=\"18\" r=\"2.6\" fill=\"#fcd34d\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt08-layer');
    layer.appendChild(el('div', 'tt08-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt08-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt08-title-ic', MINI_SVG);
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
      if (card.dataset.tt08) return;
      card.dataset.tt08 = '1';
      card.appendChild(el('div', 'tt08-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
