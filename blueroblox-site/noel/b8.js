(() => {
  if (document.documentElement.classList.contains('nx8')) return;
  document.documentElement.classList.add('nx8');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Glossy gumdrop / round candy SVG
  const candySvg = (size, fill, stroke, shine) => `
    <svg width="${size}" height="${size}" viewBox="0 0 24 24" xmlns="${SVG_NS}">
      <circle cx="12" cy="12" r="9.5" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/>
      <path d="M6.2 9.2 A6.8 6.8 0 0 1 13.8 5.2" fill="none" stroke="${shine}" stroke-width="2.4" stroke-linecap="round"/>
      <circle cx="16.2" cy="15.4" r="1.4" fill="#ffffff" opacity="0.55"/>
    </svg>
  `;

  // 1. Hero window (.m3h-win): frosting roof trim + falling round gumdrops + gingerbread village silhouette at bottom
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx8-win-layer');

    // Top cookie & white icing scalloped roof edge
    layer.appendChild(el('div', 'nx8-roof', `
      <svg viewBox="0 0 540 52" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <rect x="0" y="0" width="540" height="12" fill="#a85a24"/>
        <path d="M0 10 L540 10 L540 24 Q525 38 510 24 Q495 16 480 28 Q465 44 450 26 Q435 16 420 26 Q405 42 390 25 Q375 16 360 28 Q345 45 330 24 Q315 16 300 28 Q285 43 270 25 Q255 15 240 27 Q225 44 210 25 Q195 16 180 27 Q165 42 150 24 Q135 16 120 28 Q105 44 90 25 Q75 16 60 28 Q45 42 30 24 Q15 16 0 26 Z"
              fill="#fffdf8" stroke="#f0d9be" stroke-width="1.5"/>
        <g>
          <circle cx="32" cy="10" r="4.5" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle cx="92" cy="10" r="4.5" fill="#22c55e" stroke="#fff" stroke-width="1.2"/>
          <circle cx="152" cy="10" r="4.5" fill="#f59e0b" stroke="#fff" stroke-width="1.2"/>
          <circle cx="212" cy="10" r="4.5" fill="#ec4899" stroke="#fff" stroke-width="1.2"/>
          <circle cx="272" cy="10" r="4.5" fill="#38bdf8" stroke="#fff" stroke-width="1.2"/>
          <circle cx="332" cy="10" r="4.5" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle cx="392" cy="10" r="4.5" fill="#22c55e" stroke="#fff" stroke-width="1.2"/>
          <circle cx="452" cy="10" r="4.5" fill="#f59e0b" stroke="#fff" stroke-width="1.2"/>
          <circle cx="512" cy="10" r="4.5" fill="#ec4899" stroke="#fff" stroke-width="1.2"/>
        </g>
      </svg>
    `));

    // 18 colorful round candies falling gently inside .m3h-win
    const palette = [
      ['#f43f5e', '#be123c', '#fda4af'],
      ['#22c55e', '#15803d', '#86efac'],
      ['#f59e0b', '#b45309', '#fde68a'],
      ['#38bdf8', '#0369a1', '#bae6fd'],
      ['#a855f7', '#6b21a8', '#e9d5ff'],
      ['#fb7185', '#e11d48', '#fecdd3']
    ];
    for (let i = 0; i < 18; i++) {
      const [fill, stroke, shine] = palette[i % palette.length];
      const sz = 11 + (i % 4) * 3;
      const c = el('span', 'nx8-candy' + (i >= 10 ? ' nx8-mob-hide' : ''), candySvg(sz, fill, stroke, shine));
      c.style.left = (4 + ((i * 19) % 90)) + '%';
      c.style.setProperty('--d', (5.4 + (i % 5) * 1.15).toFixed(2) + 's');
      c.style.setProperty('--dl', (-((i * 0.87) % 6.5)).toFixed(2) + 's');
      c.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 4) * 7)) + 'px');
      c.style.setProperty('--rot', ((i % 2 === 0 ? 1 : -1) * 200) + 'deg');
      layer.appendChild(c);
    }

    // Tiny cozy gingerbread cottages in bottom-left & bottom-right corners of .m3h-win
    layer.appendChild(el('div', 'nx8-win-house', `
      <svg viewBox="0 0 540 76" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${SVG_NS}">
        <!-- Left mini gingerbread cottage -->
        <g transform="translate(14,16)">
          <rect x="6" y="24" width="52" height="36" rx="4" fill="#b46328" stroke="#7c3e12" stroke-width="2"/>
          <polygon points="0,26 32,2 64,26" fill="#9a4d1a" stroke="#7c3e12" stroke-width="2"/>
          <path d="M0 26 L32 2 L64 26" fill="none" stroke="#fffdf8" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
          <rect x="24" y="38" width="16" height="22" rx="8" fill="#5c2a0c" stroke="#fffdf8" stroke-width="2"/>
          <circle cx="15" cy="36" r="4" fill="#fef08a" stroke="#fffdf8" stroke-width="1.5"/>
          <circle cx="49" cy="36" r="4" fill="#fef08a" stroke="#fffdf8" stroke-width="1.5"/>
          <circle cx="32" cy="14" r="3.5" fill="#ef4444" stroke="#fff" stroke-width="1"/>
        </g>
        <!-- Right mini gingerbread cottage -->
        <g transform="translate(462,18)">
          <rect x="6" y="22" width="52" height="36" rx="4" fill="#b46328" stroke="#7c3e12" stroke-width="2"/>
          <polygon points="0,24 32,0 64,24" fill="#9a4d1a" stroke="#7c3e12" stroke-width="2"/>
          <path d="M0 24 L32 0 L64 24" fill="none" stroke="#fffdf8" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
          <rect x="24" y="36" width="16" height="22" rx="8" fill="#5c2a0c" stroke="#fffdf8" stroke-width="2"/>
          <circle cx="15" cy="34" r="4" fill="#bae6fd" stroke="#fffdf8" stroke-width="1.5"/>
          <circle cx="49" cy="34" r="4" fill="#bae6fd" stroke="#fffdf8" stroke-width="1.5"/>
          <circle cx="32" cy="12" r="3.5" fill="#22c55e" stroke="#fff" stroke-width="1"/>
        </g>
      </svg>
    `));

    win.appendChild(layer);
  }

  // 2. Waving gingerbread person standing next to #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    const ginger = el('span', 'nx8-ginger', `
      <svg viewBox="0 0 60 66" width="100%" height="100%" xmlns="${SVG_NS}">
        <!-- Waving right arm -->
        <g class="nx8-arm">
          <path d="M40 28 L53 16" stroke="#b86528" stroke-width="9" stroke-linecap="round"/>
          <path d="M40 28 L53 16" stroke="#8c4414" stroke-width="1.5" fill="none"/>
          <path d="M48 21 L52 17" stroke="#fffdf8" stroke-width="2.4" stroke-linecap="round"/>
        </g>
        <!-- Left arm -->
        <path d="M20 29 L8 37" stroke="#b86528" stroke-width="9" stroke-linecap="round"/>
        <path d="M11 35 L15 32" stroke="#fffdf8" stroke-width="2.2" stroke-linecap="round"/>
        <!-- Legs -->
        <path d="M24 44 L19 59" stroke="#b86528" stroke-width="9.5" stroke-linecap="round"/>
        <path d="M36 44 L41 59" stroke="#b86528" stroke-width="9.5" stroke-linecap="round"/>
        <path d="M18 55 L22 55" stroke="#fffdf8" stroke-width="2.2" stroke-linecap="round"/>
        <path d="M38 55 L42 55" stroke="#fffdf8" stroke-width="2.2" stroke-linecap="round"/>
        <!-- Torso -->
        <rect x="19" y="24" width="22" height="25" rx="10" fill="#c06c2c" stroke="#853f12" stroke-width="1.6"/>
        <!-- Head -->
        <circle cx="30" cy="15" r="12.5" fill="#c5702e" stroke="#853f12" stroke-width="1.6"/>
        <!-- Frosting hair swirl -->
        <path d="M21 8 Q30 3 39 8" fill="none" stroke="#fffdf8" stroke-width="2.4" stroke-linecap="round"/>
        <!-- Eyes & rosy cheeks & smile -->
        <circle cx="25.5" cy="14" r="2" fill="#2d1606"/>
        <circle cx="26.1" cy="13.4" r="0.6" fill="#fff"/>
        <circle cx="34.5" cy="14" r="2" fill="#2d1606"/>
        <circle cx="35.1" cy="13.4" r="0.6" fill="#fff"/>
        <circle cx="22.5" cy="17.2" r="2" fill="#fb7185" opacity="0.6"/>
        <circle cx="37.5" cy="17.2" r="2" fill="#fb7185" opacity="0.6"/>
        <path d="M25.5 18.8 Q30 22.8 34.5 18.8" fill="none" stroke="#fffdf8" stroke-width="2.1" stroke-linecap="round"/>
        <!-- Festive red bow tie -->
        <polygon points="24,25 30,28 24,31" fill="#ef4444"/>
        <polygon points="36,25 30,28 36,31" fill="#ef4444"/>
        <circle cx="30" cy="28" r="2" fill="#fde047"/>
        <!-- Gumdrop buttons -->
        <circle cx="30" cy="35.5" r="2.6" fill="#22c55e" stroke="#fff" stroke-width="1"/>
        <circle cx="30" cy="43" r="2.6" fill="#38bdf8" stroke="#fff" stroke-width="1"/>
      </svg>
    `);
    catTitle.appendChild(ginger);
  }

  // 3. Shop top icing trim
  const shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nx8-shop-trim', `
      <svg viewBox="0 0 1180 26" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M0 0 L1180 0 L1180 12 Q1150 24 1120 12 Q1090 4 1060 15 Q1030 25 1000 12 Q970 5 940 16 Q910 25 880 12 Q850 5 820 15 Q790 25 760 12 Q730 5 700 16 Q670 25 640 12 Q610 5 580 15 Q550 25 520 12 Q490 5 460 16 Q430 25 400 12 Q370 5 340 15 Q310 25 280 12 Q250 5 220 16 Q190 25 160 12 Q130 5 100 15 Q70 25 40 12 Q20 5 0 14 Z"
              fill="#fffdf8" opacity="0.88"/>
      </svg>
    `), shop.firstChild);
  }

  // 4. Every product card: dripping white icing SVG along top rim + colorful candy dots around cookie border
  const dotColors = ['#ef4444', '#22c55e', '#f59e0b', '#38bdf8', '#ec4899', '#a855f7'];
  const dotPositions = [
    ['8px', '4px', null, null],
    [null, '4px', '8px', null],
    ['-4px', '32%', null, null],
    [null, '32%', '-4px', null],
    ['-4px', '66%', null, null],
    [null, '66%', '-4px', null],
    ['14px', null, null, '-4px'],
    [null, null, '14px', '-4px']
  ];

  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    // Crisp uniform brown gingerbread cookie border overlay (unaffected by card gradient border)
    card.appendChild(el('div', 'nx8-cookie-rim'));

    // White glossy icing drips along top edge of card (stays cleanly under span.hot)
    const icing = el('div', 'nx8-icing', `
      <svg viewBox="0 0 266 42" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M2 22 C2 8 10 2 24 2 L242 2 C256 2 264 8 264 22 L264 25
                 Q255 34 246 21 Q238 11 230 26 Q223 39 214 20 Q204 12 194 24
                 Q184 35 174 17 Q162 11 150 18 Q133 24 116 18 Q104 11 92 17
                 Q82 35 72 24 Q62 12 52 20 Q43 39 36 26 Q28 11 20 21 Q11 34 2 25 Z"
              fill="#fffdf8" stroke="#e9c8a2" stroke-width="1.5"/>
        <path d="M22 6 L78 6 M188 6 L244 6" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" opacity="0.9"/>
      </svg>
    `);
    card.appendChild(icing);

    // Colorful candy dots studded along the gingerbread cookie border
    const dotsWrap = el('div', 'nx8-dots');
    dotPositions.forEach(([left, top, right, bottom], j) => {
      const d = el('span', 'nx8-dot');
      d.style.background = dotColors[(idx + j) % dotColors.length];
      if (left !== null) d.style.left = left;
      if (top !== null) d.style.top = top;
      if (right !== null) d.style.right = right;
      if (bottom !== null) d.style.bottom = bottom;
      d.style.setProperty('--dl', (-((idx * 0.5 + j * 0.4) % 3.2)).toFixed(2) + 's');
      dotsWrap.appendChild(d);
    });
    card.appendChild(dotsWrap);
  });
})();
