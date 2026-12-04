(() => {
  if (document.documentElement.classList.contains('nx12')) return;
  document.documentElement.classList.add('nx12');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Large 5-pointed Vietnamese Star Lantern (Den Ong Sao) SVG
  const bigStarLanternSvg = (id) => `
    <svg viewBox="0 0 80 128" width="100%" height="100%" xmlns="${SVG_NS}">
      <defs>
        <radialGradient id="nx12-sg-${id}" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stop-color="#fef08a"/>
          <stop offset="52%" stop-color="#ef4444"/>
          <stop offset="100%" stop-color="#991b1b"/>
        </radialGradient>
      </defs>
      <!-- Hanging cord -->
      <line x1="40" y1="0" x2="40" y2="16" stroke="#b45309" stroke-width="2"/>
      <!-- Red silk tassel at bottom -->
      <line x1="40" y1="80" x2="40" y2="92" stroke="#f59e0b" stroke-width="2.2"/>
      <circle cx="40" cy="93" r="3.4" fill="#fde047" stroke="#b45309" stroke-width="1"/>
      <path d="M36 96 L33 122 M38.5 96 L37.5 125 M40 96 L40 126 M41.5 96 L42.5 125 M44 96 L47 122"
            stroke="#dc2626" stroke-width="2" stroke-linecap="round"/>
      <!-- Slowly rotating bamboo ring & 5-pointed star lantern -->
      <g class="nx12-star-wheel">
        <circle cx="40" cy="48" r="31" fill="none" stroke="#f59e0b" stroke-width="2.6"/>
        <circle cx="40" cy="48" r="28" fill="none" stroke="#fef08a" stroke-width="1" stroke-dasharray="4 3"/>
        <polygon points="40,16 48.2,36.6 70.4,38.1 53.3,52.3 58.8,73.9 40,62 21.2,73.9 26.7,52.3 9.6,38.1 31.8,36.6"
                 fill="url(#nx12-sg-${id})" stroke="#fde047" stroke-width="2" stroke-linejoin="round"/>
        <!-- Bamboo inner spokes -->
        <line x1="40" y1="16" x2="40" y2="62" stroke="#fef08a" stroke-width="1" opacity="0.75"/>
        <line x1="9.6" y1="38.1" x2="58.8" y2="73.9" stroke="#fef08a" stroke-width="1" opacity="0.75"/>
        <line x1="70.4" y1="38.1" x2="21.2" y2="73.9" stroke="#fef08a" stroke-width="1" opacity="0.75"/>
        <circle cx="40" cy="48" r="7.5" fill="#fef08a" opacity="0.9"/>
        <circle cx="40" cy="48" r="4" fill="#f59e0b"/>
      </g>
    </svg>
  `;

  // Mini 5-pointed star lantern for product cards
  const miniStarLanternSvg = (id) => `
    <svg viewBox="0 0 52 80" width="100%" height="100%" xmlns="${SVG_NS}">
      <defs>
        <radialGradient id="nx12-ms-${id}" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stop-color="#fef08a"/>
          <stop offset="55%" stop-color="#ef4444"/>
          <stop offset="100%" stop-color="#991b1b"/>
        </radialGradient>
      </defs>
      <line x1="26" y1="0" x2="26" y2="8" stroke="#b45309" stroke-width="1.6"/>
      <line x1="26" y1="49" x2="26" y2="57" stroke="#f59e0b" stroke-width="1.8"/>
      <circle cx="26" cy="58" r="2.4" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>
      <path d="M23.5 60 L21.5 76 M26 60 L26 78 M28.5 60 L30.5 76" stroke="#dc2626" stroke-width="1.7" stroke-linecap="round"/>
      <g class="nx12-card-wheel">
        <circle cx="26" cy="28" r="20" fill="none" stroke="#f59e0b" stroke-width="2"/>
        <polygon points="26,8 31.2,21 45.2,22 34.4,30.9 37.9,44.4 26,36.8 14.1,44.4 17.6,30.9 6.8,22 20.8,21"
                 fill="url(#nx12-ms-${id})" stroke="#fde047" stroke-width="1.6" stroke-linejoin="round"/>
        <circle cx="26" cy="28" r="4.5" fill="#fef08a"/>
      </g>
    </svg>
  `;

  // Bamboo lantern garland SVG generator
  const bambooGarlandSvg = (w, count) => {
    const step = w / (count + 1);
    let lanterns = '';
    const fills = ['#ef4444', '#f59e0b', '#dc2626', '#eab308'];
    for (let i = 1; i <= count; i++) {
      const x = Math.round(step * i);
      const y = 12 + Math.round(Math.sin((i / (count + 1)) * Math.PI) * 14);
      const col = fills[(i - 1) % fills.length];
      lanterns += `
        <g class="nx12-bamboo-bulb" style="--dl:${(-i * 0.42).toFixed(2)}s">
          <line x1="${x}" y1="${y}" x2="${x}" y2="${y + 6}" stroke="#92400e" stroke-width="1.4"/>
          <rect x="${x - 5}" y="${y + 5}" width="10" height="3" rx="1" fill="#78350f"/>
          <ellipse cx="${x}" cy="${y + 16}" rx="9.5" ry="10.5" fill="${col}" stroke="#fde047" stroke-width="1.4"/>
          <path d="M${x - 4} ${y + 7} Q${x - 6} ${y + 16} ${x - 4} ${y + 25} M${x + 4} ${y + 7} Q${x + 6} ${y + 16} ${x + 4} ${y + 25}"
                fill="none" stroke="#fef08a" stroke-width="0.9" opacity="0.8"/>
          <ellipse cx="${x}" cy="${y + 16}" rx="3.2" ry="6" fill="#fef9c3" opacity="0.52"/>
          <rect x="${x - 4}" y="${y + 25}" width="8" height="2.4" rx="1" fill="#78350f"/>
          <line x1="${x}" y1="${y + 27}" x2="${x}" y2="${y + 33}" stroke="#dc2626" stroke-width="1.6"/>
        </g>
      `;
    }
    return `
      <svg viewBox="0 0 ${w} 56" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M0 8 Q${w * 0.25} 26 ${w * 0.5} 18 Q${w * 0.75} 26 ${w} 8" fill="none" stroke="#92400e" stroke-width="2.2"/>
        ${lanterns}
      </svg>
    `;
  };

  // 1. Hero window (.m3h-win) Vietnamese Christmas scene (behind untouched .m3h-logo)
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx12-win-layer');

    // Bamboo lantern string along top edge
    layer.appendChild(el('div', 'nx12-garland', bambooGarlandSvg(540, 7)));

    // Calligraphy greeting "Giang Sinh An Lanh" above .m3h-logo
    layer.appendChild(el('div', 'nx12-calligraphy', 'Giáng Sinh An Lành'));

    // Pair of hanging rotating 5-pointed star lanterns in top corners
    const sl = el('div', 'nx12-star-hang nx12-star-left', bigStarLanternSvg('L'));
    sl.style.setProperty('--dl', '-0.4s');
    layer.appendChild(sl);

    const sr = el('div', 'nx12-star-hang nx12-star-right', bigStarLanternSvg('R'));
    sr.style.setProperty('--dl', '-2.2s');
    layer.appendChild(sr);

    // Warm golden firefly sparkles
    const fireflies = [
      [19, 32, 6], [82, 30, 7], [12, 62, 5], [88, 60, 6],
      [25, 76, 5], [76, 74, 6], [42, 18, 5], [60, 20, 5]
    ];
    fireflies.forEach(([x, y, sz], i) => {
      const ff = el('span', 'nx12-firefly' + (i >= 5 ? ' nx12-mob-hide' : ''));
      ff.style.left = x + '%';
      ff.style.top = y + '%';
      ff.style.width = sz + 'px';
      ff.style.height = sz + 'px';
      ff.style.setProperty('--d', (2.2 + (i % 4) * 0.55).toFixed(2) + 's');
      ff.style.setProperty('--dl', (-i * 0.45).toFixed(2) + 's');
      layer.appendChild(ff);
    });

    // Bottom scene: Bethlehem Nativity cave (left) & Vietnamese twin-spire church silhouette (right)
    layer.appendChild(el('div', 'nx12-bottom-scene', `
      <svg viewBox="0 0 540 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <radialGradient id="nx12-mglow" cx="50%" cy="62%" r="52%">
            <stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>
            <stop offset="55%" stop-color="#f59e0b" stop-opacity="0.45"/>
            <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
          </radialGradient>
        </defs>

        <!-- Left: Hand-drawn Nativity Cave (Hang Da Giang Sinh) -->
        <g transform="translate(8,14)">
          <!-- Cave rock arch -->
          <path d="M6 98 C2 64 18 32 56 26 C88 22 116 40 124 72 L130 98 Z"
                fill="#5c4033" stroke="#3e2723" stroke-width="2"/>
          <path d="M18 98 C16 70 30 46 58 42 C84 39 104 54 110 78 L112 98 Z"
                fill="#3e2723"/>
          <!-- Warm golden glow inside cave -->
          <ellipse class="nx12-manger-glow" cx="62" cy="74" rx="40" ry="26" fill="url(#nx12-mglow)"/>
          <!-- Simple silhouette of Holy Family & manger -->
          <path d="M40 96 C40 80 46 72 52 72 C57 72 60 80 60 96 Z" fill="#2b1912"/>
          <circle cx="50" cy="66" r="5" fill="#2b1912"/>
          <path d="M66 96 C66 83 71 76 76 76 C81 76 85 83 85 96 Z" fill="#2b1912"/>
          <circle cx="76" cy="70" r="4.6" fill="#2b1912"/>
          <!-- Manger crib -->
          <path d="M55 92 L70 92 L67 98 L58 98 Z" fill="#92400e"/>
          <circle cx="62.5" cy="90" r="3" fill="#fef08a"/>
          <!-- Shining Star of Bethlehem above cave -->
          <path d="M62 2 L64.5 11 L73.5 13.5 L64.5 16 L62 25 L59.5 16 L50.5 13.5 L59.5 11 Z" fill="#fde047" stroke="#f59e0b" stroke-width="0.9"/>
        </g>

        <!-- Right: Vietnamese Twin-Spire Cathedral Silhouette (Nha Tho) -->
        <g transform="translate(388,6)">
          <!-- Left bell tower -->
          <rect x="26" y="42" width="24" height="64" fill="#1e3a5f" stroke="#fde68a" stroke-width="1.2"/>
          <polygon points="24,42 38,10 52,42" fill="#172c4a" stroke="#fde68a" stroke-width="1.2"/>
          <line x1="38" y1="2" x2="38" y2="11" stroke="#fde047" stroke-width="1.8"/>
          <line x1="34" y1="6" x2="42" y2="6" stroke="#fde047" stroke-width="1.6"/>
          <!-- Right bell tower -->
          <rect x="94" y="42" width="24" height="64" fill="#1e3a5f" stroke="#fde68a" stroke-width="1.2"/>
          <polygon points="92,42 106,10 120,42" fill="#172c4a" stroke="#fde68a" stroke-width="1.2"/>
          <line x1="106" y1="2" x2="106" y2="11" stroke="#fde047" stroke-width="1.8"/>
          <line x1="102" y1="6" x2="110" y2="6" stroke="#fde047" stroke-width="1.6"/>
          <!-- Central nave & gable -->
          <rect x="48" y="54" width="48" height="52" fill="#1b3558" stroke="#fde68a" stroke-width="1.2"/>
          <polygon points="46,54 72,30 98,54" fill="#172c4a" stroke="#fde68a" stroke-width="1.2"/>
          <!-- Glowing stained-glass rose window & Gothic arches -->
          <circle cx="72" cy="64" r="9" fill="#fef08a" stroke="#f59e0b" stroke-width="1.6"/>
          <path d="M72 55 L72 73 M63 64 L81 64" stroke="#b45309" stroke-width="1.2"/>
          <path d="M62 106 L62 86 C62 79 82 79 82 86 L82 106 Z" fill="#f59e0b" opacity="0.88"/>
          <rect x="34" y="56" width="8" height="16" rx="4" fill="#fef08a" opacity="0.85"/>
          <rect x="102" y="56" width="8" height="16" rx="4" fill="#fef08a" opacity="0.85"/>
        </g>

        <!-- Gentle warm horizon ground band -->
        <path d="M0 112 L0 100 Q270 92 540 100 L540 112 Z" fill="#1e3a5f" opacity="0.5"/>
      </svg>
    `));

    win.appendChild(layer);
  }

  // 2. #shop: Vietnamese cloud motif background + bamboo lantern garland + calligraphy tag
  const hTitle = document.getElementById('h-title');
  if (hTitle && hTitle.parentElement) {
    hTitle.parentElement.insertBefore(
      el('div', 'nx12-mob-greet', '✦ Giáng Sinh An Lành ✦'),
      hTitle
    );
  }
  const shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nx12-shop-garland', bambooGarlandSvg(1180, 11)), shop.firstChild);
    shop.insertBefore(el('div', 'nx12-vn-clouds'), shop.firstChild);
  }
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nx12-shop-greet', '✦ Giáng Sinh An Lành ✦'));
  }

  // 3. Hanging rotating 5-pointed star lantern on every product card
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const star = el('div', 'nx12-card-star', miniStarLanternSvg(idx));
    star.style.setProperty('--dl', (-idx * 0.72).toFixed(2) + 's');
    card.appendChild(star);
  });
})();
