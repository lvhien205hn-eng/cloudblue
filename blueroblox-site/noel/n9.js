(function () {
  if (document.documentElement.classList.contains('nn9')) return;
  document.documentElement.classList.add('nn9');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Organic multi-layered watercolor pigment bloom SVG (blue + crimson + pine washes + paint splatters)
  function edgeWashSvg(uid, col1, col2, col3) {
    return (
      '<svg viewBox="0 0 260 220" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<filter id="nn9-bl-' + uid + '" x="-20%" y="-20%" width="140%" height="140%">' +
      '<feGaussianBlur stdDeviation="8"/>' +
      '</filter>' +
      '</defs>' +
      '<g filter="url(#nn9-bl-' + uid + ')">' +
      '<path d="M-10 -10 L195 -10 C175 42 135 66 96 86 C58 106 38 158 -10 192 Z" fill="' + col1 + '" opacity="0.34"/>' +
      '<path d="M-10 -10 L132 -10 C124 38 82 60 54 96 C26 132 10 156 -10 164 Z" fill="' + col2 + '" opacity="0.28"/>' +
      '<path d="M40 -10 L225 -10 C190 22 145 34 110 42 C72 52 54 24 40 -10 Z" fill="' + col3 + '" opacity="0.26"/>' +
      '</g>' +
      '<!-- Painterly watercolor splatters & botanical berry dots -->' +
      '<circle cx="136" cy="48" r="5" fill="' + col1 + '" opacity="0.45"/>' +
      '<circle cx="152" cy="34" r="3" fill="' + col2 + '" opacity="0.5"/>' +
      '<circle cx="78" cy="112" r="4.5" fill="' + col2 + '" opacity="0.44"/>' +
      '<circle cx="52" cy="138" r="3.2" fill="' + col3 + '" opacity="0.48"/>' +
      '<circle cx="176" cy="22" r="2.6" fill="' + col1 + '" opacity="0.42"/>' +
      '</svg>'
    );
  }

  // Soft-brushstroke hand-painted watercolor pine tree SVG (used in #cat-title and cards)
  function brushTreeSvg() {
    return (
      '<svg viewBox="0 0 48 56" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g stroke-linecap="round" fill="none">' +
      '<path d="M24 10 L24 48" stroke="#78350f" stroke-width="2.6" opacity="0.72"/>' +
      '<path d="M18 19 Q24 15 30 19" stroke="#15803d" stroke-width="5.5" opacity="0.78"/>' +
      '<path d="M13 28 Q24 22 35 28" stroke="#0d9488" stroke-width="6.5" opacity="0.72"/>' +
      '<path d="M9 37 Q24 30 39 37" stroke="#15803d" stroke-width="7.2" opacity="0.8"/>' +
      '<path d="M6 45 Q24 38 42 45" stroke="#166534" stroke-width="7.5" opacity="0.76"/>' +
      '<path d="M12 31 Q24 27 36 31" stroke="#38bdf8" stroke-width="3" opacity="0.45"/>' +
      '</g>' +
      '<circle cx="24" cy="7" r="4" fill="#eab308" opacity="0.9"/>' +
      '<circle cx="18" cy="28" r="2.6" fill="#e11d48" opacity="0.86"/>' +
      '<circle cx="30" cy="35" r="2.8" fill="#e11d48" opacity="0.86"/>' +
      '<circle cx="20" cy="42" r="2.5" fill="#eab308" opacity="0.88"/>' +
      '</svg>'
    );
  }

  // Soft watercolor holly brushstroke wash for card left corner
  function cardHollyWashSvg() {
    return (
      '<svg viewBox="0 0 76 64" width="100%" height="100%" xmlns="' + NS + '">' +
      '<ellipse cx="22" cy="18" rx="22" ry="14" fill="#15803d" opacity="0.18" transform="rotate(-14 22 18)"/>' +
      '<ellipse cx="36" cy="12" rx="16" ry="10" fill="#38bdf8" opacity="0.18"/>' +
      '<path d="M20 20 C12 10 4 12 3 21 C10 20 14 26 20 22 Z" fill="#15803d" opacity="0.78"/>' +
      '<path d="M22 18 C32 8 42 10 44 18 C35 19 30 24 22 20 Z" fill="#0d9488" opacity="0.74"/>' +
      '<circle cx="21" cy="20" r="4.2" fill="#e11d48" opacity="0.88"/>' +
      '<circle cx="16" cy="24" r="3.2" fill="#dc2626" opacity="0.82"/>' +
      '<circle cx="26" cy="24" r="3.2" fill="#f43f5e" opacity="0.82"/>' +
      '<circle cx="38" cy="26" r="2.2" fill="#e11d48" opacity="0.42"/>' +
      '</svg>'
    );
  }

  // 1. Fixed viewport watercolor washes & fine cold-pressed paper grain (id="nx-n9-paper")
  var paper = el('div', 'nn9-paper');
  paper.id = 'nx-n9-paper';
  // Cold-pressed paper texture grain
  paper.appendChild(el('div', 'nn9-grain',
    '<svg width="100%" height="100%" xmlns="' + NS + '">' +
    '<filter id="nn9-pgrain"><feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="3" stitchTiles="stitch"/></filter>' +
    '<rect width="100%" height="100%" filter="url(#nn9-pgrain)" opacity="0.35"/>' +
    '</svg>'
  ));
  [
    { cls: 'nn9-edge-wash nn9-ew-tl', c1: '#e11d48', c2: '#15803d', c3: '#2563eb', d: '7.6s', dl: '-0.5s' },
    { cls: 'nn9-edge-wash nn9-ew-tr', c1: '#15803d', c2: '#2563eb', c3: '#e11d48', d: '8.2s', dl: '-2.1s' },
    { cls: 'nn9-edge-wash nn9-ew-bl', c1: '#15803d', c2: '#0d9488', c3: '#e11d48', d: '7.9s', dl: '-1.4s' },
    { cls: 'nn9-edge-wash nn9-ew-br', c1: '#e11d48', c2: '#2563eb', c3: '#15803d', d: '8.4s', dl: '-3.0s' }
  ].forEach(function (w, i) {
    var n = el('div', w.cls, edgeWashSvg('e' + i, w.c1, w.c2, w.c3));
    n.style.setProperty('--d', w.d);
    n.style.setProperty('--dl', w.dl);
    paper.appendChild(n);
  });
  document.body.appendChild(paper);

  // 2. Hero sky window (.m3h-win): watercolor pigment blooms, soft-brush pine trees & gouache snow
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn9-win-layer');

    // Upper soft watercolor holly & cerulean-crimson pigment wash sweeping across top corners
    layer.appendChild(el('div', 'nn9-win-top',
      '<svg viewBox="0 0 540 92" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><filter id="nn9-wtb" x="-15%" y="-15%" width="130%" height="130%"><feGaussianBlur stdDeviation="6"/></filter></defs>' +
      '<g filter="url(#nn9-wtb)">' +
      '<ellipse cx="64" cy="18" rx="92" ry="38" fill="#e11d48" opacity="0.24"/>' +
      '<ellipse cx="164" cy="12" rx="84" ry="26" fill="#15803d" opacity="0.22"/>' +
      '<ellipse cx="384" cy="14" rx="92" ry="28" fill="#2563eb" opacity="0.22"/>' +
      '<ellipse cx="484" cy="20" rx="88" ry="38" fill="#15803d" opacity="0.24"/>' +
      '</g>' +
      '<!-- Soft painterly pine needles & crimson watercolor berries framing top edge -->' +
      '<path d="M0 14 Q90 36 184 16 M356 16 Q450 36 540 14" fill="none" stroke="#15803d" stroke-width="5" stroke-linecap="round" opacity="0.58"/>' +
      '<path d="M12 22 Q72 34 134 20 M406 20 Q468 34 528 22" fill="none" stroke="#0d9488" stroke-width="3" stroke-linecap="round" opacity="0.52"/>' +
      '<g opacity="0.82">' +
      '<circle cx="48" cy="24" r="5" fill="#e11d48"/><circle cx="58" cy="29" r="3.6" fill="#dc2626"/>' +
      '<circle cx="136" cy="22" r="4" fill="#e11d48"/><circle cx="404" cy="22" r="4" fill="#e11d48"/>' +
      '<circle cx="486" cy="26" r="5" fill="#e11d48"/><circle cx="476" cy="30" r="3.6" fill="#dc2626"/>' +
      '<circle cx="96" cy="32" r="2.6" fill="#eab308"/><circle cx="444" cy="32" r="2.6" fill="#eab308"/>' +
      '</g>' +
      '</svg>'
    ));

    // Bottom soft-brushstroke watercolor evergreen pine trees & snowy hill washes
    layer.appendChild(el('div', 'nn9-win-paint',
      '<svg viewBox="0 0 540 142" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><filter id="nn9-wb" x="-15%" y="-15%" width="130%" height="130%"><feGaussianBlur stdDeviation="5"/></filter></defs>' +
      '<!-- Soft translucent watercolor ground washes -->' +
      '<g filter="url(#nn9-wb)">' +
      '<path d="M-10 142 L-10 104 Q130 78 270 106 Q410 130 550 96 L550 142 Z" fill="#ffffff" opacity="0.92"/>' +
      '<ellipse cx="86" cy="118" rx="96" ry="26" fill="#15803d" opacity="0.22"/>' +
      '<ellipse cx="458" cy="116" rx="98" ry="28" fill="#2563eb" opacity="0.22"/>' +
      '<ellipse cx="270" cy="126" rx="120" ry="20" fill="#e11d48" opacity="0.14"/>' +
      '</g>' +

      '<!-- Left Watercolor Soft-Brush Pine Tree (tall, layered translucent brushstrokes) -->' +
      '<g transform="translate(18,14)" stroke-linecap="round" fill="none">' +
      '<path d="M40 20 L40 108" stroke="#78350f" stroke-width="4" opacity="0.58"/>' +
      '<path d="M30 34 Q40 26 50 34" stroke="#15803d" stroke-width="9" opacity="0.78"/>' +
      '<path d="M22 50 Q40 40 58 50" stroke="#0d9488" stroke-width="11" opacity="0.72"/>' +
      '<path d="M14 68 Q40 56 66 68" stroke="#15803d" stroke-width="13" opacity="0.8"/>' +
      '<path d="M8 86 Q40 72 72 86" stroke="#166534" stroke-width="14" opacity="0.78"/>' +
      '<path d="M4 104 Q40 90 76 104" stroke="#14532d" stroke-width="14" opacity="0.74"/>' +
      '<!-- Soft white snow brushstrokes resting on pine needles -->' +
      '<path d="M24 46 Q40 40 56 46 M14 64 Q40 56 66 64 M10 82 Q40 74 70 82" stroke="#ffffff" stroke-width="4" opacity="0.75"/>' +
      '<!-- Painterly crimson watercolor berries & golden star dab -->' +
      '<circle cx="40" cy="16" r="6" fill="#eab308" opacity="0.88"/>' +
      '<circle cx="40" cy="16" r="3" fill="#fffbeb"/>' +
      '<circle cx="28" cy="52" r="4" fill="#e11d48" opacity="0.84"/>' +
      '<circle cx="52" cy="68" r="4.4" fill="#e11d48" opacity="0.84"/>' +
      '<circle cx="26" cy="86" r="4.2" fill="#dc2626" opacity="0.82"/>' +
      '<circle cx="54" cy="96" r="3.8" fill="#eab308" opacity="0.84"/>' +
      '</g>' +

      '<!-- Secondary soft blue-green watercolor pine tree (left) -->' +
      '<g transform="translate(96,52)" stroke-linecap="round" fill="none">' +
      '<path d="M24 14 L24 72" stroke="#78350f" stroke-width="2.6" opacity="0.48"/>' +
      '<path d="M15 28 Q24 22 33 28" stroke="#2563eb" stroke-width="7" opacity="0.58"/>' +
      '<path d="M10 44 Q24 36 38 44" stroke="#0d9488" stroke-width="9" opacity="0.68"/>' +
      '<path d="M5 60 Q24 52 43 60" stroke="#15803d" stroke-width="10" opacity="0.72"/>' +
      '<path d="M10 42 Q24 38 38 42" stroke="#ffffff" stroke-width="3" opacity="0.7"/>' +
      '<circle cx="24" cy="12" r="3.6" fill="#eab308" opacity="0.85"/>' +
      '<circle cx="18" cy="48" r="3" fill="#e11d48" opacity="0.8"/>' +
      '</g>' +

      '<!-- Right Watercolor Soft-Brush Pine Tree -->' +
      '<g transform="translate(442,14)" stroke-linecap="round" fill="none">' +
      '<path d="M40 20 L40 108" stroke="#78350f" stroke-width="4" opacity="0.58"/>' +
      '<path d="M30 34 Q40 26 50 34" stroke="#15803d" stroke-width="9" opacity="0.78"/>' +
      '<path d="M22 50 Q40 40 58 50" stroke="#0d9488" stroke-width="11" opacity="0.72"/>' +
      '<path d="M14 68 Q40 56 66 68" stroke="#15803d" stroke-width="13" opacity="0.8"/>' +
      '<path d="M8 86 Q40 72 72 86" stroke="#166534" stroke-width="14" opacity="0.78"/>' +
      '<path d="M4 104 Q40 90 76 104" stroke="#14532d" stroke-width="14" opacity="0.74"/>' +
      '<path d="M24 46 Q40 40 56 46 M14 64 Q40 56 66 64 M10 82 Q40 74 70 82" stroke="#ffffff" stroke-width="4" opacity="0.75"/>' +
      '<circle cx="40" cy="16" r="6" fill="#eab308" opacity="0.88"/>' +
      '<circle cx="40" cy="16" r="3" fill="#fffbeb"/>' +
      '<circle cx="50" cy="52" r="4" fill="#e11d48" opacity="0.84"/>' +
      '<circle cx="28" cy="68" r="4.4" fill="#e11d48" opacity="0.84"/>' +
      '<circle cx="52" cy="86" r="4.2" fill="#dc2626" opacity="0.82"/>' +
      '<circle cx="26" cy="96" r="3.8" fill="#eab308" opacity="0.84"/>' +
      '</g>' +

      '<!-- Secondary soft crimson-tinted watercolor pine tree (right) -->' +
      '<g transform="translate(394,54)" stroke-linecap="round" fill="none">' +
      '<path d="M24 14 L24 70" stroke="#78350f" stroke-width="2.6" opacity="0.48"/>' +
      '<path d="M15 28 Q24 22 33 28" stroke="#0d9488" stroke-width="7" opacity="0.65"/>' +
      '<path d="M10 44 Q24 36 38 44" stroke="#15803d" stroke-width="9" opacity="0.7"/>' +
      '<path d="M5 60 Q24 52 43 60" stroke="#2563eb" stroke-width="10" opacity="0.58"/>' +
      '<path d="M10 42 Q24 38 38 42" stroke="#ffffff" stroke-width="3" opacity="0.7"/>' +
      '<circle cx="24" cy="12" r="3.6" fill="#e11d48" opacity="0.85"/>' +
      '</g>' +
      '</svg>'
    ));

    // Soft gouache falling snow dabs inside .m3h-win
    [
      [10, 9, 7.2, -0.7, 14], [22, 7, 8.0, -2.6, -12], [35, 8, 6.8, -4.1, 10],
      [65, 7, 7.6, -1.5, -14], [78, 9, 8.2, -3.4, 12], [90, 8, 7.0, -2.0, -10]
    ].forEach(function (d, i) {
      var sp = el('span', 'nn9-dab' + (i >= 4 ? ' nn9-mob-hide' : ''));
      sp.style.left = d[0] + '%';
      sp.style.width = d[1] + 'px';
      sp.style.height = d[1] + 'px';
      sp.style.setProperty('--d', d[2] + 's');
      sp.style.setProperty('--dl', d[3] + 's');
      sp.style.setProperty('--dx', d[4] + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): watercolor pine icon beside #cat-title + soft watercolor washes flanking shop sky
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn9-title-brush', brushTreeSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn9-shop-layer');
    shopLayer.appendChild(el('div', 'nn9-shop-wash nn9-sw-l', edgeWashSvg('sl', '#e11d48', '#15803d', '#2563eb')));
    shopLayer.appendChild(el('div', 'nn9-shop-wash nn9-sw-r', edgeWashSvg('sr', '#15803d', '#2563eb', '#e11d48')));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent watercolor holly wash + painted mini pine tree corner
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.nn9) return;
      card.dataset.nn9 = '1';
      card.appendChild(el('div', 'nn9-card-wash nn9-cw-l', cardHollyWashSvg()));
      card.appendChild(el('div', 'nn9-card-wash nn9-cw-r',
        '<svg viewBox="0 0 76 64" width="100%" height="100%" xmlns="' + NS + '">' +
        '<ellipse cx="52" cy="18" rx="22" ry="14" fill="#e11d48" opacity="0.16" transform="rotate(14 52 18)"/>' +
        '<g transform="translate(34,4) scale(0.76)">' +
        '<path d="M24 10 L24 48" stroke="#78350f" stroke-width="2.6" stroke-linecap="round" opacity="0.68"/>' +
        '<path d="M18 19 Q24 15 30 19" stroke="#15803d" stroke-width="5.5" stroke-linecap="round" opacity="0.78" fill="none"/>' +
        '<path d="M13 28 Q24 22 35 28" stroke="#0d9488" stroke-width="6.5" stroke-linecap="round" opacity="0.72" fill="none"/>' +
        '<path d="M9 37 Q24 30 39 37" stroke="#15803d" stroke-width="7.2" stroke-linecap="round" opacity="0.8" fill="none"/>' +
        '<circle cx="24" cy="7" r="4" fill="#eab308" opacity="0.9"/>' +
        '<circle cx="19" cy="28" r="2.6" fill="#e11d48" opacity="0.86"/>' +
        '<circle cx="30" cy="35" r="2.6" fill="#e11d48" opacity="0.86"/>' +
        '</g></svg>'
      ));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
