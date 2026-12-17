(function () {
  if (document.documentElement.classList.contains('tt27')) return;
  document.documentElement.classList.add('tt27');
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  var MOTIF_SVG = "<svg viewBox=\"0 0 300 150\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(183,56) scale(0.9338041451673282)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(227,112) scale(1.0241026276996728)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(213,107) scale(1.0150462484994378)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(31,83) scale(0.9491813553460726)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(87,107) scale(0.623333964164594)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(64,38) scale(0.7673070100030382)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(246,55) scale(0.7713410626701444)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(50,97) scale(0.712198821499209)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(211,51) scale(0.7836679747385313)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(70,122) scale(0.7752467902140461)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g><g transform=\"translate(219,33) scale(0.6624453382795064)\"><circle r=\"16\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"2\"/><rect x=\"-5\" y=\"-5\" width=\"10\" height=\"10\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.4\"/></g></svg>";
  var MINI_SVG = "<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#7c2d12\" stroke=\"#fde047\" stroke-width=\"1.6\"/><circle cx=\"18\" cy=\"18\" r=\"10\" fill=\"#fde047\" stroke=\"#431407\" stroke-width=\"1.5\"/><rect x=\"14.5\" y=\"14.5\" width=\"7\" height=\"7\" fill=\"#9a3412\" stroke=\"#431407\" stroke-width=\"1.2\"/></svg>";
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt27-layer');
    layer.appendChild(el('div', 'tt27-motif', MOTIF_SVG));
    layer.appendChild(el('div', 'tt27-hny', 'Chúc Mừng Năm Mới 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt27-title-ic', MINI_SVG);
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
      if (card.dataset.tt27) return;
      card.dataset.tt27 = '1';
      card.appendChild(el('div', 'tt27-card-ic', MINI_SVG));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decCards).observe(g, { childList: true });
  }
})();
