(function () {
  if (document.documentElement.classList.contains('nn47')) return;
  document.documentElement.classList.add('nn47');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function cardGiftTagSvg(uid, goldMode) {
    var bg = goldMode ? '#fef08a' : '#c8102e';
    var bd = goldMode ? '#c8102e' : '#fde68a';
    var ic = goldMode ? '#c8102e' : '#fde68a';
    return (
      '<svg viewBox="0 0 42 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<line x1="21" y1="0" x2="21" y2="14" stroke="#f5b400" stroke-width="2"/>' +
      '<path d="M13 14 L29 14 L36 24 L36 50 C36 53 33 55 30 55 L12 55 C9 55 6 53 6 50 L6 24 Z" fill="' + bg + '" stroke="' + bd + '" stroke-width="1.8" stroke-linejoin="round"/>' +
      '<circle cx="21" cy="20" r="2.8" fill="#ffffff" stroke="#b45309" stroke-width="1"/>' +
      '<rect x="14" y="33" width="14" height="12" rx="2" fill="' + ic + '"/>' +
      '<rect x="19.8" y="33" width="2.4" height="12" fill="' + bg + '"/>' +
      '<rect x="14" y="37.8" width="14" height="2.4" fill="' + bg + '"/>' +
      '</svg>'
    );
  }

  function miniBannerEmblemSvg() {
    return (
      '<svg viewBox="0 0 44 38" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M4 22 L12 14 L32 14 L40 22 L35 28 L38 33 L28 29 L16 29 L6 33 L9 28 Z" fill="#c8102e" stroke="#fde68a" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<path d="M22 14 C14 3 7 8 15 14 Z M22 14 C30 3 37 8 29 14 Z" fill="#ef4444" stroke="#fde68a" stroke-width="1.2"/>' +
      '<circle cx="22" cy="14" r="3" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Grand Curved Red Silk "Merry Christmas" Banner with swallowtail ends & dangling gift tags across top of hero
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var banner = el('div', 'nn47-hero-banner',
      '<svg viewBox="0 0 940 96" preserveAspectRatio="xMidYMin meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn47-silk" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#8b0d1f"/><stop offset="22%" stop-color="#c8102e"/><stop offset="50%" stop-color="#e11d2e"/><stop offset="78%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn47-gold" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#fffbeb"/><stop offset="50%" stop-color="#fde047"/><stop offset="100%" stop-color="#d97706"/>' +
      '</linearGradient>' +
      '<path id="nn47-arc" d="M210 47 Q470 21 730 47"/>' +
      '</defs>' +

      '<!-- Dangling Red & Gold Gift Tags suspended from curved banner -->' +
      '<g class="nn47-dangle-tag" style="--d:3.6s;--dl:-0.2s">' +
      '<line x1="226" y1="46" x2="226" y2="62" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M218 62 L234 62 L238 69 L238 89 C238 91 236 93 234 93 L218 93 C216 93 214 91 214 89 L214 69 Z" fill="#c8102e" stroke="#fde68a" stroke-width="1.5"/>' +
      '<circle cx="226" cy="67" r="2" fill="#fde047"/><rect x="221" y="75" width="10" height="9" rx="1.2" fill="#fde047"/><rect x="225" y="75" width="2" height="9" fill="#c8102e"/>' +
      '</g>' +
      '<g class="nn47-dangle-tag" style="--d:4.1s;--dl:-1.1s">' +
      '<line x1="346" y1="38" x2="346" y2="56" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M338 56 L354 56 L358 63 L358 83 C358 85 356 87 354 87 L338 87 C336 87 334 85 334 83 L334 63 Z" fill="#fef08a" stroke="#c8102e" stroke-width="1.5"/>' +
      '<circle cx="346" cy="61" r="2" fill="#c8102e"/><path d="M346 68 L348 73 L353 74.5 L348 76 L346 81 L344 76 L339 74.5 L344 73 Z" fill="#c8102e"/>' +
      '</g>' +
      '<g class="nn47-dangle-tag" style="--d:3.9s;--dl:-0.7s">' +
      '<line x1="594" y1="38" x2="594" y2="56" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M586 56 L602 56 L606 63 L606 83 C606 85 604 87 602 87 L586 87 C584 87 582 85 582 83 L582 63 Z" fill="#fef08a" stroke="#c8102e" stroke-width="1.5"/>' +
      '<circle cx="594" cy="61" r="2" fill="#c8102e"/><path d="M594 68 L596 73 L601 74.5 L596 76 L594 81 L592 76 L587 74.5 L592 73 Z" fill="#c8102e"/>' +
      '</g>' +
      '<g class="nn47-dangle-tag" style="--d:3.7s;--dl:-1.6s">' +
      '<line x1="714" y1="46" x2="714" y2="62" stroke="#f5b400" stroke-width="1.8"/>' +
      '<path d="M706 62 L722 62 L726 69 L726 89 C726 91 724 93 722 93 L706 93 C704 93 702 91 702 89 L702 69 Z" fill="#c8102e" stroke="#fde68a" stroke-width="1.5"/>' +
      '<circle cx="714" cy="67" r="2" fill="#fde047"/><rect x="709" y="75" width="10" height="9" rx="1.2" fill="#fde047"/><rect x="713" y="75" width="2" height="9" fill="#c8102e"/>' +
      '</g>' +

      '<!-- Left & Right Swallowtail Split Ribbon Ends (back folded layer) -->' +
      '<path d="M180 42 L86 58 L108 42 L76 28 L178 22 Z" fill="#8b0d1f" stroke="#fde68a" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M760 42 L854 58 L832 42 L864 28 L762 22 Z" fill="#8b0d1f" stroke="#fde68a" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<!-- Fold shadows behind main arch -->' +
      '<polygon points="178,22 198,52 178,56" fill="#580716"/>' +
      '<polygon points="762,22 742,52 762,56" fill="#580716"/>' +

      '<!-- Main Curved Red Silk Banner Body -->' +
      '<path d="M174 22 Q470 -4 766 22 L758 60 Q470 34 182 60 Z" fill="url(#nn47-silk)" stroke="#fde68a" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<path d="M184 27 Q470 3 756 27" fill="none" stroke="#fef08a" stroke-width="1.2" stroke-dasharray="8 6" opacity="0.85"/>' +
      '<path d="M188 53 Q470 29 752 53" fill="none" stroke="#fef08a" stroke-width="1.2" stroke-dasharray="8 6" opacity="0.85"/>' +

      '<!-- Holly accents at both corners of the curved banner -->' +
      '<g transform="translate(184,32)">' +
      '<path d="M0 0 C-10 -8 -18 -4 -18 4 C-10 4 -6 8 0 4 Z" fill="#15803d"/><path d="M0 0 C10 -8 18 -4 18 4 C10 4 6 8 0 4 Z" fill="#166534"/>' +
      '<circle cx="0" cy="1" r="4" fill="#ef4444" stroke="#fde68a" stroke-width="0.9"/><circle cx="-5" cy="5" r="3" fill="#c8102e"/><circle cx="5" cy="5" r="3" fill="#dc2626"/>' +
      '</g>' +
      '<g transform="translate(756,32)">' +
      '<path d="M0 0 C-10 -8 -18 -4 -18 4 C-10 4 -6 8 0 4 Z" fill="#15803d"/><path d="M0 0 C10 -8 18 -4 18 4 C10 4 6 8 0 4 Z" fill="#166534"/>' +
      '<circle cx="0" cy="1" r="4" fill="#ef4444" stroke="#fde68a" stroke-width="0.9"/><circle cx="-5" cy="5" r="3" fill="#c8102e"/><circle cx="5" cy="5" r="3" fill="#dc2626"/>' +
      '</g>' +

      '<!-- Golden SVG Text Curved Along Banner -->' +
      '<text font-family="Georgia, serif" font-size="27" font-weight="700" fill="url(#nn47-gold)" stroke="#7f1d1d" stroke-width="0.7" letter-spacing="2.2">' +
      '<textPath href="#nn47-arc" startOffset="50%" text-anchor="middle">★ Merry Christmas ★</textPath>' +
      '</text>' +
      '</svg>'
    );
    hero.appendChild(banner);
  }

  // 2. Hero sky window (.m3h-win): crimson silk swag with hanging gift tags & corner gift boxes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn47-win-layer');
    layer.appendChild(el('div', 'nn47-win-swag',
      '<svg viewBox="0 0 600 94" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L600 0 L600 22 Q450 54 300 24 Q150 54 0 22 Z" fill="#c8102e" opacity="0.92"/>' +
      '<path d="M0 22 Q150 54 300 24 Q450 54 600 22" fill="none" stroke="#fde68a" stroke-width="2.6"/>' +
      '<g class="nn47-dangle-tag" style="--d:3.5s;--dl:-0.4s"><line x1="120" y1="36" x2="120" y2="54" stroke="#f5b400" stroke-width="1.8"/><rect x="110" y="54" width="20" height="24" rx="4" fill="#c8102e" stroke="#fde68a" stroke-width="1.5"/><circle cx="120" cy="66" r="4" fill="#fde047"/></g>' +
      '<g class="nn47-dangle-tag" style="--d:3.9s;--dl:-1.2s"><line x1="480" y1="36" x2="480" y2="54" stroke="#f5b400" stroke-width="1.8"/><rect x="470" y="54" width="20" height="24" rx="4" fill="#fef08a" stroke="#c8102e" stroke-width="1.5"/><circle cx="480" cy="66" r="4" fill="#c8102e"/></g>' +
      '</svg>'
    ));
    layer.appendChild(el('div', 'nn47-win-gifts',
      '<svg viewBox="0 0 130 78" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="64" y="22" width="54" height="46" rx="4" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="61" y="15" width="60" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="87" y="15" width="9" height="53" fill="#fde047"/><rect x="64" y="40" width="54" height="7" fill="#fde047"/>' +
      '<path d="M91.5 15 C81 4 74 10 85 15 Z M91.5 15 C102 4 109 10 98 15 Z" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<rect x="12" y="34" width="44" height="34" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.4"/>' +
      '<rect x="9" y="28" width="50" height="9" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="30" y="28" width="8" height="40" fill="#c8102e"/><rect x="12" y="47" width="44" height="6" fill="#c8102e"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. #cat-title mini ribbon bow + MutationObserver
  var titleRib = el('span', 'nn47-title-rib', miniBannerEmblemSvg());
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleRib.parentNode !== ct) ct.appendChild(titleRib);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section red ribbon banner accent
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn47-shop-layer');
    sl.appendChild(el('div', 'nn47-shop-banner',
      '<svg viewBox="0 0 620 60" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><path id="nn47-sarc" d="M120 34 Q310 14 500 34"/></defs>' +
      '<path d="M90 14 Q310 -4 530 14 L524 44 Q310 26 96 44 Z" fill="#c8102e" stroke="#fde68a" stroke-width="2" stroke-linejoin="round"/>' +
      '<path d="M92 26 L36 38 L52 26 L32 16 L94 14 Z" fill="#8b0d1f" stroke="#fde68a" stroke-width="1.4"/>' +
      '<path d="M528 26 L584 38 L568 26 L588 16 L526 14 Z" fill="#8b0d1f" stroke="#fde68a" stroke-width="1.4"/>' +
      '<text font-family="Georgia, serif" font-size="18" font-weight="700" fill="#fde047" letter-spacing="1.8">' +
      '<textPath href="#nn47-sarc" startOffset="50%" text-anchor="middle">★ Merry Christmas ★</textPath></text>' +
      '</svg>'
    ));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): dangling red/gold gift tags
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn47) return;
      card.dataset.nn47 = '1';
      var t = el('div', 'nn47-card-tag', cardGiftTagSvg('c' + idx, idx % 2 === 1));
      t.style.setProperty('--dl', (-idx * 0.65).toFixed(2) + 's');
      card.appendChild(t);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
