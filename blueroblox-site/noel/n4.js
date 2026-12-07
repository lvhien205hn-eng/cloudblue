(function () {
  if (document.documentElement.classList.contains('nn4')) return;
  document.documentElement.classList.add('nn4');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Sculpted vintage brass Christmas storm lantern (đèn bão) SVG with glowing candle flame inside
  function lanternSvg(uid, chainLen) {
    var cLen = chainLen || 28;
    var h = cLen + 74;
    return (
      '<svg viewBox="0 0 60 ' + h + '" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn4-lg-' + uid + '" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.98"/>' +
      '<stop offset="35%" stop-color="#fef08a" stop-opacity="0.88"/>' +
      '<stop offset="70%" stop-color="#f59e0b" stop-opacity="0.34"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<!-- Hanging chain -->' +
      '<line x1="30" y1="0" x2="30" y2="' + cLen + '" stroke="#b45309" stroke-width="2" stroke-dasharray="4 2"/>' +
      '<circle cx="30" cy="' + (cLen + 4) + '" r="4.5" fill="none" stroke="#d97706" stroke-width="2"/>' +
      '<g transform="translate(0,' + cLen + ')">' +
      '<!-- Warm lantern glow halo -->' +
      '<circle class="nn4-halo" style="--gd:2.5s;--dl:-0.4s" cx="30" cy="40" r="27" fill="url(#nn4-lg-' + uid + ')"/>' +
      '<!-- Vintage domed lantern cap -->' +
      '<path d="M16 18 C18 9 42 9 44 18 Z" fill="#92400e" stroke="#451a03" stroke-width="1.3"/>' +
      '<rect x="13" y="18" width="34" height="5" rx="2.5" fill="#b45309" stroke="#451a03" stroke-width="1.2"/>' +
      '<!-- Tiny evergreen holly sprig on lantern roof -->' +
      '<path d="M18 17 C12 11 8 14 7 18 C12 18 14 21 18 18 Z" fill="#15803d"/>' +
      '<circle cx="17" cy="17.5" r="2.2" fill="#dc2626"/>' +
      '<!-- Curved glass globe -->' +
      '<path d="M17 23 C12 34 12 46 17 56 L43 56 C48 46 48 34 43 23 Z" fill="#fef9c3" fill-opacity="0.72" stroke="#b45309" stroke-width="1.5"/>' +
      '<!-- Protective side guards -->' +
      '<path d="M13 21 C8 34 8 46 13 58 M47 21 C52 34 52 46 47 58" fill="none" stroke="#92400e" stroke-width="1.8" stroke-linecap="round"/>' +
      '<!-- Inner white candle & flickering flame -->' +
      '<rect x="26" y="42" width="8" height="13" rx="1.5" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.8"/>' +
      '<g class="nn4-flame" style="--fd:1.25s;--dl:-0.3s">' +
      '<path d="M30 28 C34 33.5 34 39.5 30 41.5 C26 39.5 26 33.5 30 28 Z" fill="#ea580c"/>' +
      '<path d="M30 31.5 C32.2 35 32.2 39 30 40.6 C27.8 39 27.8 35 30 31.5 Z" fill="#fef08a"/>' +
      '</g>' +
      '<!-- Brass oil base -->' +
      '<rect x="14" y="56" width="32" height="5" rx="2.5" fill="#b45309" stroke="#451a03" stroke-width="1.2"/>' +
      '<path d="M17 61 L43 61 L39 68 L21 68 Z" fill="#92400e" stroke="#451a03" stroke-width="1.2"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Glowing white wax pillar candle SVG
  function whiteCandleSvg(uid, h) {
    return (
      '<svg viewBox="0 0 38 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn4-wc-' + uid + '" cx="50%" cy="32%" r="48%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="50%" stop-color="#fbbf24" stop-opacity="0.36"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<circle class="nn4-halo" style="--gd:2.3s;--dl:-0.6s" cx="19" cy="17" r="16" fill="url(#nn4-wc-' + uid + ')"/>' +
      '<rect x="13" y="' + (48 - h) + '" width="12" height="' + h + '" rx="2.4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<path d="M13 ' + (51 - h) + ' Q16 ' + (55 - h) + ' 19 ' + (51 - h) + ' Q22 ' + (54 - h) + ' 25 ' + (50 - h) + '" fill="none" stroke="#f8fafc" stroke-width="2" stroke-linecap="round"/>' +
      '<ellipse cx="19" cy="49" rx="10" ry="2.6" fill="#d97706" stroke="#92400e" stroke-width="1"/>' +
      '<g class="nn4-flame" style="--fd:1.3s;--dl:-0.2s">' +
      '<path d="M19 ' + (33 - h) + ' C22.5 ' + (38 - h) + ' 23 ' + (44 - h) + ' 19 ' + (46 - h) + ' C15 ' + (44 - h) + ' 15.5 ' + (38 - h) + ' 19 ' + (33 - h) + ' Z" fill="#f97316"/>' +
      '<path d="M19 ' + (37 - h) + ' C21 ' + (40 - h) + ' 21.2 ' + (43.5 - h) + ' 19 ' + (45 - h) + ' C16.8 ' + (43.5 - h) + ' 17 ' + (40 - h) + ' 19 ' + (37 - h) + ' Z" fill="#fef08a"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // 1. Vertical swaying storm lanterns & white candles along sidebar seam on PC (id="nx-n4-rail")
  var rail = el('div', 'nn4-rail');
  rail.id = 'nx-n4-rail';
  rail.appendChild(el('span', 'nn4-rail-wire'));

  [
    { t: '38px',  d: '4.5s', dl: '-0.3s' },
    { t: '245px', d: '5.1s', dl: '-1.7s' },
    { t: '475px', d: '4.3s', dl: '-2.6s' },
    { t: '695px', d: '4.8s', dl: '-1.1s' }
  ].forEach(function (item, i) {
    var lt = el('div', 'nn4-rail-lantern', lanternSvg('r' + i, 14));
    lt.style.top = item.t;
    lt.style.setProperty('--d', item.d);
    lt.style.setProperty('--dl', item.dl);
    rail.appendChild(lt);
  });

  [
    { t: '158px', h: 18 },
    { t: '378px', h: 20 },
    { t: '602px', h: 18 }
  ].forEach(function (c, i) {
    var cd = el('div', 'nn4-rail-candle', whiteCandleSvg('rc' + i, c.h));
    cd.style.top = c.t;
    rail.appendChild(cd);
  });

  // Rising golden fireflies floating up along the sidebar seam
  [
    [12, 6, 5.4, -0.5, 10, '18%'], [24, 5, 6.2, -2.3, -8, '42%'],
    [18, 6, 5.8, -1.4, 12, '66%'], [14, 5, 6.0, -3.5, -10, '8%']
  ].forEach(function (f) {
    var ff = el('span', 'nn4-firefly');
    ff.style.left = f[0] + 'px';
    ff.style.width = f[1] + 'px';
    ff.style.height = f[1] + 'px';
    ff.style.setProperty('--d', f[2] + 's');
    ff.style.setProperty('--dl', f[3] + 's');
    ff.style.setProperty('--dx', f[4] + 'px');
    ff.style.setProperty('--by', f[5]);
    rail.appendChild(ff);
  });

  document.body.appendChild(rail);

  // 2. Hero sky window (.m3h-win): hanging brass storm lanterns + row of glowing white candles + rising golden fireflies
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn4-win-layer');

    var ltL = el('div', 'nn4-win-lantern nn4-win-lantern-l', lanternSvg('wl', 32));
    ltL.style.setProperty('--d', '4.7s');
    ltL.style.setProperty('--dl', '-0.6s');
    layer.appendChild(ltL);

    var ltR = el('div', 'nn4-win-lantern nn4-win-lantern-r', lanternSvg('wr', 36));
    ltR.style.setProperty('--d', '5.2s');
    ltR.style.setProperty('--dl', '-2.2s');
    layer.appendChild(ltR);

    // Row of ivory-white pillar candles nestled in pine greenery along the bottom of .m3h-win
    layer.appendChild(el('div', 'nn4-win-candles',
      '<svg viewBox="0 0 540 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn4-chalo" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.96"/>' +
      '<stop offset="48%" stop-color="#f59e0b" stop-opacity="0.4"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<!-- Snowy evergreen pine bed across bottom -->' +
      '<path d="M0 112 L0 90 Q135 76 270 92 Q405 106 540 86 L540 112 Z" fill="#14532d"/>' +
      '<path d="M0 94 Q135 80 270 96 Q405 108 540 90" fill="none" stroke="#22c55e" stroke-width="2.2" stroke-dasharray="6 5" opacity="0.72"/>' +
      '<path d="M0 112 L0 100 Q135 92 270 102 Q405 110 540 98 L540 112 Z" fill="#f8fafc" opacity="0.88"/>' +
      '<!-- Left cluster of 3 white pillar candles -->' +
      '<g transform="translate(20,14)">' +
      '<circle class="nn4-halo" style="--gd:2.4s;--dl:-0.2s" cx="18" cy="30" r="22" fill="url(#nn4-chalo)"/>' +
      '<circle class="nn4-halo" style="--gd:2.8s;--dl:-1.0s" cx="46" cy="14" r="24" fill="url(#nn4-chalo)"/>' +
      '<circle class="nn4-halo" style="--gd:2.2s;--dl:-1.8s" cx="76" cy="36" r="20" fill="url(#nn4-chalo)"/>' +
      '<rect x="10" y="42" width="16" height="44" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<rect x="36" y="26" width="20" height="60" rx="3.5" fill="#fffdf7" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<rect x="68" y="48" width="16" height="38" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M10 46 Q14 52 18 46 Q22 50 26 45 M36 30 Q42 37 46 31 Q51 36 56 30" fill="none" stroke="#fef3c7" stroke-width="2.2" stroke-linecap="round"/>' +
      '<g class="nn4-flame" style="--fd:1.25s;--dl:-0.2s"><path d="M18 24 C22 30 22.5 38 18 40.5 C13.5 38 14 30 18 24 Z" fill="#f97316"/><path d="M18 28.5 C20.4 32.5 20.6 37 18 39 C15.4 37 15.6 32.5 18 28.5 Z" fill="#fef08a"/></g>' +
      '<g class="nn4-flame" style="--fd:1.45s;--dl:-0.9s"><path d="M46 7 C50.5 13.5 51 22 46 24.5 C41 22 41.5 13.5 46 7 Z" fill="#f97316"/><path d="M46 11.5 C48.8 16 49 21 46 23 C43 21 43.2 16 46 11.5 Z" fill="#fef08a"/></g>' +
      '<g class="nn4-flame" style="--fd:1.15s;--dl:-1.4s"><path d="M76 31 C79.5 36.5 80 43.5 76 46 C72 43.5 72.5 36.5 76 31 Z" fill="#f97316"/><path d="M76 35 C78 38.5 78.2 42.8 76 44.6 C73.8 42.8 74 38.5 76 35 Z" fill="#fef08a"/></g>' +
      '</g>' +
      '<!-- Right cluster of 3 white pillar candles -->' +
      '<g transform="translate(426,14)">' +
      '<circle class="nn4-halo" style="--gd:2.5s;--dl:-0.5s" cx="18" cy="36" r="20" fill="url(#nn4-chalo)"/>' +
      '<circle class="nn4-halo" style="--gd:2.7s;--dl:-1.4s" cx="48" cy="14" r="24" fill="url(#nn4-chalo)"/>' +
      '<circle class="nn4-halo" style="--gd:2.3s;--dl:-2.0s" cx="76" cy="30" r="22" fill="url(#nn4-chalo)"/>' +
      '<rect x="10" y="48" width="16" height="38" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<rect x="38" y="26" width="20" height="60" rx="3.5" fill="#fffdf7" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<rect x="68" y="42" width="16" height="44" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M38 30 Q44 37 48 31 Q53 36 58 30 M68 46 Q72 52 76 46 Q80 50 84 45" fill="none" stroke="#fef3c7" stroke-width="2.2" stroke-linecap="round"/>' +
      '<g class="nn4-flame" style="--fd:1.2s;--dl:-0.5s"><path d="M18 31 C21.5 36.5 22 43.5 18 46 C14 43.5 14.5 36.5 18 31 Z" fill="#f97316"/><path d="M18 35 C20 38.5 20.2 42.8 18 44.6 C15.8 42.8 16 38.5 18 35 Z" fill="#fef08a"/></g>' +
      '<g class="nn4-flame" style="--fd:1.4s;--dl:-1.1s"><path d="M48 7 C52.5 13.5 53 22 48 24.5 C43 22 43.5 13.5 48 7 Z" fill="#f97316"/><path d="M48 11.5 C50.8 16 51 21 48 23 C45 21 45.2 16 48 11.5 Z" fill="#fef08a"/></g>' +
      '<g class="nn4-flame" style="--fd:1.3s;--dl:-0.8s"><path d="M76 24 C80 30 80.5 38 76 40.5 C71.5 38 72 30 76 24 Z" fill="#f97316"/><path d="M76 28.5 C78.4 32.5 78.6 37 76 39 C73.4 37 73.6 32.5 76 28.5 Z" fill="#fef08a"/></g>' +
      '</g>' +
      '<!-- Festive red holly berries nestled among pine boughs -->' +
      '<circle cx="118" cy="88" r="3.4" fill="#dc2626"/><circle cx="126" cy="91" r="3" fill="#ef4444"/>' +
      '<circle cx="414" cy="91" r="3" fill="#ef4444"/><circle cx="422" cy="88" r="3.4" fill="#dc2626"/>' +
      '</svg>'
    ));

    // Rising golden fireflies drifting gently up across .m3h-win
    var fireflies = [
      [8, 7, 5.4, -0.6, 16, '22px'], [17, 5, 6.2, -2.4, -14, '34px'], [26, 6, 5.8, -1.5, 12, '18px'],
      [74, 6, 5.6, -2.9, -16, '24px'], [83, 7, 6.4, -0.9, 14, '30px'], [92, 5, 5.2, -3.7, -12, '20px'],
      [13, 4, 6.0, -4.1, 10, '90px'], [88, 4, 5.7, -1.9, -10, '96px'], [48, 5, 6.5, -2.1, 12, '12px']
    ];
    fireflies.forEach(function (f, i) {
      var ff = el('span', 'nn4-firefly' + (i >= 6 ? ' nn4-mob-hide' : ''));
      ff.style.left = f[0] + '%';
      ff.style.width = f[1] + 'px';
      ff.style.height = f[1] + 'px';
      ff.style.setProperty('--d', f[2] + 's');
      ff.style.setProperty('--dl', f[3] + 's');
      ff.style.setProperty('--dx', f[4] + 'px');
      ff.style.setProperty('--by', f[5]);
      layer.appendChild(ff);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): swaying lantern beside #cat-title + hanging storm lanterns & fireflies in shop sky
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn4-title-lantern', lanternSvg('title', 8)));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn4-shop-layer');
    [
      { l: '2%',  d: '4.8s', dl: '-0.5s' },
      { l: '36%', d: '5.3s', dl: '-1.9s', mobHide: true },
      { r: '35%', d: '4.5s', dl: '-2.8s', mobHide: true },
      { r: '2%',  d: '5.0s', dl: '-1.2s' }
    ].forEach(function (s, i) {
      var n = el('div', 'nn4-shop-lantern' + (s.mobHide ? ' nn4-mob-hide' : ''), lanternSvg('s' + i, 24));
      if (s.l) n.style.left = s.l;
      if (s.r) n.style.right = s.r;
      n.style.setProperty('--d', s.d);
      n.style.setProperty('--dl', s.dl);
      shopLayer.appendChild(n);
    });

    [
      [6, 6, 6.0, -0.8, 14, '16%'], [28, 5, 5.6, -2.5, -12, '24%'],
      [72, 6, 6.2, -1.6, 16, '22%'], [94, 5, 5.4, -3.2, -14, '18%']
    ].forEach(function (f, i) {
      var ff = el('span', 'nn4-firefly' + (i >= 2 ? ' nn4-mob-hide' : ''));
      ff.style.left = f[0] + '%';
      ff.style.width = f[1] + 'px';
      ff.style.height = f[1] + 'px';
      ff.style.setProperty('--d', f[2] + 's');
      ff.style.setProperty('--dl', f[3] + 's');
      ff.style.setProperty('--dx', f[4] + 'px');
      ff.style.setProperty('--by', f[5]);
      shopLayer.appendChild(ff);
    });

    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent swaying mini lantern + glowing white candle
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn4) return;
      card.dataset.nn4 = '1';

      var lt = el('div', 'nn4-card-lantern', lanternSvg('cl' + idx, 16));
      lt.style.setProperty('--d', (4.1 + (idx % 3) * 0.45).toFixed(2) + 's');
      lt.style.setProperty('--dl', (-idx * 0.75).toFixed(2) + 's');
      card.appendChild(lt);

      card.appendChild(el('div', 'nn4-card-candle', whiteCandleSvg('cc' + idx, 16 + (idx % 3) * 3)));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
