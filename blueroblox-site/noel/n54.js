(function () {
  if (document.documentElement.classList.contains('nn54')) return;
  document.documentElement.classList.add('nn54');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Fluffy scalloped white Santa fur trim SVG
  var gSeq = 0;   // QA 07/12: id gradient riêng cho mỗi lần chèn (tránh id trùng giữa các thẻ)
  function furStripSvg(w, h, puffs) {
    var gid = 'nn54-fg-' + w + '-' + (++gSeq);
    var step = w / puffs;
    var d = 'M0 0 L' + w + ' 0 L' + w + ' ' + (h * 0.45);
    for (var i = puffs; i > 0; i--) {
      var x2 = i * step, x1 = (i - 1) * step, mx = (x1 + x2) / 2;
      var bump = (i % 2 === 0 ? h * 0.96 : h * 0.8);
      d += ' Q' + mx.toFixed(1) + ' ' + bump.toFixed(1) + ' ' + x1.toFixed(1) + ' ' + (h * 0.48).toFixed(1);
    }
    d += ' Z';
    return (
      '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="72%" stop-color="#f8fafc"/><stop offset="100%" stop-color="#e2e8f0"/>' +
      '</linearGradient></defs>' +
      '<path d="' + d + '" fill="url(#' + gid + ')" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '</svg>'
    );
  }

  function santaSuitBeltSvg(uid, w, h) {
    var cy = h * 0.5;
    var cx = w * 0.5;
    return (
      '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="xMidYMid meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn54-vr-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e11d2e"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn54-gd-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="46%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn54-bl-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#334155"/><stop offset="48%" stop-color="#0f172a"/><stop offset="100%" stop-color="#1e293b"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Plush Santa Red Velvet Coat Band -->' +
      '<rect x="6" y="8" width="' + (w - 12) + '" height="' + (h - 16) + '" rx="18" fill="url(#nn54-vr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<!-- Fluffy white vertical center coat fur trim -->' +
      '<rect x="' + (cx - 18) + '" y="4" width="36" height="' + (h - 8) + '" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>' +
      '<!-- Wide Black Leather Santa Belt -->' +
      '<rect x="4" y="' + (cy - 14) + '" width="' + (w - 8) + '" height="28" rx="8" fill="url(#nn54-bl-' + uid + ')" stroke="#020617" stroke-width="1.6"/>' +
      '<line x1="16" y1="' + (cy - 10) + '" x2="' + (w - 16) + '" y2="' + (cy - 10) + '" stroke="#64748b" stroke-width="1.2" stroke-dasharray="10 8" opacity="0.55"/>' +
      '<line x1="16" y1="' + (cy + 10) + '" x2="' + (w - 16) + '" y2="' + (cy + 10) + '" stroke="#64748b" stroke-width="1.2" stroke-dasharray="10 8" opacity="0.55"/>' +
      '<!-- Belt loops & brass rivets -->' +
      '<rect x="' + (cx - 64) + '" y="' + (cy - 16) + '" width="12" height="32" rx="3" fill="#0f172a" stroke="#475569" stroke-width="1.2"/>' +
      '<rect x="' + (cx + 52) + '" y="' + (cy - 16) + '" width="12" height="32" rx="3" fill="#0f172a" stroke="#475569" stroke-width="1.2"/>' +
      '<!-- Giant Gleaming Gold Santa Belt Buckle -->' +
      '<g class="nn54-buckle-glint" style="transform-box:fill-box;transform-origin:center">' +
      '<rect x="' + (cx - 32) + '" y="' + (cy - 24) + '" width="64" height="48" rx="10" fill="url(#nn54-gd-' + uid + ')" stroke="#92400e" stroke-width="2.2"/>' +
      '<rect x="' + (cx - 18) + '" y="' + (cy - 12) + '" width="36" height="24" rx="4" fill="#1e293b" stroke="#92400e" stroke-width="1.4"/>' +
      '<rect x="' + (cx - 32) + '" y="' + (cy - 3.5) + '" width="36" height="7" rx="3.5" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '<path d="M' + (cx - 24) + ' ' + (cy - 18) + ' L' + (cx - 8) + ' ' + (cy - 18) + '" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round" opacity="0.78"/>' +
      '</g>' +
      '<!-- Mini red gift boxes tucked near belt ends -->' +
      '<g transform="translate(26,' + (cy - 22) + ')"><rect x="0" y="6" width="32" height="28" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/><rect x="13" y="6" width="6" height="28" fill="#fde047"/><rect x="0" y="17" width="32" height="5" fill="#fde047"/></g>' +
      '<g transform="translate(' + (w - 58) + ',' + (cy - 22) + ')"><rect x="0" y="6" width="32" height="28" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/><rect x="13" y="6" width="6" height="28" fill="#fde047"/><rect x="0" y="17" width="32" height="5" fill="#fde047"/></g>' +
      '</svg>'
    );
  }

  function miniSuitBadgeSvg(uid) {
    return (
      '<svg viewBox="0 0 42 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="4" y="6" width="34" height="28" rx="7" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="17" y="6" width="8" height="28" fill="#ffffff"/>' +
      '<rect x="4" y="16" width="34" height="8" fill="#0f172a"/>' +
      '<rect x="14" y="13" width="14" height="14" rx="3" fill="#f5b400" stroke="#92400e" stroke-width="1.4"/>' +
      '<rect x="18" y="17" width="6" height="6" rx="1" fill="#0f172a"/>' +
      '<path d="M5 7 Q12 12 21 7 Q30 12 37 7" fill="none" stroke="#ffffff" stroke-width="3.5" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero foot: Santa's wide black leather belt & giant gold buckle across crimson velvet
  var hero = document.querySelector('section.m3h');
  if (hero) {
    hero.appendChild(el('div', 'nn54-hero-belt', santaSuitBeltSvg('hero', 1120, 76)));
  }

  // 2. Hero sky window (.m3h-win): Santa's Red Velvet Suit + fluffy fur trim top & belt bottom
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn54-win-layer');
    layer.appendChild(el('div', 'nn54-win-fur-top', furStripSvg(600, 44, 14)));
    layer.appendChild(el('div', 'nn54-win-suit-bot',
      '<svg viewBox="0 0 640 78" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="0" y="18" width="640" height="60" fill="#c8102e"/>' +
      '<rect x="0" y="34" width="640" height="22" fill="#0f172a"/>' +
      '<rect x="292" y="26" width="56" height="38" rx="8" fill="#f5b400" stroke="#92400e" stroke-width="2.2"/>' +
      '<rect x="304" y="35" width="32" height="20" rx="3" fill="#0f172a"/>' +
      '<rect x="292" y="42" width="30" height="6" rx="3" fill="#fef08a"/>' +
      '<path d="M0 18 Q40 28 80 18 Q120 28 160 18 Q200 28 240 18 Q280 28 320 18 Q360 28 400 18 Q440 28 480 18 Q520 28 560 18 Q600 28 640 18 L640 8 L0 8 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. #cat-title mini Santa suit & buckle + MutationObserver
  var titleSuit = el('span', 'nn54-title-suit', miniSuitBadgeSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleSuit.parentNode !== ct) ct.appendChild(titleSuit);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section Santa suit backdrop + slim belt divider
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn54-shop-layer');
    sl.appendChild(el('div', 'nn54-shop-belt',
      '<svg viewBox="0 0 1000 36" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="0" y="10" width="1000" height="16" rx="8" fill="#0f172a" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="474" y="3" width="52" height="30" rx="7" fill="#f5b400" stroke="#92400e" stroke-width="2"/>' +
      '<rect x="486" y="10" width="28" height="16" rx="3" fill="#0f172a"/>' +
      '</svg>'
    ));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): fluffy white fur snow-cuff trim along top + mini Santa buckle badge
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn54) return;
      card.dataset.nn54 = '1';
      card.appendChild(el('div', 'nn54-card-fur', furStripSvg(260, 24, 9)));
      card.appendChild(el('div', 'nn54-card-buckle', miniSuitBadgeSvg('c' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
