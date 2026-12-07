(function () {
  if (document.documentElement.classList.contains('nn5')) return;
  document.documentElement.classList.add('nn5');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Geometric faceted Origami Paper Crane SVG (crisp light/shadow paper planes)
  function craneSvg(light, mid, dark) {
    return (
      '<svg viewBox="0 0 64 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Back wing -->' +
      '<polygon points="30,24 14,4 38,16" fill="' + dark + '" stroke="#ffffff" stroke-width="0.6" stroke-linejoin="round"/>' +
      '<!-- Tail fold -->' +
      '<polygon points="36,24 60,8 46,28" fill="' + mid + '" stroke="#ffffff" stroke-width="0.6" stroke-linejoin="round"/>' +
      '<!-- Neck & folded head -->' +
      '<polygon points="22,26 10,12 16,28" fill="' + mid + '" stroke="#ffffff" stroke-width="0.6" stroke-linejoin="round"/>' +
      '<polygon points="10,12 3,16 12,17" fill="' + dark + '" stroke="#ffffff" stroke-width="0.5" stroke-linejoin="round"/>' +
      '<!-- Central folded body diamond -->' +
      '<polygon points="16,28 32,20 46,28 31,36" fill="' + light + '" stroke="' + dark + '" stroke-width="0.7" stroke-linejoin="round"/>' +
      '<polygon points="31,36 32,20 46,28" fill="' + mid + '" opacity="0.85"/>' +
      '<!-- Front outstretched wing (bright plane + shaded ridge) -->' +
      '<polygon points="28,25 46,2 44,24" fill="' + light + '" stroke="' + dark + '" stroke-width="0.7" stroke-linejoin="round"/>' +
      '<polygon points="28,25 46,2 37,24" fill="#ffffff" opacity="0.55"/>' +
      '</svg>'
    );
  }

  // Faceted 3D Origami 4/8-point Star SVG (bright & shadow folded facets)
  function origamiStarSvg(light, dark) {
    return (
      '<svg viewBox="0 0 44 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- 4 diagonal secondary folded tips -->' +
      '<polygon points="22,22 10,10 18,16" fill="' + dark + '"/>' +
      '<polygon points="22,22 34,10 26,16" fill="' + light + '"/>' +
      '<polygon points="22,22 34,34 26,28" fill="' + dark + '"/>' +
      '<polygon points="22,22 10,34 18,28" fill="' + light + '"/>' +
      '<!-- Main 4-point folded facets (light left / dark right) -->' +
      '<polygon points="22,2 22,22 16,16" fill="' + light + '"/>' +
      '<polygon points="22,2 28,16 22,22" fill="' + dark + '"/>' +
      '<polygon points="42,22 22,22 28,16" fill="' + light + '"/>' +
      '<polygon points="42,22 28,28 22,22" fill="' + dark + '"/>' +
      '<polygon points="22,42 22,22 28,28" fill="' + light + '"/>' +
      '<polygon points="22,42 16,28 22,22" fill="' + dark + '"/>' +
      '<polygon points="2,22 22,22 16,28" fill="' + light + '"/>' +
      '<polygon points="2,22 16,16 22,22" fill="' + dark + '"/>' +
      '<polygon points="22,2 28,16 42,22 28,28 22,42 16,28 2,22 16,16" fill="none" stroke="#ffffff" stroke-width="0.9" stroke-linejoin="round"/>' +
      '</svg>'
    );
  }

  // Compact folded origami Christmas tree SVG for cards
  function miniOrigamiTreeSvg(light, dark, starCol) {
    return (
      '<svg viewBox="0 0 38 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="19,9 9,22 19,20" fill="' + light + '"/>' +
      '<polygon points="19,9 29,22 19,20" fill="' + dark + '"/>' +
      '<polygon points="19,17 6,31 19,29" fill="' + light + '"/>' +
      '<polygon points="19,17 32,31 19,29" fill="' + dark + '"/>' +
      '<polygon points="19,26 4,40 19,38" fill="' + light + '"/>' +
      '<polygon points="19,26 34,40 19,38" fill="' + dark + '"/>' +
      '<polygon points="19,2 21,6.5 25.5,7 22,10 23,14 19,11.8 15,14 16,10 12.5,7 17,6.5" fill="' + starCol + '" stroke="#ffffff" stroke-width="0.6"/>' +
      '</svg>'
    );
  }

  function makeHang(spec) {
    var wrap = el('div', 'nn5-hang' + (spec.mobHide ? ' nn5-mob-hide' : ''));
    wrap.style.left = spec.x + '%';
    wrap.style.setProperty('--len', spec.len + 'px');
    wrap.style.setProperty('--w', spec.w + 'px');
    wrap.style.setProperty('--h', spec.h + 'px');
    wrap.style.setProperty('--d', spec.d + 's');
    wrap.style.setProperty('--dl', spec.dl + 's');
    wrap.style.setProperty('--bd', (spec.d * 0.78).toFixed(2) + 's');
    wrap.appendChild(el('span', 'nn5-string'));
    wrap.appendChild(el('span', 'nn5-piece', spec.svg));
    return wrap;
  }

  // 1. Top header origami paper mobile (PC sky zone only)
  var topBar = el('div', 'nn5-top');
  topBar.id = 'nx-n5-top';
  [
    { x: 4,  len: 20, w: 34, h: 26, d: 4.6, dl: -0.4, svg: craneSvg('#ffffff', '#e2e8f0', '#94a3b8') },
    { x: 12, len: 28, w: 24, h: 24, d: 5.0, dl: -1.6, svg: origamiStarSvg('#f87171', '#b91c1c') },
    { x: 20, len: 16, w: 36, h: 28, d: 4.3, dl: -2.4, svg: craneSvg('#5eead4', '#14b8a6', '#0f766e') },
    { x: 29, len: 26, w: 24, h: 24, d: 4.9, dl: -0.9, svg: origamiStarSvg('#ffffff', '#94a3b8') },
    { x: 38, len: 18, w: 34, h: 26, d: 4.5, dl: -2.1, svg: craneSvg('#fca5a5', '#ef4444', '#991b1b') },
    { x: 47, len: 28, w: 22, h: 22, d: 5.2, dl: -1.3, svg: origamiStarSvg('#5eead4', '#0f766e') },
    { x: 96, len: 24, w: 24, h: 24, d: 4.7, dl: -0.7, svg: origamiStarSvg('#f87171', '#b91c1c') }
  ].forEach(function (s) {
    topBar.appendChild(makeHang(s));
  });
  document.body.appendChild(topBar);

  // 2. Hero sky window (.m3h-win): folded bunting, hanging cranes & origami stars + 3D folded Christmas pine forest
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn5-win-layer');

    // Geometric folded triangular paper bunting along top edge of .m3h-win
    layer.appendChild(el('div', 'nn5-win-bunting',
      '<svg viewBox="0 0 540 30" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<line x1="0" y1="2" x2="540" y2="2" stroke="#0f766e" stroke-width="1.6"/>' +
      '<!-- Alternating folded red, white & jade paper pennants -->' +
      '<polygon points="10,2 34,2 22,24" fill="#ef4444"/><polygon points="22,2 34,2 22,24" fill="#b91c1c"/>' +
      '<polygon points="44,2 68,2 56,22" fill="#ffffff"/><polygon points="56,2 68,2 56,22" fill="#cbd5e1"/>' +
      '<polygon points="78,2 102,2 90,25" fill="#14b8a6"/><polygon points="90,2 102,2 90,25" fill="#0f766e"/>' +
      '<polygon points="112,2 136,2 124,22" fill="#ef4444"/><polygon points="124,2 136,2 124,22" fill="#b91c1c"/>' +
      '<polygon points="146,2 170,2 158,24" fill="#ffffff"/><polygon points="158,2 170,2 158,24" fill="#cbd5e1"/>' +
      '<polygon points="180,2 204,2 192,20" fill="#14b8a6"/><polygon points="192,2 204,2 192,20" fill="#0f766e"/>' +
      '<polygon points="336,2 360,2 348,20" fill="#14b8a6"/><polygon points="348,2 360,2 348,20" fill="#0f766e"/>' +
      '<polygon points="370,2 394,2 382,24" fill="#ffffff"/><polygon points="382,2 394,2 382,24" fill="#cbd5e1"/>' +
      '<polygon points="404,2 428,2 416,22" fill="#ef4444"/><polygon points="416,2 428,2 416,22" fill="#b91c1c"/>' +
      '<polygon points="438,2 462,2 450,25" fill="#14b8a6"/><polygon points="450,2 462,2 450,25" fill="#0f766e"/>' +
      '<polygon points="472,2 496,2 484,22" fill="#ffffff"/><polygon points="484,2 496,2 484,22" fill="#cbd5e1"/>' +
      '<polygon points="506,2 530,2 518,24" fill="#ef4444"/><polygon points="518,2 530,2 518,24" fill="#b91c1c"/>' +
      '</svg>'
    ));

    // Hanging folded paper cranes & 3D origami stars inside .m3h-win (framing untouched .m3h-logo)
    [
      { x: 4,  len: 108, w: 52, h: 40, d: 4.8, dl: -0.5, svg: craneSvg('#ffffff', '#e2e8f0', '#94a3b8') },
      { x: 14, len: 56,  w: 28, h: 28, d: 4.3, dl: -1.9, svg: origamiStarSvg('#f87171', '#b91c1c') },
      { x: 28, len: 36,  w: 32, h: 32, d: 5.1, dl: -2.6, svg: origamiStarSvg('#5eead4', '#0f766e'), mobHide: true },
      { x: 47, len: 28,  w: 26, h: 26, d: 4.5, dl: -1.1, svg: origamiStarSvg('#f87171', '#b91c1c') },
      { x: 66, len: 38,  w: 30, h: 30, d: 4.9, dl: -2.2, svg: origamiStarSvg('#ffffff', '#94a3b8'), mobHide: true },
      { x: 78, len: 58,  w: 28, h: 28, d: 4.4, dl: -0.8, svg: origamiStarSvg('#5eead4', '#0f766e') },
      { x: 86, len: 104, w: 54, h: 42, d: 5.0, dl: -1.5, svg: craneSvg('#fca5a5', '#ef4444', '#991b1b') }
    ].forEach(function (s) {
      layer.appendChild(makeHang(s));
    });

    // Bottom 3D folded origami Christmas trees & faceted paper snow hills
    layer.appendChild(el('div', 'nn5-win-forest',
      '<svg viewBox="0 0 540 124" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Low-poly faceted white paper snow hills -->' +
      '<polygon points="0,124 0,94 96,80 184,96 270,88 358,98 448,78 540,94 540,124" fill="#ffffff"/>' +
      '<polygon points="0,94 96,80 142,124 0,124" fill="#f1f5f9"/>' +
      '<polygon points="96,80 184,96 142,124" fill="#e2e8f0"/>' +
      '<polygon points="270,88 358,98 312,124" fill="#f1f5f9"/>' +
      '<polygon points="448,78 540,94 540,124 398,124" fill="#e2e8f0"/>' +

      '<!-- Left tall 3D Origami Jade Christmas Tree (bright left / shaded right facets) -->' +
      '<g transform="translate(16,10)">' +
      '<polygon points="38,14 14,48 38,42" fill="#5eead4"/><polygon points="38,14 62,48 38,42" fill="#0f766e"/>' +
      '<polygon points="38,34 8,74 38,66" fill="#2dd4bf"/><polygon points="38,34 68,74 38,66" fill="#115e59"/>' +
      '<polygon points="38,58 2,102 38,94" fill="#14b8a6"/><polygon points="38,58 74,102 38,94" fill="#134e4a"/>' +
      '<!-- Folded paper crease highlights -->' +
      '<polyline points="38,14 38,94" stroke="#ffffff" stroke-width="1.2" opacity="0.7"/>' +
      '<!-- Crimson folded origami star topper -->' +
      '<polygon points="38,0 41,9 50,10 43,15 45,24 38,19 31,24 33,15 26,10 35,9" fill="#ef4444" stroke="#ffffff" stroke-width="0.9"/>' +
      '<polygon points="38,0 38,19 45,24 43,15 50,10 41,9" fill="#b91c1c" opacity="0.5"/>' +
      '</g>' +

      '<!-- Left secondary folded Red Origami Tree -->' +
      '<g transform="translate(94,48)">' +
      '<polygon points="24,8 6,36 24,32" fill="#fca5a5"/><polygon points="24,8 42,36 24,32" fill="#b91c1c"/>' +
      '<polygon points="24,24 2,58 24,52" fill="#ef4444"/><polygon points="24,24 46,58 24,52" fill="#991b1b"/>' +
      '<polygon points="24,0 26.5,6 32.5,6.5 28,10.5 29.2,16 24,12.8 18.8,16 20,10.5 15.5,6.5 21.5,6" fill="#ffffff" stroke="#94a3b8" stroke-width="0.7"/>' +
      '</g>' +

      '<!-- Folded isometric paper gift cube left -->' +
      '<g transform="translate(148,88)">' +
      '<polygon points="12,0 24,6 12,12 0,6" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.8"/>' +
      '<polygon points="0,6 12,12 12,24 0,18" fill="#ef4444"/>' +
      '<polygon points="12,12 24,6 24,18 12,24" fill="#b91c1c"/>' +
      '<line x1="6" y1="3" x2="18" y2="9" stroke="#14b8a6" stroke-width="2.2"/>' +
      '</g>' +

      '<!-- Right tall 3D Origami Jade Christmas Tree -->' +
      '<g transform="translate(446,10)">' +
      '<polygon points="38,14 14,48 38,42" fill="#5eead4"/><polygon points="38,14 62,48 38,42" fill="#0f766e"/>' +
      '<polygon points="38,34 8,74 38,66" fill="#2dd4bf"/><polygon points="38,34 68,74 38,66" fill="#115e59"/>' +
      '<polygon points="38,58 2,102 38,94" fill="#14b8a6"/><polygon points="38,58 74,102 38,94" fill="#134e4a"/>' +
      '<polyline points="38,14 38,94" stroke="#ffffff" stroke-width="1.2" opacity="0.7"/>' +
      '<polygon points="38,0 41,9 50,10 43,15 45,24 38,19 31,24 33,15 26,10 35,9" fill="#ef4444" stroke="#ffffff" stroke-width="0.9"/>' +
      '<polygon points="38,0 38,19 45,24 43,15 50,10 41,9" fill="#b91c1c" opacity="0.5"/>' +
      '</g>' +

      '<!-- Right secondary folded White Origami Tree -->' +
      '<g transform="translate(396,48)">' +
      '<polygon points="24,8 6,36 24,32" fill="#ffffff"/><polygon points="24,8 42,36 24,32" fill="#cbd5e1"/>' +
      '<polygon points="24,24 2,58 24,52" fill="#f8fafc"/><polygon points="24,24 46,58 24,52" fill="#94a3b8"/>' +
      '<polygon points="24,0 26.5,6 32.5,6.5 28,10.5 29.2,16 24,12.8 18.8,16 20,10.5 15.5,6.5 21.5,6" fill="#14b8a6" stroke="#ffffff" stroke-width="0.7"/>' +
      '</g>' +

      '<!-- Folded isometric paper gift cube right -->' +
      '<g transform="translate(366,88)">' +
      '<polygon points="12,0 24,6 12,12 0,6" fill="#ccfbf1" stroke="#0f766e" stroke-width="0.8"/>' +
      '<polygon points="0,6 12,12 12,24 0,18" fill="#14b8a6"/>' +
      '<polygon points="12,12 24,6 24,18 12,24" fill="#0f766e"/>' +
      '<line x1="6" y1="3" x2="18" y2="9" stroke="#ef4444" stroke-width="2.2"/>' +
      '</g>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): folded paper crane beside #cat-title + hanging origami mobiles in shop sky
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn5-title-crane', craneSvg('#fca5a5', '#ef4444', '#991b1b')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn5-shop-layer');
    var shopMob = el('div', 'nn5-shop-mobile');
    [
      { x: 2.5, len: 52, w: 46, h: 36, d: 4.8, dl: -0.6, svg: craneSvg('#ffffff', '#e2e8f0', '#94a3b8') },
      { x: 18,  len: 32, w: 26, h: 26, d: 5.2, dl: -1.8, svg: origamiStarSvg('#f87171', '#b91c1c'), mobHide: true },
      { x: 37,  len: 44, w: 44, h: 34, d: 4.5, dl: -2.4, svg: craneSvg('#5eead4', '#14b8a6', '#0f766e'), mobHide: true },
      { x: 60,  len: 36, w: 28, h: 28, d: 5.0, dl: -1.1, svg: origamiStarSvg('#5eead4', '#0f766e'), mobHide: true },
      { x: 79,  len: 48, w: 46, h: 36, d: 4.6, dl: -2.7, svg: craneSvg('#fca5a5', '#ef4444', '#991b1b'), mobHide: true },
      { x: 95.5,len: 54, w: 28, h: 28, d: 4.9, dl: -0.9, svg: origamiStarSvg('#f87171', '#b91c1c') }
    ].forEach(function (s) {
      shopMob.appendChild(makeHang(s));
    });
    shopLayer.appendChild(shopMob);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent paper dog-ear fold + dangling mini origami tree/star
  function decorateCards() {
    var palette = [
      ['#5eead4', '#0f766e', '#ef4444'],
      ['#fca5a5', '#b91c1c', '#ffffff'],
      ['#2dd4bf', '#115e59', '#f59e0b'],
      ['#ffffff', '#94a3b8', '#ef4444']
    ];
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn5) return;
      card.dataset.nn5 = '1';

      // Crisp folded origami paper dog-ear corner at top-left
      card.appendChild(el('span', 'nn5-card-fold',
        '<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="' + NS + '">' +
        '<polygon points="0,0 32,0 0,32" fill="' + (idx % 2 === 0 ? '#14b8a6' : '#ef4444') + '" opacity="0.88"/>' +
        '<polygon points="0,32 14,14 32,0" fill="#ffffff" opacity="0.82"/>' +
        '</svg>'
      ));

      var p = palette[idx % palette.length];
      var drop = el('div', 'nn5-card-drop');
      drop.style.setProperty('--clen', (14 + (idx % 3) * 6) + 'px');
      drop.style.setProperty('--d', (4.2 + (idx % 3) * 0.4).toFixed(2) + 's');
      drop.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      drop.appendChild(el('span', 'nn5-string'));
      drop.appendChild(el('span', 'nn5-piece', idx % 2 === 0 ? miniOrigamiTreeSvg(p[0], p[1], p[2]) : origamiStarSvg(p[0], p[1])));
      card.appendChild(drop);
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
