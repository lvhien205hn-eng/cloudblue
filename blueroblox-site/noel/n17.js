(function () {
  if (document.documentElement.classList.contains('nn17')) return;
  document.documentElement.classList.add('nn17');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // 3D folded two-tone paper Christmas tree SVG (light/shadow center crease)
  const foldedTreeSvg = (leftCol, rightCol, starCol) => `
    <svg viewBox="0 0 48 56" width="100%" height="100%" xmlns="${NS}">
      <!-- White die-cut paper sticker outline backing -->
      <path d="M24 3 L40 24 L34 24 L43 38 L36 38 L45 50 L3 50 L12 38 L5 38 L14 24 L8 24 Z"
            fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2" stroke-linejoin="round"/>
      <!-- Left folded cardstock facet (lighter) -->
      <path d="M24 9 L12 24 L17 24 L9 37 L15 37 L7 48 L24 48 Z" fill="${leftCol}"/>
      <!-- Right folded cardstock facet (shaded) -->
      <path d="M24 9 L36 24 L31 24 L39 37 L33 37 L41 48 L24 48 Z" fill="${rightCol}"/>
      <!-- Center paper fold crease highlight -->
      <line x1="24" y1="9" x2="24" y2="48" stroke="#ffffff" stroke-width="1.1" opacity="0.7"/>
      <!-- Folded gold star topper -->
      <polygon points="24,2 26.2,7 31.5,7.6 27.5,11 28.6,16 24,13.4 19.4,16 20.5,11 16.5,7.6 21.8,7"
               fill="${starCol}" stroke="#b45309" stroke-width="0.9"/>
    </svg>`;

  // 1. Decorate .m3h-win: 4-layer 3D paper-cut pop-up Christmas card diorama + hanging paper stars
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn17-win-layer');

    // Hanging die-cut paper clouds & faceted 3D paper stars at top corners
    layer.appendChild(el('div', 'nn17-top-cutout', `
      <svg viewBox="0 0 640 92" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <!-- Scalloped top paper arch border -->
        <path d="M0 0 L640 0 L640 22 Q560 36 480 20 Q400 34 320 18 Q240 34 160 20 Q80 36 0 22 Z" fill="#ffffff"/>
        <path d="M0 22 Q80 36 160 20 Q240 34 320 18 Q400 34 480 20 Q560 36 640 22" fill="none" stroke="#bfdbfe" stroke-width="1.8"/>
        <!-- Hanging 3D folded paper stars on delicate strings -->
        <g class="nn17-hang" style="--d:4.0s;--dl:-0.5s">
          <line x1="74" y1="22" x2="74" y2="54" stroke="#94a3b8" stroke-width="1.2"/>
          <polygon points="74,40 78,52 90,53 81,61 83,73 74,66 65,73 67,61 58,53 70,52" fill="#fde047" stroke="#ffffff" stroke-width="2"/>
          <polygon points="74,40 74,66 83,73 81,61 90,53 78,52" fill="#eab308" opacity="0.55"/>
        </g>
        <g class="nn17-hang" style="--d:4.6s;--dl:-1.9s">
          <line x1="158" y1="20" x2="158" y2="42" stroke="#94a3b8" stroke-width="1.2"/>
          <polygon points="158,32 161,40 169,41 163,46 164,54 158,50 152,54 153,46 147,41 155,40" fill="#ef4444" stroke="#ffffff" stroke-width="1.8"/>
        </g>
        <g class="nn17-hang" style="--d:3.8s;--dl:-1.2s">
          <line x1="482" y1="20" x2="482" y2="42" stroke="#94a3b8" stroke-width="1.2"/>
          <polygon points="482,32 485,40 493,41 487,46 488,54 482,50 476,54 477,46 471,41 479,40" fill="#16a34a" stroke="#ffffff" stroke-width="1.8"/>
        </g>
        <g class="nn17-hang" style="--d:4.4s;--dl:-2.4s">
          <line x1="566" y1="22" x2="566" y2="54" stroke="#94a3b8" stroke-width="1.2"/>
          <polygon points="566,40 570,52 582,53 573,61 575,73 566,66 557,73 559,61 550,53 562,52" fill="#fde047" stroke="#ffffff" stroke-width="2"/>
          <polygon points="566,40 566,66 575,73 573,61 582,53 570,52" fill="#eab308" opacity="0.55"/>
        </g>
      </svg>
    `));

    // Paper Plane 1 (Far background): Powder-blue paper mountains & pale pines
    layer.appendChild(el('div', 'nn17-plane nn17-plane-1', `
      <svg viewBox="0 0 640 156" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 156 L0 56 L78 16 L156 64 L242 36 L330 74 L424 28 L528 62 L606 14 L640 42 L640 156 Z" fill="#bfdbfe"/>
        <!-- Folded mountain highlight facets -->
        <polygon points="78,16 78,156 0,156 0,56" fill="#dbeafe" opacity="0.65"/>
        <polygon points="424,28 424,156 330,74" fill="#dbeafe" opacity="0.55"/>
        <polygon points="606,14 606,156 528,62" fill="#dbeafe" opacity="0.65"/>
      </svg>
    `));

    // Paper Plane 2 (Mid-back): Die-cut green folded pine forest & cozy warm-lit paper cottages
    layer.appendChild(el('div', 'nn17-plane nn17-plane-2', `
      <svg viewBox="0 0 640 132" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <!-- Mid-back snowy hill -->
        <path d="M0 132 L0 72 Q150 42 320 74 Q490 102 640 60 L640 132 Z" fill="#e0f2fe"/>
        <!-- Left paper pine cluster -->
        <g transform="translate(18,12)">
          <polygon points="28,0 28,74 2,74" fill="#22c55e"/>
          <polygon points="28,0 54,74 28,74" fill="#15803d"/>
          <polygon points="64,16 64,78 42,78" fill="#16a34a"/>
          <polygon points="64,16 86,78 64,78" fill="#166534"/>
        </g>
        <!-- Left cozy die-cut crimson paper cottage with glowing golden windows -->
        <g transform="translate(88,36)">
          <rect x="6" y="24" width="52" height="36" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
          <polygon points="0,26 32,2 64,26" fill="#dc2626"/>
          <polygon points="32,2 64,26 32,26" fill="#991b1b" opacity="0.45"/>
          <rect x="44" y="6" width="8" height="14" fill="#b91c1c"/>
          <rect x="14" y="34" width="11" height="11" rx="1.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>
          <rect x="38" y="34" width="11" height="11" rx="1.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>
          <rect x="27" y="42" width="10" height="18" rx="1" fill="#b45309"/>
        </g>
        <!-- Right cozy paper cottage & folded pine forest -->
        <g transform="translate(486,32)">
          <rect x="6" y="24" width="54" height="38" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
          <polygon points="0,26 33,0 66,26" fill="#dc2626"/>
          <polygon points="33,0 66,26 33,26" fill="#991b1b" opacity="0.45"/>
          <rect x="14" y="34" width="11" height="11" rx="1.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>
          <rect x="40" y="34" width="11" height="11" rx="1.5" fill="#fde047" stroke="#d97706" stroke-width="1"/>
          <rect x="28" y="42" width="10" height="20" rx="1" fill="#b45309"/>
        </g>
        <g transform="translate(558,8)">
          <polygon points="32,0 32,76 4,76" fill="#22c55e"/>
          <polygon points="32,0 60,76 32,76" fill="#15803d"/>
          <polygon points="62,22 62,80 42,80" fill="#16a34a"/>
          <polygon points="62,22 82,80 62,80" fill="#14532d"/>
        </g>
      </svg>
    `));

    // Paper Plane 3 (Mid-front): Bright snow cardstock slope + crimson paper sleigh & white paper deer
    layer.appendChild(el('div', 'nn17-plane nn17-plane-3', `
      <svg viewBox="0 0 640 94" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 94 L0 46 Q170 20 340 48 Q490 72 640 34 L640 94 Z" fill="#f8fafc"/>
        <!-- Pop-up crimson paper sleigh & reindeer silhouette in center-bottom -->
        <g transform="translate(242,16)">
          <g class="nn17-pop-lift">
            <!-- Red paper sleigh -->
            <path d="M8 46 Q24 52 54 46 L50 34 L22 34 C16 34 12 24 6 24 C2 24 4 36 8 46 Z" fill="#dc2626" stroke="#ffffff" stroke-width="2"/>
            <path d="M4 52 L58 52 C64 52 66 46 62 44" fill="none" stroke="#eab308" stroke-width="2.6" stroke-linecap="round"/>
            <!-- Mini stacked paper gifts inside sleigh -->
            <rect x="24" y="22" width="12" height="12" rx="1.5" fill="#16a34a" stroke="#fff" stroke-width="1.2"/>
            <rect x="36" y="25" width="10" height="9" rx="1.5" fill="#facc15" stroke="#fff" stroke-width="1.2"/>
            <!-- Rein line -->
            <path d="M54 36 Q78 40 98 30" fill="none" stroke="#f59e0b" stroke-width="1.5"/>
            <!-- Die-cut white paper reindeer with gold antlers -->
            <g transform="translate(94,14)">
              <ellipse cx="22" cy="24" rx="14" ry="7.5" fill="#ffffff" stroke="#93c5fd" stroke-width="1.4"/>
              <path d="M31 20 L37 8 L46 11 L43 17 L36 17 L34 25 Z" fill="#ffffff" stroke="#93c5fd" stroke-width="1.4"/>
              <path d="M37 8 L33 1 M37 8 L41 2 M35 4 L38 4" stroke="#eab308" stroke-width="1.8" stroke-linecap="round"/>
              <line x1="14" y1="30" x2="10" y2="41" stroke="#93c5fd" stroke-width="2.6" stroke-linecap="round"/>
              <line x1="29" y1="30" x2="34" y2="41" stroke="#93c5fd" stroke-width="2.6" stroke-linecap="round"/>
              <circle cx="45" cy="12" r="2" fill="#dc2626"/>
            </g>
          </g>
        </g>
      </svg>
    `));

    // Paper Plane 4 (Foreground): Crisp white scalloped snow-drift frame with folded paper pines at outer edges
    layer.appendChild(el('div', 'nn17-plane nn17-plane-4', `
      <svg viewBox="0 0 640 54" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 54 L0 20 Q120 4 240 24 Q380 42 520 18 Q580 8 640 20 L640 54 Z" fill="#ffffff"/>
        <!-- Corner folded cardstock holly accents -->
        <circle cx="24" cy="36" r="4" fill="#dc2626"/>
        <circle cx="33" cy="40" r="3.5" fill="#dc2626"/>
        <circle cx="616" cy="36" r="4" fill="#dc2626"/>
        <circle cx="607" cy="40" r="3.5" fill="#dc2626"/>
      </svg>
    `));

    win.appendChild(layer);
  }

  // 2. #shop layered paper-cut snowy mountain frieze
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn17-shop-layer');
    shopLayer.appendChild(el('div', 'nn17-shop-top', `
      <svg viewBox="0 0 1200 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 0 L1200 0 L1200 22 Q1050 42 900 18 Q750 42 600 18 Q450 42 300 18 Q150 42 0 22 Z" fill="#ffffff"/>
        <path d="M0 22 Q150 42 300 18 Q450 42 600 18 Q750 42 900 18 Q1050 42 1200 22" fill="none" stroke="#93c5fd" stroke-width="2"/>
      </svg>
    `));
    shopLayer.appendChild(el('div', 'nn17-shop-hills', `
      <svg viewBox="0 0 1200 110" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 110 L0 64 L110 20 L230 72 L360 32 L510 78 L660 28 L820 74 L980 24 L1100 66 L1200 38 L1200 110 Z" fill="#dbeafe" opacity="0.65"/>
        <path d="M0 110 L0 82 Q240 48 480 82 Q760 108 1020 68 Q1120 56 1200 72 L1200 110 Z" fill="#ffffff" opacity="0.72"/>
      </svg>
    `));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Folded 3D paper pine emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn17-title-pop', foldedTreeSvg('#22c55e', '#15803d', '#fde047')));
  }

  // 4. Product cards: 3D folded die-cut paper Christmas tree tab at top-right corner
  const palettes = [
    ['#22c55e', '#15803d', '#fde047'],
    ['#ef4444', '#b91c1c', '#fef08a'],
    ['#38bdf8', '#0284c7', '#fde047'],
    ['#16a34a', '#166534', '#facc15']
  ];
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn17Done) return;
      card.dataset.nn17Done = '1';
      const p = palettes[idx % palettes.length];
      const pop = el('div', 'nn17-card-pop', foldedTreeSvg(p[0], p[1], p[2]));
      pop.style.setProperty('--d', (3.8 + (idx % 3) * 0.5).toFixed(2) + 's');
      pop.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(pop);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
