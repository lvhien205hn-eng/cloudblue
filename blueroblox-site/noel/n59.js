(function () {
  if (document.documentElement.classList.contains('nn59')) return;
  document.documentElement.classList.add('nn59');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function satinBowSvg(uid) {
    return (
      '<svg viewBox="0 0 136 132" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn59-r-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="42%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn59-g-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M72 64 C62 88 54 106 48 124 L62 115 L70 126 C74 106 78 86 80 68 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="1.8"/>' +
      '<path d="M84 62 C98 82 110 98 126 108 L112 112 L116 124 C98 110 86 90 76 68 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="1.8"/>' +
      '<path d="M76 58 C46 34 22 14 34 4 C48 -4 72 24 80 54 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="2"/>' +
      '<path d="M82 58 C94 24 114 6 126 18 C136 28 112 52 84 60 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="2"/>' +
      '<path d="M74 62 C38 58 14 72 24 90 C34 106 66 86 78 66 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="2.2"/>' +
      '<path d="M84 62 C108 46 134 52 132 70 C130 86 102 80 82 66 Z" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="2.2"/>' +
      '<rect x="68" y="49" width="22" height="20" rx="8" fill="url(#nn59-r-' + uid + ')" stroke="url(#nn59-g-' + uid + ')" stroke-width="2.4"/>' +
      '<circle cx="79" cy="59" r="3.8" fill="#fde047"/>' +
      '</svg>'
    );
  }

  // 1. Fixed Vertical Wavy Red Satin Ribbon flowing down the right edge of the page with hanging gift tags
  if (!document.getElementById('nx-n59-ribbon')) {
    var rib = el('div', 'nn59-page-ribbon',
      '<svg viewBox="0 0 60 720" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn59-sat" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#8b0d1f"/><stop offset="30%" stop-color="#c8102e"/><stop offset="54%" stop-color="#f87171"/><stop offset="78%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient></defs>' +
      '<!-- Graceful wavy vertical satin ribbon -->' +
      '<path d="M36 0 C18 90 48 180 32 270 C16 360 48 450 32 540 C18 630 44 680 34 720 L52 720 C60 680 38 630 50 540 C64 450 34 360 50 270 C64 180 36 90 52 0 Z" fill="url(#nn59-sat)" stroke="#fde68a" stroke-width="2"/>' +
      '<path d="M44 0 C26 90 56 180 40 270 C24 360 56 450 40 540 C26 630 52 680 42 720" fill="none" stroke="#fef08a" stroke-width="1.2" stroke-dasharray="10 8" opacity="0.82"/>' +
      '<!-- Hanging red & gold gift tags suspended along the wavy ribbon -->' +
      '<g class="nn59-rib-tag" style="--d:3.6s;--dl:-0.2s">' +
      '<line x1="30" y1="126" x2="20" y2="146" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M12 146 L28 146 L32 154 L32 178 C32 181 29 183 26 183 L14 183 C11 183 8 181 8 178 L8 154 Z" fill="#c8102e" stroke="#fde68a" stroke-width="1.5"/>' +
      '<circle cx="20" cy="152" r="2.2" fill="#fde047"/><rect x="14" y="162" width="12" height="11" rx="1.5" fill="#fde047"/><rect x="19" y="162" width="2" height="11" fill="#c8102e"/>' +
      '</g>' +
      '<g class="nn59-rib-tag nn59-mob-hide" style="--d:4.0s;--dl:-1.2s">' +
      '<line x1="34" y1="336" x2="22" y2="356" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M14 356 L30 356 L34 364 L34 388 C34 391 31 393 28 393 L16 393 C13 393 10 391 10 388 L10 364 Z" fill="#fef08a" stroke="#c8102e" stroke-width="1.5"/>' +
      '<circle cx="22" cy="362" r="2.2" fill="#c8102e"/><path d="M22 370 L24 375 L29 377 L24 379 L22 384 L20 379 L15 377 L20 375 Z" fill="#c8102e"/>' +
      '</g>' +
      '<g class="nn59-rib-tag" style="--d:3.8s;--dl:-0.7s">' +
      '<line x1="30" y1="538" x2="20" y2="558" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M12 558 L28 558 L32 566 L32 590 C32 593 29 595 26 595 L14 595 C11 595 8 593 8 590 L8 566 Z" fill="#c8102e" stroke="#fde68a" stroke-width="1.5"/>' +
      '<circle cx="20" cy="564" r="2.2" fill="#fde047"/><rect x="14" y="574" width="12" height="11" rx="1.5" fill="#fde047"/><rect x="19" y="574" width="2" height="11" fill="#c8102e"/>' +
      '</g>' +
      '</svg>'
    );
    rib.id = 'nx-n59-ribbon';
    document.body.appendChild(rib);
  }

  // 2. Hero sky window (.m3h-win): right crimson satin sash + grand sculpted bow + corner gifts
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn59-win-layer');
    layer.appendChild(el('div', 'nn59-win-sash'));
    layer.appendChild(el('div', 'nn59-win-bow', satinBowSvg('hero')));
    layer.appendChild(el('div', 'nn59-win-gifts',
      '<svg viewBox="0 0 120 76" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="22" width="52" height="44" rx="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="3" y="15" width="58" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="28" y="15" width="8" height="51" fill="#fde047"/><rect x="6" y="39" width="52" height="7" fill="#fde047"/>' +
      '<rect x="64" y="34" width="44" height="32" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.4"/>' +
      '<rect x="61" y="28" width="50" height="8.5" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="82" y="28" width="8" height="38" fill="#c8102e"/><rect x="64" y="45" width="44" height="6" fill="#c8102e"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. #cat-title mini red satin bow + MutationObserver
  var titleBow = el('span', 'nn59-title-bow', satinBowSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleBow.parentNode !== ct) ct.appendChild(titleBow);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section backdrop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn59-shop-layer'), shop.firstChild);
  }

  // 5. Product cards (#grid > article): sculpted red satin bow at top-right corner
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn59) return;
      card.dataset.nn59 = '1';
      var b = el('div', 'nn59-card-bow', satinBowSvg('c' + idx));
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
