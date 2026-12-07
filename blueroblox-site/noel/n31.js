(function () {
  if (document.documentElement.classList.contains('nn31')) return;
  document.documentElement.classList.add('nn31');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Generate shimmering silver tinsel swag strands along a quadratic curve
  function tinselSwagPaths(x0, y0, cx, cy, x1, y1, count) {
    var out = '';
    for (var i = 0; i <= count; i++) {
      var t = i / count;
      var mt = 1 - t;
      var x = mt * mt * x0 + 2 * mt * t * cx + t * t * x1;
      var y = mt * mt * y0 + 2 * mt * t * cy + t * t * y1;
      var a1 = ((i * 53) % 70) - 35;
      var len = 9 + (i % 3) * 3.5;
      var rad = (a1 + 90) * Math.PI / 180;
      var dx = Math.cos(rad) * len;
      var dy = Math.sin(rad) * len;
      var col = i % 3 === 0 ? '#ffffff' : (i % 3 === 1 ? '#bae6fd' : '#94a3b8');
      out += '<line x1="' + x.toFixed(1) + '" y1="' + y.toFixed(1) + '" x2="' + (x + dx).toFixed(1) + '" y2="' + (y + dy).toFixed(1) + '" stroke="' + col + '" stroke-width="1.8" stroke-linecap="round"/>';
      out += '<line x1="' + x.toFixed(1) + '" y1="' + y.toFixed(1) + '" x2="' + (x - dx * 0.55).toFixed(1) + '" y2="' + (y - dy * 0.55).toFixed(1) + '" stroke="#e2e8f0" stroke-width="1.3" stroke-linecap="round" opacity="0.85"/>';
    }
    return out;
  }

  // Glossy metallic silver-blue Christmas bauble with tinsel bow SVG
  function silverBaubleSvg(uid, accent) {
    var c1 = accent === 'ice' ? '#e0f2fe' : '#f8fafc';
    var c2 = accent === 'ice' ? '#38bdf8' : '#cbd5e1';
    var c3 = accent === 'ice' ? '#0369a1' : '#475569';
    return (
      '<svg viewBox="0 0 46 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn31-b-' + uid + '" cx="36%" cy="32%" r="62%">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="35%" stop-color="' + c1 + '"/>' +
      '<stop offset="72%" stop-color="' + c2 + '"/>' +
      '<stop offset="100%" stop-color="' + c3 + '"/>' +
      '</radialGradient></defs>' +
      '<line x1="23" y1="0" x2="23" y2="12" stroke="#94a3b8" stroke-width="1.6"/>' +
      '<rect x="18.5" y="10" width="9" height="6" rx="1.6" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>' +
      '<path d="M23 14 C15 8 10 13 15 17 M23 14 C31 8 36 13 31 17" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="23" cy="31" r="15.5" fill="url(#nn31-b-' + uid + ')" stroke="#64748b" stroke-width="1.2"/>' +
      '<path d="M11 31 Q23 23 35 31 M11 35 Q23 27 35 35" fill="none" stroke="#ffffff" stroke-width="1.3" opacity="0.72"/>' +
      '<ellipse cx="17.5" cy="24.5" rx="4.2" ry="2.6" transform="rotate(-28 17.5 24.5)" fill="#ffffff" opacity="0.88"/>' +
      '<path d="M23 25 L24.5 29.5 L29 31 L24.5 32.5 L23 37 L21.5 32.5 L17 31 L21.5 29.5 Z" fill="#ffffff" opacity="0.92"/>' +
      '</svg>'
    );
  }

  // Confetti piece SVG (diamond, star, or foil ribbon)
  function confettiSvg(kind, fill, stroke) {
    if (kind === 0) {
      return '<svg viewBox="0 0 16 16" width="100%" height="100%" xmlns="' + NS + '"><path d="M8 1 L9.8 6.2 L15 8 L9.8 9.8 L8 15 L6.2 9.8 L1 8 L6.2 6.2 Z" fill="' + fill + '" stroke="' + stroke + '" stroke-width="0.7"/></svg>';
    }
    if (kind === 1) {
      return '<svg viewBox="0 0 16 16" width="100%" height="100%" xmlns="' + NS + '"><polygon points="8,1 14,8 8,15 2,8" fill="' + fill + '" stroke="' + stroke + '" stroke-width="0.7"/></svg>';
    }
    return '<svg viewBox="0 0 16 16" width="100%" height="100%" xmlns="' + NS + '"><rect x="3" y="5" width="10" height="6" rx="1.5" transform="rotate(24 8 8)" fill="' + fill + '" stroke="' + stroke + '" stroke-width="0.7"/></svg>';
  }

  // 1. Top metallic silver tinsel garland draped across top header sky zone (clear of sidebar & right buttons)
  var topWrap = el('div', 'nn31-top-wrap');
  topWrap.id = 'nx-n31-tinsel';
  var topSwags =
    tinselSwagPaths(0, 6, 110, 32, 220, 8, 28) +
    tinselSwagPaths(220, 8, 330, 34, 440, 8, 28) +
    tinselSwagPaths(440, 8, 550, 30, 660, 6, 26) +
    tinselSwagPaths(660, 6, 790, 22, 920, 6, 24) +
    tinselSwagPaths(920, 6, 1060, 26, 1200, 6, 26);

  topWrap.appendChild(el('div', 'nn31-top-garland',
    '<svg viewBox="0 0 1200 66" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
    '<defs>' +
    '<linearGradient id="nn31-tg" x1="0" y1="0" x2="1" y2="0">' +
    '<stop offset="0%" stop-color="#94a3b8"/>' +
    '<stop offset="25%" stop-color="#f8fafc"/>' +
    '<stop offset="50%" stop-color="#38bdf8"/>' +
    '<stop offset="75%" stop-color="#ffffff"/>' +
    '<stop offset="100%" stop-color="#94a3b8"/>' +
    '</linearGradient>' +
    '</defs>' +
    '<path d="M0 6 Q110 32 220 8 Q330 34 440 8 Q550 30 660 6 Q790 22 920 6 Q1060 26 1200 6" fill="none" stroke="url(#nn31-tg)" stroke-width="7" stroke-linecap="round"/>' +
    topSwags +
    '<!-- Hanging chrome baubles on left open sky zone (x < 560 avoids language & auth buttons) -->' +
    '<g class="nn31-bauble-sway" style="--d:4.2s;--dl:-0.4s"><line x1="110" y1="20" x2="110" y2="38" stroke="#94a3b8" stroke-width="1.3"/><circle cx="110" cy="46" r="9.5" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/><circle cx="107" cy="43" r="3" fill="#ffffff"/></g>' +
    '<g class="nn31-bauble-sway" style="--d:4.8s;--dl:-1.6s"><line x1="220" y1="10" x2="220" y2="28" stroke="#94a3b8" stroke-width="1.3"/><circle cx="220" cy="36" r="8" fill="#7dd3fc" stroke="#0284c7" stroke-width="1.2"/><circle cx="217.5" cy="33.5" r="2.5" fill="#ffffff"/></g>' +
    '<g class="nn31-bauble-sway" style="--d:4.5s;--dl:-2.3s"><line x1="330" y1="21" x2="330" y2="40" stroke="#94a3b8" stroke-width="1.3"/><circle cx="330" cy="48" r="10" fill="#f8fafc" stroke="#64748b" stroke-width="1.2"/><circle cx="327" cy="44.5" r="3.2" fill="#ffffff"/></g>' +
    '<g class="nn31-bauble-sway" style="--d:4.1s;--dl:-0.9s"><line x1="440" y1="10" x2="440" y2="28" stroke="#94a3b8" stroke-width="1.3"/><circle cx="440" cy="36" r="8.5" fill="#38bdf8" stroke="#0369a1" stroke-width="1.2"/><circle cx="437.5" cy="33.5" r="2.6" fill="#ffffff"/></g>' +
    '<g class="nn31-bauble-sway" style="--d:4.6s;--dl:-1.9s"><line x1="550" y1="18" x2="550" y2="36" stroke="#94a3b8" stroke-width="1.3"/><circle cx="550" cy="44" r="9" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/><circle cx="547.5" cy="41" r="2.8" fill="#ffffff"/></g>' +
    '</svg>'
  ));
  document.body.appendChild(topWrap);

  // 2. Hero window (.m3h-win): lush silver tinsel swags + diagonal silver confetti rain + frosted silver pines
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn31-win-layer');

    var winSwags =
      tinselSwagPaths(0, 12, 108, 48, 216, 14, 24) +
      tinselSwagPaths(216, 14, 320, 42, 424, 14, 22) +
      tinselSwagPaths(424, 14, 532, 48, 640, 12, 24);

    layer.appendChild(el('div', 'nn31-win-tinsel',
      '<svg viewBox="0 0 640 84" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn31-wb1" cx="35%" cy="30%" r="65%"><stop offset="0%" stop-color="#ffffff"/><stop offset="55%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#475569"/></radialGradient>' +
      '<radialGradient id="nn31-wb2" cx="35%" cy="30%" r="65%"><stop offset="0%" stop-color="#ffffff"/><stop offset="50%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/></radialGradient>' +
      '</defs>' +
      '<path d="M0 12 Q108 48 216 14 Q320 42 424 14 Q532 48 640 12" fill="none" stroke="#94a3b8" stroke-width="9" stroke-linecap="round"/>' +
      '<path d="M0 12 Q108 48 216 14 Q320 42 424 14 Q532 48 640 12" fill="none" stroke="#f8fafc" stroke-width="4" stroke-linecap="round"/>' +
      winSwags +
      '<!-- Hanging chrome & glacial-blue baubles in corners -->' +
      '<g class="nn31-bauble-sway" style="--d:4.1s;--dl:-0.5s"><line x1="72" y1="24" x2="72" y2="54" stroke="#64748b" stroke-width="1.5"/><circle cx="72" cy="66" r="13" fill="url(#nn31-wb1)" stroke="#64748b" stroke-width="1.2"/><ellipse cx="67.5" cy="61" rx="3.8" ry="2.2" transform="rotate(-25 67.5 61)" fill="#fff" opacity="0.9"/></g>' +
      '<g class="nn31-bauble-sway" style="--d:4.7s;--dl:-1.8s"><line x1="164" y1="22" x2="164" y2="44" stroke="#64748b" stroke-width="1.4"/><circle cx="164" cy="54" r="10.5" fill="url(#nn31-wb2)" stroke="#0369a1" stroke-width="1.1"/><ellipse cx="160.5" cy="50" rx="3" ry="1.8" transform="rotate(-25 160.5 50)" fill="#fff" opacity="0.9"/></g>' +
      '<g class="nn31-bauble-sway" style="--d:4.4s;--dl:-1.1s"><line x1="476" y1="22" x2="476" y2="44" stroke="#64748b" stroke-width="1.4"/><circle cx="476" cy="54" r="10.5" fill="url(#nn31-wb2)" stroke="#0369a1" stroke-width="1.1"/><ellipse cx="472.5" cy="50" rx="3" ry="1.8" transform="rotate(-25 472.5 50)" fill="#fff" opacity="0.9"/></g>' +
      '<g class="nn31-bauble-sway" style="--d:4.9s;--dl:-2.4s"><line x1="568" y1="24" x2="568" y2="54" stroke="#64748b" stroke-width="1.5"/><circle cx="568" cy="66" r="13" fill="url(#nn31-wb1)" stroke="#64748b" stroke-width="1.2"/><ellipse cx="563.5" cy="61" rx="3.8" ry="2.2" transform="rotate(-25 563.5 61)" fill="#fff" opacity="0.9"/></g>' +
      '</svg>'
    ));

    // Bottom silver-frosted Christmas pine silhouette & gift ribbon stage
    layer.appendChild(el('div', 'nn31-win-bottom',
      '<svg viewBox="0 0 640 128" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn31-silv-tree" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="48%" stop-color="#cbd5e1"/>' +
      '<stop offset="100%" stop-color="#64748b"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn31-ice-tree" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe"/>' +
      '<stop offset="55%" stop-color="#38bdf8"/>' +
      '<stop offset="100%" stop-color="#0369a1"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M0 128 L0 94 Q160 72 320 96 Q480 116 640 88 L640 128 Z" fill="#f8fafc"/>' +
      '<path d="M0 94 Q160 72 320 96 Q480 116 640 88" fill="none" stroke="#94a3b8" stroke-width="2" opacity="0.7"/>' +
      '<!-- Left metallic silver & ice Christmas trees -->' +
      '<g transform="translate(18,14)">' +
      '<polygon points="40,12 10,62 70,62" fill="url(#nn31-silv-tree)" stroke="#64748b" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="40,34 4,94 76,94" fill="url(#nn31-silv-tree)" stroke="#64748b" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<path d="M18 52 Q40 62 62 52 M12 78 Q40 90 68 78" fill="none" stroke="#38bdf8" stroke-width="2.2" stroke-dasharray="4 4"/>' +
      '<circle cx="28" cy="54" r="3.4" fill="#38bdf8" stroke="#fff" stroke-width="1"/><circle cx="52" cy="56" r="3.4" fill="#ffffff" stroke="#64748b" stroke-width="1"/>' +
      '<circle cx="40" cy="76" r="3.8" fill="#0284c7" stroke="#fff" stroke-width="1"/><circle cx="22" cy="84" r="3.2" fill="#e2e8f0" stroke="#64748b" stroke-width="1"/>' +
      '<path class="nn31-twinkle" style="--d:2.6s;--dl:-0.4s" d="M40 0 L42.5 8 L50.5 10.5 L42.5 13 L40 21 L37.5 13 L29.5 10.5 L37.5 8 Z" fill="#ffffff" stroke="#0284c7" stroke-width="1"/>' +
      '</g>' +
      '<g transform="translate(96,46)">' +
      '<polygon points="24,8 4,56 44,56" fill="url(#nn31-ice-tree)" stroke="#0284c7" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<circle cx="24" cy="30" r="2.8" fill="#fff"/><circle cx="16" cy="44" r="2.6" fill="#e2e8f0"/><circle cx="32" cy="44" r="2.6" fill="#fff"/>' +
      '</g>' +
      '<!-- Right metallic silver & ice Christmas trees -->' +
      '<g transform="translate(540,12)">' +
      '<polygon points="40,12 10,62 70,62" fill="url(#nn31-silv-tree)" stroke="#64748b" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="40,34 4,94 76,94" fill="url(#nn31-silv-tree)" stroke="#64748b" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<path d="M18 52 Q40 62 62 52 M12 78 Q40 90 68 78" fill="none" stroke="#38bdf8" stroke-width="2.2" stroke-dasharray="4 4"/>' +
      '<circle cx="28" cy="54" r="3.4" fill="#ffffff" stroke="#64748b" stroke-width="1"/><circle cx="52" cy="56" r="3.4" fill="#38bdf8" stroke="#fff" stroke-width="1"/>' +
      '<circle cx="40" cy="76" r="3.8" fill="#ffffff" stroke="#0284c7" stroke-width="1"/><circle cx="58" cy="84" r="3.2" fill="#38bdf8" stroke="#fff" stroke-width="1"/>' +
      '<path class="nn31-twinkle" style="--d:3.0s;--dl:-1.3s" d="M40 0 L42.5 8 L50.5 10.5 L42.5 13 L40 21 L37.5 13 L29.5 10.5 L37.5 8 Z" fill="#ffffff" stroke="#0284c7" stroke-width="1"/>' +
      '</g>' +
      '<g transform="translate(494,48)">' +
      '<polygon points="24,8 4,56 44,56" fill="url(#nn31-ice-tree)" stroke="#0284c7" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<circle cx="24" cy="30" r="2.8" fill="#fff"/><circle cx="16" cy="44" r="2.6" fill="#fff"/><circle cx="32" cy="44" r="2.6" fill="#e2e8f0"/>' +
      '</g>' +
      '<!-- Silver foil wrapped gifts at bottom flanks -->' +
      '<g transform="translate(152,86)">' +
      '<rect x="0" y="6" width="26" height="22" rx="3" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/>' +
      '<rect x="10.5" y="6" width="5" height="22" fill="#0284c7"/>' +
      '<rect x="0" y="14.5" width="26" height="4.5" fill="#0284c7"/>' +
      '<path d="M13 6 C7 0 4 5 11 6 M13 6 C19 0 22 5 15 6" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(456,86)">' +
      '<rect x="0" y="6" width="26" height="22" rx="3" fill="#bae6fd" stroke="#0284c7" stroke-width="1.2"/>' +
      '<rect x="10.5" y="6" width="5" height="22" fill="#ffffff"/>' +
      '<rect x="0" y="14.5" width="26" height="4.5" fill="#ffffff"/>' +
      '<path d="M13 6 C7 0 4 5 11 6 M13 6 C19 0 22 5 15 6" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    ));

    // Diagonal metallic silver rain streaks (18 crisp streaks)
    var streakCols = ['#ffffff', '#e0f2fe', '#38bdf8', '#f8fafc', '#0284c7'];
    for (var i = 0; i < 18; i++) {
      var st = el('span', 'nn31-streak' + (i >= 9 ? ' nn31-mob-hide' : ''));
      st.style.left = (2 + ((i * 5.6) % 92)) + '%';
      st.style.setProperty('--w', (2.6 + (i % 3) * 0.8) + 'px');
      st.style.setProperty('--h', (26 + (i % 4) * 9) + 'px');
      st.style.setProperty('--col', streakCols[i % streakCols.length]);
      st.style.setProperty('--d', (3.4 + (i % 4) * 0.65).toFixed(2) + 's');
      st.style.setProperty('--dl', (-((i * 0.55) % 3.6)).toFixed(2) + 's');
      layer.appendChild(st);
    }

    // Diagonal metallic silver-ice-white confetti pieces (18 pieces)
    var confPalette = [
      ['#ffffff', '#475569'],
      ['#e2e8f0', '#334155'],
      ['#38bdf8', '#0369a1'],
      ['#0ea5e9', '#ffffff']
    ];
    for (var j = 0; j < 18; j++) {
      var cp = confPalette[j % confPalette.length];
      var cf = el('span', 'nn31-conf' + (j >= 9 ? ' nn31-mob-hide' : ''), confettiSvg(j % 3, cp[0], cp[1]));
      cf.style.left = (3 + ((j * 11.4) % 90)) + '%';
      cf.style.setProperty('--sz', (12 + (j % 3) * 3.5) + 'px');
      cf.style.setProperty('--d', (4.2 + (j % 4) * 0.65).toFixed(2) + 's');
      cf.style.setProperty('--dl', (-((j * 0.68) % 4.4)).toFixed(2) + 's');
      layer.appendChild(cf);
    }

    win.appendChild(layer);
  }

  // 3. Shop section: silver tinsel swag banner + title bauble emblem
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn31-title-emblem', silverBaubleSvg('title', 'silver')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn31-shop-layer');
    var shopSwags =
      tinselSwagPaths(0, 14, 150, 48, 300, 16, 22) +
      tinselSwagPaths(300, 16, 450, 48, 600, 14, 22) +
      tinselSwagPaths(600, 14, 750, 48, 900, 16, 22) +
      tinselSwagPaths(900, 16, 1050, 48, 1200, 14, 22);

    shopLayer.appendChild(el('div', 'nn31-shop-tinsel',
      '<svg viewBox="0 0 1200 110" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 14 Q150 48 300 16 Q450 48 600 14 Q750 48 900 16 Q1050 48 1200 14" fill="none" stroke="#94a3b8" stroke-width="7"/>' +
      '<path d="M0 14 Q150 48 300 16 Q450 48 600 14 Q750 48 900 16 Q1050 48 1200 14" fill="none" stroke="#ffffff" stroke-width="3"/>' +
      shopSwags +
      '<g class="nn31-bauble-sway" style="--d:4.4s;--dl:-0.5s"><line x1="150" y1="32" x2="150" y2="66" stroke="#94a3b8" stroke-width="1.5"/><circle cx="150" cy="78" r="12" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/><circle cx="146" cy="74" r="3.5" fill="#fff"/></g>' +
      '<g class="nn31-bauble-sway" style="--d:4.9s;--dl:-1.4s"><line x1="600" y1="16" x2="600" y2="50" stroke="#94a3b8" stroke-width="1.5"/><circle cx="600" cy="62" r="11" fill="#7dd3fc" stroke="#0284c7" stroke-width="1.2"/><circle cx="596.5" cy="58" r="3.2" fill="#fff"/></g>' +
      '<g class="nn31-bauble-sway" style="--d:4.6s;--dl:-2.2s"><line x1="1050" y1="32" x2="1050" y2="66" stroke="#94a3b8" stroke-width="1.5"/><circle cx="1050" cy="78" r="12" fill="#e2e8f0" stroke="#64748b" stroke-width="1.2"/><circle cx="1046" cy="74" r="3.5" fill="#fff"/></g>' +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards: idempotent hanging silver/ice bauble charm
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn31) return;
      card.dataset.nn31 = '1';
      var ch = el('div', 'nn31-card-charm', silverBaubleSvg('c' + idx, idx % 2 === 0 ? 'silver' : 'ice'));
      ch.style.setProperty('--d', (4.0 + (idx % 3) * 0.45).toFixed(2) + 's');
      ch.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(ch);
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
