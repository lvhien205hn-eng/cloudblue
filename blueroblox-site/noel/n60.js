(function () {
  if (document.documentElement.classList.contains('nn60')) return;
  document.documentElement.classList.add('nn60');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function moonSleighSvg(uid) {
    return (
      '<svg viewBox="0 0 250 120" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn60-mn-' + uid + '" cx="42%" cy="38%" r="60%">' +
      '<stop offset="0%" stop-color="#fffbeb"/><stop offset="56%" stop-color="#fde047"/><stop offset="100%" stop-color="#f59e0b"/>' +
      '</radialGradient></defs>' +
      '<!-- Luminous warm gold full moon halo & disc -->' +
      '<circle cx="72" cy="58" r="52" fill="#fde047" opacity="0.22"/>' +
      '<circle cx="72" cy="58" r="42" fill="url(#nn60-mn-' + uid + ')" stroke="#fef9c3" stroke-width="1.6"/>' +
      '<circle cx="58" cy="44" r="6" fill="#f59e0b" opacity="0.28"/>' +
      '<circle cx="84" cy="68" r="8" fill="#f59e0b" opacity="0.22"/>' +
      '<!-- Crisp crimson-dark silhouette of Santa Sleigh & 3 Reindeer crossing the golden moon -->' +
      '<g class="nn60-sleigh-sil" fill="#580716">' +
      '<!-- Sleigh & Santa silhouette -->' +
      '<path d="M20 62 C24 72 30 78 42 78 L80 78 C90 78 96 70 96 62 C90 66 82 66 76 64 L72 70 L42 70 C36 70 30 64 26 58 Z"/>' +
      '<path d="M18 84 L88 84 C96 84 100 80 98 75" fill="none" stroke="#580716" stroke-width="2.6" stroke-linecap="round"/>' +
      '<circle cx="62" cy="54" r="6.5"/><path d="M56 50 C58 43 66 43 70 48 Z"/><circle cx="71" cy="48" r="2.2"/>' +
      '<ellipse cx="44" cy="58" rx="11" ry="9"/>' +
      '<!-- Reins -->' +
      '<path d="M72 58 Q112 64 186 48" fill="none" stroke="#580716" stroke-width="1.4"/>' +
      '<!-- 3 Prancing Reindeer Silhouettes -->' +
      '<g transform="translate(110,48) scale(0.68)"><ellipse cx="18" cy="18" rx="12" ry="6"/><path d="M26 14 L34 6 L39 9 L33 15 Z M10 22 L4 32 M14 22 L12 32 M24 22 L31 31 M28 20 L36 27 M32 7 L29 0 M34 7 L36 0" stroke="#580716" stroke-width="2.6" stroke-linecap="round"/></g>' +
      '<g transform="translate(148,42) scale(0.72)"><ellipse cx="18" cy="18" rx="12" ry="6"/><path d="M26 14 L34 6 L39 9 L33 15 Z M10 22 L4 32 M14 22 L12 32 M24 22 L31 31 M28 20 L36 27 M32 7 L29 0 M34 7 L36 0" stroke="#580716" stroke-width="2.6" stroke-linecap="round"/></g>' +
      '<g transform="translate(186,34) scale(0.76)"><ellipse cx="18" cy="18" rx="12" ry="6"/><path d="M26 14 L34 6 L39 9 L33 15 Z M10 22 L4 32 M14 22 L12 32 M24 22 L31 31 M28 20 L36 27 M32 7 L29 0 M34 7 L36 0" stroke="#580716" stroke-width="2.6" stroke-linecap="round"/><circle cx="39" cy="9" r="2.2" fill="#ef4444"/></g>' +
      '</g>' +
      '</svg>'
    );
  }

  function redGoldTreeSvg(uid) {
    return (
      '<svg viewBox="0 0 56 64" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn60-tr-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient></defs>' +
      '<rect x="24" y="48" width="8" height="10" rx="1.5" fill="#78350f"/>' +
      '<polygon points="28,10 10,32 46,32" fill="url(#nn60-tr-' + uid + ')" stroke="#fde68a" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<polygon points="28,22 7,44 49,44" fill="url(#nn60-tr-' + uid + ')" stroke="#fde68a" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<polygon points="28,32 4,52 52,52" fill="url(#nn60-tr-' + uid + ')" stroke="#fde68a" stroke-width="1.1" stroke-linejoin="round"/>' +
      '<path d="M16 28 Q28 34 40 28 M12 40 Q28 46 44 40" fill="none" stroke="#fde047" stroke-width="1.8" stroke-linecap="round"/>' +
      '<circle cx="22" cy="24" r="2.2" fill="#fef08a"/><circle cx="34" cy="36" r="2.2" fill="#fef08a"/><circle cx="20" cy="46" r="2.2" fill="#fef08a"/><circle cx="36" cy="47" r="2.2" fill="#fef08a"/>' +
      '<path d="M28 1 L30 7 L36 9 L30 11 L28 17 L26 11 L20 9 L26 7 Z" fill="#fde047" stroke="#b45309" stroke-width="0.8"/>' +
      '<!-- Mini red gift under tree -->' +
      '<rect x="34" y="51" width="14" height="11" rx="1.8" fill="#c8102e" stroke="#fde68a" stroke-width="1"/>' +
      '<rect x="40" y="51" width="2.4" height="11" fill="#fde047"/><rect x="34" y="55.5" width="14" height="2.2" fill="#fde047"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Deep crimson-plum night sky, golden moon + Santa sleigh silhouette, warm cottage & red-gold tree with gifts
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn60-win-layer');
    layer.appendChild(el('div', 'nn60-moon-sleigh', moonSleighSvg('hero')));

    // Twinkling golden stars across the crimson-plum night sky
    [
      [44, 10, 5, 2.6, -0.3], [56, 16, 4, 3.0, -1.2], [68, 9, 5.5, 2.8, -0.7],
      [82, 14, 4.5, 3.2, -1.8], [90, 26, 4, 2.5, -0.5], [34, 22, 3.5, 2.9, -1.4],
      [76, 32, 4, 3.1, -0.9], [10, 42, 4, 2.7, -1.6]
    ].forEach(function (st, i) {
      var sp = el('span', 'nn60-star' + (i >= 5 ? ' nn60-mob-hide' : ''));
      sp.style.left = st[0] + '%';
      sp.style.top = st[1] + '%';
      sp.style.width = st[2] + 'px';
      sp.style.height = st[2] + 'px';
      sp.style.setProperty('--d', st[3] + 's');
      sp.style.setProperty('--dl', st[4] + 's');
      layer.appendChild(sp);
    });

    // Cozy Snowy Village Cottage (left) + Radiant Red-and-Gold Christmas Tree & Red Gifts (right)
    layer.appendChild(el('div', 'nn60-village',
      '<svg viewBox="0 0 640 152" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn60-hill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fff1f2"/><stop offset="65%" stop-color="#fecdd3"/><stop offset="100%" stop-color="#fda4af"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn60-trh" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Snowy crimson-tinted winter hills -->' +
      '<path d="M0 152 L0 118 Q160 96 320 118 Q480 134 640 108 L640 152 Z" fill="url(#nn60-hill)"/>' +
      '<path d="M0 130 Q180 112 340 130 Q500 144 640 124 L640 152 L0 152 Z" fill="#ffffff" opacity="0.9"/>' +

      '<!-- Left Cozy Christmas Cottage with Glowing Golden Windows -->' +
      '<g transform="translate(22,36)">' +
      '<!-- Brick chimney & snow puff -->' +
      '<rect x="74" y="8" width="16" height="32" rx="2" fill="#8b0d1f" stroke="#580716" stroke-width="1.4"/>' +
      '<circle cx="82" cy="2" r="5" fill="#ffffff" opacity="0.72"/><circle cx="90" cy="-4" r="4" fill="#ffffff" opacity="0.55"/>' +
      '<!-- Cottage walls -->' +
      '<rect x="16" y="44" width="84" height="54" rx="4" fill="#9f1239" stroke="#580716" stroke-width="1.6"/>' +
      '<!-- Snow-covered sloped roof -->' +
      '<polygon points="4,48 58,10 112,48" fill="#c8102e" stroke="#580716" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M2 48 L58 8 L114 48 Q94 56 76 46 Q58 56 40 46 Q20 56 2 48 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '<!-- Warm glowing golden cottage windows & door -->' +
      '<g class="nn60-win-glow">' +
      '<rect x="26" y="58" width="22" height="22" rx="3" fill="#fef08a" stroke="#78350f" stroke-width="1.6"/>' +
      '<line x1="37" y1="58" x2="37" y2="80" stroke="#78350f" stroke-width="1.5"/>' +
      '<line x1="26" y1="69" x2="48" y2="69" stroke="#78350f" stroke-width="1.5"/>' +
      '<rect x="68" y="58" width="22" height="22" rx="3" fill="#fef08a" stroke="#78350f" stroke-width="1.6"/>' +
      '<line x1="79" y1="58" x2="79" y2="80" stroke="#78350f" stroke-width="1.5"/>' +
      '<line x1="68" y1="69" x2="90" y2="69" stroke="#78350f" stroke-width="1.5"/>' +
      '</g>' +
      '<rect x="52" y="72" width="12" height="26" rx="2" fill="#78350f" stroke="#fde68a" stroke-width="1.2"/>' +
      '<circle cx="58" cy="80" r="3" fill="#15803d"/>' +
      '</g>' +

      '<!-- Right Radiant Red-and-Gold Christmas Tree with Star Topper & Red Gifts Underneath -->' +
      '<g transform="translate(492,6)">' +
      '<rect x="54" y="106" width="16" height="22" rx="2" fill="#78350f"/>' +
      '<polygon points="62,18 28,62 96,62" fill="url(#nn60-trh)" stroke="#fde68a" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="62,42 18,88 106,88" fill="url(#nn60-trh)" stroke="#fde68a" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="62,64 10,112 114,112" fill="url(#nn60-trh)" stroke="#fde68a" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<!-- Golden tree garland & glowing bulbs -->' +
      '<path d="M36 52 Q62 64 88 52 M28 76 Q62 90 96 76 M20 100 Q62 114 104 100" fill="none" stroke="#fde047" stroke-width="2.4" stroke-linecap="round"/>' +
      '<g fill="#fef08a"><circle cx="48" cy="48" r="3.2"/><circle cx="74" cy="54" r="3.2"/><circle cx="42" cy="74" r="3.4"/><circle cx="78" cy="80" r="3.4"/><circle cx="34" cy="98" r="3.4"/><circle cx="64" cy="104" r="3.4"/><circle cx="90" cy="98" r="3.4"/></g>' +
      '<!-- Shining Golden Star Topper -->' +
      '<path d="M62 2 L65.5 12 L76 15.5 L65.5 19 L62 29 L58.5 19 L48 15.5 L58.5 12 Z" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<!-- Red Gift Boxes piled under the Christmas Tree -->' +
      '<rect x="14" y="106" width="32" height="26" rx="3.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="27" y="106" width="6" height="26" fill="#fde047"/><rect x="14" y="116" width="32" height="5" fill="#fde047"/>' +
      '<rect x="76" y="108" width="30" height="24" rx="3.5" fill="#ffffff" stroke="#c8102e" stroke-width="1.4"/>' +
      '<rect x="88" y="108" width="6" height="24" fill="#c8102e"/><rect x="76" y="117" width="30" height="5" fill="#c8102e"/>' +
      '<rect x="46" y="112" width="28" height="22" rx="3" fill="#8b0d1f" stroke="#580716" stroke-width="1.3"/>' +
      '<rect x="57" y="112" width="5.5" height="22" fill="#f5b400"/><rect x="46" y="121" width="28" height="4.5" fill="#f5b400"/>' +
      '</g>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 2. #cat-title mini red-gold tree & gift icon + MutationObserver
  var titleNight = el('span', 'nn60-title-night', redGoldTreeSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleNight.parentNode !== ct) ct.appendChild(titleNight);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section crimson-plum night accent + moon sleigh
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn60-shop-layer');
    sl.appendChild(el('div', 'nn60-shop-moon', moonSleighSvg('shop')));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article): mini red-gold Christmas tree & golden crescent moon
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn60) return;
      card.dataset.nn60 = '1';
      card.appendChild(el('div', 'nn60-card-tree', redGoldTreeSvg('c' + idx)));
      card.appendChild(el('div', 'nn60-card-moon',
        '<svg viewBox="0 0 28 28" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M18 4 A10 10 0 1 0 24 19 A8 8 0 1 1 18 4 Z" fill="#fde047" stroke="#d97706" stroke-width="1"/>' +
        '<circle cx="20" cy="9" r="1.8" fill="#fef08a"/>' +
        '</svg>'
      ));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
