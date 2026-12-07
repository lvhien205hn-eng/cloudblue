(function () {
  if (document.documentElement.classList.contains('nn32')) return;
  document.documentElement.classList.add('nn32');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Mini cozy snowy A-frame alpine chalet SVG for title & product cards
  function miniChaletSvg(uid) {
    return (
      '<svg viewBox="0 0 56 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn32-mr-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#f472b6"/><stop offset="100%" stop-color="#9d174d"/>' +
      '</linearGradient></defs>' +
      '<!-- Chimney & curling smoke -->' +
      '<rect x="37" y="10" width="6" height="12" rx="1" fill="#7c2d12" stroke="#451a03" stroke-width="1"/>' +
      '<circle class="nn32-smoke" style="--d:3.8s;--dl:-0.5s" cx="40" cy="7" r="3.2" fill="#fff1f2" opacity="0.85"/>' +
      '<circle class="nn32-smoke" style="--d:3.8s;--dl:-2.1s" cx="43" cy="4" r="2.4" fill="#fce7f3" opacity="0.75"/>' +
      '<!-- Timber cabin body -->' +
      '<polygon points="10,44 10,24 28,10 46,24 46,44" fill="#9a3412" stroke="#451a03" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<!-- Steep alpine roof with thick snow cap -->' +
      '<path d="M4 26 L28 6 L52 26" fill="none" stroke="#581c87" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<path d="M5 24 L28 5 L51 24" fill="none" stroke="#fff1f2" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<!-- Glowing amber windows -->' +
      '<rect class="nn32-win-glow" style="--d:2.8s;--dl:-0.3s" x="16" y="27" width="9" height="9" rx="1.5" fill="#fde047" stroke="#7c2d12" stroke-width="1.1"/>' +
      '<line x1="20.5" y1="27" x2="20.5" y2="36" stroke="#92400e" stroke-width="0.9"/>' +
      '<line x1="16" y1="31.5" x2="25" y2="31.5" stroke="#92400e" stroke-width="0.9"/>' +
      '<rect class="nn32-win-glow" style="--d:3.1s;--dl:-1.2s" x="31" y="27" width="9" height="9" rx="1.5" fill="#fef08a" stroke="#7c2d12" stroke-width="1.1"/>' +
      '<line x1="35.5" y1="27" x2="35.5" y2="36" stroke="#92400e" stroke-width="0.9"/>' +
      '<line x1="31" y1="31.5" x2="40" y2="31.5" stroke="#92400e" stroke-width="0.9"/>' +
      '<!-- Festive tiny holly wreath under roof peak -->' +
      '<circle cx="28" cy="18" r="3.6" fill="none" stroke="#16a34a" stroke-width="2.1"/>' +
      '<circle cx="28" cy="21.5" r="1.4" fill="#ef4444"/>' +
      '<!-- Snow drift base -->' +
      '<path d="M4 46 Q28 40 52 46 L52 49 L4 49 Z" fill="#fff1f2"/>' +
      '</svg>'
    );
  }

  // Snowy spruce tree helper inside SVG
  function alpinePine(x, y, s, col) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<polygon points="22,0 6,28 38,28" fill="' + col + '"/>' +
      '<polygon points="22,14 2,48 42,48" fill="' + col + '"/>' +
      '<polygon points="22,30 -2,68 46,68" fill="' + col + '"/>' +
      '<!-- Alpenglow pink-white snow caps on boughs -->' +
      '<path d="M22 0 L13 15 Q22 19 31 15 Z" fill="#fff1f2" opacity="0.95"/>' +
      '<path d="M11 26 Q22 33 33 26 L37 32 Q22 38 7 32 Z" fill="#fce7f3" opacity="0.9"/>' +
      '<path d="M6 45 Q22 53 38 45 L42 52 Q22 58 2 52 Z" fill="#fff1f2" opacity="0.88"/>' +
      '<circle cx="17" cy="36" r="2" fill="#fde047"/><circle cx="29" cy="40" r="2" fill="#fb7185"/><circle cx="22" cy="56" r="2.2" fill="#fef08a"/>' +
      '</g>'
    );
  }

  // 1. Hero window (.m3h-win): Pink-purple sunset mountains, glowing wooden chalets with smoking chimneys, snow pines
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn32-win-layer');
    layer.appendChild(el('div', 'nn32-scene-svg',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn32-sun" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="1"/>' +
      '<stop offset="48%" stop-color="#fde68a" stop-opacity="0.85"/>' +
      '<stop offset="100%" stop-color="#fb7185" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn32-mtn1" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#86198f"/><stop offset="100%" stop-color="#4c1d95"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn32-mtn2" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#be185d"/><stop offset="100%" stop-color="#581c87"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn32-snowhill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fff1f2"/><stop offset="100%" stop-color="#fbcfe8"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn32-wglow" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="55%" stop-color="#f59e0b" stop-opacity="0.38"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +

      '<!-- Glowing alpine sunset disc & dusk clouds -->' +
      '<circle cx="116" cy="72" r="56" fill="url(#nn32-sun)"/>' +
      '<circle cx="116" cy="72" r="24" fill="#fffbeb" opacity="0.92"/>' +
      '<path d="M20 56 Q72 44 128 54 Q170 48 214 58" fill="none" stroke="#fbcfe8" stroke-width="5" stroke-linecap="round" opacity="0.45"/>' +
      '<path d="M410 48 Q476 36 544 48 Q588 42 630 50" fill="none" stroke="#fed7aa" stroke-width="5" stroke-linecap="round" opacity="0.42"/>' +

      '<!-- Twinkling early evening stars in upper violet sky -->' +
      '<g fill="#fffbeb">' +
      '<path class="nn32-star" style="--d:2.6s;--dl:-0.2s" d="M236 22 L238 28 L244 30 L238 32 L236 38 L234 32 L228 30 L234 28 Z"/>' +
      '<path class="nn32-star" style="--d:3.1s;--dl:-1.4s" d="M388 18 L390 24 L396 26 L390 28 L388 34 L386 28 L380 26 L386 24 Z"/>' +
      '<path class="nn32-star" style="--d:2.8s;--dl:-0.8s" d="M538 26 L540.5 33 L547.5 35.5 L540.5 38 L538 45 L535.5 38 L528.5 35.5 L535.5 33 Z"/>' +
      '<circle cx="182" cy="30" r="2"/><circle cx="312" cy="24" r="1.8"/><circle cx="468" cy="28" r="2.2"/><circle cx="596" cy="36" r="1.9"/>' +
      '</g>' +

      '<!-- Far rose-violet mountain range with alpenglow snow faces -->' +
      '<path d="M-10 270 L64 118 L148 205 L246 102 L344 198 L450 112 L548 186 L614 106 L650 164 L650 280 L-10 280 Z" fill="url(#nn32-mtn1)"/>' +
      '<!-- Sunlit peach-pink alpenglow slopes on left face of each peak -->' +
      '<polygon points="64,118 28,195 66,184 94,160" fill="#fed7aa" opacity="0.82"/>' +
      '<polygon points="246,102 204,174 244,162 276,144" fill="#fbcfe8" opacity="0.8"/>' +
      '<polygon points="450,112 406,178 448,166 482,148" fill="#fed7aa" opacity="0.78"/>' +
      '<polygon points="614,106 576,166 616,158 638,142" fill="#fbcfe8" opacity="0.82"/>' +

      '<!-- Mid-range plum alpine peaks -->' +
      '<path d="M-10 315 L96 196 L186 266 L320 222 L436 270 L534 182 L650 256 L650 340 L-10 340 Z" fill="url(#nn32-mtn2)" opacity="0.92"/>' +
      '<polygon points="96,196 60,248 94,240 124,224" fill="#fce7f3" opacity="0.7"/>' +
      '<polygon points="534,182 496,238 532,228 564,212" fill="#fde68a" opacity="0.65"/>' +

      '<!-- Foreground pink-tinted snow slopes -->' +
      '<path d="M0 400 L0 318 Q155 282 320 326 Q485 366 640 308 L640 400 Z" fill="url(#nn32-snowhill)"/>' +
      '<path d="M0 400 L0 356 Q190 330 370 364 Q510 388 640 348 L640 400 Z" fill="#ffffff" opacity="0.92"/>' +

      '<!-- Left snowy spruce forest -->' +
      alpinePine(146, 260, 0.74, '#2d1b69') +
      alpinePine(28, 240, 0.85, '#1e3a5f') +

      '<!-- Left Cozy Wooden Alpine Chalet (fully framed inside left flank) -->' +
      '<g transform="translate(56,282) scale(0.92)">' +
      '<!-- Chimney + curling smoke puffs -->' +
      '<rect x="74" y="8" width="12" height="24" rx="1.5" fill="#7c2d12" stroke="#451a03" stroke-width="1.3"/>' +
      '<circle class="nn32-smoke" style="--d:4.2s;--dl:-0.4s" cx="80" cy="4" r="6" fill="#fff1f2" opacity="0.9"/>' +
      '<circle class="nn32-smoke" style="--d:4.2s;--dl:-1.8s" cx="86" cy="-7" r="8" fill="#fce7f3" opacity="0.78"/>' +
      '<circle class="nn32-smoke" style="--d:4.2s;--dl:-3.1s" cx="93" cy="-18" r="6.5" fill="#fff1f2" opacity="0.65"/>' +
      '<!-- Warm amber spill glow on snow -->' +
      '<ellipse cx="52" cy="84" rx="46" ry="12" fill="url(#nn32-wglow)"/>' +
      '<!-- Timber walls & log planks -->' +
      '<polygon points="14,82 14,42 52,14 90,42 90,82" fill="#9a3412" stroke="#451a03" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<line x1="14" y1="54" x2="90" y2="54" stroke="#7c2d12" stroke-width="1.4"/>' +
      '<line x1="14" y1="68" x2="90" y2="68" stroke="#7c2d12" stroke-width="1.4"/>' +
      '<!-- Deep overhanging snowy roof -->' +
      '<path d="M2 46 L52 6 L102 46" fill="none" stroke="#451a03" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<path d="M4 42 L52 4 L100 42" fill="none" stroke="#fff1f2" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<!-- Glowing golden windows & arched timber door -->' +
      '<g class="nn32-win-glow" style="--d:2.9s;--dl:-0.5s">' +
      '<rect x="22" y="48" width="17" height="17" rx="2" fill="#fef08a" stroke="#7c2d12" stroke-width="1.5"/>' +
      '<line x1="30.5" y1="48" x2="30.5" y2="65" stroke="#92400e" stroke-width="1.2"/>' +
      '<line x1="22" y1="56.5" x2="39" y2="56.5" stroke="#92400e" stroke-width="1.2"/>' +
      '<rect x="65" y="48" width="17" height="17" rx="2" fill="#fde047" stroke="#7c2d12" stroke-width="1.5"/>' +
      '<line x1="73.5" y1="48" x2="73.5" y2="65" stroke="#92400e" stroke-width="1.2"/>' +
      '<line x1="65" y1="56.5" x2="82" y2="56.5" stroke="#92400e" stroke-width="1.2"/>' +
      '</g>' +
      '<path d="M44 82 L44 58 A8 8 0 0 1 60 58 L60 82 Z" fill="#78350f" stroke="#451a03" stroke-width="1.4"/>' +
      '<!-- Christmas wreath on chalet gable -->' +
      '<circle cx="52" cy="28" r="6" fill="none" stroke="#15803d" stroke-width="3.2"/>' +
      '<circle cx="52" cy="34" r="2.2" fill="#ef4444"/>' +
      '<!-- Warm string lights along eaves -->' +
      '<circle cx="14" cy="44" r="2.2" fill="#fef08a"/><circle cx="32" cy="30" r="2.2" fill="#fb7185"/><circle cx="72" cy="30" r="2.2" fill="#fef08a"/><circle cx="90" cy="44" r="2.2" fill="#fb7185"/>' +
      '</g>' +

      '<!-- Right snowy spruce forest -->' +
      alpinePine(572, 238, 0.88, '#1e3a5f') +
      alpinePine(444, 260, 0.74, '#3b0764') +

      '<!-- Right Cozy Wooden Alpine Chalet (fully framed inside right flank) -->' +
      '<g transform="translate(486,284) scale(0.92)">' +
      '<rect x="20" y="6" width="11" height="22" rx="1.5" fill="#7c2d12" stroke="#451a03" stroke-width="1.2"/>' +
      '<circle class="nn32-smoke" style="--d:4.5s;--dl:-1.0s" cx="25" cy="2" r="5.5" fill="#fff1f2" opacity="0.9"/>' +
      '<circle class="nn32-smoke" style="--d:4.5s;--dl:-2.5s" cx="30" cy="-9" r="7.5" fill="#fce7f3" opacity="0.75"/>' +
      '<ellipse cx="52" cy="80" rx="44" ry="11" fill="url(#nn32-wglow)"/>' +
      '<polygon points="16,78 16,40 52,14 88,40 88,78" fill="#7c2d12" stroke="#451a03" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M5 44 L52 7 L99 44" fill="none" stroke="#451a03" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<path d="M7 40 L52 5 L97 40" fill="none" stroke="#fff1f2" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<g class="nn32-win-glow" style="--d:3.3s;--dl:-1.1s">' +
      '<rect x="24" y="46" width="16" height="16" rx="2" fill="#fde047" stroke="#451a03" stroke-width="1.4"/>' +
      '<rect x="64" y="46" width="16" height="16" rx="2" fill="#fef08a" stroke="#451a03" stroke-width="1.4"/>' +
      '<circle cx="52" cy="28" r="5.2" fill="#fef08a" stroke="#451a03" stroke-width="1.2"/>' +
      '</g>' +
      '<path d="M45 78 L45 58 A7 7 0 0 1 59 58 L59 78 Z" fill="#9a3412" stroke="#451a03" stroke-width="1.3"/>' +
      '</g>' +

      '<!-- Center foreground decorated Christmas pine between chalets -->' +
      alpinePine(300, 314, 0.72, '#14532d') +
      '</svg>'
    ));

    // Gentle snow drifting across sunset scene
    for (var i = 0; i < 14; i++) {
      var fl = el('span', 'nn32-flake' + (i >= 7 ? ' nn32-mob-hide' : ''));
      var sz = 4 + (i % 3) * 2;
      fl.style.left = (4 + ((i * 17) % 90)) + '%';
      fl.style.width = sz + 'px';
      fl.style.height = sz + 'px';
      fl.style.setProperty('--d', (5.4 + (i % 4) * 0.9).toFixed(2) + 's');
      fl.style.setProperty('--dl', (-((i * 0.88) % 5.4)).toFixed(2) + 's');
      fl.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (12 + (i % 3) * 6)) + 'px');
      layer.appendChild(fl);
    }

    win.appendChild(layer);
  }

  // 2. Shop section: rose-plum sunset mountain range & title chalet emblem
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn32-title-chalet', miniChaletSvg('title')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn32-shop-layer');
    shopLayer.appendChild(el('div', 'nn32-shop-peaks',
      '<svg viewBox="0 0 1200 150" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn32-sm" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#be185d" stop-opacity="0.34"/><stop offset="100%" stop-color="#7e22ce" stop-opacity="0.06"/>' +
      '</linearGradient></defs>' +
      '<path d="M0 150 L0 94 L120 26 L250 92 L390 36 L530 100 L680 30 L830 94 L980 28 L1110 86 L1200 44 L1200 150 Z" fill="url(#nn32-sm)"/>' +
      '<polygon points="120,26 84,68 122,60 148,50" fill="#fff1f2" opacity="0.65"/>' +
      '<polygon points="680,30 644,72 682,64 708,54" fill="#fed7aa" opacity="0.65"/>' +
      '<polygon points="980,28 946,68 982,60 1010,50" fill="#fff1f2" opacity="0.65"/>' +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent cozy snowy alpine chalet badge
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn32) return;
      card.dataset.nn32 = '1';
      card.appendChild(el('div', 'nn32-card-chalet', miniChaletSvg('c' + idx)));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
