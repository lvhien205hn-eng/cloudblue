(() => {
  if (document.documentElement.classList.contains('nx11')) return;
  document.documentElement.classList.add('nx11');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // 1. Inside .m3h-win: crystal glass sheen, swirling snowflakes, and curved snowbank (behind .m3h-logo)
  const win = document.querySelector('.m3h-win');
  if (win) {
    const inner = el('div', 'nx11-globe-inner');
    inner.appendChild(el('div', 'nx11-sheen-sweep'));

    // Diagonal curved specular highlights around crystal rim
    inner.appendChild(el('div', 'nx11-sheen', `
      <svg viewBox="0 0 500 400" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx11-gl1" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.72"/>
            <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <!-- Upper-left curved crystal highlight -->
        <path d="M52 140 C68 58 140 20 218 18 C154 34 94 76 74 148 Z" fill="url(#nx11-gl1)"/>
        <!-- Subtle secondary diagonal streak near top-right rim -->
        <path d="M352 28 C402 44 438 80 454 128 C432 88 398 58 346 42 Z" fill="#ffffff" opacity="0.34"/>
        <!-- Tiny crystal gleam dots -->
        <circle cx="96" cy="64" r="5" fill="#ffffff" opacity="0.82"/>
        <circle cx="114" cy="48" r="2.8" fill="#ffffff" opacity="0.72"/>
      </svg>
    `));

    // 26 swirling snow particles inside crystal dome
    const vortex = el('div', 'nx11-vortex');
    for (let i = 0; i < 26; i++) {
      const cls = 'nx11-swirl ' + (i % 2 === 0 ? 'nx11-swirl-a' : 'nx11-swirl-b') + (i >= 14 ? ' nx11-mob-hide' : '');
      const flake = el('span', cls);
      const sz = 3.2 + (i % 4) * 1.5;
      // Distribute nicely around the dome interior
      const x = 10 + ((i * 23) % 80);
      const y = 12 + ((i * 19) % 72);
      flake.style.left = x + '%';
      flake.style.top = y + '%';
      flake.style.width = sz + 'px';
      flake.style.height = sz + 'px';
      flake.style.setProperty('--d', (4.8 + (i % 5) * 0.9).toFixed(2) + 's');
      flake.style.setProperty('--dl', (-((i * 0.71) % 6)).toFixed(2) + 's');
      vortex.appendChild(flake);
    }
    inner.appendChild(vortex);

    // Settled white snowbank & mini evergreen pines at bottom of crystal dome
    inner.appendChild(el('div', 'nx11-snowbank', `
      <svg viewBox="0 0 500 68" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx11-sb" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ffffff"/>
            <stop offset="100%" stop-color="#d8eefc"/>
          </linearGradient>
        </defs>
        <!-- Tiny snow-dusted pines on left and right edges -->
        <g transform="translate(52,6)">
          <polygon points="14,0 2,26 26,26" fill="#15803d"/>
          <polygon points="14,10 0,38 28,38" fill="#166534"/>
          <polygon points="14,0 8,13 20,13" fill="#ffffff" opacity="0.88"/>
        </g>
        <g transform="translate(418,8)">
          <polygon points="14,0 2,26 26,26" fill="#15803d"/>
          <polygon points="14,10 0,38 28,38" fill="#166534"/>
          <polygon points="14,0 8,13 20,13" fill="#ffffff" opacity="0.88"/>
        </g>
        <path d="M0 68 L0 36 Q115 16 250 32 Q385 16 500 36 L500 68 Z" fill="url(#nx11-sb)"/>
        <path d="M0 44 Q130 28 250 40 Q375 28 500 44" fill="none" stroke="#bae6fd" stroke-width="2" opacity="0.7"/>
      </svg>
    `));

    win.appendChild(inner);
  }

  // 2. Red wooden snow-globe pedestal base with "Merry Christmas" plaque on .m3h-stage
  const stage = document.querySelector('.m3h-stage');
  if (stage) {
    const base = el('div', 'nx11-base', `
      <svg viewBox="0 0 320 66" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx11-wd" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#7f1d1d"/>
            <stop offset="22%" stop-color="#b91c1c"/>
            <stop offset="50%" stop-color="#dc2626"/>
            <stop offset="78%" stop-color="#b91c1c"/>
            <stop offset="100%" stop-color="#7f1d1d"/>
          </linearGradient>
          <linearGradient id="nx11-gd" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#b45309"/>
            <stop offset="30%" stop-color="#fde047"/>
            <stop offset="55%" stop-color="#fef9c3"/>
            <stop offset="80%" stop-color="#f59e0b"/>
            <stop offset="100%" stop-color="#92400e"/>
          </linearGradient>
        </defs>
        <!-- Upper gold collar -->
        <rect x="38" y="4" width="244" height="8" rx="4" fill="url(#nx11-gd)" stroke="#78350f" stroke-width="1"/>
        <!-- Carved red wood trapezoid body -->
        <path d="M32 12 L288 12 L308 54 C310 59 306 62 300 62 L20 62 C14 62 10 59 12 54 Z"
              fill="url(#nx11-wd)" stroke="#5c1111" stroke-width="1.6"/>
        <!-- Bottom gold molding -->
        <rect x="14" y="54" width="292" height="6" rx="3" fill="url(#nx11-gd)"/>
        <!-- Brass nameplate -->
        <rect x="68" y="21" width="184" height="26" rx="7" fill="url(#nx11-gd)" stroke="#78350f" stroke-width="1.2"/>
        <circle cx="77" cy="34" r="2.1" fill="#78350f"/>
        <circle cx="243" cy="34" r="2.1" fill="#78350f"/>
        <text x="160" y="38.5" text-anchor="middle" font-family="Be Vietnam Pro, Georgia, serif" font-size="14.5" font-weight="800" fill="#6b1414" letter-spacing="0.4">Merry Christmas</text>
      </svg>
    `);
    stage.appendChild(base);
  }

  // 3. Product cards: miniature crystal snow globe perched at corner + settled corner snow
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const dl = (-idx * 0.65).toFixed(2) + 's';
    const mini = el('div', 'nx11-mini-globe', `
      <svg viewBox="0 0 48 52" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <radialGradient id="nx11-mg-${idx}" cx="35%" cy="30%" r="70%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>
            <stop offset="48%" stop-color="#bae6fd" stop-opacity="0.72"/>
            <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.65"/>
          </radialGradient>
        </defs>
        <!-- Crystal orb -->
        <circle cx="24" cy="22" r="19" fill="url(#nx11-mg-${idx})" stroke="#ffffff" stroke-width="2.2"/>
        <!-- Mini tree inside orb -->
        <polygon points="24,11 16,25 32,25" fill="#15803d"/>
        <polygon points="24,17 14,31 34,31" fill="#166534"/>
        <polygon points="24,9.5 25.3,12 28,12.2 26,13.8 26.5,16.4 24,15 21.5,16.4 22,13.8 20,12.2 22.7,12" fill="#fde047"/>
        <!-- Settled snow inside orb -->
        <path d="M8 31 Q24 26 40 31 A19 19 0 0 1 8 31 Z" fill="#ffffff"/>
        <!-- Tiny snow dots -->
        <circle class="nx11-mini-dot" cx="15" cy="17" r="1.6" fill="#ffffff"/>
        <circle class="nx11-mini-dot" cx="33" cy="15" r="1.4" fill="#ffffff"/>
        <circle class="nx11-mini-dot" cx="31" cy="23" r="1.3" fill="#ffffff"/>
        <!-- Curved white specular highlight -->
        <path d="M11 18 A13 13 0 0 1 20 8.5" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.88"/>
        <!-- Red wooden base -->
        <path d="M12 39 L36 39 L39 48 C39 49.5 38 50 36.5 50 L11.5 50 C10 50 9 49.5 9 48 Z" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.2"/>
        <rect x="13" y="42.5" width="22" height="3.2" rx="1.6" fill="#fde047"/>
      </svg>
    `);
    mini.style.setProperty('--dl', dl);
    card.appendChild(mini);

    // Soft settled snow cap along top-left corner of card
    const cap = el('div', 'nx11-corner-snow', `
      <svg viewBox="0 0 68 24" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M2 16 C4 5 14 2 28 2 C42 2 54 4 64 11 C55 13 48 16 40 12 C32 8 24 18 16 14 C10 11 5 20 2 16 Z"
              fill="#ffffff" stroke="#dbeafe" stroke-width="1.2"/>
      </svg>
    `);
    card.appendChild(cap);
  });

  // 4. Subtle frost crystal sparkles in #shop sky
  const shop = document.getElementById('shop');
  if (shop) {
    const pts = [
      [10, 7, 13], [28, 4, 10], [52, 8, 12], [75, 5, 11], [91, 9, 12]
    ];
    pts.forEach(([x, y, sz], i) => {
      const sp = el('span', 'nx11-spark' + (i >= 3 ? ' nx11-mob-hide' : ''), `
        <svg width="${sz}" height="${sz}" viewBox="0 0 18 18" xmlns="${SVG_NS}">
          <path d="M9 1 L10.7 7.3 L17 9 L10.7 10.7 L9 17 L7.3 10.7 L1 9 L7.3 7.3 Z" fill="#ffffff"/>
        </svg>
      `);
      sp.style.left = x + '%';
      sp.style.top = y + '%';
      sp.style.setProperty('--d', (2.6 + i * 0.45).toFixed(2) + 's');
      sp.style.setProperty('--dl', (-i * 0.5).toFixed(2) + 's');
      shop.insertBefore(sp, shop.firstChild);
    });
  }
})();
