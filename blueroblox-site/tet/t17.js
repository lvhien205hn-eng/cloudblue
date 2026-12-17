(function () {
  if (document.documentElement.classList.contains('tt17')) return;
  document.documentElement.classList.add('tt17');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function crackerStringSvg(uid, count) {
    var tubes = '';
    for (var i = 0; i < count; i++) {
      var y = 62 + i * 16;
      var left = (i % 2 === 0);
      var x = left ? 10 : 34;
      var ang = left ? -26 : 26;
      tubes += '<g transform="translate(' + x + ',' + y + ') rotate(' + ang + ')">' +
        '<rect x="0" y="0" width="22" height="9.5" rx="2.5" fill="url(#tt17-r-' + uid + ')" stroke="#7f1d1d" stroke-width="0.9"/>' +
        '<rect x="0" y="0" width="3.5" height="9.5" rx="1" fill="#fbbf24"/>' +
        '<rect x="18.5" y="0" width="3.5" height="9.5" rx="1" fill="#fbbf24"/>' +
        '<rect x="5" y="2" width="12" height="2" rx="1" fill="#fca5a5" opacity="0.45"/></g>';
    }
    var botY = 66 + count * 16;
    return '<svg viewBox="0 0 68 ' + (botY + 26) + '" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt17-r-' + uid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f87171"/><stop offset="48%" stop-color="#dc2626"/><stop offset="100%" stop-color="#7f1d1d"/></linearGradient></defs>' +
      '<!-- Nut may man do -->' +
      '<line x1="34" y1="0" x2="34" y2="14" stroke="#fbbf24" stroke-width="2"/>' +
      '<g transform="translate(34,34) rotate(45)">' +
      '<rect x="-15" y="-15" width="30" height="30" rx="5" fill="#dc2626" stroke="#fbbf24" stroke-width="2.2"/>' +
      '<rect x="-9" y="-9" width="18" height="18" rx="3" fill="none" stroke="#fde68a" stroke-width="1.3"/></g>' +
      '<text x="34" y="39" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="11.5" font-weight="900" fill="#fef08a">Lộc</text>' +
      '<line x1="34" y1="54" x2="34" y2="' + botY + '" stroke="#fbbf24" stroke-width="2.2"/>' +
      tubes +
      '<path d="M31 ' + botY + ' L28 ' + (botY + 20) + ' M34 ' + botY + ' L34 ' + (botY + 22) + ' M37 ' + botY + ' L40 ' + (botY + 20) + '" stroke="#fbbf24" stroke-width="1.8" stroke-linecap="round"/></svg>';
  }
  function scrapsSvg() {
    var pcs = [[28,22,12],[54,18,-18],[88,24,25],[130,20,-10],[182,25,16],[460,22,-14],[504,26,22],[548,18,-26],[592,24,14],[614,20,-8]];
    var s = pcs.map(function (p, i) {
      return '<rect x="' + p[0] + '" y="' + p[1] + '" width="10" height="6" rx="1.5" transform="rotate(' + p[2] + ' ' + p[0] + ' ' + p[1] + ')" fill="' + (i % 3 === 0 ? '#fbbf24' : '#ef4444') + '" opacity="0.85"/>';
    }).join('');
    return '<svg viewBox="0 0 640 34" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' + s + '</svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt17-layer');
    layer.appendChild(el('div', 'tt17-fc tt17-fc-l', crackerStringSvg('l', 8)));
    layer.appendChild(el('div', 'tt17-fc tt17-fc-r', crackerStringSvg('r', 9)));
    layer.appendChild(el('div', 'tt17-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt17-scraps', scrapsSvg()));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt17-title-fc', crackerStringSvg('ttl', 4));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt17) return;
      card.dataset.tt17 = '1';
      card.appendChild(el('div', 'tt17-card-fc', crackerStringSvg('c' + i, 4)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
