(function () {
  if (document.documentElement.classList.contains('nn8')) return;
  document.documentElement.classList.add('nn8');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Swirl peppermint pastel lollipop SVG
  function lollipopSvg(colA, colB, stickCol) {
    return (
      '<svg viewBox="0 0 46 62" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="21" y="34" width="4" height="25" rx="2" fill="' + (stickCol || '#fffdf8') + '" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="23" cy="21" r="17" fill="' + colA + '" stroke="#ffffff" stroke-width="2"/>' +
      '<path d="M23 21 C23 15 30 14 31 20 C32 28 21 32 15 26 C9 19 14 8 25 8 C35 8 39 20 33 30" ' +
      'fill="none" stroke="' + colB + '" stroke-width="4.2" stroke-linecap="round"/>' +
      '<path d="M13 13 Q17 9 22 10" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>' +
      '<!-- Cute pastel ribbon bow on stick -->' +
      '<path d="M23 39 L15 36 L16 42 Z M23 39 L31 36 L30 42 Z" fill="' + colB + '" stroke="#ffffff" stroke-width="0.8"/>' +
      '<circle cx="23" cy="39" r="2.2" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  // Plump pastel French Macaron SVG
  function macaronSvg(shellCol, shadeCol, creamCol) {
    return (
      '<svg viewBox="0 0 48 34" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Bottom shell -->' +
      '<path d="M7 20 L41 20 C41 28 34 31 24 31 C14 31 7 28 7 20 Z" fill="' + shellCol + '" stroke="' + shadeCol + '" stroke-width="1.2"/>' +
      '<!-- Creamy ruffled filling -->' +
      '<rect x="5" y="15.5" width="38" height="6" rx="3" fill="' + creamCol + '" stroke="#ffffff" stroke-width="1"/>' +
      '<!-- Top domed shell -->' +
      '<path d="M6 16 C6 7 14 4 24 4 C34 4 42 7 42 16 Z" fill="' + shellCol + '" stroke="' + shadeCol + '" stroke-width="1.2"/>' +
      '<path d="M13 10 Q18 7 25 7.5" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" opacity="0.78"/>' +
      '<!-- Tiny festive sprinkles on macaron top -->' +
      '<line x1="28" y1="9" x2="32" y2="11" stroke="#fef08a" stroke-width="2" stroke-linecap="round"/>' +
      '<line x1="19" y1="11" x2="23" y2="10" stroke="#6ee7b7" stroke-width="2" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // Cute pastel fluffy twisted marshmallow SVG
  function marshmallowSvg(tint) {
    return (
      '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="7" width="26" height="24" rx="8" fill="#ffffff" stroke="' + tint + '" stroke-width="1.6"/>' +
      '<path d="M6 15 Q19 10 32 15 M6 23 Q19 18 32 23" fill="none" stroke="' + tint + '" stroke-width="3.2" opacity="0.68"/>' +
      '<ellipse cx="19" cy="10" rx="10" ry="3" fill="#fffdf8" opacity="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Pastel Candyland floats & rainbow sprinkles around hero (.m3h) open margins
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var hLayer = el('div', 'nn8-hero-layer');
    var heroTreats = [
      { l: '45%', t: '6px',   w: 44, h: 56, d: 5.0, dl: -0.4, svg: lollipopSvg('#fbcfe8', '#ec4899') },
      { l: '41%', t: '415px', w: 42, h: 30, d: 5.5, dl: -1.6, svg: macaronSvg('#a7f3d0', '#10b981', '#fffbeb') },
      { l: '48%', t: '422px', w: 32, h: 32, d: 4.8, dl: -2.4, svg: marshmallowSvg('#f472b6') },
      { l: '36%', t: '442px', w: 38, h: 50, d: 5.2, dl: -0.9, svg: lollipopSvg('#a7f3d0', '#10b981') }
    ];
    heroTreats.forEach(function (t) {
      var n = el('div', 'nn8-hero-sweet', t.svg);
      n.style.left = t.l;
      n.style.top = t.t;
      n.style.width = t.w + 'px';
      n.style.height = t.h + 'px';
      n.style.setProperty('--d', t.d + 's');
      n.style.setProperty('--dl', t.dl + 's');
      hLayer.appendChild(n);
    });

    // Colorful pastel sprinkles around the hero margin
    var sprinkles = [
      [39, 10, '#f472b6', 28], [44, 18, '#34d399', -35], [50, 9, '#38bdf8', 52],
      [42, 78, '#fbbf24', -22], [47, 86, '#f472b6', 40], [34, 88, '#a78bfa', -48],
      [2, 16, '#34d399', 30], [97, 14, '#f472b6', -25], [96, 82, '#fbbf24', 44]
    ];
    sprinkles.forEach(function (s, i) {
      var sp = el('span', 'nn8-sprinkle');
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.setProperty('--col', s[2]);
      sp.style.setProperty('--rot', s[3] + 'deg');
      sp.style.setProperty('--d', (3.8 + (i % 3) * 0.6).toFixed(1) + 's');
      sp.style.setProperty('--dl', (-i * 0.45).toFixed(2) + 's');
      hLayer.appendChild(sp);
    });

    hero.appendChild(hLayer);
  }

  // 2. Hero sky window (.m3h-win): frosting icing top drip + Candyland hills with gumdrop trees, lollipops & macarons
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn8-win-layer');

    // Scalloped vanilla frosting icing drip with colorful rainbow sprinkles along top edge of .m3h-win
    layer.appendChild(el('div', 'nn8-win-icing',
      '<svg viewBox="0 0 540 40" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L540 0 L540 16 C526 32 508 32 496 18 C482 36 462 36 448 16 C434 30 416 30 402 18 C386 38 362 38 348 16 C334 28 314 28 300 16 C284 36 258 36 244 16 C228 30 208 30 194 18 C178 38 154 38 140 16 C124 30 104 30 90 18 C74 36 50 36 36 16 C24 28 10 28 0 18 Z" ' +
      'fill="#fffdf9" stroke="#f9a8d4" stroke-width="1.6"/>' +
      '<!-- Rainbow sugar sprinkles embedded in frosting -->' +
      '<g stroke-width="3" stroke-linecap="round">' +
      '<line x1="26" y1="12" x2="34" y2="15" stroke="#f472b6"/>' +
      '<line x1="62" y1="18" x2="70" y2="14" stroke="#34d399"/>' +
      '<line x1="112" y1="12" x2="120" y2="16" stroke="#38bdf8"/>' +
      '<line x1="160" y1="19" x2="168" y2="15" stroke="#fbbf24"/>' +
      '<line x1="214" y1="13" x2="222" y2="17" stroke="#f472b6"/>' +
      '<line x1="268" y1="20" x2="276" y2="16" stroke="#a78bfa"/>' +
      '<line x1="322" y1="12" x2="330" y2="15" stroke="#34d399"/>' +
      '<line x1="372" y1="20" x2="380" y2="15" stroke="#f472b6"/>' +
      '<line x1="422" y1="13" x2="430" y2="17" stroke="#38bdf8"/>' +
      '<line x1="472" y1="18" x2="480" y2="14" stroke="#fbbf24"/>' +
      '<line x1="514" y1="14" x2="522" y2="18" stroke="#34d399"/>' +
      '</g>' +
      '</svg>'
    ));

    // Bottom Candyland snow-frosting hills with mint gumdrop Christmas trees, swirl lollipops & macarons
    layer.appendChild(el('div', 'nn8-win-candy',
      '<svg viewBox="0 0 540 122" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn8-hill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fffdf9"/><stop offset="100%" stop-color="#fce7f3"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 122 L0 90 Q135 72 270 92 Q405 110 540 86 L540 122 Z" fill="url(#nn8-hill)"/>' +
      '<path d="M0 90 Q135 72 270 92 Q405 110 540 86" fill="none" stroke="#f9a8d4" stroke-width="2.2"/>' +

      '<!-- Left Swirl Peppermint Lollipop planted in frosting hill -->' +
      '<g transform="translate(14,22)">' +
      '<rect x="20" y="34" width="4.5" height="54" rx="2" fill="#ffffff" stroke="#f9a8d4" stroke-width="1"/>' +
      '<circle cx="22" cy="22" r="18" fill="#fbcfe8" stroke="#ffffff" stroke-width="2.2"/>' +
      '<path d="M22 22 C22 16 29 15 30 21 C31 29 20 33 14 27 C8 20 13 9 24 9 C34 9 38 21 32 31" fill="none" stroke="#ec4899" stroke-width="4.2" stroke-linecap="round"/>' +
      '</g>' +

      '<!-- Left Frosted Pastel-Mint Christmas Gumdrop Tree -->' +
      '<g transform="translate(64,16)">' +
      '<polygon points="34,12 10,50 58,50" fill="#6ee7b7" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<polygon points="34,30 4,80 64,80" fill="#34d399" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M16 40 Q34 48 52 40 M10 64 Q34 74 58 64" fill="none" stroke="#fffdf9" stroke-width="3" stroke-linecap="round"/>' +
      '<circle cx="22" cy="44" r="3.4" fill="#f472b6"/><circle cx="46" cy="46" r="3.4" fill="#fbbf24"/>' +
      '<circle cx="34" cy="60" r="3.6" fill="#38bdf8"/><circle cx="18" cy="70" r="3.4" fill="#f472b6"/><circle cx="50" cy="70" r="3.4" fill="#a78bfa"/>' +
      '<polygon points="34,0 36.8,7 44,7.6 38.5,12 40.2,19 34,15.2 27.8,19 29.5,12 24,7.6 31.2,7" fill="#fbbf24" stroke="#ffffff" stroke-width="1"/>' +
      '</g>' +

      '<!-- Pastel Pink Macaron resting on left snowdrift -->' +
      '<g transform="translate(132,76)">' +
      '<path d="M4 14 L34 14 C34 21 28 24 19 24 C10 24 4 21 4 14 Z" fill="#f9a8d4" stroke="#ec4899" stroke-width="1"/>' +
      '<rect x="3" y="10" width="32" height="5" rx="2.5" fill="#fffbeb"/>' +
      '<path d="M4 11 C4 4 10 1 19 1 C28 1 34 4 34 11 Z" fill="#f9a8d4" stroke="#ec4899" stroke-width="1"/>' +
      '</g>' +

      '<!-- Right Frosted Pastel-Pink Christmas Gumdrop Tree -->' +
      '<g transform="translate(410,16)">' +
      '<polygon points="34,12 10,50 58,50" fill="#fbcfe8" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<polygon points="34,30 4,80 64,80" fill="#f472b6" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M16 40 Q34 48 52 40 M10 64 Q34 74 58 64" fill="none" stroke="#fffdf9" stroke-width="3" stroke-linecap="round"/>' +
      '<circle cx="22" cy="44" r="3.4" fill="#34d399"/><circle cx="46" cy="46" r="3.4" fill="#fbbf24"/>' +
      '<circle cx="34" cy="60" r="3.6" fill="#38bdf8"/><circle cx="18" cy="70" r="3.4" fill="#6ee7b7"/><circle cx="50" cy="70" r="3.4" fill="#fffbeb"/>' +
      '<polygon points="34,0 36.8,7 44,7.6 38.5,12 40.2,19 34,15.2 27.8,19 29.5,12 24,7.6 31.2,7" fill="#fbbf24" stroke="#ffffff" stroke-width="1"/>' +
      '</g>' +

      '<!-- Right Mint Swirl Lollipop planted in frosting hill -->' +
      '<g transform="translate(482,22)">' +
      '<rect x="20" y="34" width="4.5" height="54" rx="2" fill="#ffffff" stroke="#6ee7b7" stroke-width="1"/>' +
      '<circle cx="22" cy="22" r="18" fill="#a7f3d0" stroke="#ffffff" stroke-width="2.2"/>' +
      '<path d="M22 22 C22 16 29 15 30 21 C31 29 20 33 14 27 C8 20 13 9 24 9 C34 9 38 21 32 31" fill="none" stroke="#10b981" stroke-width="4.2" stroke-linecap="round"/>' +
      '</g>' +

      '<!-- Pastel Mint Macaron resting on right snowdrift -->' +
      '<g transform="translate(366,78)">' +
      '<path d="M4 14 L34 14 C34 21 28 24 19 24 C10 24 4 21 4 14 Z" fill="#a7f3d0" stroke="#10b981" stroke-width="1"/>' +
      '<rect x="3" y="10" width="32" height="5" rx="2.5" fill="#fbcfe8"/>' +
      '<path d="M4 11 C4 4 10 1 19 1 C28 1 34 4 34 11 Z" fill="#a7f3d0" stroke="#10b981" stroke-width="1"/>' +
      '</g>' +
      '</svg>'
    ));

    // Gently floating marshmallows & macarons in the open corners of .m3h-win
    [
      { l: '4%',  t: '18%', w: 34, h: 34, d: 4.8, dl: -0.5, svg: marshmallowSvg('#f472b6') },
      { r: '5%',  t: '17%', w: 42, h: 30, d: 5.4, dl: -1.8, svg: macaronSvg('#bae6fd', '#38bdf8', '#fbcfe8') },
      { l: '8%',  t: '54%', w: 40, h: 28, d: 5.1, dl: -2.6, svg: macaronSvg('#fbcfe8', '#ec4899', '#fffbeb'), mobHide: true },
      { r: '6%',  t: '52%', w: 32, h: 32, d: 4.6, dl: -1.1, svg: marshmallowSvg('#6ee7b7'), mobHide: true }
    ].forEach(function (t) {
      var n = el('div', 'nn8-win-treat' + (t.mobHide ? ' nn8-mob-hide' : ''), t.svg);
      if (t.l) n.style.left = t.l;
      if (t.r) n.style.right = t.r;
      n.style.top = t.t;
      n.style.width = t.w + 'px';
      n.style.height = t.h + 'px';
      n.style.setProperty('--d', t.d + 's');
      n.style.setProperty('--dl', t.dl + 's');
      layer.appendChild(n);
    });

    // Colorful pastel sprinkles inside .m3h-win margins
    [
      [14, 14, '#ec4899', 22], [28, 12, '#10b981', -30], [72, 13, '#38bdf8', 42],
      [86, 15, '#fbbf24', -18], [16, 74, '#a78bfa', 36], [84, 72, '#f472b6', -40]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn8-sprinkle' + (i >= 4 ? ' nn8-mob-hide' : ''));
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.setProperty('--col', s[2]);
      sp.style.setProperty('--rot', s[3] + 'deg');
      sp.style.setProperty('--d', '4.2s');
      sp.style.setProperty('--dl', (-i * 0.5).toFixed(2) + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): pastel lollipop beside #cat-title + floating sweets & sprinkles below #cats
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn8-title-pop', lollipopSvg('#fbcfe8', '#ec4899')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn8-shop-layer');
    [
      { l: '18%', t: '88px',  w: 38, h: 50, d: 5.0, dl: -0.6, svg: lollipopSvg('#fbcfe8', '#ec4899') },
      { l: '38%', t: '104px', w: 42, h: 30, d: 5.4, dl: -1.8, svg: macaronSvg('#a7f3d0', '#10b981', '#fffbeb'), mobHide: true },
      { r: '36%', t: '96px',  w: 32, h: 32, d: 4.8, dl: -2.4, svg: marshmallowSvg('#f472b6'), mobHide: true },
      { r: '18%', t: '100px', w: 42, h: 30, d: 5.2, dl: -1.1, svg: macaronSvg('#fbcfe8', '#ec4899', '#a7f3d0'), mobHide: true },
      { r: '2.5%',t: '98px',  w: 40, h: 52, d: 5.1, dl: -2.0, svg: lollipopSvg('#a7f3d0', '#10b981') }
    ].forEach(function (t) {
      var n = el('div', 'nn8-shop-treat' + (t.mobHide ? ' nn8-mob-hide' : ''), t.svg);
      if (t.l) n.style.left = t.l;
      if (t.r) n.style.right = t.r;
      n.style.top = t.t;
      n.style.width = t.w + 'px';
      n.style.height = t.h + 'px';
      n.style.setProperty('--d', t.d + 's');
      n.style.setProperty('--dl', t.dl + 's');
      shopLayer.appendChild(n);
    });
    [
      [4, 14, '#f472b6', 26], [26, 11, '#34d399', -32], [52, 10, '#fbbf24', 44],
      [74, 12, '#38bdf8', -24], [95, 16, '#a78bfa', 38]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn8-sprinkle' + (i >= 3 ? ' nn8-mob-hide' : ''));
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.setProperty('--col', s[2]);
      sp.style.setProperty('--rot', s[3] + 'deg');
      sp.style.setProperty('--dl', (-i * 0.6).toFixed(2) + 's');
      shopLayer.appendChild(sp);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent pastel swirl lollipop + macaron corner treats
  function decorateCards() {
    var popCols = [
      ['#fbcfe8', '#ec4899'],
      ['#a7f3d0', '#10b981'],
      ['#bae6fd', '#0284c7'],
      ['#ddd6fe', '#8b5cf6']
    ];
    var macCols = [
      ['#a7f3d0', '#10b981', '#fffbeb'],
      ['#fbcfe8', '#ec4899', '#fffbeb'],
      ['#fef08a', '#f59e0b', '#fbcfe8'],
      ['#bae6fd', '#38bdf8', '#fffbeb']
    ];
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn8) return;
      card.dataset.nn8 = '1';

      var pc = popCols[idx % popCols.length];
      var pop = el('div', 'nn8-card-pop', lollipopSvg(pc[0], pc[1]));
      pop.style.setProperty('--d', (4.1 + (idx % 3) * 0.45).toFixed(2) + 's');
      pop.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(pop);

      var mc = macCols[idx % macCols.length];
      card.appendChild(el('div', 'nn8-card-mac', macaronSvg(mc[0], mc[1], mc[2])));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
