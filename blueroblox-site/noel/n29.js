(function () {
  if (document.documentElement.classList.contains('nn29')) return;
  document.documentElement.classList.add('nn29');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Snow-capped crimson fairytale Amanita mushroom + glowing firefly SVG
  function miniMushroomSvg(uid, twin) {
    return (
      '<svg viewBox="0 0 56 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn29-cap' + uid + '" cx="38%" cy="32%" r="68%">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="55%" stop-color="#dc2626"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn29-st' + uid + '" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#fffbeb"/><stop offset="65%" stop-color="#fef3c7"/><stop offset="100%" stop-color="#d6c29f"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Mossy green base tuft -->' +
      '<ellipse cx="28" cy="52" rx="22" ry="5" fill="#15803d"/>' +
      '<!-- Main plump cream stem -->' +
      '<path d="M21 31 L18 51 Q28 54 38 51 L35 31 Z" fill="url(#nn29-st' + uid + ')" stroke="#b49a74" stroke-width="1.2"/>' +
      '<!-- Under-cap gills -->' +
      '<ellipse cx="28" cy="31" rx="19" ry="5" fill="#fde68a" stroke="#b49a74" stroke-width="1"/>' +
      '<!-- Plump crimson toadstool dome -->' +
      '<path d="M7 31 C7 12 49 12 49 31 Z" fill="url(#nn29-cap' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<!-- Iconic white fairytale spots -->' +
      '<circle cx="17" cy="24" r="3.4" fill="#ffffff"/>' +
      '<circle cx="29" cy="22" r="3.8" fill="#ffffff"/>' +
      '<circle cx="40" cy="25" r="3.1" fill="#ffffff"/>' +
      '<circle cx="23" cy="28.5" r="2.2" fill="#ffffff"/>' +
      '<circle cx="35" cy="28.5" r="2.2" fill="#ffffff"/>' +
      '<!-- Fluffy white snow cap on top of mushroom -->' +
      '<path d="M13 19 C16 11 40 11 43 19 C38 22 33 17 28 20 C23 17 18 22 13 19 Z" fill="#ffffff" stroke="#bfdbfe" stroke-width="1"/>' +
      (twin ? (
        '<!-- Baby side mushroom -->' +
        '<path d="M41 42 L40 52 Q45 53 49 52 L48 42 Z" fill="#fef3c7" stroke="#b49a74" stroke-width="1"/>' +
        '<path d="M35 43 C35 34 54 34 54 43 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.1"/>' +
        '<circle cx="42" cy="39.5" r="1.8" fill="#ffffff"/><circle cx="48" cy="40" r="1.6" fill="#ffffff"/>'
      ) : '') +
      '<!-- Glowing tiny golden firefly beside cap -->' +
      '<circle cx="9" cy="12" r="5" fill="#fde047" opacity="0.4"/>' +
      '<circle cx="9" cy="12" r="2.4" fill="#fffef0"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: Enchanted snowy pine boughs + glowing fairy lanterns + fairytale mushroom forest & mini pines
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn29-win-layer');

    // Top-left & top-right snow-dusted pine boughs with dangling glowing acorn lanterns
    layer.appendChild(el('div', 'nn29-top-boughs',
      '<svg viewBox="0 0 640 112" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn29-lgl" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffef0"/><stop offset="45%" stop-color="#fde047" stop-opacity="0.75"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<!-- Left snowy pine bough -->' +
      '<path d="M0 0 L175 0 C140 24 95 36 0 46 Z" fill="#14532d"/>' +
      '<path d="M0 0 L145 0 C115 16 74 24 0 32 Z" fill="#166534"/>' +
      '<path d="M10 12 Q62 22 126 8" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round" opacity="0.88"/>' +
      '<!-- Left dangling golden fairy lantern -->' +
      '<g transform="translate(88,20)"><g class="nn29-lantern" style="--d:4.2s;--dl:-0.4s">' +
      '<line x1="16" y1="0" x2="16" y2="28" stroke="#fde68a" stroke-width="1.4"/>' +
      '<circle cx="16" cy="40" r="22" fill="url(#nn29-lgl)"/>' +
      '<path d="M9 32 C9 26 23 26 23 32 Z" fill="#78350f"/>' +
      '<ellipse cx="16" cy="40" rx="7" ry="9" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '<circle cx="16" cy="40" r="3.2" fill="#ffffff"/>' +
      '</g></g>' +
      '<!-- Right snowy pine bough -->' +
      '<path d="M640 0 L465 0 C500 24 545 36 640 46 Z" fill="#14532d"/>' +
      '<path d="M640 0 L495 0 C525 16 566 24 640 32 Z" fill="#166534"/>' +
      '<path d="M630 12 Q578 22 514 8" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round" opacity="0.88"/>' +
      '<!-- Right dangling golden fairy lantern -->' +
      '<g transform="translate(520,20)"><g class="nn29-lantern" style="--d:4.6s;--dl:-1.6s">' +
      '<line x1="16" y1="0" x2="16" y2="28" stroke="#fde68a" stroke-width="1.4"/>' +
      '<circle cx="16" cy="40" r="22" fill="url(#nn29-lgl)"/>' +
      '<path d="M9 32 C9 26 23 26 23 32 Z" fill="#78350f"/>' +
      '<ellipse cx="16" cy="40" rx="7" ry="9" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '<circle cx="16" cy="40" r="3.2" fill="#ffffff"/>' +
      '</g></g>' +
      '</svg>'
    ));

    // Bottom fairytale snowy mushroom forest & snow-dusted miniature pines (framing cleanly around & below .m3h-logo)
    layer.appendChild(el('div', 'nn29-forest',
      '<svg viewBox="0 0 640 184" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn29-rc" cx="38%" cy="30%" r="70%">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="56%" stop-color="#dc2626"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn29-moss" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ecfdf5"/><stop offset="52%" stop-color="#d1fae5"/><stop offset="100%" stop-color="#86efac"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Distant misty fairytale pine silhouettes at far flanks -->' +
      '<g transform="translate(4,34)">' +
      '<polygon points="28,0 4,56 52,56" fill="#065f46"/>' +
      '<polygon points="28,22 0,88 56,88" fill="#064e3b"/>' +
      '<path d="M28 0 L16 26 Q28 32 40 26 Z" fill="#ffffff" opacity="0.92"/>' +
      '</g>' +
      '<g transform="translate(578,30)">' +
      '<polygon points="30,0 4,58 56,58" fill="#065f46"/>' +
      '<polygon points="30,24 0,92 60,92" fill="#064e3b"/>' +
      '<path d="M30 0 L17 28 Q30 34 43 28 Z" fill="#ffffff" opacity="0.92"/>' +
      '</g>' +

      '<!-- Soft mossy snow hills -->' +
      '<path d="M0 184 L0 132 Q150 108 320 136 Q490 162 640 124 L640 184 Z" fill="url(#nn29-moss)"/>' +
      '<path d="M0 184 L0 154 Q170 138 330 156 Q490 172 640 146 L640 184 Z" fill="#ffffff" opacity="0.9"/>' +

      '<!-- === LEFT GROVE: Tall & Medium Snow-Capped Crimson Toadstools === -->' +
      '<g transform="translate(24,62)">' +
      '<path d="M34 52 L28 106 Q44 112 60 106 L54 52 Z" fill="#fef3c7" stroke="#b49a74" stroke-width="1.5"/>' +
      '<ellipse cx="44" cy="52" rx="34" ry="8" fill="#fde68a" stroke="#b49a74" stroke-width="1.2"/>' +
      '<path d="M6 52 C6 12 82 12 82 52 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<circle cx="24" cy="37" r="6" fill="#ffffff"/><circle cx="46" cy="33" r="6.5" fill="#ffffff"/>' +
      '<circle cx="66" cy="40" r="5.5" fill="#ffffff"/><circle cx="35" cy="46" r="4" fill="#ffffff"/><circle cx="56" cy="47" r="3.8" fill="#ffffff"/>' +
      '<path d="M16 28 C22 12 66 12 72 28 C62 34 52 24 44 30 C35 24 25 34 16 28 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '<g transform="translate(96,104)">' +
      '<path d="M20 34 L16 66 Q26 70 36 66 L32 34 Z" fill="#fffbeb" stroke="#b49a74" stroke-width="1.3"/>' +
      '<path d="M4 36 C4 12 48 12 48 36 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<circle cx="17" cy="27" r="4" fill="#ffffff"/><circle cx="32" cy="25" r="4.2" fill="#ffffff"/><circle cx="25" cy="33" r="3" fill="#ffffff"/>' +
      '<path d="M10 21 C15 11 37 11 42 21 C35 25 28 19 26 22 C22 19 16 25 10 21 Z" fill="#ffffff"/>' +
      '</g>' +

      '<!-- === CENTER-BOTTOM MINI PINE & BABY MUSHROOM === -->' +
      '<g transform="translate(186,112)">' +
      '<polygon points="20,0 4,38 36,38" fill="#15803d"/>' +
      '<polygon points="20,16 0,58 40,58" fill="#166534"/>' +
      '<path d="M20 0 L12 18 Q20 22 28 18 Z" fill="#ffffff"/>' +
      '<circle cx="15" cy="36" r="2.4" fill="#fde047"/><circle cx="25" cy="46" r="2.4" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(274,126)">' +
      '<path d="M14 26 L12 48 Q19 50 26 48 L24 26 Z" fill="#fef3c7" stroke="#b49a74" stroke-width="1.1"/>' +
      '<path d="M3 28 C3 11 35 11 35 28 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<circle cx="14" cy="21" r="3" fill="#ffffff"/><circle cx="24" cy="20" r="3.2" fill="#ffffff"/>' +
      '<path d="M8 17 C12 10 26 10 30 17 C24 20 14 20 8 17 Z" fill="#ffffff"/>' +
      '</g>' +
      '<g transform="translate(342,114)">' +
      '<polygon points="18,0 3,34 33,34" fill="#16a34a"/>' +
      '<polygon points="18,14 0,54 36,54" fill="#15803d"/>' +
      '<path d="M18 0 L10 16 Q18 20 26 16 Z" fill="#ffffff"/>' +
      '<circle cx="18" cy="34" r="2.4" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(418,122)">' +
      '<path d="M16 28 L13 52 Q21 55 29 52 L26 28 Z" fill="#fffbeb" stroke="#b49a74" stroke-width="1.2"/>' +
      '<path d="M3 30 C3 10 39 10 39 30 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<circle cx="14" cy="22" r="3.4" fill="#ffffff"/><circle cx="27" cy="22" r="3.4" fill="#ffffff"/>' +
      '<path d="M9 17 C13 9 29 9 33 17 C27 21 15 21 9 17 Z" fill="#ffffff"/>' +
      '</g>' +

      '<!-- === RIGHT GROVE: Tall & Baby Snow-Capped Crimson Toadstools === -->' +
      '<g transform="translate(524,58)">' +
      '<path d="M34 54 L28 110 Q44 116 60 110 L54 54 Z" fill="#fef3c7" stroke="#b49a74" stroke-width="1.5"/>' +
      '<ellipse cx="44" cy="54" rx="34" ry="8" fill="#fde68a" stroke="#b49a74" stroke-width="1.2"/>' +
      '<path d="M6 54 C6 14 82 14 82 54 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<circle cx="24" cy="39" r="6" fill="#ffffff"/><circle cx="46" cy="35" r="6.5" fill="#ffffff"/>' +
      '<circle cx="65" cy="41" r="5.5" fill="#ffffff"/><circle cx="36" cy="48" r="4" fill="#ffffff"/><circle cx="56" cy="48" r="3.8" fill="#ffffff"/>' +
      '<path d="M16 30 C22 14 66 14 72 30 C62 36 52 26 44 32 C35 26 25 36 16 30 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '<g transform="translate(474,106)">' +
      '<path d="M18 32 L15 62 Q24 66 33 62 L30 32 Z" fill="#fffbeb" stroke="#b49a74" stroke-width="1.2"/>' +
      '<path d="M4 34 C4 12 44 12 44 34 Z" fill="url(#nn29-rc)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<circle cx="16" cy="26" r="3.6" fill="#ffffff"/><circle cx="29" cy="25" r="3.8" fill="#ffffff"/>' +
      '<path d="M9 20 C14 11 34 11 39 20 C32 24 16 24 9 20 Z" fill="#ffffff"/>' +
      '</g>' +
      '</svg>'
    ));

    // Glowing golden fireflies floating gently across the fairy forest
    var flies = [
      [8, 44, 10, 4.4, -0.5, 10], [16, 62, 8, 5.0, -1.8, -8], [26, 20, 9, 4.2, -2.4, 8],
      [74, 18, 9, 4.8, -0.9, -10], [84, 58, 10, 4.5, -1.4, 8], [91, 40, 8, 5.2, -2.8, -8],
      [48, 12, 9, 4.6, -1.1, 6], [36, 82, 8, 4.3, -2.0, -6], [62, 80, 9, 4.9, -0.4, 8]
    ];
    flies.forEach(function (f, i) {
      var sp = el('span', 'nn29-firefly' + (i === 2 || i === 3 ? ' nn29-mob-hide' : ''));
      sp.style.left = f[0] + '%';
      sp.style.top = f[1] + '%';
      sp.style.width = f[2] + 'px';
      sp.style.height = f[2] + 'px';
      sp.style.setProperty('--d', f[3] + 's');
      sp.style.setProperty('--dl', f[4] + 's');
      sp.style.setProperty('--dx', f[5] + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): drifting golden fireflies & mini mushrooms in sky + mushroom emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn29-title-mush', miniMushroomSvg('ttl', false)));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn29-shop-layer');
    var grove = el('div', 'nn29-shop-grove');
    var shopFlies = [
      [15, 22, 10, 4.6, -0.4, 10], [34, 48, 8, 5.1, -1.6, -8], [54, 20, 10, 4.4, -2.2, 8],
      [73, 44, 9, 4.9, -0.8, -10], [89, 26, 10, 4.5, -1.4, 8]
    ];
    shopFlies.forEach(function (f, i) {
      var sp = el('span', 'nn29-firefly' + (i === 1 || i === 3 ? ' nn29-mob-hide' : ''));
      sp.style.left = f[0] + '%';
      sp.style.top = f[1] + 'px';
      sp.style.width = f[2] + 'px';
      sp.style.height = f[2] + 'px';
      sp.style.setProperty('--d', f[3] + 's');
      sp.style.setProperty('--dl', f[4] + 's');
      sp.style.setProperty('--dx', f[5] + 'px');
      grove.appendChild(sp);
    });
    shopLayer.appendChild(grove);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): fairytale snow-capped spotted mushroom at top-right + pine fern at top-left
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn29) return;
      card.dataset.nn29 = '1';
      var m = el('div', 'nn29-card-mush', miniMushroomSvg('c' + idx, idx % 2 === 0));
      m.style.setProperty('--d', (3.9 + (idx % 3) * 0.45).toFixed(2) + 's');
      m.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(m);

      var fn = el('div', 'nn29-card-fern',
        '<svg viewBox="0 0 42 24" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M4 18 Q18 6 36 10" fill="none" stroke="#15803d" stroke-width="2" stroke-linecap="round"/>' +
        '<ellipse cx="14" cy="12" rx="5.5" ry="2.6" transform="rotate(-30 14 12)" fill="#16a34a"/>' +
        '<ellipse cx="24" cy="9" rx="5.5" ry="2.6" transform="rotate(-14 24 9)" fill="#22c55e"/>' +
        '<circle cx="19" cy="14" r="2.4" fill="#dc2626"/>' +
        '</svg>'
      );
      card.appendChild(fn);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
