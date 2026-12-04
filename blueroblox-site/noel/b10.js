(() => {
  if (document.documentElement.classList.contains('nx10')) return;
  document.documentElement.classList.add('nx10');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  };

  // Compute countdown once from new Date()
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth();
  const d = now.getDate();
  const todayUtc = Date.UTC(y, m, d);
  let xmasUtc = Date.UTC(y, 11, 25);
  if (todayUtc > xmasUtc) xmasUtc = Date.UTC(y + 1, 11, 25);
  const daysLeft = Math.max(0, Math.round((xmasUtc - todayUtc) / 86400000));
  const openedUpTo = m === 11 ? Math.min(24, Math.max(1, d)) : 4;

  // Mini SVG gift icons for opened Advent doors
  const giftIcons = [
    `<svg width="18" height="18" viewBox="0 0 20 20" xmlns="${SVG_NS}"><rect x="3" y="8" width="14" height="10" rx="2" fill="#ef4444"/><rect x="2" y="5.5" width="16" height="3.5" rx="1" fill="#dc2626"/><rect x="8.8" y="5.5" width="2.4" height="12.5" fill="#fde047"/><path d="M10 5.5 C7.5 2 4.5 3.5 6.5 5.5 M10 5.5 C12.5 2 15.5 3.5 13.5 5.5" fill="none" stroke="#f59e0b" stroke-width="1.6"/></svg>`,
    `<svg width="18" height="18" viewBox="0 0 20 20" xmlns="${SVG_NS}"><rect x="3" y="8" width="14" height="10" rx="2" fill="#16a34a"/><rect x="2" y="5.5" width="16" height="3.5" rx="1" fill="#15803d"/><rect x="8.8" y="5.5" width="2.4" height="12.5" fill="#fef08a"/><circle cx="10" cy="4.8" r="2.2" fill="#ef4444"/></svg>`,
    `<svg width="18" height="18" viewBox="0 0 20 20" xmlns="${SVG_NS}"><rect x="3" y="8" width="14" height="10" rx="2" fill="#2563eb"/><rect x="2" y="5.5" width="16" height="3.5" rx="1" fill="#1d4ed8"/><rect x="8.8" y="5.5" width="2.4" height="12.5" fill="#fde047"/><circle cx="8" cy="4.6" r="1.8" fill="#fde047"/><circle cx="12" cy="4.6" r="1.8" fill="#fde047"/></svg>`,
    `<svg width="18" height="18" viewBox="0 0 20 20" xmlns="${SVG_NS}"><rect x="3" y="8" width="14" height="10" rx="2" fill="#dc2626"/><rect x="2" y="5.5" width="16" height="3.5" rx="1" fill="#b91c1c"/><rect x="8.8" y="5.5" width="2.4" height="12.5" fill="#ffffff"/><polygon points="10,1.5 11.2,4.2 14,4.4 11.8,6 12.5,8.6 10,7.2 7.5,8.6 8.2,6 6,4.4 8.8,4.2" fill="#fde047"/></svg>`
  ];

  // 1. 24-day Advent Calendar bar directly below header.top
  const header = document.querySelector('header.top');
  if (header) {
    const cal = el('div', 'nx10-cal');
    const head = el(
      'div',
      'nx10-cal-head',
      `<span>Lịch Mở Quà Giáng Sinh · 24 Ngày Đếm Ngược</span>` +
      `<span class="nx10-cal-sub">Đã mở ${openedUpTo}/24 ô · Hôm nay ngày ${openedUpTo}/12</span>`
    );
    const grid = el('div', 'nx10-cal-grid');
    for (let day = 1; day <= 24; day++) {
      const isOpen = day <= openedUpTo;
      const isToday = day === openedUpTo;
      const cls = ['nx10-day', 'nx10-c' + ((day - 1) % 4)];
      if (isOpen) cls.push('nx10-open');
      if (isToday) cls.push('nx10-today');
      const tile = el(
        'div',
        cls.join(' '),
        isOpen
          ? `<span class="nx10-num">${day}</span>${giftIcons[(day - 1) % giftIcons.length]}`
          : `<span>${day}</span>`
      );
      grid.appendChild(tile);
    }
    cal.appendChild(head);
    cal.appendChild(grid);
    header.insertAdjacentElement('afterend', cal);
  }

  // 2. Countdown chip attached right beside/above H1 (#h-title)
  const hTitle = document.getElementById('h-title');
  if (hTitle && hTitle.parentElement) {
    const label = daysLeft === 0
      ? 'Chúc Mừng Giáng Sinh 🎄'
      : `Còn ${daysLeft} ngày tới Noel 🎄`;
    const chip = el('div', 'nx10-chip', `<span>${label}</span>`);
    hTitle.parentElement.insertBefore(chip, hTitle);
  }

  // 3. Hero window (.m3h-win) festive ribbon border & stacked mini gifts in bottom corners (behind .m3h-logo)
  const win = document.querySelector('.m3h-win');
  if (win) {
    const layer = el('div', 'nx10-win-layer');
    layer.appendChild(el('div', 'nx10-win-ribbon', `
      <svg viewBox="0 0 540 36" preserveAspectRatio="none" width="100%" height="100%" xmlns="${SVG_NS}">
        <path d="M0 10 Q90 28 180 12 Q270 28 360 12 Q450 28 540 10" fill="none" stroke="#dc2626" stroke-width="3.5" opacity="0.85"/>
        <path d="M0 13 Q90 31 180 15 Q270 31 360 15 Q450 31 540 13" fill="none" stroke="#fde047" stroke-width="1.6" stroke-dasharray="6 5"/>
      </svg>
    `));
    layer.appendChild(el('div', 'nx10-win-gifts', `
      <svg viewBox="0 0 540 82" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="${SVG_NS}">
        <g transform="translate(16,24)">
          <rect x="0" y="14" width="38" height="36" rx="4" fill="#dc2626" stroke="#991b1b" stroke-width="1.5"/>
          <rect x="-2" y="10" width="42" height="9" rx="2.5" fill="#ef4444" stroke="#991b1b" stroke-width="1.5"/>
          <rect x="16" y="10" width="6" height="40" fill="#fde047"/>
          <path d="M19 10 C11 0 5 6 12 10 M19 10 C27 0 33 6 26 10" fill="none" stroke="#f59e0b" stroke-width="3" stroke-linecap="round"/>
          <rect x="34" y="26" width="28" height="24" rx="3.5" fill="#16a34a" stroke="#166534" stroke-width="1.4"/>
          <rect x="45" y="26" width="5" height="24" fill="#ffffff"/>
        </g>
        <g transform="translate(460,26)">
          <rect x="18" y="12" width="38" height="36" rx="4" fill="#2563eb" stroke="#1e40af" stroke-width="1.5"/>
          <rect x="16" y="8" width="42" height="9" rx="2.5" fill="#3b82f6" stroke="#1e40af" stroke-width="1.5"/>
          <rect x="34" y="8" width="6" height="40" fill="#fde047"/>
          <path d="M37 8 C29 -2 23 4 30 8 M37 8 C45 -2 51 4 44 8" fill="none" stroke="#f59e0b" stroke-width="3" stroke-linecap="round"/>
          <rect x="-4" y="24" width="26" height="24" rx="3.5" fill="#f59e0b" stroke="#b45309" stroke-width="1.4"/>
          <rect x="6.5" y="24" width="5" height="24" fill="#dc2626"/>
        </g>
      </svg>
    `));
    win.appendChild(layer);
  }

  // 4. Product cards: bow around span.hot + bouncing gift-box lid on top edge
  const bowColors = [
    ['#ef4444', '#b91c1c', '#fde047'],
    ['#7c3aed', '#5b21b6', '#fde047'],
    ['#0d9488', '#115e59', '#fef08a'],
    ['#d97706', '#92400e', '#fef08a']
  ];

  document.querySelectorAll('article.m3-row').forEach((card, idx) => {
    const dl = (-idx * 0.55).toFixed(2) + 's';

    // Bouncing gift box lid
    const lid = el('div', 'nx10-lid');
    lid.style.setProperty('--dl', dl);
    card.appendChild(lid);

    // Tiny peeking golden star
    const star = el('span', 'nx10-peek-star', `
      <svg width="16" height="16" viewBox="0 0 18 18" xmlns="${SVG_NS}">
        <path d="M9 1 L11 7 L17 9 L11 11 L9 17 L7 11 L1 9 L7 7 Z" fill="#f59e0b" stroke="#fff" stroke-width="0.9"/>
      </svg>
    `);
    star.style.setProperty('--dl', dl);
    card.appendChild(star);

    // Ribbon bow framing span.hot inside .thumb
    const thumb = card.querySelector('.thumb');
    if (thumb) {
      const [c1, c2, trim] = bowColors[idx % bowColors.length];
      const bow = el('div', 'nx10-bow', `
        <svg viewBox="0 0 120 58" width="100%" height="100%" xmlns="${SVG_NS}">
          <!-- Trailing tails -->
          <path d="M46 30 L28 53 L38 48 L43 56 L55 34 Z" fill="${c2}"/>
          <path d="M74 30 L92 53 L82 48 L77 56 L65 34 Z" fill="${c2}"/>
          <!-- Left bow loop -->
          <path d="M54 27 C34 4 8 10 14 27 C19 41 42 38 54 31 Z" fill="${c1}" stroke="${trim}" stroke-width="2"/>
          <path d="M50 27 C36 16 24 19 25 26" fill="none" stroke="${c2}" stroke-width="2.2" stroke-linecap="round"/>
          <!-- Right bow loop -->
          <path d="M66 27 C86 4 112 10 106 27 C101 41 78 38 66 31 Z" fill="${c1}" stroke="${trim}" stroke-width="2"/>
          <path d="M70 27 C84 16 96 19 95 26" fill="none" stroke="${c2}" stroke-width="2.2" stroke-linecap="round"/>
        </svg>
      `);
      bow.style.setProperty('--dl', dl);
      thumb.insertBefore(bow, thumb.firstChild);
    }
  });
})();
