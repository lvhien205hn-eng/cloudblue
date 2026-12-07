(function () {
  if (document.documentElement.classList.contains('nn58')) return;
  document.documentElement.classList.add('nn58');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Radiant Red-and-Gold Firework Burst whose tips form mini glowing red gift boxes & golden stars
  function fireworkGiftSvg(uid, isGoldCore) {
    var rays = '';
    var tips = '';
    for (var i = 0; i < 12; i++) {
      var ang = (i * 30 * Math.PI) / 180;
      var r1 = 16, r2 = (i % 2 === 0) ? 46 : 38;
      var x1 = 60 + Math.cos(ang) * r1, y1 = 60 + Math.sin(ang) * r1;
      var x2 = 60 + Math.cos(ang) * r2, y2 = 60 + Math.sin(ang) * r2;
      var col = (i % 2 === 0) ? '#fde047' : '#fb7185';
      rays += '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="' + col + '" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="10 4"/>';
      if (i % 3 === 0) {
        // Mini glowing red gift box at firework spark tip
        tips +=
          '<g transform="translate(' + (x2 - 8).toFixed(1) + ',' + (y2 - 8).toFixed(1) + ')">' +
          '<rect x="1" y="4" width="14" height="11" rx="2" fill="#e11d2e" stroke="#fef08a" stroke-width="1"/>' +
          '<rect x="7" y="4" width="2.2" height="11" fill="#fde047"/>' +
          '<rect x="1" y="8.5" width="14" height="2.2" fill="#fde047"/>' +
          '</g>';
      } else {
        // Sparkling golden 4-point star at spark tip
        tips += '<path d="M' + x2.toFixed(1) + ' ' + (y2 - 6).toFixed(1) + ' L' + (x2 + 1.8).toFixed(1) + ' ' + (y2 - 1.8).toFixed(1) + ' L' + (x2 + 6).toFixed(1) + ' ' + y2.toFixed(1) + ' L' + (x2 + 1.8).toFixed(1) + ' ' + (y2 + 1.8).toFixed(1) + ' L' + x2.toFixed(1) + ' ' + (y2 + 6).toFixed(1) + ' L' + (x2 - 1.8).toFixed(1) + ' ' + (y2 + 1.8).toFixed(1) + ' L' + (x2 - 6).toFixed(1) + ' ' + y2.toFixed(1) + ' L' + (x2 - 1.8).toFixed(1) + ' ' + (y2 - 1.8).toFixed(1) + ' Z" fill="' + (i % 2 ? '#fef08a' : '#fca5a5') + '"/>';
      }
    }
    return (
      '<svg viewBox="0 0 120 120" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn58-gl-' + uid + '" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="' + (isGoldCore ? '#fffbeb' : '#fecdd3') + '" stop-opacity="0.95"/>' +
      '<stop offset="42%" stop-color="' + (isGoldCore ? '#f5b400' : '#ef4444') + '" stop-opacity="0.45"/>' +
      '<stop offset="100%" stop-color="#c8102e" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<circle cx="60" cy="60" r="46" fill="url(#nn58-gl-' + uid + ')"/>' +
      rays +
      '<!-- Center gift-star core -->' +
      '<rect x="49" y="50" width="22" height="19" rx="3" fill="#c8102e" stroke="#fde047" stroke-width="1.5"/>' +
      '<rect x="58" y="50" width="4" height="19" fill="#fde047"/>' +
      '<rect x="49" y="57.5" width="22" height="4" fill="#fde047"/>' +
      '<path d="M60 50 C52 42 48 46 55 50 Z M60 50 C68 42 72 46 65 50 Z" fill="#fde047"/>' +
      tips +
      '</svg>'
    );
  }

  function tinselGarlandSvg() {
    var needles = '';
    var stars = '';
    for (var x = 8; x <= 1072; x += 14) {
      var y = 14 + Math.sin((x / 180) * Math.PI) * 10;
      var col = (x / 14) % 3 === 0 ? '#fde047' : ((x / 14) % 2 === 0 ? '#ef4444' : '#c8102e');
      needles +=
        '<line x1="' + x + '" y1="' + y.toFixed(1) + '" x2="' + (x - 5) + '" y2="' + (y + 11).toFixed(1) + '" stroke="' + col + '" stroke-width="2.2" stroke-linecap="round"/>' +
        '<line x1="' + x + '" y1="' + y.toFixed(1) + '" x2="' + (x + 5) + '" y2="' + (y - 9).toFixed(1) + '" stroke="' + col + '" stroke-width="2" stroke-linecap="round"/>';
    }
    for (var sx = 64; sx <= 1020; sx += 112) {
      var sy = 26 + Math.sin((sx / 180) * Math.PI) * 8;
      stars +=
        '<path d="M' + sx + ' ' + (sy - 8).toFixed(1) + ' L' + (sx + 2.5) + ' ' + (sy - 2.5).toFixed(1) + ' L' + (sx + 8) + ' ' + sy.toFixed(1) + ' L' + (sx + 2.5) + ' ' + (sy + 2.5).toFixed(1) + ' L' + sx + ' ' + (sy + 8).toFixed(1) + ' L' + (sx - 2.5) + ' ' + (sy + 2.5).toFixed(1) + ' L' + (sx - 8) + ' ' + sy.toFixed(1) + ' L' + (sx - 2.5) + ' ' + (sy - 2.5).toFixed(1) + ' Z" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>';
    }
    return (
      '<svg viewBox="0 0 1080 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 14 Q90 32 180 14 Q270 32 360 14 Q450 32 540 14 Q630 32 720 14 Q810 32 900 14 Q990 32 1080 14" fill="none" stroke="#8b0d1f" stroke-width="10" stroke-linecap="round"/>' +
      needles + stars +
      '</svg>'
    );
  }

  function starSvg() {
    return (
      '<svg viewBox="0 0 24 24" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M12 1 L14.8 9.2 L23 12 L14.8 14.8 L12 23 L9.2 14.8 L1 12 L9.2 9.2 Z" fill="#fde047" stroke="#c8102e" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): 5 radiant crimson-gold gift firework bursts around .m3h-logo
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn58-win-layer');
    [
      { l: '2%',  t: '2%',  s: 132, d: 4.4, dl: -0.4, gold: true },
      { l: '74%', t: '2%',  s: 140, d: 4.4, dl: -0.9, gold: false },
      { l: '38%', t: '-6%', s: 112, d: 4.4, dl: -0.2, gold: true, mobHide: true },
      { l: '4%',  t: '62%', s: 118, d: 4.4, dl: -0.7, gold: false },
      { l: '78%', t: '62%', s: 122, d: 4.4, dl: -0.3, gold: true }
    ].forEach(function (fw, i) {
      var n = el('div', 'nn58-burst' + (fw.mobHide ? ' nn58-mob-hide' : ''), fireworkGiftSvg('w' + i, fw.gold));
      n.style.left = fw.l;
      n.style.top = fw.t;
      n.style.width = fw.s + 'px';
      n.style.height = fw.s + 'px';
      n.style.setProperty('--d', fw.d + 's');
      n.style.setProperty('--dl', fw.dl + 's');
      layer.appendChild(n);
    });
    win.appendChild(layer);
  }

  // 2. #cat-title firework gift burst + MutationObserver
  var titleFw = el('span', 'nn58-title-fw', fireworkGiftSvg('ttl', true));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleFw.parentNode !== ct) ct.appendChild(titleFw);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section sparkling crimson-gold tinsel garland across top edge
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn58-shop-layer');
    sl.appendChild(el('div', 'nn58-shop-tinsel', tinselGarlandSvg()));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article): mini firework gift burst & golden star
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn58) return;
      card.dataset.nn58 = '1';
      var fw = el('div', 'nn58-card-fw', fireworkGiftSvg('c' + idx, idx % 2 === 0));
      fw.style.setProperty('--dl', (-idx * 0.5).toFixed(2) + 's');
      card.appendChild(fw);
      var st = el('div', 'nn58-card-star', starSvg());
      st.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
      card.appendChild(st);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
