(function () {
  if (document.documentElement.classList.contains('nn24')) return;
  document.documentElement.classList.add('nn24');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Isometric mini snowy house SVG (30-degree isometric axes)
  function isoHouseSvg(wallL, wallR, roofCol, uid) {
    return (
      '<svg viewBox="0 0 60 60" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Snow base diamond -->' +
      '<polygon points="30,57 6,44 30,31 54,44" fill="#e0f2fe" stroke="#93c5fd" stroke-width="1"/>' +
      '<!-- Left isometric wall -->' +
      '<polygon points="12,42 30,52 30,30 12,20" fill="' + wallL + '" stroke="#1e293b" stroke-width="0.9" stroke-linejoin="round"/>' +
      '<!-- Right isometric wall -->' +
      '<polygon points="30,52 48,42 48,20 30,30" fill="' + wallR + '" stroke="#1e293b" stroke-width="0.9" stroke-linejoin="round"/>' +
      '<!-- Warm glowing isometric windows -->' +
      '<polygon points="16,32 23,36 23,43 16,39" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '<polygon points="36,35 43,31 43,38 36,42" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '<polygon points="33,43 37,41 37,48 33,50" fill="#92400e"/>' +
      '<!-- Isometric gabled snow-covered roof -->' +
      '<polygon points="8,21 30,33 30,11" fill="' + roofCol + '"/>' +
      '<polygon points="30,33 52,21 30,7 8,21" fill="#ffffff" stroke="#cbd5e1" stroke-width="1" stroke-linejoin="round"/>' +
      '<polygon points="30,7 52,21 30,33" fill="#e2e8f0" stroke="#94a3b8" stroke-width="0.8" stroke-linejoin="round"/>' +
      '<!-- Chimney + smoke dot -->' +
      '<polygon points="37,10 42,13 42,20 37,17" fill="#991b1b"/>' +
      '<circle cx="41" cy="6" r="2.6" fill="#ffffff" opacity="0.85"/>' +
      '</svg>'
    );
  }

  // Isometric stacked snow pine SVG
  function isoPineSvg() {
    return (
      '<svg viewBox="0 0 60 60" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="30,57 10,46 30,35 50,46" fill="#e0f2fe" stroke="#93c5fd" stroke-width="1"/>' +
      '<polygon points="27,48 30,50 33,48 33,40 27,40" fill="#78350f"/>' +
      '<!-- Tier 1 (bottom) -->' +
      '<polygon points="12,38 30,48 30,28" fill="#15803d"/>' +
      '<polygon points="30,48 48,38 30,28" fill="#14532d"/>' +
      '<!-- Tier 2 (mid) -->' +
      '<polygon points="16,28 30,36 30,18" fill="#16a34a"/>' +
      '<polygon points="30,36 44,28 30,18" fill="#166534"/>' +
      '<!-- Tier 3 (snowy top) -->' +
      '<polygon points="21,18 30,24 30,8" fill="#ffffff"/>' +
      '<polygon points="30,24 39,18 30,8" fill="#dbeafe"/>' +
      '<circle cx="24" cy="34" r="2.2" fill="#fde047"/>' +
      '<circle cx="36" cy="36" r="2.2" fill="#ef4444"/>' +
      '<circle cx="30" cy="6" r="3" fill="#fde047"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: Winter twilight sky + isometric snowy Christmas town street along bottom + glowing lamps + chimney smoke
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn24-win-layer');

    // Crisp winter stars & crescent moon at upper corners
    layer.appendChild(el('div', 'nn24-stars',
      '<svg viewBox="0 0 640 120" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="46" cy="28" r="2.2" fill="#fef08a"/>' +
      '<circle cx="118" cy="18" r="1.6" fill="#ffffff" opacity="0.85"/>' +
      '<circle cx="196" cy="32" r="2" fill="#e0f2fe"/>' +
      '<circle cx="288" cy="16" r="1.6" fill="#ffffff" opacity="0.8"/>' +
      '<circle cx="378" cy="24" r="2" fill="#fef08a"/>' +
      '<circle cx="468" cy="18" r="1.6" fill="#ffffff" opacity="0.85"/>' +
      '<circle cx="540" cy="32" r="2.2" fill="#e0f2fe"/>' +
      '<!-- Soft glowing crescent moon at top-right -->' +
      '<path d="M594 18 A20 20 0 1 0 618 44 A15 15 0 1 1 594 18 Z" fill="#fef08a" opacity="0.92"/>' +
      '</svg>'
    ));

    // Detailed 30-degree Isometric Snow Village Street along bottom of .m3h-win (kept cleanly below & beside .m3h-logo)
    layer.appendChild(el('div', 'nn24-town',
      '<svg viewBox="0 0 640 205" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn24-lamp" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="50%" stop-color="#fbbf24" stop-opacity="0.42"/>' +
      '<stop offset="100%" stop-color="#fbbf24" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn24-road" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#cbd5e1"/><stop offset="50%" stop-color="#e2e8f0"/><stop offset="100%" stop-color="#cbd5e1"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Isometric snow-terraced ground plane & cobblestone lane -->' +
      '<polygon points="0,205 0,154 640,154 640,205" fill="#e0f2fe"/>' +
      '<polygon points="0,192 640,168 640,186 0,205" fill="url(#nn24-road)" opacity="0.8"/>' +
      '<path d="M0 156 L640 156" stroke="#ffffff" stroke-width="4"/>' +

      '<!-- === FAR LEFT: Tall Isometric Crimson Christmas Chalet === -->' +
      '<g transform="translate(8,56)">' +
      '<!-- Smoke puffs -->' +
      '<circle class="nn24-smoke" style="--d:4.2s;--dl:-0.5s" cx="76" cy="24" r="6" fill="#ffffff" opacity="0.8"/>' +
      '<circle class="nn24-smoke" style="--d:4.2s;--dl:-2.1s" cx="80" cy="18" r="8" fill="#e0f2fe" opacity="0.7"/>' +
      '<!-- Left wall (crimson) -->' +
      '<polygon points="10,72 52,96 52,142 10,118" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<!-- Right wall (shaded crimson) -->' +
      '<polygon points="52,96 98,70 98,116 52,142" fill="#991b1b" stroke="#7f1d1d" stroke-width="1"/>' +
      '<!-- Glowing amber isometric windows -->' +
      '<g class="nn24-glow" style="--dl:-0.2s">' +
      '<polygon points="19,86 30,92 30,106 19,100" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="36,96 47,102 47,116 36,110" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="62,98 74,91 74,105 62,112" fill="#fef08a" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="80,88 90,82 90,96 80,102" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '</g>' +
      '<!-- Front wooden door + tiny green wreath -->' +
      '<polygon points="68,116 78,110 78,127 68,133" fill="#78350f"/>' +
      '<circle cx="73" cy="120" r="3.2" fill="none" stroke="#22c55e" stroke-width="1.8"/>' +
      '<!-- Thick snowy isometric gabled roof -->' +
      '<polygon points="2,74 52,102 52,44" fill="#b91c1c"/>' +
      '<polygon points="2,74 52,44 104,72 52,102" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<polygon points="52,44 104,72 52,102" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1"/>' +
      '<!-- Chimney -->' +
      '<polygon points="68,34 78,40 78,56 68,50" fill="#7f1d1d"/>' +
      '<polygon points="78,40 85,36 85,52 78,56" fill="#450a0a"/>' +
      '<polygon points="68,34 75,30 85,36 78,40" fill="#ffffff"/>' +
      '</g>' +

      '<!-- === LEFT-MID: Isometric Cozy Gift Shop (Teal + Red/White Striped Awning) === -->' +
      '<g transform="translate(114,104)">' +
      '<polygon points="8,42 46,64 46,96 8,74" fill="#0f766e" stroke="#134e4a" stroke-width="1"/>' +
      '<polygon points="46,64 84,42 84,74 46,96" fill="#115e59" stroke="#134e4a" stroke-width="1"/>' +
      '<!-- Warm shop showcase window -->' +
      '<polygon class="nn24-glow" style="--dl:-1.0s" points="52,66 78,51 78,69 52,84" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="16,54 34,64 34,78 16,68" fill="#fef08a" stroke="#92400e" stroke-width="1"/>' +
      '<!-- Striped isometric awning -->' +
      '<polygon points="46,64 88,40 94,48 52,72" fill="#dc2626"/>' +
      '<polygon points="56,58 64,53 70,61 62,66" fill="#ffffff"/>' +
      '<polygon points="72,49 80,44 86,52 78,57" fill="#ffffff"/>' +
      '<!-- Snowy flat-gabled roof -->' +
      '<polygon points="4,42 46,18 88,42 46,66" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<polygon points="46,18 88,42 46,66" fill="#dbeafe"/>' +
      '</g>' +

      '<!-- === CENTER-LEFT: Isometric Glowing Streetlamp + Mini Pine === -->' +
      '<g transform="translate(226,112)">' +
      '<circle class="nn24-glow" cx="14" cy="24" r="24" fill="url(#nn24-lamp)"/>' +
      '<line x1="14" y1="26" x2="14" y2="76" stroke="#1e293b" stroke-width="3" stroke-linecap="round"/>' +
      '<polygon points="9,18 19,18 17,28 11,28" fill="#fef08a" stroke="#1e293b" stroke-width="1.2"/>' +
      '<polygon points="7,18 14,12 21,18" fill="#1e293b"/>' +
      '<ellipse cx="14" cy="76" rx="7" ry="3.5" fill="#334155"/>' +
      '</g>' +
      '<g transform="translate(262,126)">' +
      '<polygon points="4,42 20,52 20,26" fill="#15803d"/>' +
      '<polygon points="20,52 36,42 20,26" fill="#14532d"/>' +
      '<polygon points="8,30 20,38 20,14" fill="#16a34a"/>' +
      '<polygon points="20,38 32,30 20,14" fill="#166534"/>' +
      '<polygon points="13,18 20,23 20,6" fill="#ffffff"/>' +
      '<polygon points="20,23 27,18 20,6" fill="#dbeafe"/>' +
      '<circle cx="20" cy="4" r="2.6" fill="#fde047"/>' +
      '</g>' +

      '<!-- === CENTER-RIGHT: Isometric Snowman Plaza & Pine === -->' +
      '<g transform="translate(342,124)">' +
      '<polygon points="4,44 22,54 22,26" fill="#15803d"/>' +
      '<polygon points="22,54 40,44 22,26" fill="#14532d"/>' +
      '<polygon points="9,30 22,38 22,12" fill="#16a34a"/>' +
      '<polygon points="22,38 35,30 22,12" fill="#166534"/>' +
      '<polygon points="15,16 22,21 22,4" fill="#ffffff"/>' +
      '<polygon points="22,21 29,16 22,4" fill="#dbeafe"/>' +
      '<circle cx="17" cy="36" r="2" fill="#fde047"/><circle cx="27" cy="38" r="2" fill="#ef4444"/>' +
      '</g>' +
      '<g transform="translate(396,110)">' +
      '<circle class="nn24-glow" style="--dl:-0.8s" cx="14" cy="24" r="24" fill="url(#nn24-lamp)"/>' +
      '<line x1="14" y1="26" x2="14" y2="76" stroke="#1e293b" stroke-width="3" stroke-linecap="round"/>' +
      '<polygon points="9,18 19,18 17,28 11,28" fill="#fef08a" stroke="#1e293b" stroke-width="1.2"/>' +
      '<polygon points="7,18 14,12 21,18" fill="#1e293b"/>' +
      '<ellipse cx="14" cy="76" rx="7" ry="3.5" fill="#334155"/>' +
      '</g>' +

      '<!-- === RIGHT-MID: Warm Amber Isometric Bakery Cottage === -->' +
      '<g transform="translate(432,96)">' +
      '<circle class="nn24-smoke" style="--d:4.8s;--dl:-1.4s" cx="30" cy="18" r="5.5" fill="#ffffff" opacity="0.8"/>' +
      '<polygon points="8,44 46,66 46,102 8,80" fill="#d97706" stroke="#78350f" stroke-width="1"/>' +
      '<polygon points="46,66 84,44 84,80 46,102" fill="#b45309" stroke="#78350f" stroke-width="1"/>' +
      '<g class="nn24-glow" style="--dl:-0.6s">' +
      '<polygon points="16,56 32,65 32,80 16,71" fill="#fef08a" stroke="#78350f" stroke-width="1"/>' +
      '<polygon points="56,64 74,53 74,69 56,80" fill="#fde047" stroke="#78350f" stroke-width="1"/>' +
      '</g>' +
      '<polygon points="2,44 46,18 90,44 46,70" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<polygon points="46,18 90,44 46,70" fill="#e2e8f0"/>' +
      '<polygon points="24,22 32,26 32,38 24,34" fill="#991b1b"/>' +
      '</g>' +

      '<!-- === FAR RIGHT: Tall Isometric Nordic Blue Clock/Bell Tower House === -->' +
      '<g transform="translate(524,48)">' +
      '<circle class="nn24-smoke" style="--d:4.5s;--dl:-2.3s" cx="32" cy="18" r="6" fill="#ffffff" opacity="0.78"/>' +
      '<polygon points="10,76 54,102 54,150 10,124" fill="#1d4ed8" stroke="#1e3a8a" stroke-width="1"/>' +
      '<polygon points="54,102 100,76 100,124 54,150" fill="#1e40af" stroke="#1e3a8a" stroke-width="1"/>' +
      '<g class="nn24-glow" style="--dl:-1.4s">' +
      '<polygon points="20,92 31,98 31,113 20,107" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="37,102 47,108 47,123 37,117" fill="#fef08a" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="64,104 76,97 76,112 64,119" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<polygon points="82,94 92,88 92,102 82,108" fill="#fef08a" stroke="#92400e" stroke-width="1"/>' +
      '</g>' +
      '<polygon points="2,78 54,44 106,76 54,108" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<polygon points="54,44 106,76 54,108" fill="#dbeafe" stroke="#93c5fd" stroke-width="1"/>' +
      '<!-- Little golden star finial on gable -->' +
      '<circle cx="54" cy="40" r="4" fill="#fde047"/>' +
      '</g>' +
      '</svg>'
    ));

    // Gentle snow specks falling over the twilight isometric village
    var flakes = [
      [7, 5, 7.0, -1.1, 14], [19, 4, 7.8, -3.2, -12], [33, 5, 6.6, -4.5, 10],
      [49, 4, 7.4, -2.0, -10], [64, 5, 6.8, -5.2, 12], [79, 4, 7.6, -1.6, -14],
      [91, 5, 6.9, -3.8, 12]
    ];
    flakes.forEach(function (f, i) {
      var sp = el('span', 'nn24-snow' + (i === 2 || i === 4 ? ' nn24-mob-hide' : ''));
      sp.style.left = f[0] + '%';
      sp.style.width = f[1] + 'px';
      sp.style.height = f[1] + 'px';
      sp.style.setProperty('--d', f[2] + 's');
      sp.style.setProperty('--dl', f[3] + 's');
      sp.style.setProperty('--dx', f[4] + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): isometric snow skyline band + title house emblem
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn24-title-iso', isoHouseSvg('#dc2626', '#991b1b', '#b91c1c', 'ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn24-shop-layer');
    shopLayer.appendChild(el('div', 'nn24-shop-skyline',
      '<svg viewBox="0 0 1200 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 112 L0 94 L1200 94 L1200 112 Z" fill="#e0f2fe" opacity="0.6"/>' +
      '<!-- Subtle isometric village blocks across upper sky -->' +
      '<g transform="translate(24,34)">' +
      '<polygon points="8,36 38,54 38,80 8,62" fill="#dc2626" opacity="0.85"/>' +
      '<polygon points="38,54 68,36 68,62 38,80" fill="#991b1b" opacity="0.85"/>' +
      '<polygon points="4,36 38,16 72,36 38,56" fill="#ffffff"/>' +
      '<polygon points="46,54 58,47 58,58 46,65" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(106,46)">' +
      '<polygon points="4,38 20,48 20,22" fill="#15803d" opacity="0.85"/>' +
      '<polygon points="20,48 36,38 20,22" fill="#14532d" opacity="0.85"/>' +
      '<polygon points="10,24 20,30 20,10" fill="#ffffff"/>' +
      '<polygon points="20,30 30,24 20,10" fill="#dbeafe"/>' +
      '</g>' +
      '<g transform="translate(1038,44)">' +
      '<polygon points="4,38 20,48 20,22" fill="#15803d" opacity="0.85"/>' +
      '<polygon points="20,48 36,38 20,22" fill="#14532d" opacity="0.85"/>' +
      '<polygon points="10,24 20,30 20,10" fill="#ffffff"/>' +
      '<polygon points="20,30 30,24 20,10" fill="#dbeafe"/>' +
      '</g>' +
      '<g transform="translate(1096,32)">' +
      '<polygon points="8,36 38,54 38,80 8,62" fill="#0f766e" opacity="0.85"/>' +
      '<polygon points="38,54 68,36 68,62 38,80" fill="#115e59" opacity="0.85"/>' +
      '<polygon points="4,36 38,16 72,36 38,56" fill="#ffffff"/>' +
      '<polygon points="16,47 28,54 28,64 16,57" fill="#fde047"/>' +
      '</g>' +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): alternating isometric snowy houses & pines at top-right
  var cardSpecs = [
    function (i) { return isoHouseSvg('#dc2626', '#991b1b', '#b91c1c', 'c' + i); },
    function ()  { return isoPineSvg(); },
    function (i) { return isoHouseSvg('#0f766e', '#115e59', '#0d9488', 'c' + i); },
    function (i) { return isoHouseSvg('#d97706', '#b45309', '#b45309', 'c' + i); }
  ];
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn24) return;
      card.dataset.nn24 = '1';
      var b = el('div', 'nn24-card-iso', cardSpecs[idx % cardSpecs.length](idx));
      b.style.setProperty('--d', (4.0 + (idx % 3) * 0.45).toFixed(2) + 's');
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
