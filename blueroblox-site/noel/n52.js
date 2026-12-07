(function () {
  if (document.documentElement.classList.contains('nn52')) return;
  document.documentElement.classList.add('nn52');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function stageGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 118 92" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn52-gr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn52-gd-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn52-sp-' + uid + '" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/><stop offset="100%" stop-color="#f5b400" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Spotlight stage floor pool -->' +
      '<ellipse cx="59" cy="84" rx="54" ry="8" fill="url(#nn52-sp-' + uid + ')"/>' +
      '<!-- Grand Red Velvet Gift Box -->' +
      '<rect x="20" y="34" width="78" height="48" rx="6" fill="url(#nn52-gr-' + uid + ')" stroke="#580716" stroke-width="1.8"/>' +
      '<rect x="15" y="22" width="88" height="16" rx="4.5" fill="#ef4444" stroke="#580716" stroke-width="1.8"/>' +
      '<rect x="52" y="22" width="14" height="60" fill="url(#nn52-gd-' + uid + ')"/>' +
      '<rect x="20" y="52" width="78" height="10" fill="url(#nn52-gd-' + uid + ')"/>' +
      '<!-- Grand Sculpted Gold Bow -->' +
      '<path d="M59 22 C36 0 20 12 44 22 Z" fill="url(#nn52-gd-' + uid + ')" stroke="#92400e" stroke-width="1.2"/>' +
      '<path d="M59 22 C82 0 98 12 74 22 Z" fill="url(#nn52-gd-' + uid + ')" stroke="#92400e" stroke-width="1.2"/>' +
      '<circle cx="59" cy="22" r="5.5" fill="#fffbeb" stroke="#b45309" stroke-width="1.2"/>' +
      '<!-- Specular glint -->' +
      '<line x1="22" y1="26" x2="42" y2="26" stroke="#ffffff" stroke-width="2" stroke-linecap="round" opacity="0.55"/>' +
      '</svg>'
    );
  }

  var gSeq = 0;   // QA 07/12: id gradient riêng cho mỗi lần chèn (tránh id trùng giữa các thẻ)
  function valanceSvg(w, h, swags) {
    var gid = 'nn52-vg-' + w + '-' + (++gSeq);
    var step = w / swags;
    var path = 'M0 0 L' + w + ' 0 L' + w + ' ' + (h * 0.42);
    var fringe = '';
    var tassels = '';
    for (var i = swags; i > 0; i--) {
      var x2 = i * step, x1 = (i - 1) * step, mx = (x1 + x2) / 2;
      path += ' Q' + mx.toFixed(1) + ' ' + (h * 0.94).toFixed(1) + ' ' + x1.toFixed(1) + ' ' + (h * 0.42).toFixed(1);
      tassels += '<circle cx="' + x1.toFixed(1) + '" cy="' + (h * 0.46).toFixed(1) + '" r="3.4" fill="#fde047" stroke="#92400e" stroke-width="0.8"/>';
    }
    path += ' Z';
    var goldLine = 'M0 ' + (h * 0.42);
    for (var j = 0; j < swags; j++) {
      var gx1 = j * step, gx2 = (j + 1) * step, gmx = (gx1 + gx2) / 2;
      goldLine += ' Q' + gmx.toFixed(1) + ' ' + (h * 0.94).toFixed(1) + ' ' + gx2.toFixed(1) + ' ' + (h * 0.42).toFixed(1);
    }
    return (
      '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#6b0f1a"/><stop offset="55%" stop-color="#991b1b"/><stop offset="100%" stop-color="#c8102e"/>' +
      '</linearGradient></defs>' +
      '<path d="' + path + '" fill="url(#' + gid + ')" stroke="#580716" stroke-width="1"/>' +
      '<path d="' + goldLine + '" fill="none" stroke="#fde047" stroke-width="2.4"/>' +
      '<path d="' + goldLine + '" fill="none" stroke="#f5b400" stroke-width="4" stroke-dasharray="2 5" opacity="0.72"/>' +
      tassels +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Velvet stage curtains parted left/right + gold tassels + spotlights + center red gift
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn52-win-layer');

    // Warm golden stage spotlight beams
    layer.appendChild(el('div', 'nn52-spotlights',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn52-bm1" x1="0" y1="0" x2="0.6" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.48"/><stop offset="70%" stop-color="#fde047" stop-opacity="0.16"/><stop offset="100%" stop-color="#f5b400" stop-opacity="0"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn52-bm2" x1="1" y1="0" x2="0.4" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.48"/><stop offset="70%" stop-color="#fde047" stop-opacity="0.16"/><stop offset="100%" stop-color="#f5b400" stop-opacity="0"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<polygon points="100,0 165,0 440,400 200,400" fill="url(#nn52-bm1)"/>' +
      '<polygon points="475,0 540,0 440,400 200,400" fill="url(#nn52-bm2)"/>' +
      '</svg>'
    ));

    // Left & Right Swept Velvet Stage Curtains + Top Valance + Golden Tie-Backs & Tassels
    layer.appendChild(el('div', 'nn52-curtains',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn52-vl" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#580716"/><stop offset="28%" stop-color="#991b1b"/><stop offset="52%" stop-color="#c8102e"/><stop offset="76%" stop-color="#7f1d1d"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn52-vr" x1="1" y1="0" x2="0" y2="0">' +
      '<stop offset="0%" stop-color="#580716"/><stop offset="28%" stop-color="#991b1b"/><stop offset="52%" stop-color="#c8102e"/><stop offset="76%" stop-color="#7f1d1d"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Left Swept Velvet Curtain -->' +
      '<path d="M0 0 L122 0 C112 96 92 178 44 232 C72 288 86 346 96 400 L0 400 Z" fill="url(#nn52-vl)" stroke="#580716" stroke-width="1.5"/>' +
      '<path d="M22 0 C20 96 18 170 28 228 C38 286 40 344 38 400" fill="none" stroke="#580716" stroke-width="3" opacity="0.5"/>' +
      '<path d="M62 0 C58 90 48 166 36 228 C54 288 64 344 68 400" fill="none" stroke="#ef4444" stroke-width="2.5" opacity="0.4"/>' +
      '<path d="M122 0 C112 96 92 178 44 232 C72 288 86 346 96 400" fill="none" stroke="#fde047" stroke-width="3"/>' +
      '<!-- Left Gold Tie-Back Rope & Tassel -->' +
      '<path d="M0 226 Q24 238 46 232" fill="none" stroke="#fde047" stroke-width="6" stroke-linecap="round"/>' +
      '<path d="M46 232 L54 268" stroke="#f5b400" stroke-width="3" stroke-linecap="round"/>' +
      '<ellipse cx="55" cy="274" rx="5.5" ry="9" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +

      '<!-- Right Swept Velvet Curtain -->' +
      '<path d="M640 0 L518 0 C528 96 548 178 596 232 C568 288 554 346 544 400 L640 400 Z" fill="url(#nn52-vr)" stroke="#580716" stroke-width="1.5"/>' +
      '<path d="M618 0 C620 96 622 170 612 228 C602 286 600 344 602 400" fill="none" stroke="#580716" stroke-width="3" opacity="0.5"/>' +
      '<path d="M578 0 C582 90 592 166 604 228 C586 288 576 344 572 400" fill="none" stroke="#ef4444" stroke-width="2.5" opacity="0.4"/>' +
      '<path d="M518 0 C528 96 548 178 596 232 C568 288 554 346 544 400" fill="none" stroke="#fde047" stroke-width="3"/>' +
      '<!-- Right Gold Tie-Back Rope & Tassel -->' +
      '<path d="M640 226 Q616 238 594 232" fill="none" stroke="#fde047" stroke-width="6" stroke-linecap="round"/>' +
      '<path d="M594 232 L586 268" stroke="#f5b400" stroke-width="3" stroke-linecap="round"/>' +
      '<ellipse cx="585" cy="274" rx="5.5" ry="9" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +

      '<!-- Top Scalloped Velvet Valance with Gold Fringe -->' +
      '<path d="M0 0 L640 0 L640 34 Q560 66 480 28 Q400 66 320 26 Q240 66 160 28 Q80 66 0 34 Z" fill="#8b0d1f" stroke="#580716" stroke-width="1.4"/>' +
      '<path d="M0 34 Q80 66 160 28 Q240 66 320 26 Q400 66 480 28 Q560 66 640 34" fill="none" stroke="#fde047" stroke-width="3.2"/>' +
      '<g fill="#fde047" stroke="#92400e" stroke-width="1">' +
      '<circle cx="160" cy="30" r="5.5"/><circle cx="320" cy="28" r="6"/><circle cx="480" cy="30" r="5.5"/>' +
      '</g>' +
      '<!-- Stage Floor Strip -->' +
      '<rect x="0" y="384" width="640" height="16" fill="#580716"/>' +
      '<line x1="0" y1="384" x2="640" y2="384" stroke="#f5b400" stroke-width="2"/>' +
      '</svg>'
    ));

    // Spotlighted red gift box at stage bottom-center
    layer.appendChild(el('div', 'nn52-stage-gift', stageGiftSvg('hero')));
    win.appendChild(layer);
  }

  // 2. #cat-title mini spotlighted gift + MutationObserver
  var titleStage = el('span', 'nn52-title-stage', stageGiftSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleStage.parentNode !== ct) ct.appendChild(titleStage);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section velvet curtain top valance
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn52-shop-layer');
    sl.appendChild(el('div', 'nn52-shop-valance', valanceSvg(1040, 44, 10)));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn52) return;
      card.dataset.nn52 = '1';
      card.appendChild(el('div', 'nn52-card-valance', valanceSvg(260, 26, 4)));
      card.appendChild(el('div', 'nn52-card-gift', stageGiftSvg('c' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
