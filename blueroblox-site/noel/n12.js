(function () {
  if (document.documentElement.classList.contains('nn12')) return;
  document.documentElement.classList.add('nn12');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Constellation Christmas Tree builder (connects glowing star nodes into a crisp pine silhouette)
  const constTree = (cx, topY, w, h, prefix) => {
    const pts = [
      [cx, topY],
      [cx - w * 0.26, topY + h * 0.28],
      [cx + w * 0.26, topY + h * 0.28],
      [cx - w * 0.14, topY + h * 0.28],
      [cx + w * 0.14, topY + h * 0.28],
      [cx - w * 0.4, topY + h * 0.56],
      [cx + w * 0.4, topY + h * 0.56],
      [cx - w * 0.22, topY + h * 0.56],
      [cx + w * 0.22, topY + h * 0.56],
      [cx - w * 0.5, topY + h * 0.86],
      [cx + w * 0.5, topY + h * 0.86],
      [cx, topY + h * 0.86],
      [cx, topY + h]
    ];
    const edges = [
      [0, 1], [0, 2], [1, 2],
      [3, 5], [4, 6], [5, 6],
      [7, 9], [8, 10], [9, 10],
      [0, 11], [11, 12]
    ];
    const lines = edges.map(([a, b]) =>
      `<line class="nn12-const-line" x1="${pts[a][0].toFixed(1)}" y1="${pts[a][1].toFixed(1)}" x2="${pts[b][0].toFixed(1)}" y2="${pts[b][1].toFixed(1)}" stroke="#f59e0b" stroke-width="2" opacity="0.9"/>
       <line x1="${pts[a][0].toFixed(1)}" y1="${pts[a][1].toFixed(1)}" x2="${pts[b][0].toFixed(1)}" y2="${pts[b][1].toFixed(1)}" stroke="#fef08a" stroke-width="1" opacity="0.95"/>`
    ).join('');
    const stars = pts.map(([x, y], i) => {
      const r = i === 0 ? 5.2 : (i % 3 === 0 ? 3.6 : 2.8);
      return `<g class="nn12-star-node" style="--d:${(2.0 + (i % 4) * 0.45).toFixed(2)}s;--dl:${(-i * 0.35).toFixed(2)}s">
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(r * 2.4).toFixed(1)}" fill="#fbbf24" opacity="0.34"/>
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="${i === 0 ? '#ffffff' : '#fef08a'}" stroke="#d97706" stroke-width="0.6"/>
      </g>`;
    }).join('');
    // North star topper at apex
    const topper = `<path d="M${cx} ${topY - 12} L${cx + 3} ${topY - 3} L${cx + 12} ${topY} L${cx + 3} ${topY + 3} L${cx} ${topY + 12} L${cx - 3} ${topY + 3} L${cx - 12} ${topY} L${cx - 3} ${topY - 3} Z" fill="#fef08a" stroke="#f59e0b" stroke-width="0.8"/>`;
    return `<g data-tree="${prefix}">${lines}${stars}${topper}</g>`;
  };

  // Golden shooting comet charm for cards & title
  const cometCharmSvg = (id) => `
    <svg viewBox="0 0 56 50" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <linearGradient id="nn12-cg-${id}" x1="1" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#fffbeb"/>
          <stop offset="35%" stop-color="#fde047"/>
          <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <!-- Sweeping stardust tail -->
      <path d="M36 16 C22 20 11 28 3 44 C15 36 27 28 40 22 Z" fill="url(#nn12-cg-${id})"/>
      <path d="M34 14 C22 14 12 20 6 28" fill="none" stroke="#fef08a" stroke-width="1.5" stroke-dasharray="3 3" stroke-linecap="round"/>
      <!-- Sparkling dust dots -->
      <circle cx="14" cy="31" r="1.8" fill="#fef08a"/>
      <circle cx="21" cy="24" r="1.4" fill="#ffffff"/>
      <circle cx="9" cy="38" r="1.4" fill="#fbbf24"/>
      <!-- 8-point guiding Bethlehem star head -->
      <path d="M39 4 L41.8 14.5 L52 17 L41.8 19.5 L39 30 L36.2 19.5 L26 17 L36.2 14.5 Z"
            fill="#fef08a" stroke="#d97706" stroke-width="1.2" stroke-linejoin="round"/>
      <circle cx="39" cy="17" r="3.4" fill="#ffffff"/>
    </svg>`;

  // 1. Decorate .m3h-win: starry twilight sky + grand sweeping golden comet + constellation Christmas trees on flanks
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn12-win-layer');
    layer.appendChild(el('div', 'nn12-sky-svg', `
      <svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn12-tail-main" x1="0.95" y1="0.1" x2="0.05" y2="0.85">
            <stop offset="0%" stop-color="#fffbeb" stop-opacity="0.98"/>
            <stop offset="28%" stop-color="#fde047" stop-opacity="0.82"/>
            <stop offset="68%" stop-color="#f59e0b" stop-opacity="0.34"/>
            <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
          </linearGradient>
          <radialGradient id="nn12-star-halo" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>
            <stop offset="35%" stop-color="#fde047" stop-opacity="0.65"/>
            <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
          </radialGradient>
        </defs>

        <!-- Grand sweeping golden comet arcing across upper sky (above .m3h-logo) -->
        <g class="nn12-comet-glide">
          <!-- Outer luminous stardust ribbon -->
          <path d="M518 60 C395 26 240 34 62 118 C225 68 386 64 514 82 Z" fill="url(#nn12-tail-main)"/>
          <!-- Inner crisp shimmer trail -->
          <path d="M516 68 C400 42 252 46 112 104" fill="none" stroke="#fffbeb" stroke-width="2.6" stroke-linecap="round" opacity="0.86"/>
          <path d="M506 76 C394 58 268 62 156 108" fill="none" stroke="#fde047" stroke-width="1.5" stroke-dasharray="5 7" stroke-linecap="round" opacity="0.8"/>
          <!-- Trailing stardust sparks along arc -->
          <circle cx="176" cy="84" r="2.6" fill="#fef08a"/>
          <circle cx="238" cy="68" r="2.2" fill="#ffffff"/>
          <circle cx="305" cy="56" r="3" fill="#fde047"/>
          <circle cx="364" cy="54" r="2.4" fill="#fffbeb"/>
          <circle cx="426" cy="58" r="3.2" fill="#fef08a"/>
          <circle cx="468" cy="66" r="2.5" fill="#ffffff"/>
          <!-- Comet star head -->
          <g class="nn12-comet-head">
            <circle cx="520" cy="68" r="38" fill="url(#nn12-star-halo)"/>
            <path d="M520 30 L526 60 L558 68 L526 76 L520 106 L514 76 L482 68 L514 60 Z"
                  fill="#fef08a" stroke="#f59e0b" stroke-width="1.3" stroke-linejoin="round"/>
            <path d="M520 44 L524 63 L542 68 L524 73 L520 92 L516 73 L498 68 L516 63 Z" fill="#ffffff"/>
          </g>
        </g>

        <!-- Connected star-constellation Christmas trees flanking left & right edges -->
        ${constTree(76, 152, 112, 184, 'left')}
        ${constTree(564, 158, 108, 178, 'right')}

        <!-- Lower snowy horizon with subtle golden starlight reflection -->
        <path d="M0 400 L0 342 Q150 318 320 344 Q490 366 640 334 L640 400 Z" fill="#dbeafe" opacity="0.9"/>
        <path d="M0 400 L0 360 Q180 342 360 362 Q520 376 640 352 L640 400 Z" fill="#eff6ff"/>
        <!-- Tiny constellation pine silhouettes along bottom center (below logo) -->
        ${constTree(228, 304, 52, 72, 'c1')}
        ${constTree(414, 308, 48, 68, 'c2')}
      </svg>
    `));

    // Drifting golden stardust particles
    const dusts = [
      [14, 24, 6, 4.4, -0.5, 14, -12], [28, 14, 5, 5.1, -1.8, -12, 10],
      [44, 10, 7, 4.7, -2.6, 16, -10], [64, 16, 6, 5.4, -1.1, -14, -14],
      [88, 30, 5, 4.2, -3.0, 10, 12],  [10, 78, 6, 5.6, -2.1, 12, -16],
      [90, 76, 6, 4.9, -0.9, -12, -14],[50, 88, 5, 5.2, -3.5, 10, -10]
    ];
    dusts.forEach(([x, y, sz, d, dl, dx, dy], i) => {
      const sp = el('span', 'nn12-dust' + (i >= 5 ? ' nn12-mob-hide' : ''));
      sp.style.left = x + '%';
      sp.style.top = y + '%';
      sp.style.width = sz + 'px';
      sp.style.height = sz + 'px';
      sp.style.setProperty('--d', d + 's');
      sp.style.setProperty('--dl', dl + 's');
      sp.style.setProperty('--dx', dx + 'px');
      sp.style.setProperty('--dy', dy + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 2. Sweeping golden comet arc inside hero .dk-deco (never alters hero grid)
  const heroDeco = document.querySelector('section.hero.m3h .dk-deco');
  if (heroDeco) {
    heroDeco.appendChild(el('div', 'nn12-hero-arc', `
      <svg viewBox="0 0 1120 92" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn12-harc" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#f59e0b" stop-opacity="0"/>
            <stop offset="45%" stop-color="#fbbf24" stop-opacity="0.65"/>
            <stop offset="85%" stop-color="#fef08a" stop-opacity="0.92"/>
            <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <path d="M40 76 Q380 -12 880 34" fill="none" stroke="url(#nn12-harc)" stroke-width="3.8" stroke-linecap="round"/>
        <path d="M90 84 Q420 6 860 44" fill="none" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="4 8" opacity="0.75"/>
        <circle cx="460" cy="24" r="3.2" fill="#f59e0b" opacity="0.85"/>
        <circle cx="620" cy="22" r="2.8" fill="#fbbf24" opacity="0.9"/>
        <circle cx="770" cy="29" r="3.6" fill="#fde047"/>
      </svg>
    `));
  }

  // 3. #shop constellation & guiding comet sky banner
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn12-shop-layer');
    shopLayer.appendChild(el('div', 'nn12-shop-sky', `
      <svg viewBox="0 0 1200 220" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn12-stail" x1="1" y1="0" x2="0" y2="0.4">
            <stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>
            <stop offset="32%" stop-color="#fde047" stop-opacity="0.65"/>
            <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <!-- Guiding comet soaring across #shop sky -->
        <g class="nn12-comet-glide">
          <path d="M980 56 C760 22 480 44 210 124 C470 72 740 58 972 74 Z" fill="url(#nn12-stail)"/>
          <path d="M980 28 L985 55 L1012 62 L985 69 L980 96 L975 69 L948 62 L975 55 Z"
                fill="#fef08a" stroke="#d97706" stroke-width="1.2"/>
          <circle cx="980" cy="62" r="4.5" fill="#ffffff"/>
        </g>
        <!-- Delicate constellation trees in left & right background of #shop -->
        ${constTree(82, 58, 86, 138, 's1')}
        ${constTree(1124, 52, 86, 142, 's2')}
      </svg>
    `));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Guiding star emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn12-title-star', cometCharmSvg('title')));
  }

  // 5. Product cards: golden shooting star charm at top-right corner
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn12Done) return;
      card.dataset.nn12Done = '1';
      const comet = el('div', 'nn12-card-comet', cometCharmSvg('c' + idx));
      comet.style.setProperty('--d', (2.6 + (idx % 3) * 0.45).toFixed(2) + 's');
      comet.style.setProperty('--dl', (-idx * 0.55).toFixed(2) + 's');
      card.appendChild(comet);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
