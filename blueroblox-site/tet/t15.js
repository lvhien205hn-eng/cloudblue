(function () {
  if (document.documentElement.classList.contains('tt15')) return;
  document.documentElement.classList.add('tt15');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><line x1=\"60\" y1=\"150\" x2=\"50\" y2=\"10\" stroke=\"#15803d\" stroke-width=\"7\"/><line x1=\"52\" y1=\"40\" x2=\"54\" y2=\"37\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"55\" y1=\"80\" x2=\"57\" y2=\"77\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"58\" y1=\"120\" x2=\"60\" y2=\"117\" stroke=\"#064e3b\" stroke-width=\"8\"/><path d=\"M42 46 q-24 -10 -34 4 q22 6 34 -4\" fill=\"#f59e0b\" opacity=\"0.85\"/><line x1=\"110\" y1=\"150\" x2=\"100\" y2=\"10\" stroke=\"#15803d\" stroke-width=\"7\"/><line x1=\"102\" y1=\"40\" x2=\"104\" y2=\"37\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"105\" y1=\"80\" x2=\"107\" y2=\"77\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"108\" y1=\"120\" x2=\"110\" y2=\"117\" stroke=\"#064e3b\" stroke-width=\"8\"/><path d=\"M92 46 q-24 -10 -34 4 q22 6 34 -4\" fill=\"#f59e0b\" opacity=\"0.85\"/><line x1=\"150\" y1=\"150\" x2=\"140\" y2=\"10\" stroke=\"#15803d\" stroke-width=\"7\"/><line x1=\"142\" y1=\"40\" x2=\"144\" y2=\"37\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"145\" y1=\"80\" x2=\"147\" y2=\"77\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"148\" y1=\"120\" x2=\"150\" y2=\"117\" stroke=\"#064e3b\" stroke-width=\"8\"/><path d=\"M132 46 q-24 -10 -34 4 q22 6 34 -4\" fill=\"#f59e0b\" opacity=\"0.85\"/><line x1=\"210\" y1=\"150\" x2=\"200\" y2=\"10\" stroke=\"#15803d\" stroke-width=\"7\"/><line x1=\"202\" y1=\"40\" x2=\"204\" y2=\"37\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"205\" y1=\"80\" x2=\"207\" y2=\"77\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"208\" y1=\"120\" x2=\"210\" y2=\"117\" stroke=\"#064e3b\" stroke-width=\"8\"/><path d=\"M192 46 q-24 -10 -34 4 q22 6 34 -4\" fill=\"#f59e0b\" opacity=\"0.85\"/><line x1=\"255\" y1=\"150\" x2=\"245\" y2=\"10\" stroke=\"#15803d\" stroke-width=\"7\"/><line x1=\"247\" y1=\"40\" x2=\"249\" y2=\"37\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"250\" y1=\"80\" x2=\"252\" y2=\"77\" stroke=\"#064e3b\" stroke-width=\"8\"/><line x1=\"253\" y1=\"120\" x2=\"255\" y2=\"117\" stroke=\"#064e3b\" stroke-width=\"8\"/><path d=\"M237 46 q-24 -10 -34 4 q22 6 34 -4\" fill=\"#f59e0b\" opacity=\"0.85\"/></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#14532d\" stroke=\"#fde047\" stroke-width=\"1.6\"/><line x1=\"14\" y1=\"29\" x2=\"17\" y2=\"7\" stroke=\"#fde047\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><line x1=\"22\" y1=\"29\" x2=\"24\" y2=\"9\" stroke=\"#f59e0b\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><path d=\"M15 15 Q9 12 7 16 Q12 18 15 15 Z\" fill=\"#f59e0b\"/><path d=\"M23 18 Q28 15 30 19 Q26 21 23 18 Z\" fill=\"#fde047\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt15-layer');
    layer.appendChild(el('div', 'tt15-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt15-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt15-title-ic', MINI_SVG);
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
      if (card.dataset.tt15) return;
      card.dataset.tt15 = '1';
      card.appendChild(el('div', 'tt15-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
