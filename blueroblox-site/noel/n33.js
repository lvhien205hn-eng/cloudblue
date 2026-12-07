(function () {
  if (document.documentElement.classList.contains('nn33')) return;
  document.documentElement.classList.add('nn33');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Generate crisp SVG gear wheel centered at (cx, cy)
  function gearSvg(cx, cy, rOuter, rInner, teeth, fill, stroke, cls, dur, dl) {
    var pts = [];
    for (var i = 0; i < teeth * 2; i++) {
      var a1 = (i * Math.PI) / teeth;
      var a2 = ((i + 0.45) * Math.PI) / teeth;
      var r = i % 2 === 0 ? rOuter : rInner;
      pts.push((cx + Math.cos(a1) * r).toFixed(1) + ',' + (cy + Math.sin(a1) * r).toFixed(1));
      pts.push((cx + Math.cos(a2) * r).toFixed(1) + ',' + (cy + Math.sin(a2) * r).toFixed(1));
    }
    var rHole = rInner * 0.44;
    var spokes = '';
    for (var s = 0; s < 6; s++) {
      var sa = (s * Math.PI) / 3;
      spokes += '<line x1="' + cx + '" y1="' + cy + '" x2="' + (cx + Math.cos(sa) * rInner * 0.85).toFixed(1) + '" y2="' + (cy + Math.sin(sa) * rInner * 0.85).toFixed(1) + '" stroke="' + stroke + '" stroke-width="2.2"/>';
    }
    return (
      '<g class="' + cls + '" style="--d:' + dur + 's;--dl:' + dl + 's">' +
      '<polygon points="' + pts.join(' ') + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.3" stroke-linejoin="round"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (rInner * 0.72).toFixed(1) + '" fill="#0f1d45" stroke="' + stroke + '" stroke-width="1.2"/>' +
      spokes +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + rHole.toFixed(1) + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.2"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (rHole * 0.4).toFixed(1) + '" fill="#071026"/>' +
      '</g>'
    );
  }

  // Ornate gilded Roman-numeral midnight clock face (hands at 11:58!)
  function antiqueClockDial(cx, cy, r) {
    var ticks = '';
    for (var i = 0; i < 12; i++) {
      var a = (i * 30 - 90) * Math.PI / 180;
      var r1 = r * (i % 3 === 0 ? 0.73 : 0.8);
      var r2 = r * 0.9;
      ticks += '<line x1="' + (cx + Math.cos(a) * r1).toFixed(1) + '" y1="' + (cy + Math.sin(a) * r1).toFixed(1) +
        '" x2="' + (cx + Math.cos(a) * r2).toFixed(1) + '" y2="' + (cy + Math.sin(a) * r2).toFixed(1) +
        '" stroke="' + (i === 0 ? '#b91c1c' : '#1e293b') + '" stroke-width="' + (i % 3 === 0 ? 2.6 : 1.5) + '" stroke-linecap="round"/>';
    }
    return (
      '<g>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r + 8) + '" fill="url(#nn33-brass)" stroke="#78350f" stroke-width="2"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r + 3) + '" fill="none" stroke="#fef08a" stroke-width="1.4" stroke-dasharray="4 4"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="#fffbeb" stroke="#b45309" stroke-width="1.8"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.66).toFixed(1) + '" fill="none" stroke="#d97706" stroke-width="0.9" opacity="0.6"/>' +
      ticks +
      '<!-- Roman XII, III, VI, IX -->' +
      '<text x="' + cx + '" y="' + (cy - r * 0.48).toFixed(1) + '" text-anchor="middle" font-family="Georgia,serif" font-weight="700" font-size="' + (r * 0.24).toFixed(1) + '" fill="#991b1b">XII</text>' +
      '<text x="' + (cx + r * 0.54).toFixed(1) + '" y="' + (cy + r * 0.08).toFixed(1) + '" text-anchor="middle" font-family="Georgia,serif" font-weight="700" font-size="' + (r * 0.2).toFixed(1) + '" fill="#1e293b">III</text>' +
      '<text x="' + cx + '" y="' + (cy + r * 0.62).toFixed(1) + '" text-anchor="middle" font-family="Georgia,serif" font-weight="700" font-size="' + (r * 0.2).toFixed(1) + '" fill="#1e293b">VI</text>' +
      '<text x="' + (cx - r * 0.54).toFixed(1) + '" y="' + (cy + r * 0.08).toFixed(1) + '" text-anchor="middle" font-family="Georgia,serif" font-weight="700" font-size="' + (r * 0.2).toFixed(1) + '" fill="#1e293b">IX</text>' +
      '<!-- Hour hand pointing nearly at 12 (11:58) -->' +
      '<line x1="' + cx + '" y1="' + cy + '" x2="' + (cx - r * 0.06).toFixed(1) + '" y2="' + (cy - r * 0.42).toFixed(1) + '" stroke="#0f172a" stroke-width="3.4" stroke-linecap="round"/>' +
      '<!-- Minute hand at 58 minutes (almost midnight!) -->' +
      '<line x1="' + cx + '" y1="' + cy + '" x2="' + (cx - r * 0.14).toFixed(1) + '" y2="' + (cy - r * 0.66).toFixed(1) + '" stroke="#b91c1c" stroke-width="2.4" stroke-linecap="round"/>' +
      '<!-- Gold filigree center pin -->' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="4.5" fill="#f59e0b" stroke="#78350f" stroke-width="1.3"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="1.8" fill="#fffbeb"/>' +
      '</g>'
    );
  }

  // Mini antique pocket watch SVG for title & product cards
  function pocketWatchSvg(uid) {
    return (
      '<svg viewBox="0 0 48 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn33-pw-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a"/><stop offset="50%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#92400e"/>' +
      '</linearGradient></defs>' +
      '<circle cx="24" cy="7" r="4.5" fill="none" stroke="#f59e0b" stroke-width="2.2"/>' +
      '<rect x="21" y="10" width="6" height="4" rx="1" fill="#d97706" stroke="#78350f" stroke-width="0.9"/>' +
      '<circle cx="24" cy="31" r="18" fill="url(#nn33-pw-' + uid + ')" stroke="#78350f" stroke-width="1.4"/>' +
      '<circle cx="24" cy="31" r="14" fill="#fffbeb" stroke="#b45309" stroke-width="1"/>' +
      '<line x1="24" y1="19" x2="24" y2="21.5" stroke="#b91c1c" stroke-width="1.8"/>' +
      '<line x1="36" y1="31" x2="33.5" y2="31" stroke="#1e293b" stroke-width="1.4"/>' +
      '<line x1="24" y1="43" x2="24" y2="40.5" stroke="#1e293b" stroke-width="1.4"/>' +
      '<line x1="12" y1="31" x2="14.5" y2="31" stroke="#1e293b" stroke-width="1.4"/>' +
      '<line x1="24" y1="31" x2="22.8" y2="23.5" stroke="#0f172a" stroke-width="2.1" stroke-linecap="round"/>' +
      '<line x1="24" y1="31" x2="21.2" y2="20.2" stroke="#dc2626" stroke-width="1.5" stroke-linecap="round"/>' +
      '<circle cx="24" cy="31" r="2.2" fill="#f59e0b" stroke="#78350f" stroke-width="0.8"/>' +
      '<!-- Festive holly sprig on rim -->' +
      '<path d="M35 19 C38 13 44 15 44 20 C39 20 38 22 35 19 Z" fill="#15803d"/>' +
      '<circle cx="35.5" cy="19.5" r="2.2" fill="#dc2626"/>' +
      '</svg>'
    );
  }

  // 1. Hero window (.m3h-win): Antique midnight gilded clock + turning brass gears + holly & small golden stars
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn33-win-layer');
    var stars = '';
    var starCoords = [
      [196, 32, 9], [280, 24, 7], [362, 24, 8], [430, 36, 10],
      [482, 46, 9], [44, 206, 8], [500, 184, 9], [160, 355, 8],
      [270, 368, 9], [395, 360, 7]
    ];
    starCoords.forEach(function (s, idx) {
      var x = s[0], y = s[1], sz = s[2];
      stars += '<path class="nn33-star-twinkle" style="--d:' + (2.3 + (idx % 4) * 0.45).toFixed(2) + 's;--dl:' + (-idx * 0.42).toFixed(2) + 's" d="M' + x + ' ' + (y - sz) + ' L' + (x + sz * 0.26) + ' ' + (y - sz * 0.26) + ' L' + (x + sz) + ' ' + y + ' L' + (x + sz * 0.26) + ' ' + (y + sz * 0.26) + ' L' + x + ' ' + (y + sz) + ' L' + (x - sz * 0.26) + ' ' + (y + sz * 0.26) + ' L' + (x - sz) + ' ' + y + ' L' + (x - sz * 0.26) + ' ' + (y - sz * 0.26) + ' Z" fill="#fef08a"/>';
    });

    layer.appendChild(el('div', 'nn33-clock-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn33-brass" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a"/>' +
      '<stop offset="42%" stop-color="#f59e0b"/>' +
      '<stop offset="78%" stop-color="#b45309"/>' +
      '<stop offset="100%" stop-color="#78350f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn33-brass2" x1="1" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fde68a"/>' +
      '<stop offset="55%" stop-color="#d97706"/>' +
      '<stop offset="100%" stop-color="#92400e"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Filigree antique double border frame -->' +
      '<rect x="10" y="10" width="520" height="380" rx="20" fill="none" stroke="url(#nn33-brass)" stroke-width="2" opacity="0.72"/>' +
      '<rect x="17" y="17" width="506" height="366" rx="15" fill="none" stroke="#fef08a" stroke-width="0.9" stroke-dasharray="6 6" opacity="0.5"/>' +

      '<!-- Interlocking slowly turning brass clockwork gears -->' +
      gearSvg(140, 108, 38, 30, 12, 'url(#nn33-brass2)', '#78350f', 'nn33-gear-cw', 22, -2) +
      gearSvg(46, 174, 28, 22, 10, 'url(#nn33-brass)', '#78350f', 'nn33-gear-ccw', 16, -4) +
      gearSvg(478, 84, 44, 35, 14, 'url(#nn33-brass)', '#78350f', 'nn33-gear-cw', 26, -3) +
      gearSvg(422, 124, 24, 18, 9, 'url(#nn33-brass2)', '#78350f', 'nn33-gear-ccw', 14, -1) +
      gearSvg(484, 330, 42, 33, 12, 'url(#nn33-brass2)', '#78350f', 'nn33-gear-ccw', 20, -5) +
      gearSvg(426, 360, 26, 20, 10, 'url(#nn33-brass)', '#78350f', 'nn33-gear-cw', 15, -2) +

      '<!-- Grand Antique Gilded Clock Dial fully visible in upper-left corner (hands at 11:58 midnight!) -->' +
      antiqueClockDial(76, 76, 54) +

      '<!-- Swinging brass pendulum beneath top-right gear -->' +
      '<g class="nn33-pendulum">' +
      '<line x1="478" y1="122" x2="478" y2="232" stroke="url(#nn33-brass)" stroke-width="3.2"/>' +
      '<circle cx="478" cy="242" r="15" fill="url(#nn33-brass)" stroke="#78350f" stroke-width="1.6"/>' +
      '<circle cx="478" cy="242" r="9.5" fill="none" stroke="#fffbeb" stroke-width="1.2"/>' +
      '</g>' +

      '<!-- Festive Christmas pine & golden bell trim along bottom-left -->' +
      '<g transform="translate(22,312)">' +
      '<path d="M0 76 Q52 46 110 70" fill="none" stroke="#15803d" stroke-width="10" stroke-linecap="round"/>' +
      '<path d="M4 74 Q54 48 106 68" fill="none" stroke="#22c55e" stroke-width="3" stroke-dasharray="5 6"/>' +
      '<circle cx="36" cy="57" r="5" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="46" cy="60" r="4.5" fill="#ef4444"/><circle cx="41" cy="51" r="4.5" fill="#b91c1c"/>' +
      '<!-- Antique brass Christmas bell -->' +
      '<path d="M74 28 C66 28 62 42 58 54 L90 54 C86 42 82 28 74 28 Z" fill="url(#nn33-brass)" stroke="#78350f" stroke-width="1.5"/>' +
      '<circle cx="74" cy="56" r="4.5" fill="#d97706" stroke="#78350f" stroke-width="1"/>' +
      '</g>' +

      '<!-- Bottom center golden Christmas pine silhouette with 12-o-clock starburst -->' +
      '<g transform="translate(234,316)">' +
      '<polygon points="36,12 10,64 62,64" fill="#14532d" stroke="#f59e0b" stroke-width="1.5" stroke-linejoin="round"/>' +
      '<circle cx="28" cy="40" r="3" fill="#fef08a"/><circle cx="44" cy="44" r="3" fill="#dc2626"/><circle cx="36" cy="55" r="3.2" fill="#f59e0b"/>' +
      '<path d="M36 0 L38.5 8 L46.5 10.5 L38.5 13 L36 21 L33.5 13 L25.5 10.5 L33.5 8 Z" fill="#fef08a" stroke="#b45309" stroke-width="0.8"/>' +
      '</g>' +

      '<!-- Twinkling small gold midnight stars -->' +
      stars +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 2. Shop section: antique brass filigree arch & turning corner gears
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn33-title-watch', pocketWatchSvg('title')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn33-shop-layer');
    shopLayer.appendChild(el('div', 'nn33-shop-arch',
      '<svg viewBox="0 0 1200 200" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn33-sb" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef08a"/><stop offset="50%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#b45309"/></linearGradient></defs>' +
      gearSvg(52, 132, 34, 26, 12, 'url(#nn33-sb)', '#78350f', 'nn33-gear-cw', 24, -1) +
      gearSvg(100, 160, 20, 15, 9, 'url(#nn33-sb)', '#78350f', 'nn33-gear-ccw', 16, -3) +
      gearSvg(1148, 132, 34, 26, 12, 'url(#nn33-sb)', '#78350f', 'nn33-gear-ccw', 24, -2) +
      gearSvg(1100, 160, 20, 15, 9, 'url(#nn33-sb)', '#78350f', 'nn33-gear-cw', 16, -4) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent gilded midnight pocket watch charm
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn33) return;
      card.dataset.nn33 = '1';
      card.appendChild(el('div', 'nn33-card-watch', pocketWatchSvg('c' + idx)));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
