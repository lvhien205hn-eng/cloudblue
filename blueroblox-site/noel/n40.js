(function () {
  if (document.documentElement.classList.contains('nn40')) return;
  document.documentElement.classList.add('nn40');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Red cartographic map pin holding a wrapped Christmas gift box inside
  function giftPinGroup(cx, cy, scale, boxCol, ribCol, dur, dl) {
    return (
      '<g transform="translate(' + cx + ',' + cy + ') scale(' + scale + ')">' +
      '<g class="nn40-pin-bob" style="--d:' + dur + 's;--dl:' + dl + 's">' +
      '<!-- Drop shadow dot on map -->' +
      '<ellipse cx="0" cy="2" rx="7" ry="2.6" fill="#1e3a8a" opacity="0.22"/>' +
      '<!-- Map pin teardrop silhouette -->' +
      '<path d="M0 0 C-10 -12 -18 -20 -18 -30 A18 18 0 1 1 18 -30 C18 -20 10 -12 0 0 Z" fill="#dc2626" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>' +
      '<circle cx="0" cy="-30" r="13.5" fill="#ffffff"/>' +
      '<!-- Wrapped Christmas gift box inside map pin -->' +
      '<rect x="-8" y="-36" width="16" height="13" rx="2" fill="' + boxCol + '" stroke="#7f1d1d" stroke-width="1"/>' +
      '<rect x="-1.8" y="-36" width="3.6" height="13" fill="' + ribCol + '"/>' +
      '<rect x="-8" y="-31" width="16" height="3.2" fill="' + ribCol + '"/>' +
      '<path d="M0 -36 C-5 -41 -7 -37 -2 -36 M0 -36 C5 -41 7 -37 2 -36" fill="none" stroke="' + ribCol + '" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g>' +
      '</g>'
    );
  }

  function standalonePinSvg(boxCol, ribCol) {
    return (
      '<svg viewBox="-22 -52 44 58" width="100%" height="100%" xmlns="' + NS + '">' +
      giftPinGroup(0, 0, 1, boxCol, ribCol, 3.4, 0) +
      '</svg>'
    );
  }

  // Ornate fine-line cartographic compass rose
  function compassRose(cx, cy, r) {
    return (
      '<g transform="translate(' + cx + ',' + cy + ')">' +
      '<circle cx="0" cy="0" r="' + r + '" fill="rgba(255,255,255,0.68)" stroke="#1e3a8a" stroke-width="1.3"/>' +
      '<circle cx="0" cy="0" r="' + (r * 0.78).toFixed(1) + '" fill="none" stroke="#3b82f6" stroke-width="0.9" stroke-dasharray="3 3"/>' +
      '<polygon points="0,' + (-r * 0.92).toFixed(1) + ' 5,0 0,' + (r * 0.92).toFixed(1) + ' -5,0" fill="#1e3a8a"/>' +
      '<polygon points="' + (-r * 0.92).toFixed(1) + ',0 0,5 ' + (r * 0.92).toFixed(1) + ',0 0,-5" fill="#dc2626"/>' +
      '<polygon points="0,' + (-r * 0.92).toFixed(1) + ' 5,0 0,0" fill="#fde047"/>' +
      '<circle cx="0" cy="0" r="3" fill="#ffffff" stroke="#1e3a8a" stroke-width="1.1"/>' +
      '<text x="0" y="' + (-r - 4) + '" text-anchor="middle" font-family="system-ui,sans-serif" font-weight="800" font-size="9" fill="#1e3a8a">N</text>' +
      '</g>'
    );
  }

  // 1. Hero bottom Santa Express dashed delivery route connecting gift map-pins
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var routeBar = el('div', 'nn40-hero-route',
      '<svg viewBox="0 0 1140 68" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Crisp cartographic route bar -->' +
      '<rect x="12" y="42" width="1116" height="18" rx="9" fill="rgba(255,255,255,0.88)" stroke="#93c5fd" stroke-width="1.4"/>' +
      '<path class="nn40-route-dash" d="M44 51 Q220 28 380 51 Q560 66 740 46 Q920 26 1086 50" fill="none" stroke="#dc2626" stroke-width="2.6" stroke-linecap="round"/>' +
      '<!-- Delivery waypoints with gift pins leading to glowing Vietnam star stop -->' +
      giftPinGroup(120, 48, 0.72, '#16a34a', '#fde047', 3.0, -0.2) +
      giftPinGroup(380, 50, 0.76, '#dc2626', '#fde047', 3.4, -0.9) +
      giftPinGroup(680, 48, 0.74, '#1e6bff', '#ffffff', 3.2, -1.6) +
      '<!-- Tiny flying Santa sleigh silhouette mid-route -->' +
      '<g transform="translate(886,18)">' +
      '<path d="M4 18 Q18 22 36 16 L32 10 L14 10 C10 10 8 4 4 4 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<path d="M2 22 L40 22 C44 22 46 18 42 17" fill="none" stroke="#f59e0b" stroke-width="2" stroke-linecap="round"/>' +
      '<rect x="14" y="4" width="8" height="7" rx="1" fill="#16a34a"/><rect x="22" y="6" width="7" height="5" rx="1" fill="#fde047"/>' +
      '</g>' +
      '<!-- Destination Vietnam Gold Star Pin at right end -->' +
      '<g transform="translate(1062,50)">' +
      '<circle class="nn40-vn-ring" cx="0" cy="0" r="11" fill="none" stroke="#dc2626" stroke-width="2"/>' +
      '<circle cx="0" cy="0" r="7" fill="#dc2626" stroke="#ffffff" stroke-width="1.8"/>' +
      '<polygon points="0,-4.5 1.3,-1.2 4.8,-1.2 2,0.9 3,4.2 0,2.2 -3,4.2 -2,0.9 -4.8,-1.2 -1.3,-1.2" fill="#fde047"/>' +
      '<rect x="-78" y="-34" width="72" height="20" rx="10" fill="#dc2626" stroke="#ffffff" stroke-width="1.5"/>' +
      '<text x="-42" y="-21" text-anchor="middle" font-family="system-ui,sans-serif" font-weight="800" font-size="10.5" fill="#ffffff">Việt Nam ★</text>' +
      '</g>' +
      '</svg>'
    );
    hero.appendChild(routeBar);
  }

  // 2. Hero window (.m3h-win): Fine-line world map + latitude/longitude grid + red dashed gift delivery routes converging on Vietnam!
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn40-win-layer');
    var gridLines = '';
    for (var gx = 45; gx < 540; gx += 45) {
      gridLines += '<line x1="' + gx + '" y1="0" x2="' + gx + '" y2="400" stroke="#93c5fd" stroke-width="0.8" opacity="0.55"/>';
    }
    for (var gy = 40; gy < 400; gy += 40) {
      gridLines += '<line x1="0" y1="' + gy + '" x2="540" y2="' + gy + '" stroke="#93c5fd" stroke-width="0.8" opacity="0.55"/>';
    }

    layer.appendChild(el('div', 'nn40-map-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Cartographic latitude & longitude graticule -->' +
      gridLines +
      '<ellipse cx="270" cy="200" rx="254" ry="184" fill="none" stroke="#60a5fa" stroke-width="1.2" stroke-dasharray="5 5" opacity="0.55"/>' +

      '<!-- Stylized fine-line world continents in crisp map blue -->' +
      '<g fill="#bfdbfe" stroke="#2563eb" stroke-width="1.2" stroke-linejoin="round" opacity="0.85">' +
      '<!-- North America & Greenland (upper left) -->' +
      '<path d="M22 64 L54 44 L96 42 L134 58 L142 86 L112 104 L88 124 L68 142 L48 134 L34 102 Z"/>' +
      '<path d="M148 26 L186 22 L200 44 L172 56 L146 44 Z"/>' +
      '<!-- South America (lower left) -->' +
      '<path d="M78 254 L112 248 L138 278 L128 326 L102 362 L84 344 L76 296 Z"/>' +
      '<!-- Europe & Northern Arctic (upper center) -->' +
      '<path d="M224 44 L268 34 L314 42 L334 68 L302 86 L256 90 L226 76 Z"/>' +
      '<!-- Asia & Southeast Asia + Highlighted Vietnam Coast (right) -->' +
      '<path d="M336 46 L414 38 L492 52 L522 92 L506 144 L478 176 L456 218 L434 214 L424 176 L388 156 L354 114 Z"/>' +
      '<!-- Australia (bottom right) -->' +
      '<path d="M446 314 L504 306 L524 338 L508 366 L462 364 L442 338 Z"/>' +
      '</g>' +

      '<!-- Highlighted Vietnam S-curve peninsula & islands in vibrant red-gold -->' +
      '<path d="M454 188 C462 198 468 214 464 232 C461 244 454 252 448 258" fill="none" stroke="#dc2626" stroke-width="4.5" stroke-linecap="round"/>' +
      '<path d="M454 188 C462 198 468 214 464 232 C461 244 454 252 448 258" fill="none" stroke="#fde047" stroke-width="1.6" stroke-linecap="round"/>' +

      '<!-- Animated Red Dashed Christmas Gift Delivery Routes from North Pole & Worldwide Hubs to Vietnam! -->' +
      '<path class="nn40-route-dash" d="M270 30 Q168 48 84 86 Q190 120 462 224" fill="none" stroke="#dc2626" stroke-width="2.4" stroke-linecap="round"/>' +
      '<path class="nn40-route-dash" d="M270 30 Q374 44 456 94 Q492 152 462 224" fill="none" stroke="#dc2626" stroke-width="2.6" stroke-linecap="round"/>' +
      '<path class="nn40-route-dash" d="M104 306 Q268 352 462 224" fill="none" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>' +
      '<path class="nn40-route-dash" d="M484 334 Q498 282 462 224" fill="none" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>' +

      '<!-- North Pole Star Origin Badge (top center) -->' +
      '<g transform="translate(270,30)">' +
      '<circle cx="0" cy="0" r="12" fill="#ffffff" stroke="#1e6bff" stroke-width="1.8"/>' +
      '<polygon points="0,-8 2.2,-2.2 8,-2.2 3.3,1.2 5,7 0,3.5 -5,7 -3.3,1.2 -8,-2.2 -2.2,-2.2" fill="#f59e0b"/>' +
      '</g>' +

      '<!-- Wrapped Christmas Gift Map Pins along Global Delivery Stops -->' +
      giftPinGroup(84, 86, 0.92, '#16a34a', '#fde047', 3.1, -0.3) +
      giftPinGroup(456, 94, 0.92, '#1e6bff', '#fde047', 3.4, -1.2) +
      giftPinGroup(104, 306, 0.86, '#dc2626', '#fde047', 3.2, -1.9) +
      giftPinGroup(484, 334, 0.88, '#16a34a', '#ffffff', 3.5, -0.7) +

      '<!-- Glowing Target Pin on VIỆT NAM with "VN · Noel" Express Tag -->' +
      '<g transform="translate(462,224)">' +
      '<circle class="nn40-vn-ring" cx="0" cy="0" r="14" fill="none" stroke="#dc2626" stroke-width="2.4"/>' +
      '<circle cx="0" cy="0" r="9.5" fill="#dc2626" stroke="#ffffff" stroke-width="2"/>' +
      '<polygon points="0,-6 1.8,-1.8 6.2,-1.8 2.6,1 4,5.4 0,2.8 -4,5.4 -2.6,1 -6.2,-1.8 -1.8,-1.8" fill="#fde047"/>' +
      '<rect x="-32" y="14" width="66" height="20" rx="10" fill="#dc2626" stroke="#ffffff" stroke-width="1.6"/>' +
      '<text x="1" y="27.5" text-anchor="middle" font-family="system-ui,sans-serif" font-weight="800" font-size="10.5" fill="#ffffff">VN · Noel</text>' +
      '</g>' +

      '<!-- Ornate Cartographic Compass Rose in Bottom-Left Corner -->' +
      compassRose(48, 352, 24) +

      '<!-- Subtle red-white airmail frame corner brackets -->' +
      '<path d="M12 32 L12 12 L32 12 M508 12 L528 12 L528 32 M12 368 L12 388 L32 388 M508 388 L528 388 L528 368" fill="none" stroke="#dc2626" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. Shop section: cartographic gift-route banner & gift map-pin emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn40-title-pin', standalonePinSvg('#16a34a', '#fde047')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn40-shop-layer');
    shopLayer.appendChild(el('div', 'nn40-shop-route',
      '<svg viewBox="0 0 1200 112" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path class="nn40-route-dash" d="M36 68 Q260 16 480 62 Q740 104 980 42 Q1080 20 1160 66" fill="none" stroke="#dc2626" stroke-width="2.4" stroke-linecap="round" opacity="0.72"/>' +
      giftPinGroup(48, 70, 0.84, '#16a34a', '#fde047', 3.2, -0.3) +
      giftPinGroup(1152, 68, 0.84, '#dc2626', '#fde047', 3.5, -1.4) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards: idempotent Christmas gift map-pin badge
  var pinColors = [
    ['#16a34a', '#fde047'],
    ['#1e6bff', '#ffffff'],
    ['#dc2626', '#fde047'],
    ['#f59e0b', '#ffffff']
  ];
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn40) return;
      card.dataset.nn40 = '1';
      var pc = pinColors[idx % pinColors.length];
      var pin = el('div', 'nn40-card-pin', standalonePinSvg(pc[0], pc[1]));
      pin.style.setProperty('--d', (3.0 + (idx % 3) * 0.45).toFixed(2) + 's');
      pin.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(pin);
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
