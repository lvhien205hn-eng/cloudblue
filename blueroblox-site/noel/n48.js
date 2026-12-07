(function () {
  if (document.documentElement.classList.contains('nn48')) return;
  document.documentElement.classList.add('nn48');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Wide twin-loop 3D satin red bow that frames the top edge cleanly around the centered .hot badge
  function topCardBowSvg(uid) {
    return (
      '<svg viewBox="0 0 136 52" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn48-br-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="40%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn48-bg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Flowing forked satin tails left & right -->' +
      '<path d="M52 26 C34 34 22 42 12 50 L24 44 L30 51 C38 43 46 35 56 30 Z" fill="url(#nn48-br-' + uid + ')" stroke="url(#nn48-bg-' + uid + ')" stroke-width="1.4"/>' +
      '<path d="M84 26 C102 34 114 42 124 50 L112 44 L106 51 C98 43 90 35 80 30 Z" fill="url(#nn48-br-' + uid + ')" stroke="url(#nn48-bg-' + uid + ')" stroke-width="1.4"/>' +
      '<!-- Grand sculpted red loops spreading wide on both sides of the card top -->' +
      '<path d="M56 26 C26 4 2 8 6 24 C10 38 38 36 56 28 Z" fill="url(#nn48-br-' + uid + ')" stroke="url(#nn48-bg-' + uid + ')" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M52 26 C32 16 18 18 20 24 C22 30 38 29 52 27 Z" fill="#7f1d1d" opacity="0.4"/>' +
      '<path d="M80 26 C110 4 134 8 130 24 C126 38 98 36 80 28 Z" fill="url(#nn48-br-' + uid + ')" stroke="url(#nn48-bg-' + uid + ')" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M84 26 C104 16 118 18 116 24 C114 30 98 29 84 27 Z" fill="#7f1d1d" opacity="0.4"/>' +
      '<!-- Connecting ribbon bridge tucked behind badge -->' +
      '<rect x="52" y="20" width="32" height="12" rx="5" fill="#c8102e" stroke="url(#nn48-bg-' + uid + ')" stroke-width="1.5"/>' +
      '</svg>'
    );
  }

  function miniOpenGiftSvg() {
    return (
      '<svg viewBox="0 0 46 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="8" y="21" width="30" height="22" rx="3" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="20" y="21" width="6" height="22" fill="#fde047"/>' +
      '<rect x="8" y="30" width="30" height="5" fill="#fde047"/>' +
      '<g transform="rotate(-18 8 21)">' +
      '<rect x="5" y="12" width="36" height="8" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="20" y="12" width="6" height="8" fill="#fde047"/>' +
      '</g>' +
      '<path d="M24 3 L26 9 L32 11 L26 13 L24 19 L22 13 L16 11 L22 9 Z" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Giant red gift box popping open with radiant golden light & stars
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn48-win-layer');
    layer.appendChild(el('div', 'nn48-open-box',
      '<svg viewBox="0 0 640 150" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn48-boxr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn48-gld" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn48-beam" x1="0" y1="1" x2="0" y2="0">' +
      '<stop offset="0%" stop-color="#fde047" stop-opacity="0.72"/><stop offset="100%" stop-color="#fde047" stop-opacity="0"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Warm golden magic rays shooting up from the open box -->' +
      '<polygon points="60,82 14,0 185,0 165,82" fill="url(#nn48-beam)"/>' +
      '<polygon points="468,82 440,0 626,0 584,82" fill="url(#nn48-beam)"/>' +
      '<!-- Left Giant Open Red Gift Box -->' +
      '<g transform="translate(22,42)">' +
      '<rect x="8" y="42" width="132" height="68" rx="6" fill="url(#nn48-boxr)" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="8" y="42" width="132" height="10" fill="#580716" opacity="0.4"/>' +
      '<rect x="64" y="42" width="20" height="68" fill="url(#nn48-gld)"/>' +
      '<rect x="8" y="72" width="132" height="12" fill="url(#nn48-gld)"/>' +
      '<!-- Tilted Open Lid with Gold Bow -->' +
      '<g class="nn48-open-lid">' +
      '<rect x="2" y="24" width="144" height="20" rx="5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="64" y="24" width="20" height="20" fill="url(#nn48-gld)"/>' +
      '<path d="M74 24 C50 2 34 14 58 24 Z M74 24 C98 2 114 14 90 24 Z" fill="url(#nn48-gld)" stroke="#92400e" stroke-width="1.2"/>' +
      '<circle cx="74" cy="24" r="6" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '</g>' +
      '</g>' +
      '<!-- Right Giant Open Wine-Red Gift Box -->' +
      '<g transform="translate(476,46)">' +
      '<rect x="8" y="40" width="128" height="66" rx="6" fill="#9f1239" stroke="#580716" stroke-width="1.8"/>' +
      '<rect x="62" y="40" width="20" height="66" fill="url(#nn48-gld)"/>' +
      '<rect x="8" y="70" width="128" height="12" fill="url(#nn48-gld)"/>' +
      '<g transform="rotate(18 134 40)">' +
      '<rect x="2" y="22" width="140" height="19" rx="5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="62" y="22" width="20" height="19" fill="url(#nn48-gld)"/>' +
      '<path d="M72 22 C50 2 36 13 58 22 Z M72 22 C94 2 108 13 86 22 Z" fill="url(#nn48-gld)" stroke="#92400e" stroke-width="1.2"/>' +
      '</g>' +
      '</g>' +
      '<!-- Bottom crimson satin ribbon sill -->' +
      '<rect x="0" y="136" width="640" height="14" fill="#c8102e"/>' +
      '<line x1="0" y1="136" x2="640" y2="136" stroke="#fde68a" stroke-width="2.2"/>' +
      '</svg>'
    ));
    [
      [14, 16, 18, 2.8, -0.3], [26, 8, 14, 3.2, -1.2], [74, 10, 16, 2.9, -0.8],
      [88, 18, 18, 3.0, -1.6], [8, 42, 14, 2.6, -1.0], [90, 44, 15, 2.7, -0.4]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn48-burst-star' + (i >= 4 ? ' nn48-mob-hide' : ''),
        '<svg viewBox="0 0 22 22" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M11 1 L13.5 8.5 L21 11 L13.5 13.5 L11 21 L8.5 13.5 L1 11 L8.5 8.5 Z" fill="' + (i % 2 ? '#ef4444' : '#fde047') + '" stroke="#92400e" stroke-width="0.9"/></svg>'
      );
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.width = s[2] + 'px';
      sp.style.height = s[2] + 'px';
      sp.style.setProperty('--d', s[3] + 's');
      sp.style.setProperty('--dl', s[4] + 's');
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }

  // 2. #cat-title mini open gift box + MutationObserver
  var titleBox = el('span', 'nn48-title-box', miniOpenGiftSvg());
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleBox.parentNode !== ct) ct.appendChild(titleBox);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop backdrop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn48-shop-layer'), shop.firstChild);
  }

  // 4. Product cards (#grid > article): wrapped like gift boxes (cross ribbons strictly over .thumb zone + big red bow atop)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn48) return;
      card.dataset.nn48 = '1';

      var wrap = el('div', 'nn48-card-wrap');
      wrap.appendChild(el('div', 'nn48-rib-h'));
      wrap.appendChild(el('div', 'nn48-rib-v'));
      card.appendChild(wrap);

      var thumb = card.querySelector('.thumb');
      if (thumb && !thumb.querySelector('.nn48-thumb-cross')) {
        thumb.appendChild(el('div', 'nn48-thumb-cross'));
      }

      var bow = el('div', 'nn48-top-bow', topCardBowSvg('c' + idx));
      bow.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(bow);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
