(function () {
  if (document.documentElement.classList.contains('nn38')) return;
  document.documentElement.classList.add('nn38');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Lush Christmas pine wreath with red velvet bow & golden berries
  function wreathGroup(cx, cy, r) {
    var needles = '';
    for (var i = 0; i < 16; i++) {
      var a = (i * 22.5) * Math.PI / 180;
      var x1 = cx + Math.cos(a) * (r - 3);
      var y1 = cy + Math.sin(a) * (r - 3);
      var x2 = cx + Math.cos(a + 0.24) * (r + 5.5);
      var y2 = cy + Math.sin(a + 0.24) * (r + 5.5);
      needles += '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="' + (i % 2 === 0 ? '#15803d' : '#166534') + '" stroke-width="3.2" stroke-linecap="round"/>';
    }
    return (
      '<g>' +
      needles +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="#14532d" stroke-width="5.5"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="#22c55e" stroke-width="2" stroke-dasharray="4 5"/>' +
      '<!-- Red berries & gold baubles around wreath -->' +
      '<circle cx="' + (cx - r * 0.85).toFixed(1) + '" cy="' + (cy - r * 0.2).toFixed(1) + '" r="2.6" fill="#ef4444"/>' +
      '<circle cx="' + (cx + r * 0.85).toFixed(1) + '" cy="' + (cy - r * 0.2).toFixed(1) + '" r="2.6" fill="#ef4444"/>' +
      '<circle cx="' + (cx - r * 0.55).toFixed(1) + '" cy="' + (cy + r * 0.72).toFixed(1) + '" r="2.4" fill="#fde047"/>' +
      '<circle cx="' + (cx + r * 0.55).toFixed(1) + '" cy="' + (cy + r * 0.72).toFixed(1) + '" r="2.4" fill="#fde047"/>' +
      '<!-- Big red velvet ribbon bow at top -->' +
      '<path d="M' + cx + ' ' + (cy - r + 1) + ' C' + (cx - 12) + ' ' + (cy - r - 9) + ' ' + (cx - 14) + ' ' + (cy - r + 6) + ' ' + cx + ' ' + (cy - r + 3) + ' C' + (cx + 14) + ' ' + (cy - r + 6) + ' ' + (cx + 12) + ' ' + (cy - r - 9) + ' ' + cx + ' ' + (cy - r + 1) + ' Z" fill="#dc2626" stroke="#7f1d1d" stroke-width="1"/>' +
      '<path d="M' + (cx - 2) + ' ' + (cy - r + 3) + ' L' + (cx - 7) + ' ' + (cy - r + 13) + ' M' + (cx + 2) + ' ' + (cy - r + 3) + ' L' + (cx + 7) + ' ' + (cy - r + 13) + '" stroke="#dc2626" stroke-width="2.6" stroke-linecap="round"/>' +
      '<circle cx="' + cx + '" cy="' + (cy - r + 2) + '" r="3" fill="#b91c1c" stroke="#fde047" stroke-width="0.9"/>' +
      '</g>'
    );
  }

  function standaloneWreathSvg() {
    return (
      '<svg viewBox="0 0 56 56" width="100%" height="100%" xmlns="' + NS + '">' +
      wreathGroup(28, 30, 17) +
      '</svg>'
    );
  }

  // Detailed crimson wooden Christmas front door + wreath + glowing brass wall sconce + woven doormat
  function woodenDoorUnit(x, y, knobSide) {
    return (
      '<g transform="translate(' + x + ',' + y + ')">' +
      '<!-- Warm brass porch wall sconce lantern mounted above doorway lintel -->' +
      '<g transform="translate(30,-38)">' +
      '<circle class="nn38-lamp-glow" style="--d:2.9s;--dl:-0.4s" cx="12" cy="18" r="30" fill="url(#nn38-sconce)"/>' +
      '<rect x="7" y="4" width="10" height="4" rx="1.5" fill="#78350f"/>' +
      '<polygon points="4,8 20,8 17,28 7,28" fill="#fef08a" stroke="#b45309" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<line x1="12" y1="8" x2="12" y2="28" stroke="#b45309" stroke-width="1"/>' +
      '<polygon points="6,28 18,28 14,33 10,33" fill="#78350f"/>' +
      '</g>' +
      '<!-- Crisp white wooden door casing & snowy lintel -->' +
      '<rect x="-6" y="0" width="96" height="164" rx="4" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>' +
      '<path d="M-10 4 Q42 -6 94 4 L94 12 L-10 12 Z" fill="#ffffff"/>' +
      '<!-- Rich crimson paneled wooden door -->' +
      '<rect x="4" y="10" width="76" height="148" rx="2" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<!-- Recessed door panels -->' +
      '<rect x="13" y="20" width="58" height="58" rx="2" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="13" y="88" width="25" height="56" rx="2" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="46" y="88" width="25" height="56" rx="2" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<!-- Brass doorknob -->' +
      '<circle cx="' + (knobSide === 'right' ? 72 : 12) + '" cy="84" r="3.6" fill="#fbbf24" stroke="#92400e" stroke-width="1"/>' +
      '<!-- Lush Christmas Pine Wreath hung on the upper wooden door panel -->' +
      wreathGroup(42, 49, 17) +
      '<!-- Woven coir welcome doormat at threshold -->' +
      '<polygon points="-4,162 88,162 98,178 -14,178" fill="#d97706" stroke="#78350f" stroke-width="1.5" stroke-linejoin="round"/>' +
      '<polygon points="2,165 82,165 89,174 -5,174" fill="none" stroke="#fef3c7" stroke-width="1.2" stroke-dasharray="4 3"/>' +
      '<path d="M22 170 L62 170" stroke="#78350f" stroke-width="2" stroke-dasharray="6 4"/>' +
      '</g>'
    );
  }

  // Generate pine garland bough sprigs along path
  function garlandSprigs(pts) {
    var out = '';
    pts.forEach(function (p, i) {
      var x = p[0], y = p[1], ang = p[2];
      out += '<g transform="translate(' + x + ',' + y + ') rotate(' + ang + ')">' +
        '<path d="M-12 0 Q0 -12 12 0 Q0 12 -12 0 Z" fill="' + (i % 2 === 0 ? '#15803d' : '#166534') + '" stroke="#14532d" stroke-width="1"/>' +
        '<line x1="-10" y1="0" x2="10" y2="0" stroke="#22c55e" stroke-width="1.2"/>' +
        '</g>';
    });
    return out;
  }

  // 1. Hero window (.m3h-win): Lush pine doorframe garland + crimson wooden doors with wreaths, sconces & doormats
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn38-win-layer');
    var topSprigs = [];
    for (var x = 14; x <= 526; x += 22) {
      topSprigs.push([x, 12 + Math.sin(x * 0.03) * 5, (x % 44 === 14 ? 18 : -18)]);
    }
    var sideSprigs = [];
    for (var y = 34; y <= 220; y += 22) {
      sideSprigs.push([12, y, 74]);
      sideSprigs.push([528, y, -74]);
    }

    layer.appendChild(el('div', 'nn38-porch-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn38-sconce" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.96"/>' +
      '<stop offset="45%" stop-color="#fbbf24" stop-opacity="0.52"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +

      '<!-- Stone porch floor dusted with winter snow -->' +
      '<rect x="0" y="346" width="540" height="54" fill="#e2e8f0"/>' +
      '<path d="M0 350 Q140 338 270 350 Q400 362 540 346 L540 364 L0 364 Z" fill="#ffffff"/>' +

      '<!-- Left & Right Crimson Wooden Doors with Wreaths, Warm Brass Sconces & Doormats -->' +
      woodenDoorUnit(18, 212, 'right') +
      woodenDoorUnit(438, 212, 'left') +

      '<!-- Center doorstep mini snow-dusted gift parcels -->' +
      '<g transform="translate(246,352)">' +
      '<rect x="0" y="8" width="22" height="18" rx="2.5" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<rect x="9" y="8" width="4" height="18" fill="#fde047"/>' +
      '<rect x="26" y="11" width="20" height="15" rx="2.5" fill="#15803d" stroke="#14532d" stroke-width="1.2"/>' +
      '<rect x="34" y="11" width="4" height="15" fill="#ef4444"/>' +
      '</g>' +

      '<!-- Lush Evergreen Pine Garland Framing Top & Upper Sides of .m3h-win -->' +
      '<path d="M12 224 L12 12 L528 12 L528 224" fill="none" stroke="#14532d" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>' +
      garlandSprigs(topSprigs) +
      garlandSprigs(sideSprigs) +
      '<!-- Warm glowing golden fairy bulbs & red bows along the doorframe garland -->' +
      '<g class="nn38-bulb" style="--d:2.4s;--dl:-0.2s" fill="#fef08a" stroke="#d97706" stroke-width="0.9">' +
      '<circle cx="76" cy="18" r="4.2"/><circle cx="172" cy="14" r="4.2"/><circle cx="270" cy="18" r="4.5"/><circle cx="368" cy="14" r="4.2"/><circle cx="464" cy="18" r="4.2"/>' +
      '<circle cx="14" cy="86" r="4"/><circle cx="14" cy="156" r="4"/><circle cx="526" cy="86" r="4"/><circle cx="526" cy="156" r="4"/>' +
      '</g>' +
      '<!-- Red velvet corner garland bows -->' +
      '<g fill="#dc2626" stroke="#7f1d1d" stroke-width="1.1">' +
      '<path d="M22 22 C8 12 6 30 20 26 C12 36 28 38 24 26 Z"/>' +
      '<path d="M518 22 C532 12 534 30 520 26 C528 36 512 38 516 26 Z"/>' +
      '</g>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 2. Shop section: lush pine garland frieze + wreath emblem beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn38-title-wreath', standaloneWreathSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn38-shop-layer');
    shopLayer.appendChild(el('div', 'nn38-shop-garland',
      '<svg viewBox="0 0 1200 98" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 14 Q200 46 400 16 Q600 46 800 16 Q1000 46 1200 14" fill="none" stroke="#14532d" stroke-width="11" stroke-linecap="round"/>' +
      '<path d="M0 14 Q200 46 400 16 Q600 46 800 16 Q1000 46 1200 14" fill="none" stroke="#22c55e" stroke-width="3.2" stroke-dasharray="6 7"/>' +
      '<circle cx="100" cy="24" r="4.5" fill="#fef08a"/><circle cx="200" cy="30" r="5" fill="#ef4444"/><circle cx="300" cy="24" r="4.5" fill="#fef08a"/>' +
      '<circle cx="500" cy="24" r="4.5" fill="#fef08a"/><circle cx="600" cy="30" r="5" fill="#ef4444"/><circle cx="700" cy="24" r="4.5" fill="#fef08a"/>' +
      '<circle cx="900" cy="24" r="4.5" fill="#fef08a"/><circle cx="1000" cy="30" r="5" fill="#ef4444"/><circle cx="1100" cy="24" r="4.5" fill="#fef08a"/>' +
      wreathGroup(400, 38, 16) +
      wreathGroup(800, 38, 16) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent lush pine Christmas wreath corner badge
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.nn38) return;
      card.dataset.nn38 = '1';
      card.appendChild(el('div', 'nn38-card-wreath', standaloneWreathSvg()));
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
