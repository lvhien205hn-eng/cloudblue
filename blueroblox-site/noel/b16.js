(() => {
  if (document.documentElement.classList.contains('nx16')) return;
  document.documentElement.classList.add('nx16');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Sparkling metallic 5-pointed gold star SVG for span.hot
  const goldStarSvg = (id) => `
    <svg viewBox="0 0 28 28" width="100%" height="100%" xmlns="${SVG_NS}">
      <defs>
        <linearGradient id="nx16-gs-${id}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#fffdf5"/>
          <stop offset="38%" stop-color="#fde047"/>
          <stop offset="76%" stop-color="#eab308"/>
          <stop offset="100%" stop-color="#b45309"/>
        </linearGradient>
      </defs>
      <polygon points="14,1.5 17.6,9.5 26.4,10.3 19.7,16.1 21.8,24.7 14,20.1 6.2,24.7 8.3,16.1 1.6,10.3 10.4,9.5"
               fill="url(#nx16-gs-${id})" stroke="#92400e" stroke-width="1.2" stroke-linejoin="round"/>
      <polygon points="14,5.5 15.8,10.8 21,11.4 17,14.8 18.2,19.8 14,17.2 9.8,19.8 11,14.8 7,11.4 12.2,10.8"
               fill="#fef9c3" opacity="0.65"/>
    </svg>
  `;

  // 4-point diamond gold sparkle glint SVG
  const sparkleSvg = () => `
    <svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="${SVG_NS}">
      <path d="M10 1 L12 8 L19 10 L12 12 L10 19 L8 12 L1 10 L8 8 Z"
            fill="#fde047" stroke="#d97706" stroke-width="0.9" stroke-linejoin="round"/>
    </svg>
  `;

  // 1. Hero window (.m3h-win): diagonal red satin ribbon with gold piping & grand bow + golden bokeh + falling gold confetti
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx16-win-layer');

    // Top-left luxury red satin diagonal corner ribbon with gold edges & grand sculpted bow
    layer.appendChild(el('div', 'nx16-corner-ribbon', `
      <svg viewBox="0 0 210 210" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx16-satin" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#991b1b"/>
            <stop offset="35%" stop-color="#dc2626"/>
            <stop offset="56%" stop-color="#f87171"/>
            <stop offset="76%" stop-color="#b91c1c"/>
            <stop offset="100%" stop-color="#7f1d1d"/>
          </linearGradient>
          <linearGradient id="nx16-gold" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#fffbeb"/>
            <stop offset="40%" stop-color="#fde047"/>
            <stop offset="75%" stop-color="#d97706"/>
            <stop offset="100%" stop-color="#fef08a"/>
          </linearGradient>
        </defs>
        <!-- Main diagonal satin band across top-left corner -->
        <polygon points="0,122 122,0 166,0 0,166" fill="url(#nx16-satin)"/>
        <!-- Metallic gold piped trim lines -->
        <line x1="0" y1="126" x2="126" y2="0" stroke="url(#nx16-gold)" stroke-width="3.6"/>
        <line x1="0" y1="162" x2="162" y2="0" stroke="url(#nx16-gold)" stroke-width="3.6"/>
        <line x1="0" y1="133" x2="133" y2="0" stroke="#fef08a" stroke-width="0.9" stroke-dasharray="5 4" opacity="0.7"/>
        <line x1="0" y1="155" x2="155" y2="0" stroke="#fef08a" stroke-width="0.9" stroke-dasharray="5 4" opacity="0.7"/>

        <!-- Grand red-and-gold satin bow -->
        <g class="nx16-bow-group">
          <!-- Flowing forked satin tails -->
          <path d="M74 76 C58 104 42 128 34 150 L50 138 L62 154 C68 130 76 104 82 80 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2" stroke-linejoin="round"/>
          <path d="M84 74 C106 86 128 96 150 100 L134 110 L144 126 C118 118 96 102 78 82 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2" stroke-linejoin="round"/>
          <!-- Upper-left sculpted satin loop -->
          <path d="M76 70 C44 50 16 26 28 14 C40 2 68 32 78 66 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2.4" stroke-linejoin="round"/>
          <path d="M72 67 C50 52 34 36 38 28 C44 22 60 40 74 64 Z" fill="#7f1d1d" opacity="0.45"/>
          <!-- Upper-right sculpted satin loop -->
          <path d="M82 68 C94 34 114 10 128 20 C142 30 116 58 84 72 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2.4" stroke-linejoin="round"/>
          <path d="M84 68 C96 44 108 30 116 34 C122 38 106 56 85 70 Z" fill="#7f1d1d" opacity="0.42"/>
          <!-- Lower-left & lower-right secondary loops -->
          <path d="M74 74 C44 76 18 94 26 108 C34 120 62 98 76 78 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2.2" stroke-linejoin="round"/>
          <path d="M84 76 C106 64 134 62 134 78 C134 92 104 88 84 78 Z"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2.2" stroke-linejoin="round"/>
          <!-- Center satin knot with gold jewel rim -->
          <rect x="68" y="62" width="22" height="20" rx="8" transform="rotate(-12 79 72)"
                fill="url(#nx16-satin)" stroke="url(#nx16-gold)" stroke-width="2.8"/>
          <circle cx="79" cy="72" r="4.2" fill="url(#nx16-gold)"/>
        </g>
      </svg>
    `));

    // Complementary slim crimson-gold satin diagonal ribbon across bottom-right corner
    layer.appendChild(el('div', 'nx16-corner-br', `
      <svg viewBox="0 0 146 146" width="100%" height="100%" xmlns="${SVG_NS}">
        <polygon points="44,146 146,44 146,78 78,146" fill="url(#nx16-satin)"/>
        <line x1="47" y1="146" x2="146" y2="47" stroke="url(#nx16-gold)" stroke-width="3"/>
        <line x1="75" y1="146" x2="146" y2="75" stroke="url(#nx16-gold)" stroke-width="3"/>
      </svg>
    `));

    // Soft floating golden bokeh orbs inside .m3h-win
    const winBokeh = [
      [18, 72, 34, 8.6, -0.8, 16, -18],
      [78, 18, 42, 10.2, -3.1, -18, 14],
      [86, 56, 28, 8.0, -5.2, -12, -16],
      [34, 16, 26, 9.4, -2.0, 14, 12],
      [64, 82, 36, 11.0, -4.4, -14, -14],
      [12, 46, 22, 7.6, -1.5, 10, -12]
    ];
    winBokeh.forEach(([x, y, sz, dur, dl, dx, dy], i) => {
      const b = el('span', 'nx16-bokeh' + (i >= 3 ? ' nx16-mob-hide' : ''));
      b.style.left = x + '%';
      b.style.top = y + '%';
      b.style.width = sz + 'px';
      b.style.height = sz + 'px';
      b.style.setProperty('--d', dur + 's');
      b.style.setProperty('--dl', dl + 's');
      b.style.setProperty('--dx', dx + 'px');
      b.style.setProperty('--dy', dy + 'px');
      layer.appendChild(b);
    });

    // Shimmering gold confetti falling gently inside .m3h-win
    for (let i = 0; i < 16; i++) {
      const c = el('span', 'nx16-confetti' + (i >= 8 ? ' nx16-mob-hide' : ''));
      const w = i % 3 === 0 ? 9 : 11;
      const h = i % 3 === 0 ? 9 : 6;
      c.style.left = (6 + ((i * 19) % 88)) + '%';
      c.style.width = w + 'px';
      c.style.height = h + 'px';
      c.style.setProperty('--d', (5.4 + (i % 5) * 1.1).toFixed(2) + 's');
      c.style.setProperty('--dl', (-((i * 0.85) % 6.2)).toFixed(2) + 's');
      c.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (14 + (i % 4) * 6)) + 'px');
      c.style.setProperty('--sd', (1.8 + (i % 4) * 0.45).toFixed(2) + 's');
      c.appendChild(el('i', 'nx16-confetti-foil'));
      layer.appendChild(c);
    }

    win.appendChild(layer);
  }

  // 2. Luxury champagne-gold bokeh & subtle confetti ambient layer in #shop
  const shop = document.getElementById('shop');
  if (shop) {
    const lux = el('div', 'nx16-shop-lux');
    const shopBokeh = [
      [6, 12, 48, 9.8, -1.2, 18, -14],
      [26, 8, 36, 11.2, -4.5, -14, 16],
      [74, 10, 44, 10.4, -2.8, 16, -18],
      [92, 22, 38, 9.0, -5.6, -16, 12],
      [10, 62, 42, 10.8, -3.4, 14, -16],
      [88, 68, 46, 9.6, -0.9, -18, -14]
    ];
    shopBokeh.forEach(([x, y, sz, dur, dl, dx, dy], i) => {
      const b = el('span', 'nx16-bokeh' + (i >= 3 ? ' nx16-mob-hide' : ''));
      b.style.left = x + '%';
      b.style.top = y + '%';
      b.style.width = sz + 'px';
      b.style.height = sz + 'px';
      b.style.setProperty('--d', dur + 's');
      b.style.setProperty('--dl', dl + 's');
      b.style.setProperty('--dx', dx + 'px');
      b.style.setProperty('--dy', dy + 'px');
      lux.appendChild(b);
    });

    for (let i = 0; i < 10; i++) {
      const c = el('span', 'nx16-confetti' + (i >= 5 ? ' nx16-mob-hide' : ''));
      c.style.left = (5 + ((i * 23) % 90)) + '%';
      c.style.width = (i % 2 === 0 ? 10 : 8) + 'px';
      c.style.height = (i % 2 === 0 ? 6 : 8) + 'px';
      c.style.setProperty('--d', (6.4 + (i % 4) * 1.2).toFixed(2) + 's');
      c.style.setProperty('--dl', (-((i * 1.1) % 6.8)).toFixed(2) + 's');
      c.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * 20) + 'px');
      c.style.setProperty('--sd', (2.0 + (i % 3) * 0.5).toFixed(2) + 's');
      c.appendChild(el('i', 'nx16-confetti-foil'));
      lux.appendChild(c);
    }

    shop.insertBefore(lux, shop.firstChild);
  }

  // 3. Compact metallic gold star crest beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nx16-cat-lux', goldStarSvg('title')));
  }

  // 4. Product cards: metallic gold sweeping sheen border + small gold star on span.hot
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const rim = el('div', 'nx16-gold-rim');
    rim.style.setProperty('--dl', (-idx * 0.75).toFixed(2) + 's');
    card.appendChild(rim);

    const glint = el('span', 'nx16-card-glint', sparkleSvg());
    glint.style.setProperty('--dl', (-idx * 0.55).toFixed(2) + 's');
    card.appendChild(glint);

    const hot = card.querySelector('span.hot');
    if (hot) {
      const star = el('span', 'nx16-hot-star', goldStarSvg(idx));
      star.style.setProperty('--dl', (-idx * 0.5).toFixed(2) + 's');
      hot.appendChild(star);
    }
  });
})();
