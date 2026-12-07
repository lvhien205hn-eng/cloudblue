(function () {
  if (document.documentElement.classList.contains('nn26')) return;
  document.documentElement.classList.add('nn26');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function holoFlakeSvg(uid) {
    return (
      '<svg viewBox="0 0 54 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn26-hf' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#22d3ee"/>' +
      '<stop offset="35%" stop-color="#e0f2fe"/>' +
      '<stop offset="65%" stop-color="#c084fc"/>' +
      '<stop offset="100%" stop-color="#f472b6"/>' +
      '</linearGradient></defs>' +
      '<polygon points="27,3 33,19 49,15 37,27 49,39 33,35 27,51 21,35 5,39 17,27 5,15 21,19" ' +
      'fill="url(#nn26-hf' + uid + ')" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<polygon points="27,13 31,23 41,27 31,31 27,41 23,31 13,27 23,23" fill="#ffffff" opacity="0.72"/>' +
      '<circle cx="27" cy="27" r="4" fill="#a855f7" stroke="#ffffff" stroke-width="1.3"/>' +
      '</svg>'
    );
  }

  function holoStarSvg(uid) {
    return (
      '<svg viewBox="0 0 48 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn26-hs' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f472b6"/>' +
      '<stop offset="48%" stop-color="#ffffff"/>' +
      '<stop offset="76%" stop-color="#38bdf8"/>' +
      '<stop offset="100%" stop-color="#a855f7"/>' +
      '</linearGradient></defs>' +
      '<path d="M24 2 L29.5 18.5 L46 24 L29.5 29.5 L24 46 L18.5 29.5 L2 24 L18.5 18.5 Z" ' +
      'fill="url(#nn26-hs' + uid + ')" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M24 2 L24 24 L18.5 18.5 Z" fill="#ffffff" opacity="0.65"/>' +
      '<path d="M46 24 L24 24 L29.5 29.5 Z" fill="#a855f7" opacity="0.35"/>' +
      '</svg>'
    );
  }

  function holoTreeSvg(uid) {
    return (
      '<svg viewBox="0 0 52 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn26-ht' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#38bdf8"/>' +
      '<stop offset="42%" stop-color="#c084fc"/>' +
      '<stop offset="78%" stop-color="#f472b6"/>' +
      '<stop offset="100%" stop-color="#fde047"/>' +
      '</linearGradient></defs>' +
      '<path d="M26 7 L40 25 L33 25 L43 39 L36 39 L46 52 L6 52 L16 39 L9 39 L19 25 L12 25 Z" ' +
      'fill="url(#nn26-ht' + uid + ')" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<polygon points="26,7 26,52 6,52 16,39 9,39 19,25 12,25" fill="#ffffff" opacity="0.28"/>' +
      '<path d="M26 1 L28.2 6.8 L34 9 L28.2 11.2 L26 17 L23.8 11.2 L18 9 L23.8 6.8 Z" fill="#ffffff" stroke="#a855f7" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: iridescent foil ribbons, prism snowflakes, chrome stars & holographic Christmas trees
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn26-win-layer');
    layer.appendChild(el('div', 'nn26-sheen'));

    // Flowing holographic foil ribbon wave across top
    layer.appendChild(el('div', 'nn26-ribbon-top',
      '<svg viewBox="0 0 640 112" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn26-r1" x1="0" y1="0" x2="1" y2="0.4">' +
      '<stop offset="0%" stop-color="#a855f7"/>' +
      '<stop offset="28%" stop-color="#f472b6"/>' +
      '<stop offset="52%" stop-color="#ffffff"/>' +
      '<stop offset="76%" stop-color="#22d3ee"/>' +
      '<stop offset="100%" stop-color="#818cf8"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn26-r2" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#22d3ee"/>' +
      '<stop offset="45%" stop-color="#e879f9"/>' +
      '<stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M-10 18 C90 78 210 -8 330 34 C440 72 540 4 650 48 L650 22 C540 -18 440 48 330 12 C210 -28 90 54 -10 -4 Z" fill="url(#nn26-r1)" opacity="0.92"/>' +
      '<path d="M-10 42 C110 8 220 66 340 24 C460 -12 560 54 650 16" fill="none" stroke="url(#nn26-r2)" stroke-width="5" stroke-linecap="round" opacity="0.88"/>' +
      '<path d="M-10 24 C90 80 210 -2 330 38 C440 76 540 8 650 52" fill="none" stroke="#ffffff" stroke-width="1.6" opacity="0.85"/>' +
      '</svg>'
    ));

    // Flowing holographic foil wave & faceted prism trees along bottom
    layer.appendChild(el('div', 'nn26-ribbon-bot',
      '<svg viewBox="0 0 640 116" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn26-rb1" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#22d3ee"/>' +
      '<stop offset="32%" stop-color="#a855f7"/>' +
      '<stop offset="64%" stop-color="#f472b6"/>' +
      '<stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn26-rb2" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#f5f3ff" stop-opacity="0.94"/>' +
      '<stop offset="50%" stop-color="#e0f2fe" stop-opacity="0.92"/>' +
      '<stop offset="100%" stop-color="#fdf2f8" stop-opacity="0.94"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M0 116 L0 74 Q160 44 320 74 Q480 100 640 62 L640 116 Z" fill="url(#nn26-rb2)"/>' +
      '<path d="M-10 88 C120 42 240 106 360 66 C480 28 560 92 650 58 L650 76 C560 110 480 46 360 84 C240 122 120 60 -10 106 Z" fill="url(#nn26-rb1)" opacity="0.86"/>' +
      '<path d="M-10 88 C120 42 240 106 360 66 C480 28 560 92 650 58" fill="none" stroke="#ffffff" stroke-width="2"/>' +
      '</svg>'
    ));

    // Positioned holographic foil snowflakes, stars & prism trees around perimeter (clear of .m3h-logo)
    var items = [
      { x: 3,  y: 8,  w: 54, fn: holoFlakeSvg, d: 4.4, dl: -0.4 },
      { x: 14, y: 24, w: 34, fn: holoStarSvg,  d: 3.6, dl: -1.3, mobHide: true },
      { r: 3,  y: 8,  w: 54, fn: holoFlakeSvg, d: 4.8, dl: -1.8 },
      { r: 14, y: 24, w: 34, fn: holoStarSvg,  d: 3.8, dl: -0.7, mobHide: true },
      { x: 3,  y: 72, w: 58, fn: holoTreeSvg,  d: 4.2, dl: -0.9 },
      { x: 16, y: 79, w: 40, fn: holoFlakeSvg, d: 4.6, dl: -2.1, mobHide: true },
      { r: 16, y: 79, w: 40, fn: holoStarSvg,  d: 4.0, dl: -1.4, mobHide: true },
      { r: 3,  y: 72, w: 58, fn: holoTreeSvg,  d: 4.5, dl: -1.2 }
    ];
    items.forEach(function (it, i) {
      var box = el('div', 'nn26-holo' + (it.mobHide ? ' nn26-mob-hide' : ''), it.fn('w' + i));
      if (it.r != null) box.style.right = it.r + '%';
      else box.style.left = it.x + '%';
      box.style.top = it.y + '%';
      box.style.width = it.w + 'px';
      box.style.height = it.w + 'px';
      box.style.setProperty('--d', it.d + 's');
      box.style.setProperty('--dl', it.dl + 's');
      layer.appendChild(box);
    });

    // Chrome 4-point mini sparkles
    var sparks = [
      [8, 48, 22, 2.7, -0.3], [90, 48, 22, 3.0, -1.2],
      [34, 8, 20, 2.5, -0.8], [64, 8, 20, 2.9, -1.7],
      [48, 84, 24, 3.1, -0.5]
    ];
    sparks.forEach(function (s, i) {
      var sp = el('span', 'nn26-spark' + (i === 2 || i === 3 ? ' nn26-mob-hide' : ''), holoStarSvg('sp' + i));
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.width = s[2] + 'px';
      sp.style.height = s[2] + 'px';
      sp.style.setProperty('--d', s[3] + 's');
      sp.style.setProperty('--dl', s[4] + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): holographic ribbon wave + prism snowflake beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn26-title-holo', holoFlakeSvg('ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn26-shop-layer');
    var rib = el('div', 'nn26-shop-ribbon');
    rib.innerHTML =
      '<svg viewBox="0 0 1200 94" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn26-sr" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#22d3ee"/><stop offset="30%" stop-color="#a855f7"/>' +
      '<stop offset="65%" stop-color="#f472b6"/><stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 30 Q200 68 400 24 T800 30 T1200 26 L1200 42 Q1000 10 800 46 T400 40 Q200 84 0 46 Z" fill="url(#nn26-sr)" opacity="0.72"/>' +
      '<path d="M0 30 Q200 68 400 24 T800 30 T1200 26" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.9"/>' +
      '</svg>';
    var shopFlakes = [
      { x: 17, y: 20, w: 34, fn: holoFlakeSvg },
      { x: 38, y: 12, w: 30, fn: holoStarSvg, mobHide: true },
      { x: 60, y: 22, w: 34, fn: holoFlakeSvg, mobHide: true },
      { x: 80, y: 14, w: 30, fn: holoStarSvg, mobHide: true },
      { x: 94, y: 16, w: 36, fn: holoFlakeSvg }
    ];
    shopFlakes.forEach(function (f, i) {
      var d = el('div', 'nn26-holo' + (f.mobHide ? ' nn26-mob-hide' : ''), f.fn('s' + i));
      d.style.left = f.x + '%';
      d.style.top = f.y + 'px';
      d.style.width = f.w + 'px';
      d.style.height = f.w + 'px';
      d.style.setProperty('--d', (4.0 + (i % 3) * 0.4) + 's');
      d.style.setProperty('--dl', (-i * 0.6) + 's');
      rib.appendChild(d);
    });
    shopLayer.appendChild(rib);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): holographic snowflake/tree/star foil badges
  var cardFns = [holoFlakeSvg, holoTreeSvg, holoStarSvg, holoFlakeSvg];
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn26) return;
      card.dataset.nn26 = '1';
      var b = el('div', 'nn26-card-holo', cardFns[idx % cardFns.length]('c' + idx));
      b.style.setProperty('--d', (3.9 + (idx % 3) * 0.45).toFixed(2) + 's');
      b.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(b);

      var sl = el('div', 'nn26-card-star-l', holoStarSvg('cl' + idx));
      card.appendChild(sl);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
