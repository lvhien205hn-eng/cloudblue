(function () {
  if (document.documentElement.classList.contains('nn34')) return;
  document.documentElement.classList.add('nn34');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Detailed vintage red pickup truck carrying a rope-tied Christmas tree (facing right)
  function redTruckGroup(x, y, scale, withBeam) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + scale + ')">' +
      '<!-- Warm headlight beam -->' +
      (withBeam ? '<polygon points="154,54 226,38 226,74" fill="#fef08a" opacity="0.32"/>' : '') +
      '<!-- Exhaust smoke puffs behind tailpipe -->' +
      '<circle class="nn34-puff" style="--d:2.4s;--dl:-0.3s" cx="2" cy="64" r="4.5" fill="#e2e8f0"/>' +
      '<circle class="nn34-puff" style="--d:2.4s;--dl:-1.4s" cx="-6" cy="60" r="6" fill="#f1f5f9"/>' +
      '<g class="nn34-truck-drive">' +
      '<!-- Big fresh-cut Christmas tree lying in truck bed, tied with rope -->' +
      '<g transform="rotate(-14 58 34)">' +
      '<rect x="78" y="29" width="12" height="9" rx="1.5" fill="#78350f"/>' +
      '<polygon points="0,33 34,15 34,51" fill="#15803d" stroke="#14532d" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="20,33 58,12 58,54" fill="#16a34a" stroke="#14532d" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<polygon points="44,33 82,11 82,55" fill="#15803d" stroke="#14532d" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<!-- Snow dusting & festive red/gold baubles on tree -->' +
      '<path d="M12 26 Q24 22 34 25 M34 20 Q46 18 58 22 M58 19 Q70 17 80 21" fill="none" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round"/>' +
      '<circle cx="28" cy="34" r="3" fill="#fde047"/><circle cx="48" cy="27" r="3" fill="#ef4444"/><circle cx="64" cy="37" r="3" fill="#fef08a"/>' +
      '<!-- Rope tying the tree down -->' +
      '<line x1="38" y1="15" x2="34" y2="52" stroke="#f59e0b" stroke-width="2.2"/>' +
      '<line x1="66" y1="13" x2="62" y2="53" stroke="#f59e0b" stroke-width="2.2"/>' +
      '</g>' +
      '<!-- Vintage pickup truck body (cherry red) -->' +
      '<path d="M12 42 L86 42 L86 24 C86 19 91 16 97 16 L120 16 C126 16 131 20 134 27 L140 38 L154 40 C158 41 160 45 160 50 L160 66 L12 66 Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<!-- Gloss highlight along hood & cab -->' +
      '<path d="M16 47 L154 47" stroke="#fca5a5" stroke-width="2" opacity="0.65"/>' +
      '<!-- Wooden slat railing on truck bed -->' +
      '<rect x="16" y="34" width="66" height="4" rx="1" fill="#b45309" stroke="#78350f" stroke-width="1"/>' +
      '<rect x="24" y="34" width="4" height="10" fill="#92400e"/><rect x="52" y="34" width="4" height="10" fill="#92400e"/><rect x="74" y="34" width="4" height="10" fill="#92400e"/>' +
      '<!-- Cab window (light frosty sky glass) -->' +
      '<path d="M94 22 L118 22 C122 22 125 25 128 31 L131 38 L94 38 Z" fill="#e0f2fe" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<line x1="100" y1="24" x2="108" y2="36" stroke="#ffffff" stroke-width="2" opacity="0.7"/>' +
      '<!-- Festive Christmas wreath on cab door -->' +
      '<circle cx="110" cy="54" r="6.5" fill="none" stroke="#15803d" stroke-width="3.2"/>' +
      '<circle cx="110" cy="48" r="2.2" fill="#fde047"/>' +
      '<!-- Chrome bumper, grille & warm round headlight -->' +
      '<rect x="155" y="56" width="9" height="8" rx="2.5" fill="#e2e8f0" stroke="#475569" stroke-width="1.2"/>' +
      '<rect x="6" y="58" width="9" height="7" rx="2" fill="#e2e8f0" stroke="#475569" stroke-width="1.2"/>' +
      '<circle cx="157" cy="48" r="4.5" fill="#fef08a" stroke="#b45309" stroke-width="1.2"/>' +
      '<!-- Vintage curved fenders -->' +
      '<path d="M22 66 A17 17 0 0 1 56 66" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<path d="M114 66 A17 17 0 0 1 148 66" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<!-- Whitewall tires with chrome hubcaps -->' +
      '<circle cx="39" cy="68" r="13.5" fill="#1e293b" stroke="#0f172a" stroke-width="1.5"/>' +
      '<circle cx="39" cy="68" r="8.5" fill="#f8fafc"/>' +
      '<circle cx="39" cy="68" r="5" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>' +
      '<circle cx="131" cy="68" r="13.5" fill="#1e293b" stroke="#0f172a" stroke-width="1.5"/>' +
      '<circle cx="131" cy="68" r="8.5" fill="#f8fafc"/>' +
      '<circle cx="131" cy="68" r="5" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>' +
      '</g>' +
      '</g>'
    );
  }

  function roadPine(x, y, s) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<rect x="19" y="52" width="6" height="10" fill="#78350f"/>' +
      '<polygon points="22,4 7,26 37,26" fill="#15803d" stroke="#14532d" stroke-width="1"/>' +
      '<polygon points="22,18 3,42 41,42" fill="#166534" stroke="#14532d" stroke-width="1"/>' +
      '<polygon points="22,30 0,55 44,55" fill="#14532d"/>' +
      '<path d="M22 4 L14 16 Q22 19 30 16 Z" fill="#ffffff" opacity="0.92"/>' +
      '<path d="M10 26 Q22 31 34 26 L37 31 Q22 36 7 31 Z" fill="#f8fafc" opacity="0.88"/>' +
      '<circle cx="18" cy="36" r="2" fill="#ef4444"/><circle cx="28" cy="44" r="2" fill="#fde047"/>' +
      '</g>'
    );
  }

  function miniTruckBadgeSvg() {
    return (
      '<svg viewBox="0 0 176 92" width="100%" height="100%" xmlns="' + NS + '">' +
      redTruckGroup(6, 6, 1, false) +
      '</svg>'
    );
  }

  // 1. Snowy roadside strip at the bottom of hero section (.m3h)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var road = el('div', 'nn34-hero-road',
      '<svg viewBox="0 0 1140 84" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Snowy roadbed & country lane -->' +
      '<rect x="6" y="60" width="1128" height="20" rx="10" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1.4"/>' +
      '<path d="M12 66 Q260 54 570 64 Q880 74 1128 62 L1128 80 L12 80 Z" fill="#cbd5e1" opacity="0.65"/>' +
      '<line x1="30" y1="71" x2="1110" y2="71" stroke="#ffffff" stroke-width="2.4" stroke-dasharray="18 14" opacity="0.9"/>' +
      '<!-- Roadside snow-laden evergreen pine treeline -->' +
      roadPine(22, 10, 0.92) +
      roadPine(70, 22, 0.72) +
      roadPine(178, 16, 0.84) +
      roadPine(232, 26, 0.68) +
      roadPine(414, 14, 0.88) +
      roadPine(700, 18, 0.82) +
      roadPine(756, 24, 0.72) +
      roadPine(948, 12, 0.92) +
      roadPine(1010, 20, 0.78) +
      roadPine(1068, 14, 0.86) +
      '<!-- Festive wooden milepost with red ribbon -->' +
      '<g transform="translate(332,34)"><rect x="10" y="0" width="6" height="32" rx="1.5" fill="#78350f"/><rect x="0" y="4" width="26" height="10" rx="2" fill="#dc2626" stroke="#fff" stroke-width="1"/><circle cx="13" cy="24" r="3" fill="#16a34a"/></g>' +
      '<g transform="translate(854,34)"><rect x="10" y="0" width="6" height="32" rx="1.5" fill="#78350f"/><rect x="0" y="4" width="26" height="10" rx="2" fill="#16a34a" stroke="#fff" stroke-width="1"/><circle cx="13" cy="24" r="3" fill="#dc2626"/></g>' +
      '<!-- Iconic Vintage Red Pickup Truck carrying a Christmas tree right in center of hero road! -->' +
      redTruckGroup(476, 4, 0.86, true) +
      '</svg>'
    );
    hero.appendChild(road);
  }

  // 2. Hero window (.m3h-win): snowy winter treeline + red pickup truck driving along bottom road (behind .m3h-logo)
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn34-win-layer');

    // Classic red-green-white country Christmas bunting along top of .m3h-win
    layer.appendChild(el('div', 'nn34-win-top',
      '<svg viewBox="0 0 640 52" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 10 Q160 32 320 12 Q480 32 640 10" fill="none" stroke="#15803d" stroke-width="6.5" stroke-linecap="round"/>' +
      '<path d="M0 10 Q160 32 320 12 Q480 32 640 10" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="10 10"/>' +
      '<circle cx="80" cy="19" r="4.5" fill="#dc2626" stroke="#fff" stroke-width="1.2"/>' +
      '<circle cx="160" cy="22" r="4.5" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<circle cx="240" cy="19" r="4.5" fill="#dc2626" stroke="#fff" stroke-width="1.2"/>' +
      '<circle cx="400" cy="19" r="4.5" fill="#dc2626" stroke="#fff" stroke-width="1.2"/>' +
      '<circle cx="480" cy="22" r="4.5" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<circle cx="560" cy="19" r="4.5" fill="#dc2626" stroke="#fff" stroke-width="1.2"/>' +
      '</svg>'
    ));

    // Bottom snowy road with roadside pines + vintage red truck carrying a cut Christmas tree
    layer.appendChild(el('div', 'nn34-win-scene',
      '<svg viewBox="0 0 640 144" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Rolling snowy roadside hills -->' +
      '<path d="M0 144 L0 86 Q150 62 320 88 Q490 110 640 78 L640 144 Z" fill="#e2e8f0"/>' +
      '<path d="M0 144 L0 106 L640 106 L640 144 Z" fill="#94a3b8" opacity="0.45"/>' +
      '<path d="M0 114 Q160 106 320 114 Q480 122 640 112 L640 144 L0 144 Z" fill="#f8fafc"/>' +
      '<line x1="16" y1="128" x2="624" y2="128" stroke="#cbd5e1" stroke-width="2.4" stroke-dasharray="16 14"/>' +
      '<!-- Roadside evergreen pines flanking left & right edges -->' +
      roadPine(8, 36, 1.15) +
      roadPine(64, 54, 0.9) +
      roadPine(524, 52, 0.92) +
      roadPine(578, 34, 1.18) +
      '<!-- Vintage red pickup truck driving along bottom-center of .m3h-win -->' +
      redTruckGroup(210, 56, 0.92, true) +
      '</svg>'
    ));

    // Falling snow inside .m3h-win
    for (var i = 0; i < 14; i++) {
      var sn = el('span', 'nn34-snow' + (i >= 7 ? ' nn34-mob-hide' : ''));
      var sz = 4 + (i % 3) * 2;
      sn.style.left = (4 + ((i * 19) % 90)) + '%';
      sn.style.width = sz + 'px';
      sn.style.height = sz + 'px';
      sn.style.setProperty('--d', (5.0 + (i % 4) * 0.9).toFixed(2) + 's');
      sn.style.setProperty('--dl', (-((i * 0.85) % 5.0)).toFixed(2) + 's');
      sn.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 3) * 5)) + 'px');
      layer.appendChild(sn);
    }

    win.appendChild(layer);
  }

  // 3. Shop section: roadside snow pine treeline & mini red truck beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn34-title-truck', miniTruckBadgeSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn34-shop-layer');
    shopLayer.appendChild(el('div', 'nn34-shop-pines',
      '<svg viewBox="0 0 1200 132" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 132 L0 108 Q300 94 600 110 Q900 124 1200 102 L1200 132 Z" fill="#ffffff" opacity="0.72"/>' +
      roadPine(18, 44, 1.1) +
      roadPine(80, 62, 0.85) +
      roadPine(1070, 58, 0.9) +
      roadPine(1126, 42, 1.12) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards: idempotent mini vintage red truck carrying tree
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn34) return;
      card.dataset.nn34 = '1';
      card.appendChild(el('div', 'nn34-card-truck', miniTruckBadgeSvg()));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
