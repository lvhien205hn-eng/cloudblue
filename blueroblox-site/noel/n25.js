(function () {
  if (document.documentElement.classList.contains('nn25')) return;
  document.documentElement.classList.add('nn25');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function ledStarSvg(kind) {
    if (kind === 'flake') {
      return (
        '<svg viewBox="0 0 32 32" width="100%" height="100%" xmlns="' + NS + '">' +
        '<g stroke="#ffffff" stroke-width="2" stroke-linecap="round">' +
        '<line x1="16" y1="2" x2="16" y2="30"/>' +
        '<line x1="4" y1="9" x2="28" y2="23"/>' +
        '<line x1="28" y1="9" x2="4" y2="23"/>' +
        '<path d="M12.5 6 L16 9.5 L19.5 6 M12.5 26 L16 22.5 L19.5 26" fill="none" stroke-width="1.5"/>' +
        '</g>' +
        '<circle cx="16" cy="16" r="3.4" fill="#bae6fd" stroke="#ffffff" stroke-width="1.2"/>' +
        '</svg>'
      );
    }
    return (
      '<svg viewBox="0 0 28 28" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M14 1 L17 11 L27 14 L17 17 L14 27 L11 17 L1 14 L11 11 Z" fill="#ffffff" stroke="#7dd3fc" stroke-width="1.2"/>' +
      '<circle cx="14" cy="14" r="3" fill="#e0f2fe"/>' +
      '</svg>'
    );
  }

  function makeLedStrand(spec) {
    var s = el('div', 'nn25-strand' + (spec.mobHide ? ' nn25-mob-hide' : ''));
    if (spec.r != null) s.style.right = spec.r + '%';
    else s.style.left = spec.x + '%';
    s.style.setProperty('--h', spec.h + 'px');
    s.style.setProperty('--tsz', (spec.tsz || 18) + 'px');
    s.style.setProperty('--pdl', (spec.pdl || 0) + 's');

    var wire = el('div', 'nn25-wire');
    var count = spec.bulbs || 5;
    for (var i = 0; i < count; i++) {
      var b = el('span', 'nn25-bulb' + (i % 2 === 1 ? ' ice' : ''));
      b.style.top = Math.round(((i + 0.5) / count) * 90) + '%';
      b.style.setProperty('--bsz', (i % 2 === 0 ? 5.5 : 4.5) + 'px');
      b.style.setProperty('--pd', (1.8 + (i % 3) * 0.45) + 's');
      b.style.setProperty('--pdl', (-(i * 0.35 + Math.abs(spec.pdl || 0))).toFixed(2) + 's');
      wire.appendChild(b);
    }
    var drop = el('span', 'nn25-drop');
    drop.style.setProperty('--cd', (spec.cd || 2.8) + 's');
    drop.style.setProperty('--cdl', (spec.cdl || -0.5) + 's');
    drop.style.setProperty('--travel', Math.max(60, spec.h - 14) + 'px');
    wire.appendChild(drop);

    s.appendChild(wire);
    if (spec.tip) {
      s.appendChild(el('span', 'nn25-tip', ledStarSvg(spec.tip)));
    }
    return s;
  }

  // 1. Far-right vertical LED waterfall strip on page margin (PC wide screens)
  var rightRail = el('div', 'nn25-right');
  rightRail.id = 'nx-n25-right';
  var railStrands = [
    { x: 10, h: 360, bulbs: 7, cd: 2.9, cdl: -0.4, pdl: -0.2, tip: 'star', tsz: 16 },
    { x: 46, h: 480, bulbs: 9, cd: 3.3, cdl: -1.3, pdl: -0.8, tip: 'flake', tsz: 20 },
    { x: 78, h: 300, bulbs: 6, cd: 2.6, cdl: -2.0, pdl: -0.5, tip: 'star', tsz: 16 }
  ];
  railStrands.forEach(function (sp) { rightRail.appendChild(makeLedStrand(sp)); });
  document.body.appendChild(rightRail);

  // 2. Hero sky window (.m3h-win): glacial twilight backdrop + lush LED waterfall curtain framing both sides & top of .m3h-logo
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn25-win-layer');
    layer.appendChild(el('div', 'nn25-bar'));

    var winStrands = [
      // Left dense waterfall cascade
      { x: 2.5, h: 330, bulbs: 7, cd: 2.8, cdl: -0.3, pdl: -0.2, tip: 'flake', tsz: 22 },
      { x: 7.5, h: 270, bulbs: 6, cd: 3.1, cdl: -1.4, pdl: -0.7, tip: 'star',  tsz: 18 },
      { x: 13,  h: 350, bulbs: 7, cd: 2.6, cdl: -2.1, pdl: -1.1, tip: 'flake', tsz: 20 },
      { x: 19,  h: 112, bulbs: 3, cd: 2.4, cdl: -0.8, pdl: -0.4, tip: 'star',  tsz: 16, mobHide: true },
      // Center short icicle LED veil cleanly ABOVE .m3h-logo
      { x: 30,  h: 72,  bulbs: 2, cd: 2.5, cdl: -1.7, pdl: -0.9, tip: 'star',  tsz: 16 },
      { x: 43,  h: 58,  bulbs: 2, cd: 2.7, cdl: -0.5, pdl: -0.3, tip: 'flake', tsz: 16, mobHide: true },
      { x: 56,  h: 64,  bulbs: 2, cd: 2.4, cdl: -1.2, pdl: -0.6, tip: 'star',  tsz: 16, mobHide: true },
      { x: 69,  h: 76,  bulbs: 2, cd: 2.6, cdl: -2.0, pdl: -1.0, tip: 'star',  tsz: 16 },
      // Right dense waterfall cascade
      { r: 19,  h: 116, bulbs: 3, cd: 2.5, cdl: -1.1, pdl: -0.5, tip: 'star',  tsz: 16, mobHide: true },
      { r: 13,  h: 345, bulbs: 7, cd: 2.9, cdl: -0.6, pdl: -0.3, tip: 'flake', tsz: 20 },
      { r: 7.5, h: 278, bulbs: 6, cd: 3.2, cdl: -1.9, pdl: -0.8, tip: 'star',  tsz: 18 },
      { r: 2.5, h: 332, bulbs: 7, cd: 2.7, cdl: -1.2, pdl: -1.3, tip: 'flake', tsz: 22 }
    ];
    winStrands.forEach(function (sp) { layer.appendChild(makeLedStrand(sp)); });

    // Glowing snow-ice base with illuminated frosted pine silhouettes at bottom corners
    layer.appendChild(el('div', 'nn25-win-bot',
      '<svg viewBox="0 0 640 74" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn25-ice" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe" stop-opacity="0.9"/><stop offset="100%" stop-color="#bae6fd" stop-opacity="0.96"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 74 L0 44 Q160 28 320 46 Q480 62 640 40 L640 74 Z" fill="url(#nn25-ice)"/>' +
      '<path d="M0 44 Q160 28 320 46 Q480 62 640 40" fill="none" stroke="#ffffff" stroke-width="2.2"/>' +
      '<!-- Mini LED-lit frosted pine cones / trees along bottom snow line -->' +
      '<g transform="translate(154,18)" opacity="0.9">' +
      '<polygon points="18,0 2,36 34,36" fill="#0369a1" stroke="#bae6fd" stroke-width="1.2"/>' +
      '<circle cx="18" cy="14" r="2.2" fill="#ffffff"/><circle cx="12" cy="26" r="2.2" fill="#7dd3fc"/><circle cx="24" cy="26" r="2.2" fill="#ffffff"/>' +
      '</g>' +
      '<g transform="translate(454,18)" opacity="0.9">' +
      '<polygon points="18,0 2,36 34,36" fill="#0369a1" stroke="#bae6fd" stroke-width="1.2"/>' +
      '<circle cx="18" cy="14" r="2.2" fill="#ffffff"/><circle cx="12" cy="26" r="2.2" fill="#ffffff"/><circle cx="24" cy="26" r="2.2" fill="#7dd3fc"/>' +
      '</g>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): glowing ice-blue LED icicle curtain below #cats + LED snowflake beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn25-title-led', ledStarSvg('flake')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn25-shop-layer');
    var curtain = el('div', 'nn25-shop-curtain');
    var shopStrands = [
      { x: 16, h: 98,  bulbs: 3, cd: 2.7, cdl: -0.4, tip: 'star',  tsz: 16 },
      { x: 32, h: 122, bulbs: 4, cd: 3.0, cdl: -1.5, tip: 'flake', tsz: 18, mobHide: true },
      { x: 50, h: 92,  bulbs: 3, cd: 2.5, cdl: -0.9, tip: 'star',  tsz: 16, mobHide: true },
      { x: 68, h: 126, bulbs: 4, cd: 2.9, cdl: -1.8, tip: 'flake', tsz: 18, mobHide: true },
      { x: 84, h: 100, bulbs: 3, cd: 2.6, cdl: -0.6, tip: 'star',  tsz: 16, mobHide: true },
      { x: 96, h: 132, bulbs: 4, cd: 3.1, cdl: -1.2, tip: 'flake', tsz: 20 }
    ];
    shopStrands.forEach(function (sp) { curtain.appendChild(makeLedStrand(sp)); });
    shopLayer.appendChild(curtain);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): cascading micro ice-LED icicle strips at top corners
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn25) return;
      card.dataset.nn25 = '1';

      var r = el('div', 'nn25-card-led');
      r.appendChild(makeLedStrand({ x: 10, h: 48, bulbs: 2, cd: 2.4, cdl: -0.3 - idx * 0.4, tip: 'flake', tsz: 16 }));
      r.appendChild(makeLedStrand({ x: 56, h: 32, bulbs: 2, cd: 2.1, cdl: -1.1 - idx * 0.3, tip: 'star',  tsz: 13 }));
      card.appendChild(r);

      var l = el('div', 'nn25-card-led nn25-card-led-l nn25-mob-hide');
      l.appendChild(makeLedStrand({ x: 24, h: 34, bulbs: 2, cd: 2.5, cdl: -0.8 - idx * 0.35, tip: 'star', tsz: 14 }));
      card.appendChild(l);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
