(() => {
  if (document.documentElement.classList.contains('nx7')) return;
  document.documentElement.classList.add('nx7');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  const starSvg = (size, color) =>
    `<svg width="${size}" height="${size}" viewBox="0 0 16 16" xmlns="${SVG_NS}">` +
    `<path d="M8 0.5 L9.5 6.5 L15.5 8 L9.5 9.5 L8 15.5 L6.5 9.5 L0.5 8 L6.5 6.5 Z" fill="${color}"/>` +
    `</svg>`;

  // 1. Static root wrapper (prevents fixed-overlay removal) with global aurora & light snow
  const root = el('div', 'nx7-root');
  const sky = el('div', 'nx7-sky');
  sky.appendChild(el('div', 'nx7-pg-ribbon nx7-pg-r1'));
  sky.appendChild(el('div', 'nx7-pg-ribbon nx7-pg-r2'));
  root.appendChild(sky);

  const snowLayer = el('div', 'nx7-snow-layer');
  // 20 light snowflakes
  for (let i = 0; i < 20; i++) {
    const f = el('span', 'nx7-flake' + (i >= 10 ? ' nx7-mob-hide' : ''));
    const sz = 2.5 + (i % 4) * 1.1;
    f.style.left = ((i * 5.1 + 1.8) % 98) + '%';
    f.style.width = sz + 'px';
    f.style.height = sz + 'px';
    f.style.setProperty('--d', (9 + (i % 6) * 1.6) + 's');
    f.style.setProperty('--dl', (-((i * 1.37) % 12)).toFixed(2) + 's');
    f.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (14 + (i % 4) * 8)) + 'px');
    f.style.setProperty('--op', (0.45 + (i % 3) * 0.16).toFixed(2));
    snowLayer.appendChild(f);
  }
  root.appendChild(snowLayer);
  document.body.appendChild(root);

  // 2. Hero window (.m3h-win) night aurora curtains, twinkling stars, snowy arctic ridge
  const win = document.querySelector('.m3h-win');
  if (win) {
    const scene = el('div', 'nx7-win-scene');
    scene.appendChild(el('div', 'nx7-curtain nx7-c1'));
    scene.appendChild(el('div', 'nx7-curtain nx7-c2'));
    scene.appendChild(el('div', 'nx7-curtain nx7-c3'));

    // 18 twinkling stars inside hero window (kept in sky area around logo)
    const starCoords = [
      [7, 10, 11, '#fff'], [16, 18, 8, '#a5f3fc'], [25, 9, 10, '#fff'],
      [36, 15, 7, '#e9d5ff'], [48, 8, 12, '#a7f3d0'], [60, 14, 8, '#fff'],
      [72, 9, 11, '#bae6fd'], [83, 17, 9, '#fff'], [92, 11, 10, '#a7f3d0'],
      [11, 33, 8, '#e9d5ff'], [89, 32, 9, '#a5f3fc'], [6, 56, 7, '#fff'],
      [93, 54, 8, '#e9d5ff'], [15, 72, 7, '#bae6fd'], [86, 70, 8, '#a7f3d0'],
      [30, 22, 6, '#fff'], [70, 21, 7, '#fff'], [52, 20, 6, '#a5f3fc']
    ];
    starCoords.forEach(([x, y, sz, col], idx) => {
      const s = el('span', 'nx7-star' + (idx >= 12 ? ' nx7-mob-hide' : ''), starSvg(sz, col));
      s.style.left = x + '%';
      s.style.top = y + '%';
      s.style.setProperty('--d', (2.2 + (idx % 5) * 0.65).toFixed(2) + 's');
      s.style.setProperty('--dl', (-((idx * 0.47) % 3.2)).toFixed(2) + 's');
      scene.appendChild(s);
    });

    // Snowy arctic mountains & pine silhouettes along bottom of .m3h-win
    const ridge = el('div', 'nx7-ridge', `
      <svg viewBox="0 0 540 96" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <linearGradient id="nx7-mt1" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#1e4d7a"/>
            <stop offset="100%" stop-color="#0b2242"/>
          </linearGradient>
          <linearGradient id="nx7-mt2" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#d8f3ff"/>
            <stop offset="100%" stop-color="#7db7dc"/>
          </linearGradient>
        </defs>
        <path d="M0 96 L0 58 Q62 28 122 54 Q188 20 264 52 Q342 22 418 50 Q482 26 540 48 L540 96 Z" fill="url(#nx7-mt1)" opacity="0.88"/>
        <path d="M0 96 L0 70 Q95 52 190 72 Q290 54 395 72 Q475 56 540 68 L540 96 Z" fill="#081a36"/>
        <path d="M98 44 L122 54 L140 43 L122 36 Z" fill="url(#nx7-mt2)" opacity="0.5"/>
        <path d="M238 38 L264 52 L286 40 L264 31 Z" fill="url(#nx7-mt2)" opacity="0.5"/>
        <path d="M396 39 L418 50 L438 41 L418 33 Z" fill="url(#nx7-mt2)" opacity="0.5"/>
        <g fill="#06142b">
          <polygon points="28,88 36,62 44,88"/>
          <polygon points="46,90 52,70 58,90"/>
          <polygon points="482,90 490,64 498,90"/>
          <polygon points="502,90 511,58 520,90"/>
        </g>
      </svg>
    `);
    scene.appendChild(ridge);
    win.appendChild(scene);
  }

  // 3. Shop aurora glow + twinkling stars
  const shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nx7-shop-aurora'), shop.firstChild);
    const shopStars = [
      [8, 6, 10, '#a7f3d0'], [22, 4, 8, '#fff'], [44, 7, 9, '#bae6fd'],
      [68, 5, 11, '#e9d5ff'], [86, 8, 9, '#a7f3d0'], [94, 4, 8, '#fff']
    ];
    shopStars.forEach(([x, y, sz, col], idx) => {
      const s = el('span', 'nx7-star' + (idx >= 4 ? ' nx7-mob-hide' : ''), starSvg(sz, col));
      s.style.left = x + '%';
      s.style.top = y + '%';
      s.style.zIndex = '0';
      s.style.setProperty('--d', (2.5 + idx * 0.45).toFixed(2) + 's');
      s.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      shop.insertBefore(s, shop.firstChild);
    });
  }

  // 4. Rotating aurora conic-gradient border on every product card
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const ring = el('div', 'nx7-ring');
    ring.style.setProperty('--idx', String(idx));
    card.appendChild(ring);
  });
})();
