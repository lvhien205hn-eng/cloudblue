(function () {
  if (document.documentElement.classList.contains('nn39')) return;
  document.documentElement.classList.add('nn39');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Translucent Nordic geodesic glass igloo glowing warm gold from inside (with mini Christmas tree inside!)
  function glassIglooGroup(x, y, scale, uid) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + scale + ')">' +
      '<!-- Warm amber snow-reflection halo -->' +
      '<ellipse class="nn39-warm-dome" style="--d:3.1s;--dl:-0.4s" cx="62" cy="70" rx="58" ry="18" fill="url(#nn39-glow-' + uid + ')"/>' +
      '<circle class="nn39-warm-dome" style="--d:3.4s;--dl:-1.0s" cx="62" cy="46" r="52" fill="url(#nn39-glow-' + uid + ')" opacity="0.58"/>' +
      '<!-- Glowing glass dome interior -->' +
      '<path d="M12 68 A50 48 0 0 1 112 68 Z" fill="url(#nn39-dome-' + uid + ')" stroke="#e0f2fe" stroke-width="2"/>' +
      '<!-- Cozy Christmas tree silhouette glowing inside the transparent glass dome -->' +
      '<polygon points="62,32 48,54 76,54" fill="#15803d" opacity="0.88"/>' +
      '<polygon points="62,42 44,66 80,66" fill="#166534" opacity="0.9"/>' +
      '<circle cx="62" cy="31" r="3" fill="#fffbeb"/>' +
      '<circle cx="56" cy="48" r="2.1" fill="#ef4444"/><circle cx="68" cy="52" r="2.1" fill="#fef08a"/><circle cx="61" cy="59" r="2.1" fill="#ef4444"/>' +
      '<!-- Geodesic triangular glass mullions (steel-ice frame) -->' +
      '<g fill="none" stroke="#bae6fd" stroke-width="1.5" opacity="0.92">' +
      '<path d="M12 68 L36 32 L62 20 L88 32 L112 68"/>' +
      '<path d="M36 32 L42 68 M88 32 L82 68 M62 20 L62 68"/>' +
      '<path d="M22 48 L102 48"/>' +
      '<path d="M36 32 L88 32"/>' +
      '<path d="M22 48 L42 68 M102 48 L82 68 M36 32 L62 48 L88 32"/>' +
      '</g>' +
      '<!-- Subtle glass sheen specular highlight -->' +
      '<path d="M24 44 A40 38 0 0 1 56 24" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" opacity="0.65"/>' +
      '<!-- Snowy arched glass tunnel entrance -->' +
      '<path d="M84 68 L84 52 A12 12 0 0 1 108 52 L108 68 Z" fill="#f8fafc" stroke="#93c5fd" stroke-width="1.5"/>' +
      '<path d="M89 68 L89 54 A7 7 0 0 1 103 54 L103 68 Z" fill="#fef08a" stroke="#d97706" stroke-width="1.2"/>' +
      '<!-- Snow rim resting on dome base -->' +
      '<path d="M6 68 Q62 62 118 68 Q112 75 62 75 Q12 75 6 68 Z" fill="#ffffff"/>' +
      '</g>'
    );
  }

  function miniIglooBadgeSvg(uid) {
    return (
      '<svg viewBox="0 0 124 84" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn39-glow-' + uid + '" cx="50%" cy="55%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn39-dome-' + uid + '" cx="50%" cy="68%" r="62%">' +
      '<stop offset="0%" stop-color="#fffbeb"/><stop offset="52%" stop-color="#fde047" stop-opacity="0.9"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0.55"/>' +
      '</radialGradient>' +
      '</defs>' +
      glassIglooGroup(0, 4, 1, uid) +
      '</svg>'
    );
  }

  function nordicPine(x, y, s) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<polygon points="18,0 4,26 32,26" fill="#0f3d56"/>' +
      '<polygon points="18,14 0,46 36,46" fill="#0b2f45"/>' +
      '<path d="M18 0 L10 14 Q18 18 26 14 Z" fill="#f8fafc"/>' +
      '<path d="M6 25 Q18 31 30 25 L33 30 Q18 36 3 30 Z" fill="#e0f2fe"/>' +
      '</g>'
    );
  }

  // 1. Hero window (.m3h-win): Starry Nordic night sky + subtle soft aurora ribbon + 2 glowing geodesic glass igloos on snow hills
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn39-win-layer');
    var stars = '';
    var pts = [[44, 28, 7], [116, 42, 5], [192, 22, 8], [274, 34, 6], [358, 20, 7], [438, 38, 6], [496, 26, 8], [80, 96, 5], [468, 92, 5]];
    pts.forEach(function (p, i) {
      var x = p[0], y = p[1], r = p[2];
      stars += '<path class="nn39-star" style="--d:' + (2.4 + (i % 4) * 0.45).toFixed(2) + 's;--dl:' + (-i * 0.4).toFixed(2) + 's" d="M' + x + ' ' + (y - r) + ' L' + (x + r * 0.25) + ' ' + (y - r * 0.25) + ' L' + (x + r) + ' ' + y + ' L' + (x + r * 0.25) + ' ' + (y + r * 0.25) + ' L' + x + ' ' + (y + r) + ' L' + (x - r * 0.25) + ' ' + (y + r * 0.25) + ' L' + (x - r) + ' ' + y + ' L' + (x - r * 0.25) + ' ' + (y - r * 0.25) + ' Z" fill="#fffbeb"/>';
    });

    layer.appendChild(el('div', 'nn39-igloo-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn39-aur" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#5eead4" stop-opacity="0"/>' +
      '<stop offset="32%" stop-color="#5eead4" stop-opacity="0.34"/>' +
      '<stop offset="66%" stop-color="#38bdf8" stop-opacity="0.28"/>' +
      '<stop offset="100%" stop-color="#818cf8" stop-opacity="0"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn39-glow-w" cx="50%" cy="55%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.92"/>' +
      '<stop offset="52%" stop-color="#f59e0b" stop-opacity="0.36"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn39-dome-w" cx="50%" cy="68%" r="64%">' +
      '<stop offset="0%" stop-color="#fffbeb"/>' +
      '<stop offset="48%" stop-color="#fde047" stop-opacity="0.92"/>' +
      '<stop offset="84%" stop-color="#fbbf24" stop-opacity="0.62"/>' +
      '<stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.45"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn39-hill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#f8fafc"/><stop offset="100%" stop-color="#bfdbfe"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Subtle delicate secondary aurora ribbon high in Arctic night sky -->' +
      '<g class="nn39-aurora-soft">' +
      '<path d="M-20 76 Q120 34 270 64 Q410 92 560 44 L560 88 Q410 124 270 96 Q120 72 -20 108 Z" fill="url(#nn39-aur)"/>' +
      '</g>' +

      '<!-- Crisp starry Nordic night sky -->' +
      stars +

      '<!-- Distant snowy Arctic ridge -->' +
      '<path d="M0 330 Q140 282 270 318 Q400 348 540 296 L540 400 L0 400 Z" fill="#cbd5e1" opacity="0.55"/>' +

      '<!-- Foreground rolling snow hills supporting the glass igloos -->' +
      '<path d="M0 400 L0 326 Q135 294 270 332 Q405 362 540 316 L540 400 Z" fill="url(#nn39-hill)"/>' +
      '<path d="M0 400 L0 362 Q180 342 360 368 Q460 380 540 358 L540 400 Z" fill="#ffffff"/>' +

      '<!-- Snowy Nordic spruces framing flanks -->' +
      nordicPine(8, 254, 1.05) +
      nordicPine(146, 286, 0.72) +
      nordicPine(366, 286, 0.72) +
      nordicPine(496, 252, 1.05) +

      '<!-- HERO SUBJECT: Two Glowing Translucent Geodesic Glass Igloos (Left & Right Flanks) -->' +
      glassIglooGroup(24, 294, 0.96, 'w') +
      glassIglooGroup(396, 294, 0.96, 'w') +

      '<!-- Small third glass igloo nestled in center foreground below .m3h-logo -->' +
      glassIglooGroup(226, 330, 0.72, 'w') +

      '<!-- Warm glowing snow lanterns lining the snowy path -->' +
      '<g>' +
      '<circle cx="174" cy="364" r="10" fill="url(#nn39-glow-w)"/><circle cx="174" cy="364" r="3.4" fill="#fef08a" stroke="#e2e8f0" stroke-width="1"/>' +
      '<circle cx="366" cy="364" r="10" fill="url(#nn39-glow-w)"/><circle cx="366" cy="364" r="3.4" fill="#fef08a" stroke="#e2e8f0" stroke-width="1"/>' +
      '</g>' +
      '</svg>'
    ));

    // Gentle Arctic snowfall inside .m3h-win
    for (var i = 0; i < 14; i++) {
      var sn = el('span', 'nn39-snow' + (i >= 7 ? ' nn39-mob-hide' : ''));
      var sz = 4 + (i % 3) * 1.8;
      sn.style.left = (4 + ((i * 19) % 90)) + '%';
      sn.style.width = sz + 'px';
      sn.style.height = sz + 'px';
      sn.style.setProperty('--d', (5.4 + (i % 4) * 0.9).toFixed(2) + 's');
      sn.style.setProperty('--dl', (-((i * 0.85) % 5.4)).toFixed(2) + 's');
      sn.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 3) * 5)) + 'px');
      layer.appendChild(sn);
    }
    win.appendChild(layer);
  }

  // 2. Shop section: Nordic snowy horizon with mini glowing glass igloos + igloo emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn39-title-igloo', miniIglooBadgeSvg('title')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn39-shop-layer');
    shopLayer.appendChild(el('div', 'nn39-shop-hills',
      '<svg viewBox="0 0 1200 146" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn39-glow-s" cx="50%" cy="55%" r="50%"><stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/></radialGradient>' +
      '<radialGradient id="nn39-dome-s" cx="50%" cy="68%" r="62%"><stop offset="0%" stop-color="#fffbeb"/><stop offset="55%" stop-color="#fde047" stop-opacity="0.9"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0.5"/></radialGradient>' +
      '</defs>' +
      '<path d="M0 146 L0 112 Q300 84 600 112 Q900 138 1200 102 L1200 146 Z" fill="#ffffff" opacity="0.72"/>' +
      glassIglooGroup(24, 52, 0.88, 's') +
      glassIglooGroup(1062, 50, 0.88, 's') +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent glowing glass igloo corner badge
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn39) return;
      card.dataset.nn39 = '1';
      card.appendChild(el('div', 'nn39-card-igloo', miniIglooBadgeSvg('c' + idx)));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
