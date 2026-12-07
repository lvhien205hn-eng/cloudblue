(function () {
  if (document.documentElement.classList.contains('nn41')) return;
  document.documentElement.classList.add('nn41');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function redGiftSvg(uid, stripe) {
    var boxFill = stripe ? '#ffffff' : 'url(#nn41-gr-' + uid + ')';
    var lidFill = stripe ? '#e11d2e' : 'url(#nn41-gl-' + uid + ')';
    var ribFill = stripe ? '#c8102e' : 'url(#nn41-gg-' + uid + ')';
    return (
      '<svg viewBox="0 0 46 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn41-gr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="52%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn41-gl-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="100%" stop-color="#b91c1c"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn41-gg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<ellipse cx="23" cy="44" rx="16" ry="3" fill="#7f1d1d" opacity="0.22"/>' +
      '<rect x="7" y="18" width="32" height="24" rx="3.5" fill="' + boxFill + '" stroke="#7f1d1d" stroke-width="1.3"/>' +
      (stripe ? '<rect x="11" y="18" width="3" height="24" fill="#fca5a5" opacity="0.7"/><rect x="32" y="18" width="3" height="24" fill="#fca5a5" opacity="0.7"/>' : '') +
      '<rect x="7" y="18" width="32" height="4" fill="#7f1d1d" opacity="0.24"/>' +
      '<rect x="5" y="12" width="36" height="8.5" rx="2.8" fill="' + lidFill + '" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="20" y="12" width="6" height="30" fill="' + ribFill + '"/>' +
      '<rect x="7" y="27.5" width="32" height="5" fill="' + ribFill + '"/>' +
      '<path d="M23 12 C13 1 5 7 15 12 Z" fill="' + ribFill + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<path d="M23 12 C33 1 41 7 31 12 Z" fill="' + ribFill + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="23" cy="12" r="3" fill="#fef08a" stroke="#b45309" stroke-width="1"/>' +
      '<path d="M10 15 L17 15" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round" opacity="0.55"/>' +
      '</svg>'
    );
  }

  function starSvg(col) {
    return (
      '<svg viewBox="0 0 24 24" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M12 1.5 L14.8 9.2 L22.5 12 L14.8 14.8 L12 22.5 L9.2 14.8 L1.5 12 L9.2 9.2 Z" fill="' + (col || '#fde68a') + '" stroke="#d97706" stroke-width="0.9"/>' +
      '<circle cx="12" cy="12" r="2.2" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  function deerMarkup(tx, ty, sc, isRudolph, uid) {
    return (
      '<g transform="translate(' + tx + ',' + ty + ') scale(' + sc + ')">' +
      '<!-- Prancing legs -->' +
      '<path d="M10 34 L3 46 M14 35 L10 47 M30 33 L39 45 M34 31 L45 40" stroke="#78350f" stroke-width="3.2" stroke-linecap="round"/>' +
      '<!-- Body -->' +
      '<ellipse cx="22" cy="28" rx="14" ry="8.5" fill="url(#nn41-deer-' + uid + ')" stroke="#5c2810" stroke-width="1"/>' +
      '<ellipse cx="20" cy="30" rx="8" ry="4" fill="#d97706" opacity="0.35"/>' +
      '<!-- Tail -->' +
      '<path d="M8 25 C4 22 4 19 8 21 Z" fill="#fef3c7"/>' +
      '<!-- Neck & Head -->' +
      '<path d="M31 24 C34 17 37 14 41 14 L46 17 C47 20 43 24 38 24 L35 28 Z" fill="url(#nn41-deer-' + uid + ')" stroke="#5c2810" stroke-width="1"/>' +
      '<!-- Red festive collar with gold bell -->' +
      '<path d="M30 22 Q34 25 38 22" fill="none" stroke="#c8102e" stroke-width="3.2" stroke-linecap="round"/>' +
      '<circle cx="35" cy="25.5" r="2.2" fill="#fde047" stroke="#b45309" stroke-width="0.7"/>' +
      '<!-- Antlers -->' +
      '<path d="M38 14 L35 4 M36 9 L31 6 M41 14 L42 3 M41 8 L46 5" fill="none" stroke="#92400e" stroke-width="1.9" stroke-linecap="round"/>' +
      '<!-- Eye & Nose -->' +
      '<circle cx="41.5" cy="17.2" r="1.2" fill="#1e293b"/>' +
      '<circle cx="46.2" cy="18.2" r="' + (isRudolph ? '2.6' : '1.6') + '" fill="' + (isRudolph ? '#ef4444' : '#451a03') + '"/>' +
      (isRudolph ? '<circle cx="46.2" cy="18.2" r="5" fill="#ef4444" opacity="0.35"/>' : '') +
      '</g>'
    );
  }

  function sleighSceneSvg(uid) {
    return (
      '<svg viewBox="0 0 420 116" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn41-sl-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn41-gld-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn41-deer-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#b45309"/><stop offset="100%" stop-color="#78350f"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn41-face-' + uid + '" cx="42%" cy="38%" r="60%">' +
      '<stop offset="0%" stop-color="#ffe4d6"/><stop offset="100%" stop-color="#f5b79c"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Golden reins connecting Santa to the 4 reindeer -->' +
      '<path d="M124 54 Q180 68 228 60 Q280 54 366 44" fill="none" stroke="url(#nn41-gld-' + uid + ')" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M124 56 Q178 76 232 68 Q284 62 356 54" fill="none" stroke="#fde68a" stroke-width="1.2" opacity="0.8"/>' +
      '<!-- 4 Reindeer in lively flying pairs -->' +
      deerMarkup(206, 44, 0.88, false, uid) +
      deerMarkup(252, 34, 0.92, false, uid) +
      deerMarkup(300, 38, 0.94, false, uid) +
      deerMarkup(348, 26, 0.98, true, uid) +
      '<!-- Stacked gift boxes & gift sack in back of sleigh -->' +
      '<ellipse cx="52" cy="54" rx="22" ry="18" fill="#8b0d1f" stroke="#5f0714" stroke-width="1.2"/>' +
      '<rect x="34" y="42" width="22" height="18" rx="2.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<rect x="43" y="42" width="4" height="18" fill="#fde047"/>' +
      '<rect x="52" y="34" width="20" height="20" rx="2.5" fill="#ffffff" stroke="#c8102e" stroke-width="1.2"/>' +
      '<rect x="60" y="34" width="4" height="20" fill="#c8102e"/>' +
      '<rect x="52" y="42" width="20" height="4" fill="#c8102e"/>' +
      '<!-- Cute Santa Claus sitting in sleigh waving -->' +
      '<g transform="translate(76,14)">' +
      '<ellipse cx="22" cy="40" rx="17" ry="15" fill="url(#nn41-sl-' + uid + ')" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<rect x="7" y="40" width="30" height="5" fill="#1e293b"/>' +
      '<rect x="19" y="39" width="7" height="7" rx="1.2" fill="#fde047" stroke="#92400e" stroke-width="0.9"/>' +
      '<!-- Waving arm -->' +
      '<path d="M32 34 C40 28 45 22 47 16" fill="none" stroke="#c8102e" stroke-width="7.5" stroke-linecap="round"/>' +
      '<circle cx="47" cy="15" r="4.2" fill="#ffffff"/>' +
      '<circle cx="49" cy="12" r="3.6" fill="#c8102e"/>' +
      '<!-- Santa head & fluffy beard -->' +
      '<circle cx="22" cy="21" r="10.5" fill="url(#nn41-face-' + uid + ')" stroke="#d69e82" stroke-width="0.8"/>' +
      '<circle cx="19" cy="19.5" r="1.4" fill="#1e293b"/><circle cx="25.5" cy="19.5" r="1.4" fill="#1e293b"/>' +
      '<circle cx="16.5" cy="22.5" r="2.2" fill="#f87171" opacity="0.55"/><circle cx="27.5" cy="22.5" r="2.2" fill="#f87171" opacity="0.55"/>' +
      '<circle cx="22.3" cy="21.8" r="2" fill="#ef4444"/>' +
      '<path d="M11 23 C9 33 16 39 22 39 C28 39 35 33 33 23 C29 27 15 27 11 23 Z" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.9"/>' +
      '<path d="M16 25 Q22 22 28 25 Q25 29 22 27 Q19 29 16 25 Z" fill="#ffffff"/>' +
      '<!-- Red Santa Hat -->' +
      '<path d="M12 15 C14 3 27 1 35 9 C29 10 27 13 28 16 Z" fill="#e11d2e" stroke="#8b0d1f" stroke-width="1"/>' +
      '<rect x="11" y="13" width="21" height="4.8" rx="2.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.8"/>' +
      '<circle cx="36" cy="9.5" r="3.5" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.8"/>' +
      '</g>' +
      '<!-- Ornate glossy red sleigh body -->' +
      '<path d="M22 48 C28 62 34 78 52 80 L132 80 C150 80 162 66 164 52 C154 58 140 58 128 54 L118 66 L54 66 C44 66 36 56 30 46 Z" fill="url(#nn41-sl-' + uid + ')" stroke="#7f1d1d" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M36 58 Q88 64 152 56" fill="none" stroke="url(#nn41-gld-' + uid + ')" stroke-width="3" stroke-linecap="round"/>' +
      '<path d="M44 72 L134 72" stroke="#fde68a" stroke-width="1.6" stroke-dasharray="6 4" opacity="0.85"/>' +
      '<!-- Curved gold runners -->' +
      '<path d="M20 92 L152 92 C166 92 174 84 170 76 C167 71 160 73 161 78" fill="none" stroke="url(#nn41-gld-' + uid + ')" stroke-width="4" stroke-linecap="round"/>' +
      '<line x1="48" y1="80" x2="48" y2="92" stroke="#d97706" stroke-width="3"/>' +
      '<line x1="126" y1="80" x2="126" y2="92" stroke="#d97706" stroke-width="3"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win)
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn41-win-layer');

    // Golden arched star dust trail
    layer.appendChild(el('div', 'nn41-arc-trail',
      '<svg viewBox="0 0 640 155" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn41-tg" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#fde68a" stop-opacity="0.1"/>' +
      '<stop offset="45%" stop-color="#f5b400" stop-opacity="0.85"/>' +
      '<stop offset="100%" stop-color="#ffffff" stop-opacity="0.95"/>' +
      '</linearGradient></defs>' +
      '<path d="M-10 112 Q220 14 645 48" fill="none" stroke="url(#nn41-tg)" stroke-width="4" stroke-dasharray="10 8" stroke-linecap="round"/>' +
      '<path d="M-10 124 Q220 28 645 62" fill="none" stroke="#fecaca" stroke-width="2" stroke-dasharray="4 10" opacity="0.72"/>' +
      '</svg>'
    ));

    // Flying red Santa sleigh + 4 reindeer
    layer.appendChild(el('div', 'nn41-sleigh-wrap', sleighSceneSvg('hero')));

    // 4 small red gift boxes trailing/tumbling in the wake
    [
      { l: '8%',  t: '22%', s: 34, d: 4.0, dl: -0.6, st: false },
      { l: '20%', t: '14%', s: 28, d: 4.6, dl: -1.8, st: true },
      { l: '84%', t: '58%', s: 32, d: 4.2, dl: -1.1, st: false, mobHide: true },
      { l: '12%', t: '66%', s: 30, d: 3.9, dl: -2.2, st: true, mobHide: true }
    ].forEach(function (g, i) {
      var box = el('div', 'nn41-drop-gift' + (g.mobHide ? ' nn41-mob-hide' : ''), redGiftSvg('dg' + i, g.st));
      box.style.left = g.l;
      box.style.top = g.t;
      box.style.width = g.s + 'px';
      box.style.height = (g.s + 2) + 'px';
      box.style.setProperty('--d', g.d + 's');
      box.style.setProperty('--dl', g.dl + 's');
      layer.appendChild(box);
    });

    // Golden trail stars
    [
      [14, 18, 16, 2.4, -0.2], [32, 10, 14, 2.8, -1.1], [54, 14, 18, 2.5, -0.7],
      [74, 12, 14, 3.0, -1.6], [88, 24, 16, 2.6, -0.4], [24, 76, 13, 2.9, -1.3]
    ].forEach(function (st, i) {
      var sp = el('span', 'nn41-star' + (i >= 4 ? ' nn41-mob-hide' : ''), starSvg(i % 2 ? '#fde68a' : '#fef08a'));
      sp.style.left = st[0] + '%';
      sp.style.top = st[1] + '%';
      sp.style.width = st[2] + 'px';
      sp.style.height = st[2] + 'px';
      sp.style.setProperty('--d', st[3] + 's');
      sp.style.setProperty('--dl', st[4] + 's');
      layer.appendChild(sp);
    });

    // Sunset crimson-rose cloud layer along bottom of .m3h-win
    layer.appendChild(el('div', 'nn41-clouds-bot',
      '<svg viewBox="0 0 680 110" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn41-cl1" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fda4af" stop-opacity="0.9"/><stop offset="55%" stop-color="#e11d48" stop-opacity="0.88"/><stop offset="100%" stop-color="#8b0d1f" stop-opacity="0.95"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn41-cl2" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fecdd3" stop-opacity="0.92"/><stop offset="60%" stop-color="#c8102e" stop-opacity="0.9"/><stop offset="100%" stop-color="#7f1d1d" stop-opacity="0.96"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M0 110 L0 64 C32 42 74 44 102 62 C132 34 186 34 218 58 C252 38 308 38 342 60 C382 32 446 34 484 58 C524 38 584 40 622 60 C648 48 668 52 680 62 L680 110 Z" fill="url(#nn41-cl1)"/>' +
      '<path d="M0 110 L0 80 C44 60 98 62 138 78 C184 54 246 56 286 78 C334 58 396 58 442 80 C490 58 552 60 598 78 C634 66 662 68 680 78 L680 110 Z" fill="url(#nn41-cl2)"/>' +
      '<path d="M0 78 C44 58 98 60 138 76 C184 52 246 54 286 76 C334 56 396 56 442 78 C490 56 552 58 598 76 C634 64 662 66 680 76" fill="none" stroke="#fde68a" stroke-width="2" opacity="0.72"/>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 2. #cat-title emblem + MutationObserver (reuse single node to avoid duplicate with host keep-observer)
  var titleBadge = el('span', 'nn41-title-badge', redGiftSvg('ttl', false));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleBadge.parentNode !== ct) ct.appendChild(titleBadge);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section subtle crimson sky & sleigh accent
  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn41-shop-layer');
    shopLayer.appendChild(el('div', 'nn41-shop-sleigh', sleighSceneSvg('shop')));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn41) return;
      card.dataset.nn41 = '1';
      var g = el('div', 'nn41-card-gift', redGiftSvg('c' + idx, idx % 2 === 1));
      g.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(g);
      var st = el('div', 'nn41-card-star', starSvg('#fde68a'));
      st.style.setProperty('--dl', (-idx * 0.5).toFixed(2) + 's');
      card.appendChild(st);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
