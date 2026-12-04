(() => {
  if (document.documentElement.classList.contains('nx13')) return;
  document.documentElement.classList.add('nx13');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Hand-drawn knitted Christmas stocking SVG
  const stockingSvg = (bodyCol, toeCol, stripeCol) => `
    <svg viewBox="0 0 56 76" width="100%" height="100%" xmlns="${SVG_NS}">
      <!-- Hanging loop -->
      <path d="M27 2 C22 2 22 10 27 10 C32 10 32 2 27 2 Z" fill="none" stroke="#f59e0b" stroke-width="2.4"/>
      <!-- Stocking foot & leg -->
      <path d="M18 16 L40 16 L40 46 C40 53 36 59 29 63 L18 68 C10 72 4 64 7 56 C9 51 14 48 18 46 Z"
            fill="${bodyCol}" stroke="#7c2d12" stroke-width="1.8" stroke-linejoin="round"/>
      <!-- Heel & toe accent -->
      <path d="M13 51 C7 54 5 61 9 66 C13 70 19 68 23 64 C20 58 17 53 13 51 Z" fill="${toeCol}"/>
      <path d="M39 43 C34 45 33 52 37 56 C39 53 40 49 40 46 Z" fill="${toeCol}"/>
      <!-- Knitted festive stripe & snowflake dots -->
      <path d="M18 32 L40 32 M18 37 L40 37" stroke="${stripeCol}" stroke-width="2.4" stroke-dasharray="4 3"/>
      <circle cx="29" cy="44" r="2.2" fill="#fef08a"/>
      <circle cx="23" cy="25" r="1.6" fill="#fffbeb" opacity="0.9"/>
      <circle cx="34" cy="25" r="1.6" fill="#fffbeb" opacity="0.9"/>
      <!-- Fluffy white faux-fur cuff -->
      <rect x="14" y="10" width="30" height="11" rx="5.5" fill="#fffdf8" stroke="#e7d3be" stroke-width="1.5"/>
      <circle cx="19" cy="15.5" r="3" fill="#ffffff"/>
      <circle cx="29" cy="15.5" r="3.2" fill="#ffffff"/>
      <circle cx="39" cy="15.5" r="3" fill="#ffffff"/>
      <!-- Tiny holly leaves & berry on cuff -->
      <path d="M36 16 Q42 12 45 16 Q41 20 36 16 Z" fill="#15803d"/>
      <circle cx="36" cy="16" r="2.2" fill="#ef4444"/>
    </svg>
  `;

  // Warm glowing wax candle SVG for #shop ambiance
  const candleSvg = (id, waxCol, h) => `
    <svg viewBox="0 0 48 72" width="100%" height="100%" xmlns="${SVG_NS}">
      <defs>
        <radialGradient id="nx13-cg-${id}" cx="50%" cy="32%" r="48%">
          <stop offset="0%" stop-color="#fef08a" stop-opacity="0.9"/>
          <stop offset="48%" stop-color="#f59e0b" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <!-- Soft flickering golden halo -->
      <circle class="nx13-candle-glow" cx="24" cy="22" r="21" fill="url(#nx13-cg-${id})"/>
      <!-- Wax pillar & drip -->
      <rect x="17" y="${66 - h}" width="14" height="${h}" rx="3" fill="${waxCol}" stroke="#d97706" stroke-width="1.1"/>
      <path d="M17 ${69 - h} Q20 ${74 - h} 22 ${69 - h} Q25 ${73 - h} 28 ${68 - h} L31 ${68 - h}"
            fill="none" stroke="#fffbeb" stroke-width="2" stroke-linecap="round"/>
      <!-- Brass saucer -->
      <ellipse cx="24" cy="66" rx="12" ry="3.2" fill="#d97706" stroke="#92400e" stroke-width="1"/>
      <!-- Wick & flickering teardrop flame -->
      <line x1="24" y1="${66 - h}" x2="24" y2="${61 - h}" stroke="#451a03" stroke-width="1.3"/>
      <g class="nx13-candle-flame">
        <path d="M24 ${47 - h} C28 ${53 - h} 29 ${59 - h} 24 ${62 - h} C19 ${59 - h} 20 ${53 - h} 24 ${47 - h} Z"
              fill="#fb923c"/>
        <path d="M24 ${51 - h} C26.6 ${55 - h} 27 ${59 - h} 24 ${61 - h} C21 ${59 - h} 21.4 ${55 - h} 24 ${51 - h} Z"
              fill="#fef08a"/>
      </g>
    </svg>
  `;

  // 1. Hero window (.m3h-win): warm brick fireplace with flickering fire + 4 swaying stockings
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx13-win-layer');

    // Pine & holly festive bough along upper frame edge
    layer.appendChild(el('div', 'nx13-top-bough', `
      <svg viewBox="0 0 540 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M0 0 L540 0 L540 16 Q495 30 450 15 Q405 32 360 14 Q315 30 270 15 Q225 32 180 14 Q135 30 90 15 Q45 30 0 16 Z"
              fill="#14532d" opacity="0.92"/>
        <path d="M0 4 Q90 22 180 10 Q270 24 360 10 Q450 22 540 6"
              fill="none" stroke="#22c55e" stroke-width="2.5" stroke-dasharray="7 5" opacity="0.72"/>
        <g>
          <circle cx="48" cy="16" r="4" fill="#ef4444" stroke="#fef08a" stroke-width="1.2"/>
          <circle cx="136" cy="18" r="4.2" fill="#f59e0b" stroke="#fffbeb" stroke-width="1.2"/>
          <circle cx="226" cy="17" r="4" fill="#ef4444" stroke="#fef08a" stroke-width="1.2"/>
          <circle cx="314" cy="17" r="4.2" fill="#f59e0b" stroke="#fffbeb" stroke-width="1.2"/>
          <circle cx="404" cy="18" r="4" fill="#ef4444" stroke="#fef08a" stroke-width="1.2"/>
          <circle cx="492" cy="16" r="4.2" fill="#f59e0b" stroke="#fffbeb" stroke-width="1.2"/>
        </g>
      </svg>
    `));

    // Red-brick fireplace hearth with glowing logs and layered flickering flames
    layer.appendChild(el('div', 'nx13-fireplace', `
      <svg viewBox="0 0 540 118" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <pattern id="nx13-bricks" width="36" height="18" patternUnits="userSpaceOnUse">
            <rect width="36" height="18" fill="#7c2d12"/>
            <rect x="1" y="1" width="16" height="7" rx="1.2" fill="#b91c1c"/>
            <rect x="19" y="1" width="16" height="7" rx="1.2" fill="#991b1b"/>
            <rect x="-8" y="10" width="16" height="7" rx="1.2" fill="#9a3412"/>
            <rect x="10" y="10" width="16" height="7" rx="1.2" fill="#b91c1c"/>
            <rect x="28" y="10" width="16" height="7" rx="1.2" fill="#991b1b"/>
          </pattern>
          <radialGradient id="nx13-fireglow" cx="50%" cy="76%" r="54%">
            <stop offset="0%" stop-color="#fef08a" stop-opacity="0.96"/>
            <stop offset="45%" stop-color="#fb923c" stop-opacity="0.58"/>
            <stop offset="100%" stop-color="#ea580c" stop-opacity="0"/>
          </radialGradient>
        </defs>

        <!-- Red brick hearth wall -->
        <rect x="0" y="22" width="540" height="96" fill="url(#nx13-bricks)"/>
        <rect x="0" y="22" width="540" height="96" fill="#431407" opacity="0.16"/>

        <!-- Carved oak mantelpiece shelf -->
        <rect x="0" y="14" width="540" height="12" rx="3" fill="#78350f" stroke="#451a03" stroke-width="1.6"/>
        <rect x="0" y="15" width="540" height="3.5" fill="#b45309" opacity="0.65"/>
        <!-- Subtle green pine trim resting on mantel edges -->
        <path d="M10 14 Q44 5 78 14 Q112 6 144 14 M396 14 Q428 6 462 14 Q496 5 530 14"
              fill="none" stroke="#15803d" stroke-width="4.5" stroke-linecap="round"/>
        <circle cx="44" cy="11" r="2.6" fill="#ef4444"/>
        <circle cx="112" cy="11" r="2.6" fill="#fde047"/>
        <circle cx="428" cy="11" r="2.6" fill="#fde047"/>
        <circle cx="496" cy="11" r="2.6" fill="#ef4444"/>

        <!-- Arched firebox opening -->
        <path d="M188 118 L188 64 C188 38 352 38 352 64 L352 118 Z"
              fill="#1c0a04" stroke="#d97706" stroke-width="3.2"/>
        <path d="M196 118 L196 68 C196 48 344 48 344 68 L344 118 Z"
              fill="#290f05"/>

        <!-- Warm pulsing light inside firebox -->
        <ellipse class="nx13-fire-halo" cx="270" cy="86" rx="74" ry="42" fill="url(#nx13-fireglow)"/>

        <!-- Flickering layered flames -->
        <g class="nx13-flame-outer">
          <path d="M226 108 C222 86 238 68 248 54 C252 72 260 58 270 40 C280 58 290 70 294 56 C306 70 318 86 314 108 Z"
                fill="#ea580c"/>
        </g>
        <g class="nx13-flame-mid">
          <path d="M238 108 C236 90 250 76 258 64 C264 76 268 62 272 52 C280 66 284 78 290 68 C298 78 304 92 300 108 Z"
                fill="#f59e0b"/>
        </g>
        <g class="nx13-flame-core">
          <path d="M250 108 C250 94 260 82 270 68 C280 82 290 94 288 108 Z"
                fill="#fef08a"/>
        </g>

        <!-- Crossed wooden logs -->
        <rect x="216" y="101" width="108" height="11" rx="5.5" fill="#7c2d12" stroke="#451a03" stroke-width="1.6" transform="rotate(-6 270 106)"/>
        <rect x="218" y="102" width="104" height="11" rx="5.5" fill="#5c210d" stroke="#2c0d04" stroke-width="1.6" transform="rotate(6 270 107)"/>
        <circle cx="222" cy="103" r="4" fill="#d97706" opacity="0.8"/>
        <circle cx="318" cy="110" r="4" fill="#d97706" opacity="0.8"/>

        <!-- Hearth stone base ledge -->
        <rect x="0" y="111" width="540" height="7" fill="#572410"/>
      </svg>
    `));

    // 4 swaying Christmas stockings hanging cleanly on left & right of the fireplace mantel
    const mantelSocks = [
      { cls: 'nx13-sock-l1', left: '6%',  body: '#dc2626', toe: '#f59e0b', stripe: '#fef08a', d: '3.5s', dl: '-0.4s' },
      { cls: 'nx13-sock-l2', left: '19%', body: '#15803d', toe: '#dc2626', stripe: '#fffbeb', d: '4.1s', dl: '-1.8s' },
      { cls: 'nx13-sock-r1', right: '19%', body: '#b91c1c', toe: '#15803d', stripe: '#fde047', d: '3.8s', dl: '-2.6s' },
      { cls: 'nx13-sock-r2', right: '6%',  body: '#166534', toe: '#f59e0b', stripe: '#fef08a', d: '4.3s', dl: '-1.1s' }
    ];
    const socksRow = el('div', 'nx13-mantel-stockings');
    mantelSocks.forEach((s) => {
      const sock = el('div', `nx13-stocking ${s.cls}`, stockingSvg(s.body, s.toe, s.stripe));
      if (s.left) sock.style.left = s.left;
      if (s.right) sock.style.right = s.right;
      sock.style.setProperty('--d', s.d);
      sock.style.setProperty('--dl', s.dl);
      socksRow.appendChild(sock);
    });
    layer.appendChild(socksRow);

    // Warm golden embers floating gently upward from the fireplace
    const embers = [
      [42, 6, 4.1, -0.5, 16], [47, 5, 3.6, -1.7, -14], [51, 7, 4.5, -2.8, 12],
      [55, 5, 3.9, -0.9, -18], [58, 6, 4.8, -3.2, 15], [45, 4, 3.4, -2.1, -10],
      [53, 5, 4.2, -1.4, 18], [49, 4, 3.7, -3.6, -12]
    ];
    embers.forEach(([x, sz, dur, dl, dx], i) => {
      const em = el('span', 'nx13-ember' + (i >= 4 ? ' nx13-mob-hide' : ''));
      em.style.left = x + '%';
      em.style.width = sz + 'px';
      em.style.height = sz + 'px';
      em.style.setProperty('--d', dur + 's');
      em.style.setProperty('--dl', dl + 's');
      em.style.setProperty('--dx', dx + 'px');
      layer.appendChild(em);
    });

    win.appendChild(layer);
  }

  // 2. Small festive stocking accent beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nx13-title-sock', stockingSvg('#dc2626', '#15803d', '#fef08a')));
  }

  // 3. Warm scattered flickering candlelight inside #shop
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nx13-shop-layer');
    const candles = [
      { cls: 'nx13-c-m1', left: '4%',  top: '164px', wax: '#fffbeb', h: 24, d: '2.3s', fd: '1.2s', dl: '-0.3s' },
      { cls: 'nx13-c-m2', right: '4%', top: '160px', wax: '#fef3c7', h: 28, d: '2.8s', fd: '1.4s', dl: '-1.5s' },
      { cls: 'nx13-c-m3', left: '22%', top: '176px', wax: '#fde68a', h: 22, d: '2.5s', fd: '1.1s', dl: '-2.1s' },
      { cls: '',          right: '24%', top: '174px', wax: '#fffbeb', h: 25, d: '3.0s', fd: '1.5s', dl: '-0.8s', mobHide: true },
      { cls: '',          left: '46%', top: '154px', wax: '#fef3c7', h: 23, d: '2.4s', fd: '1.3s', dl: '-1.9s', mobHide: true },
      { cls: '',          left: '1%',  top: '56%',   wax: '#fde68a', h: 26, d: '2.7s', fd: '1.25s', dl: '-1.1s' },
      { cls: '',          right: '1%', top: '58%',   wax: '#fffbeb', h: 24, d: '2.2s', fd: '1.35s', dl: '-2.4s' },
      { cls: '',          left: '34%', top: '86%',   wax: '#fef3c7', h: 22, d: '2.9s', fd: '1.15s', dl: '-0.6s', mobHide: true },
      { cls: '',          right: '32%', top: '88%',  wax: '#fde68a', h: 25, d: '2.6s', fd: '1.45s', dl: '-1.7s', mobHide: true }
    ];
    candles.forEach((c, i) => {
      const node = el('div', `nx13-candle ${c.cls}` + (c.mobHide ? ' nx13-mob-hide' : ''), candleSvg(i, c.wax, c.h));
      if (c.left) node.style.left = c.left;
      if (c.right) node.style.right = c.right;
      node.style.top = c.top;
      node.style.setProperty('--d', c.d);
      node.style.setProperty('--fd', c.fd);
      node.style.setProperty('--dl', c.dl);
      shopLayer.appendChild(node);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Mini swaying Christmas stocking on top-right corner of every product card
  const cardPalette = [
    ['#dc2626', '#f59e0b', '#fef08a'],
    ['#15803d', '#dc2626', '#fffbeb'],
    ['#b91c1c', '#15803d', '#fde047'],
    ['#d97706', '#b91c1c', '#fffbeb']
  ];
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const [b, t, st] = cardPalette[idx % cardPalette.length];
    const sock = el('div', 'nx13-card-sock', stockingSvg(b, t, st));
    sock.style.setProperty('--d', (3.4 + (idx % 3) * 0.45).toFixed(2) + 's');
    sock.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
    card.appendChild(sock);
  });
})();
