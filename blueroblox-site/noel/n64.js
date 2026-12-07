(function () {
  if (document.documentElement.classList.contains('nn64')) return;
  document.documentElement.classList.add('nn64');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function giantTreeSvg() {
    return (
      '<svg viewBox="0 0 220 388" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn64-pine" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#22c55e"/><stop offset="35%" stop-color="#166534"/><stop offset="100%" stop-color="#0d3d20"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn64-starg" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="1"/>' +
      '<stop offset="40%" stop-color="#fde047" stop-opacity="0.72"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn64-baub-r" cx="35%" cy="30%" r="65%">' +
      '<stop offset="0%" stop-color="#fca5a5"/><stop offset="45%" stop-color="#e11d2e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn64-baub-g" cx="35%" cy="30%" r="65%">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="48%" stop-color="#f5b400"/><stop offset="100%" stop-color="#92400e"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Tree trunk -->' +
      '<rect x="108" y="328" width="32" height="56" rx="4" fill="#5c2808" stroke="#2e1005" stroke-width="1.5"/>' +
      '<!-- 5 Lush Layered Evergreen Boughs -->' +
      '<path d="M124 224 L14 338 Q70 350 124 340 Q176 350 220 336 Z" fill="url(#nn64-pine)" stroke="#052e16" stroke-width="1.6"/>' +
      '<path d="M124 172 L28 282 Q76 294 124 284 Q172 294 216 280 Z" fill="url(#nn64-pine)" stroke="#052e16" stroke-width="1.6"/>' +
      '<path d="M124 124 L46 226 Q86 236 124 228 Q166 236 206 224 Z" fill="url(#nn64-pine)" stroke="#052e16" stroke-width="1.6"/>' +
      '<path d="M124 80 L64 168 Q94 178 124 170 Q156 178 190 166 Z" fill="url(#nn64-pine)" stroke="#052e16" stroke-width="1.5"/>' +
      '<path d="M124 46 L86 114 Q106 122 124 116 Q146 122 168 112 Z" fill="url(#nn64-pine)" stroke="#052e16" stroke-width="1.5"/>' +
      '<!-- Snow tips on branches -->' +
      '<path d="M22 330 Q44 338 66 332 M176 332 Q196 338 214 330 M38 274 Q58 280 78 274 M54 218 Q74 224 94 218 M72 162 Q88 168 104 162" fill="none" stroke="#e0f2fe" stroke-width="3.2" stroke-linecap="round" opacity="0.72"/>' +
      '<!-- Spiraling Gold Garland & Twinkling LED String Lights -->' +
      '<path d="M94 98 Q126 116 164 106 M72 152 Q124 182 186 158 M52 212 Q122 248 202 214 M32 272 Q120 314 212 272" fill="none" stroke="#fde68a" stroke-width="2.4" opacity="0.88"/>' +
      '<g class="nn64-led-a">' +
      '<circle cx="102" cy="103" r="4" fill="#fde047"/><circle cx="146" cy="109" r="4" fill="#ef4444"/>' +
      '<circle cx="90" cy="164" r="4.2" fill="#38bdf8"/><circle cx="152" cy="168" r="4.2" fill="#fde047"/>' +
      '<circle cx="76" cy="226" r="4.5" fill="#ef4444"/><circle cx="144" cy="232" r="4.5" fill="#fde047"/>' +
      '<circle cx="66" cy="288" r="4.5" fill="#fde047"/><circle cx="142" cy="294" r="4.5" fill="#ef4444"/>' +
      '<circle cx="196" cy="280" r="4.5" fill="#38bdf8"/>' +
      '</g>' +
      '<g class="nn64-led-b">' +
      '<circle cx="124" cy="110" r="4" fill="#ef4444"/><circle cx="122" cy="172" r="4.2" fill="#fde047"/>' +
      '<circle cx="176" cy="160" r="4.2" fill="#ef4444"/><circle cx="110" cy="234" r="4.5" fill="#38bdf8"/>' +
      '<circle cx="182" cy="222" r="4.5" fill="#ef4444"/><circle cx="104" cy="296" r="4.5" fill="#fde047"/>' +
      '<circle cx="172" cy="288" r="4.5" fill="#fde047"/>' +
      '</g>' +
      '<!-- Glossy 3D Red & Gold Baubles -->' +
      '<circle cx="112" cy="86" r="6.5" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="142" cy="134" r="8" fill="url(#nn64-baub-g)"/>' +
      '<circle cx="94" cy="144" r="7.5" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="164" cy="196" r="9" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="122" cy="202" r="8.5" fill="url(#nn64-baub-g)"/>' +
      '<circle cx="78" cy="256" r="9.5" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="156" cy="264" r="9.5" fill="url(#nn64-baub-g)"/>' +
      '<circle cx="192" cy="254" r="8.5" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="124" cy="318" r="10" fill="url(#nn64-baub-r)"/>' +
      '<circle cx="182" cy="318" r="9.5" fill="url(#nn64-baub-g)"/>' +
      '<!-- Radiant Golden Star Topper with Halo Rays (outer translate, inner pulse) -->' +
      '<g transform="translate(124,42)">' +
      '<g class="nn64-star-glow">' +
      '<circle cx="0" cy="0" r="36" fill="url(#nn64-starg)"/>' +
      '<g stroke="#fef08a" stroke-width="1.8" stroke-linecap="round" opacity="0.88">' +
      '<line x1="0" y1="-30" x2="0" y2="-20"/><line x1="0" y1="20" x2="0" y2="30"/>' +
      '<line x1="-30" y1="0" x2="-20" y2="0"/><line x1="20" y1="0" x2="30" y2="0"/>' +
      '<line x1="-21" y1="-21" x2="-14" y2="-14"/><line x1="14" y1="14" x2="21" y2="21"/>' +
      '<line x1="21" y1="-21" x2="14" y2="-14"/><line x1="-14" y1="14" x2="-21" y2="21"/>' +
      '</g>' +
      '<polygon points="0,-20 5.6,-6.5 20,-6 8.6,2.8 12.6,17 0,8.5 -12.6,17 -8.6,2.8 -20,-6 -5.6,-6.5" fill="#fde047" stroke="#b45309" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<circle cx="0" cy="0" r="4.5" fill="#fffbeb"/>' +
      '</g>' +
      '</g>' +
      '</svg>'
    );
  }

  function giftPileSvg() {
    return (
      '<svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn64-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn64-gg" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef08a"/><stop offset="55%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Snowy ground hill -->' +
      '<path d="M0 92 Q180 76 340 90 Q500 102 640 84 L640 112 L0 112 Z" fill="#f0f9ff"/>' +
      '<!-- Left red gift cluster -->' +
      '<g transform="translate(14,36)">' +
      '<rect x="4" y="18" width="64" height="48" rx="5" fill="url(#nn64-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="10" width="70" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="31" y="10" width="10" height="56" fill="url(#nn64-gg)"/>' +
      '<rect x="4" y="36" width="64" height="9" fill="url(#nn64-gg)"/>' +
      '<path d="M36 10 C24 -3 16 5 29 10 M36 10 C48 -3 56 5 43 10" fill="none" stroke="#f5b400" stroke-width="3.2" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(82,56)">' +
      '<rect x="3" y="12" width="48" height="36" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.5"/>' +
      '<rect x="1" y="6" width="52" height="9" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="23" y="6" width="8" height="42" fill="#c8102e"/>' +
      '<rect x="3" y="26" width="48" height="7" fill="#c8102e"/>' +
      '<path d="M27 6 C18 -2 12 4 21 6 M27 6 C36 -2 42 4 33 6" fill="none" stroke="#fde047" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- Right rich pile under the giant tree -->' +
      '<g transform="translate(426,48)">' +
      '<rect x="3" y="14" width="54" height="42" rx="4.5" fill="#15803d" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="58" height="9" rx="3" fill="#16a34a" stroke="#14532d" stroke-width="1.5"/>' +
      '<rect x="26" y="8" width="8" height="48" fill="#ef4444"/>' +
      '<rect x="3" y="30" width="54" height="7" fill="#ef4444"/>' +
      '<path d="M30 8 C20 -2 14 4 24 8 M30 8 C40 -2 46 4 36 8" fill="none" stroke="#fde047" stroke-width="2.8" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(482,28)">' +
      '<rect x="4" y="20" width="76" height="58" rx="5.5" fill="url(#nn64-gr)" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="1" y="11" width="82" height="13" rx="4" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="37" y="11" width="11" height="67" fill="url(#nn64-gg)"/>' +
      '<rect x="4" y="42" width="76" height="10" fill="url(#nn64-gg)"/>' +
      '<path d="M42 11 C28 -5 18 5 34 11 M42 11 C56 -5 66 5 50 11" fill="none" stroke="#f5b400" stroke-width="3.6" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(558,52)">' +
      '<rect x="3" y="12" width="52" height="40" rx="4.5" fill="url(#nn64-gg)" stroke="#92400e" stroke-width="1.4"/>' +
      '<rect x="1" y="6" width="56" height="9" rx="3" fill="#fde047" stroke="#92400e" stroke-width="1.4"/>' +
      '<rect x="25" y="6" width="8" height="46" fill="#c8102e"/>' +
      '<rect x="3" y="28" width="52" height="7" fill="#c8102e"/>' +
      '<path d="M29 6 C20 -2 14 4 23 6 M29 6 C38 -2 44 4 35 6" fill="none" stroke="#c8102e" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function topBoughSvg() {
    return (
      '<svg viewBox="0 0 196 84" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn64-tbr" cx="35%" cy="30%" r="65%">' +
      '<stop offset="0%" stop-color="#fca5a5"/><stop offset="50%" stop-color="#e11d2e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</radialGradient></defs>' +
      '<path d="M0 0 L186 0 Q130 34 62 32 Q32 54 0 68 Z" fill="#14532d"/>' +
      '<path d="M0 44 Q42 32 76 18 Q130 22 178 0" fill="none" stroke="#22c55e" stroke-width="4" stroke-dasharray="8 6" opacity="0.6"/>' +
      '<line x1="48" y1="26" x2="48" y2="48" stroke="#fde047" stroke-width="1.8"/>' +
      '<circle cx="48" cy="58" r="13" fill="url(#nn64-tbr)" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<rect x="44" y="43" width="8" height="4" rx="1.5" fill="#fde047"/>' +
      '<line x1="108" y1="16" x2="108" y2="34" stroke="#fde047" stroke-width="1.6"/>' +
      '<circle cx="108" cy="43" r="10.5" fill="#f5b400" stroke="#92400e" stroke-width="1.2"/>' +
      '<circle cx="104" cy="39" r="3" fill="#fef9c3" opacity="0.8"/>' +
      '</svg>'
    );
  }

  function miniTreeSvg(uid) {
    return (
      '<svg viewBox="0 0 40 48" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn64-mt-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#22c55e"/><stop offset="100%" stop-color="#14532d"/>' +
      '</linearGradient></defs>' +
      '<rect x="17" y="38" width="6" height="8" rx="1.5" fill="#78350f"/>' +
      '<polygon points="20,18 5,39 35,39" fill="url(#nn64-mt-' + uid + ')" stroke="#052e16" stroke-width="1.1"/>' +
      '<polygon points="20,9 9,27 31,27" fill="url(#nn64-mt-' + uid + ')" stroke="#052e16" stroke-width="1.1"/>' +
      '<circle cx="16" cy="23" r="2.2" fill="#ef4444"/><circle cx="24" cy="25" r="2.2" fill="#fde047"/>' +
      '<circle cx="14" cy="34" r="2.4" fill="#fde047"/><circle cx="23" cy="33" r="2.4" fill="#ef4444"/>' +
      '<polygon points="20,1 21.8,5.8 27,6 22.8,9 24.2,14 20,11 15.8,14 17.2,9 13,6 18.2,5.8" fill="#fde047" stroke="#b45309" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn64-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn64-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="3" y="10" width="32" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="10" width="6" height="26" fill="#fde047"/>' +
      '<rect x="5" y="23" width="28" height="4.5" fill="#fde047"/>' +
      '<path d="M19 10 C12 2 7 7 14 10 M19 10 C26 2 31 7 24 10" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn64-win-layer');
    [
      [18, 22, 28, 'rgba(253, 224, 71, 0.56)', 3.6, -0.3],
      [34, 12, 24, 'rgba(239, 68, 68, 0.55)', 4.2, -1.4],
      [52, 16, 26, 'rgba(253, 224, 71, 0.52)', 3.8, -0.9],
      [64, 8, 20, 'rgba(239, 68, 68, 0.48)', 3.4, -0.2],
      [12, 58, 26, 'rgba(239, 68, 68, 0.48)', 4.0, -2.1],
      [26, 78, 22, 'rgba(253, 224, 71, 0.5)', 3.5, -1.2],
      [44, 82, 24, 'rgba(56, 189, 248, 0.44)', 4.4, -0.6]
    ].forEach(function (b, i) {
      var d = el('span', 'nn64-bokeh' + (i >= 4 ? ' nn64-mob-hide' : ''));
      d.style.left = b[0] + '%';
      d.style.top = b[1] + '%';
      d.style.width = b[2] + 'px';
      d.style.height = b[2] + 'px';
      d.style.background = b[3];
      d.style.setProperty('--d', b[4] + 's');
      d.style.setProperty('--dl', b[5] + 's');
      layer.appendChild(d);
    });
    layer.appendChild(el('div', 'nn64-top-bough', topBoughSvg()));
    layer.appendChild(el('div', 'nn64-giant-tree', giantTreeSvg()));
    layer.appendChild(el('div', 'nn64-gift-pile', giftPileSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleTree = el('span', 'nn64-title-tree', miniTreeSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleTree.parentNode !== ct) ct.appendChild(titleTree);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn64-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn64) return;
      card.dataset.nn64 = '1';
      card.appendChild(el('div', 'nn64-card-tree', miniTreeSvg('c' + idx)));
      card.appendChild(el('div', 'nn64-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
