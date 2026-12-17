(function () {
  if (document.documentElement.classList.contains('tt01')) return;
  document.documentElement.classList.add('tt01');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function maiSvg(uid) {
    return '<svg viewBox="0 0 40 40" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt01-p-' + uid + '" cx="35%" cy="35%" r="70%"><stop offset="0%" stop-color="#fef9c3"/><stop offset="55%" stop-color="#facc15"/><stop offset="100%" stop-color="#d97706"/></radialGradient></defs>' +
      '<g transform="translate(20,20)">' +
      '<ellipse cx="0" cy="-9" rx="6.2" ry="8.2" fill="url(#tt01-p-' + uid + ')" stroke="#b45309" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6.2" ry="8.2" transform="rotate(72)" fill="url(#tt01-p-' + uid + ')" stroke="#b45309" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6.2" ry="8.2" transform="rotate(144)" fill="url(#tt01-p-' + uid + ')" stroke="#b45309" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6.2" ry="8.2" transform="rotate(216)" fill="url(#tt01-p-' + uid + ')" stroke="#b45309" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6.2" ry="8.2" transform="rotate(288)" fill="url(#tt01-p-' + uid + ')" stroke="#b45309" stroke-width="0.9"/>' +
      '<circle cx="0" cy="0" r="4.2" fill="#dc2626" stroke="#fef08a" stroke-width="1"/>' +
      '<circle cx="-1.5" cy="-1.5" r="1" fill="#fde047"/><circle cx="1.8" cy="-1" r="1" fill="#fde047"/><circle cx="0.2" cy="1.8" r="1" fill="#fde047"/>' +
      '</g></svg>';
  }
  function cloudsSvg() {
    var cloud = function (x, y, s, cls) {
      return '<g class="' + cls + '" transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
        '<path d="M12 40 C2 40 2 24 16 24 C18 10 38 6 48 16 C56 6 80 8 84 22 C98 20 104 38 90 40 Z" fill="url(#tt01-cg)" stroke="#fde68a" stroke-width="1.8"/>' +
        '<path d="M24 32 C16 32 16 22 26 22 C32 22 33 29 28 30 M50 28 C44 20 56 14 64 22 C69 27 64 34 57 32 M78 33 C84 28 89 30 87 35" fill="none" stroke="#b45309" stroke-width="1.7" stroke-linecap="round"/>' +
        '<path d="M10 35 C-2 36 -8 32 -14 36 M94 34 C106 34 112 30 118 35" fill="none" stroke="#fde047" stroke-width="1.8" stroke-linecap="round" opacity="0.85"/>' +
        '</g>';
    };
    return '<svg viewBox="0 0 640 92" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt01-cg" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="55%" stop-color="#f5b400"/><stop offset="100%" stop-color="#d97706"/></linearGradient></defs>' +
      cloud(24, 24, 1.05, 'tt01-cl-a') + cloud(265, 34, 0.9, 'tt01-cl-b') + cloud(500, 20, 1.08, 'tt01-cl-c') + '</svg>';
  }
  function ribbonSvg() {
    return '<svg viewBox="0 0 380 46" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt01-rb" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#e11d2e"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#881337"/></linearGradient></defs>' +
      '<path d="M22 10 L4 14 L14 23 L4 34 L26 34 Z" fill="#991b1b" stroke="#f5b400" stroke-width="1.3"/>' +
      '<path d="M358 10 L376 14 L366 23 L376 34 L354 34 Z" fill="#991b1b" stroke="#f5b400" stroke-width="1.3"/>' +
      '<rect x="22" y="6" width="336" height="32" rx="16" fill="url(#tt01-rb)" stroke="#f5b400" stroke-width="2.2"/>' +
      '<rect x="27" y="10" width="326" height="24" rx="12" fill="none" stroke="#fde68a" stroke-width="0.9" stroke-dasharray="4 3" opacity="0.75"/>' +
      '<text x="190" y="27.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="16" font-weight="800" fill="#fef08a" stroke="#7f1d1d" stroke-width="1.6" paint-order="stroke">Chúc Mừng Năm Mới 2027</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt01-layer');
    var ml = el('img', 'tt01-mai tt01-mai-l'); ml.src = '/tet/img/mai.webp?v=1'; ml.alt = '';
    var mr = el('img', 'tt01-mai tt01-mai-r'); mr.src = '/tet/img/mai.webp?v=1'; mr.alt = '';
    layer.appendChild(ml); layer.appendChild(mr);
    layer.appendChild(el('div', 'tt01-clouds', cloudsSvg()));
    layer.appendChild(el('div', 'tt01-ribbon', ribbonSvg()));
    layer.appendChild(el('div', 'tt01-hny', 'Happy New Year 2027'));
    [[8, 52, 12, -0.2], [91, 48, 12, -1.1], [15, 72, 9, -2.0], [85, 70, 9, -0.7]].forEach(function (p) {
      var sp = el('div', 'tt01-sp', '<svg viewBox="-10 -10 20 20" width="' + p[2] + '" height="' + p[2] + '"><path d="M0-10 C1-3 3-1 10 0 C3 1 1 3 0 10 C-1 3-3 1-10 0 C-3-1-1-3 0-10Z" fill="#fef9c3"/></svg>');
      sp.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + p[3] + 's';
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt01-title-mai', maiSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt01) return;
      card.dataset.tt01 = '1';
      card.appendChild(el('div', 'tt01-card-mai', maiSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
