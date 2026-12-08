(function () {
  if (document.documentElement.classList.contains('nn69')) return;
  document.documentElement.classList.add('nn69');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function glossyRedGift(uid, x, y, w, h) {
    var rx = Math.max(3, Math.round(w * 0.09));
    var lidH = Math.max(7, Math.round(h * 0.24));
    var ribW = Math.max(6, Math.round(w * 0.16));
    var mid = x + w / 2;
    return (
      '<g>' +
      '<rect x="' + x + '" y="' + (y + lidH - 2) + '" width="' + w + '" height="' + (h - lidH + 2) + '" rx="' + rx + '" fill="url(#nn69-red-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="' + (x - 3) + '" y="' + y + '" width="' + (w + 6) + '" height="' + lidH + '" rx="' + Math.max(2.5, rx - 1) + '" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="' + (mid - ribW / 2) + '" y="' + y + '" width="' + ribW + '" height="' + h + '" fill="url(#nn69-gld-' + uid + ')"/>' +
      '<rect x="' + x + '" y="' + (y + h * 0.56) + '" width="' + w + '" height="' + Math.max(5, ribW * 0.85) + '" fill="url(#nn69-gld-' + uid + ')"/>' +
      '<path d="M' + mid + ' ' + y + ' C' + (mid - 14) + ' ' + (y - 12) + ' ' + (mid - 20) + ' ' + (y - 3) + ' ' + (mid - 6) + ' ' + y + ' Z" fill="url(#nn69-gld-' + uid + ')" stroke="#92400e" stroke-width="1"/>' +
      '<path d="M' + mid + ' ' + y + ' C' + (mid + 14) + ' ' + (y - 12) + ' ' + (mid + 20) + ' ' + (y - 3) + ' ' + (mid + 6) + ' ' + y + ' Z" fill="url(#nn69-gld-' + uid + ')" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="' + mid + '" cy="' + y + '" r="3.8" fill="#fef08a" stroke="#b45309" stroke-width="1"/>' +
      '<rect x="' + (x + 5) + '" y="' + (y + lidH + 4) + '" width="4" height="' + Math.max(8, h * 0.25) + '" rx="2" fill="#fca5a5" opacity="0.45"/>' +
      '</g>'
    );
  }

  function topCloudsSvg() {
    return (
      '<svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '" xmlns:xlink="http://www.w3.org/1999/xlink">' +
      '<defs>' +
      '<linearGradient id="nn69-red-t" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-gld-t" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="52%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-cld-t" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="65%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-rib-t" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0f22"/>' +
      '</linearGradient>' +
      '<path id="nn69-rib-path" d="M172 61 Q268 80 364 61" fill="none"/>' +
      '</defs>' +
      '<!-- RUY BANG DO "Merry Christmas" treo giua 2 dam may (doi phai 28 cho can giua logo) -->' +
      '<g class="nn69-rib" transform="translate(28,0)">' +
      '<line x1="180" y1="0" x2="180" y2="44" stroke="#fde68a" stroke-width="1.4"/>' +
      '<line x1="356" y1="0" x2="356" y2="44" stroke="#fde68a" stroke-width="1.4"/>' +
      '<path d="M163 44 L141 46 L151 58 L141 71 L163 70 Z" fill="#9f1239" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<path d="M373 44 L395 46 L385 58 L395 71 L373 70 Z" fill="#9f1239" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<path d="M160 42 Q268 61 376 42 L376 72 Q268 91 160 72 Z" fill="url(#nn69-rib-t)" stroke="#f5b400" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<path d="M164 47 Q268 66 372 47" fill="none" stroke="#fde68a" stroke-width="1" opacity="0.75" stroke-dasharray="3 3"/>' +
      '<path d="M164 67 Q268 86 372 67" fill="none" stroke="#fde68a" stroke-width="1" opacity="0.75" stroke-dasharray="3 3"/>' +
      '<text font-family="inherit" font-size="19" font-weight="900" font-style="italic" letter-spacing="0.6" fill="#ffffff" stroke="#7f1d1d" stroke-width="2.6" paint-order="stroke" text-anchor="middle">' +
      '<textPath href="#nn69-rib-path" xlink:href="#nn69-rib-path" startOffset="50%">Merry Christmas</textPath></text>' +
      '<!-- Ngoi sao vang tren dinh ruy bang -->' +
      '<g class="nn69-star-bob" style="--dl:-0.6s">' +
      '<line x1="268" y1="0" x2="268" y2="22" stroke="#fde68a" stroke-width="1.4"/>' +
      '<polygon points="268,14 271.6,23 281,23.6 273.6,29.4 276.4,38.6 268,33.4 259.6,38.6 262.4,29.4 255,23.6 264.4,23" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '</g>' +
      '<!-- Lap lanh 2 dau ruy bang -->' +
      '<path class="nn69-twk" style="--dl:-0.3s" d="M150 30 l2 6 6 2 -6 2 -2 6 -2 -6 -6 -2 6 -2z" fill="#fff7cc"/>' +
      '<path class="nn69-twk" style="--dl:-1.3s" d="M388 30 l2 6 6 2 -6 2 -2 6 -2 -6 -6 -2 6 -2z" fill="#fff7cc"/>' +
      '<!-- Qua chau treo duoi ruy bang -->' +
      '<g class="nn69-led-a">' +
      '<line x1="200" y1="77" x2="200" y2="86" stroke="#fde68a" stroke-width="1"/><circle cx="200" cy="90" r="4.6" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
      '<line x1="336" y1="77" x2="336" y2="86" stroke="#fde68a" stroke-width="1"/><circle cx="336" cy="90" r="4.6" fill="#fde047" stroke="#b45309" stroke-width="0.9"/></g>' +
      '<g class="nn69-led-b">' +
      '<line x1="236" y1="82" x2="236" y2="92" stroke="#fde68a" stroke-width="1"/><circle cx="236" cy="96" r="4.6" fill="#38bdf8" stroke="#0369a1" stroke-width="0.9"/>' +
      '<line x1="300" y1="82" x2="300" y2="92" stroke="#fde68a" stroke-width="1"/><circle cx="300" cy="96" r="4.6" fill="#ef4444" stroke="#7f1d1d" stroke-width="0.9"/></g>' +
      '</g>' +
      '<!-- Top-left fluffy CloudBlue cloud holding a red gift box -->' +
      '<g transform="translate(12,18)">' +
      glossyRedGift('t', 32, 10, 44, 34) +
      '<path d="M16 66 C0 66 -2 44 16 40 C22 24 50 20 66 32 C82 20 112 26 118 42 C136 40 144 56 132 66 Z" fill="url(#nn69-cld-t)" stroke="#ffffff" stroke-width="1.6"/>' +
      '</g>' +
      '<!-- Top-right fluffy CloudBlue cloud with GIANT red gift box & Santa leaning cheerfully waving! -->' +
      '<g transform="translate(388,6)">' +
      '<!-- Giant red gift box -->' +
      glossyRedGift('t', 124, 18, 72, 56) +
      '<!-- Jolly Santa sitting leaning against the giant gift box waving -->' +
      '<g transform="translate(40,6)">' +
      '<!-- Waving left hand -->' +
      '<g transform="translate(16,42)"><g class="nn69-wave">' +
      '<path d="M12 10 C0 4 -6 -6 -6 -16" fill="none" stroke="#c8102e" stroke-width="10" stroke-linecap="round"/>' +
      '<circle cx="-6" cy="-18" r="6" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '</g></g>' +
      '<!-- Santa seated plump torso & boots -->' +
      '<ellipse cx="46" cy="54" rx="22" ry="18" fill="url(#nn69-red-t)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="24" y="53" width="44" height="7" fill="#1e293b"/>' +
      '<rect x="40" y="51" width="12" height="11" rx="2" fill="#fde047" stroke="#92400e" stroke-width="1.1"/>' +
      '<ellipse cx="26" cy="68" rx="9" ry="6" fill="#0f172a"/>' +
      '<ellipse cx="64" cy="68" rx="9" ry="6" fill="#0f172a"/>' +
      '<!-- Santa Head -->' +
      '<circle cx="46" cy="27" r="16" fill="#fbd1bc" stroke="#d99272" stroke-width="1.2"/>' +
      '<circle cx="40" cy="25" r="2.2" fill="#1e293b"/><circle cx="52" cy="25" r="2.2" fill="#1e293b"/>' +
      '<circle cx="37" cy="29" r="3" fill="#fb7185" opacity="0.52"/><circle cx="55" cy="29" r="3" fill="#fb7185" opacity="0.52"/>' +
      '<path d="M30 30 C28 45 37 54 46 54 C55 54 64 45 62 30 C55 36 37 36 30 30 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="46" cy="29" r="3.4" fill="#ef4444"/>' +
      '<path d="M29 20 C31 3 50 -2 65 7 C72 11 74 18 70 24 C60 19 48 18 29 20 Z" fill="url(#nn69-red-t)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="27" y="16" width="38" height="7.5" rx="3.8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="71" cy="23" r="5.2" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '<!-- Fluffy CloudBlue cloud supporting Santa & the giant gift -->' +
      '<path d="M26 94 C4 94 2 68 24 64 C32 46 66 42 86 56 C108 42 152 46 164 62 C192 54 226 66 222 86 C218 94 206 94 194 94 Z" fill="url(#nn69-cld-t)" stroke="#ffffff" stroke-width="1.8"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function bottomCloudsSvg() {
    return (
      '<svg viewBox="0 0 640 124" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn69-red-b" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-gld-b" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="52%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-c1" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-c2" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e0f2fe"/><stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-c3" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Back sky-blue CloudBlue cloud layer -->' +
      '<path d="M-20 124 L-20 74 C14 48 68 50 96 70 C134 44 198 46 232 72 C272 48 338 50 374 74 C416 44 480 46 516 70 C556 46 616 50 660 76 L660 124 Z" fill="url(#nn69-c1)" opacity="0.88"/>' +
      '<!-- Glossy red gift boxes perched atop every cloud peak! -->' +
      glossyRedGift('b', 56, 30, 54, 42) +
      glossyRedGift('b', 194, 38, 48, 38) +
      glossyRedGift('b', 386, 36, 50, 40) +
      glossyRedGift('b', 520, 26, 60, 46) +
      '<!-- Nguoi tuyet + gay keo giua cac hop qua -->' +
      '<g transform="translate(300,34)">' +
      '<circle cx="14" cy="38" r="15" fill="#ffffff" stroke="#bae6fd" stroke-width="1.4"/>' +
      '<circle cx="14" cy="16" r="10" fill="#ffffff" stroke="#bae6fd" stroke-width="1.4"/>' +
      '<circle cx="10.5" cy="14" r="1.5" fill="#0f172a"/><circle cx="17.5" cy="14" r="1.5" fill="#0f172a"/>' +
      '<path d="M14 17 l7 2 -7 1.6z" fill="#f97316"/>' +
      '<path d="M5 24 Q14 29 23 24 L24 28 Q14 33 4 28z" fill="#c8102e"/><path d="M19 27 l3 9 -4 0 -1 -8z" fill="#c8102e"/>' +
      '<path d="M3 9 Q14 -2 25 9 Q14 6 3 9z" fill="#c8102e"/><rect x="2" y="7.5" width="24" height="3.6" rx="1.8" fill="#ffffff"/><circle cx="25" cy="3" r="2.6" fill="#ffffff"/>' +
      '<circle cx="14" cy="33" r="1.4" fill="#0f172a"/><circle cx="14" cy="39" r="1.4" fill="#0f172a"/>' +
      '</g>' +
      '<g fill="none" stroke-linecap="round">' +
      '<path d="M146 92 L146 58 Q146 48 156 48 Q166 48 166 58" stroke="#ffffff" stroke-width="6"/>' +
      '<path d="M146 92 L146 58 Q146 48 156 48 Q166 48 166 58" stroke="#ef4444" stroke-width="6" stroke-dasharray="5 5"/>' +
      '<path d="M470 92 L470 54 Q470 44 480 44 Q490 44 490 54" stroke="#ffffff" stroke-width="6"/>' +
      '<path d="M470 92 L470 54 Q470 44 480 44 Q490 44 490 54" stroke="#ef4444" stroke-width="6" stroke-dasharray="5 5"/>' +
      '</g>' +
      '<!-- Mid light-blue fluffy CloudBlue cloud layer -->' +
      '<g class="nn69-cloud-drift" style="--dl:-0.4s">' +
      '<path d="M-30 124 L-30 88 C6 64 62 66 94 86 C132 62 194 64 228 88 C268 68 332 70 366 90 C406 64 470 66 506 88 C546 64 608 66 670 90 L670 124 Z" fill="url(#nn69-c2)" stroke="#e0f2fe" stroke-width="1.6"/>' +
      '</g>' +
      '<!-- Dainty mini LED garland weaving through the clouds -->' +
      '<path d="M0 94 Q160 112 320 94 Q480 112 640 94" fill="none" stroke="#0284c7" stroke-width="1.6" opacity="0.45"/>' +
      '<g class="nn69-led-a"><circle cx="80" cy="100" r="3.8" fill="#ef4444"/><circle cx="240" cy="100" r="3.8" fill="#fde047"/><circle cx="400" cy="100" r="3.8" fill="#ef4444"/><circle cx="560" cy="100" r="3.8" fill="#fde047"/></g>' +
      '<g class="nn69-led-b"><circle cx="160" cy="104" r="3.8" fill="#fde047"/><circle cx="320" cy="96" r="3.8" fill="#22c55e"/><circle cx="480" cy="104" r="3.8" fill="#ef4444"/></g>' +
      '<!-- Front crisp snow-white cloud puffs -->' +
      '<path d="M-20 124 L-20 104 C20 84 78 88 112 106 C154 88 214 90 250 108 C294 88 354 90 390 108 C432 88 492 88 530 106 C568 88 620 90 660 106 L660 124 Z" fill="url(#nn69-c3)" stroke="#ffffff" stroke-width="1.8"/>' +
      '</svg>'
    );
  }

  function miniCloudGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 48 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn69-mr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn69-mc-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<rect x="11" y="13" width="26" height="20" rx="3" fill="url(#nn69-mr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="9" y="9" width="30" height="6.5" rx="2" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="21.5" y="9" width="5" height="24" fill="#fde047"/>' +
      '<rect x="11" y="20" width="26" height="4" fill="#fde047"/>' +
      '<path d="M24 9 C17 1 12 6 19 9 M24 9 C31 1 36 6 29 9" fill="none" stroke="#f5b400" stroke-width="2.2" stroke-linecap="round"/>' +
      '<path d="M10 43 C3 43 2 34 10 32 C12 26 22 25 27 29 C32 25 41 28 40 34 C46 35 45 43 38 43 Z" fill="url(#nn69-mc-' + uid + ')" stroke="#0ea5e9" stroke-width="1.2"/>' +
      '</svg>'
    );
  }

  function miniStarSvg() {
    return (
      '<svg viewBox="0 0 28 28" width="100%" height="100%" xmlns="' + NS + '">' +
      '<polygon points="14,2 17.5,10 26,10.8 19.5,16.5 21.5,25 14,20.5 6.5,25 8.5,16.5 2,10.8 10.5,10" fill="#fde047" stroke="#b45309" stroke-width="1.2" stroke-linejoin="round"/>' +
      '</svg>'
    );
  }

  function sparklesHtml() {
    var pts = [[4, 40, 14, -0.2], [10, 55, 10, -1.1], [6, 66, 8, -2.0], [13, 36, 8, -1.6], [93, 42, 14, -0.7], [88, 57, 10, -1.8], [95, 64, 9, -0.4], [86, 34, 8, -2.4]];
    var h = '';
    pts.forEach(function (p) {
      h += '<svg class="nn69-twk" style="left:' + p[0] + '%;top:' + p[1] + '%;width:' + p[2] + 'px;height:' + p[2] + 'px;--dl:' + p[3] + 's" viewBox="-10 -10 20 20">' +
        '<path d="M0-10 C1-3 3-1 10 0 C3 1 1 3 0 10 C-1 3-3 1-10 0 C-3-1-1-3 0-10Z" fill="#fffbe6"/></svg>';
    });
    return h;
  }

  function sleighSvg() {
    var deer = function (x) {
      return '<g transform="translate(' + x + ',6)"><path d="M0 14 C4 8 14 8 18 12 L22 6 L24 7 L21 14 L20 22 L18 22 L17 16 L6 16 L4 22 L2 22 L2 16 C0 16 -1 15 0 14Z" fill="#7c2d12"/>' +
        '<path d="M21 6 L19 0 M21 6 L24 1 M22 3 L25 2" stroke="#7c2d12" stroke-width="1.3" fill="none" stroke-linecap="round"/></g>';
    };
    return (
      '<svg viewBox="0 0 150 34" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M8 20 C30 12 52 12 74 18" stroke="#fde68a" stroke-width="1" fill="none" opacity="0.8"/>' +
      deer(0) + deer(28) +
      '<circle cx="23" cy="15" r="2" fill="#ef4444"/>' +
      '<path d="M84 10 L118 10 Q130 10 128 22 L90 22 Q82 22 84 10Z" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<path d="M80 26 L130 26 Q138 26 138 20" stroke="#f5b400" stroke-width="2.4" fill="none" stroke-linecap="round"/>' +
      '<rect x="96" y="2" width="12" height="9" rx="1.5" fill="#22c55e" stroke="#14532d" stroke-width="0.8"/><rect x="108" y="4" width="10" height="7" rx="1.5" fill="#fde047" stroke="#92400e" stroke-width="0.8"/>' +
      '<circle cx="122" cy="5" r="4.2" fill="#fbd1bc"/><path d="M117 4 Q122 -4 127 4Z" fill="#c8102e"/><path d="M118 7 Q122 12 126 7Z" fill="#ffffff"/>' +
      '<path class="nn69-twk" style="--dl:-0.5s" d="M142 6 l1.2 3.4 3.4 1.2 -3.4 1.2 -1.2 3.4 -1.2 -3.4 -3.4 -1.2 3.4 -1.2z" fill="#fff7cc"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn69-win-layer');
    layer.appendChild(el('div', 'nn69-top-clouds', topCloudsSvg()));
    layer.appendChild(el('div', 'nn69-bottom-clouds', bottomCloudsSvg()));
    layer.appendChild(el('div', 'nn69-sparkles', sparklesHtml()));
    layer.appendChild(el('div', 'nn69-sleigh nn69-mob-hide', sleighSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleIcon = el('span', 'nn69-title-cloudgift', miniCloudGiftSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleIcon.parentNode !== ct) ct.appendChild(titleIcon);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn69-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn69) return;
      card.dataset.nn69 = '1';
      card.appendChild(el('div', 'nn69-card-cloudgift', miniCloudGiftSvg('c' + idx)));
      card.appendChild(el('div', 'nn69-card-star', miniStarSvg()));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
