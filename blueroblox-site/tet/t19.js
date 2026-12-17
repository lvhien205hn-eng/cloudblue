(function () {
  if (document.documentElement.classList.contains('tt19')) return;
  document.documentElement.classList.add('tt19');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function waterSvg() {
    return '<svg viewBox="0 0 640 96" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt19-w1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2dd4bf" stop-opacity="0.65"/><stop offset="100%" stop-color="#0f766e"/></linearGradient></defs>' +
      '<path d="M0 96 V52 Q80 34 160 52 Q240 70 320 52 Q400 34 480 52 Q560 70 640 50 V96 Z" fill="url(#tt19-w1)"/>' +
      '<path d="M24 68 Q72 58 120 68 M220 74 Q280 64 340 74 M440 68 Q500 58 560 68" fill="none" stroke="#99f6e4" stroke-width="2" stroke-linecap="round" opacity="0.7"/>' +
      '<!-- Hoa sen hong & la sen ben trai -->' +
      '<g transform="translate(36,44)">' +
      '<ellipse cx="44" cy="34" rx="34" ry="9" fill="#15803d" stroke="#14532d" stroke-width="1.2"/>' +
      '<path d="M44 32 C34 12 36 4 44 0 C52 4 54 12 44 32 Z" fill="#f472b6" stroke="#be185d" stroke-width="1.1"/>' +
      '<path d="M44 32 C26 16 20 12 18 16 C22 24 32 30 44 32 Z" fill="#f9a8d4" stroke="#be185d" stroke-width="1.1"/>' +
      '<path d="M44 32 C62 16 68 12 70 16 C66 24 56 30 44 32 Z" fill="#f9a8d4" stroke="#be185d" stroke-width="1.1"/>' +
      '<path d="M44 32 C30 10 26 8 28 14 C32 22 38 28 44 32 Z" fill="#fbcfe8" stroke="#be185d" stroke-width="1"/>' +
      '<path d="M44 32 C58 10 62 8 60 14 C56 22 50 28 44 32 Z" fill="#fbcfe8" stroke="#be185d" stroke-width="1"/>' +
      '<circle cx="44" cy="24" r="4" fill="#fde047"/></g>' +
      '<!-- Bot nuoc lap lanh -->' +
      '<circle class="tt19-bub" style="--dl:-0.3s" cx="152" cy="52" r="4" fill="#ccfbf1"/>' +
      '<circle class="tt19-bub" style="--dl:-1.4s" cx="174" cy="40" r="2.8" fill="#fef08a"/>' +
      '<circle class="tt19-bub" style="--dl:-0.9s" cx="468" cy="46" r="3.6" fill="#ccfbf1"/></svg>';
  }
  function koi(uid, cls, x, y, s, rot) {
    return '<g transform="translate(' + x + ',' + y + ') rotate(' + rot + ') scale(' + s + ')"><g class="' + cls + '">' +
      '<!-- Vay duoi mem -->' +
      '<path d="M72 28 C92 14 108 16 112 26 C100 30 98 34 110 44 C98 48 84 42 72 34 Z" fill="url(#tt19-f-' + uid + ')" stroke="#9a3412" stroke-width="1.1"/>' +
      '<!-- Vay lung & vay bung -->' +
      '<path d="M36 16 C48 4 64 8 68 22 Z" fill="#fde047" opacity="0.85"/>' +
      '<path d="M36 40 C44 52 56 50 60 40 Z" fill="#fb923c" opacity="0.9"/>' +
      '<!-- Than ca chep vang do -->' +
      '<path d="M8 28 C14 14 48 12 76 28 C48 46 14 42 8 28 Z" fill="url(#tt19-k-' + uid + ')" stroke="#9a3412" stroke-width="1.4"/>' +
      '<!-- Vay ca -->' +
      '<path d="M32 22 Q37 28 32 34 M44 20 Q49 28 44 36 M56 22 Q61 28 56 34" fill="none" stroke="#fef08a" stroke-width="1.2" opacity="0.7"/>' +
      '<!-- Rau & mat ca chep -->' +
      '<path d="M8 28 Q0 24 -2 18 M8 30 Q0 34 -2 40" fill="none" stroke="#fde047" stroke-width="1.3" stroke-linecap="round"/>' +
      '<circle cx="19" cy="25" r="2.6" fill="#0f172a"/><circle cx="18.2" cy="24.2" r="0.9" fill="#ffffff"/>' +
      '</g></g>';
  }
  function koiWrapSvg() {
    return '<svg viewBox="0 0 210 156" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt19-k-a" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef08a"/><stop offset="45%" stop-color="#f97316"/><stop offset="100%" stop-color="#dc2626"/></linearGradient>' +
      '<linearGradient id="tt19-f-a" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#fde047"/></linearGradient>' +
      '<linearGradient id="tt19-k-b" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="52%" stop-color="#f5b400"/><stop offset="100%" stop-color="#ea580c"/></linearGradient>' +
      '<linearGradient id="tt19-f-b" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#f97316"/><stop offset="100%" stop-color="#fef08a"/></linearGradient></defs>' +
      '<!-- May trang cat tuong duoi ca -->' +
      '<path d="M24 134 C8 134 8 112 26 110 C34 94 64 94 78 106 C92 94 128 96 138 112 C158 110 166 132 148 134 Z" fill="#e0f2fe" opacity="0.72"/>' +
      koi('a', 'tt19-koi-a', 26, 20, 1.05, -24) +
      koi('b', 'tt19-koi-b', 82, 74, 0.92, -16) + '</svg>';
  }
  function miniLotusSvg() {
    return '<svg viewBox="0 0 42 32" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M21 28 C14 14 16 6 21 2 C26 6 28 14 21 28 Z" fill="#f472b6" stroke="#be185d" stroke-width="1.2"/>' +
      '<path d="M21 28 C8 18 4 14 3 18 C6 24 13 28 21 28 Z" fill="#f9a8d4" stroke="#be185d" stroke-width="1.1"/>' +
      '<path d="M21 28 C34 18 38 14 39 18 C36 24 29 28 21 28 Z" fill="#f9a8d4" stroke="#be185d" stroke-width="1.1"/>' +
      '<circle cx="21" cy="22" r="3.2" fill="#fde047"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt19-layer');
    layer.appendChild(el('div', 'tt19-water', waterSvg()));
    layer.appendChild(el('div', 'tt19-koi-wrap', koiWrapSvg()));
    layer.appendChild(el('div', 'tt19-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt19-title-lt', miniLotusSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt19) return;
      card.dataset.tt19 = '1';
      card.appendChild(el('div', 'tt19-card-lt', miniLotusSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
