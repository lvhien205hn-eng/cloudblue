(function () {
  if (document.documentElement.classList.contains('nn51')) return;
  document.documentElement.classList.add('nn51');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Grand Red-White Striped Hot Air Balloon carrying Waving Santa & overflowing red gifts
  function santaBalloonSvg(uid) {
    return (
      '<svg viewBox="0 0 164 232" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn51-br-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="44%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn51-gd-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn51-sk-' + uid + '" cx="40%" cy="38%" r="60%">' +
      '<stop offset="0%" stop-color="#ffe7db"/><stop offset="100%" stop-color="#f3b699"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Suspension ropes from balloon to wicker basket -->' +
      '<line x1="62" y1="138" x2="54" y2="178" stroke="#92400e" stroke-width="2"/>' +
      '<line x1="102" y1="138" x2="110" y2="178" stroke="#92400e" stroke-width="2"/>' +
      '<line x1="82" y1="138" x2="82" y2="176" stroke="#b45309" stroke-width="1.6"/>' +
      '<!-- Warm burner glow -->' +
      '<ellipse cx="82" cy="144" rx="10" ry="7" fill="#fde047" opacity="0.72"/>' +
      '<path d="M82 137 C86 142 86 147 82 149 C78 147 78 142 82 137 Z" fill="#f97316"/>' +

      '<!-- Balloon Envelope (Red-and-White Striped with Gold Decorative Band) -->' +
      '<path d="M82 8 C30 8 10 48 16 84 C22 114 54 128 62 139 L102 139 C110 128 142 114 148 84 C154 48 134 8 82 8 Z" fill="url(#nn51-br-' + uid + ')" stroke="#7f1d1d" stroke-width="2"/>' +
      '<!-- White curved vertical gores -->' +
      '<path d="M82 8 C60 22 52 84 68 139 L96 139 C112 84 104 22 82 8 Z" fill="#ffffff" opacity="0.94"/>' +
      '<path d="M82 8 C70 28 68 84 74 139 L90 139 C96 84 94 28 82 8 Z" fill="url(#nn51-br-' + uid + ')"/>' +
      '<path d="M36 28 C26 62 34 104 62 139 C46 106 42 64 56 18 Z" fill="#ffffff" opacity="0.78"/>' +
      '<path d="M128 28 C138 62 130 104 102 139 C118 106 122 64 108 18 Z" fill="#ffffff" opacity="0.78"/>' +
      '<!-- Horizontal metallic gold ribbon sash around balloon equator -->' +
      '<path d="M16 74 Q82 94 148 74 L147 85 Q82 105 17 85 Z" fill="url(#nn51-gd-' + uid + ')" stroke="#92400e" stroke-width="1"/>' +
      '<!-- Specular highlight -->' +
      '<ellipse cx="48" cy="44" rx="10" ry="18" fill="#ffffff" opacity="0.28" transform="rotate(18 48 44)"/>' +
      '<!-- Gold skirt rim -->' +
      '<rect x="60" y="135" width="44" height="7" rx="3" fill="url(#nn51-gd-' + uid + ')" stroke="#92400e" stroke-width="1"/>' +

      '<!-- Cute Santa Claus standing inside basket waving -->' +
      '<g transform="translate(52,134)">' +
      '<!-- Waving arm -->' +
      '<g class="nn51-santa-wave">' +
      '<path d="M44 38 C54 30 60 22 62 16" fill="none" stroke="#c8102e" stroke-width="8" stroke-linecap="round"/>' +
      '<circle cx="62" cy="15" r="4.5" fill="#ffffff"/><circle cx="64" cy="11" r="4" fill="#c8102e"/>' +
      '</g>' +
      '<!-- Torso -->' +
      '<ellipse cx="30" cy="44" rx="18" ry="14" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<!-- Head & Beard -->' +
      '<circle cx="30" cy="24" r="12" fill="url(#nn51-sk-' + uid + ')" stroke="#d99272" stroke-width="0.9"/>' +
      '<circle cx="26" cy="22" r="1.7" fill="#1e293b"/><circle cx="34" cy="22" r="1.7" fill="#1e293b"/>' +
      '<circle cx="22.5" cy="25.5" r="2.6" fill="#fb7185" opacity="0.55"/><circle cx="37.5" cy="25.5" r="2.6" fill="#fb7185" opacity="0.55"/>' +
      '<circle cx="30" cy="24.8" r="2.4" fill="#ef4444"/>' +
      '<path d="M17 26 C15 39 23 46 30 46 C37 46 45 39 43 26 C38 30 22 30 17 26 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<!-- Santa Hat -->' +
      '<path d="M18 17 C21 3 36 2 45 11 C39 12 37 15 38 18 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<rect x="17" y="15" width="24" height="5.5" rx="2.7" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="46" cy="12" r="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '</g>' +

      '<!-- Gift boxes overflowing out of the wicker basket -->' +
      '<rect x="46" y="164" width="20" height="18" rx="2.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<rect x="54" y="164" width="4" height="18" fill="#fde047"/>' +
      '<rect x="98" y="162" width="22" height="20" rx="2.5" fill="#ffffff" stroke="#c8102e" stroke-width="1.2"/>' +
      '<rect x="107" y="162" width="4" height="20" fill="#c8102e"/>' +
      '<rect x="98" y="170" width="22" height="4" fill="#c8102e"/>' +

      '<!-- Woven Wicker Basket with Hanging Red Gift Boxes -->' +
      '<path d="M48 178 L116 178 L110 212 C109 216 105 218 100 218 L64 218 C59 218 55 216 54 212 Z" fill="#b45309" stroke="#78350f" stroke-width="1.8"/>' +
      '<path d="M50 188 L114 188 M52 199 L112 199 M66 178 L68 218 M82 178 L82 218 M98 178 L96 218" stroke="#fde68a" stroke-width="1.3" opacity="0.55"/>' +
      '<rect x="45" y="175" width="74" height="7" rx="3.5" fill="#c8102e" stroke="#fde68a" stroke-width="1.2"/>' +
      '<!-- Mini red gifts hanging under basket rim -->' +
      '<g transform="translate(36,192)">' +
      '<rect x="0" y="0" width="18" height="16" rx="2.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<rect x="7.5" y="0" width="3" height="16" fill="#fde047"/><rect x="0" y="6.5" width="18" height="3" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(110,192)">' +
      '<rect x="0" y="0" width="18" height="16" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<rect x="7.5" y="0" width="3" height="16" fill="#fde047"/><rect x="0" y="6.5" width="18" height="3" fill="#fde047"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Smaller distant red-white striped gift balloon
  function miniBalloonSvg(uid) {
    return (
      '<svg viewBox="0 0 64 90" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn51-mb-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient></defs>' +
      '<line x1="25" y1="54" x2="24" y2="68" stroke="#92400e" stroke-width="1.4"/>' +
      '<line x1="39" y1="54" x2="40" y2="68" stroke="#92400e" stroke-width="1.4"/>' +
      '<path d="M32 4 C12 4 4 20 8 34 C11 46 22 51 25 55 L39 55 C42 51 53 46 56 34 C60 20 52 4 32 4 Z" fill="url(#nn51-mb-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<path d="M32 4 C24 12 21 34 27 55 L37 55 C43 34 40 12 32 4 Z" fill="#ffffff" opacity="0.92"/>' +
      '<path d="M32 4 C28 14 27 34 29.5 55 L34.5 55 C37 34 36 14 32 4 Z" fill="url(#nn51-mb-' + uid + ')"/>' +
      '<path d="M8 31 Q32 39 56 31" fill="none" stroke="#fde047" stroke-width="2.6"/>' +
      '<!-- Gift box basket -->' +
      '<rect x="21" y="67" width="22" height="18" rx="3" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="30" y="67" width="4" height="18" fill="#fde047"/>' +
      '<rect x="21" y="74" width="22" height="4" fill="#fde047"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Santa's big red-white striped hot air balloon + 3 smaller red balloons
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn51-win-layer');
    layer.appendChild(el('div', 'nn51-main-balloon', santaBalloonSvg('hero')));
    [
      { l: '6%',  t: '6%',  w: 62, h: 86, d: 4.8, dl: -0.4 },
      { l: '24%', t: '12%', w: 46, h: 64, d: 5.4, dl: -1.6, mobHide: true },
      { l: '8%',  t: '68%', w: 54, h: 76, d: 5.0, dl: -2.1 }
    ].forEach(function (b, i) {
      var n = el('div', 'nn51-mini-balloon' + (b.mobHide ? ' nn51-mob-hide' : ''), miniBalloonSvg('m' + i));
      n.style.left = b.l;
      n.style.top = b.t;
      n.style.width = b.w + 'px';
      n.style.height = b.h + 'px';
      n.style.setProperty('--d', b.d + 's');
      n.style.setProperty('--dl', b.dl + 's');
      layer.appendChild(n);
    });
    win.appendChild(layer);
  }

  // 2. #cat-title mini red balloon + MutationObserver
  var titleBal = el('span', 'nn51-title-bal', miniBalloonSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleBal.parentNode !== ct) ct.appendChild(titleBal);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section red festive sky + Santa balloon
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn51-shop-layer');
    var sb1 = el('div', 'nn51-shop-balloon', santaBalloonSvg('shop'));
    sb1.style.right = '14px';
    sb1.style.top = '82px';
    sb1.style.width = '106px';
    sb1.style.height = '150px';
    sb1.style.setProperty('--d', '5.2s');
    sb1.style.setProperty('--dl', '-1.2s');
    sl.appendChild(sb1);
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn51) return;
      card.dataset.nn51 = '1';
      var b = el('div', 'nn51-card-bal', miniBalloonSvg('c' + idx));
      b.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(b);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
