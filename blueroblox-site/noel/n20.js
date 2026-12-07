(function () {
  if (document.documentElement.classList.contains('nn20')) return;
  document.documentElement.classList.add('nn20');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Graceful curling cream steam SVG
  const steamCurlSvg = () => `
    <svg viewBox="0 0 36 86" width="100%" height="100%" xmlns="${NS}">
      <path d="M18 82 C6 64 30 48 14 30 C4 18 22 10 18 2"
            fill="none" stroke="#fff8ee" stroke-width="5" stroke-linecap="round" opacity="0.88"/>
      <path d="M23 74 C32 58 12 44 24 26"
            fill="none" stroke="#fef3c7" stroke-width="2.6" stroke-linecap="round" opacity="0.7"/>
    </svg>`;

  // Plump toasted marshmallow SVG
  const mallowSvg = (rot) => `
    <svg viewBox="0 0 28 24" width="100%" height="100%" xmlns="${NS}">
      <g transform="rotate(${rot} 14 12)">
        <rect x="4" y="4" width="20" height="16" rx="6" fill="#fff8ee" stroke="#d4a373" stroke-width="1.4"/>
        <ellipse cx="14" cy="7.5" rx="8" ry="3.2" fill="#ffffff"/>
        <ellipse cx="14" cy="17.5" rx="7" ry="2.2" fill="#fde68a" opacity="0.45"/>
      </g>
    </svg>`;

  // Mini cozy hot cocoa mug with marshmallows & candy cane (for cards & #cat-title)
  const miniMugSvg = (mugCol) => `
    <svg viewBox="0 0 54 56" width="100%" height="100%" xmlns="${NS}">
      <!-- Tiny rising steam -->
      <path d="M20 12 C16 7 24 4 20 1 M30 11 C27 6 33 4 30 1" fill="none" stroke="#fff8ee" stroke-width="2.2" stroke-linecap="round"/>
      <!-- Striped peppermint candy cane sticking out -->
      <path d="M35 20 L42 7 C44 3 49 5 48 10" fill="none" stroke="#ffffff" stroke-width="4.2" stroke-linecap="round"/>
      <path d="M35 20 L42 7 C44 3 49 5 48 10" fill="none" stroke="#dc2626" stroke-width="4.2" stroke-dasharray="3.5 3.5" stroke-linecap="round"/>
      <!-- Ceramic handle -->
      <path d="M38 26 C46 26 46 42 38 42" fill="none" stroke="${mugCol}" stroke-width="4.2" stroke-linecap="round"/>
      <!-- Ceramic mug body -->
      <path d="M10 20 L40 20 L38 45 C37 49 33 52 25 52 C17 52 13 49 12 45 Z" fill="${mugCol}" stroke="#4a2511" stroke-width="1.6"/>
      <!-- Hot cocoa rim & fluffy marshmallows -->
      <ellipse cx="25" cy="20" rx="15" ry="4.6" fill="#5c2d16" stroke="#4a2511" stroke-width="1.2"/>
      <rect x="14" y="13.5" width="9" height="7" rx="3" fill="#fff8ee" stroke="#d4a373" stroke-width="1"/>
      <rect x="23" y="12.5" width="9.5" height="7.5" rx="3" fill="#ffffff" stroke="#d4a373" stroke-width="1"/>
      <rect x="29" y="15" width="7.5" height="6" rx="2.6" fill="#ffe4e6" stroke="#d4a373" stroke-width="0.9"/>
      <!-- Cozy knitted red-cream scarf band wrapped around mug -->
      <rect x="11" y="30" width="28" height="9" rx="3" fill="#c81e2b" stroke="#7f1d1d" stroke-width="1.1"/>
      <line x1="12" y1="34.5" x2="38" y2="34.5" stroke="#fff8ee" stroke-width="2.4" stroke-dasharray="4 3"/>
      <rect x="31" y="37" width="6" height="11" rx="2" fill="#c81e2b" stroke="#7f1d1d" stroke-width="1"/>
    </svg>`;

  // 1. Decorate .m3h-win: warm cocoa cafe scene with oversized scarf-wrapped hot cocoa mug, marshmallows, candy cane & steam
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn20-win-layer');

    // Top cozy knitted cream-and-cocoa scalloped garland
    layer.appendChild(el('div', 'nn20-top-trim', `
      <svg viewBox="0 0 640 44" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 0 L640 0 L640 16 Q560 34 480 16 Q400 34 320 16 Q240 34 160 16 Q80 34 0 16 Z" fill="#6b3e26" opacity="0.88"/>
        <path d="M0 14 Q80 32 160 14 Q240 32 320 14 Q400 32 480 14 Q560 32 640 14" fill="none" stroke="#fff8ee" stroke-width="3" stroke-dasharray="7 6" stroke-linecap="round"/>
        <circle cx="80" cy="23" r="4.5" fill="#fff8ee" stroke="#c27838" stroke-width="1.2"/>
        <circle cx="240" cy="23" r="4.5" fill="#c81e2b" stroke="#fff8ee" stroke-width="1.2"/>
        <circle cx="400" cy="23" r="4.5" fill="#fff8ee" stroke="#c27838" stroke-width="1.2"/>
        <circle cx="560" cy="23" r="4.5" fill="#c81e2b" stroke="#fff8ee" stroke-width="1.2"/>
      </svg>
    `));

    layer.appendChild(el('div', 'nn20-table'));

    // Hero oversized steaming hot cocoa mug with marshmallows, candy cane & cozy wrapped knitted scarf
    layer.appendChild(el('div', 'nn20-hero-mug', `
      <svg viewBox="0 0 184 186" width="100%" height="100%" xmlns="${NS}">
        <defs>
          <linearGradient id="nn20-mug" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#8b5329"/>
            <stop offset="32%" stop-color="#c27838"/>
            <stop offset="68%" stop-color="#9a5b2c"/>
            <stop offset="100%" stop-color="#5c3216"/>
          </linearGradient>
          <linearGradient id="nn20-cocoa" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#4a2511"/>
            <stop offset="100%" stop-color="#78350f"/>
          </linearGradient>
        </defs>

        <!-- Striped peppermint candy cane stirrer leaning out of cocoa -->
        <path d="M114 58 L138 18 C146 6 164 12 158 28" fill="none" stroke="#ffffff" stroke-width="11" stroke-linecap="round"/>
        <path d="M114 58 L138 18 C146 6 164 12 158 28" fill="none" stroke="#dc2626" stroke-width="11" stroke-dasharray="8 8" stroke-linecap="round"/>
        <path d="M114 58 L138 18 C146 6 164 12 158 28" fill="none" stroke="#991b1b" stroke-width="1.2" opacity="0.35"/>

        <!-- Cinnamon stick tucked on left side -->
        <rect x="30" y="24" width="11" height="44" rx="5" transform="rotate(-22 35 46)" fill="#92400e" stroke="#451a03" stroke-width="1.4"/>
        <ellipse cx="27" cy="26" rx="4.5" ry="2.2" transform="rotate(-22 27 26)" fill="#d97706"/>

        <!-- Large ceramic handle -->
        <path d="M138 74 C172 74 172 138 136 138" fill="none" stroke="#8b5329" stroke-width="14" stroke-linecap="round"/>
        <path d="M138 74 C168 74 168 134 136 134" fill="none" stroke="#d4965b" stroke-width="4" stroke-linecap="round" opacity="0.65"/>

        <!-- Saucer beneath mug -->
        <ellipse cx="86" cy="170" rx="70" ry="12" fill="#fff8ee" stroke="#b87a48" stroke-width="2"/>
        <ellipse cx="86" cy="168" rx="52" ry="7" fill="#f3e5d0"/>

        <!-- Oversized ceramic cocoa mug body -->
        <path d="M24 58 L146 58 L140 150 C138 164 116 172 85 172 C54 172 32 164 30 150 Z"
              fill="url(#nn20-mug)" stroke="#4a2511" stroke-width="2.2"/>
        <!-- Ceramic gloss highlight -->
        <path d="M38 72 L42 146" stroke="#fff8ee" stroke-width="5" stroke-linecap="round" opacity="0.26"/>

        <!-- Rich hot chocolate surface & swirled whipped cream -->
        <ellipse cx="85" cy="58" rx="61" ry="15" fill="#fff8ee" stroke="#4a2511" stroke-width="2"/>
        <ellipse cx="85" cy="58" rx="55" ry="11.5" fill="url(#nn20-cocoa)"/>
        <!-- Creamy whipped swirl -->
        <path d="M46 56 Q68 34 90 46 Q112 36 124 56 Q104 64 85 60 Q64 64 46 56 Z" fill="#fff8ee" stroke="#e7d3be" stroke-width="1.4"/>

        <!-- Plump toasted marshmallows floating on top -->
        <g transform="translate(46,38) rotate(-10)">
          <rect width="24" height="19" rx="6" fill="#fff8ee" stroke="#c27838" stroke-width="1.5"/>
          <ellipse cx="12" cy="4.5" rx="9" ry="3" fill="#ffffff"/>
        </g>
        <g transform="translate(74,32) rotate(8)">
          <rect width="26" height="20" rx="6.5" fill="#ffffff" stroke="#c27838" stroke-width="1.5"/>
          <ellipse cx="13" cy="4.5" rx="9.5" ry="3.2" fill="#fffbeb"/>
        </g>
        <g transform="translate(102,40) rotate(-6)">
          <rect width="22" height="18" rx="6" fill="#ffe4e6" stroke="#c27838" stroke-width="1.4"/>
          <ellipse cx="11" cy="4" rx="8" ry="2.8" fill="#fff1f2"/>
        </g>
        <!-- Cocoa drizzle dots -->
        <circle cx="66" cy="54" r="2.2" fill="#78350f"/>
        <circle cx="96" cy="53" r="2.5" fill="#78350f"/>
        <circle cx="84" cy="44" r="1.8" fill="#92400e"/>

        <!-- Cozy red-and-cream striped knitted wool scarf wrapped snugly around mug -->
        <path d="M25 96 Q85 110 145 96 L143 130 Q85 144 27 130 Z" fill="#c81e2b" stroke="#7f1d1d" stroke-width="1.8"/>
        <!-- Knitted cream stripes & stitches on scarf -->
        <path d="M26 106 Q85 120 144 106" fill="none" stroke="#fff8ee" stroke-width="5.5" stroke-dasharray="10 6"/>
        <path d="M27 120 Q85 134 143 120" fill="none" stroke="#fde68a" stroke-width="3.5" stroke-dasharray="6 5"/>
        <!-- Tied scarf knot & fringed hanging tails on front-left -->
        <path d="M48 122 L38 164 L56 168 L64 126 Z" fill="#b91c1c" stroke="#7f1d1d" stroke-width="1.5"/>
        <path d="M58 124 L68 166 L84 162 L74 124 Z" fill="#c81e2b" stroke="#7f1d1d" stroke-width="1.5"/>
        <line x1="42" y1="148" x2="58" y2="152" stroke="#fff8ee" stroke-width="4"/>
        <line x1="65" y1="148" x2="81" y2="144" stroke="#fff8ee" stroke-width="4"/>
        <!-- Scarf tassels -->
        <path d="M40 165 L38 175 M46 166 L45 176 M53 167 L53 177 M70 166 L71 176 M76 164 L78 174 M82 162 L85 172"
              stroke="#fff8ee" stroke-width="2.2" stroke-linecap="round"/>
        <rect x="46" y="106" width="28" height="22" rx="9" fill="#dc2626" stroke="#7f1d1d" stroke-width="1.8"/>
        <line x1="51" y1="117" x2="69" y2="117" stroke="#fff8ee" stroke-width="3" stroke-dasharray="4 3"/>
      </svg>
    `));

    // Companion bottom-left plate with gingerbread star cookies & marshmallows
    layer.appendChild(el('div', 'nn20-left-treat', `
      <svg viewBox="0 0 144 114" width="100%" height="100%" xmlns="${NS}">
        <!-- Cozy cream dessert plate -->
        <ellipse cx="70" cy="96" rx="58" ry="12" fill="#fff8ee" stroke="#b87a48" stroke-width="2"/>
        <ellipse cx="70" cy="94" rx="44" ry="7.5" fill="#f3e5d0"/>
        <!-- Iced gingerbread star cookie -->
        <g transform="translate(30,42)">
          <polygon points="28,4 35,20 52,22 39,33 43,50 28,41 13,50 17,33 4,22 21,20"
                   fill="#b45309" stroke="#78350f" stroke-width="2" stroke-linejoin="round"/>
          <polygon points="28,11 33,22 45,23.5 36,31 38.5,43 28,37 17.5,43 20,31 11,23.5 23,22"
                   fill="none" stroke="#fff8ee" stroke-width="2" stroke-linejoin="round"/>
          <circle cx="28" cy="27" r="3.5" fill="#dc2626"/>
        </g>
        <!-- Stack of 2 plump marshmallows & cocoa holly sprig -->
        <g transform="translate(76,58) rotate(8)">
          <rect width="26" height="20" rx="6" fill="#fff8ee" stroke="#c27838" stroke-width="1.5"/>
          <ellipse cx="13" cy="4.5" rx="9" ry="3" fill="#ffffff"/>
        </g>
        <g transform="translate(88,72) rotate(-10)">
          <rect width="24" height="19" rx="6" fill="#ffe4e6" stroke="#c27838" stroke-width="1.4"/>
          <ellipse cx="12" cy="4" rx="8" ry="2.8" fill="#fff1f2"/>
        </g>
        <!-- Holly garnish beside plate -->
        <path d="M18 92 Q4 80 12 70 Q24 76 26 90 Z" fill="#166534"/>
        <circle cx="22" cy="90" r="3.8" fill="#dc2626"/>
        <circle cx="29" cy="93" r="3.4" fill="#ef4444"/>
      </svg>
    `));

    // Curling aromatic steam wisps rising from the hot cocoa mug
    [
      { right: '14%', w: 36, h: 86, d: '4.4s', dl: '-0.6s', dx: '12px' },
      { right: '21%', w: 28, h: 72, d: '5.1s', dl: '-2.1s', dx: '-10px' },
      { right: '7%',  w: 24, h: 64, d: '4.8s', dl: '-3.0s', dx: '8px', mob: true }
    ].forEach((st) => {
      const s = el('div', 'nn20-steam' + (st.mob ? ' nn20-mob-hide' : ''), steamCurlSvg());
      s.style.right = st.right;
      s.style.width = st.w + 'px';
      s.style.height = st.h + 'px';
      s.style.setProperty('--d', st.d);
      s.style.setProperty('--dl', st.dl);
      s.style.setProperty('--dx', st.dx);
      layer.appendChild(s);
    });

    // Subtle floating mini marshmallows in upper corners
    [
      { left: '14%', top: '18%', w: 24, h: 20, rot: -14, d: '4.6s', dl: '-0.5s' },
      { left: '78%', top: '16%', w: 22, h: 18, rot: 16,  d: '5.2s', dl: '-1.8s' },
      { left: '30%', top: '12%', w: 18, h: 15, rot: -8,  d: '4.9s', dl: '-2.7s', mob: true }
    ].forEach((m) => {
      const nd = el('div', 'nn20-mallow' + (m.mob ? ' nn20-mob-hide' : ''), mallowSvg(m.rot));
      nd.style.left = m.left;
      nd.style.top = m.top;
      nd.style.width = m.w + 'px';
      nd.style.height = m.h + 'px';
      nd.style.setProperty('--d', m.d);
      nd.style.setProperty('--dl', m.dl);
      layer.appendChild(nd);
    });

    win.appendChild(layer);
  }

  // 2. #shop warm cocoa ambiance with gentle curling steam & marshmallows
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn20-shop-layer');
    shopLayer.appendChild(el('div', 'nn20-shop-steam', `
      <svg viewBox="0 0 1200 150" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <path d="M120 130 C90 95 150 65 110 26" fill="none" stroke="#fff8ee" stroke-width="5" stroke-linecap="round" opacity="0.72"/>
        <path d="M1080 130 C1110 95 1050 65 1090 26" fill="none" stroke="#fff8ee" stroke-width="5" stroke-linecap="round" opacity="0.72"/>
        <path d="M580 120 C555 88 610 60 578 24" fill="none" stroke="#fff8ee" stroke-width="4" stroke-linecap="round" opacity="0.56"/>
        <rect x="200" y="76" width="20" height="16" rx="5" fill="#fff8ee" stroke="#d4a373" stroke-width="1.2" transform="rotate(-12 210 84)"/>
        <rect x="960" y="72" width="20" height="16" rx="5" fill="#fff8ee" stroke="#d4a373" stroke-width="1.2" transform="rotate(14 970 80)"/>
      </svg>
    `));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Cute mini hot cocoa mug beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn20-title-mug', miniMugSvg('#a46333')));
  }

  // 4. Product cards: steaming mini hot cocoa mug with marshmallows & candy cane at top-right corner
  const mugCols = ['#a46333', '#b91c1c', '#8b5329', '#166534'];
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn20Done) return;
      card.dataset.nn20Done = '1';
      const mug = el('div', 'nn20-card-mug', miniMugSvg(mugCols[idx % mugCols.length]));
      mug.style.setProperty('--d', (3.6 + (idx % 3) * 0.45).toFixed(2) + 's');
      mug.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(mug);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
