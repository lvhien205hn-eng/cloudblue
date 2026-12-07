(function () {
  if (document.documentElement.classList.contains('nn19')) return;
  document.documentElement.classList.add('nn19');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Botanical pointed poinsettia petal/bract helper (rotated around center)
  const bract = (cx, cy, len, wid, ang, fill, stroke, vein) => `
    <g transform="translate(${cx},${cy}) rotate(${ang})">
      <path d="M0 0 C${-wid} ${-len * 0.35} ${-wid * 0.85} ${-len * 0.72} 0 ${-len} C${wid * 0.85} ${-len * 0.72} ${wid} ${-len * 0.35} 0 0 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.2" stroke-linejoin="round"/>
      <path d="M0 -4 L0 ${-len * 0.82}" stroke="${vein}" stroke-width="1.1" stroke-linecap="round" opacity="0.62"/>
    </g>`;

  // Full botanical Poinsettia flower head with evergreen leaves, double-ring crimson bracts & golden stamen cluster
  const poinsettiaFlower = (cx, cy, sc, id) => `
    <g transform="translate(${cx},${cy}) scale(${sc})">
      <!-- Deep evergreen serrated leaves behind flower -->
      ${bract(0, 0, 56, 22, 22,  '#14532d', '#052e16', '#4ade80')}
      ${bract(0, 0, 54, 21, 82,  '#166534', '#052e16', '#4ade80')}
      ${bract(0, 0, 56, 22, 142, '#14532d', '#052e16', '#4ade80')}
      ${bract(0, 0, 54, 21, 202, '#15803d', '#052e16', '#86efac')}
      ${bract(0, 0, 56, 22, 262, '#166534', '#052e16', '#4ade80')}
      ${bract(0, 0, 54, 21, 322, '#14532d', '#052e16', '#4ade80')}
      <!-- Outer velvet crimson bracts -->
      ${bract(0, 0, 48, 19, 0,   '#be123c', '#881337', '#fda4af')}
      ${bract(0, 0, 48, 19, 60,  '#dc2626', '#881337', '#fecaca')}
      ${bract(0, 0, 48, 19, 120, '#be123c', '#881337', '#fda4af')}
      ${bract(0, 0, 48, 19, 180, '#dc2626', '#881337', '#fecaca')}
      ${bract(0, 0, 48, 19, 240, '#be123c', '#881337', '#fda4af')}
      ${bract(0, 0, 48, 19, 300, '#dc2626', '#881337', '#fecaca')}
      <!-- Inner bright scarlet bracts -->
      ${bract(0, 0, 32, 13, 30,  '#ef4444', '#991b1b', '#fef08a')}
      ${bract(0, 0, 32, 13, 90,  '#f43f5e', '#991b1b', '#fef08a')}
      ${bract(0, 0, 32, 13, 150, '#ef4444', '#991b1b', '#fef08a')}
      ${bract(0, 0, 32, 13, 210, '#f43f5e', '#991b1b', '#fef08a')}
      ${bract(0, 0, 32, 13, 270, '#ef4444', '#991b1b', '#fef08a')}
      ${bract(0, 0, 32, 13, 330, '#f43f5e', '#991b1b', '#fef08a')}
      <!-- Golden stamen berry center cluster -->
      <circle cx="0" cy="0" r="8" fill="#b45309" opacity="0.5"/>
      <circle cx="0" cy="0" r="4.2" fill="#fef08a" stroke="#ca8a04" stroke-width="1"/>
      <circle cx="-5.2" cy="-2.5" r="3.4" fill="#facc15" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="5.2" cy="-2.5" r="3.4" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="-4" cy="4.8" r="3.4" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="4" cy="4.8" r="3.4" fill="#facc15" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="0" cy="-6" r="3.1" fill="#facc15" stroke="#b45309" stroke-width="0.9"/>
    </g>`;

  // Lush corner poinsettia bouquet (main blossom + companion mini bloom + gold sprigs)
  const cornerBouquetSvg = (id) => `
    <svg viewBox="0 0 160 160" width="100%" height="100%" xmlns="${NS}">
      <!-- Delicate gold botanical berry sprigs -->
      <path d="M52 52 Q98 22 142 30 M52 52 Q24 98 30 144" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round"/>
      <circle cx="116" cy="28" r="3.5" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="132" cy="24" r="3" fill="#facc15" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="142" cy="31" r="3.2" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="28" cy="116" r="3.5" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="23" cy="132" r="3" fill="#facc15" stroke="#b45309" stroke-width="0.9"/>
      <circle cx="31" cy="144" r="3.2" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <!-- Companion evergreen leaves reaching along edges -->
      ${bract(54, 48, 58, 18, 86, '#15803d', '#052e16', '#86efac')}
      ${bract(48, 54, 58, 18, 174, '#166534', '#052e16', '#86efac')}
      <!-- Main hero poinsettia bloom -->
      ${poinsettiaFlower(52, 52, 0.96, id)}
      <!-- Mini companion poinsettia bud -->
      ${poinsettiaFlower(102, 28, 0.42, id + 'b')}
    </svg>`;

  // Compact poinsettia charm for product cards & #cat-title
  const miniPoinsettiaSvg = (id) => `
    <svg viewBox="-62 -62 124 124" width="100%" height="100%" xmlns="${NS}">
      ${poinsettiaFlower(0, 0, 1.0, id)}
    </svg>`;

  // Single drifting crimson poinsettia petal SVG
  const petalSvg = (col) => `
    <svg viewBox="0 0 22 30" width="100%" height="100%" xmlns="${NS}">
      <path d="M11 2 C19 10 19 20 11 28 C3 20 3 10 11 2 Z" fill="${col}" stroke="#881337" stroke-width="1"/>
      <line x1="11" y1="6" x2="11" y2="24" stroke="#fecaca" stroke-width="1" opacity="0.65"/>
    </svg>`;

  // 1. Decorate .m3h-win: 4 corner poinsettia bouquets + softly drifting crimson petals
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn19-win-layer');
    layer.appendChild(el('div', 'nn19-corner nn19-c-tl', cornerBouquetSvg('tl')));
    layer.appendChild(el('div', 'nn19-corner nn19-c-tr', cornerBouquetSvg('tr')));
    layer.appendChild(el('div', 'nn19-corner nn19-c-bl', cornerBouquetSvg('bl')));
    layer.appendChild(el('div', 'nn19-corner nn19-c-br', cornerBouquetSvg('br')));

    const petalCols = ['#dc2626', '#be123c', '#ef4444', '#f43f5e'];
    for (let i = 0; i < 11; i++) {
      const pt = el('div', 'nn19-petal' + (i >= 5 ? ' nn19-mob-hide' : ''), petalSvg(petalCols[i % petalCols.length]));
      pt.style.left = (10 + ((i * 21) % 80)) + '%';
      const w = 12 + (i % 3) * 4;
      pt.style.width = w + 'px';
      pt.style.height = Math.round(w * 1.35) + 'px';
      pt.style.setProperty('--d', (6.4 + (i % 4) * 1.2).toFixed(2) + 's');
      pt.style.setProperty('--dl', (-((i * 1.1) % 7.2)).toFixed(2) + 's');
      pt.style.setProperty('--dx', ((i % 2 ? 1 : -1) * (20 + (i % 3) * 10)) + 'px');
      pt.style.setProperty('--fd', (2.6 + (i % 3) * 0.5).toFixed(2) + 's');
      layer.appendChild(pt);
    }

    win.appendChild(layer);
  }

  // 2. #shop poinsettia botanical sprays & drifting petals
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn19-shop-layer');
    shopLayer.appendChild(el('div', 'nn19-shop-spray nn19-shop-sl', cornerBouquetSvg('sl')));
    shopLayer.appendChild(el('div', 'nn19-shop-spray nn19-shop-sr', cornerBouquetSvg('sr')));
    const petalCols = ['#dc2626', '#be123c', '#ef4444'];
    for (let i = 0; i < 8; i++) {
      const pt = el('div', 'nn19-petal' + (i >= 4 ? ' nn19-mob-hide' : ''), petalSvg(petalCols[i % petalCols.length]));
      pt.style.left = (8 + ((i * 23) % 84)) + '%';
      pt.style.width = '14px';
      pt.style.height = '19px';
      pt.style.setProperty('--d', (7.2 + (i % 3) * 1.3).toFixed(2) + 's');
      pt.style.setProperty('--dl', (-((i * 1.3) % 7.5)).toFixed(2) + 's');
      pt.style.setProperty('--dx', ((i % 2 ? 1 : -1) * 28) + 'px');
      shopLayer.appendChild(pt);
    }
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Poinsettia bloom emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn19-title-fl', miniPoinsettiaSvg('title')));
  }

  // 4. Product cards: crimson & gold poinsettia blossom perched at top-right corner
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn19Done) return;
      card.dataset.nn19Done = '1';
      const fl = el('div', 'nn19-card-fl', miniPoinsettiaSvg('c' + idx));
      fl.style.setProperty('--d', (3.8 + (idx % 3) * 0.5).toFixed(2) + 's');
      fl.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(fl);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
