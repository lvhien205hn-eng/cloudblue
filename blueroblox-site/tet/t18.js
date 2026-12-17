(function () {
  if (document.documentElement.classList.contains('tt18')) return;
  document.documentElement.classList.add('tt18');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M20 20 Q150 50 280 22\" stroke=\"#fde047\" stroke-width=\"2\" fill=\"none\"/><rect x=\"24\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"29\" y1=\"54\" x2=\"29\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"43\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"48\" y1=\"62\" x2=\"48\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"62\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"67\" y1=\"54\" x2=\"67\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"81\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"86\" y1=\"62\" x2=\"86\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"100\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"105\" y1=\"54\" x2=\"105\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"119\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"124\" y1=\"62\" x2=\"124\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"138\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"143\" y1=\"54\" x2=\"143\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"157\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"162\" y1=\"62\" x2=\"162\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"176\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"181\" y1=\"54\" x2=\"181\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"195\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"200\" y1=\"62\" x2=\"200\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"214\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"219\" y1=\"54\" x2=\"219\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"233\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"238\" y1=\"62\" x2=\"238\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"252\" y=\"24\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"257\" y1=\"54\" x2=\"257\" y2=\"64\" stroke=\"#fde047\" stroke-width=\"1\"/><rect x=\"271\" y=\"32\" width=\"10\" height=\"30\" rx=\"3\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><line x1=\"276\" y1=\"62\" x2=\"276\" y2=\"72\" stroke=\"#fde047\" stroke-width=\"1\"/><circle cx=\"90\" cy=\"117\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"169\" cy=\"88\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"124\" cy=\"118\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"151\" cy=\"120\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"178\" cy=\"84\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"185\" cy=\"80\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"262\" cy=\"110\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"96\" cy=\"115\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"89\" cy=\"92\" r=\"2.4\" fill=\"#fde047\"/><circle cx=\"213\" cy=\"110\" r=\"2.4\" fill=\"#fde047\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7f1d1d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"21.5\" y1=\"18.0\" x2=\"28.5\" y2=\"18.0\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"20.5\" x2=\"25.4\" y2=\"25.4\" stroke=\"#ef4444\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"21.5\" x2=\"18.0\" y2=\"28.5\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"20.5\" x2=\"10.6\" y2=\"25.4\" stroke=\"#ef4444\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"14.5\" y1=\"18.0\" x2=\"7.5\" y2=\"18.0\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"15.5\" y1=\"15.5\" x2=\"10.6\" y2=\"10.6\" stroke=\"#ef4444\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"18.0\" y1=\"14.5\" x2=\"18.0\" y2=\"7.5\" stroke=\"#fde047\" stroke-width=\"2\" stroke-linecap=\"round\"/><line x1=\"20.5\" y1=\"15.5\" x2=\"25.4\" y2=\"10.6\" stroke=\"#ef4444\" stroke-width=\"2\" stroke-linecap=\"round\"/><circle cx=\"18\" cy=\"18\" r=\"3\" fill=\"#ffffff\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt18-layer');
    layer.appendChild(el('div', 'tt18-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt18-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt18-title-ic', MINI_SVG);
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
      if (card.dataset.tt18) return;
      card.dataset.tt18 = '1';
      card.appendChild(el('div', 'tt18-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
