(function () {
  if (document.documentElement.classList.contains('nn22')) return;
  document.documentElement.classList.add('nn22');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // 1) Iced Star Cookie (golden biscuit base + white royal icing + red & green sugar pearls)
  function cookieStarSvg(uid) {
    return (
      '<svg viewBox="0 0 54 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn22-cs' + uid + '" cx="38%" cy="35%" r="68%">' +
      '<stop offset="0%" stop-color="#eab676"/><stop offset="70%" stop-color="#c68642"/><stop offset="100%" stop-color="#9a5b25"/>' +
      '</radialGradient></defs>' +
      '<polygon points="27,3 33.8,17.5 49.6,19.4 38,30.4 41,46 27,38.4 13,46 16,30.4 4.4,19.4 20.2,17.5" ' +
      'fill="url(#nn22-cs' + uid + ')" stroke="#7c4417" stroke-width="2" stroke-linejoin="round"/>' +
      '<polygon points="27,8.5 32.1,19.4 44,20.8 35.3,29.1 37.5,40.8 27,35.1 16.5,40.8 18.7,29.1 10,20.8 21.9,19.4" ' +
      'fill="#fffdf8" stroke="#f1e4d1" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<circle cx="27" cy="25.5" r="3.2" fill="#dc2626"/>' +
      '<circle cx="27" cy="15.5" r="2" fill="#16a34a"/>' +
      '<circle cx="36" cy="23.5" r="2" fill="#0284c7"/>' +
      '<circle cx="18" cy="23.5" r="2" fill="#0284c7"/>' +
      '<circle cx="32.5" cy="33.5" r="2" fill="#16a34a"/>' +
      '<circle cx="21.5" cy="33.5" r="2" fill="#dc2626"/>' +
      '<path d="M22 18 Q25 14 29 17" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round" opacity="0.8"/>' +
      '</svg>'
    );
  }

  // 2) Iced Pine Tree Cookie (biscuit base + glossy green icing + white piped garland + red sugar beads)
  function cookieTreeSvg(uid) {
    return (
      '<svg viewBox="0 0 54 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn22-ct' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#e5ae6e"/><stop offset="100%" stop-color="#9a5b25"/>' +
      '</linearGradient></defs>' +
      '<path d="M27 3 L41 21 L35 21 L45 35 L38 35 L48 48 L32 48 L32 55 L22 55 L22 48 L6 48 L16 35 L9 35 L19 21 L13 21 Z" ' +
      'fill="url(#nn22-ct' + uid + ')" stroke="#7c4417" stroke-width="2" stroke-linejoin="round"/>' +
      '<path d="M27 8 L37 20 L32 20 L40.5 33 L34.5 33 L43 44.5 L11 44.5 L19.5 33 L13.5 33 L22 20 L17 20 Z" ' +
      'fill="#16a34a" stroke="#fffdf7" stroke-width="2" stroke-linejoin="round"/>' +
      '<path d="M18 24 Q27 29 36 24 M14 37 Q27 42 40 37" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="27" cy="14" r="2.6" fill="#fde047"/>' +
      '<circle cx="22" cy="27" r="2.2" fill="#dc2626"/>' +
      '<circle cx="32" cy="26" r="2.2" fill="#fffdf7"/>' +
      '<circle cx="27" cy="36" r="2.4" fill="#dc2626"/>' +
      '<circle cx="19" cy="40" r="2.1" fill="#fde047"/>' +
      '<circle cx="35" cy="40" r="2.1" fill="#dc2626"/>' +
      '</svg>'
    );
  }

  // 3) Iced Snowman Cookie (biscuit outline + white icing body + red icing scarf + blue icing hat)
  function cookieSnowmanSvg(uid) {
    return (
      '<svg viewBox="0 0 54 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn22-cm' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#e5ae6e"/><stop offset="100%" stop-color="#9a5b25"/>' +
      '</linearGradient></defs>' +
      '<path d="M27 4 C34 4 38 10 38 18 C38 22 36 25 34 27 C41 30 45 37 45 44 C45 51 37 55 27 55 C17 55 9 51 9 44 C9 37 13 30 20 27 C18 25 16 22 16 18 C16 10 20 4 27 4 Z" ' +
      'fill="url(#nn22-cm' + uid + ')" stroke="#7c4417" stroke-width="2"/>' +
      '<circle cx="27" cy="42" r="11.5" fill="#fffdf8"/>' +
      '<circle cx="27" cy="21" r="8.8" fill="#fffdf8"/>' +
      '<path d="M18.5 16 C18.5 8.5 35.5 8.5 35.5 16 Z" fill="#0284c7"/>' +
      '<rect x="17" y="14.5" width="20" height="3.2" rx="1.6" fill="#fffdf8"/>' +
      '<rect x="19" y="28.5" width="16" height="4.5" rx="2.2" fill="#dc2626"/>' +
      '<circle cx="24" cy="20" r="1.4" fill="#3b220c"/>' +
      '<circle cx="30" cy="20" r="1.4" fill="#3b220c"/>' +
      '<circle cx="27" cy="23" r="1.6" fill="#f97316"/>' +
      '<circle cx="27" cy="38" r="1.8" fill="#16a34a"/>' +
      '<circle cx="27" cy="44" r="1.8" fill="#dc2626"/>' +
      '</svg>'
    );
  }

  // 4) Red-iced Snowflake Round Cookie (biscuit rim + crimson icing + white piped snowflake)
  function cookieRoundSvg(uid) {
    return (
      '<svg viewBox="0 0 54 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="27" cy="27" r="23" fill="#c68642" stroke="#7c4417" stroke-width="2"/>' +
      '<circle cx="27" cy="27" r="18.5" fill="#dc2626" stroke="#fffdf8" stroke-width="2.2" stroke-dasharray="4 3"/>' +
      '<g stroke="#ffffff" stroke-width="2" stroke-linecap="round">' +
      '<line x1="27" y1="13" x2="27" y2="41"/>' +
      '<line x1="15" y1="20" x2="39" y2="34"/>' +
      '<line x1="39" y1="20" x2="15" y2="34"/>' +
      '</g>' +
      '<circle cx="27" cy="27" r="3" fill="#fef08a"/>' +
      '</svg>'
    );
  }

  function sparkleSvg(col) {
    return (
      '<svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M10 1 L12.2 7.8 L19 10 L12.2 12.2 L10 19 L7.8 12.2 L1 10 L7.8 7.8 Z" fill="' + col + '" stroke="#ffffff" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: piped royal-icing trims + rows of iced Christmas cookies along top, bottom, and side corners + sugar crystal sparkles
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn22-win-layer');

    // Top piped white royal-icing lace & hanging ribbon with cookie row
    layer.appendChild(el('div', 'nn22-win-top',
      '<svg viewBox="0 0 640 78" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Scalloped cream-white royal icing ruffle -->' +
      '<path d="M0 0 L640 0 L640 16 Q600 32 560 16 Q520 32 480 16 Q440 32 400 16 Q360 32 320 16 Q280 32 240 16 Q200 32 160 16 Q120 32 80 16 Q40 32 0 16 Z" fill="#fffdf7"/>' +
      '<path d="M0 16 Q40 32 80 16 Q120 32 160 16 Q200 32 240 16 Q280 32 320 16 Q360 32 400 16 Q440 32 480 16 Q520 32 560 16 Q600 32 640 16" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="5 4"/>' +
      '<!-- Colored sugar sprinkle dots along top icing -->' +
      '<circle cx="40" cy="13" r="3" fill="#dc2626"/><circle cx="120" cy="13" r="3" fill="#16a34a"/>' +
      '<circle cx="200" cy="13" r="3" fill="#0284c7"/><circle cx="280" cy="13" r="3" fill="#dc2626"/>' +
      '<circle cx="360" cy="13" r="3" fill="#16a34a"/><circle cx="440" cy="13" r="3" fill="#0284c7"/>' +
      '<circle cx="520" cy="13" r="3" fill="#dc2626"/><circle cx="600" cy="13" r="3" fill="#16a34a"/>' +
      '<!-- Red baker twine swag -->' +
      '<path d="M0 24 Q160 44 320 26 Q480 44 640 24" fill="none" stroke="#c68642" stroke-width="2"/>' +
      '</svg>'
    ));

    // Bottom cookie tray band with lined iced cookies & sugar dust (strictly below .m3h-logo)
    layer.appendChild(el('div', 'nn22-win-bot',
      '<svg viewBox="0 0 640 92" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 92 L0 54 Q160 42 320 54 Q480 66 640 50 L640 92 Z" fill="#fffdf7" opacity="0.94"/>' +
      '<path d="M0 54 Q160 42 320 54 Q480 66 640 50" fill="none" stroke="#d99b52" stroke-width="2.4"/>' +
      '<path d="M0 60 Q160 48 320 60 Q480 72 640 56" fill="none" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="6 5"/>' +
      '<!-- Sugar sprinkles on bottom cream band -->' +
      '<rect x="112" y="72" width="8" height="3.2" rx="1.6" transform="rotate(-24 116 73)" fill="#dc2626"/>' +
      '<rect x="196" y="76" width="8" height="3.2" rx="1.6" transform="rotate(28 200 77)" fill="#16a34a"/>' +
      '<rect x="288" y="74" width="8" height="3.2" rx="1.6" transform="rotate(-15 292 75)" fill="#0284c7"/>' +
      '<rect x="352" y="78" width="8" height="3.2" rx="1.6" transform="rotate(20 356 79)" fill="#dc2626"/>' +
      '<rect x="442" y="74" width="8" height="3.2" rx="1.6" transform="rotate(-28 446 75)" fill="#16a34a"/>' +
      '<rect x="528" y="72" width="8" height="3.2" rx="1.6" transform="rotate(18 532 73)" fill="#f59e0b"/>' +
      '<circle cx="156" cy="79" r="2.6" fill="#f43f5e"/><circle cx="242" cy="72" r="2.6" fill="#f59e0b"/>' +
      '<circle cx="322" cy="80" r="2.6" fill="#16a34a"/><circle cx="400" cy="72" r="2.6" fill="#0284c7"/>' +
      '<circle cx="486" cy="79" r="2.6" fill="#dc2626"/>' +
      '</svg>'
    ));

    // Positioned richly illustrated cookies framing perimeter of .m3h-win (clear of center .m3h-logo)
    var winCookies = [
      // Top row
      { x: 3,  y: 3,  w: 50, fn: cookieStarSvg,    d: 4.2, dl: -0.4 },
      { x: 18, y: 2,  w: 46, fn: cookieTreeSvg,    d: 4.8, dl: -1.6, mobHide: true },
      { x: 46, y: 1,  w: 42, fn: cookieRoundSvg,   d: 4.5, dl: -2.2, mobHide: true },
      { x: 75, y: 2,  w: 46, fn: cookieSnowmanSvg, d: 4.1, dl: -0.9, mobHide: true },
      { r: 3,  y: 3,  w: 50, fn: cookieTreeSvg,    d: 4.6, dl: -1.8 },
      // Bottom row
      { x: 3,  y: 78, w: 58, fn: cookieTreeSvg,    d: 4.0, dl: -0.6 },
      { x: 15, y: 80, w: 50, fn: cookieStarSvg,    d: 4.7, dl: -2.1 },
      { x: 28, y: 81, w: 48, fn: cookieRoundSvg,   d: 4.3, dl: -1.2, mobHide: true },
      { x: 64, y: 81, w: 48, fn: cookieStarSvg,    d: 4.6, dl: -2.6, mobHide: true },
      { r: 15, y: 80, w: 50, fn: cookieSnowmanSvg, d: 4.2, dl: -0.8 },
      { r: 3,  y: 78, w: 56, fn: cookieRoundSvg,   d: 4.9, dl: -1.5 }
    ];
    winCookies.forEach(function (c, i) {
      var box = el('div', 'nn22-side-cookie' + (c.mobHide ? ' nn22-mob-hide' : ''), c.fn('w' + i));
      if (c.r != null) box.style.right = c.r + '%';
      else box.style.left = c.x + '%';
      box.style.top = c.y + '%';
      box.style.width = c.w + 'px';
      box.style.height = c.w + 'px';
      box.style.setProperty('--d', c.d + 's');
      box.style.setProperty('--dl', c.dl + 's');
      layer.appendChild(box);
    });

    // Twinkling sugar crystal sparkles along left/right edges
    var sugars = [
      [7, 36, 16, '#fffdf7', 2.6, -0.3], [12, 58, 14, '#fde047', 3.1, -1.4],
      [88, 34, 16, '#fffdf7', 2.8, -0.9], [92, 56, 15, '#fda4af', 3.0, -2.0],
      [34, 12, 13, '#fde047', 2.5, -1.1], [63, 12, 13, '#fffdf7', 2.9, -0.5]
    ];
    sugars.forEach(function (s, i) {
      var sp = el('span', 'nn22-sugar' + (i >= 4 ? ' nn22-mob-hide' : ''), sparkleSvg(s[3]));
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.width = s[2] + 'px';
      sp.style.height = s[2] + 'px';
      sp.style.setProperty('--d', s[4] + 's');
      sp.style.setProperty('--dl', s[5] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): cookie garland in sky below #cats + star cookie emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn22-title-ck', cookieStarSvg('ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn22-shop-layer');
    var garland = el('div', 'nn22-shop-garland');
    garland.appendChild(el('div', 'nn22-garland-wire',
      '<svg viewBox="0 0 1200 32" preserveAspectRatio="none" width="100%" height="32" xmlns="' + NS + '">' +
      '<path d="M0 4 Q150 26 300 6 Q450 26 600 6 Q750 26 900 6 Q1050 26 1200 4" fill="none" stroke="#c68642" stroke-width="2.2"/>' +
      '<path d="M0 6 Q150 28 300 8 Q450 28 600 8 Q750 28 900 8 Q1050 28 1200 6" fill="none" stroke="#ffffff" stroke-width="1.4" stroke-dasharray="5 6"/>' +
      '</svg>'
    ));
    var shopCookies = [
      { x: 16, y: 16, w: 38, fn: cookieTreeSvg },
      { x: 36, y: 12, w: 38, fn: cookieSnowmanSvg, mobHide: true },
      { x: 56, y: 16, w: 36, fn: cookieRoundSvg, mobHide: true },
      { x: 75, y: 12, w: 38, fn: cookieStarSvg, mobHide: true },
      { x: 93, y: 10, w: 40, fn: cookieTreeSvg }
    ];
    shopCookies.forEach(function (c, i) {
      var b = el('div', 'nn22-side-cookie' + (c.mobHide ? ' nn22-mob-hide' : ''), c.fn('s' + i));
      b.style.left = c.x + '%';
      b.style.top = c.y + 'px';
      b.style.width = c.w + 'px';
      b.style.height = c.w + 'px';
      b.style.setProperty('--d', (4.0 + (i % 3) * 0.45) + 's');
      b.style.setProperty('--dl', (-i * 0.6) + 's');
      garland.appendChild(b);
    });
    shopLayer.appendChild(garland);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): alternating iced Christmas cookies at top-right + sugar sprinkles at top-left
  var cardFns = [cookieStarSvg, cookieTreeSvg, cookieSnowmanSvg, cookieRoundSvg];
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn22) return;
      card.dataset.nn22 = '1';
      var ck = el('div', 'nn22-card-ck', cardFns[idx % cardFns.length]('c' + idx));
      ck.style.setProperty('--d', (3.9 + (idx % 3) * 0.45).toFixed(2) + 's');
      ck.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(ck);

      var sp = el('div', 'nn22-card-sprink',
        '<svg viewBox="0 0 50 18" width="100%" height="100%" xmlns="' + NS + '">' +
        '<rect x="2" y="6" width="8" height="3.2" rx="1.6" transform="rotate(-24 6 7)" fill="#dc2626"/>' +
        '<rect x="16" y="4" width="8" height="3.2" rx="1.6" transform="rotate(26 20 5)" fill="#16a34a"/>' +
        '<rect x="30" y="8" width="8" height="3.2" rx="1.6" transform="rotate(-18 34 9)" fill="#0284c7"/>' +
        '<circle cx="13" cy="13" r="2.2" fill="#f59e0b"/>' +
        '<circle cx="43" cy="5" r="2.2" fill="#dc2626"/>' +
        '</svg>'
      );
      card.appendChild(sp);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
