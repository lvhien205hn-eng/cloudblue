(() => {
  if (document.documentElement.classList.contains('nx15')) return;
  document.documentElement.classList.add('nx15');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Hand-drawn smiling starfish wearing a Santa hat SVG
  const santaStarfishSvg = () => `
    <svg viewBox="0 0 60 60" width="100%" height="100%" xmlns="${SVG_NS}">
      <!-- 5-armed rounded coral starfish -->
      <path d="M30 16 L35.5 27 L48 28.5 L38.5 36.8 L41.5 49 L30 42.8 L18.5 49 L21.5 36.8 L12 28.5 L24.5 27 Z"
            fill="#fb923c" stroke="#c2410c" stroke-width="1.8" stroke-linejoin="round"/>
      <!-- Cute star texture dots & face -->
      <circle cx="30" cy="24" r="1.4" fill="#fed7aa"/>
      <circle cx="20" cy="31" r="1.3" fill="#fed7aa"/>
      <circle cx="40" cy="31" r="1.3" fill="#fed7aa"/>
      <circle cx="26.5" cy="33" r="1.9" fill="#1e293b"/>
      <circle cx="33.5" cy="33" r="1.9" fill="#1e293b"/>
      <circle cx="27.1" cy="32.4" r="0.6" fill="#fff"/>
      <circle cx="34.1" cy="32.4" r="0.6" fill="#fff"/>
      <path d="M27.2 37 Q30 39.6 32.8 37" fill="none" stroke="#7c2d12" stroke-width="1.6" stroke-linecap="round"/>
      <!-- Red Santa hat tilted on top arm -->
      <path d="M21 19 C24 9 34 6 42 12 C37 14 35 17 37 20 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.2" stroke-linejoin="round"/>
      <rect x="20" y="17.5" width="18" height="4.8" rx="2.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="1" transform="rotate(6 29 20)"/>
      <circle cx="42.5" cy="12.5" r="3.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>
    </svg>
  `;

  // Hand-drawn cute tropical fish wearing a Santa hat SVG
  const santaFishSvg = (bodyCol, finCol, stripeCol) => `
    <svg viewBox="0 0 82 54" width="100%" height="100%" xmlns="${SVG_NS}">
      <!-- Tail fin -->
      <path d="M22 30 L5 19 C8 27 8 34 5 42 Z" fill="${finCol}" stroke="#0f4c81" stroke-width="1.3" stroke-linejoin="round"/>
      <!-- Dorsal & ventral fins -->
      <path d="M35 19 C41 12 49 12 53 19 Z" fill="${finCol}" opacity="0.9"/>
      <path d="M38 41 C42 47 48 47 51 41 Z" fill="${finCol}" opacity="0.9"/>
      <!-- Plump fish body -->
      <ellipse cx="45" cy="30" rx="24" ry="13.5" fill="${bodyCol}" stroke="#0f4c81" stroke-width="1.5"/>
      <!-- Playful reef stripes -->
      <path d="M37 18 C34 26 34 34 37 42" fill="none" stroke="${stripeCol}" stroke-width="4.5" stroke-linecap="round" opacity="0.9"/>
      <path d="M49 17.5 C46 25 46 35 49 42.5" fill="none" stroke="${stripeCol}" stroke-width="3.6" stroke-linecap="round" opacity="0.85"/>
      <!-- Cute eye & smile -->
      <circle cx="58" cy="27" r="3.4" fill="#ffffff" stroke="#0f4c81" stroke-width="1"/>
      <circle cx="59" cy="27" r="1.8" fill="#0f172a"/>
      <circle cx="59.6" cy="26.2" r="0.6" fill="#ffffff"/>
      <path d="M62 33 Q65 34.5 67 32.5" fill="none" stroke="#0f4c81" stroke-width="1.4" stroke-linecap="round"/>
      <!-- Tiny festive Santa hat perched on fish head -->
      <path d="M44 18 C47 8 56 6 63 11 C59 13 58 16 59 18 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.2" stroke-linejoin="round"/>
      <rect x="43" y="16" width="17" height="4.4" rx="2.2" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.9" transform="rotate(4 51 18)"/>
      <circle cx="64" cy="11.2" r="3" fill="#ffffff" stroke="#e2e8f0" stroke-width="0.9"/>
      <!-- Little swim bubble trail -->
      <circle cx="75" cy="22" r="2.2" fill="#e0f2fe" stroke="#ffffff" stroke-width="0.9"/>
    </svg>
  `;

  // 1. Hero window (.m3h-win): underwater seabed with coral Christmas trees, Santa-hat starfish, swaying kelp & bubbles
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx15-win-layer');
    layer.appendChild(el('div', 'nx15-rays'));

    // Ocean floor reef scene at bottom of .m3h-win (frames untouched .m3h-logo cleanly)
    layer.appendChild(el('div', 'nx15-seabed', `
      <svg viewBox="0 0 540 132" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx15-sand" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#fde68a"/>
            <stop offset="100%" stop-color="#d9a05b"/>
          </linearGradient>
        </defs>

        <!-- Swaying seaweed / kelp fronds on left & right -->
        <g class="nx15-kelp" style="--d:4.2s;--dl:-0.4s">
          <path d="M18 122 C10 98 26 78 16 52 C12 40 20 26 16 14" fill="none" stroke="#15803d" stroke-width="7" stroke-linecap="round"/>
          <path d="M18 122 C10 98 26 78 16 52 C12 40 20 26 16 14" fill="none" stroke="#4ade80" stroke-width="2.2" stroke-linecap="round"/>
        </g>
        <g class="nx15-kelp" style="--d:5.1s;--dl:-1.9s">
          <path d="M116 122 C124 102 108 86 118 66 C122 56 116 44 120 34" fill="none" stroke="#0f766e" stroke-width="6" stroke-linecap="round"/>
          <path d="M116 122 C124 102 108 86 118 66" fill="none" stroke="#2dd4bf" stroke-width="2" stroke-linecap="round"/>
        </g>
        <g class="nx15-kelp" style="--d:4.6s;--dl:-1.1s">
          <path d="M424 122 C416 100 432 82 422 60 C418 50 426 38 422 28" fill="none" stroke="#0f766e" stroke-width="6" stroke-linecap="round"/>
          <path d="M424 122 C416 100 432 82 422 60" fill="none" stroke="#2dd4bf" stroke-width="2" stroke-linecap="round"/>
        </g>
        <g class="nx15-kelp" style="--d:3.9s;--dl:-2.5s">
          <path d="M522 122 C530 96 514 76 524 50 C528 38 520 24 524 12" fill="none" stroke="#15803d" stroke-width="7" stroke-linecap="round"/>
          <path d="M522 122 C530 96 514 76 524 50 C528 38 520 24 524 12" fill="none" stroke="#4ade80" stroke-width="2.2" stroke-linecap="round"/>
        </g>

        <!-- Left Reef Coral decorated like a Christmas Tree with baubles -->
        <g transform="translate(26,18)">
          <!-- Branching coral tree silhouette -->
          <path d="M44 102 L44 26 M44 82 L16 68 M44 82 L72 68 M44 64 L20 50 M44 64 L68 50 M44 46 L27 35 M44 46 L61 35
                   M28 74 L22 62 M60 74 L66 62 M31 56 L26 44 M57 56 L62 44"
                fill="none" stroke="#0d9488" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M44 102 L44 26 M44 82 L16 68 M44 82 L72 68 M44 64 L20 50 M44 64 L68 50 M44 46 L27 35 M44 46 L61 35"
                fill="none" stroke="#2dd4bf" stroke-width="3.2" stroke-linecap="round"/>
          <!-- Pearl garland draped across coral branches -->
          <path d="M27 38 Q44 46 61 38 M21 54 Q44 64 67 54 M17 72 Q44 84 71 72"
                fill="none" stroke="#fef08a" stroke-width="2" stroke-dasharray="3 4" stroke-linecap="round"/>
          <!-- Glowing coral tree baubles -->
          <circle class="nx15-bauble-glow" style="--dl:-0.2s" cx="28" cy="40" r="4.5" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.1s" cx="60" cy="42" r="4.5" fill="#facc15" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-0.6s" cx="22" cy="56" r="4.8" fill="#f472b6" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.8s" cx="44" cy="59" r="5" fill="#38bdf8" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-0.9s" cx="66" cy="57" r="4.8" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.4s" cx="19" cy="74" r="5" fill="#facc15" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-2.1s" cx="69" cy="74" r="5" fill="#fb923c" stroke="#fff" stroke-width="1.2"/>
          <!-- Golden sea-star topper -->
          <polygon points="44,8 47,16 55.5,16.8 49,22.2 51,30.5 44,26 37,30.5 39,22.2 32.5,16.8 41,16"
                   fill="#fde047" stroke="#ca8a04" stroke-width="1.3" stroke-linejoin="round"/>
        </g>

        <!-- Right Reef Coral Christmas Tree with colorful baubles -->
        <g transform="translate(426,22)">
          <path d="M44 98 L44 26 M44 79 L18 66 M44 79 L70 66 M44 62 L22 49 M44 62 L66 49 M44 44 L29 34 M44 44 L59 34"
                fill="none" stroke="#0e7490" stroke-width="8.5" stroke-linecap="round"/>
          <path d="M44 98 L44 26 M44 79 L18 66 M44 79 L70 66 M44 62 L22 49 M44 62 L66 49 M44 44 L29 34 M44 44 L59 34"
                fill="none" stroke="#34d399" stroke-width="3" stroke-linecap="round"/>
          <path d="M29 37 Q44 45 59 37 M23 53 Q44 63 65 53 M19 70 Q44 82 69 70"
                fill="none" stroke="#fef08a" stroke-width="2" stroke-dasharray="3 4" stroke-linecap="round"/>
          <circle class="nx15-bauble-glow" style="--dl:-0.5s" cx="30" cy="39" r="4.4" fill="#f472b6" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.3s" cx="58" cy="40" r="4.4" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-0.8s" cx="24" cy="55" r="4.6" fill="#facc15" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.9s" cx="44" cy="58" r="4.8" fill="#ef4444" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-0.3s" cx="64" cy="56" r="4.6" fill="#38bdf8" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-1.6s" cx="22" cy="72" r="4.8" fill="#fb923c" stroke="#fff" stroke-width="1.2"/>
          <circle class="nx15-bauble-glow" style="--dl:-2.3s" cx="66" cy="72" r="4.8" fill="#facc15" stroke="#fff" stroke-width="1.2"/>
          <polygon points="44,8 47,16 55.5,16.8 49,22.2 51,30.5 44,26 37,30.5 39,22.2 32.5,16.8 41,16"
                   fill="#fde047" stroke="#ca8a04" stroke-width="1.3" stroke-linejoin="round"/>
        </g>

        <!-- Sandy seabed wave -->
        <path d="M0 132 L0 106 Q135 92 270 108 Q405 122 540 104 L540 132 Z" fill="url(#nx15-sand)"/>
        <path d="M0 132 L0 116 Q160 104 320 118 Q440 126 540 114 L540 132 Z" fill="#f59e0b" opacity="0.22"/>
        <!-- Small shells & pebbles -->
        <ellipse cx="182" cy="118" rx="9" ry="5" fill="#fed7aa" stroke="#c2410c" stroke-width="1"/>
        <ellipse cx="364" cy="120" rx="8" ry="4.5" fill="#fbcfe8" stroke="#be185d" stroke-width="1"/>

        <!-- Center-bottom Starfish wearing a Santa Hat (outer group keeps SVG translate intact) -->
        <g transform="translate(240,68)">
          <g class="nx15-starfish">
            <path d="M30 16 L35.5 27 L48 28.5 L38.5 36.8 L41.5 49 L30 42.8 L18.5 49 L21.5 36.8 L12 28.5 L24.5 27 Z"
                  fill="#fb923c" stroke="#c2410c" stroke-width="1.8" stroke-linejoin="round"/>
            <circle cx="26.5" cy="33" r="1.9" fill="#1e293b"/>
            <circle cx="33.5" cy="33" r="1.9" fill="#1e293b"/>
            <circle cx="27.1" cy="32.4" r="0.6" fill="#fff"/>
            <circle cx="34.1" cy="32.4" r="0.6" fill="#fff"/>
            <path d="M27.2 37 Q30 39.8 32.8 37" fill="none" stroke="#7c2d12" stroke-width="1.6" stroke-linecap="round"/>
            <path d="M21 19 C24 9 34 6 42 12 C37 14 35 17 37 20 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.2" stroke-linejoin="round"/>
            <rect x="20" y="17.5" width="18" height="4.8" rx="2.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="1" transform="rotate(6 29 20)"/>
            <circle cx="42.5" cy="12.5" r="3.4" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>
          </g>
        </g>
      </svg>
    `));

    // 14 glossy rising water bubbles inside .m3h-win
    const bubbles = [
      [8, 10, 6.2, -0.5, 10], [16, 7, 5.4, -2.3, -8], [24, 12, 7.0, -4.1, 12],
      [34, 8, 5.8, -1.2, -10], [45, 9, 6.6, -3.5, 8], [56, 11, 6.1, -0.9, -12],
      [67, 8, 5.5, -2.8, 9], [77, 13, 7.2, -4.7, -9], [86, 9, 6.0, -1.7, 11],
      [92, 7, 5.2, -3.1, -8], [12, 6, 4.9, -2.0, 7], [38, 11, 6.8, -5.0, -11],
      [62, 6, 5.3, -1.5, 8], [82, 8, 6.4, -3.9, -10]
    ];
    bubbles.forEach(([x, sz, dur, dl, dx], i) => {
      const b = el('span', 'nx15-bubble' + (i >= 8 ? ' nx15-mob-hide' : ''));
      b.style.left = x + '%';
      b.style.width = sz + 'px';
      b.style.height = sz + 'px';
      b.style.setProperty('--d', dur + 's');
      b.style.setProperty('--dl', dl + 's');
      b.style.setProperty('--dx', dx + 'px');
      layer.appendChild(b);
    });

    win.appendChild(layer);
  }

  // 2. Cute Santa-hat starfish beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nx15-title-star', santaStarfishSvg()));
  }

  // 3. Swimming Santa-hat fish gliding horizontally across #shop
  const shop = document.getElementById('shop');
  if (shop) {
    const ocean = el('div', 'nx15-shop-ocean');
    const fishSpecs = [
      { cls: 'nx15-fm1', dir: 'ltr', y: '68px',  w: '76px', h: '50px', d: '12.5s', dl: '-3.2s', bdl: '0s',    cols: ['#fb923c', '#f97316', '#ffffff'] },
      { cls: 'nx15-fm2', dir: 'rtl', y: '112px', w: '68px', h: '45px', d: '14.2s', dl: '-6.8s', bdl: '-0.7s', cols: ['#38bdf8', '#0284c7', '#fef08a'] },
      { cls: '',         dir: 'ltr', y: '44%',   w: '64px', h: '42px', d: '15.0s', dl: '-9.4s', bdl: '-1.2s', cols: ['#f472b6', '#ec4899', '#fffbeb'], mobHide: true },
      { cls: '',         dir: 'rtl', y: '68%',   w: '70px', h: '46px', d: '13.6s', dl: '-4.9s', bdl: '-0.4s', cols: ['#facc15', '#eab308', '#ffffff'] },
      { cls: '',         dir: 'ltr', y: '86%',   w: '62px', h: '40px', d: '16.0s', dl: '-1.5s', bdl: '-1.6s', cols: ['#2dd4bf', '#0d9488', '#fef9c3'], mobHide: true }
    ];
    fishSpecs.forEach((f) => {
      const node = el(
        'div',
        `nx15-fish nx15-fish-${f.dir} ${f.cls}` + (f.mobHide ? ' nx15-mob-hide' : ''),
        santaFishSvg(f.cols[0], f.cols[1], f.cols[2])
      );
      node.style.setProperty('--y', f.y);
      node.style.setProperty('--w', f.w);
      node.style.setProperty('--h', f.h);
      node.style.setProperty('--d', f.d);
      node.style.setProperty('--dl', f.dl);
      node.style.setProperty('--bdl', f.bdl);
      ocean.appendChild(node);
    });
    shop.insertBefore(ocean, shop.firstChild);
  }

  // 4. Rising bubbles hugging each product card + Santa-hat starfish charm at top-right corner
  const cardBubbleSpecs = [
    { side: 'left',  offset: '-6px', by: '14%', sz: 9, d: '4.6s', dl: '-0.4s', dx: '-5px' },
    { side: 'left',  offset: '-2px', by: '48%', sz: 7, d: '5.3s', dl: '-2.2s', dx: '5px',  mobHide: true },
    { side: 'right', offset: '-6px', by: '20%', sz: 10, d: '4.9s', dl: '-1.5s', dx: '6px' },
    { side: 'right', offset: '-2px', by: '54%', sz: 7, d: '5.6s', dl: '-3.1s', dx: '-5px', mobHide: true },
    { side: 'left',  offset: '6px',  by: '72%', sz: 6, d: '4.2s', dl: '-2.8s', dx: '4px',  mobHide: true }
  ];
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const bubWrap = el('div', 'nx15-card-bubbles');
    cardBubbleSpecs.forEach((b, j) => {
      const sp = el('span', 'nx15-cbub' + (b.mobHide ? ' nx15-mob-hide' : ''));
      sp.style[b.side] = b.offset;
      sp.style.width = b.sz + 'px';
      sp.style.height = b.sz + 'px';
      sp.style.setProperty('--by', b.by);
      sp.style.setProperty('--d', b.d);
      sp.style.setProperty('--dl', (-((idx * 0.8 + j * 0.9) % 4.5)).toFixed(2) + 's');
      sp.style.setProperty('--dx', b.dx);
      bubWrap.appendChild(sp);
    });
    card.appendChild(bubWrap);

    const star = el('div', 'nx15-card-star', santaStarfishSvg());
    star.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
    card.appendChild(star);
  });
})();
