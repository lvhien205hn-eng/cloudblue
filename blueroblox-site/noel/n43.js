(function () {
  if (document.documentElement.classList.contains('nn43')) return;
  document.documentElement.classList.add('nn43');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Cute generic Santa peeking from right edge, waving one hand and hugging a glossy red gift box
  function peekingSantaSvg(uid) {
    return (
      '<svg viewBox="0 0 210 245" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn43-suit-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="48%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn43-skin-' + uid + '" cx="42%" cy="36%" r="62%">' +
      '<stop offset="0%" stop-color="#ffe7db"/><stop offset="72%" stop-color="#f8c1a7"/><stop offset="100%" stop-color="#e89e7c"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn43-beard-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="75%" stop-color="#f8fafc"/><stop offset="100%" stop-color="#dbeafe"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn43-gld-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Waving left arm & red mitten -->' +
      '<g class="nn43-wave-hand">' +
      '<path d="M114 134 C82 118 62 96 54 70" fill="none" stroke="url(#nn43-suit-' + uid + ')" stroke-width="26" stroke-linecap="round"/>' +
      '<rect x="38" y="64" width="28" height="14" rx="7" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3" transform="rotate(-18 52 71)"/>' +
      '<ellipse cx="46" cy="52" rx="14" ry="16" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5" transform="rotate(-14 46 52)"/>' +
      '<ellipse cx="59" cy="54" rx="7" ry="5.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.3" transform="rotate(24 59 54)"/>' +
      '<path d="M41 44 C43 40 48 40 49 44" fill="none" stroke="#fca5a5" stroke-width="2" stroke-linecap="round" opacity="0.7"/>' +
      '</g>' +
      '<!-- Santa red coat torso & black belt peeking from right edge -->' +
      '<path d="M210 116 C168 112 132 132 122 174 L118 232 L210 232 Z" fill="url(#nn43-suit-' + uid + ')" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="119" y="182" width="91" height="16" fill="#1e293b"/>' +
      '<rect x="148" y="178" width="24" height="24" rx="4" fill="url(#nn43-gld-' + uid + ')" stroke="#92400e" stroke-width="1.6"/>' +
      '<rect x="154" y="184" width="12" height="12" rx="2" fill="#1e293b"/>' +
      '<!-- Fluffy white coat trim -->' +
      '<rect x="116" y="218" width="94" height="16" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<!-- Santa round rosy head -->' +
      '<g transform="translate(82,16)">' +
      '<!-- Ears -->' +
      '<circle cx="24" cy="64" r="9" fill="#f8c1a7" stroke="#d99272" stroke-width="1"/>' +
      '<circle cx="102" cy="64" r="9" fill="#f8c1a7" stroke="#d99272" stroke-width="1"/>' +
      '<!-- Face -->' +
      '<circle cx="63" cy="62" r="39" fill="url(#nn43-skin-' + uid + ')" stroke="#d99272" stroke-width="1.3"/>' +
      '<!-- Warm rosy cheeks -->' +
      '<ellipse cx="42" cy="70" rx="9" ry="6" fill="#fb7185" opacity="0.52"/>' +
      '<ellipse cx="84" cy="70" rx="9" ry="6" fill="#fb7185" opacity="0.52"/>' +
      '<!-- Fluffy eyebrows -->' +
      '<path d="M38 48 Q47 42 56 47" fill="none" stroke="#ffffff" stroke-width="5.5" stroke-linecap="round"/>' +
      '<path d="M70 47 Q79 42 88 48" fill="none" stroke="#ffffff" stroke-width="5.5" stroke-linecap="round"/>' +
      '<!-- Cheerful twinkling eyes -->' +
      '<circle cx="48" cy="58" r="4.8" fill="#1e293b"/><circle cx="49.8" cy="56.2" r="1.8" fill="#ffffff"/>' +
      '<circle cx="78" cy="58" r="4.8" fill="#1e293b"/><circle cx="79.8" cy="56.2" r="1.8" fill="#ffffff"/>' +
      '<!-- Big fluffy white beard -->' +
      '<path d="M23 68 C18 96 36 124 63 126 C90 124 108 96 103 68 C94 78 82 78 72 76 C66 75 60 75 54 76 C44 78 32 78 23 68 Z" fill="url(#nn43-beard-' + uid + ')" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '<!-- Smile tucked under mustache -->' +
      '<path d="M55 83 Q63 91 71 83" fill="#be123c" stroke="#881337" stroke-width="1.2"/>' +
      '<!-- Curly white mustache -->' +
      '<path d="M63 72 C52 65 36 70 35 79 C44 82 56 80 63 75 C70 80 82 82 91 79 C90 70 74 65 63 72 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<!-- Cute round red nose -->' +
      '<circle cx="63" cy="68" r="7" fill="#ef4444" stroke="#b91c1c" stroke-width="1.1"/>' +
      '<circle cx="60.5" cy="65.8" r="2.2" fill="#fecaca" opacity="0.8"/>' +
      '<!-- Iconic Red Santa Hat -->' +
      '<path d="M22 44 C26 6 62 -4 96 14 C110 22 118 36 112 52 C100 42 94 34 86 36 C68 38 42 40 22 44 Z" fill="url(#nn43-suit-' + uid + ')" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<path d="M38 22 C54 12 76 12 92 20" fill="none" stroke="#fca5a5" stroke-width="3" stroke-linecap="round" opacity="0.45"/>' +
      '<!-- Fluffy fur hat brim -->' +
      '<path d="M18 42 C36 33 90 33 106 42 C110 47 108 55 101 56 C82 50 44 50 24 56 C17 55 15 47 18 42 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '<!-- Bouncing white pom-pom -->' +
      '<circle class="nn43-hat-pom" cx="112" cy="54" r="10.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '</g>' +
      '<!-- Glossy red gift box hugged in Santa\'s other hand -->' +
      '<g transform="translate(72,148) rotate(-8 42 42)">' +
      '<rect x="8" y="20" width="66" height="52" rx="6" fill="url(#nn43-suit-' + uid + ')" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="4" y="10" width="74" height="15" rx="4.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="35" y="10" width="12" height="62" fill="url(#nn43-gld-' + uid + ')"/>' +
      '<rect x="8" y="40" width="66" height="10" fill="url(#nn43-gld-' + uid + ')"/>' +
      '<path d="M41 10 C25 -6 14 4 30 10 Z" fill="url(#nn43-gld-' + uid + ')" stroke="#92400e" stroke-width="1.1"/>' +
      '<path d="M41 10 C57 -6 68 4 52 10 Z" fill="url(#nn43-gld-' + uid + ')" stroke="#92400e" stroke-width="1.1"/>' +
      '<circle cx="41" cy="10" r="4.8" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '<!-- Santa mitten holding the gift -->' +
      '<ellipse cx="74" cy="48" rx="12" ry="11" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="74" y="39" width="10" height="18" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function santaHatSvg(uid) {
    return (
      '<svg viewBox="0 0 54 46" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn43-hg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient></defs>' +
      '<path d="M7 33 C11 10 30 4 46 15 C42 18 39 23 40 28 C30 27 18 28 7 33 Z" fill="url(#nn43-hg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<path d="M16 17 C24 11 33 11 40 16" fill="none" stroke="#fca5a5" stroke-width="2" stroke-linecap="round" opacity="0.5"/>' +
      '<rect x="4" y="29" width="38" height="10" rx="5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<circle cx="46" cy="18" r="5.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 42 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="16" width="30" height="24" rx="3.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="4" y="11" width="34" height="8" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="18" y="11" width="6" height="29" fill="#fde047"/>' +
      '<rect x="6" y="25" width="30" height="5" fill="#fde047"/>' +
      '<path d="M21 11 C13 2 7 7 15 11 M21 11 C29 2 35 7 27 11" fill="none" stroke="#f5b400" stroke-width="2.6" stroke-linecap="round"/>' +
      '<circle cx="21" cy="11" r="2.6" fill="#fef9c3" stroke="#b45309" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): Santa peeking & waving from right edge + bottom-left gifts + top-left holly
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn43-win-layer');
    layer.appendChild(el('div', 'nn43-santa-peek', peekingSantaSvg('hero')));
    layer.appendChild(el('div', 'nn43-top-holly',
      '<svg viewBox="0 0 170 68" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L150 0 Q100 32 46 28 Q22 46 0 58 Z" fill="#c8102e" opacity="0.9"/>' +
      '<path d="M0 54 Q26 42 50 24 Q102 28 148 0" fill="none" stroke="#fde68a" stroke-width="2.4"/>' +
      '<path d="M28 24 C16 14 6 20 8 30 C18 28 22 34 28 28 Z" fill="#15803d" stroke="#14532d" stroke-width="1"/>' +
      '<path d="M36 22 C46 10 58 14 58 24 C48 24 44 30 36 26 Z" fill="#166534" stroke="#14532d" stroke-width="1"/>' +
      '<circle cx="32" cy="24" r="5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="26" cy="29" r="4" fill="#c8102e" stroke="#7f1d1d" stroke-width="0.9"/>' +
      '<circle cx="38" cy="29" r="4" fill="#dc2626" stroke="#7f1d1d" stroke-width="0.9"/>' +
      '</svg>'
    ));
    layer.appendChild(el('div', 'nn43-left-gifts',
      '<svg viewBox="0 0 140 94" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g transform="translate(8,22)">' +
      '<rect x="4" y="16" width="58" height="46" rx="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="9" width="64" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="28" y="9" width="10" height="53" fill="#fde047"/>' +
      '<rect x="4" y="34" width="58" height="8" fill="#fde047"/>' +
      '<path d="M33 9 C21 -4 14 4 26 9 M33 9 C45 -4 52 4 40 9" fill="none" stroke="#f5b400" stroke-width="3.2" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(74,40)">' +
      '<rect x="4" y="12" width="46" height="36" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.5"/>' +
      '<rect x="1" y="7" width="52" height="9" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="23" y="7" width="8" height="41" fill="#c8102e"/>' +
      '<rect x="4" y="26" width="46" height="7" fill="#c8102e"/>' +
      '<path d="M27 7 C18 -2 12 4 21 7 M27 7 C36 -2 42 4 33 7" fill="none" stroke="#fde047" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    ));
    [
      [48, 12, 16, 2.6, -0.3], [62, 22, 14, 2.9, -1.2],
      [24, 52, 14, 2.7, -0.8], [68, 76, 15, 3.1, -1.6]
    ].forEach(function (s, i) {
      var sp = el('span', 'nn43-spark' + (i >= 2 ? ' nn43-mob-hide' : ''),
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

  // 2. #cat-title tilted mini Santa hat + MutationObserver
  var titleHat = el('span', 'nn43-title-hat', santaHatSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleHat.parentNode !== ct) ct.appendChild(titleHat);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section backdrop + mini peeking Santa
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn43-shop-layer');
    sl.appendChild(el('div', 'nn43-shop-santa', peekingSantaSvg('shop')));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn43) return;
      card.dataset.nn43 = '1';
      var h = el('div', 'nn43-card-hat', santaHatSvg('c' + idx));
      h.style.setProperty('--dl', (-idx * 0.55).toFixed(2) + 's');
      card.appendChild(h);
      card.appendChild(el('div', 'nn43-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
