(function () {
  if (document.documentElement.classList.contains('nn36')) return;
  document.documentElement.classList.add('nn36');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Generate Art Deco sunburst corner fan radiating from (ox, oy) across angle range [startDeg, endDeg]
  function decoCornerFan(ox, oy, rMax, startDeg, endDeg, rays) {
    var out = '';
    // Concentric gilded scallop arcs
    [0.34, 0.56, 0.78, 1.0].forEach(function (k, idx) {
      var r = rMax * k;
      var a1 = startDeg * Math.PI / 180;
      var a2 = endDeg * Math.PI / 180;
      var x1 = ox + Math.cos(a1) * r;
      var y1 = oy + Math.sin(a1) * r;
      var x2 = ox + Math.cos(a2) * r;
      var y2 = oy + Math.sin(a2) * r;
      out += '<path d="M' + x1.toFixed(1) + ' ' + y1.toFixed(1) + ' A' + r.toFixed(1) + ' ' + r.toFixed(1) + ' 0 0 1 ' + x2.toFixed(1) + ' ' + y2.toFixed(1) + '" fill="none" stroke="url(#nn36-gold)" stroke-width="' + (idx === 3 ? 2.2 : 1.3) + '" opacity="' + (idx === 3 ? '0.95' : '0.72') + '"/>';
    });
    // Sunburst golden rays + geometric diamond tips
    for (var i = 0; i <= rays; i++) {
      var deg = startDeg + ((endDeg - startDeg) * i) / rays;
      var rad = deg * Math.PI / 180;
      var rLen = i % 2 === 0 ? rMax : rMax * 0.84;
      var x2 = ox + Math.cos(rad) * rLen;
      var y2 = oy + Math.sin(rad) * rLen;
      out += '<line x1="' + ox + '" y1="' + oy + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="url(#nn36-gold)" stroke-width="' + (i % 2 === 0 ? 1.8 : 1.0) + '" opacity="0.88"/>';
      if (i % 2 === 0) {
        var xd = ox + Math.cos(rad) * (rMax + 5);
        var yd = oy + Math.sin(rad) * (rMax + 5);
        out += '<circle cx="' + xd.toFixed(1) + '" cy="' + yd.toFixed(1) + '" r="2.2" fill="#fef08a"/>';
      }
    }
    return '<g>' + out + '</g>';
  }

  // Geometric Art Deco gold-line Christmas tree (stepped chevrons + diamond sunburst topper)
  function decoTreeGroup(cx, topY, w, h) {
    var tiers = [
      [0.08, 0.34, 0.26],
      [0.24, 0.56, 0.42],
      [0.44, 0.78, 0.58],
      [0.64, 0.96, 0.74]
    ];
    var out = '<line x1="' + cx + '" y1="' + (topY + 12) + '" x2="' + cx + '" y2="' + (topY + h) + '" stroke="#fbbf24" stroke-width="1.8"/>';
    tiers.forEach(function (t) {
      var y0 = topY + h * t[0];
      var y1 = topY + h * t[1];
      var hw = (w * t[2]) / 2;
      out +=
        '<polygon points="' + cx + ',' + y0.toFixed(1) + ' ' + (cx - hw).toFixed(1) + ',' + y1.toFixed(1) + ' ' + (cx + hw).toFixed(1) + ',' + y1.toFixed(1) + '" fill="rgba(4,120,87,0.75)" stroke="url(#nn36-gold)" stroke-width="1.8" stroke-linejoin="miter"/>' +
        '<line x1="' + (cx - hw * 0.55).toFixed(1) + '" y1="' + (y1 - 4).toFixed(1) + '" x2="' + (cx + hw * 0.55).toFixed(1) + '" y2="' + (y1 - 4).toFixed(1) + '" stroke="#fef08a" stroke-width="1" opacity="0.85"/>' +
        '<polygon points="' + (cx - hw).toFixed(1) + ',' + y1.toFixed(1) + ' ' + (cx - hw + 3).toFixed(1) + ',' + (y1 + 4).toFixed(1) + ' ' + (cx - hw).toFixed(1) + ',' + (y1 + 8).toFixed(1) + ' ' + (cx - hw - 3).toFixed(1) + ',' + (y1 + 4).toFixed(1) + '" fill="#fef08a"/>' +
        '<polygon points="' + (cx + hw).toFixed(1) + ',' + y1.toFixed(1) + ' ' + (cx + hw + 3).toFixed(1) + ',' + (y1 + 4).toFixed(1) + ' ' + (cx + hw).toFixed(1) + ',' + (y1 + 8).toFixed(1) + ' ' + (cx + hw - 3).toFixed(1) + ',' + (y1 + 4).toFixed(1) + '" fill="#fef08a"/>';
    });
    // Base pedestal & Art Deco diamond starburst topper
    out +=
      '<polygon points="' + (cx - 10) + ',' + (topY + h) + ' ' + (cx + 10) + ',' + (topY + h) + ' ' + (cx + 14) + ',' + (topY + h + 8) + ' ' + (cx - 14) + ',' + (topY + h + 8) + '" fill="url(#nn36-gold)"/>' +
      '<g class="nn36-gleam" style="--d:2.9s;--dl:-0.5s">' +
      '<path d="M' + cx + ' ' + (topY - 12) + ' L' + (cx + 3) + ' ' + (topY - 2) + ' L' + (cx + 12) + ' ' + (topY + 1) + ' L' + (cx + 3) + ' ' + (topY + 4) + ' L' + cx + ' ' + (topY + 14) + ' L' + (cx - 3) + ' ' + (topY + 4) + ' L' + (cx - 12) + ' ' + (topY + 1) + ' L' + (cx - 3) + ' ' + (topY - 2) + ' Z" fill="#fef08a" stroke="#b45309" stroke-width="0.9"/>' +
      '</g>';
    return '<g>' + out + '</g>';
  }

  // Jewel emerald-gold Art Deco Christmas tree medallion for title & product cards
  function decoBadgeSvg(uid) {
    return (
      '<svg viewBox="0 0 48 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn36-bg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a"/><stop offset="50%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient></defs>' +
      '<!-- Art Deco octagonal emerald shield -->' +
      '<polygon points="14,4 34,4 44,14 44,38 34,48 14,48 4,38 4,14" fill="#064e3b" stroke="url(#nn36-bg-' + uid + ')" stroke-width="2.2"/>' +
      '<polygon points="16,8 32,8 40,16 40,36 32,44 16,44 8,36 8,16" fill="none" stroke="#fde68a" stroke-width="0.9" opacity="0.75"/>' +
      '<!-- Geometric gold Art Deco Christmas tree inside -->' +
      '<polygon points="24,14 14,27 34,27" fill="none" stroke="url(#nn36-bg-' + uid + ')" stroke-width="1.8"/>' +
      '<polygon points="24,21 11,37 37,37" fill="none" stroke="url(#nn36-bg-' + uid + ')" stroke-width="1.8"/>' +
      '<line x1="24" y1="14" x2="24" y2="41" stroke="#fef08a" stroke-width="1.4"/>' +
      '<line x1="18" y1="41" x2="30" y2="41" stroke="#fbbf24" stroke-width="2"/>' +
      '<path d="M24 9 L25.6 13 L29.5 14.5 L25.6 16 L24 20 L22.4 16 L18.5 14.5 L22.4 13 Z" fill="#fef08a"/>' +
      '</svg>'
    );
  }

  // 1. Hero window (.m3h-win): Emerald velvet + 4-corner Art Deco gold fans + stepped hairline frame + geometric gold Christmas trees
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn36-win-layer');
    layer.appendChild(el('div', 'nn36-deco-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn36-gold" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fffbeb"/>' +
      '<stop offset="35%" stop-color="#fde047"/>' +
      '<stop offset="70%" stop-color="#f59e0b"/>' +
      '<stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- 4 Corner Art Deco Gold Sunburst Fans -->' +
      decoCornerFan(0, 0, 122, 0, 90, 8) +
      decoCornerFan(540, 0, 122, 90, 180, 8) +
      decoCornerFan(540, 400, 122, 180, 270, 8) +
      decoCornerFan(0, 400, 122, 270, 360, 8) +

      '<!-- Stepped Gatsby Art Deco double gold hairline border -->' +
      '<path d="M28 12 L512 12 L512 28 L528 28 L528 372 L512 372 L512 388 L28 388 L28 372 L12 372 L12 28 L28 28 Z" fill="none" stroke="url(#nn36-gold)" stroke-width="2"/>' +
      '<path d="M34 18 L506 18 L506 34 L522 34 L522 366 L506 366 L506 382 L34 382 L34 366 L18 366 L18 34 L34 34 Z" fill="none" stroke="#fef08a" stroke-width="0.9" opacity="0.65"/>' +

      '<!-- Top-center Art Deco diamond sunburst crest -->' +
      '<g transform="translate(270,32)">' +
      '<line x1="-110" y1="0" x2="-24" y2="0" stroke="url(#nn36-gold)" stroke-width="1.4"/>' +
      '<line x1="24" y1="0" x2="110" y2="0" stroke="url(#nn36-gold)" stroke-width="1.4"/>' +
      '<polygon points="0,-16 14,0 0,16 -14,0" fill="#065f46" stroke="url(#nn36-gold)" stroke-width="1.8"/>' +
      '<polygon points="0,-9 8,0 0,9 -8,0" fill="#fef08a"/>' +
      '</g>' +

      '<!-- Twin Symmetrical Geometric Art Deco Gold Christmas Trees flanking left & right -->' +
      decoTreeGroup(64, 152, 96, 156) +
      decoTreeGroup(476, 152, 96, 156) +

      '<!-- Bottom-center miniature Art Deco golden geometric pine -->' +
      decoTreeGroup(270, 314, 62, 62) +
      '</svg>'
    ));

    // Falling champagne-gold diamond dust
    for (var i = 0; i < 12; i++) {
      var sp = el('span', 'nn36-spark' + (i >= 6 ? ' nn36-mob-hide' : ''));
      sp.style.left = (6 + ((i * 19) % 88)) + '%';
      sp.style.setProperty('--sz', (5 + (i % 3) * 2) + 'px');
      sp.style.setProperty('--d', (5.4 + (i % 4) * 0.9).toFixed(2) + 's');
      sp.style.setProperty('--dl', (-((i * 0.92) % 5.4)).toFixed(2) + 's');
      sp.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 3) * 4)) + 'px');
      layer.appendChild(sp);
    }
    win.appendChild(layer);
  }

  // 2. Shop section: Art Deco gold corner fans & geometric hairline frieze + emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn36-title-deco', decoBadgeSvg('title')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn36-shop-layer');
    shopLayer.appendChild(el('div', 'nn36-shop-fans',
      '<svg viewBox="0 0 1200 205" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn36-gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef08a"/><stop offset="55%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#b45309"/></linearGradient></defs>' +
      '<line x1="20" y1="10" x2="1180" y2="10" stroke="url(#nn36-gold)" stroke-width="2" opacity="0.72"/>' +
      '<line x1="36" y1="16" x2="1164" y2="16" stroke="#f59e0b" stroke-width="1" opacity="0.55"/>' +
      decoCornerFan(0, 0, 118, 0, 90, 8) +
      decoCornerFan(1200, 0, 118, 90, 180, 8) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent Art Deco emerald-gold octagonal tree medallion
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn36) return;
      card.dataset.nn36 = '1';
      card.appendChild(el('div', 'nn36-card-deco', decoBadgeSvg('c' + idx)));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
