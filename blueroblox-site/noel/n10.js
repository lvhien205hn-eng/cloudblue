(function () {
  if (document.documentElement.classList.contains('nn10')) return;
  document.documentElement.classList.add('nn10');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Geometric stained-glass 8-point Bethlehem star emblem SVG (for #cat-title)
  function glassStarIconSvg() {
    return (
      '<svg viewBox="0 0 44 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="22,2 27,15 22,22" fill="#facc15" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="22,2 17,15 22,22" fill="#f59e0b" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="42,22 29,27 22,22" fill="#dc2626" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="42,22 29,17 22,22" fill="#ef4444" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="22,42 17,29 22,22" fill="#2563eb" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="22,42 27,29 22,22" fill="#38bdf8" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="2,22 15,17 22,22" fill="#10b981" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="2,22 15,27 22,22" fill="#059669" stroke="#1e293b" stroke-width="1.3"/>' +
      '<polygon points="9,9 17,15 15,17" fill="#dc2626" stroke="#1e293b" stroke-width="1.1"/>' +
      '<polygon points="35,9 29,17 27,15" fill="#2563eb" stroke="#1e293b" stroke-width="1.1"/>' +
      '<polygon points="35,35 27,29 29,27" fill="#facc15" stroke="#1e293b" stroke-width="1.1"/>' +
      '<polygon points="9,35 15,27 17,29" fill="#f59e0b" stroke="#1e293b" stroke-width="1.1"/>' +
      '<polygon points="22,16 27.2,19 27.2,25 22,28 16.8,25 16.8,19" fill="#fef08a" stroke="#1e293b" stroke-width="1.3"/>' +
      '</svg>'
    );
  }

  // Geometric stained-glass corner mosaic pane (triangles + hexagon with lead came lines) for product cards
  function cardPaneSvg(primary, secondary, accent) {
    return (
      '<svg viewBox="0 0 64 64" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g stroke="#1e293b" stroke-width="1.4" stroke-linejoin="round">' +
      '<polygon points="0,0 28,0 14,16" fill="' + primary + '" opacity="0.88"/>' +
      '<polygon points="28,0 56,0 38,14 14,16" fill="' + accent + '" opacity="0.85"/>' +
      '<polygon points="0,0 14,16 0,30" fill="' + secondary + '" opacity="0.86"/>' +
      '<polygon points="0,30 14,16 18,36 0,54" fill="' + primary + '" opacity="0.78"/>' +
      '<polygon points="14,16 30,18 26,30 18,36 10,26" fill="#fef08a" opacity="0.9"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Grand Cathedral Stained-Glass Star Mosaic SVG (triangles + hexagons radiating behind .m3h-logo)
  function buildStainedGlassStarSvg() {
    var cx = 266, cy = 223;
    var parts = [];
    parts.push('<svg viewBox="0 0 532 446" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">');
    parts.push('<defs>');
    parts.push('<radialGradient id="nn10-glow" cx="50%" cy="50%" r="58%"><stop offset="0%" stop-color="#fef9c3" stop-opacity="0.9"/><stop offset="55%" stop-color="#fde047" stop-opacity="0.35"/><stop offset="100%" stop-color="#1e3a8a" stop-opacity="0.22"/></radialGradient>');
    parts.push('</defs>');
    parts.push('<rect width="532" height="446" fill="url(#nn10-glow)"/>');

    // Outer stained-glass geometric mosaic field (hexagonal & triangular cathedral glass cells)
    var outerPalette = ['#1d4ed8', '#2563eb', '#dc2626', '#f59e0b', '#059669', '#38bdf8', '#b91c1c', '#eab308'];
    var rays = 16;
    var rMid = 152, rOuter = 248, rEdge = 360;

    // Outer ring of faceted stained-glass triangles & trapezoids filling the corners
    parts.push('<g stroke="#1e293b" stroke-width="2.2" stroke-linejoin="round">');
    for (var i = 0; i < rays; i++) {
      var a1 = (i * 2 * Math.PI) / rays - Math.PI / 2;
      var a2 = ((i + 1) * 2 * Math.PI) / rays - Math.PI / 2;
      var am = (a1 + a2) / 2;

      var x1m = (cx + Math.cos(a1) * rMid).toFixed(1), y1m = (cy + Math.sin(a1) * rMid).toFixed(1);
      var x2m = (cx + Math.cos(a2) * rMid).toFixed(1), y2m = (cy + Math.sin(a2) * rMid).toFixed(1);
      var xmo = (cx + Math.cos(am) * rOuter).toFixed(1), ymo = (cy + Math.sin(am) * rOuter).toFixed(1);
      var x1e = (cx + Math.cos(a1) * rEdge).toFixed(1), y1e = (cy + Math.sin(a1) * rEdge).toFixed(1);
      var x2e = (cx + Math.cos(a2) * rEdge).toFixed(1), y2e = (cy + Math.sin(a2) * rEdge).toFixed(1);

      var colOuter1 = outerPalette[i % outerPalette.length];
      var colOuter2 = outerPalette[(i + 3) % outerPalette.length];

      parts.push('<polygon class="nn10-facet-glow" style="--d:' + (4.2 + (i % 4) * 0.6) + 's;--dl:' + (-i * 0.35).toFixed(2) + 's" points="' + x1m + ',' + y1m + ' ' + xmo + ',' + ymo + ' ' + x1e + ',' + y1e + '" fill="' + colOuter1 + '" fill-opacity="0.54"/>');
      parts.push('<polygon class="nn10-facet-glow" style="--d:' + (4.5 + (i % 3) * 0.7) + 's;--dl:' + (-i * 0.42).toFixed(2) + 's" points="' + x2m + ',' + y2m + ' ' + xmo + ',' + ymo + ' ' + x2e + ',' + y2e + '" fill="' + colOuter2 + '" fill-opacity="0.48"/>');
      parts.push('<polygon points="' + xmo + ',' + ymo + ' ' + x1e + ',' + y1e + ' ' + x2e + ',' + y2e + '" fill="' + outerPalette[(i + 5) % outerPalette.length] + '" fill-opacity="0.38"/>');
    }

    // Grand 8-pointed Stained-Glass Star (bold jewel red, amber gold & sapphire blue triangular facets)
    var starPts = 8;
    var rTip = 228, rVal = 128;
    var starLeftCols  = ['#facc15', '#dc2626', '#2563eb', '#f59e0b', '#ef4444', '#0ea5e9', '#eab308', '#dc2626'];
    var starRightCols = ['#f59e0b', '#991b1b', '#1d4ed8', '#eab308', '#b91c1c', '#2563eb', '#d97706', '#991b1b'];

    for (var s = 0; s < starPts; s++) {
      var aTip = (s * 2 * Math.PI) / starPts - Math.PI / 2;
      var aL = aTip - Math.PI / starPts;
      var aR = aTip + Math.PI / starPts;

      var xt = (cx + Math.cos(aTip) * rTip).toFixed(1), yt = (cy + Math.sin(aTip) * rTip).toFixed(1);
      var xl = (cx + Math.cos(aL) * rVal).toFixed(1), yl = (cy + Math.sin(aL) * rVal).toFixed(1);
      var xr = (cx + Math.cos(aR) * rVal).toFixed(1), yr = (cy + Math.sin(aR) * rVal).toFixed(1);

      parts.push('<polygon points="' + cx + ',' + cy + ' ' + xl + ',' + yl + ' ' + xt + ',' + yt + '" fill="' + starLeftCols[s] + '" fill-opacity="0.76"/>');
      parts.push('<polygon points="' + cx + ',' + cy + ' ' + xt + ',' + yt + ' ' + xr + ',' + yr + '" fill="' + starRightCols[s] + '" fill-opacity="0.7"/>');
    }

    // Jewel hexagonal stained-glass medallions nested in the 4 corners of .m3h-win
    var corners = [
      [54, 52, '#dc2626', '#facc15'],
      [478, 52, '#2563eb', '#facc15'],
      [54, 394, '#059669', '#f59e0b'],
      [478, 394, '#dc2626', '#38bdf8']
    ];
    corners.forEach(function (c) {
      var hx = c[0], hy = c[1], rH = 34;
      var pts = [];
      for (var k = 0; k < 6; k++) {
        var ak = (k * Math.PI) / 3 - Math.PI / 6;
        pts.push((hx + Math.cos(ak) * rH).toFixed(1) + ',' + (hy + Math.sin(ak) * rH).toFixed(1));
      }
      parts.push('<polygon points="' + pts.join(' ') + '" fill="' + c[2] + '" fill-opacity="0.78"/>');
      var ptsIn = [];
      for (var k2 = 0; k2 < 6; k2++) {
        var ak2 = (k2 * Math.PI) / 3;
        ptsIn.push((hx + Math.cos(ak2) * 18).toFixed(1) + ',' + (hy + Math.sin(ak2) * 18).toFixed(1));
      }
      parts.push('<polygon points="' + ptsIn.join(' ') + '" fill="' + c[3] + '" fill-opacity="0.88"/>');
    });

    // Crisp cathedral stained-glass geometric border tiles along top and bottom rim
    var tileCols = ['#dc2626', '#facc15', '#2563eb', '#059669'];
    for (var t = 0; t < 18; t++) {
      var tx = t * 30;
      parts.push('<polygon points="' + tx + ',0 ' + (tx + 30) + ',0 ' + (tx + 15) + ',20" fill="' + tileCols[t % 4] + '" fill-opacity="0.78"/>');
      parts.push('<polygon points="' + tx + ',446 ' + (tx + 30) + ',446 ' + (tx + 15) + ',426" fill="' + tileCols[(t + 2) % 4] + '" fill-opacity="0.78"/>');
    }
    parts.push('</g>');
    parts.push('</svg>');
    return parts.join('');
  }

  // 1. Soft slanted cathedral prism light beams behind hero (.m3h)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var rays = el('div', 'nn10-hero-rays');
    [
      { l: '8%',  w: 110, bc: 'rgba(254, 240, 138, 0.22)', d: 6.4, dl: -0.5 },
      { l: '34%', w: 140, bc: 'rgba(191, 219, 254, 0.24)', d: 7.2, dl: -2.0 },
      { l: '62%', w: 120, bc: 'rgba(254, 202, 202, 0.16)', d: 6.8, dl: -1.2 }
    ].forEach(function (b) {
      var n = el('span', 'nn10-hero-beam');
      n.style.left = b.l;
      n.style.setProperty('--bw', b.w + 'px');
      n.style.setProperty('--bc', b.bc);
      n.style.setProperty('--d', b.d + 's');
      n.style.setProperty('--dl', b.dl + 's');
      rays.appendChild(n);
    });
    hero.appendChild(rays);
  }

  // 2. Hero sky window (.m3h-win): monumental stained-glass geometric star mosaic + slanted sunbeams + floating motes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn10-win-layer');
    layer.appendChild(el('div', 'nn10-mosaic', buildStainedGlassStarSvg()));
    layer.appendChild(el('div', 'nn10-sunbeams'));

    // Luminous dust motes shimmering in the diagonal light beams
    [
      [14, 18, 7, 5.2, -0.5], [26, 12, 5, 6.0, -2.1], [78, 16, 6, 5.6, -1.4],
      [88, 28, 7, 4.8, -2.8], [12, 78, 6, 5.8, -0.9], [84, 80, 7, 5.4, -1.9]
    ].forEach(function (m, i) {
      var sp = el('span', 'nn10-mote' + (i >= 4 ? ' nn10-mob-hide' : ''));
      sp.style.left = m[0] + '%';
      sp.style.top = m[1] + '%';
      sp.style.width = m[2] + 'px';
      sp.style.height = m[2] + 'px';
      sp.style.setProperty('--d', m[3] + 's');
      sp.style.setProperty('--dl', m[4] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): stained-glass star crest beside #cat-title + geometric stained-glass frieze below #cats
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn10-title-glass', glassStarIconSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn10-shop-layer');
    var friezePts = [];
    var fCols = ['#dc2626', '#facc15', '#2563eb', '#059669', '#ef4444', '#38bdf8'];
    friezePts.push('<svg viewBox="0 0 1120 44" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">');
    friezePts.push('<g stroke="#1e293b" stroke-width="1.6" stroke-linejoin="round">');
    for (var f = 0; f < 28; f++) {
      var fx = f * 40;
      friezePts.push('<polygon points="' + fx + ',4 ' + (fx + 40) + ',4 ' + (fx + 20) + ',32" fill="' + fCols[f % fCols.length] + '" fill-opacity="0.76"/>');
      if (f < 27) {
        friezePts.push('<polygon points="' + (fx + 20) + ',32 ' + (fx + 40) + ',4 ' + (fx + 60) + ',32" fill="' + fCols[(f + 2) % fCols.length] + '" fill-opacity="0.45"/>');
      }
    }
    friezePts.push('</g></svg>');
    shopLayer.appendChild(el('div', 'nn10-shop-frieze', friezePts.join('')));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent geometric stained-glass corner mosaic panes
  function decorateCards() {
    var palettes = [
      ['#dc2626', '#2563eb', '#facc15'],
      ['#2563eb', '#059669', '#f59e0b'],
      ['#059669', '#dc2626', '#38bdf8'],
      ['#f59e0b', '#dc2626', '#2563eb']
    ];
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn10) return;
      card.dataset.nn10 = '1';
      var p = palettes[idx % palettes.length];
      card.appendChild(el('span', 'nn10-card-pane nn10-cp-l', cardPaneSvg(p[0], p[1], p[2])));
      card.appendChild(el('span', 'nn10-card-pane nn10-cp-r', cardPaneSvg(p[1], p[0], p[2])));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
