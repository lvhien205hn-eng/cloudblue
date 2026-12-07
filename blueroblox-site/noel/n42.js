(function () {
  if (document.documentElement.classList.contains('nn42')) return;
  document.documentElement.classList.add('nn42');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Reusable detailed 3D gift box markup inside any SVG coordinate system
  function boxMarkup(x, y, w, h, styleType, rot, dl) {
    var lidH = Math.max(9, Math.round(h * 0.24));
    var ribW = Math.max(7, Math.round(w * 0.16));
    var cx = x + w / 2;
    var fillBody = styleType === 'wine' ? 'url(#nn42-wine)' : (styleType === 'stripe' ? '#fffdf9' : 'url(#nn42-red)');
    var fillLid  = styleType === 'wine' ? '#9f1239' : (styleType === 'stripe' ? '#e11d2e' : 'url(#nn42-redl)');
    var ribCol   = styleType === 'stripe' ? '#c8102e' : 'url(#nn42-gold)';
    var strokeC  = styleType === 'wine' ? '#580716' : '#7f1d1d';
    var stripes  = '';
    if (styleType === 'stripe') {
      for (var sx = x + 6; sx < x + w - 4; sx += 11) {
        stripes += '<rect x="' + sx + '" y="' + (y + lidH) + '" width="4.5" height="' + (h - lidH) + '" fill="#ef4444" opacity="0.34"/>';
      }
    }
    var gOpen = rot ? '<g transform="rotate(' + rot + ' ' + cx + ' ' + (y + h) + ')">' : '<g>';
    return (
      gOpen +
      '<rect x="' + (x + 2) + '" y="' + (y + lidH) + '" width="' + (w - 4) + '" height="' + (h - lidH) + '" rx="4" fill="' + fillBody + '" stroke="' + strokeC + '" stroke-width="1.4"/>' +
      stripes +
      '<rect x="' + (x + 2) + '" y="' + (y + lidH) + '" width="' + (w - 4) + '" height="5" fill="#450a0a" opacity="0.24"/>' +
      '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + lidH + '" rx="3.5" fill="' + fillLid + '" stroke="' + strokeC + '" stroke-width="1.4"/>' +
      '<!-- Specular highlight on lid -->' +
      '<line x1="' + (x + 6) + '" y1="' + (y + 3) + '" x2="' + (x + w * 0.38) + '" y2="' + (y + 3) + '" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" opacity="0.5"/>' +
      '<!-- Vertical & Horizontal Ribbons -->' +
      '<rect x="' + (cx - ribW / 2) + '" y="' + y + '" width="' + ribW + '" height="' + h + '" fill="' + ribCol + '"/>' +
      '<rect x="' + (x + 2) + '" y="' + (y + lidH + (h - lidH) * 0.44) + '" width="' + (w - 4) + '" height="' + Math.max(5, ribW * 0.72) + '" fill="' + ribCol + '"/>' +
      '<!-- Sculpted Ribbon Bow -->' +
      '<g class="nn42-bow-pulse" style="--dl:' + (dl || '0s') + '">' +
      '<path d="M' + cx + ' ' + y + ' C' + (cx - w * 0.3) + ' ' + (y - 16) + ' ' + (cx - w * 0.42) + ' ' + (y - 2) + ' ' + (cx - 6) + ' ' + y + ' Z" fill="' + ribCol + '" stroke="#92400e" stroke-width="1"/>' +
      '<path d="M' + cx + ' ' + y + ' C' + (cx + w * 0.3) + ' ' + (y - 16) + ' ' + (cx + w * 0.42) + ' ' + (y - 2) + ' ' + (cx + 6) + ' ' + y + ' Z" fill="' + ribCol + '" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="' + cx + '" cy="' + y + '" r="' + Math.max(3.2, ribW * 0.46) + '" fill="#fef08a" stroke="#b45309" stroke-width="1.1"/>' +
      '</g></g>'
    );
  }

  function sharedDefs(prefix) {
    return (
      '<defs>' +
      '<linearGradient id="' + prefix + '-red" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="' + prefix + '-redl" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="100%" stop-color="#c8102e"/>' +
      '</linearGradient>' +
      '<linearGradient id="' + prefix + '-wine" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#be123c"/><stop offset="52%" stop-color="#8b0d1f"/><stop offset="100%" stop-color="#580716"/>' +
      '</linearGradient>' +
      '<linearGradient id="' + prefix + '-gold" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="48%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>'
    );
  }

  // Gradient dùng chung: khai báo MỘT lần (tránh id trùng khi chèn vào nhiều thẻ)
  var defsHost = el('div', 'nn42-defs', '<svg width="0" height="0" focusable="false" xmlns="' + NS + '">' + sharedDefs('nn42') + '</svg>');
  defsHost.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
  document.body.appendChild(defsHost);

  function singleCardGiftSvg(uid, variant) {
    var st = variant === 0 ? 'red' : (variant === 1 ? 'wine' : 'stripe');
    return (
      '<svg viewBox="0 0 56 58" width="100%" height="100%" xmlns="' + NS + '">' +
      
      '<ellipse cx="28" cy="54" rx="20" ry="3.5" fill="#7f1d1d" opacity="0.22"/>' +
      boxMarkup(6, 17, 44, 36, st, 0, (-variant * 0.7).toFixed(2) + 's') +
      '</svg>'
    );
  }

  // 1. Grand Mountain of Red Gifts along the foot of hero section (.m3h)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var mtn = el('div', 'nn42-gift-mountain',
      '<svg viewBox="0 0 1160 118" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      
      '<!-- Soft snowy-red base shadow strip -->' +
      '<ellipse cx="580" cy="113" rx="570" ry="11" fill="#8b0d1f" opacity="0.18"/>' +
      '<path d="M0 118 Q180 100 360 110 Q580 96 800 110 Q980 100 1160 118 Z" fill="#fff5f5" opacity="0.9"/>' +
      '<!-- Back row taller stacked boxes -->' +
      boxMarkup(18,  44, 68, 70, 'wine', -3, '-0.2s') +
      boxMarkup(146, 36, 76, 78, 'red', 2, '-0.8s') +
      boxMarkup(282, 48, 66, 66, 'stripe', -2, '-1.4s') +
      boxMarkup(416, 38, 78, 76, 'wine', 1, '-0.5s') +
      boxMarkup(542, 24, 86, 90, 'red', 0, '-1.1s') +
      boxMarkup(668, 40, 74, 74, 'stripe', -2, '-1.7s') +
      boxMarkup(804, 36, 78, 78, 'wine', 2, '-0.3s') +
      boxMarkup(934, 46, 70, 68, 'red', -2, '-0.9s') +
      boxMarkup(1058, 40, 78, 74, 'wine', 3, '-1.5s') +
      '<!-- Front row layered overlapping red & white-striped boxes -->' +
      boxMarkup(74,  62, 74, 54, 'stripe', 0, '-0.4s') +
      boxMarkup(206, 56, 82, 60, 'wine', -1, '-1.2s') +
      boxMarkup(336, 64, 78, 52, 'red', 2, '-0.7s') +
      boxMarkup(474, 58, 82, 58, 'stripe', -2, '-1.6s') +
      boxMarkup(596, 54, 84, 62, 'wine', 1, '-0.1s') +
      boxMarkup(730, 62, 80, 54, 'red', -1, '-1.0s') +
      boxMarkup(866, 56, 76, 60, 'stripe', 2, '-1.8s') +
      boxMarkup(992, 62, 74, 54, 'red', -1, '-0.6s') +
      '<!-- Golden sparkles around peak bows -->' +
      '<g fill="#fde047" stroke="#d97706" stroke-width="0.7">' +
      '<path d="M585 4 L587 10 L593 12 L587 14 L585 20 L583 14 L577 12 L583 10 Z"/>' +
      '<path d="M184 18 L185.5 23 L190 24.5 L185.5 26 L184 31 L182.5 26 L178 24.5 L182.5 23 Z"/>' +
      '<path d="M842 18 L843.5 23 L848 24.5 L843.5 26 L842 31 L840.5 26 L836 24.5 L840.5 23 Z"/>' +
      '</g>' +
      '</svg>'
    );
    hero.appendChild(mtn);
  }

  // 2. Hero sky window (.m3h-win): bottom corner piles of red gift boxes + golden stars
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn42-win-layer');
    layer.appendChild(el('div', 'nn42-win-gifts',
      '<svg viewBox="0 0 600 96" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      sharedDefs('nn42w') +
      boxMarkup(10, 32, 62, 64, 'red', -3, '-0.2s').replace(/#nn42-/g, '#nn42w-') +
      boxMarkup(60, 50, 52, 46, 'stripe', 2, '-1.1s').replace(/#nn42-/g, '#nn42w-') +
      boxMarkup(524, 30, 64, 66, 'wine', 3, '-0.7s').replace(/#nn42-/g, '#nn42w-') +
      boxMarkup(480, 48, 54, 48, 'red', -2, '-1.5s').replace(/#nn42-/g, '#nn42w-') +
      '</svg>'
    ));
    [
      [14, 16, 16, 2.6, -0.3], [86, 16, 15, 3.0, -1.2],
      [10, 54, 13, 2.8, -1.8], [90, 52, 14, 2.5, -0.7]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn42-spark' + (i >= 2 ? ' nn42-mob-hide' : ''),
        '<svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M10 1 L12 8 L19 10 L12 12 L10 19 L8 12 L1 10 L8 8 Z" fill="#fde047" stroke="#b45309" stroke-width="0.8"/></svg>'
      );
      sp.style.left = s[0] + '%';
      sp.style.top = s[1] + '%';
      sp.style.width = s[2] + 'px';
      sp.style.height = s[2] + 'px';
      sp.style.setProperty('--d', s[3] + 's');
      sp.style.setProperty('--dl', s[4] + 's');
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }

  // 3. #cat-title red gift box icon + MutationObserver
  var titleGift = el('span', 'nn42-title-gift', singleCardGiftSvg('t', 0));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleGift.parentNode !== ct) ct.appendChild(titleGift);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section background & mini stacked gift cluster
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn42-shop-layer');
    sl.appendChild(el('div', 'nn42-shop-pile',
      '<svg viewBox="0 0 150 72" width="100%" height="100%" xmlns="' + NS + '">' +
      sharedDefs('nn42s') +
      boxMarkup(12, 22, 46, 48, 'wine', -3, '-0.3s').replace(/#nn42-/g, '#nn42s-') +
      boxMarkup(52, 16, 50, 54, 'red', 1, '-1.0s').replace(/#nn42-/g, '#nn42s-') +
      boxMarkup(96, 26, 44, 44, 'stripe', 3, '-1.6s').replace(/#nn42-/g, '#nn42s-') +
      '</svg>'
    ));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): red gift box at top-right corner
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn42) return;
      card.dataset.nn42 = '1';
      var g = el('div', 'nn42-card-gift', singleCardGiftSvg('c' + idx, idx % 3));
      g.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(g);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
