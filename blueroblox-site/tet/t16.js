(function () {
  if (document.documentElement.classList.contains('tt16')) return;
  document.documentElement.classList.add('tt16');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><line x1=\"28\" y1=\"23\" x2=\"23\" y2=\"37\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"43\" y1=\"92\" x2=\"38\" y2=\"106\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"86\" y1=\"78\" x2=\"81\" y2=\"92\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"128\" y1=\"54\" x2=\"123\" y2=\"68\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"18\" y1=\"148\" x2=\"13\" y2=\"162\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"81\" y1=\"110\" x2=\"76\" y2=\"124\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"201\" y1=\"130\" x2=\"196\" y2=\"144\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"190\" y1=\"139\" x2=\"185\" y2=\"153\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"227\" y1=\"128\" x2=\"222\" y2=\"142\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"137\" y1=\"9\" x2=\"132\" y2=\"23\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"14\" y1=\"93\" x2=\"9\" y2=\"107\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"238\" y1=\"81\" x2=\"233\" y2=\"95\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"194\" y1=\"108\" x2=\"189\" y2=\"122\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"269\" y1=\"42\" x2=\"264\" y2=\"56\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"286\" y1=\"45\" x2=\"281\" y2=\"59\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"120\" y1=\"59\" x2=\"115\" y2=\"73\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"12\" y1=\"45\" x2=\"7\" y2=\"59\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"166\" y1=\"44\" x2=\"161\" y2=\"58\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"69\" y1=\"130\" x2=\"64\" y2=\"144\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"261\" y1=\"92\" x2=\"256\" y2=\"106\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"263\" y1=\"143\" x2=\"258\" y2=\"157\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"93\" y1=\"114\" x2=\"88\" y2=\"128\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"212\" y1=\"134\" x2=\"207\" y2=\"148\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"186\" y1=\"90\" x2=\"181\" y2=\"104\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"185\" y1=\"114\" x2=\"180\" y2=\"128\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><line x1=\"82\" y1=\"102\" x2=\"77\" y2=\"116\" stroke=\"#475569\" stroke-width=\"1.4\" opacity=\"0.6\"/><g transform=\"translate(150,70)\"><path d=\"M-46 0 A46 46 0 0 1 46 0 Z\" fill=\"#f472b6\" stroke=\"#fcd34d\" stroke-width=\"2\"/><path d=\"M-46 0 q11 10 23 0 q11 10 23 0 q11 10 23 0\" fill=\"none\" stroke=\"#fcd34d\" stroke-width=\"2\"/><line x1=\"0\" y1=\"0\" x2=\"0\" y2=\"52\" stroke=\"#1e293b\" stroke-width=\"2.5\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#334155\" stroke=\"#fcd34d\" stroke-width=\"1.6\"/><line x1=\"14\" y1=\"29\" x2=\"17\" y2=\"7\" stroke=\"#fcd34d\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><line x1=\"22\" y1=\"29\" x2=\"24\" y2=\"9\" stroke=\"#f472b6\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><path d=\"M15 15 Q9 12 7 16 Q12 18 15 15 Z\" fill=\"#f472b6\"/><path d=\"M23 18 Q28 15 30 19 Q26 21 23 18 Z\" fill=\"#fcd34d\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt16-layer');
    layer.appendChild(el('div', 'tt16-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt16-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt16-title-ic', MINI_SVG);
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
      if (card.dataset.tt16) return;
      card.dataset.tt16 = '1';
      card.appendChild(el('div', 'tt16-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
