(function () {
  if (document.documentElement.classList.contains('tt20')) return;
  document.documentElement.classList.add('tt20');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function silkLantern(x, y, rx, ry, col, rim, dl) {
    return '<g class="tt20-lan" style="--dl:' + dl + 's" transform="translate(' + x + ',' + y + ')">' +
      '<line x1="0" y1="-26" x2="0" y2="0" stroke="#fde68a" stroke-width="1.3"/>' +
      '<rect x="' + (-rx * 0.45).toFixed(1) + '" y="-2" width="' + (rx * 0.9).toFixed(1) + '" height="4" rx="1.5" fill="#f5b400"/>' +
      '<ellipse cx="0" cy="' + ry + '" rx="' + rx + '" ry="' + ry + '" fill="' + col + '" stroke="' + rim + '" stroke-width="1.3"/>' +
      '<path d="M0 2 C' + (-rx * 0.55).toFixed(1) + ' ' + (ry * 0.5).toFixed(1) + ' ' + (-rx * 0.55).toFixed(1) + ' ' + (ry * 1.5).toFixed(1) + ' 0 ' + (ry * 2 - 2) +
      ' M0 2 C' + (rx * 0.55).toFixed(1) + ' ' + (ry * 0.5).toFixed(1) + ' ' + (rx * 0.55).toFixed(1) + ' ' + (ry * 1.5).toFixed(1) + ' 0 ' + (ry * 2 - 2) + '" fill="none" stroke="#fef9c3" stroke-width="0.9" opacity="0.55"/>' +
      '<rect x="' + (-rx * 0.4).toFixed(1) + '" y="' + (ry * 2 - 2) + '" width="' + (rx * 0.8).toFixed(1) + '" height="3.5" rx="1.2" fill="#f5b400"/>' +
      '<line x1="0" y1="' + (ry * 2 + 1) + '" x2="0" y2="' + (ry * 2 + 14) + '" stroke="#fde047" stroke-width="1.8"/></g>';
  }
  function topSvg() {
    return '<svg viewBox="0 0 640 106" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 10 Q110 26 210 8 M430 8 Q530 26 640 10" fill="none" stroke="#fde68a" stroke-width="1.6" opacity="0.75"/>' +
      silkLantern(34, 18, 15, 19, '#facc15', '#b45309', -0.2) +
      silkLantern(78, 24, 14, 17, '#f97316', '#9a3412', -1.1) +
      silkLantern(124, 22, 16, 18, '#a855f7', '#581c87', -0.6) +
      silkLantern(168, 16, 13, 16, '#14b8a6', '#115e59', -1.8) +
      silkLantern(476, 18, 14, 17, '#2dd4bf', '#115e59', -0.4) +
      silkLantern(596, 20, 16, 19, '#ef4444', '#7f1d1d', -1.5) +
      '</svg>';
  }
  function riverSvg() {
    return '<svg viewBox="0 0 640 84" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt20-rv" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1e1b4b"/><stop offset="100%" stop-color="#0f172a"/></linearGradient></defs>' +
      '<rect x="0" y="34" width="640" height="50" fill="url(#tt20-rv)"/>' +
      '<line x1="0" y1="34" x2="640" y2="34" stroke="#a855f7" stroke-width="1.4" opacity="0.5"/>' +
      '<!-- Phan chieu den long nhieu mau tren song Hoai -->' +
      '<g stroke-linecap="round" stroke-width="3">' +
      '<line class="tt20-ref" style="--dl:-0.2s" x1="22" y1="46" x2="72" y2="46" stroke="#facc15"/>' +
      '<line class="tt20-ref" style="--dl:-0.9s" x1="68" y1="58" x2="128" y2="58" stroke="#f97316"/>' +
      '<line class="tt20-ref" style="--dl:-1.5s" x1="114" y1="70" x2="174" y2="70" stroke="#a855f7"/>' +
      '<line class="tt20-ref" style="--dl:-0.6s" x1="240" y1="54" x2="310" y2="54" stroke="#2dd4bf"/>' +
      '<line class="tt20-ref" style="--dl:-1.2s" x1="460" y1="48" x2="532" y2="48" stroke="#fb7185"/>' +
      '<line class="tt20-ref" style="--dl:-0.4s" x1="510" y1="62" x2="594" y2="62" stroke="#facc15"/>' +
      '<line class="tt20-ref" style="--dl:-1.7s" x1="360" y1="68" x2="430" y2="68" stroke="#f472b6"/>' +
      '</g>' +
      '<!-- Thuyen go nho troi tren song -->' +
      '<g class="tt20-boat" transform="translate(42,16)">' +
      '<path d="M4 34 Q42 46 92 34 L82 44 Q42 52 14 44 Z" fill="#78350f" stroke="#f59e0b" stroke-width="1.3"/>' +
      '<path d="M28 36 Q48 20 68 36 Z" fill="#92400e" stroke="#fde68a" stroke-width="1"/>' +
      '<circle cx="88" cy="28" r="4" fill="#fde047"/>' +
      '</g></svg>';
  }
  function miniHaSvg(col, rim) {
    return '<svg viewBox="0 0 34 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<line x1="17" y1="0" x2="17" y2="7" stroke="#f59e0b" stroke-width="1.5"/>' +
      '<rect x="11" y="6" width="12" height="3" rx="1" fill="#f5b400"/>' +
      '<ellipse cx="17" cy="20" rx="11" ry="12" fill="' + col + '" stroke="' + rim + '" stroke-width="1.2"/>' +
      '<path d="M17 8 C12 14 12 26 17 32 M17 8 C22 14 22 26 17 32" fill="none" stroke="#fef9c3" stroke-width="0.9" opacity="0.6"/>' +
      '<rect x="12" y="31" width="10" height="3" rx="1" fill="#f5b400"/>' +
      '<line x1="17" y1="34" x2="17" y2="42" stroke="#f59e0b" stroke-width="1.6"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt20-layer');
    layer.appendChild(el('div', 'tt20-top', topSvg()));
    var dl = el('img', 'tt20-dl-img'); dl.src = '/tet/img/denlong.webp?v=1'; dl.alt = '';
    layer.appendChild(dl);
    layer.appendChild(el('div', 'tt20-river', riverSvg()));
    layer.appendChild(el('div', 'tt20-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt20-title-ha', miniHaSvg('#f97316', '#9a3412'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  var pal = [['#f97316', '#9a3412'], ['#a855f7', '#581c87'], ['#14b8a6', '#115e59'], ['#ef4444', '#7f1d1d']];
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt20) return;
      card.dataset.tt20 = '1';
      var c = pal[i % pal.length];
      card.appendChild(el('div', 'tt20-card-ha', miniHaSvg(c[0], c[1])));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
