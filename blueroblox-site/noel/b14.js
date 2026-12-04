(() => {
  if (document.documentElement.classList.contains('nx14')) return;
  document.documentElement.classList.add('nx14');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Hand-drawn flying Christmas airmail envelope SVG
  const envelopeSvg = () => `
    <svg viewBox="0 0 68 46" width="100%" height="100%" xmlns="${SVG_NS}">
      <!-- Little wing flourish -->
      <path d="M8 18 C2 12 4 6 12 10 C8 6 14 2 20 9" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2" stroke-linejoin="round"/>
      <!-- Cream envelope body -->
      <rect x="10" y="9" width="52" height="33" rx="4" fill="#fffdf6" stroke="#1e40af" stroke-width="1.6"/>
      <!-- Red & blue airmail edge stripes -->
      <path d="M13 11 L19 11 M25 11 L31 11 M37 11 L43 11 M49 11 L55 11" stroke="#dc2626" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M16 40 L22 40 M28 40 L34 40 M40 40 L46 40 M52 40 L58 40" stroke="#2563eb" stroke-width="2.2" stroke-linecap="round"/>
      <!-- Envelope flap lines -->
      <path d="M11 11 L36 27 L61 11" fill="none" stroke="#94a3b8" stroke-width="1.4" stroke-linejoin="round"/>
      <path d="M11 40 L27 26 M61 40 L45 26" fill="none" stroke="#cbd5e1" stroke-width="1.2"/>
      <!-- Red Christmas wax seal -->
      <circle cx="36" cy="26" r="6" fill="#dc2626" stroke="#991b1b" stroke-width="1.2"/>
      <polygon points="36,22.2 37.1,24.7 39.8,24.9 37.7,26.6 38.4,29.2 36,27.8 33.6,29.2 34.3,26.6 32.2,24.9 34.9,24.7" fill="#fef08a"/>
    </svg>
  `;

  // Perforated miniature postage stamp SVG (alternating Pine Tree / Christmas Bell)
  const miniStampSvg = (isTree, idx) => {
    const id = `nx14-st-${idx}`;
    const art = isTree
      ? `
        <rect x="8" y="8" width="40" height="48" rx="2" fill="#e0f2fe"/>
        <circle cx="15" cy="15" r="1.4" fill="#ffffff"/>
        <circle cx="42" cy="18" r="1.2" fill="#ffffff"/>
        <circle cx="38" cy="27" r="1.2" fill="#ffffff"/>
        <!-- Hand-drawn pine tree -->
        <rect x="25.5" y="45" width="5" height="7" rx="1" fill="#92400e"/>
        <polygon points="28,15 16,31 40,31" fill="#16a34a" stroke="#14532d" stroke-width="1.2" stroke-linejoin="round"/>
        <polygon points="28,23 13,40 43,40" fill="#15803d" stroke="#14532d" stroke-width="1.2" stroke-linejoin="round"/>
        <polygon points="28,31 11,47 45,47" fill="#166534" stroke="#14532d" stroke-width="1.2" stroke-linejoin="round"/>
        <!-- Star topper & baubles -->
        <polygon points="28,10 29.4,13.2 32.8,13.5 30.2,15.7 31,19 28,17.2 25,19 25.8,15.7 23.2,13.5 26.6,13.2" fill="#facc15"/>
        <circle cx="24" cy="30" r="2.2" fill="#ef4444"/>
        <circle cx="33" cy="36" r="2.2" fill="#f59e0b"/>
        <circle cx="21" cy="42" r="2.2" fill="#38bdf8"/>
        <circle cx="35" cy="43" r="2.2" fill="#ef4444"/>
        <text x="11" y="54" font-family="Be Vietnam Pro,sans-serif" font-size="6.5" font-weight="800" fill="#1e3a8a">25.12</text>
      `
      : `
        <rect x="8" y="8" width="40" height="48" rx="2" fill="#fef3c7"/>
        <!-- Hand-drawn golden Christmas bell -->
        <path d="M28 19 C20 19 16 26 15 36 L12 42 L44 42 L41 36 C40 26 36 19 28 19 Z"
              fill="#f59e0b" stroke="#92400e" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M22 25 C20 29 19 33 18.5 37" fill="none" stroke="#fef9c3" stroke-width="2" stroke-linecap="round"/>
        <circle cx="28" cy="44" r="3.4" fill="#b45309"/>
        <!-- Holly leaves & red bow on top -->
        <path d="M28 19 Q20 12 15 17 Q21 22 28 19 Z" fill="#15803d"/>
        <path d="M28 19 Q36 12 41 17 Q35 22 28 19 Z" fill="#15803d"/>
        <polygon points="21,14 28,18 21,22" fill="#dc2626"/>
        <polygon points="35,14 28,18 35,22" fill="#dc2626"/>
        <circle cx="28" cy="18" r="2.4" fill="#ef4444" stroke="#991b1b" stroke-width="0.8"/>
        <text x="11" y="54" font-family="Be Vietnam Pro,sans-serif" font-size="6.5" font-weight="800" fill="#b91c1c">NOEL</text>
      `;
    return `
      <svg viewBox="0 0 56 64" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <mask id="${id}">
            <rect x="2" y="2" width="52" height="60" rx="2" fill="#ffffff"/>
            <!-- Scalloped postage perforations -->
            <circle cx="10" cy="2" r="2.6" fill="#000"/><circle cx="19" cy="2" r="2.6" fill="#000"/><circle cx="28" cy="2" r="2.6" fill="#000"/><circle cx="37" cy="2" r="2.6" fill="#000"/><circle cx="46" cy="2" r="2.6" fill="#000"/>
            <circle cx="10" cy="62" r="2.6" fill="#000"/><circle cx="19" cy="62" r="2.6" fill="#000"/><circle cx="28" cy="62" r="2.6" fill="#000"/><circle cx="37" cy="62" r="2.6" fill="#000"/><circle cx="46" cy="62" r="2.6" fill="#000"/>
            <circle cx="2" cy="11" r="2.6" fill="#000"/><circle cx="2" cy="21" r="2.6" fill="#000"/><circle cx="2" cy="32" r="2.6" fill="#000"/><circle cx="2" cy="43" r="2.6" fill="#000"/><circle cx="2" cy="53" r="2.6" fill="#000"/>
            <circle cx="54" cy="11" r="2.6" fill="#000"/><circle cx="54" cy="21" r="2.6" fill="#000"/><circle cx="54" cy="32" r="2.6" fill="#000"/><circle cx="54" cy="43" r="2.6" fill="#000"/><circle cx="54" cy="53" r="2.6" fill="#000"/>
          </mask>
        </defs>
        <g mask="url(#${id})">
          <rect x="2" y="2" width="52" height="60" fill="#fffdf6"/>
          ${art}
        </g>
        <rect x="7" y="7" width="42" height="50" rx="2" fill="none" stroke="#cbd5e1" stroke-width="0.9"/>
      </svg>
    `;
  };

  // 1. Perforated postage-stamp mat around .m3h-win inside .m3h-stage
  const stage = document.querySelector('.m3h-stage');
  if (stage) {
    const mat = el('div', 'nx14-stamp-mat');
    mat.appendChild(el('span', 'nx14-teeth-h nx14-teeth-top'));
    mat.appendChild(el('span', 'nx14-teeth-h nx14-teeth-bot'));
    mat.appendChild(el('span', 'nx14-teeth-v nx14-teeth-left'));
    mat.appendChild(el('span', 'nx14-teeth-v nx14-teeth-right'));
    stage.insertBefore(mat, stage.firstChild);
  }

  // 2. Postcard inner decorations inside .m3h-win: airmail border, circular rotating postmark "CloudBlue · 25.12", flying mini envelopes
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx14-win-layer');
    layer.appendChild(el('div', 'nx14-win-airmail'));

    // Top-left AIR MAIL tag
    layer.appendChild(el('div', 'nx14-airmail-tag', 'AIR MAIL <span>· NOEL</span>'));

    // Top-right circular postmark "CloudBlue · 25.12" with wavy ink cancellation lines
    layer.appendChild(el('div', 'nx14-postmark', `
      <svg viewBox="0 0 156 102" width="100%" height="100%" xmlns="${SVG_NS}">
        <defs>
          <path id="nx14-pm-top" d="M 71.5,48 A 30.5,30.5 0 1,1 132.5,48"/>
          <path id="nx14-pm-bot" d="M 134,50 A 32,32 0 1,1 70,50"/>
        </defs>
        <!-- Wavy postal cancellation ink lines -->
        <g fill="none" stroke="#b91c1c" stroke-width="1.9" stroke-linecap="round" opacity="0.65">
          <path d="M4 32 Q16 24 28 32 T52 32 T64 32"/>
          <path d="M2 44 Q14 36 26 44 T50 44 T60 44"/>
          <path d="M4 56 Q16 48 28 56 T52 56 T60 56"/>
          <path d="M8 68 Q20 60 32 68 T56 68 T64 68"/>
        </g>
        <!-- Slowly rocking circular postmark stamp -->
        <g class="nx14-postmark-seal">
          <circle cx="102" cy="48" r="45" fill="rgba(255,253,246,0.82)" stroke="#b91c1c" stroke-width="2.4"/>
          <circle cx="102" cy="48" r="40.5" fill="none" stroke="#b91c1c" stroke-width="1.1" stroke-dasharray="3 2.5"/>
          <circle cx="102" cy="48" r="22" fill="none" stroke="#1e3a8a" stroke-width="1.4"/>
          <text font-family="Be Vietnam Pro,sans-serif" font-size="7.6" font-weight="800" fill="#b91c1c" letter-spacing="0.9">
            <textPath href="#nx14-pm-top" startOffset="50%" text-anchor="middle">CLOUDBLUE · 25.12</textPath>
          </text>
          <text font-family="Be Vietnam Pro,sans-serif" font-size="6.4" font-weight="800" fill="#1e3a8a" letter-spacing="0.7">
            <textPath href="#nx14-pm-bot" startOffset="50%" text-anchor="middle">★ MERRY CHRISTMAS ★</textPath>
          </text>
          <text x="102" y="46" text-anchor="middle" font-family="Be Vietnam Pro,sans-serif" font-size="9.5" font-weight="800" fill="#1e3a8a">25.12</text>
          <text x="102" y="57" text-anchor="middle" font-family="Be Vietnam Pro,sans-serif" font-size="7.2" font-weight="800" fill="#b91c1c">NOEL</text>
        </g>
      </svg>
    `));

    // Mini envelopes drifting inside .m3h-win
    const winEnvs = [
      { y: '52px', d: '9.6s', dl: '-2.1s' },
      { y: '76px', d: '11.4s', dl: '-7.2s' }
    ];
    winEnvs.forEach((cfg) => {
      const we = el('div', 'nx14-win-env', envelopeSvg());
      we.style.setProperty('--y', cfg.y);
      we.style.setProperty('--d', cfg.d);
      we.style.setProperty('--dl', cfg.dl);
      layer.appendChild(we);
    });

    // Subtle vintage postcard bottom address lines & "Post Card" caption
    layer.appendChild(el('div', 'nx14-postcard-bot', `
      <svg viewBox="0 0 512 52" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <g opacity="0.65">
          <text x="8" y="34" font-family="Be Vietnam Pro,sans-serif" font-size="11" font-style="italic" font-weight="700" fill="#1e3a8a">Postcard · Giáng Sinh 25.12</text>
          <line x1="8" y1="42" x2="185" y2="42" stroke="#1e3a8a" stroke-width="1.2" stroke-dasharray="4 3"/>
          <line x1="330" y1="22" x2="504" y2="22" stroke="#b91c1c" stroke-width="1.2" stroke-dasharray="3 3"/>
          <line x1="330" y1="33" x2="504" y2="33" stroke="#1e3a8a" stroke-width="1.2" stroke-dasharray="3 3"/>
          <line x1="330" y1="44" x2="460" y2="44" stroke="#1e3a8a" stroke-width="1.2" stroke-dasharray="3 3"/>
        </g>
      </svg>
    `));

    win.appendChild(layer);
  }

  // 3. Flying envelopes gliding across the top of section.hero.m3h (appendChild preserves .hero>div:first-child grid slot)
  const hero = document.querySelector('section.hero.m3h');
  if (hero) {
    const sky = el('div', 'nx14-hero-sky');
    const flights = [
      { y: '8px',  w: '58px', h: '40px', d: '10.4s', dl: '-0.8s', bdl: '0s' },
      { y: '28px', w: '48px', h: '33px', d: '12.0s', dl: '-5.4s', bdl: '-0.8s', mobHide: true },
      { y: '14px', w: '44px', h: '30px', d: '9.6s',  dl: '-7.6s', bdl: '-1.4s' }
    ];
    flights.forEach((f) => {
      const env = el('div', 'nx14-fly-env' + (f.mobHide ? ' nx14-mob-hide' : ''), envelopeSvg());
      env.style.setProperty('--y', f.y);
      env.style.setProperty('--w', f.w);
      env.style.setProperty('--h', f.h);
      env.style.setProperty('--d', f.d);
      env.style.setProperty('--dl', f.dl);
      env.style.setProperty('--bdl', f.bdl);
      sky.appendChild(env);
    });
    hero.appendChild(sky);
  }

  // 4. Shop background postmark watermark + compact mini stamp icon beside #cat-title
  const shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nx14-shop-bg'), shop.firstChild);
  }
  const catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nx14-cat-stamp', miniStampSvg(true, 'title')));
  }

  // 5. Product cards: slow-running red-white-blue airmail border + perforated pine/bell stamp at corner
  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    card.appendChild(el('div', 'nx14-airmail-rim'));
    const stamp = el('div', 'nx14-card-stamp', miniStampSvg(idx % 2 === 0, idx));
    stamp.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
    card.appendChild(stamp);
  });
})();
