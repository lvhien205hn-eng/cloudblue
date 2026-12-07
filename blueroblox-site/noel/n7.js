(function () {
  if (document.documentElement.classList.contains('nn7')) return;
  document.documentElement.classList.add('nn7');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Luminous silver full moon with delicate lunar craters & silvery aura SVG
  function moonSvg(uid) {
    return (
      '<svg viewBox="0 0 110 110" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn7-mg-' + uid + '" cx="38%" cy="34%" r="62%">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="56%" stop-color="#f1f5f9"/>' +
      '<stop offset="88%" stop-color="#cbd5e1"/>' +
      '<stop offset="100%" stop-color="#94a3b8"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<circle cx="55" cy="55" r="50" fill="#ffffff" opacity="0.22"/>' +
      '<circle cx="55" cy="55" r="40" fill="url(#nn7-mg-' + uid + ')" stroke="#ffffff" stroke-width="1.8"/>' +
      '<circle cx="42" cy="40" r="7.5" fill="#cbd5e1" opacity="0.48"/>' +
      '<circle cx="67" cy="48" r="5.5" fill="#cbd5e1" opacity="0.42"/>' +
      '<circle cx="49" cy="68" r="9" fill="#cbd5e1" opacity="0.38"/>' +
      '<circle cx="34" cy="58" r="3.5" fill="#cbd5e1" opacity="0.45"/>' +
      '<circle cx="64" cy="32" r="3" fill="#cbd5e1" opacity="0.35"/>' +
      '</svg>'
    );
  }

  // Adorable round white Snowy Owl SVG with blinking amber eyes & cozy Christmas scarf/hat
  function owlMarkup(tx, ty, scale, scarfCol, hasHat, blinkDelay) {
    var bd = (4.2 + (blinkDelay || 0)).toFixed(2) + 's';
    var bl = (-(blinkDelay || 0) * 1.4).toFixed(2) + 's';
    return (
      '<g transform="translate(' + tx + ',' + ty + ') scale(' + scale + ')">' +
      '<!-- Tiny claws gripping branch -->' +
      '<path d="M22 57 L20 62 M25 57 L25 62 M35 57 L35 62 M38 57 L40 62" stroke="#d97706" stroke-width="2" stroke-linecap="round"/>' +
      '<!-- Plump snowy-white round body -->' +
      '<ellipse cx="30" cy="40" rx="19" ry="20" fill="#ffffff" stroke="#94a3b8" stroke-width="1.3"/>' +
      '<!-- Folded wings with soft silver feather shading -->' +
      '<path d="M12 34 C9 44 13 54 20 56 C18 48 18 40 16 33 Z" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1"/>' +
      '<path d="M48 34 C51 44 47 54 40 56 C42 48 42 40 44 33 Z" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1"/>' +
      '<!-- Snowy owl subtle belly speckles -->' +
      '<path d="M23 42 Q26 44 29 42 M32 45 Q35 47 38 45 M22 49 Q25 51 28 49 M31 51 Q34 53 37 51" fill="none" stroke="#cbd5e1" stroke-width="1.6" stroke-linecap="round"/>' +
      '<!-- Cozy festive Christmas scarf -->' +
      '<path d="M15 31 Q30 37 45 31 L44 36 Q30 42 16 36 Z" fill="' + scarfCol + '" stroke="#7f1d1d" stroke-width="0.8"/>' +
      '<path d="M36 34 L41 47 L35 48 L32 36 Z" fill="' + scarfCol + '"/>' +
      '<line x1="34" y1="43" x2="39" y2="42" stroke="#fde047" stroke-width="1.5"/>' +
      '<!-- Animated owl head -->' +
      '<g class="nn7-owl-head" style="--hd:5.4s;--hl:' + bl + '">' +
      '<!-- Soft feathery ear tufts -->' +
      '<path d="M14 16 L11 8 L20 13 Z" fill="#ffffff" stroke="#94a3b8" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<path d="M46 16 L49 8 L40 13 Z" fill="#ffffff" stroke="#94a3b8" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<!-- Round owl head & facial disc -->' +
      '<ellipse cx="30" cy="21" rx="16.5" ry="13.5" fill="#ffffff" stroke="#94a3b8" stroke-width="1.3"/>' +
      '<circle cx="23.5" cy="21" r="6.8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1"/>' +
      '<circle cx="36.5" cy="21" r="6.8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1"/>' +
      '<!-- Bright golden-amber owl eyes -->' +
      '<circle cx="23.5" cy="21" r="4.2" fill="#f59e0b" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="23.5" cy="21" r="2.2" fill="#0f172a"/>' +
      '<circle cx="24.6" cy="19.8" r="0.9" fill="#ffffff"/>' +
      '<circle cx="36.5" cy="21" r="4.2" fill="#f59e0b" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="36.5" cy="21" r="2.2" fill="#0f172a"/>' +
      '<circle cx="37.6" cy="19.8" r="0.9" fill="#ffffff"/>' +
      '<!-- Animated blinking eyelids -->' +
      '<rect class="nn7-eye-lid" style="--bd:' + bd + ';--bl:' + bl + '" x="18.5" y="16" width="10" height="10" rx="4" fill="#ffffff"/>' +
      '<rect class="nn7-eye-lid" style="--bd:' + bd + ';--bl:' + bl + '" x="31.5" y="16" width="10" height="10" rx="4" fill="#ffffff"/>' +
      '<!-- Cute golden beak -->' +
      '<polygon points="30,23 27.2,27.2 30,29.5 32.8,27.2" fill="#f59e0b" stroke="#b45309" stroke-width="0.8" stroke-linejoin="round"/>' +
      (hasHat
        ? '<path d="M18 11 C22 1 35 0 43 7 C38 8 36 11 37 13 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1"/>' +
          '<rect x="17" y="9.5" width="21" height="4.8" rx="2.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.9" transform="rotate(4 27 12)"/>' +
          '<circle cx="43.5" cy="7.5" r="3.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.9"/>'
        : '') +
      '</g>' +
      '</g>'
    );
  }

  // Standalone mini snowy owl SVG (for #cat-title and product cards)
  function miniOwlSvg(scarfCol, hasHat, dl) {
    return (
      '<svg viewBox="0 0 60 66" width="100%" height="100%" xmlns="' + NS + '">' +
      owlMarkup(0, 2, 1, scarfCol, hasHat, dl) +
      '</svg>'
    );
  }

  // Snow-covered pine branch extending from the RIGHT edge with 2 cozy snowy owls perched on it
  function rightPineBranchSvg() {
    return (
      '<svg viewBox="0 0 320 132" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Pine needles behind the wooden branch -->' +
      '<path d="M320 42 Q265 36 218 56 Q160 72 92 78 Q52 80 18 72" fill="none" stroke="#14532d" stroke-width="26" stroke-linecap="round"/>' +
      '<path d="M320 34 Q256 26 202 48 Q144 62 76 68 Q40 70 12 64" fill="none" stroke="#15803d" stroke-width="16" stroke-linecap="round"/>' +
      '<path d="M320 56 Q270 64 232 82 M230 62 Q188 86 154 92 M146 72 Q108 94 74 96" fill="none" stroke="#166534" stroke-width="12" stroke-linecap="round"/>' +
      '<!-- Woody pine bough stem -->' +
      '<path d="M320 46 Q246 44 176 66 Q112 80 28 74" fill="none" stroke="#78350f" stroke-width="8" stroke-linecap="round"/>' +
      '<path d="M236 52 Q196 74 162 84" fill="none" stroke="#78350f" stroke-width="5" stroke-linecap="round"/>' +
      '<!-- Thick fluffy snow blanket resting atop the pine branch -->' +
      '<path d="M320 36 Q268 28 220 46 Q166 64 98 68 Q56 70 24 65 Q52 76 102 74 Q168 72 222 54 Q270 38 320 46 Z" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>' +
      '<path d="M224 58 Q192 74 166 80 Q194 82 226 66 Z" fill="#f8fafc"/>' +
      '<!-- Bright red winter holly berries & pine cones on branch -->' +
      '<circle cx="72" cy="74" r="4" fill="#dc2626"/><circle cx="80" cy="77" r="3.4" fill="#ef4444"/><circle cx="75" cy="81" r="3" fill="#b91c1c"/>' +
      '<circle cx="288" cy="48" r="4" fill="#dc2626"/><circle cx="296" cy="52" r="3.4" fill="#ef4444"/>' +
      '<!-- Two cute plump Snowy Owls perched together on the snowy pine branch -->' +
      owlMarkup(118, 12, 0.98, '#dc2626', true, 0.2) +
      owlMarkup(202, 4, 0.88, '#0284c7', false, 1.3) +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): silver full moon + right snowy pine branch with 2 owls + lower pine bough with 3rd owl
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn7-win-layer');

    // Silver full moon upper-left
    layer.appendChild(el('div', 'nn7-moon', moonSvg('hero')));

    // Snow-laden pine branch stretching from right edge with 2 snowy owls
    layer.appendChild(el('div', 'nn7-branch-top', rightPineBranchSvg()));

    // Lower snowy ridge + 3rd baby snowy owl on lower-right pine bough + snowy pine sprig bottom-left
    layer.appendChild(el('div', 'nn7-branch-bot',
      '<svg viewBox="0 0 540 118" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 118 L0 94 Q135 80 270 96 Q405 110 540 90 L540 118 Z" fill="#f8fafc"/>' +
      '<path d="M0 94 Q135 80 270 96 Q405 110 540 90" fill="none" stroke="#cbd5e1" stroke-width="1.8"/>' +
      '<!-- Bottom-left snow-covered pine sprig with red holly berries -->' +
      '<path d="M0 98 Q48 82 108 92" fill="none" stroke="#14532d" stroke-width="16" stroke-linecap="round"/>' +
      '<path d="M0 92 Q48 76 106 86" fill="none" stroke="#15803d" stroke-width="9" stroke-linecap="round"/>' +
      '<path d="M0 86 Q46 72 98 84 Q48 80 0 92 Z" fill="#ffffff"/>' +
      '<circle cx="64" cy="86" r="4" fill="#dc2626"/><circle cx="72" cy="89" r="3.4" fill="#ef4444"/><circle cx="68" cy="93" r="3" fill="#b91c1c"/>' +
      '<!-- Bottom-right snow-covered pine branch with 3rd baby snowy owl -->' +
      '<path d="M540 94 Q478 82 418 96" fill="none" stroke="#14532d" stroke-width="18" stroke-linecap="round"/>' +
      '<path d="M540 88 Q478 76 420 90" fill="none" stroke="#15803d" stroke-width="10" stroke-linecap="round"/>' +
      '<path d="M540 84 Q480 72 426 88 Q482 82 540 90 Z" fill="#ffffff"/>' +
      owlMarkup(448, 30, 0.92, '#15803d', false, 2.1) +
      '</svg>'
    ));

    // Twinkling silver stars in the upper twilight sky
    [
      [28, 12, 5, 2.8, -0.3], [36, 22, 4, 3.2, -1.4], [44, 10, 6, 2.5, -0.9],
      [10, 34, 4, 3.0, -2.1], [24, 38, 3.5, 2.6, -1.6], [8, 56, 4.5, 3.4, -0.5]
    ].forEach(function (st, i) {
      var n = el('span', 'nn7-star' + (i >= 4 ? ' nn7-mob-hide' : ''));
      n.style.left = st[0] + '%';
      n.style.top = st[1] + '%';
      n.style.width = st[2] + 'px';
      n.style.height = st[2] + 'px';
      n.style.setProperty('--d', st[3] + 's');
      n.style.setProperty('--dl', st[4] + 's');
      layer.appendChild(n);
    });

    // Softly drifting winter snowflakes inside .m3h-win
    [
      [12, 6, 6.4, -0.8, 14], [26, 5, 7.2, -2.5, -12], [42, 6, 6.0, -3.9, 10],
      [64, 5, 6.8, -1.5, -14], [78, 7, 7.4, -4.4, 12], [90, 5, 6.2, -2.1, -10]
    ].forEach(function (sn, i) {
      var f = el('span', 'nn7-snow' + (i >= 4 ? ' nn7-mob-hide' : ''));
      f.style.left = sn[0] + '%';
      f.style.width = sn[1] + 'px';
      f.style.height = sn[1] + 'px';
      f.style.setProperty('--d', sn[2] + 's');
      f.style.setProperty('--dl', sn[3] + 's');
      f.style.setProperty('--dx', sn[4] + 'px');
      layer.appendChild(f);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): blinking owl badge beside #cat-title + silver moon & right pine branch with owls
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn7-title-owl', miniOwlSvg('#dc2626', true, 0.4)));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn7-shop-layer');
    shopLayer.appendChild(el('div', 'nn7-shop-moon', moonSvg('shop')));
    shopLayer.appendChild(el('div', 'nn7-shop-branch', rightPineBranchSvg()));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): idempotent snowy pine sprig + cute perched mini snowy owl
  function decorateCards() {
    var scarves = ['#dc2626', '#15803d', '#0284c7', '#b91c1c'];
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn7) return;
      card.dataset.nn7 = '1';

      card.appendChild(el('div', 'nn7-card-pine',
        '<svg viewBox="0 0 42 26" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M2 12 Q16 6 38 14" fill="none" stroke="#15803d" stroke-width="6" stroke-linecap="round"/>' +
        '<path d="M3 10 Q16 5 35 12" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>' +
        '<circle cx="14" cy="14" r="3" fill="#dc2626"/><circle cx="19" cy="16" r="2.5" fill="#ef4444"/>' +
        '</svg>'
      ));
      card.appendChild(el('div', 'nn7-card-owl', miniOwlSvg(scarves[idx % scarves.length], idx % 2 === 0, idx * 0.5)));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
