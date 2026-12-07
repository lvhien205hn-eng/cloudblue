(function () {
  if (document.documentElement.classList.contains('nn66')) return;
  document.documentElement.classList.add('nn66');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function skySvg() {
    return (
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn66-mglow" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef9c3" stop-opacity="0.9"/>' +
      '<stop offset="48%" stop-color="#fde68a" stop-opacity="0.38"/>' +
      '<stop offset="100%" stop-color="#fde68a" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<g fill="#e0f2fe" opacity="0.88">' +
      '<circle cx="44" cy="36" r="1.8"/><circle cx="118" cy="24" r="1.4"/><circle cx="186" cy="52" r="1.7"/>' +
      '<circle cx="256" cy="28" r="1.5"/><circle cx="332" cy="44" r="1.9"/><circle cx="418" cy="22" r="1.5"/>' +
      '<circle cx="484" cy="58" r="1.4"/><circle cx="596" cy="34" r="1.8"/><circle cx="294" cy="70" r="1.3"/>' +
      '</g>' +
      '<path d="M158 24 L160.5 31 L167 33.5 L160.5 36 L158 43 L155.5 36 L149 33.5 L155.5 31 Z" fill="#fde047"/>' +
      '<path d="M388 46 L390 51 L395 53 L390 55 L388 60 L386 55 L381 53 L386 51 Z" fill="#bae6fd"/>' +
      '<!-- Glowing crescent moon in upper-right sky -->' +
      '<circle cx="546" cy="58" r="46" fill="url(#nn66-mglow)"/>' +
      '<path d="M554 34 A24 24 0 1 0 568 74 A20 20 0 1 1 554 34 Z" fill="#fef08a"/>' +
      '</svg>'
    );
  }

  function sidePinesSvg() {
    return (
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Far-left tall snowy pines framing .m3h-logo -->' +
      '<g fill="#0b3520">' +
      '<polygon points="30,118 -8,236 68,236"/><polygon points="30,174 -14,296 74,296"/>' +
      '<polygon points="30,234 -18,358 78,358"/>' +
      '</g>' +
      '<path d="M10 182 Q30 190 50 182 M4 244 Q30 254 56 244" fill="none" stroke="#e0f2fe" stroke-width="3.5" stroke-linecap="round" opacity="0.78"/>' +
      '<!-- Far-right tall snowy pines framing .m3h-logo -->' +
      '<g fill="#0b3520">' +
      '<polygon points="610,126 572,240 648,240"/><polygon points="610,182 566,302 654,302"/>' +
      '<polygon points="610,242 562,362 658,362"/>' +
      '</g>' +
      '<path d="M590 188 Q610 196 630 188 M584 250 Q610 260 636 250" fill="none" stroke="#e0f2fe" stroke-width="3.5" stroke-linecap="round" opacity="0.78"/>' +
      '</svg>'
    );
  }

  function forestReindeerSvg() {
    return (
      '<svg viewBox="0 0 640 146" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn66-pine" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#15803d"/><stop offset="100%" stop-color="#052e16"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn66-fur" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#c27a42"/><stop offset="58%" stop-color="#92400e"/><stop offset="100%" stop-color="#5c2808"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn66-ng" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#ff4d6d" stop-opacity="0.98"/>' +
      '<stop offset="42%" stop-color="#ef4444" stop-opacity="0.58"/>' +
      '<stop offset="100%" stop-color="#ef4444" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn66-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn66-snow" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Distant snowy evergreen tree line -->' +
      '<g fill="url(#nn66-pine)">' +
      '<polygon points="154,36 122,118 186,118"/><polygon points="212,48 184,120 240,120"/>' +
      '<polygon points="424,42 394,120 454,120"/><polygon points="484,32 450,118 518,118"/>' +
      '<polygon points="562,48 534,120 590,120"/>' +
      '</g>' +
      '<path d="M138 78 Q154 84 170 78 M198 86 Q212 91 226 86 M408 82 Q424 88 440 82 M468 74 Q484 80 500 74" fill="none" stroke="#ffffff" stroke-width="3" stroke-linecap="round" opacity="0.85"/>' +
      '<!-- Cozy Wooden Cabin with Warm Golden Windows on left snowbank -->' +
      '<g transform="translate(18,46)">' +
      '<rect x="66" y="4" width="12" height="22" fill="#7f1d1d"/>' +
      '<circle cx="72" cy="-2" r="5" fill="#e0f2fe" opacity="0.65"/><circle cx="77" cy="-10" r="6.5" fill="#ffffff" opacity="0.5"/>' +
      '<rect x="8" y="28" width="76" height="48" rx="2" fill="#78350f" stroke="#451a03" stroke-width="1.5"/>' +
      '<line x1="8" y1="40" x2="84" y2="40" stroke="#451a03" stroke-width="1.2" opacity="0.5"/>' +
      '<line x1="8" y1="52" x2="84" y2="52" stroke="#451a03" stroke-width="1.2" opacity="0.5"/>' +
      '<line x1="8" y1="64" x2="84" y2="64" stroke="#451a03" stroke-width="1.2" opacity="0.5"/>' +
      '<polygon points="0,30 46,2 92,30" fill="#991b1b" stroke="#450a0a" stroke-width="1.4"/>' +
      '<path d="M-2 30 L46 1 L94 30 Q78 37 64 30 Q46 37 28 30 Q14 37 -2 30 Z" fill="#ffffff"/>' +
      '<rect x="18" y="40" width="18" height="18" rx="2" fill="#fde047" stroke="#92400e" stroke-width="1.3"/>' +
      '<line x1="27" y1="40" x2="27" y2="58" stroke="#78350f" stroke-width="1.2"/>' +
      '<line x1="18" y1="49" x2="36" y2="49" stroke="#78350f" stroke-width="1.2"/>' +
      '<rect x="54" y="40" width="18" height="18" rx="2" fill="#fbbf24" stroke="#92400e" stroke-width="1.3"/>' +
      '<line x1="63" y1="40" x2="63" y2="58" stroke="#78350f" stroke-width="1.2"/>' +
      '<line x1="54" y1="49" x2="72" y2="49" stroke="#78350f" stroke-width="1.2"/>' +
      '</g>' +
      '<!-- Rolling snowy forest ground -->' +
      '<path d="M0 118 Q160 104 320 116 Q480 128 640 112 L640 146 L0 146 Z" fill="url(#nn66-snow)"/>' +
      '<!-- Charming Red-Nosed Reindeer with Gold Bell Collar in the Center Clearing -->' +
      '<g transform="translate(274,36)">' +
      '<!-- Tail -->' +
      '<ellipse cx="14" cy="56" rx="6" ry="4" fill="#fde68a" transform="rotate(-25 14 56)"/>' +
      '<!-- Legs & hooves -->' +
      '<rect x="22" y="70" width="8" height="28" rx="4" fill="#78350f"/>' +
      '<rect x="34" y="72" width="8" height="26" rx="4" fill="#92400e"/>' +
      '<rect x="56" y="72" width="8" height="26" rx="4" fill="#78350f"/>' +
      '<rect x="66" y="70" width="8" height="28" rx="4" fill="#92400e"/>' +
      '<rect x="21" y="92" width="10" height="6" rx="2" fill="#1e293b"/>' +
      '<rect x="33" y="92" width="10" height="6" rx="2" fill="#1e293b"/>' +
      '<rect x="55" y="92" width="10" height="6" rx="2" fill="#1e293b"/>' +
      '<rect x="65" y="92" width="10" height="6" rx="2" fill="#1e293b"/>' +
      '<!-- Reindeer body & cream belly -->' +
      '<ellipse cx="46" cy="64" rx="30" ry="18" fill="url(#nn66-fur)" stroke="#451a03" stroke-width="1.4"/>' +
      '<ellipse cx="48" cy="70" rx="18" ry="8" fill="#fed7aa" opacity="0.72"/>' +
      '<!-- Neck -->' +
      '<path d="M62 56 L68 32 L82 36 L76 62 Z" fill="url(#nn66-fur)" stroke="#451a03" stroke-width="1.3"/>' +
      '<!-- Red festive collar + 3 golden jingle bells -->' +
      '<path d="M61 48 Q72 56 81 48" fill="none" stroke="#c8102e" stroke-width="6.5" stroke-linecap="round"/>' +
      '<circle cx="65" cy="54" r="3.6" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="73" cy="56" r="4.2" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="80" cy="53" r="3.6" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '<!-- Antlers -->' +
      '<path d="M68 20 C62 8 54 4 48 6 M60 11 L62 2 M54 8 L50 1" fill="none" stroke="#5c2808" stroke-width="3.2" stroke-linecap="round"/>' +
      '<path d="M80 20 C86 8 94 4 100 6 M88 11 L86 2 M94 8 L98 1" fill="none" stroke="#5c2808" stroke-width="3.2" stroke-linecap="round"/>' +
      '<!-- Ears -->' +
      '<ellipse cx="62" cy="24" rx="7" ry="4" fill="#92400e" transform="rotate(-24 62 24)"/>' +
      '<ellipse cx="86" cy="24" rx="7" ry="4" fill="#92400e" transform="rotate(24 86 24)"/>' +
      '<!-- Head & muzzle -->' +
      '<ellipse cx="76" cy="30" rx="15" ry="13" fill="url(#nn66-fur)" stroke="#451a03" stroke-width="1.3"/>' +
      '<ellipse cx="88" cy="34" rx="10" ry="8" fill="#fed7aa"/>' +
      '<circle cx="74" cy="27" r="2.8" fill="#0f172a"/><circle cx="75" cy="26" r="1" fill="#ffffff"/>' +
      '<!-- Glowing Red Nose (outer translate, inner pulse) -->' +
      '<g transform="translate(97,32)">' +
      '<g class="nn66-nose-glow">' +
      '<circle cx="0" cy="0" r="16" fill="url(#nn66-ng)"/>' +
      '<circle cx="0" cy="0" r="5.2" fill="#ef4444" stroke="#991b1b" stroke-width="1"/>' +
      '<circle cx="-1.5" cy="-1.5" r="1.6" fill="#fecaca"/>' +
      '</g></g>' +
      '</g>' +
      '<!-- Glossy Red Gift Boxes Resting on the Snow -->' +
      '<g transform="translate(132,96)">' +
      '<rect x="3" y="12" width="46" height="32" rx="4" fill="url(#nn66-gr)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="1" y="7" width="50" height="8" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="22" y="7" width="7" height="37" fill="#fde047"/>' +
      '<rect x="3" y="25" width="46" height="6" fill="#fde047"/>' +
      '<path d="M25 7 C17 -2 11 4 20 7 M25 7 C33 -2 39 4 30 7" fill="none" stroke="#f5b400" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(494,90)">' +
      '<rect x="4" y="14" width="54" height="38" rx="4.5" fill="url(#nn66-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="60" height="9" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="27" y="8" width="8" height="44" fill="#fde047"/>' +
      '<rect x="4" y="29" width="54" height="7" fill="#fde047"/>' +
      '<path d="M31 8 C21 -2 15 4 25 8 M31 8 C41 -2 47 4 37 8" fill="none" stroke="#f5b400" stroke-width="2.8" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(556,104)">' +
      '<rect x="2" y="10" width="38" height="26" rx="3.5" fill="#15803d" stroke="#14532d" stroke-width="1.3"/>' +
      '<rect x="0" y="6" width="42" height="7" rx="2.5" fill="#16a34a" stroke="#14532d" stroke-width="1.3"/>' +
      '<rect x="18" y="6" width="6" height="30" fill="#ef4444"/>' +
      '<path d="M21 6 C14 -1 9 4 17 6 M21 6 C28 -1 33 4 25 6" fill="none" stroke="#fde047" stroke-width="2.4" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniDeerSvg(uid) {
    return (
      '<svg viewBox="0 0 46 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn66-md-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#c27a42"/><stop offset="100%" stop-color="#78350f"/>' +
      '</linearGradient></defs>' +
      '<path d="M16 14 C12 6 8 4 5 6 M11 8 L12 2" fill="none" stroke="#5c2808" stroke-width="2.4" stroke-linecap="round"/>' +
      '<path d="M30 14 C34 6 38 4 41 6 M35 8 L34 2" fill="none" stroke="#5c2808" stroke-width="2.4" stroke-linecap="round"/>' +
      '<ellipse cx="11" cy="18" rx="5" ry="3" fill="#92400e" transform="rotate(-20 11 18)"/>' +
      '<ellipse cx="35" cy="18" rx="5" ry="3" fill="#92400e" transform="rotate(20 35 18)"/>' +
      '<circle cx="23" cy="24" r="13" fill="url(#nn66-md-' + uid + ')" stroke="#451a03" stroke-width="1.2"/>' +
      '<ellipse cx="23" cy="29" rx="8.5" ry="6.5" fill="#fed7aa"/>' +
      '<circle cx="18" cy="22" r="2.2" fill="#0f172a"/><circle cx="28" cy="22" r="2.2" fill="#0f172a"/>' +
      '<circle cx="23" cy="28" r="4.2" fill="#ef4444" stroke="#991b1b" stroke-width="0.9"/>' +
      '<circle cx="21.8" cy="26.8" r="1.2" fill="#fecaca"/>' +
      '<path d="M13 36 Q23 43 33 36" fill="none" stroke="#c8102e" stroke-width="4.5" stroke-linecap="round"/>' +
      '<circle cx="23" cy="41" r="3" fill="#fde047" stroke="#92400e" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn66-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn66-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="3" y="10" width="32" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="10" width="6" height="26" fill="#fde047"/>' +
      '<rect x="5" y="23" width="28" height="4.5" fill="#fde047"/>' +
      '<path d="M19 10 C12 2 7 7 14 10 M19 10 C26 2 31 7 24 10" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn66-win-layer');
    layer.appendChild(el('div', 'nn66-aurora'));
    layer.appendChild(el('div', 'nn66-sky-svg', skySvg()));
    layer.appendChild(el('div', 'nn66-side-pines', sidePinesSvg()));
    layer.appendChild(el('div', 'nn66-forest-svg', forestReindeerSvg()));
    layer.appendChild(el('div', 'nn66-mist'));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleDeer = el('span', 'nn66-title-deer', miniDeerSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleDeer.parentNode !== ct) ct.appendChild(titleDeer);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn66-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn66) return;
      card.dataset.nn66 = '1';
      card.appendChild(el('div', 'nn66-card-deer', miniDeerSvg('c' + idx)));
      card.appendChild(el('div', 'nn66-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
