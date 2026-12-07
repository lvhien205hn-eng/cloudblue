(function () {
  if (document.documentElement.classList.contains('nn44')) return;
  document.documentElement.classList.add('nn44');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function candyCaneSvg() {
    return (
      '<svg viewBox="0 0 32 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M18 44 L18 16 C18 7 8 7 8 15" fill="none" stroke="#ffffff" stroke-width="7.5" stroke-linecap="round"/>' +
      '<path d="M18 44 L18 16 C18 7 8 7 8 15" fill="none" stroke="#c8102e" stroke-width="7.5" stroke-dasharray="5 6" stroke-linecap="butt"/>' +
      '<path d="M18 44 L18 16 C18 7 8 7 8 15" fill="none" stroke="#7f1d1d" stroke-width="1" opacity="0.35"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid, striped) {
    return (
      '<svg viewBox="0 0 46 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn44-r-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn44-g-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<rect x="7" y="18" width="32" height="24" rx="3.5" fill="' + (striped ? '#ffffff' : 'url(#nn44-r-' + uid + ')') + '" stroke="#7f1d1d" stroke-width="1.3"/>' +
      (striped ? '<rect x="11" y="18" width="4" height="24" fill="#ef4444" opacity="0.45"/><rect x="31" y="18" width="4" height="24" fill="#ef4444" opacity="0.45"/>' : '') +
      '<rect x="5" y="12" width="36" height="8" rx="2.6" fill="' + (striped ? '#e11d2e' : '#ef4444') + '" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="20" y="12" width="6" height="30" fill="' + (striped ? '#c8102e' : 'url(#nn44-g-' + uid + ')') + '"/>' +
      '<rect x="7" y="27" width="32" height="5" fill="' + (striped ? '#c8102e' : 'url(#nn44-g-' + uid + ')') + '"/>' +
      '<path d="M23 12 C13 2 6 7 16 12 Z M23 12 C33 2 40 7 30 12 Z" fill="' + (striped ? '#fde047' : 'url(#nn44-g-' + uid + ')') + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="23" cy="12" r="2.8" fill="#fef08a" stroke="#b45309" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function miniSackSvg(uid) {
    return (
      '<svg viewBox="0 0 64 68" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn44-sk-' + uid + '" cx="38%" cy="38%" r="64%">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="56%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</radialGradient></defs>' +
      '<!-- Peeking gift & candy cane out of sack -->' +
      '<rect x="16" y="4" width="16" height="16" rx="2" fill="#ffffff" stroke="#c8102e" stroke-width="1.2" transform="rotate(-12 24 12)"/>' +
      '<rect x="22" y="4" width="4" height="16" fill="#c8102e" transform="rotate(-12 24 12)"/>' +
      '<path d="M40 16 L40 8 C40 4 46 4 46 8" fill="none" stroke="#ffffff" stroke-width="3.6" stroke-linecap="round"/>' +
      '<path d="M40 16 L40 8 C40 4 46 4 46 8" fill="none" stroke="#c8102e" stroke-width="3.6" stroke-dasharray="2.5 2.5"/>' +
      '<!-- Sack frill & plump red velvet body -->' +
      '<path d="M20 22 L15 13 L26 17 L32 10 L38 17 L49 13 L44 22 Z" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<path d="M20 22 C8 32 6 58 20 62 L44 62 C58 58 56 32 44 22 Z" fill="url(#nn44-sk-' + uid + ')" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<!-- Gold rope tie & tassels -->' +
      '<rect x="19" y="20" width="26" height="5" rx="2.5" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<path d="M32 25 C28 31 24 34 22 38 M32 25 C36 31 40 34 42 38" fill="none" stroke="#fde047" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="22" cy="38" r="2.2" fill="#f5b400"/><circle cx="42" cy="38" r="2.2" fill="#f5b400"/>' +
      '</svg>'
    );
  }

  function hangingTagSvg(uid) {
    return (
      '<svg viewBox="0 0 50 70" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn44-tg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<!-- Red hanging string -->' +
      '<path d="M25 0 L25 18" stroke="#c8102e" stroke-width="2.2" stroke-linecap="round"/>' +
      '<!-- Gift tag body -->' +
      '<path d="M16 18 L34 18 L43 29 L43 60 C43 64 40 66 36 66 L14 66 C10 66 7 64 7 60 L7 29 Z" fill="url(#nn44-tg-' + uid + ')" stroke="#fde68a" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<path d="M18 22 L32 22 L39 30 L39 58 C39 60 37 62 35 62 L15 62 C13 62 11 60 11 58 L11 30 Z" fill="none" stroke="#fde68a" stroke-width="1" stroke-dasharray="3 2.5"/>' +
      '<circle cx="25" cy="24" r="3.4" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="25" cy="24" r="1.4" fill="#fffbeb"/>' +
      '<!-- Mini gift emblem inside tag -->' +
      '<rect x="17" y="40" width="16" height="14" rx="2" fill="#fffdf7"/>' +
      '<rect x="23.5" y="40" width="3" height="14" fill="#c8102e"/>' +
      '<rect x="17" y="45.5" width="16" height="3" fill="#c8102e"/>' +
      '<path d="M25 40 C20 35 17 38 22 40 M25 40 C30 35 33 38 28 40" fill="none" stroke="#fde047" stroke-width="1.8" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Giant Red Santa Gift Sack overflowing at hero bottom-left
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var sack = el('div', 'nn44-hero-sack',
      '<svg viewBox="0 0 580 116" preserveAspectRatio="xMinYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn44-sackbg" cx="35%" cy="36%" r="68%">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="52%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn44-gld" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn44-rbox" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Ground shadow -->' +
      '<ellipse cx="264" cy="110" rx="250" ry="8" fill="#7f1d1d" opacity="0.2"/>' +
      '<!-- Giant plump red velvet sack resting on left & spilling rightward -->' +
      '<path d="M18 96 C6 66 20 30 62 24 C98 18 144 30 166 54 C178 68 176 96 154 106 L38 106 C26 106 20 102 18 96 Z" fill="url(#nn44-sackbg)" stroke="#7f1d1d" stroke-width="2"/>' +
      '<!-- Sack fabric folds & glossy highlight -->' +
      '<path d="M36 52 Q68 38 102 48" fill="none" stroke="#fca5a5" stroke-width="3.5" stroke-linecap="round" opacity="0.4"/>' +
      '<path d="M46 84 Q88 76 130 88" fill="none" stroke="#7f1d1d" stroke-width="2.4" opacity="0.35"/>' +
      '<!-- Cinched mouth of sack angled right with gold rope -->' +
      '<path d="M150 44 L176 28 L170 50 L186 58 L166 70 L176 86 L146 78 Z" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<path d="M142 40 C152 54 152 72 142 86" fill="none" stroke="url(#nn44-gld)" stroke-width="6.5" stroke-linecap="round"/>' +
      '<path d="M148 62 C160 72 164 84 162 96 M146 66 C138 78 134 88 134 98" fill="none" stroke="#fde047" stroke-width="2.6" stroke-linecap="round"/>' +
      '<circle cx="162" cy="96" r="3.5" fill="#f5b400"/><circle cx="134" cy="98" r="3.5" fill="#f5b400"/>' +
      '<!-- Candy cane peeking out of sack -->' +
      '<g transform="translate(154,14) rotate(24 16 24)">' +
      '<path d="M14 48 L14 14 C14 5 25 5 25 14" fill="none" stroke="#ffffff" stroke-width="8" stroke-linecap="round"/>' +
      '<path d="M14 48 L14 14 C14 5 25 5 25 14" fill="none" stroke="#c8102e" stroke-width="8" stroke-dasharray="6 6"/>' +
      '</g>' +
      '<!-- Spilling Box 1: Large red box with gold bow -->' +
      '<g transform="translate(174,40) rotate(-6 36 32)">' +
      '<rect x="4" y="16" width="66" height="50" rx="5" fill="url(#nn44-rbox)" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="1" y="7" width="72" height="13" rx="4" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="31" y="7" width="12" height="59" fill="url(#nn44-gld)"/>' +
      '<rect x="4" y="34" width="66" height="10" fill="url(#nn44-gld)"/>' +
      '<path d="M37 7 C22 -8 12 3 27 7 Z M37 7 C52 -8 62 3 47 7 Z" fill="url(#nn44-gld)" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="37" cy="7" r="4" fill="#fef08a" stroke="#b45309" stroke-width="1"/>' +
      '</g>' +
      '<!-- Spilling Box 2: White box with red stripes & crimson bow -->' +
      '<g transform="translate(252,48) rotate(5 34 30)">' +
      '<rect x="4" y="14" width="60" height="44" rx="4.5" fill="#fffdf9" stroke="#c8102e" stroke-width="1.6"/>' +
      '<rect x="11" y="14" width="6" height="44" fill="#ef4444" opacity="0.38"/><rect x="51" y="14" width="6" height="44" fill="#ef4444" opacity="0.38"/>' +
      '<rect x="1" y="6" width="66" height="11" rx="3.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="29" y="6" width="10" height="52" fill="#c8102e"/>' +
      '<rect x="4" y="31" width="60" height="8" fill="#c8102e"/>' +
      '<path d="M34 6 C22 -6 14 2 26 6 Z M34 6 C46 -6 54 2 42 6 Z" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '</g>' +
      '<!-- Spilling Box 3: Wine-red box with gold ribbon -->' +
      '<g transform="translate(328,56) rotate(-4 28 26)">' +
      '<rect x="4" y="12" width="52" height="38" rx="4" fill="#8b0d1f" stroke="#580716" stroke-width="1.5"/>' +
      '<rect x="1" y="5" width="58" height="10" rx="3" fill="#be123c" stroke="#580716" stroke-width="1.5"/>' +
      '<rect x="25" y="5" width="9" height="45" fill="url(#nn44-gld)"/>' +
      '<rect x="4" y="26" width="52" height="7" fill="url(#nn44-gld)"/>' +
      '<path d="M29.5 5 C19 -5 12 2 22 5 Z M29.5 5 C40 -5 47 2 37 5 Z" fill="url(#nn44-gld)" stroke="#92400e" stroke-width="0.9"/>' +
      '</g>' +
      '<!-- Spilling Candy Cane lying & small red box at far right -->' +
      '<g transform="translate(396,74) rotate(68 18 18)">' +
      '<path d="M16 42 L16 14 C16 6 6 6 6 14" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round"/>' +
      '<path d="M16 42 L16 14 C16 6 6 6 6 14" fill="none" stroke="#c8102e" stroke-width="7" stroke-dasharray="5 5"/>' +
      '</g>' +
      '<g transform="translate(442,64) rotate(6 24 22)">' +
      '<rect x="3" y="10" width="42" height="32" rx="3.5" fill="url(#nn44-rbox)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="1" y="4" width="46" height="8.5" rx="2.8" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="20" y="4" width="7" height="38" fill="url(#nn44-gld)"/>' +
      '<path d="M23.5 4 C15 -4 9 2 17 4 Z M23.5 4 C32 -4 38 2 30 4 Z" fill="url(#nn44-gld)" stroke="#92400e" stroke-width="0.9"/>' +
      '</g>' +
      '<!-- Golden sparkles above spilling gifts -->' +
      '<g fill="#fde047" stroke="#d97706" stroke-width="0.7">' +
      '<path d="M214 14 L216 20 L222 22 L216 24 L214 30 L212 24 L206 22 L212 20 Z"/>' +
      '<path d="M312 24 L313.5 28.5 L318 30 L313.5 31.5 L312 36 L310.5 31.5 L306 30 L310.5 28.5 Z"/>' +
      '</g>' +
      '</svg>'
    );
    hero.appendChild(sack);
  }

  // 2. Hero sky window (.m3h-win): floating mini red gifts & candy canes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn44-win-layer');
    [
      { l: '6%',  t: '10%', w: 42, h: 44, d: 4.2, dl: -0.4, type: 'gift', st: false },
      { l: '84%', t: '10%', w: 38, h: 40, d: 4.6, dl: -1.4, type: 'gift', st: true },
      { l: '12%', t: '72%', w: 36, h: 38, d: 4.0, dl: -2.0, type: 'gift', st: true },
      { l: '86%', t: '70%', w: 42, h: 44, d: 4.4, dl: -0.9, type: 'gift', st: false },
      { l: '24%', t: '6%',  w: 26, h: 38, d: 4.8, dl: -1.1, type: 'cane', mobHide: true },
      { l: '74%', t: '76%', w: 26, h: 38, d: 4.3, dl: -2.4, type: 'cane', mobHide: true }
    ].forEach(function (it, i) {
      var markup = it.type === 'cane' ? candyCaneSvg() : miniGiftSvg('w' + i, it.st);
      var node = el('div', 'nn44-float-item' + (it.mobHide ? ' nn44-mob-hide' : ''), markup);
      node.style.left = it.l;
      node.style.top = it.t;
      node.style.width = it.w + 'px';
      node.style.height = it.h + 'px';
      node.style.setProperty('--d', it.d + 's');
      node.style.setProperty('--dl', it.dl + 's');
      layer.appendChild(node);
    });
    layer.appendChild(el('div', 'nn44-win-sack', miniSackSvg('win')));
    win.appendChild(layer);
  }

  // 3. #cat-title mini gift sack + MutationObserver
  var titleSack = el('span', 'nn44-title-sack', miniSackSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleSack.parentNode !== ct) ct.appendChild(titleSack);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section background + mini sack
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn44-shop-layer');
    sl.appendChild(el('div', 'nn44-shop-sack', miniSackSvg('shop')));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): hanging gift tag on red string + tiny candy cane
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn44) return;
      card.dataset.nn44 = '1';
      var t = el('div', 'nn44-card-tag', hangingTagSvg('c' + idx));
      t.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(t);
      card.appendChild(el('div', 'nn44-card-cane', candyCaneSvg()));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
