(function () {
  if (document.documentElement.classList.contains('nn13')) return;
  document.documentElement.classList.add('nn13');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Helper to render soft-pixel knitted stitches from an ASCII bitmap grid
  const knitGrid = (rows, ox, oy, cell, fill) => {
    let out = '';
    rows.forEach((r, ry) => {
      for (let rx = 0; rx < r.length; rx++) {
        if (r[rx] === '#') {
          const x = ox + rx * cell;
          const y = oy + ry * cell;
          out += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${(cell - 0.6).toFixed(1)}" height="${(cell - 0.6).toFixed(1)}" rx="${(cell * 0.32).toFixed(1)}" fill="${fill}"/>`;
        }
      }
    });
    return out;
  };

  const REINDEER = [
    '....#.#..',
    '...#####.',
    '.....##..',
    '..######.',
    '.#######.',
    '.#.#..#.#',
    '.#....#..'
  ];
  const PINE = [
    '....#....',
    '...###...',
    '..#####..',
    '...###...',
    '.#######.',
    '#########',
    '....#....'
  ];
  const SNOW = [
    '...#.#...',
    '.#..#..#.',
    '..#####..',
    '####.####',
    '..#####..',
    '.#..#..#.',
    '...#.#...'
  ];

  // Fair Isle red-white Nordic sweater strip SVG (repeating tiles of reindeer, snowflake, pine tree)
  const fairIsleBandSvg = (id, width, height, flipColors) => {
    const bg = flipColors ? '#fffaf0' : '#b91c1c';
    const fg = flipColors ? '#b91c1c' : '#fffaf0';
    const acc = flipColors ? '#1e3a8a' : '#fde68a';
    const tileW = 144;
    const cell = 3.8;
    const midY = 16;
    const tileContent = `
      <rect width="${tileW}" height="60" fill="${bg}"/>
      <!-- Top & bottom stitched rib & diamond chevron borders -->
      <rect x="0" y="0" width="${tileW}" height="5" fill="#7f1d1d" opacity="0.28"/>
      <path d="M0 9 L8 5 L16 9 L24 5 L32 9 L40 5 L48 9 L56 5 L64 9 L72 5 L80 9 L88 5 L96 9 L104 5 L112 9 L120 5 L128 9 L136 5 L144 9"
            fill="none" stroke="${acc}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M0 51 L8 55 L16 51 L24 55 L32 51 L40 55 L48 51 L56 55 L64 51 L72 55 L80 51 L88 55 L96 51 L104 55 L112 51 L120 55 L128 51 L136 55 L144 51"
            fill="none" stroke="${acc}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="0" y="55" width="${tileW}" height="5" fill="#7f1d1d" opacity="0.28"/>
      <!-- Soft-pixel Nordic motifs: Reindeer · Snowflake · Pine Tree -->
      ${knitGrid(REINDEER, 8, midY, cell, fg)}
      ${knitGrid(SNOW, 54, midY, cell, fg)}
      ${knitGrid(PINE, 102, midY, cell, flipColors ? '#166534' : '#fffaf0')}
      <!-- Accent stitch dots between motifs -->
      <circle cx="48" cy="30" r="2.2" fill="${acc}"/>
      <circle cx="96" cy="30" r="2.2" fill="${acc}"/>
      <circle cx="141" cy="30" r="2.2" fill="${acc}"/>
    `;
    return `<svg viewBox="0 0 ${width} 60" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <pattern id="nn13-pat-${id}" width="${tileW}" height="60" patternUnits="userSpaceOnUse">
          ${tileContent}
        </pattern>
      </defs>
      <rect width="${width}" height="60" fill="url(#nn13-pat-${id})"/>
    </svg>`;
  };

  // Slim stitched Nordic diamond ribbon for #cc-box and product card hems
  const slimKnitSvg = (id) => `
    <svg viewBox="0 0 360 12" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <pattern id="nn13-slim-${id}" width="24" height="12" patternUnits="userSpaceOnUse">
          <rect width="24" height="12" fill="#b91c1c"/>
          <polygon points="12,1 18,6 12,11 6,6" fill="#fffaf0"/>
          <circle cx="12" cy="6" r="1.8" fill="#b91c1c"/>
          <circle cx="0" cy="6" r="2" fill="#fde68a"/>
          <circle cx="24" cy="6" r="2" fill="#fde68a"/>
        </pattern>
      </defs>
      <rect width="360" height="12" fill="url(#nn13-slim-${id})"/>
    </svg>`;

  // Cozy knitted yarn pompom / Nordic mitten charm
  const pompomSvg = () => `
    <svg viewBox="0 0 44 54" width="100%" height="100%" xmlns="${NS}">
      <line x1="22" y1="0" x2="22" y2="18" stroke="#b91c1c" stroke-width="2.6" stroke-dasharray="3 2"/>
      <!-- Knitted snowflake medallion -->
      <circle cx="22" cy="24" r="12" fill="#b91c1c" stroke="#fffaf0" stroke-width="2.2"/>
      <path d="M22 15 V33 M13 24 H31 M16 18 L28 30 M28 18 L16 30" stroke="#fffaf0" stroke-width="2.1" stroke-linecap="round"/>
      <circle cx="22" cy="24" r="2.6" fill="#fde68a"/>
      <!-- Fluffy cream yarn pompom below -->
      <circle cx="22" cy="42" r="8" fill="#fffaf0" stroke="#d97706" stroke-width="1.2"/>
      <circle cx="18" cy="40" r="3" fill="#ffffff"/>
      <circle cx="26" cy="41" r="3" fill="#ffffff"/>
      <circle cx="22" cy="45" r="3" fill="#fef3c7"/>
    </svg>`;

  const pixelFlakeSvg = () => `
    <svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="${NS}">
      <g fill="#fffaf0" stroke="#b91c1c" stroke-width="0.6">
        <rect x="8.5" y="1" width="3" height="18" rx="1"/>
        <rect x="1" y="8.5" width="18" height="3" rx="1"/>
        <rect x="4" y="4" width="3" height="3" rx="0.8"/>
        <rect x="13" y="4" width="3" height="3" rx="0.8"/>
        <rect x="4" y="13" width="3" height="3" rx="0.8"/>
        <rect x="13" y="13" width="3" height="3" rx="0.8"/>
      </g>
    </svg>`;

  // 1. Decorate .m3h-win: top & bottom Fair Isle knitted bands + swaying yarn tassels + knitted snowflakes
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn13-win-layer');
    layer.appendChild(el('div', 'nn13-band-top', fairIsleBandSvg('top', 640, 58, false)));
    layer.appendChild(el('div', 'nn13-band-bot', fairIsleBandSvg('bot', 640, 62, true)));

    // Cozy knitted pompom tassels hanging at left & right upper corners
    [
      { left: '5%', d: '3.6s', dl: '-0.4s' },
      { right: '5%', d: '4.1s', dl: '-1.7s' }
    ].forEach((t) => {
      const ts = el('div', 'nn13-tassel', pompomSvg());
      if (t.left) ts.style.left = t.left;
      if (t.right) ts.style.right = t.right;
      ts.style.setProperty('--d', t.d);
      ts.style.setProperty('--dl', t.dl);
      layer.appendChild(ts);
    });

    // Soft stitched snowflakes drifting gently
    for (let i = 0; i < 10; i++) {
      const fl = el('div', 'nn13-flake' + (i >= 5 ? ' nn13-mob-hide' : ''), pixelFlakeSvg());
      fl.style.left = (8 + ((i * 21) % 84)) + '%';
      const sz = 14 + (i % 3) * 4;
      fl.style.width = sz + 'px';
      fl.style.height = sz + 'px';
      fl.style.setProperty('--d', (6.4 + (i % 4) * 1.1).toFixed(2) + 's');
      fl.style.setProperty('--dl', (-((i * 1.0) % 6.8)).toFixed(2) + 's');
      fl.style.setProperty('--dx', ((i % 2 ? 1 : -1) * 16) + 'px');
      layer.appendChild(fl);
    }

    win.appendChild(layer);
  }

  // 2. Slim knitted ribbon along top edge of #cc-box
  const ccIn = document.querySelector('#cc-box .cc-in');
  if (ccIn) {
    ccIn.insertBefore(el('div', 'nn13-cc-trim', slimKnitSvg('cc')), ccIn.firstChild);
  }

  // 3. #shop Fair Isle top trim & warm wool ambiance
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn13-shop-layer');
    shopLayer.appendChild(el('div', 'nn13-shop-top', fairIsleBandSvg('shop', 1200, 36, false)));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Knitted snowflake emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn13-title-knit', pompomSvg()));
  }

  // 5. Product cards: slim knit trim & cozy knitted pompom charm at top-right
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn13Done) return;
      card.dataset.nn13Done = '1';
      card.appendChild(el('div', 'nn13-card-hem', slimKnitSvg('c' + idx)));
      const charm = el('div', 'nn13-card-charm', pompomSvg());
      charm.style.setProperty('--d', (3.4 + (idx % 3) * 0.45).toFixed(2) + 's');
      charm.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(charm);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
