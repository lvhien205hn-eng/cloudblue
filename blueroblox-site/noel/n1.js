(function () {
  if (document.documentElement.classList.contains('nn1')) return;
  document.documentElement.classList.add('nn1');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Faceted metallic gold 5-point Christmas star SVG
  function star5Svg(id) {
    return (
      '<svg viewBox="0 0 40 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn1-g' + id + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fffdf0"/>' +
      '<stop offset="38%" stop-color="#fde047"/>' +
      '<stop offset="72%" stop-color="#f5b400"/>' +
      '<stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient></defs>' +
      '<polygon points="20,2 25.1,13.4 37.6,14.8 28.2,23.2 30.8,35.6 20,29.3 9.2,35.6 11.8,23.2 2.4,14.8 14.9,13.4" ' +
      'fill="url(#nn1-g' + id + ')" stroke="#b45309" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<polygon points="20,2 20,20 14.9,13.4" fill="#fffbeb" opacity="0.65"/>' +
      '<polygon points="20,2 25.1,13.4 20,20" fill="#fde047" opacity="0.45"/>' +
      '<polygon points="37.6,14.8 20,20 28.2,23.2" fill="#d97706" opacity="0.35"/>' +
      '<circle cx="20" cy="19.5" r="2.2" fill="#fffef5" opacity="0.9"/>' +
      '</svg>'
    );
  }

  // Sculpted 8-point Bethlehem Christmas starburst SVG
  function star8Svg(id) {
    return (
      '<svg viewBox="0 0 44 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn1-r' + id + '" cx="45%" cy="40%" r="60%">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="40%" stop-color="#fde047"/>' +
      '<stop offset="78%" stop-color="#f5b400"/>' +
      '<stop offset="100%" stop-color="#b45309"/>' +
      '</radialGradient></defs>' +
      '<path d="M22 1 L25.6 14.8 L35.5 8.5 L29.2 18.4 L43 22 L29.2 25.6 L35.5 35.5 L25.6 29.2 L22 43 L18.4 29.2 L8.5 35.5 L14.8 25.6 L1 22 L14.8 18.4 L8.5 8.5 L18.4 14.8 Z" ' +
      'fill="url(#nn1-r' + id + ')" stroke="#b45309" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<circle cx="22" cy="22" r="3.4" fill="#fffdf5"/>' +
      '</svg>'
    );
  }

  // 4-point crisp sparkle SVG
  function glintSvg() {
    return (
      '<svg viewBox="0 0 24 24" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M12 1 L14.5 9.5 L23 12 L14.5 14.5 L12 23 L9.5 14.5 L1 12 L9.5 9.5 Z" ' +
      'fill="#fff7cc" stroke="#f5b400" stroke-width="1"/>' +
      '</svg>'
    );
  }

  function makeStrand(spec, uid) {
    var cls = 'nn1-strand' + (spec.mobHide ? ' nn1-mob-hide' : '');
    var wrap = el('div', cls);
    wrap.style.left = spec.x + '%';
    wrap.style.setProperty('--len', spec.len + 'px');
    wrap.style.setProperty('--sz', spec.sz + 'px');
    wrap.style.setProperty('--d', spec.d + 's');
    wrap.style.setProperty('--dl', spec.dl + 's');
    wrap.style.setProperty('--td', spec.td + 's');
    wrap.style.setProperty('--tdl', spec.tdl + 's');

    var thread = el('span', 'nn1-thread');
    var drop = el('span', 'nn1-star-drop', spec.kind === 8 ? star8Svg(uid) : star5Svg(uid));
    wrap.appendChild(thread);
    wrap.appendChild(drop);
    return wrap;
  }

  // 1. Top golden star curtain inside header sky zone (y: 36..102 on PC — strictly clear of #cc-box, sidebar logo & auth buttons)
  var curtain = el('div', 'nn1-curtain');
  curtain.id = 'nx-n1-curtain';
  curtain.appendChild(el('div', 'nn1-top-wire',
    '<svg viewBox="0 0 1200 20" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
    '<path d="M0 2 Q100 16 200 3 Q300 17 400 3 Q500 16 600 3 Q700 17 800 3 Q900 16 1000 3 Q1100 16 1200 2" ' +
    'fill="none" stroke="#f5b400" stroke-width="2.2" opacity="0.9"/>' +
    '<path d="M0 1 Q150 10 300 2 Q450 10 600 2 Q750 10 900 2 Q1050 10 1200 1" ' +
    'fill="none" stroke="#fef08a" stroke-width="1.1" stroke-dasharray="4 6" opacity="0.9"/>' +
    '</svg>'
  ));

  var topStrands = [
    { x: 2.5, len: 36, sz: 24, kind: 8, d: 4.4, dl: -0.6, td: 2.6, tdl: -0.2, mobHide: true },
    { x: 8,   len: 20, sz: 18, kind: 5, d: 5.0, dl: -1.8, td: 3.1, tdl: -0.9, mobHide: true },
    { x: 14,  len: 38, sz: 26, kind: 5, d: 4.7, dl: -2.5, td: 2.8, tdl: -1.4, mobHide: true },
    { x: 20.5,len: 24, sz: 20, kind: 8, d: 4.1, dl: -0.9, td: 2.5, tdl: -0.4, mobHide: true },
    { x: 27,  len: 36, sz: 24, kind: 5, d: 5.3, dl: -3.1, td: 3.0, tdl: -1.8, mobHide: true },
    { x: 33.5,len: 18, sz: 18, kind: 5, d: 4.5, dl: -1.4, td: 2.7, tdl: -0.6, mobHide: true },
    { x: 40,  len: 34, sz: 24, kind: 8, d: 4.8, dl: -2.2, td: 2.9, tdl: -1.1, mobHide: true },
    { x: 46,  len: 22, sz: 20, kind: 5, d: 4.2, dl: -0.4, td: 2.4, tdl: -1.6 },
    { x: 52,  len: 32, sz: 22, kind: 8, d: 5.1, dl: -2.9, td: 3.2, tdl: -0.7 },
    { x: 97.2,len: 36, sz: 22, kind: 8, d: 4.8, dl: -1.5, td: 2.7, tdl: -0.5 }
  ];
  topStrands.forEach(function (s, i) {
    curtain.appendChild(makeStrand(s, 't' + i));
  });
  document.body.appendChild(curtain);

  // 2. Hero sky window (.m3h-win): rich golden star curtain framing untouched .m3h-logo + golden festive pine silhouettes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn1-win-layer');

    // Top metallic gold garland valance inside .m3h-win
    layer.appendChild(el('div', 'nn1-win-valance',
      '<svg viewBox="0 0 540 36" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L540 0 L540 10 Q472 28 405 10 Q338 28 270 10 Q202 28 135 10 Q68 28 0 10 Z" fill="#f5b400" opacity="0.22"/>' +
      '<path d="M0 6 Q68 26 135 8 Q202 26 270 8 Q338 26 405 8 Q472 26 540 6" fill="none" stroke="#f5b400" stroke-width="2.4"/>' +
      '<path d="M0 10 Q68 30 135 12 Q202 30 270 12 Q338 30 405 12 Q472 30 540 10" fill="none" stroke="#fffbeb" stroke-width="1.2" stroke-dasharray="3 5"/>' +
      '<circle cx="68" cy="18" r="3.5" fill="#fffdf0" stroke="#d97706" stroke-width="1"/>' +
      '<circle cx="202" cy="18" r="3.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>' +
      '<circle cx="338" cy="18" r="3.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>' +
      '<circle cx="472" cy="18" r="3.5" fill="#fffdf0" stroke="#d97706" stroke-width="1"/>' +
      '</svg>'
    ));

    // Curtain of hanging gold stars inside .m3h-win (long on outer flanks, shorter above center logo)
    var winCurtain = el('div', 'nn1-win-curtain');
    var winStrands = [
      { x: 5,  len: 148, sz: 30, kind: 8, d: 4.5, dl: -0.5, td: 2.5, tdl: -0.2 },
      { x: 13, len: 92,  sz: 24, kind: 5, d: 5.1, dl: -1.9, td: 2.9, tdl: -0.8 },
      { x: 22, len: 62,  sz: 22, kind: 5, d: 4.3, dl: -2.7, td: 2.6, tdl: -1.3, mobHide: true },
      { x: 33, len: 46,  sz: 24, kind: 8, d: 4.8, dl: -1.1, td: 3.1, tdl: -0.4 },
      { x: 48, len: 34,  sz: 20, kind: 5, d: 4.2, dl: -2.2, td: 2.7, tdl: -1.0, mobHide: true },
      { x: 63, len: 48,  sz: 24, kind: 8, d: 4.9, dl: -0.8, td: 2.5, tdl: -1.6 },
      { x: 75, len: 64,  sz: 22, kind: 5, d: 4.4, dl: -3.0, td: 2.8, tdl: -0.5, mobHide: true },
      { x: 84, len: 98,  sz: 26, kind: 5, d: 5.0, dl: -1.4, td: 3.0, tdl: -1.2 },
      { x: 92, len: 152, sz: 32, kind: 8, d: 4.6, dl: -2.4, td: 2.4, tdl: -0.7 }
    ];
    winStrands.forEach(function (s, i) {
      winCurtain.appendChild(makeStrand(s, 'w' + i));
    });
    layer.appendChild(winCurtain);

    // Golden-trimmed snowy pine trees at bottom-left and bottom-right of .m3h-win
    layer.appendChild(el('div', 'nn1-win-bottom',
      '<svg viewBox="0 0 540 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn1-gold-tree" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fde047"/>' +
      '<stop offset="55%" stop-color="#f5b400"/>' +
      '<stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn1-snow" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>' +
      '<stop offset="100%" stop-color="#dbeafe" stop-opacity="0.92"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M0 112 L0 86 Q135 66 270 86 Q405 104 540 82 L540 112 Z" fill="url(#nn1-snow)"/>' +
      '<path d="M0 86 Q135 66 270 86 Q405 104 540 82" fill="none" stroke="#f5b400" stroke-width="2" opacity="0.72"/>' +
      '<g transform="translate(18,14)">' +
      '<polygon points="36,12 10,56 62,56" fill="#0f5132" stroke="#f5b400" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<polygon points="36,30 4,82 68,82" fill="#14532d" stroke="#f5b400" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M18 46 Q36 56 54 46 M10 70 Q36 82 62 70" fill="none" stroke="#fde047" stroke-width="2" stroke-dasharray="3 4"/>' +
      '<circle cx="24" cy="48" r="3" fill="#fffdf0"/><circle cx="48" cy="50" r="3" fill="#f5b400"/>' +
      '<circle cx="36" cy="68" r="3.4" fill="#fde047"/><circle cx="20" cy="74" r="3" fill="#fffdf0"/><circle cx="52" cy="73" r="3" fill="#f5b400"/>' +
      '<polygon points="36,0 38.6,6.8 45.8,7.4 40.2,12 42,19 36,15.2 30,19 31.8,12 26.2,7.4 33.4,6.8" fill="url(#nn1-gold-tree)" stroke="#b45309" stroke-width="0.9"/>' +
      '</g>' +
      '<g transform="translate(86,44)">' +
      '<polygon points="22,8 4,46 40,46" fill="#166534" stroke="#f5b400" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<circle cx="22" cy="28" r="2.6" fill="#fde047"/><circle cx="15" cy="39" r="2.4" fill="#fffdf0"/><circle cx="29" cy="38" r="2.4" fill="#f5b400"/>' +
      '<polygon points="22,0 24,5 29,5.4 25,8.5 26.2,13.2 22,10.5 17.8,13.2 19,8.5 15,5.4 20,5" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '</g>' +
      '<g transform="translate(450,12)">' +
      '<polygon points="36,12 10,56 62,56" fill="#0f5132" stroke="#f5b400" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<polygon points="36,30 4,84 68,84" fill="#14532d" stroke="#f5b400" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M18 46 Q36 56 54 46 M10 70 Q36 82 62 70" fill="none" stroke="#fde047" stroke-width="2" stroke-dasharray="3 4"/>' +
      '<circle cx="25" cy="49" r="3" fill="#f5b400"/><circle cx="48" cy="48" r="3" fill="#fffdf0"/>' +
      '<circle cx="36" cy="69" r="3.4" fill="#fde047"/><circle cx="20" cy="75" r="3" fill="#f5b400"/><circle cx="52" cy="75" r="3" fill="#fffdf0"/>' +
      '<polygon points="36,0 38.6,6.8 45.8,7.4 40.2,12 42,19 36,15.2 30,19 31.8,12 26.2,7.4 33.4,6.8" fill="url(#nn1-gold-tree)" stroke="#b45309" stroke-width="0.9"/>' +
      '</g>' +
      '<g transform="translate(408,46)">' +
      '<polygon points="22,8 4,46 40,46" fill="#166534" stroke="#f5b400" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<circle cx="22" cy="28" r="2.6" fill="#fde047"/><circle cx="15" cy="39" r="2.4" fill="#f5b400"/><circle cx="29" cy="39" r="2.4" fill="#fffdf0"/>' +
      '<polygon points="22,0 24,5 29,5.4 25,8.5 26.2,13.2 22,10.5 17.8,13.2 19,8.5 15,5.4 20,5" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '</g>' +
      '<g transform="translate(132,76)">' +
      '<rect x="0" y="6" width="22" height="18" rx="2.5" fill="#f5b400" stroke="#b45309" stroke-width="1.2"/>' +
      '<rect x="9" y="6" width="4" height="18" fill="#fffbeb"/>' +
      '<rect x="0" y="13" width="22" height="4" fill="#fffbeb"/>' +
      '<path d="M11 6 C6 1 3 5 9 6 M11 6 C16 1 19 5 13 6" fill="none" stroke="#fffbeb" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(382,76)">' +
      '<rect x="0" y="6" width="22" height="18" rx="2.5" fill="#d97706" stroke="#92400e" stroke-width="1.2"/>' +
      '<rect x="9" y="6" width="4" height="18" fill="#fde047"/>' +
      '<rect x="0" y="13" width="22" height="4" fill="#fde047"/>' +
      '<path d="M11 6 C6 1 3 5 9 6 M11 6 C16 1 19 5 13 6" fill="none" stroke="#fde047" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    ));

    // Twinkling star glints scattered around the margins of .m3h-win
    var glints = [
      [11, 52, 16, 2.8, -0.4], [87, 56, 18, 3.3, -1.5], [20, 74, 14, 2.6, -2.1],
      [78, 76, 16, 3.0, -0.9], [41, 14, 14, 2.5, -1.8], [58, 12, 15, 3.1, -0.3]
    ];
    glints.forEach(function (g, i) {
      var sp = el('span', 'nn1-glint' + (i >= 4 ? ' nn1-mob-hide' : ''), glintSvg());
      sp.style.left = g[0] + '%';
      sp.style.top = g[1] + '%';
      sp.style.width = g[2] + 'px';
      sp.style.height = g[2] + 'px';
      sp.style.setProperty('--d', g[3] + 's');
      sp.style.setProperty('--dl', g[4] + 's');
      layer.appendChild(sp);
    });

    // Gentle falling golden stardust inside .m3h-win
    var dust = [
      [8, 6, 5.8, -0.8, 14], [18, 5, 6.4, -2.2, -12], [29, 7, 5.4, -3.5, 10],
      [71, 6, 6.1, -1.4, -14], [82, 5, 5.6, -4.1, 12], [93, 7, 6.5, -2.7, -10]
    ];
    dust.forEach(function (d, i) {
      var p = el('span', 'nn1-dust' + (i >= 4 ? ' nn1-mob-hide' : ''));
      p.style.left = d[0] + '%';
      p.style.width = d[1] + 'px';
      p.style.height = d[1] + 'px';
      p.style.setProperty('--d', d[2] + 's');
      p.style.setProperty('--dl', d[3] + 's');
      p.style.setProperty('--dx', d[4] + 'px');
      layer.appendChild(p);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): golden star curtain hanging cleanly BELOW #cats bar + title crest
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn1-title-star', star8Svg('title')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn1-shop-layer');
    var shopCurtain = el('div', 'nn1-shop-curtain');
    shopCurtain.appendChild(el('div', 'nn1-top-wire',
      '<svg viewBox="0 0 1200 20" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 3 Q150 16 300 4 Q450 16 600 4 Q750 16 900 4 Q1050 16 1200 3" fill="none" stroke="#f5b400" stroke-width="1.8" opacity="0.65"/>' +
      '</svg>'
    ));
    var shopStrands = [
      { x: 2.5, len: 84, sz: 26, kind: 8, d: 4.8, dl: -0.7, td: 2.7, tdl: -0.3 },
      { x: 16,  len: 48, sz: 20, kind: 5, d: 5.2, dl: -2.1, td: 3.0, tdl: -1.2, mobHide: true },
      { x: 35,  len: 64, sz: 24, kind: 8, d: 4.5, dl: -1.4, td: 2.5, tdl: -0.8, mobHide: true },
      { x: 56,  len: 52, sz: 20, kind: 5, d: 4.9, dl: -2.8, td: 2.9, tdl: -1.5, mobHide: true },
      { x: 76,  len: 66, sz: 24, kind: 8, d: 4.4, dl: -0.9, td: 2.6, tdl: -0.4, mobHide: true },
      { x: 96.5,len: 86, sz: 26, kind: 8, d: 5.0, dl: -1.9, td: 2.8, tdl: -1.1 }
    ];
    shopStrands.forEach(function (s, i) {
      shopCurtain.appendChild(makeStrand(s, 's' + i));
    });
    shopLayer.appendChild(shopCurtain);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent hanging golden star charms (re-render safe)
  function decorateCards() {
    var cards = document.querySelectorAll('#grid > article');
    cards.forEach(function (card, idx) {
      if (card.dataset.nn1) return;
      card.dataset.nn1 = '1';

      var dropR = el('div', 'nn1-card-drop');
      dropR.style.setProperty('--clen', (20 + (idx % 3) * 8) + 'px');
      dropR.style.setProperty('--csz', (22 + (idx % 2) * 3) + 'px');
      dropR.style.setProperty('--d', (4.0 + (idx % 3) * 0.45).toFixed(2) + 's');
      dropR.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
      dropR.style.setProperty('--td', (2.5 + (idx % 3) * 0.3).toFixed(2) + 's');
      dropR.appendChild(el('span', 'nn1-card-line'));
      dropR.appendChild(el('span', 'nn1-card-star', idx % 2 === 0 ? star8Svg('cr' + idx) : star5Svg('cr' + idx)));
      card.appendChild(dropR);

      var dropL = el('div', 'nn1-card-drop nn1-card-drop-l nn1-mob-hide');
      dropL.style.setProperty('--clen', (14 + ((idx + 1) % 3) * 6) + 'px');
      dropL.style.setProperty('--csz', '18px');
      dropL.style.setProperty('--d', (4.5 + (idx % 3) * 0.4).toFixed(2) + 's');
      dropL.style.setProperty('--dl', (-(idx * 0.9 + 0.5)).toFixed(2) + 's');
      dropL.style.setProperty('--td', '2.8s');
      dropL.appendChild(el('span', 'nn1-card-line'));
      dropL.appendChild(el('span', 'nn1-card-star', star5Svg('cl' + idx)));
      card.appendChild(dropL);
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
