(function () {
  if (document.documentElement.classList.contains('nn62')) return;
  document.documentElement.classList.add('nn62');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Top cozy wall: frosty CloudBlue winter window (left) + pine wreath (center) + mantel shelf with steaming cocoa & gingerbread plate (right)
  function topWallSvg() {
    return (
      '<svg viewBox="0 0 640 104" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn62-wsky" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#0b1a3a"/><stop offset="100%" stop-color="#0ea5e9"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn62-wood-t" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#92400e"/><stop offset="100%" stop-color="#451a03"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Pine garland & berries draped along very top edge -->' +
      '<path d="M0 8 Q160 28 320 10 Q480 28 640 8" fill="none" stroke="#14532d" stroke-width="10" stroke-linecap="round"/>' +
      '<path d="M0 8 Q160 28 320 10 Q480 28 640 8" fill="none" stroke="#16a34a" stroke-width="5" stroke-dasharray="9 6" stroke-linecap="round"/>' +
      '<circle cx="145" cy="18" r="4" fill="#ef4444"/><circle cx="230" cy="17" r="4" fill="#fde047"/>' +
      '<circle cx="412" cy="17" r="4" fill="#fde047"/><circle cx="496" cy="18" r="4" fill="#ef4444"/>' +
      '<!-- Frosty CloudBlue Window (upper-left) -->' +
      '<g transform="translate(16,14)">' +
      '<rect x="2" y="2" width="106" height="80" rx="7" fill="url(#nn62-wsky)" stroke="#78350f" stroke-width="5.5"/>' +
      '<circle cx="80" cy="24" r="10" fill="#fef08a"/>' +
      '<circle cx="28" cy="22" r="2" fill="#ffffff"/><circle cx="50" cy="36" r="1.8" fill="#e0f2fe"/>' +
      '<path d="M5 68 Q30 60 55 68 Q80 74 105 66 L105 79 L5 79 Z" fill="#ffffff"/>' +
      '<line x1="55" y1="2" x2="55" y2="82" stroke="#78350f" stroke-width="4.2"/>' +
      '<line x1="2" y1="42" x2="108" y2="42" stroke="#78350f" stroke-width="4.2"/>' +
      '</g>' +
      '<!-- Pine Wreath with Red Bow (upper-center, clear above .m3h-logo) -->' +
      '<g transform="translate(274,16)">' +
      '<circle cx="46" cy="38" r="27" fill="none" stroke="#14532d" stroke-width="13"/>' +
      '<circle cx="46" cy="38" r="27" fill="none" stroke="#22c55e" stroke-width="5.5" stroke-dasharray="8 6"/>' +
      '<circle cx="28" cy="24" r="3.4" fill="#ef4444"/><circle cx="64" cy="24" r="3.4" fill="#ef4444"/>' +
      '<circle cx="23" cy="46" r="3.4" fill="#fde047"/><circle cx="69" cy="46" r="3.4" fill="#fde047"/>' +
      '<circle cx="46" cy="64" r="3.4" fill="#ef4444"/>' +
      '<path d="M46 13 C34 1 26 12 40 17 Z M46 13 C58 1 66 12 52 17 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<circle cx="46" cy="14" r="4" fill="#fde047"/>' +
      '</g>' +
      '<!-- Cozy Wooden Treat Shelf (upper-right) with Hot Cocoa Mug & Gingerbread Plate -->' +
      '<g transform="translate(422,18)">' +
      '<rect x="6" y="64" width="194" height="12" rx="4" fill="url(#nn62-wood-t)" stroke="#2e1005" stroke-width="1.5"/>' +
      '<!-- Steaming Hot Cocoa Mug -->' +
      '<g transform="translate(22,16)">' +
      '<path class="nn62-steam" style="--dl:-0.2s" d="M13 12 Q8 5 14 -2" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" opacity="0.82"/>' +
      '<path class="nn62-steam" style="--dl:-1.3s" d="M24 10 Q29 3 23 -4" fill="none" stroke="#fde68a" stroke-width="2.2" stroke-linecap="round" opacity="0.78"/>' +
      '<path d="M36 24 C45 24 45 38 36 38" fill="none" stroke="#e11d2e" stroke-width="4" stroke-linecap="round"/>' +
      '<rect x="4" y="18" width="33" height="30" rx="5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="4" y="29" width="33" height="6" fill="#fde047"/>' +
      '<ellipse cx="20.5" cy="19" rx="14.5" ry="3.8" fill="#451a03"/>' +
      '<rect x="11" y="14" width="7" height="5.5" rx="2" fill="#ffffff"/>' +
      '<rect x="21" y="13" width="7" height="5.5" rx="2" fill="#fffbeb"/>' +
      '</g>' +
      '<!-- Plate with 2 Cute Gingerbread Men -->' +
      '<g transform="translate(92,24)">' +
      '<ellipse cx="42" cy="39" rx="40" ry="7.5" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.4"/>' +
      '<g transform="translate(12,6)">' +
      '<circle cx="16" cy="9" r="7.5" fill="#b45309" stroke="#78350f" stroke-width="1.2"/>' +
      '<path d="M6 17 L26 17 L28 32 L20 32 L16 25 L12 32 L4 32 Z" fill="#b45309" stroke="#78350f" stroke-width="1.2"/>' +
      '<circle cx="13.5" cy="8" r="1.2" fill="#ffffff"/><circle cx="18.5" cy="8" r="1.2" fill="#ffffff"/>' +
      '<circle cx="16" cy="20" r="1.8" fill="#ef4444"/><circle cx="16" cy="25" r="1.8" fill="#22c55e"/>' +
      '</g>' +
      '<g transform="translate(42,10) scale(0.9)">' +
      '<circle cx="16" cy="9" r="7.5" fill="#c25e0c" stroke="#78350f" stroke-width="1.2"/>' +
      '<path d="M6 17 L26 17 L28 32 L20 32 L16 25 L12 32 L4 32 Z" fill="#c25e0c" stroke="#78350f" stroke-width="1.2"/>' +
      '<circle cx="13.5" cy="8" r="1.2" fill="#ffffff"/><circle cx="18.5" cy="8" r="1.2" fill="#ffffff"/>' +
      '<circle cx="16" cy="20" r="1.8" fill="#fde047"/><circle cx="16" cy="25" r="1.8" fill="#ef4444"/>' +
      '</g>' +
      '</g>' +
      '</g>' +
      '</svg>'
    );
  }

  // Full-width bottom hearth strip: Gifts (left) + 3 Plump Stuffed Stockings (center) + Red-Brick Roaring Fireplace (right)
  function bottomHearthSvg() {
    return (
      '<svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn62-fglow" cx="50%" cy="62%" r="54%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.98"/>' +
      '<stop offset="46%" stop-color="#fb923c" stop-opacity="0.58"/>' +
      '<stop offset="100%" stop-color="#ea580c" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn62-brick" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#b91c1c"/><stop offset="55%" stop-color="#991b1b"/><stop offset="100%" stop-color="#6b0f1a"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn62-wood" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#92400e"/><stop offset="50%" stop-color="#78350f"/><stop offset="100%" stop-color="#451a03"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn62-stkr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn62-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Warm wooden floor strip -->' +
      '<rect x="0" y="96" width="640" height="16" fill="#3b1708"/>' +
      '<!-- Brick Mantel Wall spanning center-right (y=18..112) -->' +
      '<rect x="176" y="18" width="452" height="94" rx="4" fill="url(#nn62-brick)" stroke="#450a0a" stroke-width="1.8"/>' +
      '<g stroke="#fecaca" stroke-width="1" opacity="0.28">' +
      '<line x1="176" y1="36" x2="628" y2="36"/><line x1="176" y1="54" x2="628" y2="54"/>' +
      '<line x1="176" y1="72" x2="628" y2="72"/><line x1="176" y1="90" x2="628" y2="90"/>' +
      '<line x1="230" y1="18" x2="230" y2="36"/><line x1="310" y1="18" x2="310" y2="36"/><line x1="390" y1="18" x2="390" y2="36"/>' +
      '<line x1="470" y1="18" x2="470" y2="36"/><line x1="560" y1="18" x2="560" y2="36"/>' +
      '<line x1="204" y1="54" x2="204" y2="72"/><line x1="360" y1="54" x2="360" y2="72"/><line x1="600" y1="54" x2="600" y2="72"/>' +
      '</g>' +
      '<!-- Thick Wooden Mantel Beam across hearth -->' +
      '<rect x="166" y="8" width="468" height="15" rx="5" fill="url(#nn62-wood)" stroke="#2e1005" stroke-width="1.6"/>' +
      '<rect x="172" y="11" width="456" height="3.5" rx="2" fill="#b45309" opacity="0.5"/>' +
      '<!-- Roaring Arched Fireplace on right side (x=420..606) -->' +
      '<path d="M430 112 L430 56 C430 28 594 28 594 56 L594 112 Z" fill="#18080c" stroke="#450a0a" stroke-width="2.5"/>' +
      '<circle class="nn62-fire-glow" cx="512" cy="84" r="66" fill="url(#nn62-fglow)"/>' +
      '<rect x="464" y="96" width="96" height="11" rx="5.5" fill="#5c2808" stroke="#2e1005" stroke-width="1.2" transform="rotate(-4 512 101)"/>' +
      '<rect x="468" y="97" width="88" height="10" rx="5" fill="#78350f" stroke="#2e1005" stroke-width="1.2" transform="rotate(5 512 102)"/>' +
      '<path class="nn62-fire-outer" d="M476 100 C472 72 490 60 498 42 C508 58 518 36 526 52 C538 60 550 74 546 100 Z" fill="#f97316"/>' +
      '<path class="nn62-fire-inner" d="M488 100 C486 78 500 68 512 54 C524 68 536 78 534 100 Z" fill="#fde047"/>' +
      '<ellipse cx="512" cy="96" rx="16" ry="7" fill="#fffbeb" opacity="0.88"/>' +
      '<!-- 3 Plump Red Stockings Hanging Clearly Along Center-Left Brick Wall (x=196..398) -->' +
      '<g transform="translate(198,22)">' +
      '<g class="nn62-stock-sway" style="--dl:-0.2s">' +
      '<path d="M26 12 L26 -4 C26 -11 38 -11 38 -4" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>' +
      '<path d="M26 12 L26 -4 C26 -11 38 -11 38 -4" fill="none" stroke="#e11d2e" stroke-width="5" stroke-dasharray="4 4" stroke-linecap="round"/>' +
      '<rect x="6" y="-4" width="18" height="15" rx="2" fill="#fde047" stroke="#b45309" stroke-width="1.1"/>' +
      '<rect x="13" y="-4" width="4" height="15" fill="#c8102e"/>' +
      '<path d="M8 10 L34 10 L34 40 C34 47 45 50 45 58 C45 66 31 68 20 62 C12 57 8 49 8 40 Z" fill="url(#nn62-stkr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="4" y="4" width="34" height="12" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<circle cx="21" cy="30" r="3.6" fill="#fde047"/>' +
      '</g></g>' +
      '<g transform="translate(274,22)">' +
      '<g class="nn62-stock-sway" style="--dl:-1.4s">' +
      '<rect x="12" y="-7" width="20" height="18" rx="2.5" fill="#16a34a" stroke="#14532d" stroke-width="1.2"/>' +
      '<rect x="20" y="-7" width="4.5" height="18" fill="#fde047"/>' +
      '<path d="M8 10 L34 10 L34 40 C34 47 45 50 45 58 C45 66 31 68 20 62 C12 57 8 49 8 40 Z" fill="url(#nn62-stkr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="4" y="4" width="34" height="12" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M13 28 L29 28 M13 36 L29 36" stroke="#fde68a" stroke-width="2.4" stroke-linecap="round"/>' +
      '</g></g>' +
      '<g transform="translate(350,22)">' +
      '<g class="nn62-stock-sway" style="--dl:-2.5s">' +
      '<path d="M12 12 L12 -4 C12 -11 0 -11 0 -4" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>' +
      '<path d="M12 12 L12 -4 C12 -11 0 -11 0 -4" fill="none" stroke="#e11d2e" stroke-width="5" stroke-dasharray="4 4" stroke-linecap="round"/>' +
      '<rect x="18" y="-4" width="17" height="15" rx="2" fill="#38bdf8" stroke="#0369a1" stroke-width="1.1"/>' +
      '<rect x="24.5" y="-4" width="4" height="15" fill="#fde047"/>' +
      '<path d="M8 10 L34 10 L34 40 C34 47 45 50 45 58 C45 66 31 68 20 62 C12 57 8 49 8 40 Z" fill="url(#nn62-stkr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="4" y="4" width="34" height="12" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<circle cx="21" cy="30" r="3.6" fill="#fde047"/>' +
      '</g></g>' +
      '<!-- Left Red & Green Gift Stack Beside Hearth -->' +
      '<g transform="translate(14,34)">' +
      '<rect x="4" y="18" width="68" height="54" rx="5" fill="url(#nn62-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="10" width="74" height="12" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="33" y="10" width="10" height="62" fill="#fde047"/>' +
      '<rect x="4" y="38" width="68" height="9" fill="#fde047"/>' +
      '<path d="M38 10 C25 -4 17 5 31 10 M38 10 C51 -4 59 5 45 10" fill="none" stroke="#f5b400" stroke-width="3.4" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(90,54)">' +
      '<rect x="3" y="14" width="56" height="42" rx="4.5" fill="#15803d" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="60" height="10" rx="3" fill="#16a34a" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="27" y="8" width="8" height="48" fill="#ef4444"/>' +
      '<rect x="3" y="30" width="56" height="7" fill="#ef4444"/>' +
      '<path d="M31 8 C21 -2 15 4 25 8 M31 8 C41 -2 47 4 37 8" fill="none" stroke="#fde047" stroke-width="2.8" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniStockingSvg(uid) {
    return (
      '<svg viewBox="0 0 42 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn62-ms-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="14" y="2" width="14" height="12" rx="2" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<rect x="19" y="2" width="3.5" height="12" fill="#c8102e"/>' +
      '<path d="M9 12 L29 12 L29 31 C29 36 37 38 37 43 C37 48 26 49 18 45 C12 42 9 37 9 31 Z" fill="url(#nn62-ms-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="6" y="7" width="26" height="9" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="19" cy="25" r="2.6" fill="#fde047"/>' +
      '</svg>'
    );
  }

  function miniCandyCaneSvg() {
    return (
      '<svg viewBox="0 0 30 42" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M18 38 L18 14 C18 6 6 6 6 14" fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round"/>' +
      '<path d="M18 38 L18 14 C18 6 6 6 6 14" fill="none" stroke="#e11d2e" stroke-width="6" stroke-dasharray="5 5" stroke-linecap="round"/>' +
      '<path d="M18 22 C12 18 10 23 15 24 Z M18 22 C24 18 26 23 21 24 Z" fill="#16a34a"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win cozy hearth
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn62-win-layer');
    layer.appendChild(el('div', 'nn62-top-wall', topWallSvg()));
    layer.appendChild(el('div', 'nn62-bottom-hearth', bottomHearthSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title mini stocking
  var titleStk = el('span', 'nn62-title-stocking', miniStockingSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleStk.parentNode !== ct) ct.appendChild(titleStk);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop warm glow
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn62-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn62) return;
      card.dataset.nn62 = '1';
      var st = el('div', 'nn62-card-stocking', miniStockingSvg('c' + idx));
      st.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(st);
      card.appendChild(el('div', 'nn62-card-candy', miniCandyCaneSvg()));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
