(() => {
  if (document.documentElement.classList.contains('nx9')) return;
  document.documentElement.classList.add('nx9');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Custom-drawn cartoon blue reindeer-whale pulling a festive gift sleigh (faces right)
  const sleighWhaleSvg = () => `
    <svg viewBox="0 0 220 82" width="100%" height="100%" xmlns="${SVG_NS}">
      <defs>
        <linearGradient id="nx9-wh" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#38bdf8"/>
          <stop offset="62%" stop-color="#1d74e8"/>
          <stop offset="100%" stop-color="#1553b8"/>
        </linearGradient>
        <linearGradient id="nx9-sl" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#ef4444"/>
          <stop offset="100%" stop-color="#b91c1c"/>
        </linearGradient>
      </defs>

      <!-- Sleigh gifts piled inside -->
      <g>
        <rect x="20" y="24" width="16" height="16" rx="2.5" fill="#22c55e" stroke="#15803d" stroke-width="1.2"/>
        <rect x="26.5" y="24" width="3" height="16" fill="#fde047"/>
        <rect x="20" y="30.5" width="16" height="3" fill="#fde047"/>
        <rect x="34" y="18" width="18" height="20" rx="2.5" fill="#f59e0b" stroke="#b45309" stroke-width="1.2"/>
        <rect x="41.5" y="18" width="3" height="20" fill="#ef4444"/>
        <rect x="34" y="26.5" width="18" height="3" fill="#ef4444"/>
        <rect x="50" y="25" width="15" height="15" rx="2.5" fill="#a855f7" stroke="#6b21a8" stroke-width="1.2"/>
        <rect x="56" y="25" width="3" height="15" fill="#fef08a"/>
        <circle cx="43" cy="17" r="3" fill="#ef4444"/>
      </g>

      <!-- Wooden Christmas sleigh -->
      <path d="M12 36 C12 29 19 29 22 36 L68 38 C76 38 80 44 76 52 L22 52 C14 52 10 45 12 36 Z"
            fill="url(#nx9-sl)" stroke="#7f1d1d" stroke-width="1.6"/>
      <path d="M18 42 L72 43" stroke="#fde047" stroke-width="2.2" stroke-linecap="round"/>
      <!-- Gold runners -->
      <path d="M10 62 L78 62 C86 62 90 56 86 52" fill="none" stroke="#f59e0b" stroke-width="3.2" stroke-linecap="round"/>
      <line x1="26" y1="52" x2="26" y2="62" stroke="#d97706" stroke-width="2.4"/>
      <line x1="60" y1="52" x2="60" y2="62" stroke="#d97706" stroke-width="2.4"/>

      <!-- Golden reins linking sleigh to whale harness -->
      <path d="M76 42 Q108 52 154 44" fill="none" stroke="#fbbf24" stroke-width="2" stroke-dasharray="4 2"/>
      <path d="M74 47 Q110 58 158 50" fill="none" stroke="#ef4444" stroke-width="1.8"/>

      <!-- Original cartoon Reindeer Whale -->
      <g>
        <!-- Wagging tail fluke -->
        <g class="nx9-tail">
          <path d="M128 45 C118 42 111 32 105 29 C112 36 112 43 116 46 C110 50 107 58 103 62 C113 60 120 53 129 50 Z"
                fill="#1d74e8" stroke="#0f3d8a" stroke-width="1.4" stroke-linejoin="round"/>
        </g>
        <!-- Branching reindeer antlers -->
        <path d="M167 28 C165 18 160 12 154 8 M163 18 L155 17 M166 15 L170 9"
              fill="none" stroke="#854d0e" stroke-width="2.8" stroke-linecap="round"/>
        <path d="M177 27 C179 16 184 10 191 7 M181 17 L189 16 M179 13 L175 7"
              fill="none" stroke="#854d0e" stroke-width="2.8" stroke-linecap="round"/>
        <!-- Plump cartoon whale body -->
        <path d="M126 46 C128 31 146 23 172 24 C194 25 206 36 205 49 C204 60 190 64 168 63 C145 62 132 56 126 46 Z"
              fill="url(#nx9-wh)" stroke="#0f3d8a" stroke-width="1.6"/>
        <!-- Soft creamy light-blue belly -->
        <path d="M148 59 C164 63 190 62 200 54 C191 53 174 52 154 53 Z" fill="#e0f2fe"/>
        <!-- Festive red scarf/harness with gold bell -->
        <path d="M158 25 C154 38 155 52 162 62" fill="none" stroke="#ef4444" stroke-width="4.2" stroke-linecap="round"/>
        <circle cx="160" cy="60" r="3.4" fill="#fde047" stroke="#b45309" stroke-width="1"/>
        <!-- Cute side flipper -->
        <path d="M164 51 C160 58 164 66 172 64 C174 60 172 54 169 51 Z" fill="#2563eb" stroke="#0f3d8a" stroke-width="1.2"/>
        <!-- Friendly cartoon eye & smile -->
        <circle cx="185" cy="40" r="3.2" fill="#0f172a"/>
        <circle cx="186" cy="39" r="1.1" fill="#ffffff"/>
        <circle cx="180" cy="45" r="2.6" fill="#fda4af" opacity="0.65"/>
        <path d="M188 52 Q196 55 201 50" fill="none" stroke="#0f3d8a" stroke-width="1.6" stroke-linecap="round"/>
        <!-- Glowing Rudolph red nose -->
        <circle class="nx9-nose" cx="206" cy="44" r="5" fill="#ff2d55" stroke="#fff1f2" stroke-width="1.2"/>
        <circle cx="204.5" cy="42.5" r="1.5" fill="#ffffff" opacity="0.85"/>
      </g>
    </svg>
  `;

  const sparkleSvg = (sz, col) => `
    <svg width="${sz}" height="${sz}" viewBox="0 0 18 18" xmlns="${SVG_NS}">
      <path d="M9 1 L10.8 7.2 L17 9 L10.8 10.8 L9 17 L7.2 10.8 L1 9 L7.2 7.2 Z" fill="${col}"/>
    </svg>
  `;

  // 1. Hero window (.m3h-win): flying reindeer-whale sleigh + sparkling trail + light snow
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx9-win-layer');
    layer.appendChild(el('div', 'nx9-win-rig', sleighWhaleSvg()));

    // 7 trailing sparkles following the exact curved flight path with small negative delays
    const trailColors = ['#fde047', '#ffffff', '#7dd3fc', '#fde047', '#f9a8d4', '#ffffff', '#7dd3fc'];
    trailColors.forEach((col, i) => {
      const sp = el('span', 'nx9-win-spark', sparkleSvg(10 + (i % 3) * 3, col));
      sp.style.top = (34 + (i % 3) * 10) + 'px';
      sp.style.setProperty('--dl', (-0.32 - i * 0.28).toFixed(2) + 's');
      sp.style.setProperty('--tdl', (-i * 0.25).toFixed(2) + 's');
      layer.appendChild(sp);
    });

    // 10 crisp snowflakes in .m3h-win
    for (let i = 0; i < 10; i++) {
      const sn = el('span', 'nx9-snow' + (i >= 6 ? ' nx9-mob-hide' : ''));
      const sz = 3 + (i % 3) * 1.6;
      sn.style.left = (6 + i * 9.3) + '%';
      sn.style.width = sz + 'px';
      sn.style.height = sz + 'px';
      sn.style.setProperty('--d', (6.2 + (i % 4) * 1.4).toFixed(2) + 's');
      sn.style.setProperty('--dl', (-((i * 0.91) % 7)).toFixed(2) + 's');
      layer.appendChild(sn);
    }

    win.appendChild(layer);
  }

  // 2. Second sleigh-whale arcing gracefully across top of hero section (desktop)
  const hero = document.querySelector('section.hero.m3h');
  if (hero) {
    const flight = el('div', 'nx9-hero-flight');
    flight.appendChild(el('div', 'nx9-hero-rig', sleighWhaleSvg()));
    ['#fde047', '#ffffff', '#7dd3fc', '#fde047', '#ffffff'].forEach((col, i) => {
      const sp = el('span', 'nx9-hero-spark', sparkleSvg(9 + (i % 3) * 2.5, col));
      sp.style.top = (26 + (i % 3) * 8) + 'px';
      sp.style.setProperty('--dl', (-0.7 - i * 0.25).toFixed(2) + 's');
      sp.style.setProperty('--mdl', (-1.1 - i * 0.25).toFixed(2) + 's');
      sp.style.setProperty('--tdl', (-i * 0.22).toFixed(2) + 's');
      flight.appendChild(sp);
    });
    hero.appendChild(flight);
  }

  // 3. Add cute SVG reindeer antlers + Rudolph nose directly onto every svg.sk-bal balloon
  document.querySelectorAll('svg.sk-bal').forEach((bal) => {
    const g = document.createElementNS(SVG_NS, 'g');
    g.setAttribute('class', 'nx9-bal-antlers');
    g.setAttribute('aria-hidden', 'true');
    g.innerHTML = `
      <path d="M36 16 C28 2 18 -8 8 -14 M24 2 L10 3 M20 -6 L24 -18"
            fill="none" stroke="#854d0e" stroke-width="5.5" stroke-linecap="round"/>
      <path d="M84 16 C92 2 102 -8 112 -14 M96 2 L110 3 M100 -6 L96 -18"
            fill="none" stroke="#854d0e" stroke-width="5.5" stroke-linecap="round"/>
      <circle cx="60" cy="60" r="8" fill="#ef4444" stroke="#ffffff" stroke-width="2"/>
      <circle cx="57.5" cy="57.5" r="2.3" fill="#ffffff" opacity="0.8"/>
    `;
    bal.appendChild(g);
  });

  // 4. Add matching reindeer antlers on the balloon above each shop product card (article.m3-row)
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const ant = el('div', 'nx9-card-antlers', `
      <svg viewBox="0 0 110 70" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M36 30 C28 16 18 8 8 4 M23 18 L10 20 M20 11 L24 2"
              fill="none" stroke="#854d0e" stroke-width="4.2" stroke-linecap="round"/>
        <path d="M74 30 C82 16 92 8 102 4 M87 18 L100 20 M90 11 L86 2"
              fill="none" stroke="#854d0e" stroke-width="4.2" stroke-linecap="round"/>
        <circle cx="55" cy="52" r="5.5" fill="#ef4444" stroke="#ffffff" stroke-width="1.6"/>
        <circle cx="53.3" cy="50.3" r="1.6" fill="#ffffff" opacity="0.85"/>
      </svg>
    `);
    ant.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
    card.appendChild(ant);
  });

  // 5. Twinkling stars across #shop sky
  const shop = document.getElementById('shop');
  if (shop) {
    const coords = [
      [12, 8, 12, '#fde047'], [32, 5, 10, '#ffffff'], [58, 9, 13, '#7dd3fc'],
      [78, 6, 11, '#fde047'], [90, 11, 10, '#ffffff']
    ];
    coords.forEach(([x, y, sz, col], i) => {
      const s = el('span', 'nx9-sky-star' + (i >= 3 ? ' nx9-mob-hide' : ''), sparkleSvg(sz, col));
      s.style.left = x + '%';
      s.style.top = y + '%';
      s.style.setProperty('--d', (2.3 + i * 0.45).toFixed(2) + 's');
      s.style.setProperty('--dl', (-i * 0.5).toFixed(2) + 's');
      shop.insertBefore(s, shop.firstChild);
    });
  }
})();
