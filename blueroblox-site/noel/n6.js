(function () {
  if (document.documentElement.classList.contains('nn6')) return;
  document.documentElement.classList.add('nn6');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Grand sculpted 3D satin red bow with gold piping SVG
  function bowSvg(uid) {
    return (
      '<svg viewBox="0 0 150 150" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn6-red-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#991b1b"/>' +
      '<stop offset="35%" stop-color="#dc2626"/>' +
      '<stop offset="56%" stop-color="#f87171"/>' +
      '<stop offset="78%" stop-color="#b91c1c"/>' +
      '<stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn6-gld-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fffbeb"/>' +
      '<stop offset="45%" stop-color="#fde047"/>' +
      '<stop offset="100%" stop-color="#d97706"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Flowing forked satin tails -->' +
      '<path d="M62 74 C44 104 32 126 28 144 L44 134 L54 146 C60 124 68 100 72 78 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2" stroke-linejoin="round"/>' +
      '<path d="M74 72 C98 92 120 106 142 114 L126 122 L134 136 C108 124 88 104 68 78 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2" stroke-linejoin="round"/>' +
      '<!-- Back secondary bow loops -->' +
      '<path d="M66 64 C32 42 8 18 22 6 C36 -4 62 28 70 60 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<path d="M72 64 C88 28 112 6 128 18 C142 30 112 58 76 68 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<!-- Front plump satin loops -->' +
      '<path d="M64 70 C28 68 4 86 14 104 C24 120 56 96 68 74 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2.4" stroke-linejoin="round"/>' +
      '<path d="M60 72 C36 74 22 86 26 94 C30 100 48 88 64 74 Z" fill="#7f1d1d" opacity="0.45"/>' +
      '<path d="M74 70 C104 52 138 56 136 76 C134 94 100 88 74 74 Z" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2.4" stroke-linejoin="round"/>' +
      '<path d="M76 70 C98 60 116 64 116 72 C116 80 96 78 76 73 Z" fill="#7f1d1d" opacity="0.42"/>' +
      '<!-- Tiny evergreen holly leaves tucked behind knot -->' +
      '<path d="M58 58 C46 46 38 48 36 56 C46 56 50 62 58 60 Z" fill="#15803d"/>' +
      '<path d="M80 58 C92 46 100 48 102 56 C92 56 88 62 80 60 Z" fill="#166534"/>' +
      '<!-- Sculpted satin center knot -->' +
      '<rect x="57" y="56" width="24" height="22" rx="9" fill="url(#nn6-red-' + uid + ')" stroke="url(#nn6-gld-' + uid + ')" stroke-width="2.6"/>' +
      '<circle cx="69" cy="67" r="4.2" fill="url(#nn6-gld-' + uid + ')"/>' +
      '</svg>'
    );
  }

  // Hanging cream gift tag with gold string reading "CloudBlue"
  function giftTagSvg() {
    return (
      '<svg viewBox="0 0 132 62" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Twisted gold hanging cord -->' +
      '<path d="M4 12 C12 4 20 8 24 22" fill="none" stroke="#f59e0b" stroke-width="2.2" stroke-linecap="round"/>' +
      '<!-- Beveled gift tag card -->' +
      '<g transform="rotate(8 24 22)">' +
      '<path d="M22 14 L118 14 C123 14 126 17 126 22 L126 48 C126 53 123 56 118 56 L22 56 L10 35 Z" ' +
      'fill="#fffdf7" stroke="#dc2626" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<path d="M25 18 L116 18 C119 18 122 20 122 23 L122 47 C122 50 119 52 116 52 L25 52 L15 35 Z" ' +
      'fill="none" stroke="#f59e0b" stroke-width="1" stroke-dasharray="4 3"/>' +
      '<!-- Brass grommet hole -->' +
      '<circle cx="23" cy="35" r="4.2" fill="#fde047" stroke="#b45309" stroke-width="1.3"/>' +
      '<circle cx="23" cy="35" r="2" fill="#dbeafe"/>' +
      '<!-- Festive label text: CloudBlue -->' +
      '<text x="74" y="32" text-anchor="middle" font-family="system-ui, -apple-system, sans-serif" font-size="14.5" font-weight="800" fill="#1e40af" letter-spacing="-0.2">CloudBlue</text>' +
      '<text x="74" y="45.5" text-anchor="middle" font-family="system-ui, -apple-system, sans-serif" font-size="8.2" font-weight="700" fill="#dc2626" letter-spacing="0.8">MERRY NOEL</text>' +
      '</g>' +
      '</svg>'
    );
  }

  // Wrapped gift box SVG for #cat-title
  function giftBoxIconSvg() {
    return (
      '<svg viewBox="0 0 42 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="16" width="30" height="24" rx="3.5" fill="#dc2626" stroke="#991b1b" stroke-width="1.4"/>' +
      '<rect x="4" y="11" width="34" height="8" rx="2.5" fill="#ef4444" stroke="#991b1b" stroke-width="1.4"/>' +
      '<rect x="18" y="11" width="6" height="29" fill="#fde047"/>' +
      '<rect x="6" y="25" width="30" height="5" fill="#fde047"/>' +
      '<path d="M21 11 C13 2 7 7 15 11 M21 11 C29 2 35 7 27 11" fill="none" stroke="#f59e0b" stroke-width="2.6" stroke-linecap="round"/>' +
      '<circle cx="21" cy="11" r="2.6" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): wrapped like a giant gift box with 2 red ribbons, grand corner bow & "CloudBlue" hanging tag
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn6-win-layer');

    // Subtle festive gift-wrap watermark pattern
    layer.appendChild(el('div', 'nn6-wrap-pattern',
      '<svg viewBox="0 0 540 446" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><pattern id="nn6-wp" width="68" height="68" patternUnits="userSpaceOnUse">' +
      '<g stroke="#ffffff" stroke-width="1.3" stroke-linecap="round" opacity="0.72">' +
      '<path d="M18 10 L18 26 M11 14 L25 22 M25 14 L11 22"/>' +
      '<circle cx="52" cy="48" r="2.5" fill="#fde047" stroke="none"/>' +
      '<circle cx="52" cy="18" r="1.8" fill="#ffffff" stroke="none"/>' +
      '<circle cx="18" cy="52" r="2" fill="#fecaca" stroke="none"/>' +
      '</g></pattern></defs>' +
      '<rect width="540" height="446" fill="url(#nn6-wp)"/>' +
      '</svg>'
    ));

    // Vertical & horizontal satin red ribbons with golden borders
    layer.appendChild(el('div', 'nn6-ribbon-v'));
    var rh = el('div', 'nn6-ribbon-h');
    rh.appendChild(el('div', 'nn6-ribbon-sheen'));
    layer.appendChild(rh);

    // Grand sculpted 3D satin red bow at the ribbon cross (top-left corner)
    layer.appendChild(el('div', 'nn6-grand-bow', bowSvg('main')));

    // Hanging "CloudBlue" gift tag dangling neatly beside the bow
    layer.appendChild(el('div', 'nn6-gift-tag', giftTagSvg()));

    // Miniature gift boxes stacked in bottom-right corner of .m3h-win
    layer.appendChild(el('div', 'nn6-corner-gifts',
      '<svg viewBox="0 0 132 82" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Larger green gift box with red ribbon -->' +
      '<g transform="translate(56,22)">' +
      '<rect x="4" y="14" width="54" height="40" rx="4" fill="#15803d" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="60" height="10" rx="3" fill="#16a34a" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="27" y="8" width="8" height="46" fill="#dc2626"/>' +
      '<rect x="4" y="30" width="54" height="7" fill="#dc2626"/>' +
      '<path d="M31 8 C21 -2 14 5 24 8 M31 8 C41 -2 48 5 38 8" fill="none" stroke="#ef4444" stroke-width="3" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- Smaller gold gift box with crimson bow -->' +
      '<g transform="translate(12,38)">' +
      '<rect x="3" y="10" width="38" height="28" rx="3.5" fill="#f59e0b" stroke="#b45309" stroke-width="1.4"/>' +
      '<rect x="1" y="6" width="42" height="7" rx="2.5" fill="#fbbf24" stroke="#b45309" stroke-width="1.4"/>' +
      '<rect x="19" y="6" width="6" height="32" fill="#dc2626"/>' +
      '<path d="M22 6 C14 -1 10 4 17 6 M22 6 C30 -1 34 4 27 6" fill="none" stroke="#dc2626" stroke-width="2.4" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    ));

    // Tiny golden sparkles around the ribbon edges
    [
      [30, 14, 15, 2.6, -0.3], [78, 12, 16, 3.0, -1.2],
      [14, 72, 14, 2.8, -1.8], [88, 66, 15, 2.5, -0.7]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn6-sparkle' + (i >= 2 ? ' nn6-mob-hide' : ''),
        '<svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M10 1 L12 8 L19 10 L12 12 L10 19 L8 12 L1 10 L8 8 Z" fill="#fde047" stroke="#d97706" stroke-width="0.8"/>' +
        '</svg>'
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

  // 2. Shop section (#shop): gift icon beside #cat-title + decorative satin ribbon & bows below #cats
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn6-title-gift', giftBoxIconSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn6-shop-layer');
    shopLayer.appendChild(el('div', 'nn6-shop-ribbon'));
    [
      { l: '2%', dl: '-0.3s' },
      { r: '2%', dl: '-1.5s' }
    ].forEach(function (b, i) {
      var n = el('div', 'nn6-shop-bow', bowSvg('sb' + i));
      if (b.l) n.style.left = b.l;
      if (b.r) n.style.right = b.r;
      n.style.setProperty('--dl', b.dl);
      shopLayer.appendChild(n);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): idempotent gift ribbon band + sculpted red satin bow
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn6) return;
      card.dataset.nn6 = '1';

      card.appendChild(el('div', 'nn6-card-band'));
      var b = el('div', 'nn6-card-bow', bowSvg('cb' + idx));
      b.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
      card.appendChild(b);
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
