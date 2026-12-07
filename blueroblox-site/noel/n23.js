(function () {
  if (document.documentElement.classList.contains('nn23')) return;
  document.documentElement.classList.add('nn23');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Lush Mistletoe Bouquet + Velvet Red Bow + Polished Twin Silver Bells SVG
  function bouquetSvg(uid, flip) {
    var tf = flip ? ' transform="translate(150,0) scale(-1,1)"' : '';
    return (
      '<svg viewBox="0 0 150 164" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn23-sv' + uid + '" x1="0" y1="0" x2="1" y2="0.8">' +
      '<stop offset="0%" stop-color="#f8fafc"/>' +
      '<stop offset="28%" stop-color="#ffffff"/>' +
      '<stop offset="56%" stop-color="#cbd5e1"/>' +
      '<stop offset="84%" stop-color="#64748b"/>' +
      '<stop offset="100%" stop-color="#e2e8f0"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn23-rd' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/>' +
      '<stop offset="55%" stop-color="#dc2626"/>' +
      '<stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn23-prl' + uid + '" cx="35%" cy="30%" r="65%">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="68%" stop-color="#f0fdfa"/>' +
      '<stop offset="100%" stop-color="#94a3b8"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<g' + tf + '>' +
      '<!-- Sage mistletoe stems & soft oval pairs of leaves -->' +
      '<g stroke="#047857" stroke-width="1.3">' +
      '<path d="M68 24 C45 34 26 52 14 78" fill="none" stroke-width="2.2"/>' +
      '<path d="M72 26 C88 38 112 46 132 68" fill="none" stroke-width="2.2"/>' +
      '<path d="M70 28 C58 58 46 84 44 114" fill="none" stroke-width="2"/>' +
      '<ellipse cx="36" cy="40" rx="18" ry="7.5" transform="rotate(-24 36 40)" fill="#34d399"/>' +
      '<ellipse cx="22" cy="56" rx="16" ry="7" transform="rotate(-48 22 56)" fill="#6ee7b7"/>' +
      '<ellipse cx="44" cy="60" rx="15" ry="6.5" transform="rotate(14 44 60)" fill="#10b981"/>' +
      '<ellipse cx="104" cy="36" rx="18" ry="7.5" transform="rotate(20 104 36)" fill="#34d399"/>' +
      '<ellipse cx="122" cy="54" rx="16" ry="7" transform="rotate(42 122 54)" fill="#6ee7b7"/>' +
      '<ellipse cx="102" cy="56" rx="15" ry="6.5" transform="rotate(-18 102 56)" fill="#10b981"/>' +
      '<ellipse cx="26" cy="78" rx="14" ry="6" transform="rotate(-14 26 78)" fill="#34d399"/>' +
      '<ellipse cx="118" cy="76" rx="13" ry="5.5" transform="rotate(16 118 76)" fill="#34d399"/>' +
      '</g>' +
      '<!-- Pearlescent white mistletoe berries -->' +
      '<circle cx="42" cy="48" r="5" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="32" cy="56" r="4.5" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="102" cy="46" r="5" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="112" cy="55" r="4.4" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="52" cy="38" r="4.2" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="90" cy="37" r="4.2" fill="url(#nn23-prl' + uid + ')" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<!-- Left polished silver bell -->' +
      '<g transform="translate(18,46) rotate(14 32 10)"><g class="nn23-bell-l">' +
      '<path d="M32 6 C18 6 12 22 10 42 C8 54 2 62 0 68 L64 68 C62 62 56 54 54 42 C52 22 46 6 32 6 Z" ' +
      'fill="url(#nn23-sv' + uid + ')" stroke="#475569" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<ellipse cx="32" cy="68" rx="32" ry="7.5" fill="#94a3b8" stroke="#475569" stroke-width="1.4"/>' +
      '<circle cx="32" cy="72" r="6.5" fill="#e2e8f0" stroke="#475569" stroke-width="1.4"/>' +
      '<path d="M22 18 C18 30 16 46 13 58" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" opacity="0.88"/>' +
      '<path d="M6 62 Q32 67 58 62" fill="none" stroke="#ffffff" stroke-width="1.6" opacity="0.7"/>' +
      '</g></g>' +
      '<!-- Right polished silver bell -->' +
      '<g transform="translate(66,48) rotate(-14 32 10)"><g class="nn23-bell-r">' +
      '<path d="M32 6 C18 6 12 22 10 42 C8 54 2 62 0 68 L64 68 C62 62 56 54 54 42 C52 22 46 6 32 6 Z" ' +
      'fill="url(#nn23-sv' + uid + ')" stroke="#475569" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<ellipse cx="32" cy="68" rx="32" ry="7.5" fill="#94a3b8" stroke="#475569" stroke-width="1.4"/>' +
      '<circle cx="32" cy="72" r="6.5" fill="#e2e8f0" stroke="#475569" stroke-width="1.4"/>' +
      '<path d="M22 18 C18 30 16 46 13 58" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" opacity="0.88"/>' +
      '<path d="M6 62 Q32 67 58 62" fill="none" stroke="#ffffff" stroke-width="1.6" opacity="0.7"/>' +
      '</g></g>' +
      '<!-- Rich velvet crimson satin bow on top -->' +
      '<path d="M68 32 L46 72 L56 68 L62 76 L72 36 Z" fill="url(#nn23-rd' + uid + ')" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<path d="M74 32 L96 72 L86 68 L80 76 L70 36 Z" fill="url(#nn23-rd' + uid + ')" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<path d="M71 28 C52 8 34 14 36 30 C38 42 56 42 71 32 Z" fill="url(#nn23-rd' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<path d="M71 28 C90 8 108 14 106 30 C104 42 86 42 71 32 Z" fill="url(#nn23-rd' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<circle cx="71" cy="30" r="8" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<path d="M44 22 Q54 18 62 24 M98 22 Q88 18 80 24" fill="none" stroke="#fca5a5" stroke-width="1.6" stroke-linecap="round" opacity="0.75"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Mini Silver Bell + Mistletoe Bow Charm SVG (for title & cards)
  function miniBellSvg(uid) {
    return (
      '<svg viewBox="0 0 56 60" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn23-mb' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="45%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#64748b"/>' +
      '</linearGradient></defs>' +
      '<!-- Mistletoe leaves -->' +
      '<ellipse cx="16" cy="17" rx="11" ry="4.6" transform="rotate(-24 16 17)" fill="#34d399" stroke="#047857" stroke-width="1"/>' +
      '<ellipse cx="40" cy="17" rx="11" ry="4.6" transform="rotate(24 40 17)" fill="#34d399" stroke="#047857" stroke-width="1"/>' +
      '<!-- Silver bell -->' +
      '<path d="M28 16 C18 16 14 26 13 38 C12 45 8 49 6 52 L50 52 C48 49 44 45 43 38 C42 26 38 16 28 16 Z" ' +
      'fill="url(#nn23-mb' + uid + ')" stroke="#475569" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<ellipse cx="28" cy="52" rx="22" ry="4.5" fill="#94a3b8" stroke="#475569" stroke-width="1.1"/>' +
      '<circle cx="28" cy="54.5" r="4" fill="#f1f5f9" stroke="#475569" stroke-width="1.1"/>' +
      '<path d="M21 24 C19 32 18 40 16 46" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>' +
      '<!-- Crimson bow + white pearl berries -->' +
      '<path d="M28 14 C18 4 11 9 13 16 C15 21 22 20 28 16 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<path d="M28 14 C38 4 45 9 43 16 C41 21 34 20 28 16 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="28" cy="15" r="3.6" fill="#ef4444" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="22" cy="21" r="2.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
      '<circle cx="34" cy="21" r="2.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
      '</svg>'
    );
  }

  function sparkleSvg() {
    return (
      '<svg viewBox="0 0 22 22" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M11 1 L13.4 8.6 L21 11 L13.4 13.4 L11 21 L8.6 13.4 L1 11 L8.6 8.6 Z" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Subtle mistletoe swag in top open sky left of header buttons (PC only)
  var topBar = el('div', 'nn23-top');
  topBar.id = 'nx-n23-top';
  topBar.innerHTML =
    '<svg viewBox="0 0 460 62" width="100%" height="100%" xmlns="' + NS + '">' +
    '<path d="M0 4 Q115 26 230 6 Q345 26 460 4" fill="none" stroke="#94a3b8" stroke-width="2"/>' +
    '<path d="M0 6 Q115 28 230 8 Q345 28 460 6" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="4 6"/>' +
    '<g transform="translate(86,6)">' +
    '<ellipse cx="14" cy="16" rx="12" ry="5" transform="rotate(-20 14 16)" fill="#34d399" stroke="#047857" stroke-width="1"/>' +
    '<ellipse cx="38" cy="16" rx="12" ry="5" transform="rotate(20 38 16)" fill="#6ee7b7" stroke="#047857" stroke-width="1"/>' +
    '<circle cx="22" cy="21" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<circle cx="30" cy="21" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<circle cx="26" cy="26" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<path d="M26 12 C18 4 12 8 14 14 C16 18 22 17 26 14 Z M26 12 C34 4 40 8 38 14 C36 18 30 17 26 14 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="0.9"/>' +
    '<circle cx="26" cy="13" r="3" fill="#ef4444"/>' +
    '</g>' +
    '<g transform="translate(318,6)">' +
    '<ellipse cx="14" cy="16" rx="12" ry="5" transform="rotate(-20 14 16)" fill="#6ee7b7" stroke="#047857" stroke-width="1"/>' +
    '<ellipse cx="38" cy="16" rx="12" ry="5" transform="rotate(20 38 16)" fill="#34d399" stroke="#047857" stroke-width="1"/>' +
    '<circle cx="22" cy="21" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<circle cx="30" cy="21" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<circle cx="26" cy="26" r="3.4" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
    '<path d="M26 12 C18 4 12 8 14 14 C16 18 22 17 26 14 Z M26 12 C34 4 40 8 38 14 C36 18 30 17 26 14 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="0.9"/>' +
    '<circle cx="26" cy="13" r="3" fill="#ef4444"/>' +
    '</g>' +
    '</svg>';
  document.body.appendChild(topBar);

  // 2. Decorate .m3h-win: twin swinging silver bells + sage mistletoe bouquets + red satin bows + bottom mistletoe trim
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn23-win-layer');

    layer.appendChild(el('div', 'nn23-win-wire',
      '<svg viewBox="0 0 640 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 8 Q160 36 320 10 Q480 36 640 8" fill="none" stroke="#94a3b8" stroke-width="2.6"/>' +
      '<path d="M0 10 Q160 38 320 12 Q480 38 640 10" fill="none" stroke="#ffffff" stroke-width="1.3" stroke-dasharray="5 5"/>' +
      '<circle cx="160" cy="22" r="4" fill="#ffffff" stroke="#64748b" stroke-width="1"/>' +
      '<circle cx="480" cy="22" r="4" fill="#ffffff" stroke="#64748b" stroke-width="1"/>' +
      '</svg>'
    ));

    var bL = el('div', 'nn23-bouquet nn23-bouquet-l', bouquetSvg('L', false));
    bL.style.setProperty('--d', '4.3s');
    bL.style.setProperty('--dl', '-0.5s');
    layer.appendChild(bL);

    var bR = el('div', 'nn23-bouquet nn23-bouquet-r', bouquetSvg('R', true));
    bR.style.setProperty('--d', '4.7s');
    bR.style.setProperty('--dl', '-1.8s');
    layer.appendChild(bR);

    layer.appendChild(el('div', 'nn23-center-sprig',
      '<svg viewBox="0 0 132 66" width="100%" height="100%" xmlns="' + NS + '">' +
      '<ellipse cx="36" cy="24" rx="20" ry="7.5" transform="rotate(-16 36 24)" fill="#34d399" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="96" cy="24" rx="20" ry="7.5" transform="rotate(16 96 24)" fill="#34d399" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="48" cy="36" rx="16" ry="6.5" transform="rotate(-34 48 36)" fill="#6ee7b7" stroke="#047857" stroke-width="1.1"/>' +
      '<ellipse cx="84" cy="36" rx="16" ry="6.5" transform="rotate(34 84 36)" fill="#6ee7b7" stroke="#047857" stroke-width="1.1"/>' +
      '<circle cx="58" cy="38" r="4.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="74" cy="38" r="4.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="66" cy="45" r="5" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<path d="M66 19 C50 4 38 11 41 21 C44 29 56 28 66 23 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<path d="M66 19 C82 4 94 11 91 21 C88 29 76 28 66 23 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<circle cx="66" cy="21" r="5.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '</svg>'
    ));

    // Bottom delicate mistletoe & silver frost framing corners
    layer.appendChild(el('div', 'nn23-win-bot',
      '<svg viewBox="0 0 640 92" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 92 L0 68 Q160 56 320 68 Q480 80 640 66 L640 92 Z" fill="#f8fafc" opacity="0.9"/>' +
      '<path d="M0 68 Q160 56 320 68 Q480 80 640 66" fill="none" stroke="#94a3b8" stroke-width="2"/>' +
      '<!-- Left corner mistletoe + red ribbon cluster -->' +
      '<g transform="translate(14,22)">' +
      '<ellipse cx="26" cy="42" rx="18" ry="7" transform="rotate(-28 26 42)" fill="#34d399" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="52" cy="48" rx="16" ry="6.5" transform="rotate(-8 52 48)" fill="#6ee7b7" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="18" cy="24" rx="14" ry="6" transform="rotate(-62 18 24)" fill="#10b981" stroke="#047857" stroke-width="1.2"/>' +
      '<circle cx="34" cy="44" r="4.5" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="42" cy="50" r="4.2" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="28" cy="52" r="4.2" fill="#dc2626"/>' +
      '</g>' +
      '<!-- Right corner mistletoe cluster -->' +
      '<g transform="translate(556,22)">' +
      '<ellipse cx="44" cy="42" rx="18" ry="7" transform="rotate(28 44 42)" fill="#34d399" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="18" cy="48" rx="16" ry="6.5" transform="rotate(8 18 48)" fill="#6ee7b7" stroke="#047857" stroke-width="1.2"/>' +
      '<ellipse cx="52" cy="24" rx="14" ry="6" transform="rotate(62 52 24)" fill="#10b981" stroke="#047857" stroke-width="1.2"/>' +
      '<circle cx="36" cy="44" r="4.5" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="28" cy="50" r="4.2" fill="#ffffff" stroke="#94a3b8" stroke-width="0.9"/>' +
      '<circle cx="42" cy="52" r="4.2" fill="#dc2626"/>' +
      '</g>' +
      '</svg>'
    ));

    // Silver chime glints near bells
    var chimes = [
      [14, 38, 17, 2.7, -0.4], [24, 28, 13, 3.1, -1.5], [84, 38, 17, 2.9, -0.9],
      [74, 28, 13, 2.5, -1.8], [10, 74, 14, 3.2, -0.6], [88, 74, 14, 2.8, -1.3]
    ];
    chimes.forEach(function (c, i) {
      var sp = el('span', 'nn23-chime' + (i === 1 || i === 3 ? ' nn23-mob-hide' : ''), sparkleSvg());
      sp.style.left = c[0] + '%';
      sp.style.top = c[1] + '%';
      sp.style.width = c[2] + 'px';
      sp.style.height = c[2] + 'px';
      sp.style.setProperty('--d', c[3] + 's');
      sp.style.setProperty('--dl', c[4] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): sage mistletoe garland & silver bells in sky + title emblem
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn23-title-bell', miniBellSvg('ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn23-shop-layer');
    var swag = el('div', 'nn23-shop-swag');
    swag.innerHTML =
      '<svg viewBox="0 0 1200 92" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 8 Q150 38 300 10 Q450 38 600 10 Q750 38 900 10 Q1050 38 1200 8" fill="none" stroke="#94a3b8" stroke-width="2.4"/>' +
      '<path d="M0 10 Q150 40 300 12 Q450 40 600 12 Q750 40 900 12 Q1050 40 1200 10" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="5 6"/>' +
      '</svg>';
    var shopBells = [
      { x: 16, y: 18, w: 38 }, { x: 35, y: 14, w: 36, mobHide: true },
      { x: 55, y: 18, w: 38, mobHide: true }, { x: 75, y: 14, w: 36, mobHide: true },
      { x: 93.5, y: 12, w: 40 }
    ];
    shopBells.forEach(function (b, i) {
      var d = el('div', 'nn23-card-bell' + (b.mobHide ? ' nn23-mob-hide' : ''), miniBellSvg('s' + i));
      d.style.left = b.x + '%';
      d.style.right = 'auto';
      d.style.top = b.y + 'px';
      d.style.width = b.w + 'px';
      d.style.height = (b.w + 4) + 'px';
      d.style.setProperty('--d', (3.9 + (i % 3) * 0.45) + 's');
      d.style.setProperty('--dl', (-i * 0.7) + 's');
      swag.appendChild(d);
    });
    shopLayer.appendChild(swag);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): swaying silver bell + mistletoe bow charm
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn23) return;
      card.dataset.nn23 = '1';
      var bell = el('div', 'nn23-card-bell', miniBellSvg('c' + idx));
      bell.style.setProperty('--d', (3.8 + (idx % 3) * 0.45).toFixed(2) + 's');
      bell.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(bell);

      var spr = el('div', 'nn23-card-sprig',
        '<svg viewBox="0 0 44 24" width="100%" height="100%" xmlns="' + NS + '">' +
        '<ellipse cx="14" cy="12" rx="11" ry="4.5" transform="rotate(-16 14 12)" fill="#34d399" stroke="#047857" stroke-width="1"/>' +
        '<ellipse cx="30" cy="12" rx="11" ry="4.5" transform="rotate(16 30 12)" fill="#6ee7b7" stroke="#047857" stroke-width="1"/>' +
        '<circle cx="20" cy="15" r="2.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
        '<circle cx="25" cy="16" r="2.8" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>' +
        '<circle cx="22" cy="11" r="2.6" fill="#dc2626"/>' +
        '</svg>'
      );
      card.appendChild(spr);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
