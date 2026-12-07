(function () {
  if (document.documentElement.classList.contains('nn14')) return;
  document.documentElement.classList.add('nn14');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Glossy 3D Christmas balloon with crisp snowflake print & curling ribbon
  const singleBalloon = (cx, cy, rx, ry, hi, mid, lo, ribCol, id) => `
    <g>
      <defs>
        <radialGradient id="nn14-bg-${id}" cx="34%" cy="28%" r="68%">
          <stop offset="0%" stop-color="${hi}"/>
          <stop offset="48%" stop-color="${mid}"/>
          <stop offset="100%" stop-color="${lo}"/>
        </radialGradient>
      </defs>
      <!-- Curling festive ribbon -->
      <path d="M${cx} ${cy + ry + 5} C${cx - 12} ${cy + ry + 26} ${cx + 14} ${cy + ry + 48} ${cx - 6} ${cy + ry + 72} C${cx - 16} ${cy + ry + 86} ${cx + 10} ${cy + ry + 102} ${cx} ${cy + ry + 124}"
            fill="none" stroke="${ribCol}" stroke-width="2.2" stroke-linecap="round"/>
      <!-- Balloon tie knot -->
      <polygon points="${cx - 4},${cy + ry + 5} ${cx + 4},${cy + ry + 5} ${cx},${cy + ry - 1}" fill="${lo}"/>
      <!-- Glossy balloon body -->
      <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="url(#nn14-bg-${id})" stroke="${lo}" stroke-width="1"/>
      <!-- Specular shine -->
      <ellipse cx="${cx - rx * 0.36}" cy="${cy - ry * 0.34}" rx="${(rx * 0.22).toFixed(1)}" ry="${(ry * 0.34).toFixed(1)}"
               transform="rotate(-24 ${cx - rx * 0.36} ${cy - ry * 0.34})" fill="#ffffff" opacity="0.46"/>
      <!-- Crisp printed snowflake motif -->
      <g stroke="#ffffff" stroke-width="1.7" stroke-linecap="round" opacity="0.92">
        <line x1="${cx}" y1="${cy - ry * 0.38}" x2="${cx}" y2="${cy + ry * 0.38}"/>
        <line x1="${cx - rx * 0.42}" y1="${cy}" x2="${cx + rx * 0.42}" y2="${cy}"/>
        <line x1="${cx - rx * 0.28}" y1="${cy - ry * 0.26}" x2="${cx + rx * 0.28}" y2="${cy + ry * 0.26}"/>
        <line x1="${cx + rx * 0.28}" y1="${cy - ry * 0.26}" x2="${cx - rx * 0.28}" y2="${cy + ry * 0.26}"/>
        <circle cx="${cx}" cy="${cy}" r="2.2" fill="#ffffff"/>
      </g>
    </g>`;

  // Left & Right 3-balloon festive Noel bouquets
  const bouquetSvg = (side) => `
    <svg viewBox="0 0 180 340" width="100%" height="100%" xmlns="${NS}">
      ${side === 'l' ? `
        ${singleBalloon(118, 92, 34, 42, '#fef08a', '#eab308', '#a16207', '#dc2626', side + '1')}
        ${singleBalloon(52, 134, 36, 44, '#86efac', '#16a34a', '#14532d', '#f59e0b', side + '2')}
        ${singleBalloon(88, 62, 40, 48, '#fca5a5', '#dc2626', '#991b1b', '#eab308', side + '3')}
      ` : `
        ${singleBalloon(62, 92, 34, 42, '#86efac', '#16a34a', '#14532d', '#eab308', side + '1')}
        ${singleBalloon(128, 134, 36, 44, '#fef08a', '#eab308', '#a16207', '#dc2626', side + '2')}
        ${singleBalloon(92, 62, 40, 48, '#fca5a5', '#dc2626', '#991b1b', '#16a34a', side + '3')}
      `}
      <!-- Satin bow tying bouquet ribbons together near bottom -->
      <g transform="translate(${side === 'l' ? 76 : 64}, 256)">
        <path d="M20 8 C6 -2 -2 12 10 16 C14 17 18 13 20 8 Z" fill="#dc2626" stroke="#fde047" stroke-width="1.2"/>
        <path d="M20 8 C34 -2 42 12 30 16 C26 17 22 13 20 8 Z" fill="#dc2626" stroke="#fde047" stroke-width="1.2"/>
        <circle cx="20" cy="9" r="4" fill="#facc15"/>
      </g>
    </svg>`;

  // Mini double festive snowflake balloons for cards & title
  const miniPairSvg = (id, primary) => {
    const p = primary === 'g'
      ? ['#86efac', '#16a34a', '#14532d']
      : primary === 'y'
        ? ['#fef08a', '#eab308', '#a16207']
        : ['#fca5a5', '#dc2626', '#991b1b'];
    const s = primary === 'g'
      ? ['#fca5a5', '#dc2626', '#991b1b']
      : ['#86efac', '#16a34a', '#14532d'];
    return `<svg viewBox="0 0 66 86" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <radialGradient id="nn14-m1-${id}" cx="35%" cy="28%" r="68%">
          <stop offset="0%" stop-color="${s[0]}"/><stop offset="50%" stop-color="${s[1]}"/><stop offset="100%" stop-color="${s[2]}"/>
        </radialGradient>
        <radialGradient id="nn14-m2-${id}" cx="35%" cy="28%" r="68%">
          <stop offset="0%" stop-color="${p[0]}"/><stop offset="50%" stop-color="${p[1]}"/><stop offset="100%" stop-color="${p[2]}"/>
        </radialGradient>
      </defs>
      <path d="M22 48 C15 60 28 70 20 84" fill="none" stroke="#eab308" stroke-width="1.8" stroke-linecap="round"/>
      <path d="M44 44 C52 56 38 68 46 84" fill="none" stroke="#dc2626" stroke-width="1.8" stroke-linecap="round"/>
      <ellipse cx="22" cy="27" rx="15" ry="19" fill="url(#nn14-m1-${id})"/>
      <ellipse cx="16" cy="20" rx="3.4" ry="6" transform="rotate(-22 16 20)" fill="#fff" opacity="0.45"/>
      <path d="M22 20 V34 M15 27 H29 M17 22 L27 32 M27 22 L17 32" stroke="#fff" stroke-width="1.4" stroke-linecap="round"/>
      <ellipse cx="44" cy="23" rx="16.5" ry="20.5" fill="url(#nn14-m2-${id})"/>
      <ellipse cx="38" cy="15" rx="3.8" ry="6.4" transform="rotate(-22 38 15)" fill="#fff" opacity="0.48"/>
      <path d="M44 15 V31 M36 23 H52 M38 17 L50 29 M50 17 L38 29" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/>
    </svg>`;
  };

  // 1. Decorate .m3h-win: left & right Noel balloon bouquets + slowly floating snowflake balloons
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn14-win-layer');
    const bL = el('div', 'nn14-bouquet nn14-bouquet-l', bouquetSvg('l'));
    bL.style.setProperty('--d', '5.2s');
    bL.style.setProperty('--dl', '-0.6s');
    layer.appendChild(bL);

    const bR = el('div', 'nn14-bouquet nn14-bouquet-r', bouquetSvg('r'));
    bR.style.setProperty('--d', '5.8s');
    bR.style.setProperty('--dl', '-2.4s');
    layer.appendChild(bR);

    // Individual slowly rising snowflake balloons in background
    const risers = [
      { left: '24%', w: 46, h: 96, d: '10.5s', dl: '-3.2s', dx: '14px', col: ['#fca5a5', '#dc2626', '#991b1b', '#eab308'] },
      { left: '70%', w: 44, h: 92, d: '11.4s', dl: '-6.4s', dx: '-12px', col: ['#86efac', '#16a34a', '#14532d', '#dc2626'] },
      { left: '48%', w: 38, h: 82, d: '12.2s', dl: '-8.1s', dx: '10px', col: ['#fef08a', '#eab308', '#a16207', '#16a34a'], mob: true }
    ];
    risers.forEach((r, i) => {
      const fb = el('div', 'nn14-float-b' + (r.mob ? ' nn14-mob-hide' : ''), `
        <svg viewBox="0 0 80 170" width="100%" height="100%" xmlns="${NS}">
          ${singleBalloon(40, 38, 28, 34, r.col[0], r.col[1], r.col[2], r.col[3], 'r' + i)}
        </svg>
      `);
      fb.style.left = r.left;
      fb.style.width = r.w + 'px';
      fb.style.height = r.h + 'px';
      fb.style.setProperty('--d', r.d);
      fb.style.setProperty('--dl', r.dl);
      fb.style.setProperty('--dx', r.dx);
      layer.appendChild(fb);
    });

    // Subtle festive sparkle glints
    [
      [34, 16, 7, '#fde047'], [62, 14, 6, '#f87171'], [48, 86, 7, '#4ade80'],
      [28, 84, 6, '#fde047'], [72, 84, 6, '#ffffff']
    ].forEach(([x, y, sz, col], i) => {
      const sp = el('span', 'nn14-confetti' + (i >= 3 ? ' nn14-mob-hide' : ''));
      sp.style.left = x + '%';
      sp.style.top = y + '%';
      sp.style.width = sz + 'px';
      sp.style.height = sz + 'px';
      sp.style.background = col;
      sp.style.boxShadow = `0 0 8px ${col}`;
      sp.style.setProperty('--d', (2.6 + i * 0.4).toFixed(2) + 's');
      sp.style.setProperty('--dl', (-i * 0.7).toFixed(2) + 's');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Hero far-right outer balloon accent inside .dk-deco (never alters hero grid)
  const heroDeco = document.querySelector('section.hero.m3h .dk-deco');
  if (heroDeco) {
    heroDeco.appendChild(el('div', 'nn14-hero-side', miniPairSvg('hero', 'r')));
  }

  // 3. #shop floating snowflake balloon accents on left & right sides
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn14-shop-layer');
    [
      { left: '1%', top: '108px', w: '92px', h: '172px', d: '5.6s', dl: '-0.8s', html: bouquetSvg('sl') },
      { right: '1%', top: '108px', w: '92px', h: '172px', d: '6.2s', dl: '-2.5s', html: bouquetSvg('sr') },
      { left: '34%', top: '104px', w: '52px', h: '70px', d: '5.0s', dl: '-1.4s', html: miniPairSvg('sm1', 'y'), mob: true },
      { right: '26%', top: '100px', w: '52px', h: '70px', d: '5.4s', dl: '-3.1s', html: miniPairSvg('sm2', 'g'), mob: true }
    ].forEach((b) => {
      const node = el('div', 'nn14-shop-b' + (b.mob ? ' nn14-mob-hide' : ''), b.html);
      if (b.left) node.style.left = b.left;
      if (b.right) node.style.right = b.right;
      node.style.top = b.top;
      node.style.width = b.w;
      node.style.height = b.h;
      node.style.setProperty('--d', b.d);
      node.style.setProperty('--dl', b.dl);
      shopLayer.appendChild(node);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Mini snowflake balloons beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn14-title-bal', miniPairSvg('title', 'r')));
  }

  // 5. Product cards: floating mini Noel snowflake balloon pair at top-right corner
  const cycle = ['r', 'g', 'y'];
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn14Done) return;
      card.dataset.nn14Done = '1';
      const bal = el('div', 'nn14-card-bal', miniPairSvg('c' + idx, cycle[idx % 3]));
      bal.style.setProperty('--d', (3.8 + (idx % 3) * 0.45).toFixed(2) + 's');
      bal.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(bal);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
