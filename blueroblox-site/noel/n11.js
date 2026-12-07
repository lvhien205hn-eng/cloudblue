(function () {
  if (document.documentElement.classList.contains('nn11')) return;
  document.documentElement.classList.add('nn11');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Striped Christmas market scalloped awning + draped round glowing bulb wire
  const awningSvg = (w, h, stripes) => {
    const sw = w / stripes;
    let paths = '';
    for (let i = 0; i < stripes; i++) {
      const x = i * sw;
      const col = i % 2 === 0 ? '#c81e2b' : '#fff8eb';
      const shade = i % 2 === 0 ? '#991b1b' : '#f3e5d0';
      paths += `<path d="M${x},0 L${x + sw},0 L${x + sw},${h * 0.56} A${sw / 2},${h * 0.24} 0 0 1 ${x},${h * 0.56} Z" fill="${col}" stroke="#7f1d1d" stroke-width="0.8"/>`;
      paths += `<rect x="${x}" y="${h * 0.44}" width="${sw}" height="${h * 0.12}" fill="${shade}" opacity="0.38"/>`;
    }
    // Draped string of warm round market lights below scallops
    const bulbs = [];
    const bulbCols = ['#fef08a', '#fb923c', '#fde047', '#fffbeb'];
    for (let i = 0; i < stripes; i++) {
      const cx = (i + 0.5) * sw;
      const sag = Math.sin((i / (stripes - 1)) * Math.PI * 3);
      const cy = h * 0.72 + Math.abs(sag) * (h * 0.16);
      const bc = bulbCols[i % bulbCols.length];
      bulbs.push(`<g class="nn11-bulb" style="--d:${(1.9 + (i % 4) * 0.35).toFixed(2)}s;--dl:${(-i * 0.35).toFixed(2)}s">
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(h * 0.14).toFixed(1)}" fill="${bc}" opacity="0.32"/>
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(h * 0.075).toFixed(1)}" fill="${bc}" stroke="#b45309" stroke-width="0.9"/>
      </g>`);
    }
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
      <rect x="0" y="0" width="${w}" height="${h * 0.1}" fill="#78350f"/>
      ${paths}
      <path d="M0,${h * 0.62} Q${w * 0.17},${h * 0.95} ${w * 0.33},${h * 0.64} Q${w * 0.5},${h * 0.96} ${w * 0.67},${h * 0.64} Q${w * 0.83},${h * 0.95} ${w},${h * 0.62}"
            fill="none" stroke="#451a03" stroke-width="1.8"/>
      ${bulbs.join('')}
    </svg>`;
  };

  // Warm curling steam SVG
  const steamSvg = () => `
    <svg viewBox="0 0 28 68" width="100%" height="100%" xmlns="${NS}">
      <path d="M14 64 C6 50 22 38 12 24 C6 15 18 8 15 2"
            fill="none" stroke="#fffbeb" stroke-width="3.6" stroke-linecap="round" opacity="0.82"/>
      <path d="M18 58 C24 46 10 36 18 22"
            fill="none" stroke="#fef3c7" stroke-width="2" stroke-linecap="round" opacity="0.65"/>
    </svg>`;

  // Mini glowing market lantern charm for product cards & cat title
  const lanternCharmSvg = () => `
    <svg viewBox="0 0 48 52" width="100%" height="100%" xmlns="${NS}">
      <!-- Striped mini canopy cap -->
      <path d="M8 14 L24 4 L40 14 Z" fill="#c81e2b" stroke="#78350f" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M17 14 L24 4 L31 14 Z" fill="#fff8eb"/>
      <circle cx="24" cy="4" r="2.6" fill="#f59e0b" stroke="#78350f" stroke-width="1"/>
      <!-- Glowing warm market lantern body -->
      <rect x="13" y="14" width="22" height="24" rx="6" fill="#fef08a" stroke="#92400e" stroke-width="1.8"/>
      <ellipse cx="24" cy="26" rx="7" ry="8.5" fill="#fffbeb"/>
      <circle cx="24" cy="25" r="4" fill="#fb923c" opacity="0.85"/>
      <line x1="13" y1="26" x2="35" y2="26" stroke="#92400e" stroke-width="1.2"/>
      <line x1="24" y1="14" x2="24" y2="38" stroke="#92400e" stroke-width="1.2"/>
      <!-- Pine & holly berry base -->
      <rect x="16" y="38" width="16" height="5" rx="2.5" fill="#78350f"/>
      <path d="M12 16 Q7 12 4 17 Q9 20 13 17 Z" fill="#166534"/>
      <circle cx="12" cy="16" r="2.2" fill="#dc2626"/>
    </svg>`;

  // 1. Decorate .m3h-win: striped market tent awning + bottom rustic wooden market stalls + signs + steam
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn11-win-layer');
    layer.appendChild(el('div', 'nn11-awning', awningSvg(640, 78, 16)));

    // Left & right Christmas market booths with wooden signs, pine trees & glowing stalls
    layer.appendChild(el('div', 'nn11-stalls', `
      <svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <!-- Snowy cobblestone market ground -->
        <path d="M0 112 L0 88 Q160 76 320 88 Q480 98 640 84 L640 112 Z" fill="#fff8eb"/>
        <path d="M0 112 L0 98 Q200 90 400 100 Q540 105 640 94 L640 112 Z" fill="#e2e8f0" opacity="0.6"/>

        <!-- Left Wooden Market Stall (Cocoa & Gifts) -->
        <g transform="translate(14,18)">
          <rect x="10" y="32" width="112" height="56" rx="3" fill="#78350f" stroke="#451a03" stroke-width="1.8"/>
          <!-- Glowing warm window opening -->
          <rect x="18" y="38" width="96" height="28" rx="3" fill="#fef3c7" stroke="#451a03" stroke-width="1.4"/>
          <rect x="20" y="40" width="92" height="24" fill="#fde68a" opacity="0.72"/>
          <!-- Tiny cocoa mugs & gift boxes on counter -->
          <rect x="28" y="54" width="12" height="10" rx="2" fill="#dc2626"/>
          <path d="M40 56 C44 56 44 62 40 62" fill="none" stroke="#dc2626" stroke-width="1.6"/>
          <rect x="50" y="52" width="14" height="12" rx="1.5" fill="#166534"/>
          <line x1="57" y1="52" x2="57" y2="64" stroke="#facc15" stroke-width="2"/>
          <rect x="74" y="55" width="11" height="9" rx="2" fill="#b45309"/>
          <!-- Striped mini roof -->
          <path d="M0 34 L12 12 L120 12 L132 34 Z" fill="#c81e2b" stroke="#451a03" stroke-width="1.6"/>
          <polygon points="22,12 40,12 36,34 16,34" fill="#fff8eb"/>
          <polygon points="58,12 76,12 76,34 56,34" fill="#fff8eb"/>
          <polygon points="94,12 112,12 116,34 96,34" fill="#fff8eb"/>
          <!-- Snowy roof cap -->
          <path d="M8 12 Q36 5 66 11 Q96 5 124 12" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          <!-- Wooden counter planks -->
          <rect x="8" y="66" width="116" height="6" rx="2" fill="#b45309" stroke="#451a03" stroke-width="1.2"/>
          <!-- Hanging wooden market plaque -->
          <g class="nn11-sign-sway">
            <rect x="128" y="24" width="44" height="20" rx="4" fill="#92400e" stroke="#451a03" stroke-width="1.5"/>
            <line x1="122" y1="28" x2="128" y2="28" stroke="#451a03" stroke-width="2"/>
            <circle cx="136" cy="34" r="3" fill="#fde047"/>
            <line x1="143" y1="31" x2="165" y2="31" stroke="#fef3c7" stroke-width="2" stroke-linecap="round"/>
            <line x1="143" y1="37" x2="160" y2="37" stroke="#fde68a" stroke-width="1.6" stroke-linecap="round"/>
          </g>
        </g>

        <!-- Right Wooden Market Stall (Toys & Wreaths) -->
        <g transform="translate(494,20)">
          <rect x="10" y="30" width="112" height="56" rx="3" fill="#78350f" stroke="#451a03" stroke-width="1.8"/>
          <rect x="18" y="36" width="96" height="28" rx="3" fill="#fef3c7" stroke="#451a03" stroke-width="1.4"/>
          <!-- Wreath & mini tree in stall -->
          <circle cx="44" cy="49" r="9" fill="none" stroke="#166534" stroke-width="4"/>
          <circle cx="44" cy="41" r="2.2" fill="#dc2626"/>
          <polygon points="84,40 73,62 95,62" fill="#15803d"/>
          <circle cx="84" cy="40" r="2.4" fill="#facc15"/>
          <!-- Striped mini roof -->
          <path d="M0 32 L12 10 L120 10 L132 32 Z" fill="#166534" stroke="#451a03" stroke-width="1.6"/>
          <polygon points="22,10 40,10 36,32 16,32" fill="#fff8eb"/>
          <polygon points="58,10 76,10 76,32 56,32" fill="#c81e2b"/>
          <polygon points="94,10 112,10 116,32 96,32" fill="#fff8eb"/>
          <path d="M8 10 Q36 3 66 9 Q96 3 124 10" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          <rect x="8" y="64" width="116" height="6" rx="2" fill="#b45309" stroke="#451a03" stroke-width="1.2"/>
        </g>

        <!-- Center rustic wooden Christmas signpost (low, below logo) -->
        <g transform="translate(292,52)">
          <rect x="25" y="14" width="6" height="44" rx="2" fill="#78350f" stroke="#451a03" stroke-width="1.2"/>
          <polygon points="4,18 48,18 56,26 48,34 4,34" fill="#b45309" stroke="#451a03" stroke-width="1.4"/>
          <circle cx="15" cy="26" r="3" fill="#fde047"/>
          <line x1="22" y1="26" x2="44" y2="26" stroke="#fffbeb" stroke-width="2.2" stroke-linecap="round"/>
          <!-- Pine tufts around post base -->
          <polygon points="10,56 18,36 26,56" fill="#166534"/>
          <polygon points="31,56 40,34 49,56" fill="#15803d"/>
          <circle cx="18" cy="44" r="2" fill="#dc2626"/>
          <circle cx="40" cy="43" r="2" fill="#facc15"/>
        </g>
      </svg>
    `));

    // Rising warm steam curls from the market stalls
    [
      { left: '11%', d: '4.1s', dl: '-0.8s', dx: '10px' },
      { left: '16%', d: '4.8s', dl: '-2.3s', dx: '-8px', mob: true },
      { right: '13%', d: '4.4s', dl: '-1.4s', dx: '-10px' },
      { right: '18%', d: '5.0s', dl: '-3.1s', dx: '9px', mob: true }
    ].forEach((st) => {
      const s = el('div', 'nn11-steam' + (st.mob ? ' nn11-mob-hide' : ''), steamSvg());
      if (st.left) s.style.left = st.left;
      if (st.right) s.style.right = st.right;
      s.style.setProperty('--d', st.d);
      s.style.setProperty('--dl', st.dl);
      s.style.setProperty('--dx', st.dx);
      layer.appendChild(s);
    });

    // Gentle snow specks over the Christmas market
    for (let i = 0; i < 12; i++) {
      const sn = el('span', 'nn11-snow' + (i >= 6 ? ' nn11-mob-hide' : ''));
      const sz = 4 + (i % 3) * 2;
      sn.style.left = (6 + ((i * 23) % 88)) + '%';
      sn.style.width = sz + 'px';
      sn.style.height = sz + 'px';
      sn.style.setProperty('--d', (6.2 + (i % 4) * 1.1).toFixed(2) + 's');
      sn.style.setProperty('--dl', (-((i * 0.9) % 6.5)).toFixed(2) + 's');
      sn.style.setProperty('--dx', ((i % 2 ? 1 : -1) * (12 + (i % 3) * 6)) + 'px');
      layer.appendChild(sn);
    }

    win.appendChild(layer);
  }

  // 2. Draped glowing market string lights inside hero .dk-deco (never alters hero grid)
  const heroDeco = document.querySelector('section.hero.m3h .dk-deco');
  if (heroDeco) {
    const bulbWire = [];
    const cols = ['#fde047', '#fb923c', '#ef4444', '#fffbeb', '#22c55e'];
    for (let i = 0; i < 15; i++) {
      const x = 40 + i * 74;
      const y = 10 + Math.abs(Math.sin((i / 14) * Math.PI * 3)) * 14;
      const c = cols[i % cols.length];
      bulbWire.push(`<g class="nn11-bulb" style="--d:${(2.0 + (i % 3) * 0.4).toFixed(2)}s;--dl:${(-i * 0.28).toFixed(2)}s">
        <circle cx="${x}" cy="${y.toFixed(1)}" r="8" fill="${c}" opacity="0.28"/>
        <circle cx="${x}" cy="${y.toFixed(1)}" r="4.4" fill="${c}" stroke="#78350f" stroke-width="1"/>
      </g>`);
    }
    heroDeco.appendChild(el('div', 'nn11-hero-garland', `
      <svg viewBox="0 0 1120 36" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
        <path d="M0 6 Q186 28 373 8 Q560 30 746 8 Q933 28 1120 6" fill="none" stroke="#78350f" stroke-width="1.8" opacity="0.72"/>
        ${bulbWire.join('')}
      </svg>
    `));
  }

  // 3. #shop Christmas market awning header + warm ambiance
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn11-shop-layer');
    shopLayer.appendChild(el('div', 'nn11-shop-awning', awningSvg(1200, 32, 28)));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Mini market lantern beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn11-title-badge', lanternCharmSvg()));
  }

  // 5. Decorate product cards idempotently (safe on re-render)
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn11Done) return;
      card.dataset.nn11Done = '1';
      const charm = el('div', 'nn11-card-charm', lanternCharmSvg());
      charm.style.setProperty('--d', (3.3 + (idx % 3) * 0.45).toFixed(2) + 's');
      charm.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(charm);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
