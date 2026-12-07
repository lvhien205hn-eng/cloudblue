(function () {
  if (document.documentElement.classList.contains('nn57')) return;
  document.documentElement.classList.add('nn57');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Cute Santa skydiving under a red-and-gold parachute hugging a bulging red gift sack
  function santaSkydiverSvg(uid) {
    return (
      '<svg viewBox="0 0 166 230" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn57-cr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn57-gd-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn57-sk-' + uid + '" cx="42%" cy="38%" r="60%">' +
      '<stop offset="0%" stop-color="#ffe7db"/><stop offset="100%" stop-color="#f3b699"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Parachute harness lines -->' +
      '<g stroke="#92400e" stroke-width="1.6" opacity="0.85">' +
      '<line x1="18" y1="68" x2="66" y2="132"/><line x1="48" y1="70" x2="74" y2="132"/>' +
      '<line x1="118" y1="70" x2="92" y2="132"/><line x1="148" y1="68" x2="100" y2="132"/>' +
      '</g>' +
      '<!-- Big Scalloped Red-and-Gold Parachute Canopy -->' +
      '<path d="M12 72 C12 20 44 6 83 6 C122 6 154 20 154 72 Q136 62 118 72 Q100 62 83 72 Q66 62 48 72 Q30 62 12 72 Z" fill="url(#nn57-cr-' + uid + ')" stroke="#7f1d1d" stroke-width="2"/>' +
      '<path d="M48 72 C48 30 63 10 83 6 C72 24 68 46 66 68 Q57 64 48 72 Z" fill="#ffffff" opacity="0.92"/>' +
      '<path d="M118 72 C118 30 103 10 83 6 C94 24 98 46 100 68 Q109 64 118 72 Z" fill="#ffffff" opacity="0.92"/>' +
      '<path d="M12 72 Q30 62 48 72 Q66 62 83 72 Q100 62 118 72 Q136 62 154 72" fill="none" stroke="#fde047" stroke-width="2.4"/>' +
      '<circle cx="83" cy="6" r="4.5" fill="#fde047" stroke="#92400e" stroke-width="1.1"/>' +

      '<!-- Plump Skydiving Santa Claus hugging his gift sack -->' +
      '<g transform="translate(36,112)">' +
      '<!-- Dangling legs & shiny black boots -->' +
      '<rect x="30" y="76" width="14" height="20" rx="5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="52" y="76" width="14" height="20" rx="5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="28" y="88" width="18" height="6" rx="3" fill="#ffffff"/>' +
      '<rect x="50" y="88" width="18" height="6" rx="3" fill="#ffffff"/>' +
      '<path d="M28 94 L44 94 L44 106 L22 106 C18 106 18 96 28 94 Z" fill="#1e293b"/>' +
      '<path d="M52 94 L68 94 L74 106 L52 106 Z" fill="#1e293b"/>' +
      '<!-- Santa Coat & Belt -->' +
      '<ellipse cx="48" cy="60" rx="26" ry="24" fill="url(#nn57-cr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="22" y="60" width="52" height="9" fill="#1e293b"/>' +
      '<rect x="40" y="57" width="16" height="15" rx="3" fill="url(#nn57-gd-' + uid + ')" stroke="#92400e" stroke-width="1.3"/>' +
      '<rect x="44" y="61" width="8" height="7" rx="1.5" fill="#1e293b"/>' +
      '<rect x="23" y="76" width="50" height="8" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<!-- Arms holding harness & hugging red gift sack -->' +
      '<path d="M26 50 L16 24" stroke="#c8102e" stroke-width="10" stroke-linecap="round"/>' +
      '<circle cx="16" cy="24" r="5.5" fill="#ffffff"/><circle cx="15" cy="20" r="4.8" fill="#c8102e"/>' +
      '<path d="M70 50 L80 24" stroke="#c8102e" stroke-width="10" stroke-linecap="round"/>' +
      '<circle cx="80" cy="24" r="5.5" fill="#ffffff"/><circle cx="81" cy="20" r="4.8" fill="#c8102e"/>' +
      '<!-- Bulging Red Gift Sack slung beside Santa -->' +
      '<ellipse cx="78" cy="64" rx="18" ry="20" fill="#8b0d1f" stroke="#580716" stroke-width="1.4"/>' +
      '<rect x="68" y="42" width="16" height="14" rx="2" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<rect x="74.5" y="42" width="3" height="14" fill="#c8102e"/>' +
      '<rect x="70" y="47" width="16" height="4" rx="2" fill="#f5b400"/>' +
      '<!-- Santa Head, Beard & Hat -->' +
      '<circle cx="48" cy="26" r="17" fill="url(#nn57-sk-' + uid + ')" stroke="#d99272" stroke-width="1"/>' +
      '<circle cx="42" cy="24" r="2.3" fill="#1e293b"/><circle cx="54" cy="24" r="2.3" fill="#1e293b"/>' +
      '<circle cx="37" cy="28" r="3.4" fill="#fb7185" opacity="0.55"/><circle cx="59" cy="28" r="3.4" fill="#fb7185" opacity="0.55"/>' +
      '<circle cx="48" cy="27.5" r="3.2" fill="#ef4444"/>' +
      '<path d="M31 29 C28 45 38 54 48 54 C58 54 68 45 65 29 C58 34 38 34 31 29 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<path d="M31 18 C34 1 54 -2 67 10 C60 12 58 16 59 19 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="30" y="15" width="34" height="7" rx="3.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<circle cx="68" cy="11" r="5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '</g>' +
      '</svg>'
    );
  }

  // Vintage Red Biplane pulling "Ho Ho Ho!" crimson-gold ribbon banner
  function biplaneBannerSvg(uid) {
    return (
      '<svg viewBox="0 0 284 62" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn57-pl-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient></defs>' +
      '<!-- Tow rope connecting plane to banner -->' +
      '<line x1="158" y1="30" x2="190" y2="30" stroke="#92400e" stroke-width="1.8" stroke-dasharray="4 3"/>' +
      '<!-- Fluttering "Ho Ho Ho!" Red Banner with swallowtail -->' +
      '<path d="M8 15 Q56 9 104 16 Q134 20 160 15 L160 45 Q134 49 104 45 Q56 39 8 45 L22 30 Z" fill="url(#nn57-pl-' + uid + ')" stroke="#fde68a" stroke-width="2" stroke-linejoin="round"/>' +
      '<text x="90" y="35.5" text-anchor="middle" font-family="Georgia, serif" font-size="17" font-weight="700" fill="#fef08a" letter-spacing="1">Ho Ho Ho!</text>' +
      '<!-- Cute Vintage Red Biplane flying right -->' +
      '<g transform="translate(184,8)">' +
      '<!-- Tail fin & fuselage -->' +
      '<path d="M8 20 L16 8 L26 20 Z" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<path d="M10 22 C28 16 64 16 84 22 C88 24 88 30 84 32 C64 36 28 34 10 28 Z" fill="url(#nn57-pl-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<!-- Gold stripe & star -->' +
      '<line x1="20" y1="26" x2="78" y2="26" stroke="#fde047" stroke-width="2.4"/>' +
      '<!-- Upper & lower wings + struts -->' +
      '<rect x="38" y="8" width="32" height="6" rx="3" fill="#ef4444" stroke="#fde68a" stroke-width="1.2"/>' +
      '<rect x="40" y="34" width="28" height="5" rx="2.5" fill="#991b1b" stroke="#fde68a" stroke-width="1"/>' +
      '<line x1="46" y1="14" x2="46" y2="34" stroke="#fde68a" stroke-width="1.8"/>' +
      '<line x1="62" y1="14" x2="62" y2="34" stroke="#fde68a" stroke-width="1.8"/>' +
      '<!-- Spinning propeller & nose cone -->' +
      '<ellipse cx="90" cy="26" rx="3" ry="13" fill="#fde68a" opacity="0.72"/>' +
      '<circle cx="88" cy="26" r="3.5" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<!-- Landing wheel -->' +
      '<line x1="58" y1="36" x2="62" y2="44" stroke="#7f1d1d" stroke-width="2"/>' +
      '<circle cx="62" cy="44" r="4" fill="#1e293b" stroke="#fde047" stroke-width="1"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniParachuteGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 64 86" width="100%" height="100%" xmlns="' + NS + '">' +
      '<line x1="12" y1="30" x2="26" y2="54" stroke="#92400e" stroke-width="1.3"/>' +
      '<line x1="52" y1="30" x2="38" y2="54" stroke="#92400e" stroke-width="1.3"/>' +
      '<path d="M8 32 C8 11 20 4 32 4 C44 4 56 11 56 32 Q44 26 32 32 Q20 26 8 32 Z" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<path d="M22 31 C22 14 27 6 32 4 C37 6 42 14 42 31 Q32 27 22 31 Z" fill="#ffffff" opacity="0.9"/>' +
      '<rect x="19" y="55" width="26" height="22" rx="3.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="17" y="50" width="30" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="29.5" y="50" width="5" height="27" fill="#fde047"/>' +
      '<rect x="19" y="63" width="26" height="4.5" fill="#fde047"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Red biplane pulling "Ho Ho Ho!", skydiving Santa & trailing gift parachutes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn57-win-layer');
    layer.appendChild(el('div', 'nn57-plane-wrap', biplaneBannerSvg('hero')));
    layer.appendChild(el('div', 'nn57-santa-chute', santaSkydiverSvg('hero')));
    [
      { l: '6%',  t: '22%', w: 50, h: 68, d: 4.5, dl: -0.5 },
      { l: '12%', t: '66%', w: 48, h: 64, d: 4.9, dl: -1.7 },
      { l: '68%', t: '68%', w: 46, h: 62, d: 4.3, dl: -1.0, mobHide: true }
    ].forEach(function (g, i) {
      var n = el('div', 'nn57-gift-chute' + (g.mobHide ? ' nn57-mob-hide' : ''), miniParachuteGiftSvg('g' + i));
      n.style.left = g.l;
      n.style.top = g.t;
      n.style.width = g.w + 'px';
      n.style.height = g.h + 'px';
      n.style.setProperty('--d', g.d + 's');
      n.style.setProperty('--dl', g.dl + 's');
      layer.appendChild(n);
    });
    win.appendChild(layer);
  }

  // 2. #cat-title mini parachute gift + MutationObserver
  var titleIcon = el('span', 'nn57-title-icon', miniParachuteGiftSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleIcon.parentNode !== ct) ct.appendChild(titleIcon);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section backdrop + red biplane pulling "Ho Ho Ho!"
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn57-shop-layer');
    sl.appendChild(el('div', 'nn57-shop-plane', biplaneBannerSvg('shop')));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn57) return;
      card.dataset.nn57 = '1';
      var ch = el('div', 'nn57-card-chute', miniParachuteGiftSvg('c' + idx));
      ch.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(ch);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
