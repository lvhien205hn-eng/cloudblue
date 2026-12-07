(function () {
  if (document.documentElement.classList.contains('nn28')) return;
  document.documentElement.classList.add('nn28');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function diamondStarSvg() {
    return (
      '<svg viewBox="0 0 24 24" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M12 1 L14.4 9.6 L23 12 L14.4 14.4 L12 23 L9.6 14.4 L1 12 L9.6 9.6 Z" fill="#ffffff" stroke="#7dd3fc" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function crystalClusterSvg(uid) {
    return (
      '<svg viewBox="0 0 54 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn28-cl' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="45%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn28-cr' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe"/><stop offset="60%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#0369a1"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Left crystal prism -->' +
      '<polygon points="14,16 21,24 18,52 8,48 7,26" fill="url(#nn28-cl' + uid + ')" stroke="#ffffff" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<polygon points="14,16 14,50 8,48 7,26" fill="#ffffff" opacity="0.45"/>' +
      '<!-- Tall center diamond crystal spire -->' +
      '<polygon points="27,4 36,18 33,54 21,54 18,18" fill="url(#nn28-cl' + uid + ')" stroke="#ffffff" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="27,4 27,54 21,54 18,18" fill="#ffffff" opacity="0.48"/>' +
      '<polygon points="27,4 36,18 27,22" fill="#e0f2fe" opacity="0.7"/>' +
      '<!-- Right angled crystal prism -->' +
      '<polygon points="42,20 48,29 44,50 35,52 34,28" fill="url(#nn28-cr' + uid + ')" stroke="#ffffff" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<polygon points="42,20 41,51 35,52 34,28" fill="#ffffff" opacity="0.35"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: Grand multi-spire Ice Castle behind .m3h-logo + faceted glacial crystal columns at bottom-left & bottom-right
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn28-win-layer');

    // Symmetrical multi-spire Ice Palace rising behind .m3h-logo (spires peak cleanly above & on both flanks of logo)
    layer.appendChild(el('div', 'nn28-castle',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn28-pal" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>' +
      '<stop offset="45%" stop-color="#bae6fd" stop-opacity="0.9"/>' +
      '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0.88"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn28-shad" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc" stop-opacity="0.92"/>' +
      '<stop offset="100%" stop-color="#0369a1" stop-opacity="0.86"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn28-halo" cx="50%" cy="34%" r="48%">' +
      '<stop offset="0%" stop-color="#ffffff" stop-opacity="0.58"/>' +
      '<stop offset="60%" stop-color="#7dd3fc" stop-opacity="0.22"/>' +
      '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +

      '<!-- Magical palace aura -->' +
      '<ellipse cx="320" cy="140" rx="260" ry="150" fill="url(#nn28-halo)"/>' +

      '<!-- Far-left slender fairy spire -->' +
      '<polygon points="78,74 62,150 94,150" fill="url(#nn28-pal)"/>' +
      '<polygon points="78,74 78,150 94,150" fill="url(#nn28-shad)"/>' +
      '<rect x="64" y="150" width="28" height="190" fill="url(#nn28-pal)"/>' +
      '<rect x="78" y="150" width="14" height="190" fill="url(#nn28-shad)"/>' +
      '<path d="M74 176 A4 4 0 0 1 82 176 L82 192 L74 192 Z" fill="#0c4a6e" opacity="0.6"/>' +
      '<path d="M74 214 A4 4 0 0 1 82 214 L82 232 L74 232 Z" fill="#0c4a6e" opacity="0.6"/>' +

      '<!-- Mid-left tall palace tower -->' +
      '<polygon points="154,38 130,136 178,136" fill="url(#nn28-pal)" stroke="#ffffff" stroke-width="1"/>' +
      '<polygon points="154,38 154,136 178,136" fill="url(#nn28-shad)"/>' +
      '<rect x="132" y="136" width="44" height="214" fill="url(#nn28-pal)"/>' +
      '<rect x="154" y="136" width="22" height="214" fill="url(#nn28-shad)"/>' +
      '<path d="M148 158 A6 6 0 0 1 160 158 L160 182 L148 182 Z" fill="#0c4a6e" opacity="0.55"/>' +

      '<!-- Inner-left turret peaking above logo -->' +
      '<polygon points="234,54 216,126 252,126" fill="url(#nn28-pal)" stroke="#ffffff" stroke-width="1"/>' +
      '<polygon points="234,54 234,126 252,126" fill="url(#nn28-shad)"/>' +
      '<rect x="218" y="126" width="32" height="180" fill="url(#nn28-pal)"/>' +

      '<!-- GRAND CENTRAL ICE CATHEDRAL SPIRE (peaking prominently above .m3h-logo!) -->' +
      '<polygon points="320,10 290,118 350,118" fill="url(#nn28-pal)" stroke="#ffffff" stroke-width="1.3"/>' +
      '<polygon points="320,10 320,118 350,118" fill="url(#nn28-shad)"/>' +
      '<rect x="292" y="118" width="56" height="220" fill="url(#nn28-pal)"/>' +
      '<rect x="320" y="118" width="28" height="220" fill="url(#nn28-shad)"/>' +
      '<path d="M312 88 L320 68 L328 88 Z" fill="#ffffff" opacity="0.8"/>' +
      '<circle cx="320" cy="10" r="4.5" fill="#ffffff"/>' +

      '<!-- Inner-right turret -->' +
      '<polygon points="406,54 388,126 424,126" fill="url(#nn28-pal)" stroke="#ffffff" stroke-width="1"/>' +
      '<polygon points="406,54 406,126 424,126" fill="url(#nn28-shad)"/>' +
      '<rect x="390" y="126" width="32" height="180" fill="url(#nn28-pal)"/>' +

      '<!-- Mid-right tall palace tower -->' +
      '<polygon points="486,38 462,136 510,136" fill="url(#nn28-pal)" stroke="#ffffff" stroke-width="1"/>' +
      '<polygon points="486,38 486,136 510,136" fill="url(#nn28-shad)"/>' +
      '<rect x="464" y="136" width="44" height="214" fill="url(#nn28-pal)"/>' +
      '<rect x="486" y="136" width="22" height="214" fill="url(#nn28-shad)"/>' +
      '<path d="M480 158 A6 6 0 0 1 492 158 L492 182 L480 182 Z" fill="#0c4a6e" opacity="0.55"/>' +

      '<!-- Far-right slender fairy spire -->' +
      '<polygon points="562,74 546,150 578,150" fill="url(#nn28-pal)"/>' +
      '<polygon points="562,74 562,150 578,150" fill="url(#nn28-shad)"/>' +
      '<rect x="548" y="150" width="28" height="190" fill="url(#nn28-pal)"/>' +
      '<rect x="562" y="150" width="14" height="190" fill="url(#nn28-shad)"/>' +
      '<path d="M558 176 A4 4 0 0 1 566 176 L566 192 L558 192 Z" fill="#0c4a6e" opacity="0.6"/>' +
      '<path d="M558 214 A4 4 0 0 1 566 214 L566 232 L558 232 Z" fill="#0c4a6e" opacity="0.6"/>' +

      '<!-- Connecting palace curtain walls & arched ice bridge -->' +
      '<path d="M92 246 L548 246 L548 360 L92 360 Z" fill="url(#nn28-pal)" opacity="0.72"/>' +
      '<path d="M270 360 A50 42 0 0 1 370 360 Z" fill="#0c4a6e" opacity="0.45"/>' +
      '</svg>'
    ));

    // Faceted translucent ice columns & jagged diamond crystal clusters at bottom-left & bottom-right corners
    layer.appendChild(el('div', 'nn28-crystals',
      '<svg viewBox="0 0 640 186" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn28-c1" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="48%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn28-c2" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe"/><stop offset="55%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#0c4a6e"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Frozen glacial snow shelf -->' +
      '<path d="M0 186 L0 144 Q160 128 320 146 Q480 164 640 140 L640 186 Z" fill="#e0f2fe" opacity="0.94"/>' +
      '<path d="M0 144 Q160 128 320 146 Q480 164 640 140" fill="none" stroke="#ffffff" stroke-width="2.4"/>' +

      '<!-- Bottom-LEFT faceted ice columns & crystals -->' +
      '<polygon points="24,18 44,54 38,186 6,186 4,58" fill="url(#nn28-c1)" stroke="#ffffff" stroke-width="1.5"/>' +
      '<polygon points="24,18 24,186 6,186 4,58" fill="#ffffff" opacity="0.42"/>' +
      '<polygon points="56,64 74,94 68,186 38,186 38,94" fill="url(#nn28-c2)" stroke="#ffffff" stroke-width="1.4"/>' +
      '<polygon points="56,64 56,186 38,186 38,94" fill="#ffffff" opacity="0.32"/>' +
      '<polygon points="88,108 106,130 100,186 70,186 72,130" fill="url(#nn28-c1)" stroke="#ffffff" stroke-width="1.3"/>' +
      '<polygon points="122,134 136,152 132,186 106,186 108,152" fill="url(#nn28-c2)" stroke="#ffffff" stroke-width="1.2"/>' +

      '<!-- Bottom-RIGHT faceted ice columns & crystals -->' +
      '<polygon points="616,18 636,58 634,186 602,186 596,54" fill="url(#nn28-c1)" stroke="#ffffff" stroke-width="1.5"/>' +
      '<polygon points="616,18 616,186 602,186 596,54" fill="#ffffff" opacity="0.42"/>' +
      '<polygon points="584,64 602,94 602,186 572,186 566,94" fill="url(#nn28-c2)" stroke="#ffffff" stroke-width="1.4"/>' +
      '<polygon points="584,64 584,186 572,186 566,94" fill="#ffffff" opacity="0.32"/>' +
      '<polygon points="552,108 568,130 570,186 540,186 534,130" fill="url(#nn28-c1)" stroke="#ffffff" stroke-width="1.3"/>' +
      '<polygon points="518,134 532,152 534,186 508,186 504,152" fill="url(#nn28-c2)" stroke="#ffffff" stroke-width="1.2"/>' +
      '</svg>'
    ));

    // Diamond starlight sparkles around the castle spires
    var glints = [
      [23, 9, 20, 2.7, -0.3], [49, 2, 24, 3.0, -1.1], [75, 9, 20, 2.5, -1.8],
      [11, 22, 16, 3.2, -0.6], [88, 22, 16, 2.8, -1.4],
      [14, 72, 18, 2.9, -0.9], [84, 72, 18, 3.1, -0.2]
    ];
    glints.forEach(function (g, i) {
      var sp = el('span', 'nn28-glint' + (i === 3 || i === 4 ? ' nn28-mob-hide' : ''), diamondStarSvg());
      sp.style.left = g[0] + '%';
      sp.style.top = g[1] + '%';
      sp.style.width = g[2] + 'px';
      sp.style.height = g[2] + 'px';
      sp.style.setProperty('--d', g[3] + 's');
      sp.style.setProperty('--dl', g[4] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): hanging crystal icicles & pale palace spires + crystal turret beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn28-title-ice', crystalClusterSvg('ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn28-shop-layer');
    shopLayer.appendChild(el('div', 'nn28-shop-ice',
      '<svg viewBox="0 0 1200 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="0,0 1200,0 1200,12 1140,36 1090,10 1020,42 960,12 890,34 830,10 750,40 680,12 600,44 520,12 450,38 380,10 310,34 250,12 180,42 110,10 50,36 0,14" ' +
      'fill="#e0f2fe" stroke="#ffffff" stroke-width="1.5" opacity="0.88"/>' +
      '</svg>'
    ));
    shopLayer.appendChild(el('div', 'nn28-shop-spires',
      '<svg viewBox="0 0 1200 112" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="60,112 80,26 100,112" fill="#bae6fd"/>' +
      '<polygon points="108,112 122,48 136,112" fill="#e0f2fe"/>' +
      '<polygon points="1064,112 1078,48 1092,112" fill="#e0f2fe"/>' +
      '<polygon points="1100,112 1120,26 1140,112" fill="#bae6fd"/>' +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): faceted glacial crystal cluster at top-right + hanging prism icicles at top-left
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn28) return;
      card.dataset.nn28 = '1';
      var cr = el('div', 'nn28-card-crys', crystalClusterSvg('c' + idx));
      cr.style.setProperty('--d', (3.8 + (idx % 3) * 0.45).toFixed(2) + 's');
      cr.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(cr);

      var ic = el('div', 'nn28-card-icicle',
        '<svg viewBox="0 0 46 22" width="100%" height="100%" xmlns="' + NS + '">' +
        '<polygon points="0,0 46,0 42,10 35,2 28,20 20,4 12,16 5,2" fill="#bae6fd" stroke="#ffffff" stroke-width="1.1"/>' +
        '</svg>'
      );
      card.appendChild(ic);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
