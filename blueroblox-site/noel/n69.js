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
      '<svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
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
      '</defs>' +
      '<!-- Dainty LED wire draped between top clouds -->' +
      '<path d="M134 52 Q264 78 398 54" fill="none" stroke="#e0f2fe" stroke-width="1.8" opacity="0.85"/>' +
      '<g class="nn69-led-a"><circle cx="186" cy="62" r="3.6" fill="#fde047"/><circle cx="268" cy="68" r="3.6" fill="#ef4444"/><circle cx="348" cy="62" r="3.6" fill="#fde047"/></g>' +
      '<g class="nn69-led-b"><circle cx="228" cy="66" r="3.6" fill="#ef4444"/><circle cx="308" cy="66" r="3.6" fill="#22c55e"/></g>' +
      '<!-- Hanging golden stars -->' +
      '<g class="nn69-star-bob" style="--dl:-0.2s">' +
      '<line x1="210" y1="0" x2="210" y2="30" stroke="#fde68a" stroke-width="1.4"/>' +
      '<polygon points="210,20 213,28 222,28.5 215,33.5 217.5,42 210,37 202.5,42 205,33.5 198,28.5 207,28" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
      '</g>' +
      '<g class="nn69-star-bob" style="--dl:-1.4s">' +
      '<line x1="336" y1="0" x2="336" y2="24" stroke="#fde68a" stroke-width="1.4"/>' +
      '<polygon points="336,15 338.5,22 346,22.5 340,27 342,34 336,30 330,34 332,27 326,22.5 333.5,22" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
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

  // 1. Hero .m3h-win
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn69-win-layer');
    layer.appendChild(el('div', 'nn69-top-clouds', topCloudsSvg()));
    layer.appendChild(el('div', 'nn69-bottom-clouds', bottomCloudsSvg()));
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
