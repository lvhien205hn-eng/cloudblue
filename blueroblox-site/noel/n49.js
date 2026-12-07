(function () {
  if (document.documentElement.classList.contains('nn49')) return;
  document.documentElement.classList.add('nn49');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function gearPath(cx, cy, rOut, rIn, teeth) {
    var d = '';
    for (var i = 0; i < teeth; i++) {
      var a1 = (i / teeth) * Math.PI * 2;
      var a2 = ((i + 0.34) / teeth) * Math.PI * 2;
      var a3 = ((i + 0.5) / teeth) * Math.PI * 2;
      var a4 = ((i + 0.84) / teeth) * Math.PI * 2;
      var p1x = cx + Math.cos(a1) * rIn,  p1y = cy + Math.sin(a1) * rIn;
      var p2x = cx + Math.cos(a2) * rOut, p2y = cy + Math.sin(a2) * rOut;
      var p3x = cx + Math.cos(a3) * rOut, p3y = cy + Math.sin(a3) * rOut;
      var p4x = cx + Math.cos(a4) * rIn,  p4y = cy + Math.sin(a4) * rIn;
      d += (i === 0 ? 'M' : 'L') + p1x.toFixed(1) + ' ' + p1y.toFixed(1) +
        ' L' + p2x.toFixed(1) + ' ' + p2y.toFixed(1) +
        ' L' + p3x.toFixed(1) + ' ' + p3y.toFixed(1) +
        ' L' + p4x.toFixed(1) + ' ' + p4y.toFixed(1) + ' ';
    }
    return d + 'Z';
  }

  function gearMarkup(cx, cy, rOut, rIn, teeth, fill, stroke, holeFill, cls, dur) {
    return (
      '<g class="' + cls + '" style="--d:' + dur + 's">' +
      '<path d="' + gearPath(cx, cy, rOut, rIn, teeth) + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (rIn * 0.56).toFixed(1) + '" fill="' + stroke + '" opacity="0.25"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (rIn * 0.34).toFixed(1) + '" fill="' + holeFill + '" stroke="' + stroke + '" stroke-width="1.2"/>' +
      '</g>'
    );
  }

  function beltGiftMarkup(x, w, h, variant) {
    var y = 68 - h;
    var lidH = Math.max(8, Math.round(h * 0.24));
    var ribW = Math.max(6, Math.round(w * 0.16));
    var cx = x + w / 2;
    var bodyFill = variant === 0 ? '#c8102e' : (variant === 1 ? '#8b0d1f' : '#ffffff');
    var lidFill  = variant === 0 ? '#ef4444' : (variant === 1 ? '#be123c' : '#e11d2e');
    var ribFill  = variant === 2 ? '#c8102e' : '#f5b400';
    var bowFill  = variant === 2 ? '#fde047' : '#fde047';
    return (
      '<g>' +
      '<rect x="' + (x + 2) + '" y="' + (y + lidH) + '" width="' + (w - 4) + '" height="' + (h - lidH) + '" rx="3.5" fill="' + bodyFill + '" stroke="#7f1d1d" stroke-width="1.4"/>' +
      (variant === 2 ? '<rect x="' + (x + 7) + '" y="' + (y + lidH) + '" width="4" height="' + (h - lidH) + '" fill="#fca5a5"/><rect x="' + (x + w - 11) + '" y="' + (y + lidH) + '" width="4" height="' + (h - lidH) + '" fill="#fca5a5"/>' : '') +
      '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + lidH + '" rx="3" fill="' + lidFill + '" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="' + (cx - ribW / 2) + '" y="' + y + '" width="' + ribW + '" height="' + h + '" fill="' + ribFill + '"/>' +
      '<rect x="' + (x + 2) + '" y="' + (y + lidH + (h - lidH) * 0.42) + '" width="' + (w - 4) + '" height="5.5" fill="' + ribFill + '"/>' +
      '<path d="M' + cx + ' ' + y + ' C' + (cx - 12) + ' ' + (y - 12) + ' ' + (cx - 18) + ' ' + (y - 1) + ' ' + (cx - 5) + ' ' + y + ' Z" fill="' + bowFill + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<path d="M' + cx + ' ' + y + ' C' + (cx + 12) + ' ' + (y - 12) + ' ' + (cx + 18) + ' ' + (y - 1) + ' ' + (cx + 5) + ' ' + y + ' Z" fill="' + bowFill + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="' + cx + '" cy="' + y + '" r="3" fill="#fffbeb" stroke="#b45309" stroke-width="0.9"/>' +
      '</g>'
    );
  }

  function beltSegmentSvg() {
    var boxes = [
      [18, 52, 46, 0], [102, 44, 38, 2], [176, 58, 52, 1], [268, 48, 42, 0],
      [348, 54, 48, 2], [434, 42, 36, 1], [506, 56, 50, 0], [596, 48, 44, 2],
      [676, 54, 46, 1], [762, 46, 40, 0], [840, 58, 52, 2], [932, 46, 42, 1]
    ];
    var out = '';
    for (var i = 0; i < boxes.length; i++) {
      out += beltGiftMarkup(boxes[i][0], boxes[i][1], boxes[i][2], boxes[i][3]);
    }
    return '<svg viewBox="0 0 1000 70" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' + out + '</svg>';
  }

  function railSvg() {
    var rollers = '';
    for (var x = 36; x <= 1080; x += 68) {
      rollers += gearMarkup(x, 16, 10.5, 7.6, 8, '#fde047', '#92400e', '#c8102e', 'nn49-gear-cw', 4.2);
    }
    return (
      '<svg viewBox="0 0 1120 32" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn49-rl" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#c8102e"/><stop offset="50%" stop-color="#8b0d1f"/><stop offset="100%" stop-color="#580716"/>' +
      '</linearGradient></defs>' +
      '<rect x="4" y="3" width="1112" height="26" rx="13" fill="url(#nn49-rl)" stroke="#fde68a" stroke-width="2"/>' +
      '<line x1="18" y1="7" x2="1102" y2="7" stroke="#f5b400" stroke-width="1.4" stroke-dasharray="12 8" opacity="0.7"/>' +
      rollers +
      '</svg>'
    );
  }

  function hookHatSvg() {
    return (
      '<svg viewBox="0 0 98 112" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn49-hh" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient></defs>' +
      '<!-- Brass workshop hook -->' +
      '<circle cx="48" cy="12" r="7" fill="#f5b400" stroke="#92400e" stroke-width="1.6"/>' +
      '<path d="M48 18 L48 28 C48 34 56 34 56 28" fill="none" stroke="#d97706" stroke-width="3.4" stroke-linecap="round"/>' +
      '<!-- Red velvet Santa hat draped down from the brass hook -->' +
      '<path d="M47 26 C26 32 16 56 14 78 L80 78 C78 52 68 34 52 26 Z" fill="url(#nn49-hh)" stroke="#7f1d1d" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M45 30 C64 42 74 60 84 82 C72 80 62 72 56 58" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<path d="M36 42 C32 54 30 64 30 72" fill="none" stroke="#fca5a5" stroke-width="2.6" stroke-linecap="round" opacity="0.45"/>' +
      '<!-- Fluffy white fur brim & pom-pom -->' +
      '<rect x="10" y="72" width="74" height="16" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '<circle cx="84" cy="84" r="9.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg() {
    return (
      '<svg viewBox="0 0 44 46" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="16" width="32" height="26" rx="3.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="4" y="11" width="36" height="8" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="19" y="11" width="6" height="31" fill="#fde047"/>' +
      '<rect x="6" y="26" width="32" height="5" fill="#fde047"/>' +
      '<path d="M22 11 C14 2 8 7 16 11 Z M22 11 C30 2 36 7 28 11 Z" fill="#f5b400" stroke="#92400e" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Hero foot continuous conveyor belt carrying red gifts
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var conv = el('div', 'nn49-conveyor');
    var track = el('div', 'nn49-belt-track');
    track.appendChild(el('div', 'nn49-belt-seg', beltSegmentSvg()));
    track.appendChild(el('div', 'nn49-belt-seg', beltSegmentSvg()));
    conv.appendChild(track);
    conv.appendChild(el('div', 'nn49-belt-rail', railSvg()));
    hero.appendChild(conv);
  }

  // 2. Hero sky window (.m3h-win): interlocking spinning red-gold gears + Santa hat on brass hook
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn49-win-layer');
    layer.appendChild(el('div', 'nn49-win-gears-tl',
      '<svg viewBox="0 0 124 116" width="100%" height="100%" xmlns="' + NS + '">' +
      gearMarkup(42, 42, 34, 26, 10, '#c8102e', '#7f1d1d', '#fde68a', 'nn49-gear-cw', 8) +
      gearMarkup(88, 76, 24, 18, 8, '#f5b400', '#92400e', '#c8102e', 'nn49-gear-ccw', 6) +
      '</svg>'
    ));
    layer.appendChild(el('div', 'nn49-win-hook-hat', hookHatSvg()));
    layer.appendChild(el('div', 'nn49-win-gears-br',
      '<svg viewBox="0 0 116 94" width="100%" height="100%" xmlns="' + NS + '">' +
      gearMarkup(76, 54, 30, 23, 10, '#c8102e', '#7f1d1d', '#fde68a', 'nn49-gear-ccw', 7.5) +
      gearMarkup(34, 62, 20, 15, 8, '#fde047', '#92400e', '#8b0d1f', 'nn49-gear-cw', 5.5) +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. #cat-title spinning workshop gear + MutationObserver
  var titleGear = el('span', 'nn49-title-gear',
    '<svg viewBox="0 0 42 42" width="100%" height="100%" xmlns="' + NS + '">' +
    gearMarkup(21, 21, 18, 13.5, 8, '#c8102e', '#7f1d1d', '#fde047', 'nn49-gear-cw', 6) +
    '</svg>'
  );
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleGear.parentNode !== ct) ct.appendChild(titleGear);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section backdrop + spinning corner workshop gears
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn49-shop-layer');
    sl.appendChild(el('div', 'nn49-shop-gears',
      '<svg viewBox="0 0 108 86" width="100%" height="100%" xmlns="' + NS + '">' +
      gearMarkup(68, 42, 28, 21, 10, '#c8102e', '#7f1d1d', '#fde68a', 'nn49-gear-cw', 8) +
      gearMarkup(30, 56, 19, 14, 8, '#f5b400', '#92400e', '#c8102e', 'nn49-gear-ccw', 5.5) +
      '</svg>'
    ));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): spinning workshop gear + red gift box
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn49) return;
      card.dataset.nn49 = '1';
      card.appendChild(el('div', 'nn49-card-gear',
        '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '">' +
        gearMarkup(19, 19, 16, 12, 8, idx % 2 ? '#f5b400' : '#c8102e', '#7f1d1d', '#fef9c3', idx % 2 ? 'nn49-gear-ccw' : 'nn49-gear-cw', 6.5) +
        '</svg>'
      ));
      card.appendChild(el('div', 'nn49-card-gift', miniGiftSvg()));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
