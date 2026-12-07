(function () {
  if (document.documentElement.classList.contains('nn56')) return;
  document.documentElement.classList.add('nn56');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function grandBowSvg(uid) {
    return (
      '<svg viewBox="0 0 124 82" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn56-rb-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="44%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn56-gb-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M54 34 C40 50 30 64 24 78 L38 70 L46 79 C52 64 56 48 60 36 Z" fill="url(#nn56-rb-' + uid + ')" stroke="url(#nn56-gb-' + uid + ')" stroke-width="1.6"/>' +
      '<path d="M70 34 C84 50 94 64 100 78 L86 70 L78 79 C72 64 68 48 64 36 Z" fill="url(#nn56-rb-' + uid + ')" stroke="url(#nn56-gb-' + uid + ')" stroke-width="1.6"/>' +
      '<path d="M56 32 C26 8 4 14 10 32 C16 48 42 42 58 34 Z" fill="url(#nn56-rb-' + uid + ')" stroke="url(#nn56-gb-' + uid + ')" stroke-width="2"/>' +
      '<path d="M68 32 C98 8 120 14 114 32 C108 48 82 42 66 34 Z" fill="url(#nn56-rb-' + uid + ')" stroke="url(#nn56-gb-' + uid + ')" stroke-width="2"/>' +
      '<rect x="52" y="23" width="20" height="19" rx="7" fill="url(#nn56-rb-' + uid + ')" stroke="url(#nn56-gb-' + uid + ')" stroke-width="2"/>' +
      '<circle cx="62" cy="32.5" r="3.5" fill="#fde047"/>' +
      '</svg>'
    );
  }

  function miniWreathSvg(uid) {
    var leaves = '';
    for (var i = 0; i < 12; i++) {
      var ang = i * 30;
      var col = i % 2 === 0 ? '#15803d' : '#14532d';
      leaves += '<ellipse cx="26" cy="9" rx="5.5" ry="2.8" fill="' + col + '" stroke="#052e16" stroke-width="0.6" transform="rotate(' + ang + ' 26 26)"/>';
    }
    var berries = '';
    var bAngs = [15, 75, 135, 195, 255, 315];
    for (var j = 0; j < bAngs.length; j++) {
      var rad = (bAngs[j] * Math.PI) / 180;
      var bx = 26 + Math.cos(rad) * 16.5;
      var by = 26 + Math.sin(rad) * 16.5;
      berries +=
        '<circle cx="' + bx.toFixed(1) + '" cy="' + by.toFixed(1) + '" r="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="0.6"/>' +
        '<circle cx="' + (bx - 0.8).toFixed(1) + '" cy="' + (by - 0.8).toFixed(1) + '" r="0.9" fill="#fecaca"/>';
    }
    return (
      '<svg viewBox="0 0 52 54" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="26" cy="26" r="16.5" fill="none" stroke="#166534" stroke-width="8"/>' +
      leaves + berries +
      '<!-- Crisp red satin bow atop mini wreath -->' +
      '<path d="M26 11 C17 2 11 8 19 13 Z M26 11 C35 2 41 8 33 13 Z" fill="#e11d2e" stroke="#fde68a" stroke-width="1"/>' +
      '<path d="M24 13 L19 22 L23 20 L25 23 Z M28 13 L33 22 L29 20 L27 23 Z" fill="#c8102e"/>' +
      '<circle cx="26" cy="11.5" r="2.8" fill="#fde047" stroke="#92400e" stroke-width="0.8"/>' +
      '</svg>'
    );
  }

  function frameWreathSvg() {
    var berries = '';
    var pts = [
      [54, 18], [136, 20], [218, 18], [422, 18], [504, 20], [586, 18],
      [20, 88], [18, 174], [20, 260], [22, 340],
      [620, 88], [622, 174], [620, 260], [618, 340],
      [88, 384], [190, 382], [320, 384], [450, 382], [552, 384]
    ];
    for (var i = 0; i < pts.length; i++) {
      var x = pts[i][0], y = pts[i][1];
      berries +=
        '<circle cx="' + x + '" cy="' + y + '" r="5.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
        '<circle cx="' + (x + 7) + '" cy="' + (y + 3) + '" r="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="0.9"/>' +
        '<circle cx="' + (x - 5) + '" cy="' + (y + 4) + '" r="4.2" fill="#ef4444" stroke="#7f1d1d" stroke-width="0.9"/>' +
        '<circle cx="' + (x - 1.5) + '" cy="' + (y - 1.5) + '" r="1.5" fill="#fecaca"/>';
    }
    return (
      '<svg viewBox="0 0 640 400" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Lush evergreen perimeter wreath framing all 4 edges of .m3h-win -->' +
      '<rect x="6" y="6" width="628" height="388" rx="22" fill="none" stroke="#14532d" stroke-width="26"/>' +
      '<rect x="10" y="10" width="620" height="380" rx="20" fill="none" stroke="#15803d" stroke-width="16" stroke-dasharray="22 10"/>' +
      '<rect x="14" y="14" width="612" height="372" rx="18" fill="none" stroke="#22c55e" stroke-width="5" stroke-dasharray="10 14" opacity="0.65"/>' +
      '<!-- Golden spiral ribbon woven through the evergreen wreath -->' +
      '<rect x="12" y="12" width="616" height="376" rx="19" fill="none" stroke="#fde047" stroke-width="2.4" stroke-dasharray="14 24" opacity="0.88"/>' +
      berries +
      '</svg>'
    );
  }

  function shopGarlandSvg() {
    var berries = '';
    var bows = '';
    for (var x = 58; x <= 1020; x += 96) {
      var y = (x / 96) % 2 === 0 ? 22 : 30;
      berries +=
        '<circle cx="' + x + '" cy="' + y + '" r="5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="0.9"/>' +
        '<circle cx="' + (x + 6) + '" cy="' + (y + 3) + '" r="4" fill="#c8102e"/>' +
        '<circle cx="' + (x - 5) + '" cy="' + (y + 3) + '" r="3.8" fill="#ef4444"/>';
    }
    [160, 520, 880].forEach(function (bx) {
      bows +=
        '<g transform="translate(' + (bx - 22) + ',2)">' +
        '<path d="M22 14 C10 2 2 8 12 16 Z M22 14 C34 2 42 8 32 16 Z" fill="#e11d2e" stroke="#fde68a" stroke-width="1.2"/>' +
        '<path d="M19 16 L13 30 L18 26 L21 31 Z M25 16 L31 30 L26 26 L23 31 Z" fill="#c8102e"/>' +
        '<circle cx="22" cy="14" r="3.5" fill="#fde047" stroke="#92400e" stroke-width="0.9"/>' +
        '</g>';
    });
    return (
      '<svg viewBox="0 0 1080 54" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 12 Q90 42 180 14 Q270 42 360 14 Q450 42 540 14 Q630 42 720 14 Q810 42 900 14 Q990 42 1080 12" fill="none" stroke="#14532d" stroke-width="22" stroke-linecap="round"/>' +
      '<path d="M0 12 Q90 42 180 14 Q270 42 360 14 Q450 42 540 14 Q630 42 720 14 Q810 42 900 14 Q990 42 1080 12" fill="none" stroke="#16a34a" stroke-width="11" stroke-dasharray="16 10" stroke-linecap="round"/>' +
      '<path d="M0 12 Q90 42 180 14 Q270 42 360 14 Q450 42 540 14 Q630 42 720 14 Q810 42 900 14 Q990 42 1080 12" fill="none" stroke="#fde047" stroke-width="2" stroke-dasharray="10 18" opacity="0.88"/>' +
      berries + bows +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): lush evergreen & red berry wreath + grand top bow + corner gift
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn56-win-layer');
    layer.appendChild(el('div', 'nn56-win-wreath', frameWreathSvg()));
    layer.appendChild(el('div', 'nn56-win-bow', grandBowSvg('hero')));
    layer.appendChild(el('div', 'nn56-win-gift',
      '<svg viewBox="0 0 68 68" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="10" y="24" width="48" height="36" rx="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="7" y="16" width="54" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="30" y="16" width="8" height="44" fill="#fde047"/><rect x="10" y="38" width="48" height="7" fill="#fde047"/>' +
      '<path d="M34 16 C23 5 16 11 27 16 Z M34 16 C45 5 52 11 41 16 Z" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 2. #cat-title mini holly wreath + MutationObserver
  var titleWreath = el('span', 'nn56-title-wreath', miniWreathSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleWreath.parentNode !== ct) ct.appendChild(titleWreath);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section evergreen & red berry garland across top rim
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn56-shop-layer');
    sl.appendChild(el('div', 'nn56-shop-garland', shopGarlandSvg()));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article): mini evergreen wreath with red berries & red bow
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn56) return;
      card.dataset.nn56 = '1';
      var w = el('div', 'nn56-card-wreath', miniWreathSvg('c' + idx));
      w.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(w);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
