(function () {
  if (document.documentElement.classList.contains('nn46')) return;
  document.documentElement.classList.add('nn46');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function parachuteGiftSvg(uid, altBox) {
    return (
      '<svg viewBox="0 0 76 102" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn46-cr-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn46-gd-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Parachute suspension cords -->' +
      '<g stroke="#92400e" stroke-width="1.3" opacity="0.82">' +
      '<line x1="10" y1="36" x2="31" y2="66"/><line x1="25" y1="37" x2="35" y2="66"/>' +
      '<line x1="51" y1="37" x2="41" y2="66"/><line x1="66" y1="36" x2="45" y2="66"/>' +
      '</g>' +
      '<!-- Scalloped Red-and-White Striped Parachute Canopy -->' +
      '<path d="M6 38 C6 13 21 4 38 4 C55 4 70 13 70 38 Q62 32 54 38 Q46 32 38 38 Q30 32 22 38 Q14 32 6 38 Z" fill="url(#nn46-cr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<!-- White parachute panels -->' +
      '<path d="M22 38 C22 18 29 6 38 4 C33 14 31 26 30 35 Q26 33 22 38 Z" fill="#ffffff" opacity="0.94"/>' +
      '<path d="M54 38 C54 18 47 6 38 4 C43 14 45 26 46 35 Q50 33 54 38 Z" fill="#ffffff" opacity="0.94"/>' +
      '<!-- Gold canopy trim & top finial -->' +
      '<path d="M6 38 Q14 32 22 38 Q30 32 38 38 Q46 32 54 38 Q62 32 70 38" fill="none" stroke="#fde68a" stroke-width="1.6"/>' +
      '<circle cx="38" cy="4" r="3" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
      '<!-- Dangling Glossy Red Gift Box -->' +
      '<rect x="22" y="67" width="32" height="27" rx="4" fill="' + (altBox ? '#fffdf9' : 'url(#nn46-cr-' + uid + ')') + '" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="19" y="61" width="38" height="9" rx="3" fill="' + (altBox ? '#e11d2e' : '#ef4444') + '" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="35" y="61" width="6" height="33" fill="' + (altBox ? '#c8102e' : 'url(#nn46-gd-' + uid + ')') + '"/>' +
      '<rect x="22" y="77" width="32" height="5.5" fill="' + (altBox ? '#c8102e' : 'url(#nn46-gd-' + uid + ')') + '"/>' +
      '<path d="M38 61 C28 51 22 57 31 61 Z M38 61 C48 51 54 57 45 61 Z" fill="' + (altBox ? '#fde047' : 'url(#nn46-gd-' + uid + ')') + '" stroke="#92400e" stroke-width="0.9"/>' +
      '<circle cx="38" cy="61" r="2.8" fill="#fef08a" stroke="#b45309" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Parachuting gifts inside .m3h-win (5 parachutes)
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn46-win-layer');
    [
      { l: '4%',  t: '4%',  w: 68, h: 90, d: 4.8, dl: -0.4, alt: false },
      { l: '24%', t: '1%',  w: 58, h: 78, d: 5.4, dl: -1.6, alt: true, mobHide: true },
      { l: '80%', t: '4%',  w: 72, h: 96, d: 5.0, dl: -0.9, alt: false },
      { l: '8%',  t: '66%', w: 60, h: 80, d: 4.6, dl: -2.1, alt: true },
      { l: '84%', t: '66%', w: 62, h: 82, d: 5.2, dl: -1.3, alt: false }
    ].forEach(function (c, i) {
      var node = el('div', 'nn46-chute' + (c.mobHide ? ' nn46-mob-hide' : ''), parachuteGiftSvg('w' + i, c.alt));
      node.style.left = c.l;
      node.style.top = c.t;
      node.style.width = c.w + 'px';
      node.style.height = c.h + 'px';
      node.style.setProperty('--d', c.d + 's');
      node.style.setProperty('--dl', c.dl + 's');
      layer.appendChild(node);
    });
    win.appendChild(layer);
  }

  // 2. 2 extra parachutes floating in the empty hero sky gap between text & .m3h-stage (PC only)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    [
      { l: '45%', t: '14px', w: 62, h: 84, d: 5.6, dl: -0.7, alt: false },
      { l: '36%', b: '14px', w: 56, h: 76, d: 4.9, dl: -1.9, alt: true }
    ].forEach(function (hc, i) {
      var n = el('div', 'nn46-hero-chute', parachuteGiftSvg('h' + i, hc.alt));
      n.style.left = hc.l;
      if (hc.t) n.style.top = hc.t;
      if (hc.b) n.style.bottom = hc.b;
      n.style.width = hc.w + 'px';
      n.style.height = hc.h + 'px';
      n.style.setProperty('--d', hc.d + 's');
      n.style.setProperty('--dl', hc.dl + 's');
      hero.appendChild(n);
    });
  }

  // 3. #cat-title mini parachute icon + MutationObserver
  var titleChute = el('span', 'nn46-title-chute', parachuteGiftSvg('ttl', false));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleChute.parentNode !== ct) ct.appendChild(titleChute);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section: 2 red-white gift parachutes landing smoothly at top of #shop
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn46-shop-layer');
    [
      { l: '20%', t: '88px', w: 64, h: 86, d: 5.0, dl: -0.5, alt: false },
      { r: '18%', t: '92px', w: 66, h: 88, d: 5.5, dl: -1.8, alt: true }
    ].forEach(function (sc, i) {
      var n = el('div', 'nn46-shop-chute', parachuteGiftSvg('s' + i, sc.alt));
      if (sc.l) n.style.left = sc.l;
      if (sc.r) n.style.right = sc.r;
      n.style.top = sc.t;
      n.style.width = sc.w + 'px';
      n.style.height = sc.h + 'px';
      n.style.setProperty('--d', sc.d + 's');
      n.style.setProperty('--dl', sc.dl + 's');
      sl.appendChild(n);
    });
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn46) return;
      card.dataset.nn46 = '1';
      var ch = el('div', 'nn46-card-chute', parachuteGiftSvg('c' + idx, idx % 2 === 1));
      ch.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
      card.appendChild(ch);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
