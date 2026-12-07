(function () {
  if (document.documentElement.classList.contains('nn2')) return;
  document.documentElement.classList.add('nn2');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Intricate frosted-glass fern & ice-crystal corner SVG
  function cornerFrostSvg(uid) {
    return (
      '<svg viewBox="0 0 220 220" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn2-fg-' + uid + '" cx="0%" cy="0%" r="92%">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.92"/>' +
      '<stop offset="44%" stop-color="#e0f2fe" stop-opacity="0.62"/>' +
      '<stop offset="78%" stop-color="#7dd3fc" stop-opacity="0.22"/>' +
      '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Soft frozen glass corner veil -->' +
      '<path d="M0 0 L205 0 Q140 28 96 72 Q46 122 0 205 Z" fill="url(#nn2-fg-' + uid + ')"/>' +
      '<!-- Sweeping main frost fern stems -->' +
      '<g fill="none" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M4 4 Q48 22 92 14 Q138 6 186 22" stroke="#ffffff" stroke-width="2.4" opacity="0.95"/>' +
      '<path d="M4 4 Q22 50 14 96 Q6 140 22 186" stroke="#ffffff" stroke-width="2.4" opacity="0.95"/>' +
      '<path d="M6 6 Q58 52 108 82 Q132 96 154 126" stroke="#e0f2fe" stroke-width="2.2" opacity="0.9"/>' +
      '<path d="M8 8 Q68 28 134 52" stroke="#7dd3fc" stroke-width="1.8" opacity="0.88"/>' +
      '<path d="M8 8 Q30 70 54 134" stroke="#7dd3fc" stroke-width="1.8" opacity="0.88"/>' +
      '<!-- Feathery crystalline side fronds along top branch -->' +
      '<path d="M36 16 L54 4 M36 16 L46 32 M72 16 L90 4 M72 16 L84 32 M116 14 L134 4 M116 14 L128 28 M152 16 L168 8 M152 16 L162 28" stroke="#ffffff" stroke-width="1.6" opacity="0.9"/>' +
      '<path d="M52 24 L68 18 M88 28 L108 24 M112 42 L130 34 M112 42 L120 58" stroke="#38bdf8" stroke-width="1.3" opacity="0.72"/>' +
      '<!-- Feathery crystalline side fronds along left branch -->' +
      '<path d="M16 36 L4 54 M16 36 L32 46 M16 72 L4 90 M16 72 L32 84 M14 116 L4 134 M14 116 L28 128 M16 152 L8 168 M16 152 L28 162" stroke="#ffffff" stroke-width="1.6" opacity="0.9"/>' +
      '<path d="M24 52 L18 68 M28 88 L24 108 M42 112 L34 130 M42 112 L58 120" stroke="#38bdf8" stroke-width="1.3" opacity="0.72"/>' +
      '<!-- Diagonal ice fern feathers -->' +
      '<path d="M44 40 L64 32 M44 40 L36 62 M74 62 L96 54 M74 62 L64 84 M106 82 L126 74 M106 82 L96 102" stroke="#ffffff" stroke-width="1.7" opacity="0.92"/>' +
      '</g>' +
      '<!-- Sculpted crystalline snowflakes embedded in the frost -->' +
      '<g transform="translate(56,56)" stroke="#0284c7" stroke-width="1.3" stroke-linecap="round" opacity="0.72">' +
      '<path d="M0 -15 L0 15 M-13 -7.5 L13 7.5 M-13 7.5 L13 -7.5"/>' +
      '<path d="M-4 -10 L0 -6 L4 -10 M-4 10 L0 6 L4 10 M-10 -2 L-6 -4 L-8 -8 M10 2 L6 4 L8 8 M-10 2 L-6 4 L-8 8 M10 -2 L6 -4 L8 -8" fill="none"/>' +
      '</g>' +
      '<g transform="translate(56,56)" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round">' +
      '<path d="M0 -14 L0 14 M-12 -7 L12 7 M-12 7 L12 -7"/>' +
      '<circle cx="0" cy="0" r="2.6" fill="#ffffff"/>' +
      '</g>' +
      '<g transform="translate(116,32)" stroke="#ffffff" stroke-width="1.2" stroke-linecap="round">' +
      '<path d="M0 -9 L0 9 M-8 -4.5 L8 4.5 M-8 4.5 L8 -4.5"/>' +
      '<circle cx="0" cy="0" r="1.8" fill="#e0f2fe"/>' +
      '</g>' +
      '<g transform="translate(32,116)" stroke="#ffffff" stroke-width="1.2" stroke-linecap="round">' +
      '<path d="M0 -9 L0 9 M-8 -4.5 L8 4.5 M-8 4.5 L8 -4.5"/>' +
      '<circle cx="0" cy="0" r="1.8" fill="#e0f2fe"/>' +
      '</g>' +
      '<!-- Sparkling ice dew dots -->' +
      '<circle cx="94" cy="64" r="2.5" fill="#ffffff"/>' +
      '<circle cx="144" cy="42" r="2" fill="#e0f2fe"/>' +
      '<circle cx="44" cy="144" r="2" fill="#e0f2fe"/>' +
      '<circle cx="132" cy="108" r="2.2" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  // Crisp 6-pointed geometric ice-crystal snowflake SVG
  function snowflakeSvg(strokeCol) {
    var col = strokeCol || '#ffffff';
    return (
      '<svg viewBox="0 0 40 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g stroke="' + col + '" stroke-width="1.9" stroke-linecap="round" fill="none">' +
      '<path d="M20 3 L20 37 M5.3 11.5 L34.7 28.5 M34.7 11.5 L5.3 28.5"/>' +
      '<path d="M16 7 L20 11 L24 7 M16 33 L20 29 L24 33"/>' +
      '<path d="M8 17 L12 15.5 L11 11 M32 23 L28 24.5 L29 29"/>' +
      '<path d="M29 11 L28 15.5 L32 17 M11 29 L12 24.5 L8 23"/>' +
      '</g>' +
      '<polygon points="20,14 25.2,17 25.2,23 20,26 14.8,23 14.8,17" fill="#e0f2fe" stroke="' + col + '" stroke-width="1.3" opacity="0.9"/>' +
      '<circle cx="20" cy="20" r="2" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  // Compact frost corner trim for product cards
  function cardFrostSvg() {
    return (
      '<svg viewBox="0 0 68 68" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L62 0 Q34 10 20 24 Q8 38 0 62 Z" fill="#e0f2fe" opacity="0.58"/>' +
      '<g fill="none" stroke-linecap="round">' +
      '<path d="M2 2 Q22 10 52 6" stroke="#38bdf8" stroke-width="1.6"/>' +
      '<path d="M2 2 Q10 24 6 52" stroke="#38bdf8" stroke-width="1.6"/>' +
      '<path d="M4 4 Q22 20 36 34" stroke="#ffffff" stroke-width="1.8"/>' +
      '<path d="M20 9 L28 3 M20 9 L26 16 M36 8 L44 3 M9 20 L3 28 M9 20 L16 26 M8 36 L3 44" stroke="#ffffff" stroke-width="1.3"/>' +
      '</g>' +
      '<g transform="translate(20,20)" stroke="#0284c7" stroke-width="1.2" stroke-linecap="round">' +
      '<path d="M0 -6 L0 6 M-5 -3 L5 3 M-5 3 L5 -3"/>' +
      '</g>' +
      '<circle cx="20" cy="20" r="1.6" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  // 1. Fixed 4-corner viewport frost overlay (id="nx-n2-frost")
  var frost = el('div', 'nn2-screen-frost');
  frost.id = 'nx-n2-frost';
  [
    { cls: 'nn2-scorn nn2-scorn-tl', d: '6.4s', dl: '-0.5s' },
    { cls: 'nn2-scorn nn2-scorn-tr', d: '7.1s', dl: '-2.1s' },
    { cls: 'nn2-scorn nn2-scorn-bl', d: '6.8s', dl: '-1.4s' },
    { cls: 'nn2-scorn nn2-scorn-br', d: '7.4s', dl: '-3.0s' }
  ].forEach(function (c, i) {
    var node = el('div', c.cls, cornerFrostSvg('s' + i));
    node.style.setProperty('--d', c.d);
    node.style.setProperty('--dl', c.dl);
    frost.appendChild(node);
  });

  // Soft frost breath mists near the viewport corners
  [
    { l: '-40px', t: '-40px', sz: 190, d: '6.8s', dl: '-0.8s', mobHide: true },
    { r: '-30px', b: '-30px', sz: 180, d: '7.5s', dl: '-2.4s' },
    { l: '-40px', b: '-35px', sz: 200, d: '6.2s', dl: '-1.6s' }
  ].forEach(function (m) {
    var n = el('span', 'nn2-mist' + (m.mobHide ? ' nn2-mob-hide' : ''));
    if (m.l) n.style.left = m.l;
    if (m.r) n.style.right = m.r;
    if (m.t) n.style.top = m.t;
    if (m.b) n.style.bottom = m.b;
    n.style.width = m.sz + 'px';
    n.style.height = m.sz + 'px';
    n.style.setProperty('--d', m.d);
    n.style.setProperty('--dl', m.dl);
    frost.appendChild(n);
  });
  document.body.appendChild(frost);

  // 2. Hero sky window (.m3h-win): frosted glass border, 4 corner ice ferns, icicle fringe & crystal snowflakes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn2-win-layer');
    layer.appendChild(el('div', 'nn2-win-breath'));

    // Translucent crystal icicle fringe along top glass edge of .m3h-win
    layer.appendChild(el('div', 'nn2-win-icicles',
      '<svg viewBox="0 0 540 58" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn2-ice" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>' +
      '<stop offset="52%" stop-color="#bae6fd" stop-opacity="0.86"/>' +
      '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0.58"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 0 L540 0 L540 16 L526 42 L514 14 L500 32 L488 12 L470 50 L456 14 L438 30 L424 12 L406 44 L392 14 L374 28 L360 12 L342 38 L328 12 L310 24 L296 10 L276 34 L262 12 L242 26 L228 10 L208 40 L194 12 L176 28 L162 12 L144 46 L130 14 L112 30 L98 12 L80 52 L66 14 L48 34 L34 12 L18 44 L6 14 L0 26 Z" ' +
      'fill="url(#nn2-ice)" stroke="#ffffff" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<path d="M80 12 L80 46 M144 12 L144 42 M208 10 L208 36 M342 10 L342 34 M406 10 L406 40 M470 12 L470 46" stroke="#ffffff" stroke-width="1.4" opacity="0.85"/>' +
      '</svg>'
    ));

    // 4 frosted fern corners growing inward inside .m3h-win
    [
      { cls: 'nn2-wcorn nn2-wcorn-tl', d: '5.6s', dl: '-0.4s' },
      { cls: 'nn2-wcorn nn2-wcorn-tr', d: '6.2s', dl: '-1.9s' },
      { cls: 'nn2-wcorn nn2-wcorn-bl', d: '5.9s', dl: '-2.7s' },
      { cls: 'nn2-wcorn nn2-wcorn-br', d: '6.5s', dl: '-1.1s' }
    ].forEach(function (c, i) {
      var n = el('div', c.cls, cornerFrostSvg('w' + i));
      n.style.setProperty('--d', c.d);
      n.style.setProperty('--dl', c.dl);
      layer.appendChild(n);
    });

    // Frosted snowdrift & crystal ice-blue Christmas pine trees at bottom flanks of .m3h-win
    layer.appendChild(el('div', 'nn2-win-ridge',
      '<svg viewBox="0 0 540 108" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn2-drift" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>' +
      '<stop offset="100%" stop-color="#bae6fd" stop-opacity="0.92"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn2-icepine" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe"/>' +
      '<stop offset="48%" stop-color="#38bdf8"/>' +
      '<stop offset="100%" stop-color="#0369a1"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M0 108 L0 78 Q128 58 270 82 Q412 104 540 74 L540 108 Z" fill="url(#nn2-drift)"/>' +
      '<path d="M0 78 Q128 58 270 82 Q412 104 540 74" fill="none" stroke="#ffffff" stroke-width="2.4"/>' +
      '<!-- Frosted crystal pine tree left -->' +
      '<g transform="translate(22,12)">' +
      '<polygon points="34,6 10,48 58,48" fill="url(#nn2-icepine)" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<polygon points="34,26 4,76 64,76" fill="url(#nn2-icepine)" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M18 34 Q34 42 50 34 M12 58 Q34 68 56 58" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="34" cy="4" r="3.4" fill="#ffffff" stroke="#0284c7" stroke-width="1"/>' +
      '<circle cx="24" cy="46" r="2.6" fill="#ffffff"/><circle cx="44" cy="50" r="2.6" fill="#e0f2fe"/><circle cx="34" cy="64" r="2.8" fill="#ffffff"/>' +
      '</g>' +
      '<g transform="translate(88,42)">' +
      '<polygon points="20,4 4,42 36,42" fill="#0ea5e9" stroke="#ffffff" stroke-width="1.4" stroke-linejoin="round" opacity="0.88"/>' +
      '<path d="M10 28 Q20 34 30 28" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- Frosted crystal pine tree right -->' +
      '<g transform="translate(448,10)">' +
      '<polygon points="34,6 10,48 58,48" fill="url(#nn2-icepine)" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<polygon points="34,26 4,78 64,78" fill="url(#nn2-icepine)" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M18 34 Q34 42 50 34 M12 58 Q34 68 56 58" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="34" cy="4" r="3.4" fill="#ffffff" stroke="#0284c7" stroke-width="1"/>' +
      '<circle cx="24" cy="48" r="2.6" fill="#e0f2fe"/><circle cx="44" cy="46" r="2.6" fill="#ffffff"/><circle cx="34" cy="66" r="2.8" fill="#ffffff"/>' +
      '</g>' +
      '<g transform="translate(410,44)">' +
      '<polygon points="20,4 4,42 36,42" fill="#0ea5e9" stroke="#ffffff" stroke-width="1.4" stroke-linejoin="round" opacity="0.88"/>' +
      '<path d="M10 28 Q20 34 30 28" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    ));

    // Drifting icy snowflakes inside .m3h-win
    var flakes = [
      [10, 18, 6.8, -1.2, 16, 8], [22, 14, 7.6, -3.5, -14, 11], [34, 16, 6.4, -2.0, 12, 9],
      [66, 15, 7.2, -0.8, -16, 10], [78, 20, 6.9, -4.1, 14, 8], [90, 16, 7.5, -2.6, -12, 12],
      [15, 12, 5.8, -4.8, 10, 7], [85, 13, 6.1, -1.7, -10, 9]
    ];
    flakes.forEach(function (f, i) {
      var sp = el('span', 'nn2-flake' + (i >= 5 ? ' nn2-mob-hide' : ''), snowflakeSvg(i % 2 === 0 ? '#ffffff' : '#bae6fd'));
      sp.style.left = f[0] + '%';
      sp.style.width = f[1] + 'px';
      sp.style.height = f[1] + 'px';
      sp.style.setProperty('--d', f[2] + 's');
      sp.style.setProperty('--dl', f[3] + 's');
      sp.style.setProperty('--dx', f[4] + 'px');
      sp.style.setProperty('--sd', f[5] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): frosted snowflakes & icy crystal crest beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn2-title-crystal', snowflakeSvg('#0284c7')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn2-shop-layer');
    var shopFlakes = [
      { l: '3%',  t: '112px', sz: 34, d: '5.4s', dl: '-0.6s', col: '#0284c7' },
      { l: '21%', t: '126px', sz: 24, d: '6.0s', dl: '-1.8s', col: '#38bdf8', mobHide: true },
      { l: '44%', t: '110px', sz: 28, d: '5.1s', dl: '-2.7s', col: '#0284c7', mobHide: true },
      { r: '22%', t: '122px', sz: 26, d: '5.8s', dl: '-1.1s', col: '#38bdf8', mobHide: true },
      { r: '3%',  t: '114px', sz: 36, d: '5.6s', dl: '-2.2s', col: '#0284c7' },
      { l: '1%',  t: '54%',   sz: 30, d: '6.2s', dl: '-0.9s', col: '#38bdf8', mobHide: true },
      { r: '1%',  t: '58%',   sz: 32, d: '5.5s', dl: '-2.5s', col: '#38bdf8', mobHide: true }
    ];
    shopFlakes.forEach(function (sf) {
      var node = el('span', 'nn2-shop-flake' + (sf.mobHide ? ' nn2-mob-hide' : ''), snowflakeSvg(sf.col));
      if (sf.l) node.style.left = sf.l;
      if (sf.r) node.style.right = sf.r;
      node.style.top = sf.t;
      node.style.width = sf.sz + 'px';
      node.style.height = sf.sz + 'px';
      node.style.setProperty('--d', sf.d);
      node.style.setProperty('--dl', sf.dl);
      shopLayer.appendChild(node);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent frosted glass corner filigree
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.nn2) return;
      card.dataset.nn2 = '1';
      card.appendChild(el('span', 'nn2-card-frost nn2-card-frost-l', cardFrostSvg()));
      card.appendChild(el('span', 'nn2-card-frost nn2-card-frost-r', cardFrostSvg()));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
