(function () {
  if (document.documentElement.classList.contains('nn65')) return;
  document.documentElement.classList.add('nn65');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function frostCornerSvg(uid) {
    return (
      '<svg viewBox="0 0 132 118" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn65-fg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.92"/>' +
      '<stop offset="55%" stop-color="#bae6fd" stop-opacity="0.55"/>' +
      '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 0 L124 0 Q82 28 52 46 Q28 74 0 112 Z" fill="url(#nn65-fg-' + uid + ')"/>' +
      '<!-- Delicate ice-fern tendrils & crystals -->' +
      '<g fill="none" stroke="#ffffff" stroke-linecap="round" opacity="0.92">' +
      '<path d="M4 4 C28 14 52 20 88 12" stroke-width="2.2"/>' +
      '<path d="M30 14 C40 6 50 4 58 6 M52 16 C60 22 68 28 72 34" stroke-width="1.5"/>' +
      '<path d="M4 4 C14 34 18 60 12 96" stroke-width="2.2"/>' +
      '<path d="M12 34 C22 40 30 48 34 56 M14 60 C24 64 30 72 32 78" stroke-width="1.5"/>' +
      '<path d="M8 8 C28 28 44 44 64 60" stroke-width="1.6"/>' +
      '</g>' +
      '<!-- Tiny crystalline snowflake -->' +
      '<g transform="translate(36,34)" stroke="#e0f2fe" stroke-width="1.4" stroke-linecap="round">' +
      '<line x1="-10" y1="0" x2="10" y2="0"/><line x1="0" y1="-10" x2="0" y2="10"/>' +
      '<line x1="-7" y1="-7" x2="7" y2="7"/><line x1="7" y1="-7" x2="-7" y2="7"/>' +
      '<circle cx="0" cy="0" r="2.2" fill="#ffffff" stroke="none"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function iciclesSvg() {
    return (
      '<svg viewBox="0 0 640 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn65-ic" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>' +
      '<stop offset="65%" stop-color="#bae6fd" stop-opacity="0.82"/>' +
      '<stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.25"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 0 L640 0 L640 12 Q615 30 604 12 Q582 38 570 11 Q544 26 530 12 Q498 40 484 11 Q452 24 438 11 Q408 34 394 12 Q364 26 350 10 Q320 42 306 11 Q274 28 260 11 Q230 36 216 11 Q186 24 172 11 Q142 38 128 11 Q96 26 82 11 Q50 34 36 12 Q18 24 0 12 Z" fill="url(#nn65-ic)"/>' +
      '</svg>'
    );
  }

  function goldenBellsSvg(uid) {
    return (
      '<svg viewBox="0 0 156 138" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn65-gld-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fffbeb"/><stop offset="35%" stop-color="#fde047"/>' +
      '<stop offset="72%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#92400e"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn65-bow-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<g class="nn65-bells-swing">' +
      '<!-- Evergreen pine sprigs behind bow -->' +
      '<path d="M78 30 C52 16 24 22 14 38 C32 34 48 40 72 34 Z" fill="#14532d" stroke="#052e16" stroke-width="1.2"/>' +
      '<path d="M78 30 C104 16 132 22 142 38 C124 34 108 40 84 34 Z" fill="#166534" stroke="#052e16" stroke-width="1.2"/>' +
      '<path d="M78 32 C48 28 32 42 22 54 C42 46 58 46 74 38 Z" fill="#15803d"/>' +
      '<path d="M78 32 C108 28 124 42 134 54 C114 46 98 46 82 38 Z" fill="#15803d"/>' +
      '<!-- Left Golden Bell (tilted -16deg) -->' +
      '<g transform="translate(56,52) rotate(-18)">' +
      '<path d="M0 -8 C-16 -6 -22 16 -28 42 C-30 50 -22 56 0 56 C22 56 30 50 28 42 C22 16 16 -6 0 -8 Z" fill="url(#nn65-gld-' + uid + ')" stroke="#92400e" stroke-width="1.6"/>' +
      '<path d="M-12 6 C-15 20 -18 32 -20 40" fill="none" stroke="#fffbeb" stroke-width="3.5" stroke-linecap="round" opacity="0.72"/>' +
      '<ellipse cx="0" cy="52" rx="22" ry="6" fill="#78350f"/>' +
      '<circle cx="0" cy="57" r="7" fill="url(#nn65-gld-' + uid + ')" stroke="#92400e" stroke-width="1.3"/>' +
      '</g>' +
      '<!-- Right Golden Bell (tilted +16deg) -->' +
      '<g transform="translate(100,52) rotate(18)">' +
      '<path d="M0 -8 C-16 -6 -22 16 -28 42 C-30 50 -22 56 0 56 C22 56 30 50 28 42 C22 16 16 -6 0 -8 Z" fill="url(#nn65-gld-' + uid + ')" stroke="#92400e" stroke-width="1.6"/>' +
      '<path d="M-10 6 C-13 20 -16 32 -18 40" fill="none" stroke="#fffbeb" stroke-width="3.5" stroke-linecap="round" opacity="0.72"/>' +
      '<ellipse cx="0" cy="52" rx="22" ry="6" fill="#78350f"/>' +
      '<circle cx="0" cy="57" r="7" fill="url(#nn65-gld-' + uid + ')" stroke="#92400e" stroke-width="1.3"/>' +
      '</g>' +
      '<!-- Lush Crimson Satin Bow tying the bells -->' +
      '<path d="M74 36 C56 54 48 68 44 82 L56 74 L64 84 C68 68 74 52 78 40 Z" fill="url(#nn65-bow-' + uid + ')" stroke="#fde68a" stroke-width="1.2"/>' +
      '<path d="M82 36 C100 54 108 68 112 82 L100 74 L92 84 C88 68 82 52 78 40 Z" fill="url(#nn65-bow-' + uid + ')" stroke="#fde68a" stroke-width="1.2"/>' +
      '<path d="M74 32 C46 6 24 14 28 32 C32 48 58 44 74 36 Z" fill="url(#nn65-bow-' + uid + ')" stroke="#fde68a" stroke-width="1.6"/>' +
      '<path d="M82 32 C110 6 132 14 128 32 C124 48 98 44 82 36 Z" fill="url(#nn65-bow-' + uid + ')" stroke="#fde68a" stroke-width="1.6"/>' +
      '<rect x="69" y="25" width="18" height="17" rx="6" fill="#c8102e" stroke="#fde68a" stroke-width="1.6"/>' +
      '<circle cx="72" cy="42" r="4" fill="#ef4444"/><circle cx="84" cy="42" r="4" fill="#ef4444"/><circle cx="78" cy="46" r="4" fill="#dc2626"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function bottomFrostGiftsSvg() {
    return (
      '<svg viewBox="0 0 640 98" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn65-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn65-sill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Frosted snowy window sill -->' +
      '<path d="M0 78 Q160 66 320 78 Q480 88 640 74 L640 98 L0 98 Z" fill="url(#nn65-sill)"/>' +
      '<!-- Left frost-dusted red gift box -->' +
      '<g transform="translate(22,24)">' +
      '<rect x="4" y="16" width="60" height="46" rx="5" fill="url(#nn65-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="9" width="66" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="29" y="9" width="10" height="53" fill="#fde047"/>' +
      '<rect x="4" y="34" width="60" height="8" fill="#fde047"/>' +
      '<path d="M34 9 C22 -3 14 4 27 9 M34 9 C46 -3 54 4 41 9" fill="none" stroke="#f5b400" stroke-width="3.2" stroke-linecap="round"/>' +
      '<path d="M4 11 Q18 6 32 10 Q48 6 64 11" fill="none" stroke="#ffffff" stroke-width="3.4" stroke-linecap="round" opacity="0.9"/>' +
      '</g>' +
      '<!-- Right icy-white & red gift boxes -->' +
      '<g transform="translate(544,28)">' +
      '<rect x="4" y="14" width="56" height="44" rx="5" fill="url(#nn65-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="62" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="27" y="8" width="9" height="50" fill="#fde047"/>' +
      '<rect x="4" y="32" width="56" height="8" fill="#fde047"/>' +
      '<path d="M31 8 C20 -3 13 4 25 8 M31 8 C42 -3 49 4 37 8" fill="none" stroke="#f5b400" stroke-width="3" stroke-linecap="round"/>' +
      '<path d="M4 10 Q18 5 32 9 Q46 5 60 10" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" opacity="0.9"/>' +
      '</g>' +
      '<g transform="translate(486,44)">' +
      '<rect x="3" y="10" width="44" height="32" rx="4" fill="#ffffff" stroke="#0ea5e9" stroke-width="1.4"/>' +
      '<rect x="1" y="5" width="48" height="8" rx="2.5" fill="#e0f2fe" stroke="#0ea5e9" stroke-width="1.4"/>' +
      '<rect x="21" y="5" width="7" height="37" fill="#c8102e"/>' +
      '<rect x="3" y="23" width="44" height="6" fill="#c8102e"/>' +
      '<path d="M24 5 C16 -2 10 3 19 5 M24 5 C32 -2 38 3 29 5" fill="none" stroke="#e11d2e" stroke-width="2.5" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Fluffy snow cap ribbon sitting cleanly ON TOP of #cat-title text
  function titleSnowCapSvg() {
    return (
      '<svg viewBox="0 0 140 20" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn65-sc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#dbeafe"/>' +
      '</linearGradient></defs>' +
      '<path d="M4 13 C6 4 22 2 34 7 C46 1 66 1 78 7 C90 2 108 2 120 7 C130 4 138 8 136 14 C132 18 124 14 116 17 C106 19 98 13 88 16 C78 19 68 12 58 16 C48 19 36 13 26 16 C16 19 4 17 4 13 Z" fill="url(#nn65-sc)" stroke="#93c5fd" stroke-width="1.1"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn65-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn65-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="3" y="10" width="32" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="10" width="6" height="26" fill="#fde047"/>' +
      '<rect x="5" y="23" width="28" height="4.5" fill="#fde047"/>' +
      '<path d="M19 10 C12 2 7 7 14 10 M19 10 C26 2 31 7 24 10" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win frosted windowpane
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn65-win-layer');
    layer.appendChild(el('div', 'nn65-icicles', iciclesSvg()));
    ['tl', 'tr', 'bl', 'br'].forEach(function (pos) {
      layer.appendChild(el('div', 'nn65-frost nn65-frost-' + pos, frostCornerSvg(pos)));
    });
    layer.appendChild(el('div', 'nn65-bells', goldenBellsSvg('hero')));
    layer.appendChild(el('div', 'nn65-bottom-gifts', bottomFrostGiftsSvg()));
    [
      [28, 14, 16, 2.8, -0.3], [52, 12, 14, 3.2, -1.2],
      [74, 24, 15, 2.9, -0.7], [38, 80, 14, 3.1, -1.6]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn65-spark' + (i >= 2 ? ' nn65-mob-hide' : ''),
        '<svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M10 1 L12 8 L19 10 L12 12 L10 19 L8 12 L1 10 L8 8 Z" fill="#ffffff" stroke="#38bdf8" stroke-width="0.8"/></svg>'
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

  // 2. #cat-title snow cap ON TOP of letters + golden bell icon beside it
  var titleCap = el('span', 'nn65-title-snowcap', titleSnowCapSvg());
  var titleBell = el('span', 'nn65-title-bell', goldenBellsSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (!ct) return;
    if (titleCap.parentNode !== ct) ct.appendChild(titleCap);
    if (titleBell.parentNode !== ct) ct.appendChild(titleBell);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop icy glow
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn65-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn65) return;
      card.dataset.nn65 = '1';
      card.appendChild(el('div', 'nn65-card-bell', goldenBellsSvg('c' + idx)));
      card.appendChild(el('div', 'nn65-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
