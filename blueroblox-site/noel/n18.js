(function () {
  if (document.documentElement.classList.contains('nn18')) return;
  document.documentElement.classList.add('nn18');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Cosmic constellation Christmas tree (iridescent cyan & violet star lines)
  const galaxyTree = (cx, topY, w, h) => {
    const pts = [
      [cx, topY],
      [cx - w * 0.28, topY + h * 0.28], [cx + w * 0.28, topY + h * 0.28],
      [cx - w * 0.42, topY + h * 0.58], [cx + w * 0.42, topY + h * 0.58],
      [cx - w * 0.52, topY + h * 0.88], [cx + w * 0.52, topY + h * 0.88],
      [cx, topY + h * 0.42], [cx, topY + h * 0.72], [cx, topY + h]
    ];
    const edges = [
      [0, 1], [0, 2], [1, 2],
      [1, 3], [2, 4], [3, 4], [1, 7], [2, 7],
      [3, 5], [4, 6], [5, 6], [7, 8], [8, 9]
    ];
    const lines = edges.map(([a, b], i) =>
      `<line x1="${pts[a][0].toFixed(1)}" y1="${pts[a][1].toFixed(1)}" x2="${pts[b][0].toFixed(1)}" y2="${pts[b][1].toFixed(1)}"
             stroke="${i % 2 === 0 ? '#7dd3fc' : '#d8b4fe'}" stroke-width="1.5" opacity="0.88"/>`
    ).join('');
    const nodes = pts.map(([x, y], i) => {
      const r = i === 0 ? 4.8 : (i % 2 === 0 ? 3.1 : 2.5);
      const col = i === 0 ? '#fef08a' : (i % 2 === 0 ? '#e0f2fe' : '#f5d0fe');
      return `<g class="nn18-pulse" style="--d:${(2.2 + (i % 4) * 0.4).toFixed(2)}s;--dl:${(-i * 0.38).toFixed(2)}s">
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(r * 2.5).toFixed(1)}" fill="${col}" opacity="0.34"/>
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="#ffffff"/>
      </g>`;
    }).join('');
    const starTop = `<path d="M${cx} ${topY - 11} L${cx + 2.8} ${topY - 2.8} L${cx + 11} ${topY} L${cx + 2.8} ${topY + 2.8} L${cx} ${topY + 11} L${cx - 2.8} ${topY + 2.8} L${cx - 11} ${topY} L${cx - 2.8} ${topY - 2.8} Z" fill="#fef08a"/>`;
    return `<g>${lines}${nodes}${starTop}</g>`;
  };

  // Cosmic nebula crystal star charm for cards & title
  const cosmicStarSvg = (id) => `
    <svg viewBox="0 0 46 46" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <radialGradient id="nn18-cs-${id}" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="42%" stop-color="#c084fc"/>
          <stop offset="78%" stop-color="#4f46e5"/>
          <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <circle cx="23" cy="23" r="20" fill="url(#nn18-cs-${id})" opacity="0.65"/>
      <path d="M23 3 L26.5 18.5 L42 23 L26.5 27.5 L23 43 L19.5 27.5 L4 23 L19.5 18.5 Z"
            fill="#f5d0fe" stroke="#6d28d9" stroke-width="1.2" stroke-linejoin="round"/>
      <path d="M23 10 L25 20.5 L35 23 L25 25.5 L23 36 L21 25.5 L11 23 L21 20.5 Z" fill="#ffffff"/>
      <circle cx="11" cy="11" r="2" fill="#7dd3fc"/>
      <circle cx="35" cy="34" r="1.8" fill="#fef08a"/>
    </svg>`;

  // 1. Decorate .m3h-win: full Milky Way blue-violet nebula band + cosmic constellation Christmas trees + stardust snow
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn18-win-layer');

    // Generate dense pinpoint cosmic starfield cleanly inside SVG
    let starfield = '';
    for (let i = 0; i < 42; i++) {
      const sx = (22 + ((i * 97) % 596));
      const sy = (14 + ((i * 53) % 368));
      const sr = i % 5 === 0 ? 2.1 : (i % 3 === 0 ? 1.5 : 1.0);
      const sc = i % 4 === 0 ? '#fef08a' : (i % 3 === 0 ? '#7dd3fc' : (i % 2 === 0 ? '#f5d0fe' : '#ffffff'));
      starfield += `<circle cx="${sx}" cy="${sy}" r="${sr}" fill="${sc}" opacity="${(0.55 + (i % 4) * 0.14).toFixed(2)}"/>`;
    }

    layer.appendChild(el('div', 'nn18-galaxy-svg', `
      <svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn18-mw" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.1"/>
            <stop offset="28%" stop-color="#a855f7" stop-opacity="0.58"/>
            <stop offset="52%" stop-color="#e879f9" stop-opacity="0.46"/>
            <stop offset="76%" stop-color="#38bdf8" stop-opacity="0.52"/>
            <stop offset="100%" stop-color="#1e1b4b" stop-opacity="0.1"/>
          </linearGradient>
          <linearGradient id="nn18-mw2" x1="0" y1="0.2" x2="1" y2="0.8">
            <stop offset="0%" stop-color="#7dd3fc" stop-opacity="0"/>
            <stop offset="50%" stop-color="#ffffff" stop-opacity="0.34"/>
            <stop offset="100%" stop-color="#c084fc" stop-opacity="0"/>
          </linearGradient>
        </defs>

        <!-- Sweeping diagonal Milky Way galaxy ribbon -->
        <g class="nn18-nebula-breathe">
          <path d="M-40 120 C140 40 310 210 490 120 C560 85 620 65 680 40 L680 210 C530 280 350 150 180 260 C90 315 20 340 -40 320 Z"
                fill="url(#nn18-mw)"/>
          <path d="M-20 175 C160 110 340 220 530 135 C590 108 630 90 660 80 L660 140 C510 210 320 140 150 220 Z"
                fill="url(#nn18-mw2)"/>
        </g>

        <!-- Pinpoint Milky Way starfield -->
        ${starfield}

        <!-- Radiant cosmic North Star upper-left & crescent stardust halo upper-right -->
        <g class="nn18-pulse" style="--d:3.0s;--dl:-0.4s">
          <circle cx="96" cy="54" r="24" fill="#c084fc" opacity="0.24"/>
          <path d="M96 26 L100 49 L124 54 L100 59 L96 82 L92 59 L68 54 L92 49 Z" fill="#fef08a"/>
          <path d="M96 36 L98.5 51 L114 54 L98.5 57 L96 72 L93.5 57 L78 54 L93.5 51 Z" fill="#ffffff"/>
        </g>
        <g class="nn18-pulse" style="--d:3.6s;--dl:-1.6s">
          <circle cx="548" cy="56" r="18" fill="#38bdf8" opacity="0.28"/>
          <path d="M548 36 L551 52 L568 56 L551 60 L548 76 L545 60 L528 56 L545 52 Z" fill="#e0f2fe"/>
        </g>

        <!-- Cosmic constellation Christmas trees flanking left & right edges -->
        ${galaxyTree(82, 138, 118, 196)}
        ${galaxyTree(558, 144, 114, 190)}

        <!-- Subtle starlit cosmic horizon hill at bottom -->
        <path d="M0 400 L0 348 Q160 322 320 350 Q480 372 640 338 L640 400 Z" fill="#312e81" opacity="0.72"/>
        <path d="M0 400 L0 364 Q180 344 360 366 Q520 382 640 356 L640 400 Z" fill="#4c1d95" opacity="0.58"/>
        <!-- Mini center-bottom constellation pine -->
        ${galaxyTree(320, 314, 58, 74)}
      </svg>
    `));

    // Sparkling stardust snow drifting across the galaxy
    const dustCols = ['#ffffff', '#7dd3fc', '#e879f9', '#fef08a', '#c084fc'];
    for (let i = 0; i < 16; i++) {
      const sp = el('span', 'nn18-stardust' + (i >= 8 ? ' nn18-mob-hide' : ''));
      const sz = 4 + (i % 3) * 2;
      sp.style.left = (4 + ((i * 19) % 90)) + '%';
      sp.style.width = sz + 'px';
      sp.style.height = sz + 'px';
      sp.style.setProperty('--col', dustCols[i % dustCols.length]);
      sp.style.setProperty('--d', (5.4 + (i % 4) * 1.1).toFixed(2) + 's');
      sp.style.setProperty('--dl', (-((i * 0.85) % 6.2)).toFixed(2) + 's');
      sp.style.setProperty('--dx', (22 + (i % 4) * 8) + 'px');
      layer.appendChild(sp);
    }

    win.appendChild(layer);
  }

  // 2. #shop cosmic Milky Way aurora ribbon & constellation pine accents
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn18-shop-layer');
    shopLayer.appendChild(el('div', 'nn18-shop-galaxy', `
      <svg viewBox="0 0 1200 210" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn18-sg" x1="0" y1="0" x2="1" y2="0.2">
            <stop offset="0%" stop-color="#6d28d9" stop-opacity="0.08"/>
            <stop offset="35%" stop-color="#8b5cf6" stop-opacity="0.34"/>
            <stop offset="68%" stop-color="#38bdf8" stop-opacity="0.32"/>
            <stop offset="100%" stop-color="#6d28d9" stop-opacity="0.08"/>
          </linearGradient>
        </defs>
        <path d="M0 32 Q320 112 640 44 T1200 72 L1200 132 Q880 100 560 144 T0 110 Z" fill="url(#nn18-sg)"/>
        ${galaxyTree(88, 52, 82, 134)}
        ${galaxyTree(1118, 48, 82, 138)}
      </svg>
    `));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Cosmic crystal star emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn18-title-cos', cosmicStarSvg('title')));
  }

  // 4. Product cards: glowing cosmic nebula star charm at top-right corner
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn18Done) return;
      card.dataset.nn18Done = '1';
      const st = el('div', 'nn18-card-star', cosmicStarSvg('c' + idx));
      st.style.setProperty('--d', (2.6 + (idx % 3) * 0.45).toFixed(2) + 's');
      st.style.setProperty('--dl', (-idx * 0.55).toFixed(2) + 's');
      card.appendChild(st);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
