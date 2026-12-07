(function () {
  if (document.documentElement.classList.contains('nn55')) return;
  document.documentElement.classList.add('nn55');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Animated Popping Red Gift Box bursting golden stars, confetti & spiral curling ribbons
  function poppingGiftSvg(uid, variant, dur, dl) {
    var bodyFill = variant === 1 ? '#8b0d1f' : (variant === 2 ? '#fffdf9' : 'url(#nn55-r-' + uid + ')');
    var lidFill  = variant === 1 ? '#be123c' : (variant === 2 ? '#e11d2e' : '#ef4444');
    var ribFill  = variant === 2 ? '#c8102e' : 'url(#nn55-g-' + uid + ')';
    return (
      '<svg viewBox="0 0 116 116" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn55-r-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn55-g-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Bursting stars, spiral curling ribbons & sparkle confetti -->' +
      '<g class="nn55-burst" style="--d:' + dur + 's;--dl:' + dl + 's">' +
      '<!-- Spiral curling ribbons -->' +
      '<path d="M52 56 C40 42 26 42 24 28 C22 18 32 14 36 22" fill="none" stroke="#f5b400" stroke-width="3.2" stroke-linecap="round"/>' +
      '<path d="M64 56 C78 40 90 40 94 24 C96 14 86 12 82 20" fill="none" stroke="#ef4444" stroke-width="3.2" stroke-linecap="round"/>' +
      '<path d="M58 54 C54 34 62 24 58 10" fill="none" stroke="#fde047" stroke-width="2.6" stroke-linecap="round"/>' +
      '<!-- Golden burst stars -->' +
      '<path d="M58 6 L61 15 L70 18 L61 21 L58 30 L55 21 L46 18 L55 15 Z" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<path d="M36 24 L38 30 L44 32 L38 34 L36 40 L34 34 L28 32 L34 30 Z" fill="#fef08a" stroke="#d97706" stroke-width="0.9"/>' +
      '<path d="M82 26 L84 32 L90 34 L84 36 L82 42 L80 36 L74 34 L80 32 Z" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
      '<!-- Confetti dots -->' +
      '<circle cx="44" cy="14" r="3" fill="#ef4444"/><circle cx="74" cy="14" r="3" fill="#fde047"/>' +
      '<circle cx="22" cy="40" r="2.6" fill="#fde047"/><circle cx="94" cy="40" r="2.6" fill="#ef4444"/>' +
      '</g>' +

      '<!-- Soft cast shadow -->' +
      '<ellipse cx="58" cy="109" rx="38" ry="5" fill="#7f1d1d" opacity="0.22"/>' +
      '<!-- Gift Box Base -->' +
      '<rect x="24" y="60" width="68" height="47" rx="5.5" fill="' + bodyFill + '" stroke="#7f1d1d" stroke-width="1.8"/>' +
      (variant === 2 ? '<rect x="31" y="60" width="6" height="47" fill="#fca5a5" opacity="0.65"/><rect x="79" y="60" width="6" height="47" fill="#fca5a5" opacity="0.65"/>' : '') +
      '<rect x="24" y="60" width="68" height="7" fill="#580716" opacity="0.28"/>' +
      '<rect x="52" y="60" width="12" height="47" fill="' + ribFill + '"/>' +
      '<rect x="24" y="80" width="68" height="9" fill="' + ribFill + '"/>' +

      '<!-- Popping Hinged Gift Box Lid with Bow -->' +
      '<g class="nn55-lid" style="--d:' + dur + 's;--dl:' + dl + 's">' +
      '<rect x="19" y="48" width="78" height="15" rx="4.5" fill="' + lidFill + '" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="52" y="48" width="12" height="15" fill="' + ribFill + '"/>' +
      '<path d="M58 48 C40 31 28 40 46 48 Z" fill="' + ribFill + '" stroke="#92400e" stroke-width="1.1"/>' +
      '<path d="M58 48 C76 31 88 40 70 48 Z" fill="' + ribFill + '" stroke="#92400e" stroke-width="1.1"/>' +
      '<circle cx="58" cy="48" r="4.8" fill="#fef08a" stroke="#b45309" stroke-width="1.1"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // 1. Row of 4 popping red gift boxes along hero foot (tuned delays so 2 are wide open at t=2.6s!)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var row = el('div', 'nn55-hero-poprow');
    [
      { v: 0, d: 4.4, dl: -0.4 },
      { v: 2, d: 4.4, dl: -1.6 },
      { v: 1, d: 4.4, dl: -0.6 },
      { v: 0, d: 4.4, dl: -2.6, mobHide: true }
    ].forEach(function (b, i) {
      row.appendChild(el('div', 'nn55-pop-box' + (b.mobHide ? ' nn55-mob-hide' : ''), poppingGiftSvg('h' + i, b.v, b.d, b.dl)));
    });
    hero.appendChild(row);
  }

  // 2. Hero sky window (.m3h-win): 2 corner popping red boxes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn55-win-layer');
    var pL = el('div', 'nn55-win-pop', poppingGiftSvg('wl', 0, 4.4, -0.5));
    pL.style.left = '8px';
    var pR = el('div', 'nn55-win-pop', poppingGiftSvg('wr', 2, 4.4, -0.8));
    pR.style.right = '8px';
    layer.appendChild(pL);
    layer.appendChild(pR);
    win.appendChild(layer);
  }

  // 3. #cat-title mini popping gift box + MutationObserver
  var titlePop = el('span', 'nn55-title-pop', poppingGiftSvg('ttl', 0, 4.4, -0.5));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titlePop.parentNode !== ct) ct.appendChild(titlePop);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section backdrop + popping gift box
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn55-shop-layer');
    sl.appendChild(el('div', 'nn55-shop-pop', poppingGiftSvg('shop', 0, 4.4, -0.6)));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): animated popping gift box in top-right corner
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn55) return;
      card.dataset.nn55 = '1';
      card.appendChild(el('div', 'nn55-card-pop', poppingGiftSvg('c' + idx, idx % 3, 4.4, (-0.5 - (idx % 3) * 0.4).toFixed(2))));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
