(function () {
  if (document.documentElement.classList.contains('nn15')) return;
  document.documentElement.classList.add('nn15');

  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Hand-painted wooden bead & wooden star/tree bunting garland
  const woodGarlandSvg = (w, h, count) => {
    const step = w / count;
    let items = '';
    const colors = ['#c82829', '#1f6f43', '#e09f24', '#edd1a3'];
    for (let i = 0; i < count; i++) {
      const cx = (i + 0.5) * step;
      const cy = h * 0.34 + Math.abs(Math.sin((i / (count - 1)) * Math.PI * 2)) * (h * 0.22);
      const col = colors[i % colors.length];
      const kind = i % 3;
      if (kind === 0) {
        // Painted wooden Christmas tree ornament
        items += `<g class="nn15-dangle" style="--d:${(3.4 + (i % 3) * 0.4).toFixed(2)}s;--dl:${(-i * 0.35).toFixed(2)}s">
          <polygon points="${cx},${cy} ${cx - 10},${cy + 20} ${cx + 10},${cy + 20}" fill="${col}" stroke="#7c4a21" stroke-width="1.3" stroke-linejoin="round"/>
          <rect x="${cx - 2.5}" y="${cy + 20}" width="5" height="4" fill="#7c4a21"/>
          <circle cx="${cx}" cy="${cy + 12}" r="2" fill="#fdf6e3"/>
        </g>`;
      } else if (kind === 1) {
        // Painted wooden star
        items += `<g class="nn15-dangle" style="--d:${(3.8 + (i % 3) * 0.35).toFixed(2)}s;--dl:${(-i * 0.4).toFixed(2)}s">
          <polygon points="${cx},${cy} ${cx + 3},${cy + 7} ${cx + 10},${cy + 8} ${cx + 5},${cy + 13} ${cx + 6.5},${cy + 20} ${cx},${cy + 16} ${cx - 6.5},${cy + 20} ${cx - 5},${cy + 13} ${cx - 10},${cy + 8} ${cx - 3},${cy + 7}"
                   fill="${col}" stroke="#7c4a21" stroke-width="1.2" stroke-linejoin="round"/>
        </g>`;
      } else {
        // Turned natural wooden bead + red wood ball
        items += `<circle cx="${cx}" cy="${cy + 6}" r="5.5" fill="${col}" stroke="#7c4a21" stroke-width="1.2"/>
                  <circle cx="${cx - 1.5}" cy="${cy + 4.5}" r="1.5" fill="#fdf6e3" opacity="0.7"/>`;
      }
    }
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" width="100%" height="100%" xmlns="${NS}">
      <path d="M0 ${h * 0.2} Q${w * 0.25} ${h * 0.62} ${w * 0.5} ${h * 0.22} Q${w * 0.75} ${h * 0.62} ${w} ${h * 0.2}"
            fill="none" stroke="#9a6332" stroke-width="2.2"/>
      ${items}
    </svg>`;
  };

  // Wooden rocking horse SVG (for #cat-title & cards)
  const rockingHorseSvg = () => `
    <svg viewBox="0 0 60 54" width="100%" height="100%" xmlns="${NS}">
      <!-- Curved crimson wooden rocker -->
      <path d="M6 42 Q30 54 54 42" fill="none" stroke="#c82829" stroke-width="5" stroke-linecap="round"/>
      <path d="M8 42 Q30 52 52 42" fill="none" stroke="#edd1a3" stroke-width="1.4" stroke-linecap="round"/>
      <!-- Wooden legs -->
      <line x1="20" y1="31" x2="15" y2="44" stroke="#b9834e" stroke-width="4.5" stroke-linecap="round"/>
      <line x1="39" y1="31" x2="44" y2="44" stroke="#b9834e" stroke-width="4.5" stroke-linecap="round"/>
      <!-- Carved horse body & tail -->
      <path d="M12 24 C8 22 6 28 10 31" fill="none" stroke="#7c4a21" stroke-width="3.5" stroke-linecap="round"/>
      <rect x="14" y="21" width="28" height="13" rx="6.5" fill="#edd1a3" stroke="#7c4a21" stroke-width="1.6"/>
      <!-- Festive painted green-gold wooden saddle -->
      <rect x="22" y="21" width="12" height="9" rx="2.5" fill="#1f6f43" stroke="#e09f24" stroke-width="1.5"/>
      <!-- Horse neck & head -->
      <path d="M36 24 L43 10 L53 14 L50 20 L43 19 L41 28 Z" fill="#edd1a3" stroke="#7c4a21" stroke-width="1.6" stroke-linejoin="round"/>
      <!-- Painted red mane & bridle -->
      <path d="M40 12 L35 21" stroke="#c82829" stroke-width="3.2" stroke-linecap="round"/>
      <circle cx="46" cy="14" r="1.6" fill="#1e293b"/>
    </svg>`;

  // Wooden nutcracker toy soldier charm for product cards
  const miniSoldierSvg = () => `
    <svg viewBox="0 0 46 56" width="100%" height="100%" xmlns="${NS}">
      <!-- Tall shako hat -->
      <rect x="13" y="4" width="20" height="13" rx="2" fill="#1e293b" stroke="#7c4a21" stroke-width="1.2"/>
      <rect x="13" y="13" width="20" height="3.5" fill="#e09f24"/>
      <circle cx="23" cy="8.5" r="2.6" fill="#e09f24"/>
      <!-- Beechwood head & mustache -->
      <rect x="15" y="17" width="16" height="11" rx="3" fill="#f3d9b1" stroke="#7c4a21" stroke-width="1.2"/>
      <circle cx="19.5" cy="21" r="1.4" fill="#1e293b"/>
      <circle cx="26.5" cy="21" r="1.4" fill="#1e293b"/>
      <path d="M16 25 Q23 23 30 25" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>
      <!-- Red painted wooden tunic with gold buttons -->
      <rect x="12" y="28" width="22" height="15" rx="2.5" fill="#c82829" stroke="#7c4a21" stroke-width="1.3"/>
      <line x1="15" y1="33" x2="31" y2="33" stroke="#e09f24" stroke-width="2"/>
      <line x1="15" y1="38" x2="31" y2="38" stroke="#e09f24" stroke-width="2"/>
      <rect x="12" y="40" width="22" height="3.5" fill="#1e293b"/>
      <rect x="21" y="40" width="4" height="3.5" fill="#e09f24"/>
      <!-- Boots & wooden base -->
      <rect x="15" y="43" width="6" height="8" rx="1.5" fill="#1f6f43"/>
      <rect x="25" y="43" width="6" height="8" rx="1.5" fill="#1f6f43"/>
      <rect x="10" y="50" width="26" height="4" rx="2" fill="#b9834e" stroke="#7c4a21" stroke-width="1"/>
    </svg>`;

  // Painted wooden alphabet block builder
  const woodBlock = (x, y, letter, bgCol, txtCol, rot) => `
    <g transform="translate(${x},${y}) rotate(${rot} 19 19)">
      <rect x="0" y="0" width="38" height="38" rx="5" fill="#edd1a3" stroke="#7c4a21" stroke-width="1.8"/>
      <rect x="4" y="4" width="30" height="30" rx="3" fill="${bgCol}"/>
      <rect x="4" y="4" width="30" height="6" rx="2" fill="#ffffff" opacity="0.16"/>
      <text x="19" y="26.5" text-anchor="middle" font-family="Georgia, serif" font-weight="800" font-size="21" fill="${txtCol}">${letter}</text>
    </g>`;

  // 1. Decorate .m3h-win: wooden bunting garland + toy workshop shelf (soldiers, CLOUD blocks, rocking horse)
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nn15-win-layer');
    layer.appendChild(el('div', 'nn15-top-garland', woodGarlandSvg(640, 54, 15)));

    layer.appendChild(el('div', 'nn15-toy-shelf', `
      <svg viewBox="0 0 640 122" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${NS}">
        <!-- Warm carved beechwood display shelf -->
        <rect x="0" y="102" width="640" height="20" fill="#c9935b"/>
        <rect x="0" y="102" width="640" height="5" fill="#edd1a3"/>
        <line x1="0" y1="107" x2="640" y2="107" stroke="#7c4a21" stroke-width="1.6"/>
        <line x1="0" y1="115" x2="640" y2="115" stroke="#9a6332" stroke-width="1" opacity="0.6"/>

        <!-- Left Wooden Nutcracker Toy Soldier -->
        <g transform="translate(26,14)">
          <g class="nn15-soldier" style="--dl:-0.2s">
            <!-- Plume & shako hat -->
            <ellipse cx="32" cy="6" rx="5" ry="6" fill="#e09f24"/>
            <rect x="17" y="10" width="30" height="20" rx="3" fill="#1e293b" stroke="#7c4a21" stroke-width="1.5"/>
            <rect x="17" y="24" width="30" height="4.5" fill="#e09f24"/>
            <circle cx="32" cy="18" r="3.4" fill="#c82829" stroke="#e09f24" stroke-width="1.2"/>
            <!-- Wooden face & white beard -->
            <rect x="19" y="30" width="26" height="16" rx="4" fill="#f3d9b1" stroke="#7c4a21" stroke-width="1.5"/>
            <circle cx="26" cy="36" r="2.1" fill="#1e293b"/>
            <circle cx="38" cy="36" r="2.1" fill="#1e293b"/>
            <circle cx="23" cy="40" r="2.4" fill="#f87171" opacity="0.65"/>
            <circle cx="41" cy="40" r="2.4" fill="#f87171" opacity="0.65"/>
            <path d="M21 42 Q32 39 43 42" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round"/>
            <!-- Crimson painted tunic & gold shoulder epaulettes -->
            <rect x="14" y="46" width="36" height="24" rx="4" fill="#c82829" stroke="#7c4a21" stroke-width="1.6"/>
            <circle cx="14" cy="50" r="5" fill="#e09f24" stroke="#7c4a21" stroke-width="1.2"/>
            <circle cx="50" cy="50" r="5" fill="#e09f24" stroke="#7c4a21" stroke-width="1.2"/>
            <line x1="20" y1="53" x2="44" y2="53" stroke="#e09f24" stroke-width="2.5"/>
            <line x1="20" y1="59" x2="44" y2="59" stroke="#e09f24" stroke-width="2.5"/>
            <rect x="14" y="64" width="36" height="5" fill="#1e293b"/>
            <rect x="28" y="64" width="8" height="5" fill="#e09f24"/>
            <!-- Green trousers & boots -->
            <rect x="19" y="70" width="10" height="16" rx="2" fill="#1f6f43" stroke="#7c4a21" stroke-width="1.2"/>
            <rect x="35" y="70" width="10" height="16" rx="2" fill="#1f6f43" stroke="#7c4a21" stroke-width="1.2"/>
            <rect x="12" y="84" width="40" height="6" rx="2.5" fill="#9a6332" stroke="#7c4a21" stroke-width="1.4"/>
          </g>
        </g>

        <!-- Painted wooden miniature pine tree beside soldier -->
        <g transform="translate(104,42)">
          <rect x="17" y="48" width="8" height="12" fill="#7c4a21"/>
          <polygon points="21,4 6,28 36,28" fill="#1f6f43" stroke="#7c4a21" stroke-width="1.4" stroke-linejoin="round"/>
          <polygon points="21,18 2,50 40,50" fill="#236b43" stroke="#7c4a21" stroke-width="1.4" stroke-linejoin="round"/>
          <circle cx="21" cy="4" r="3.5" fill="#e09f24"/>
          <circle cx="15" cy="36" r="2.5" fill="#c82829"/>
          <circle cx="27" cy="40" r="2.5" fill="#e09f24"/>
        </g>

        <!-- 5 Hand-painted wooden alphabet blocks spelling CLOUD across center-bottom -->
        <g transform="translate(212,64)">
          ${woodBlock(0,   0, 'C', '#c82829', '#fdf6e3', -2)}
          ${woodBlock(43,  1, 'L', '#1f6f43', '#fdf6e3', 1.5)}
          ${woodBlock(86,  0, 'O', '#e09f24', '#451a03', -1)}
          ${woodBlock(129, 1, 'U', '#2563eb', '#fdf6e3', 2)}
          ${woodBlock(172, 0, 'D', '#c82829', '#fdf6e3', -1.5)}
        </g>

        <!-- Right Classic Painted Wooden Rocking Horse -->
        <g transform="translate(476,20)">
          <g class="nn15-rocker">
            <path d="M8 70 Q58 92 108 70" fill="none" stroke="#c82829" stroke-width="7.5" stroke-linecap="round"/>
            <path d="M12 70 Q58 88 104 70" fill="none" stroke="#edd1a3" stroke-width="2" stroke-linecap="round"/>
            <line x1="34" y1="50" x2="25" y2="73" stroke="#b9834e" stroke-width="7" stroke-linecap="round"/>
            <line x1="78" y1="50" x2="88" y2="73" stroke="#b9834e" stroke-width="7" stroke-linecap="round"/>
            <path d="M22 36 C12 32 8 44 16 49" fill="none" stroke="#7c4a21" stroke-width="5.5" stroke-linecap="round"/>
            <rect x="24" y="31" width="56" height="24" rx="12" fill="#edd1a3" stroke="#7c4a21" stroke-width="2"/>
            <!-- Festive green-and-gold saddle -->
            <rect x="41" y="31" width="22" height="16" rx="4" fill="#1f6f43" stroke="#e09f24" stroke-width="2.2"/>
            <circle cx="52" cy="39" r="3" fill="#e09f24"/>
            <!-- Carved wooden head & neck -->
            <path d="M68 37 L82 10 L102 18 L96 29 L82 27 L78 44 Z" fill="#edd1a3" stroke="#7c4a21" stroke-width="2" stroke-linejoin="round"/>
            <path d="M77 14 L67 31" stroke="#c82829" stroke-width="5" stroke-linecap="round"/>
            <circle cx="88" cy="18" r="2.4" fill="#1e293b"/>
            <!-- Festive red ribbon scarf on rocking horse neck -->
            <path d="M72 30 Q80 34 86 29" fill="none" stroke="#c82829" stroke-width="3.5" stroke-linecap="round"/>
          </g>
        </g>

        <!-- Small wooden drum / gift beside rocking horse -->
        <g transform="translate(596,64)">
          <rect x="2" y="8" width="28" height="28" rx="4" fill="#e09f24" stroke="#7c4a21" stroke-width="1.5"/>
          <path d="M4 12 L10 32 L16 12 L22 32 L28 12" fill="none" stroke="#c82829" stroke-width="2.2" stroke-linejoin="round"/>
          <rect x="0" y="6" width="32" height="5" rx="2" fill="#c82829"/>
          <rect x="0" y="33" width="32" height="5" rx="2" fill="#c82829"/>
        </g>
      </svg>
    `));

    win.appendChild(layer);
  }

  // 2. #shop wooden bead & star garland header
  const shop = document.getElementById('shop');
  if (shop) {
    const shopLayer = el('div', 'nn15-shop-layer');
    shopLayer.appendChild(el('div', 'nn15-shop-garland', woodGarlandSvg(1200, 40, 24)));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Cute wooden rocking horse emblem beside #cat-title
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn15-title-toy', rockingHorseSvg()));
  }

  // 4. Product cards: alternating painted wooden rocking horse & nutcracker soldier charms
  const decoCards = () => {
    document.querySelectorAll('#grid > article').forEach((card, idx) => {
      if (card.dataset.nn15Done) return;
      card.dataset.nn15Done = '1';
      const svg = idx % 2 === 0 ? rockingHorseSvg() : miniSoldierSvg();
      const toy = el('div', 'nn15-card-toy', svg);
      toy.style.setProperty('--d', (3.4 + (idx % 3) * 0.45).toFixed(2) + 's');
      toy.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(toy);
    });
  };
  decoCards();
  const grid = document.getElementById('grid');
  if (grid && window.MutationObserver) {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
