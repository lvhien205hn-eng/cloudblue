(function () {
  if (document.documentElement.classList.contains('nn61')) return;
  document.documentElement.classList.add('nn61');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function skyMoonSleighSvg() {
    return (
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn61-moon-glow" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef9c3" stop-opacity="0.95"/>' +
      '<stop offset="45%" stop-color="#fde68a" stop-opacity="0.5"/>' +
      '<stop offset="100%" stop-color="#fde68a" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn61-moon-disc" cx="38%" cy="35%" r="65%">' +
      '<stop offset="0%" stop-color="#fffbeb"/>' +
      '<stop offset="65%" stop-color="#fde68a"/>' +
      '<stop offset="100%" stop-color="#f59e0b"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Twinkling winter stars -->' +
      '<g fill="#e0f2fe" opacity="0.82">' +
      '<circle cx="48" cy="34" r="1.6"/><circle cx="195" cy="28" r="1.4"/><circle cx="286" cy="48" r="1.8"/>' +
      '<circle cx="364" cy="24" r="1.5"/><circle cx="445" cy="44" r="1.7"/><circle cx="520" cy="30" r="2"/>' +
      '<circle cx="592" cy="52" r="1.5"/><circle cx="410" cy="68" r="1.3"/><circle cx="242" cy="72" r="1.4"/>' +
      '</g>' +
      '<!-- Luminous full moon in upper-left sky -->' +
      '<circle cx="116" cy="70" r="56" fill="url(#nn61-moon-glow)"/>' +
      '<circle cx="116" cy="70" r="30" fill="url(#nn61-moon-disc)"/>' +
      '<circle cx="106" cy="62" r="5" fill="#f59e0b" opacity="0.18"/>' +
      '<circle cx="126" cy="78" r="7" fill="#d97706" opacity="0.14"/>' +
      '<!-- Silhouette of Santa sleigh + 2 reindeer flying past the moon (outer translate, inner flight) -->' +
      '<g transform="translate(86,54) scale(0.86)">' +
      '<g class="nn61-sleigh-flight">' +
      '<!-- Gold stardust trail -->' +
      '<path d="M-28 24 Q-6 20 12 22" fill="none" stroke="#fde68a" stroke-width="2" stroke-dasharray="3 4" opacity="0.85"/>' +
      '<!-- Sleigh body -->' +
      '<path d="M8 22 L46 22 C54 22 58 14 54 10 C50 14 48 16 42 16 L24 16 C18 16 14 10 10 10 Z" fill="#991b1b" stroke="#450a0a" stroke-width="1.2"/>' +
      '<path d="M4 28 L56 28 C62 28 66 23 64 19" fill="none" stroke="#fde047" stroke-width="2.2" stroke-linecap="round"/>' +
      '<line x1="18" y1="22" x2="18" y2="28" stroke="#fde047" stroke-width="1.6"/>' +
      '<line x1="42" y1="22" x2="42" y2="28" stroke="#fde047" stroke-width="1.6"/>' +
      '<!-- Santa silhouette + gift sack -->' +
      '<circle cx="21" cy="11" r="7" fill="#7f1d1d"/>' +
      '<circle cx="34" cy="9" r="5.5" fill="#0f172a"/>' +
      '<path d="M30 5 C33 -1 40 0 42 5 Z" fill="#c8102e"/>' +
      '<circle cx="43" cy="5" r="2" fill="#ffffff"/>' +
      '<!-- Reins -->' +
      '<path d="M48 14 Q74 17 104 14" fill="none" stroke="#fde68a" stroke-width="1.2"/>' +
      '<!-- Reindeer 1 -->' +
      '<g transform="translate(74,8)" fill="#0f172a">' +
      '<ellipse cx="10" cy="10" rx="9" ry="4.2"/>' +
      '<circle cx="20" cy="4" r="3.6"/>' +
      '<path d="M19 1 L17 -5 M19 -1 L22 -4" stroke="#0f172a" stroke-width="1.2"/>' +
      '<path d="M4 13 L1 20 M8 13 L9 20 M14 13 L18 20 M16 13 L21 19" stroke="#0f172a" stroke-width="1.6" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- Lead Reindeer with red nose -->' +
      '<g transform="translate(108,4)" fill="#0f172a">' +
      '<ellipse cx="10" cy="10" rx="9" ry="4.2"/>' +
      '<circle cx="20" cy="4" r="3.6"/>' +
      '<circle cx="24" cy="4.2" r="1.8" fill="#ef4444"/>' +
      '<path d="M19 1 L17 -5 M19 -1 L22 -4" stroke="#0f172a" stroke-width="1.2"/>' +
      '<path d="M4 13 L1 20 M8 13 L9 20 M14 13 L18 20 M16 13 L21 19" stroke="#0f172a" stroke-width="1.6" stroke-linecap="round"/>' +
      '</g>' +
      '</g>' +
      '</g>' +
      '</svg>'
    );
  }

  function topLightsSvg(uid) {
    var bulbs = [
      [34, 18, '#ef4444', 'a'], [84, 30, '#fde047', 'b'], [138, 34, '#22c55e', 'a'],
      [194, 28, '#ef4444', 'b'], [246, 18, '#38bdf8', 'a'], [298, 28, '#fde047', 'b'],
      [352, 34, '#ef4444', 'a'], [406, 28, '#22c55e', 'b'], [460, 18, '#fde047', 'a'],
      [514, 28, '#ef4444', 'b'], [566, 32, '#22c55e', 'a'], [612, 20, '#fde047', 'b']
    ];
    var out =
      '<svg viewBox="0 0 640 64" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn61-bg-' + uid + '" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>' +
      '<stop offset="45%" stop-color="#fde047" stop-opacity="0.45"/>' +
      '<stop offset="100%" stop-color="#fde047" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<path d="M0 8 Q125 46 248 16 Q356 46 462 16 Q556 44 640 12" fill="none" stroke="#1e293b" stroke-width="2.4"/>';
    bulbs.forEach(function (b) {
      out +=
        '<g class="nn61-bulb-' + b[3] + '">' +
        '<circle cx="' + b[0] + '" cy="' + (b[1] + 5) + '" r="13" fill="url(#nn61-bg-' + uid + ')" opacity="0.62"/>' +
        '<rect x="' + (b[0] - 2) + '" y="' + (b[1] - 2) + '" width="4" height="4" rx="1" fill="#334155"/>' +
        '<ellipse cx="' + b[0] + '" cy="' + (b[1] + 6) + '" rx="4.2" ry="6" fill="' + b[2] + '" stroke="#ffffff" stroke-width="0.6"/>' +
        '</g>';
    });
    out += '</svg>';
    return out;
  }

  function snowyStreetSvg() {
    return (
      '<svg viewBox="0 0 640 185" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn61-lamp-g" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>' +
      '<stop offset="35%" stop-color="#fbbf24" stop-opacity="0.52"/>' +
      '<stop offset="72%" stop-color="#f59e0b" stop-opacity="0.16"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn61-wall-r" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#991b1b"/><stop offset="100%" stop-color="#580716"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn61-wall-b" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#1e3a8a"/><stop offset="100%" stop-color="#0f172a"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn61-snow" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn61-gift-r" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Left snowy Christmas townhouse -->' +
      '<g transform="translate(8,76)">' +
      '<rect x="6" y="34" width="76" height="66" rx="2" fill="url(#nn61-wall-r)" stroke="#450a0a" stroke-width="1.4"/>' +
      '<polygon points="0,36 44,4 88,36" fill="#7f1d1d" stroke="#450a0a" stroke-width="1.3"/>' +
      '<path d="M-2 36 L44 3 L90 36 Q78 42 66 36 Q54 42 44 34 Q32 42 20 36 Q8 42 -2 36 Z" fill="url(#nn61-snow)"/>' +
      '<!-- Warm glowing windows -->' +
      '<rect x="16" y="46" width="18" height="20" rx="2" fill="#fde047" stroke="#b45309" stroke-width="1.2"/>' +
      '<line x1="25" y1="46" x2="25" y2="66" stroke="#92400e" stroke-width="1.2"/>' +
      '<line x1="16" y1="56" x2="34" y2="56" stroke="#92400e" stroke-width="1.2"/>' +
      '<rect x="52" y="46" width="18" height="20" rx="2" fill="#fde047" stroke="#b45309" stroke-width="1.2"/>' +
      '<line x1="61" y1="46" x2="61" y2="66" stroke="#92400e" stroke-width="1.2"/>' +
      '<line x1="52" y1="56" x2="70" y2="56" stroke="#92400e" stroke-width="1.2"/>' +
      '<rect x="35" y="72" width="16" height="26" rx="8" fill="#451a03" stroke="#fde68a" stroke-width="1"/>' +
      '</g>' +
      '<!-- Second snowy cottage (left-mid) -->' +
      '<g transform="translate(94,104)">' +
      '<rect x="4" y="24" width="64" height="48" fill="url(#nn61-wall-b)" stroke="#0f172a" stroke-width="1.2"/>' +
      '<polygon points="-2,26 36,2 74,26" fill="#c8102e"/>' +
      '<path d="M-3 26 L36 1 L75 26 Q62 32 50 26 Q36 32 22 26 Q10 32 -3 26 Z" fill="url(#nn61-snow)"/>' +
      '<rect x="14" y="34" width="15" height="16" rx="2" fill="#fde047"/>' +
      '<rect x="42" y="34" width="15" height="16" rx="2" fill="#fbbf24"/>' +
      '</g>' +
      '<!-- Right snowy townhouses -->' +
      '<g transform="translate(476,102)">' +
      '<rect x="4" y="24" width="66" height="50" fill="url(#nn61-wall-b)" stroke="#0f172a" stroke-width="1.2"/>' +
      '<polygon points="-2,26 37,2 76,26" fill="#14532d"/>' +
      '<path d="M-3 26 L37 1 L77 26 Q64 32 50 26 Q37 32 22 26 Q10 32 -3 26 Z" fill="url(#nn61-snow)"/>' +
      '<rect x="14" y="34" width="16" height="17" rx="2" fill="#fde047"/>' +
      '<rect x="42" y="34" width="16" height="17" rx="2" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(546,74)">' +
      '<rect x="6" y="34" width="78" height="68" fill="url(#nn61-wall-r)" stroke="#450a0a" stroke-width="1.4"/>' +
      '<polygon points="0,36 45,4 90,36" fill="#7f1d1d"/>' +
      '<path d="M-2 36 L45 3 L92 36 Q78 42 66 36 Q54 42 44 34 Q32 42 20 36 Q8 42 -2 36 Z" fill="url(#nn61-snow)"/>' +
      '<rect x="16" y="48" width="18" height="20" rx="2" fill="#fde047" stroke="#b45309" stroke-width="1.2"/>' +
      '<rect x="52" y="48" width="18" height="20" rx="2" fill="#fbbf24" stroke="#b45309" stroke-width="1.2"/>' +
      '<line x1="25" y1="48" x2="25" y2="68" stroke="#92400e" stroke-width="1.2"/>' +
      '<line x1="61" y1="48" x2="61" y2="68" stroke="#92400e" stroke-width="1.2"/>' +
      '</g>' +
      '<!-- Festive roof string draped between cottages -->' +
      '<path d="M164 128 Q320 156 476 126" fill="none" stroke="#1e293b" stroke-width="1.8"/>' +
      '<g class="nn61-bulb-a">' +
      '<circle cx="212" cy="138" r="3.6" fill="#ef4444"/><circle cx="284" cy="144" r="3.6" fill="#22c55e"/>' +
      '<circle cx="356" cy="144" r="3.6" fill="#ef4444"/><circle cx="428" cy="136" r="3.6" fill="#fde047"/>' +
      '</g>' +
      '<g class="nn61-bulb-b">' +
      '<circle cx="248" cy="142" r="3.6" fill="#fde047"/><circle cx="320" cy="145" r="3.6" fill="#ef4444"/>' +
      '<circle cx="392" cy="141" r="3.6" fill="#22c55e"/>' +
      '</g>' +
      '<!-- Snowy road ground -->' +
      '<path d="M0 162 Q160 152 320 162 Q480 172 640 158 L640 185 L0 185 Z" fill="url(#nn61-snow)"/>' +
      '<!-- Left Cast-Iron Street Lamp with warm golden bokeh halo & red bow -->' +
      '<g transform="translate(88,18)">' +
      '<circle class="nn61-lamp-halo" cx="20" cy="30" r="50" fill="url(#nn61-lamp-g)"/>' +
      '<rect x="17" y="42" width="6" height="114" fill="#1e293b"/>' +
      '<rect x="11" y="148" width="18" height="10" rx="3" fill="#0f172a"/>' +
      '<polygon points="10,44 30,44 33,22 7,22" fill="#fef08a" stroke="#0f172a" stroke-width="2"/>' +
      '<polygon points="5,22 20,10 35,22" fill="#0f172a"/>' +
      '<path d="M7 21 L20 11 L33 21 Z" fill="#ffffff" opacity="0.85"/>' +
      '<!-- Red festive bow on lamp post -->' +
      '<path d="M20 56 C10 48 6 58 16 60 Z M20 56 C30 48 34 58 24 60 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="20" cy="57" r="3.2" fill="#fde047"/>' +
      '</g>' +
      '<!-- Right Cast-Iron Street Lamp with warm golden bokeh halo & red bow -->' +
      '<g transform="translate(512,18)">' +
      '<circle class="nn61-lamp-halo" style="--dl:-1.4s" cx="20" cy="30" r="50" fill="url(#nn61-lamp-g)"/>' +
      '<rect x="17" y="42" width="6" height="114" fill="#1e293b"/>' +
      '<rect x="11" y="148" width="18" height="10" rx="3" fill="#0f172a"/>' +
      '<polygon points="10,44 30,44 33,22 7,22" fill="#fef08a" stroke="#0f172a" stroke-width="2"/>' +
      '<polygon points="5,22 20,10 35,22" fill="#0f172a"/>' +
      '<path d="M7 21 L20 11 L33 21 Z" fill="#ffffff" opacity="0.85"/>' +
      '<path d="M20 56 C10 48 6 58 16 60 Z M20 56 C30 48 34 58 24 60 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<circle cx="20" cy="57" r="3.2" fill="#fde047"/>' +
      '</g>' +
      '<!-- Red gift boxes nestled by both street lamps -->' +
      '<g transform="translate(122,138)">' +
      '<rect x="2" y="12" width="38" height="28" rx="3.5" fill="url(#nn61-gift-r)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="0" y="7" width="42" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="18" y="7" width="6" height="33" fill="#fde047"/>' +
      '<rect x="2" y="23" width="38" height="5" fill="#fde047"/>' +
      '<path d="M21 7 C13 -1 8 4 16 7 M21 7 C29 -1 34 4 26 7" fill="none" stroke="#f5b400" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(468,140)">' +
      '<rect x="2" y="11" width="36" height="26" rx="3.5" fill="url(#nn61-gift-r)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="0" y="6" width="40" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="17" y="6" width="6" height="31" fill="#fde047"/>' +
      '<rect x="2" y="21" width="36" height="5" fill="#fde047"/>' +
      '<path d="M20 6 C12 -1 7 4 15 6 M20 6 C28 -1 33 4 25 6" fill="none" stroke="#f5b400" stroke-width="2.5" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniLampSvg(uid) {
    return (
      '<svg viewBox="0 0 36 46" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn61-ml-' + uid + '" cx="50%" cy="40%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<circle cx="18" cy="14" r="14" fill="url(#nn61-ml-' + uid + ')"/>' +
      '<rect x="16" y="20" width="4" height="22" fill="#1e293b"/>' +
      '<rect x="12" y="40" width="12" height="4" rx="2" fill="#0f172a"/>' +
      '<polygon points="12,21 24,21 26,10 10,10" fill="#fef08a" stroke="#0f172a" stroke-width="1.5"/>' +
      '<polygon points="8,10 18,3 28,10" fill="#0f172a"/>' +
      '<path d="M18 27 C12 22 10 28 15 29 Z M18 27 C24 22 26 28 21 29 Z" fill="#e11d2e"/>' +
      '<circle cx="18" cy="27" r="2" fill="#fde047"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn61-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn61-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="3" y="10" width="32" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="10" width="6" height="26" fill="#fde047"/>' +
      '<rect x="5" y="23" width="28" height="4.5" fill="#fde047"/>' +
      '<path d="M19 10 C12 2 7 7 14 10 M19 10 C26 2 31 7 24 10" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win midnight street scene
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn61-win-layer');
    layer.appendChild(el('div', 'nn61-sky-svg', skyMoonSleighSvg()));
    [
      [14, 48, 22, 'rgba(253, 224, 71, 0.52)', 3.4, -0.4],
      [84, 42, 24, 'rgba(251, 191, 36, 0.48)', 3.8, -1.6],
      [26, 20, 14, 'rgba(239, 68, 68, 0.44)', 3.2, -0.9],
      [74, 18, 16, 'rgba(56, 189, 248, 0.42)', 4.0, -2.0],
      [92, 26, 14, 'rgba(253, 224, 71, 0.45)', 3.5, -1.1]
    ].forEach(function (b, i) {
      var dot = el('span', 'nn61-bokeh' + (i >= 3 ? ' nn61-mob-hide' : ''));
      dot.style.left = b[0] + '%';
      dot.style.top = b[1] + '%';
      dot.style.width = b[2] + 'px';
      dot.style.height = b[2] + 'px';
      dot.style.background = b[3];
      dot.style.setProperty('--d', b[4] + 's');
      dot.style.setProperty('--dl', b[5] + 's');
      layer.appendChild(dot);
    });
    layer.appendChild(el('div', 'nn61-street-svg', snowyStreetSvg()));
    layer.appendChild(el('div', 'nn61-mist'));
    layer.appendChild(el('div', 'nn61-top-lights', topLightsSvg('hero')));
    win.appendChild(layer);
  }

  // 2. #cat-title miniature glowing street lamp
  var titleLamp = el('span', 'nn61-title-lamp', miniLampSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleLamp.parentNode !== ct) ct.appendChild(titleLamp);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop warm night ambiance + top LED garland
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn61-shop-layer');
    sl.appendChild(el('div', 'nn61-shop-string', topLightsSvg('shop')));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn61) return;
      card.dataset.nn61 = '1';
      card.appendChild(el('div', 'nn61-card-lamp', miniLampSvg('c' + idx)));
      card.appendChild(el('div', 'nn61-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
