(function () {
  if (document.documentElement.classList.contains('nn16')) return;
  document.documentElement.classList.add('nn16');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Golden double-eighth musical note SVG
  const noteDoubleSvg = (id) => `
    <svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <linearGradient id="nn16-ng-${id}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#fffbeb"/>
          <stop offset="45%" stop-color="#facc15"/>
          <stop offset="100%" stop-color="#b45309"/>
        </linearGradient>
      </defs>
      <path d="M13 31 V10 L32 6 V27" fill="none" stroke="url(#nn16-ng-${id})" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M13 15 L32 11" fill="none" stroke="url(#nn16-ng-${id})" stroke-width="3" stroke-linecap="round"/>
      <ellipse cx="9.5" cy="31.5" rx="5.2" ry="3.8" transform="rotate(-18 9.5 31.5)" fill="url(#nn16-ng-${id})" stroke="#92400e" stroke-width="0.9"/>
      <ellipse cx="28.5" cy="27.5" rx="5.2" ry="3.8" transform="rotate(-18 28.5 27.5)" fill="url(#nn16-ng-${id})" stroke="#92400e" stroke-width="0.9"/>
    </svg>`;

  // Single golden eighth note SVG
  const noteSingleSvg = () => `
    <svg viewBox="0 0 28 36" width="100%" height="100%" xmlns="${NS}">
      <path d="M13 28 V6 C19 8 24 12 22 18" fill="none" stroke="#f59e0b" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
      <ellipse cx="9.5" cy="28.5" rx="5.2" ry="3.8" transform="rotate(-18 9.5 28.5)" fill="#fde047" stroke="#92400e" stroke-width="1"/>
    </svg>`;

  // Mini music-box charm (snow-globe dome with tiny pine + brass key) for product cards
  const miniBoxCharmSvg = (id) => `
    <svg viewBox="0 0 48 52" width="100%" height="100%" xmlns="${NS}">
      <defs>
        <linearGradient id="nn16-bg-${id}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#fef08a"/><stop offset="55%" stop-color="#eab308"/><stop offset="100%" stop-color="#92400e"/>
        </linearGradient>
      </defs>
      <!-- Glass music-box dome -->
      <circle cx="24" cy="22" r="16" fill="#eff6ff" stroke="url(#nn16-bg-${id})" stroke-width="2.2"/>
      <path d="M14 14 A11 11 0 0 1 25 10" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>
      <!-- Mini Christmas tree inside dome -->
      <polygon points="24,11 15,27 33,27" fill="#15803d"/>
      <polygon points="24,18 13,31 35,31" fill="#166534"/>
      <circle cx="24" cy="11" r="2.6" fill="#fde047"/>
      <circle cx="20" cy="23" r="1.6" fill="#ef4444"/>
      <circle cx="27" cy="26" r="1.6" fill="#facc15"/>
      <!-- Burgundy & gold music box pedestal -->
      <path d="M10 34 L38 34 L41 44 C32 47 16 47 7 44 Z" fill="#9f1239" stroke="url(#nn16-bg-${id})" stroke-width="1.8"/>
      <line x1="12" y1="39" x2="36" y2="39" stroke="#fde047" stroke-width="1.5" stroke-dasharray="3 3"/>
      <!-- Tiny golden note floating off corner -->
      <circle cx="39" cy="9" r="2.4" fill="#facc15" stroke="#92400e" stroke-width="0.7"/>
      <path d="M41 9 V2 L46 4" fill="none" stroke="#d97706" stroke-width="1.6" stroke-linecap="round"/>
    </svg>`;

  // 1. Decorate .m3h-win: brass filigree top corners + round Christmas carousel music box + floating golden notes
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn16-win-layer');

    // Antique brass musical filigree arch across top corners
    layer.appendChild(el('div', 'nn16-filigree', `
      <svg viewBox="0 0 640 70" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn16-brass" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#b45309"/>
            <stop offset="25%" stop-color="#fde047"/>
            <stop offset="50%" stop-color="#d97706"/>
            <stop offset="75%" stop-color="#fef08a"/>
            <stop offset="100%" stop-color="#b45309"/>
          </linearGradient>
        </defs>
        <path d="M0 0 L640 0 L640 16 Q480 42 320 14 Q160 42 0 16 Z" fill="#9f1239" opacity="0.82"/>
        <path d="M0 16 Q160 42 320 14 Q480 42 640 16" fill="none" stroke="url(#nn16-brass)" stroke-width="3.2"/>
        <path d="M0 24 Q160 50 320 22 Q480 50 640 24" fill="none" stroke="#fde047" stroke-width="1.2" stroke-dasharray="5 5" opacity="0.85"/>
        <!-- Corner brass medallions -->
        <circle cx="32" cy="18" r="6" fill="#fde047" stroke="#92400e" stroke-width="1.4"/>
        <circle cx="608" cy="18" r="6" fill="#fde047" stroke="#92400e" stroke-width="1.4"/>
        <circle cx="320" cy="14" r="7" fill="#fef08a" stroke="#92400e" stroke-width="1.5"/>
      </svg>
    `));

    // Ornate round Christmas carousel music box in bottom-right corner
    layer.appendChild(el('div', 'nn16-musicbox', `
      <svg viewBox="0 0 186 212" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn16-gold2" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#fffbeb"/>
            <stop offset="35%" stop-color="#fde047"/>
            <stop offset="75%" stop-color="#d97706"/>
            <stop offset="100%" stop-color="#92400e"/>
          </linearGradient>
          <linearGradient id="nn16-velvet" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#6b0f26"/>
            <stop offset="35%" stop-color="#be123c"/>
            <stop offset="68%" stop-color="#9f1239"/>
            <stop offset="100%" stop-color="#580a1f"/>
          </linearGradient>
          <radialGradient id="nn16-dome" cx="38%" cy="32%" r="65%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.72"/>
            <stop offset="55%" stop-color="#e0f2fe" stop-opacity="0.34"/>
            <stop offset="100%" stop-color="#93c5fd" stop-opacity="0.22"/>
          </radialGradient>
        </defs>

        <!-- Carousel canopy roof dome -->
        <path d="M36 58 Q96 8 156 58 Z" fill="url(#nn16-velvet)" stroke="url(#nn16-gold2)" stroke-width="2.4"/>
        <path d="M58 58 Q96 18 134 58 Z" fill="#fffbeb" opacity="0.22"/>
        <path d="M80 58 Q96 22 112 58 Z" fill="url(#nn16-gold2)" opacity="0.72"/>
        <!-- Scalloped golden fringe along canopy edge -->
        <path d="M34 58 Q46 68 58 58 Q70 68 82 58 Q96 68 110 58 Q122 68 134 58 Q146 68 158 58"
              fill="url(#nn16-gold2)" stroke="#92400e" stroke-width="1.2"/>
        <!-- Top golden finial star -->
        <polygon points="96,4 99,13 108,14 101,20 103,29 96,24 89,29 91,20 84,14 93,13"
                 fill="#fde047" stroke="#92400e" stroke-width="1.2"/>

        <!-- Glass carousel cylinder glow -->
        <rect x="44" y="59" width="104" height="82" rx="14" fill="url(#nn16-dome)" stroke="url(#nn16-gold2)" stroke-width="1.6"/>
        <!-- Brass carousel poles -->
        <line x1="60" y1="60" x2="60" y2="140" stroke="url(#nn16-gold2)" stroke-width="2.8"/>
        <line x1="132" y1="60" x2="132" y2="140" stroke="url(#nn16-gold2)" stroke-width="2.8"/>

        <!-- Center decorated miniature Christmas tree -->
        <g transform="translate(96,66)">
          <rect x="-4" y="58" width="8" height="14" fill="#78350f"/>
          <polygon points="0,4 -18,30 18,30" fill="#15803d" stroke="#064e3b" stroke-width="1.2"/>
          <polygon points="0,18 -23,46 23,46" fill="#166534" stroke="#064e3b" stroke-width="1.2"/>
          <polygon points="0,32 -27,62 27,62" fill="#14532d" stroke="#064e3b" stroke-width="1.2"/>
          <circle cx="0" cy="4" r="4" fill="#fde047"/>
          <circle cx="-8" cy="24" r="2.6" fill="#ef4444"/>
          <circle cx="9" cy="36" r="2.6" fill="#fde047"/>
          <circle cx="-11" cy="48" r="2.6" fill="#38bdf8"/>
          <circle cx="11" cy="52" r="2.6" fill="#ef4444"/>
        </g>

        <!-- Prancing carousel pony A (left) -->
        <g class="nn16-pony-a">
          <g transform="translate(46,96)">
            <ellipse cx="14" cy="18" rx="11" ry="6.5" fill="#fffbeb" stroke="#b45309" stroke-width="1.3"/>
            <path d="M21 15 L26 5 L32 8 L28 14 L23 18 Z" fill="#fffbeb" stroke="#b45309" stroke-width="1.2"/>
            <rect x="9" y="13" width="9" height="6" rx="2" fill="#be123c"/>
            <line x1="8" y1="23" x2="4" y2="33" stroke="#d97706" stroke-width="2.6" stroke-linecap="round"/>
            <line x1="20" y1="23" x2="25" y2="32" stroke="#d97706" stroke-width="2.6" stroke-linecap="round"/>
            <path d="M4 16 C0 15 0 22 4 23" fill="none" stroke="#fde047" stroke-width="2.4" stroke-linecap="round"/>
          </g>
        </g>

        <!-- Prancing carousel pony B (right, facing left) -->
        <g class="nn16-pony-b">
          <g transform="translate(110,100)">
            <ellipse cx="18" cy="18" rx="11" ry="6.5" fill="#fef3c7" stroke="#b45309" stroke-width="1.3"/>
            <path d="M11 15 L6 5 L0 8 L4 14 L9 18 Z" fill="#fef3c7" stroke="#b45309" stroke-width="1.2"/>
            <rect x="14" y="13" width="9" height="6" rx="2" fill="#15803d"/>
            <line x1="12" y1="23" x2="7" y2="32" stroke="#d97706" stroke-width="2.6" stroke-linecap="round"/>
            <line x1="24" y1="23" x2="28" y2="33" stroke="#d97706" stroke-width="2.6" stroke-linecap="round"/>
            <path d="M28 16 C32 15 32 22 28 23" fill="none" stroke="#fde047" stroke-width="2.4" stroke-linecap="round"/>
          </g>
        </g>

        <!-- Rotating brass wind-up key on left side of base -->
        <g transform="translate(14,158)">
          <rect x="14" y="12" width="16" height="5" rx="2" fill="url(#nn16-gold2)"/>
          <g class="nn16-key-spin">
            <ellipse cx="11" cy="8" rx="7" ry="6" fill="none" stroke="url(#nn16-gold2)" stroke-width="3.6"/>
            <ellipse cx="11" cy="21" rx="7" ry="6" fill="none" stroke="url(#nn16-gold2)" stroke-width="3.6"/>
          </g>
        </g>

        <!-- Round burgundy velvet & brass carved music-box pedestal base -->
        <ellipse cx="96" cy="142" rx="64" ry="12" fill="url(#nn16-gold2)" stroke="#78350f" stroke-width="1.5"/>
        <path d="M32 142 L38 186 C64 202 128 202 154 186 L160 142 Z" fill="url(#nn16-velvet)" stroke="url(#nn16-gold2)" stroke-width="2.2"/>
        <path d="M36 164 Q96 180 156 164" fill="none" stroke="url(#nn16-gold2)" stroke-width="2.5"/>
        <ellipse cx="96" cy="190" rx="62" ry="11" fill="url(#nn16-gold2)" stroke="#78350f" stroke-width="1.5"/>
        <!-- Golden scroll crest on front of base -->
        <circle cx="96" cy="166" r="9" fill="#fde047" stroke="#92400e" stroke-width="1.5"/>
        <path d="M96 160 L97.5 164.5 L102 166 L97.5 167.5 L96 172 L94.5 167.5 L90 166 L94.5 164.5 Z" fill="#9f1239"/>
      </svg>
    `));

    // Companion vintage brass treble-clef & holly crest at bottom-left corner
    layer.appendChild(el('div', 'nn16-left-crest', `
      <svg viewBox="0 0 110 110" width="100%" height="100%" xmlns="${NS}">
        <path d="M12 88 Q48 70 96 92" fill="none" stroke="#eab308" stroke-width="2" opacity="0.8"/>
        <path d="M16 96 Q52 78 98 100" fill="none" stroke="#fde047" stroke-width="1.5" opacity="0.7"/>
        <!-- Golden festive holly leaves -->
        <path d="M24 88 Q8 72 16 58 Q30 68 34 86 Z" fill="#15803d" stroke="#064e3b" stroke-width="1.3"/>
        <path d="M34 86 Q44 68 60 72 Q52 86 38 92 Z" fill="#166534" stroke="#064e3b" stroke-width="1.3"/>
        <circle cx="32" cy="85" r="4.5" fill="#dc2626" stroke="#fde047" stroke-width="1"/>
        <circle cx="40" cy="89" r="4" fill="#dc2626" stroke="#fde047" stroke-width="1"/>
        <circle cx="28" cy="92" r="3.8" fill="#ef4444" stroke="#fde047" stroke-width="1"/>
        <!-- Brass ornamental music note -->
        <g transform="translate(36,24)">
          <path d="M14 42 V10 L40 4 V36" fill="none" stroke="#f59e0b" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M14 17 L40 11" fill="none" stroke="#fde047" stroke-width="3.6" stroke-linecap="round"/>
          <ellipse cx="9" cy="43" rx="6.5" ry="4.8" transform="rotate(-18 9 43)" fill="#fde047" stroke="#92400e" stroke-width="1.2"/>
          <ellipse cx="35" cy="37" rx="6.5" ry="4.8" transform="rotate(-18 35 37)" fill="#fde047" stroke="#92400e" stroke-width="1.2"/>
        </g>
      </svg>
    `));

    // Shimmering golden musical notes drifting upward from the music box across the upper sky
    const notes = [
      { right: '22%', bottom: '48%', w: 28, h: 30, dbl: true,  d: '4.8s', dl: '-0.6s', dx: '-18px' },
      { right: '32%', bottom: '68%', w: 24, h: 28, dbl: false, d: '5.4s', dl: '-1.8s', dx: '-24px' },
      { right: '10%', bottom: '56%', w: 22, h: 26, dbl: false, d: '4.5s', dl: '-2.6s', dx: '-12px' },
      { left: '22%',  top: '14%',    w: 26, h: 28, dbl: true,  d: '5.8s', dl: '-1.2s', dx: '16px' },
      { left: '46%',  top: '10%',    w: 22, h: 26, dbl: false, d: '5.0s', dl: '-3.1s', dx: '-14px', mob: true },
      { right: '26%', top: '12%',    w: 26, h: 28, dbl: true,  d: '5.2s', dl: '-2.2s', dx: '-16px', mob: true }
    ];
    notes.forEach((n, i) => {
      const nd = el('div', 'nn16-note' + (n.mob ? ' nn16-mob-hide' : ''), n.dbl ? noteDoubleSvg('w' + i) : noteSingleSvg());
      if (n.left) nd.style.left = n.left;
      if (n.right) nd.style.right = n.right;
      if (n.top) nd.style.top = n.top;
      if (n.bottom) nd.style.bottom = n.bottom;
      nd.style.width = n.w + 'px';
      nd.style.height = n.h + 'px';
      nd.style.setProperty('--d', n.d);
      nd.style.setProperty('--dl', n.dl);
      nd.style.setProperty('--dx', n.dx);
      layer.appendChild(nd);
    });

    win.appendChild(layer);
  }

  // 2. #shop flowing golden musical staff & drifting golden notes
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn16-shop-layer');
    shopLayer.appendChild(el('div', 'nn16-shop-staff', `
      <svg viewBox="0 0 1200 150" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn16-stf" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#d97706" stop-opacity="0.1"/>
            <stop offset="30%" stop-color="#eab308" stop-opacity="0.58"/>
            <stop offset="70%" stop-color="#f59e0b" stop-opacity="0.62"/>
            <stop offset="100%" stop-color="#d97706" stop-opacity="0.1"/>
          </linearGradient>
        </defs>
        <!-- Flowing 5-line golden musical staff wave -->
        <path d="M0 78 Q300 22 600 84 T1200 66" fill="none" stroke="url(#nn16-stf)" stroke-width="1.5"/>
        <path d="M0 88 Q300 32 600 94 T1200 76" fill="none" stroke="url(#nn16-stf)" stroke-width="1.5"/>
        <path d="M0 98 Q300 42 600 104 T1200 86" fill="none" stroke="url(#nn16-stf)" stroke-width="1.5"/>
        <path d="M0 108 Q300 52 600 114 T1200 96" fill="none" stroke="url(#nn16-stf)" stroke-width="1.5"/>
        <!-- Sparkling golden notes perched along the staff -->
        <g transform="translate(180,34) scale(0.95)">
          <path d="M10 30 V8 L28 4 V26" fill="none" stroke="#d97706" stroke-width="3" stroke-linecap="round"/>
          <ellipse cx="7" cy="30" rx="5" ry="3.5" fill="#facc15" stroke="#92400e" stroke-width="1"/>
          <ellipse cx="25" cy="26" rx="5" ry="3.5" fill="#facc15" stroke="#92400e" stroke-width="1"/>
        </g>
        <g transform="translate(520,56) scale(0.85)">
          <path d="M12 28 V6 C18 8 22 12 20 18" fill="none" stroke="#d97706" stroke-width="3" stroke-linecap="round"/>
          <ellipse cx="9" cy="28" rx="5" ry="3.5" fill="#fde047" stroke="#92400e" stroke-width="1"/>
        </g>
        <g transform="translate(880,44) scale(0.95)">
          <path d="M10 30 V8 L28 4 V26" fill="none" stroke="#d97706" stroke-width="3" stroke-linecap="round"/>
          <ellipse cx="7" cy="30" rx="5" ry="3.5" fill="#facc15" stroke="#92400e" stroke-width="1"/>
          <ellipse cx="25" cy="26" rx="5" ry="3.5" fill="#facc15" stroke="#92400e" stroke-width="1"/>
        </g>
      </svg>
    `));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Golden musical note beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn16-title-note', noteDoubleSvg('title')));
  }

  // 4. Product cards: miniature ornate music-box dome charm at top-right corner
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn16Done) return;
      card.dataset.nn16Done = '1';
      const box = el('div', 'nn16-card-charm', miniBoxCharmSvg('c' + idx));
      box.style.setProperty('--d', (3.2 + (idx % 3) * 0.45).toFixed(2) + 's');
      box.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(box);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
