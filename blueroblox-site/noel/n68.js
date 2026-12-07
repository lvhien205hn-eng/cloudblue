(function () {
  if (document.documentElement.classList.contains('nn68')) return;
  document.documentElement.classList.add('nn68');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function topWindowSvg() {
    return (
      '<svg viewBox="0 0 640 108" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn68-wsky" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#0b1e47"/><stop offset="65%" stop-color="#1e40af"/><stop offset="100%" stop-color="#fde68a"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn68-curt" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#e11d2e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Warm glowing frosted window behind the table -->' +
      '<rect x="130" y="10" width="380" height="86" rx="8" fill="url(#nn68-wsky)" stroke="#78350f" stroke-width="6"/>' +
      '<line x1="320" y1="10" x2="320" y2="96" stroke="#78350f" stroke-width="5"/>' +
      '<line x1="130" y1="54" x2="510" y2="54" stroke="#78350f" stroke-width="4"/>' +
      '<circle cx="215" cy="34" r="2.2" fill="#fef08a"/><circle cx="272" cy="26" r="1.8" fill="#ffffff"/>' +
      '<circle cx="424" cy="30" r="11" fill="#fef08a" opacity="0.92"/>' +
      '<!-- Red festive scalloped valance + hanging peppermint swirls -->' +
      '<path d="M0 0 L640 0 L640 24 Q580 42 520 22 Q450 42 380 22 Q320 42 260 22 Q190 42 120 22 Q60 42 0 24 Z" fill="url(#nn68-curt)" stroke="#fde68a" stroke-width="1.8"/>' +
      '<!-- Hanging red-white peppermint ornaments on left & right -->' +
      '<line x1="68" y1="26" x2="68" y2="56" stroke="#fde68a" stroke-width="2"/>' +
      '<circle cx="68" cy="68" r="13" fill="#ffffff" stroke="#c8102e" stroke-width="2"/>' +
      '<path d="M68 55 A13 13 0 0 1 81 68 L68 68 Z M68 81 A13 13 0 0 1 55 68 L68 68 Z" fill="#e11d2e"/>' +
      '<line x1="572" y1="26" x2="572" y2="56" stroke="#fde68a" stroke-width="2"/>' +
      '<circle cx="572" cy="68" r="13" fill="#ffffff" stroke="#c8102e" stroke-width="2"/>' +
      '<path d="M572 55 A13 13 0 0 1 585 68 L572 68 Z M572 81 A13 13 0 0 1 559 68 L572 68 Z" fill="#e11d2e"/>' +
      '</svg>'
    );
  }

  function gingerManGroup(x, y, s, rot) {
    return (
      '<g transform="translate(' + x + ',' + y + ') rotate(' + rot + ') scale(' + s + ')">' +
      '<circle cx="20" cy="14" r="11" fill="#b45309" stroke="#78350f" stroke-width="1.5"/>' +
      '<path d="M8 25 L32 25 C37 25 38 33 32 34 L27 34 L31 50 C32 54 25 56 23 51 L20 43 L17 51 C15 56 8 54 9 50 L13 34 L8 34 C2 33 3 25 8 25 Z" fill="#b45309" stroke="#78350f" stroke-width="1.5" stroke-linejoin="round"/>' +
      '<!-- White icing cuffs & smile -->' +
      '<circle cx="16" cy="12" r="1.8" fill="#ffffff"/><circle cx="24" cy="12" r="1.8" fill="#ffffff"/>' +
      '<path d="M15 17 Q20 22 25 17" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M7 29 L11 29 M29 29 L33 29" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>' +
      '<!-- Cute red & green gumdrop buttons + tiny bow tie -->' +
      '<path d="M20 25 L15 22 L15 28 Z M20 25 L25 22 L25 28 Z" fill="#e11d2e"/>' +
      '<circle cx="20" cy="32" r="2.4" fill="#ef4444"/><circle cx="20" cy="39" r="2.4" fill="#22c55e"/>' +
      '</g>'
    );
  }

  function treatTableSvg() {
    return (
      '<svg viewBox="0 0 640 122" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn68-tbl" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#92400e"/><stop offset="40%" stop-color="#78350f"/><stop offset="100%" stop-color="#451a03"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn68-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Warm Wooden Table Surface -->' +
      '<rect x="0" y="92" width="640" height="30" fill="url(#nn68-tbl)"/>' +
      '<line x1="0" y1="93" x2="640" y2="93" stroke="#d97706" stroke-width="2" opacity="0.65"/>' +
      '<!-- Frosted Gingerbread House on left of table -->' +
      '<g transform="translate(46,16)">' +
      '<rect x="14" y="34" width="90" height="50" rx="3" fill="#b45309" stroke="#78350f" stroke-width="1.8"/>' +
      '<polygon points="4,36 59,2 114,36" fill="#92400e" stroke="#78350f" stroke-width="1.8"/>' +
      '<!-- Thick white icing roof & scalloped snow eaves -->' +
      '<path d="M2 36 L59 1 L116 36 Q102 44 90 36 Q78 44 66 36 Q59 44 50 36 Q38 44 26 36 Q14 44 2 36 Z" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>' +
      '<!-- Candy dots on roof -->' +
      '<circle cx="42" cy="18" r="3.2" fill="#ef4444"/><circle cx="59" cy="12" r="3.4" fill="#22c55e"/><circle cx="76" cy="18" r="3.2" fill="#ef4444"/>' +
      '<circle cx="30" cy="27" r="3" fill="#fde047"/><circle cx="88" cy="27" r="3" fill="#fde047"/>' +
      '<!-- Warm glowing candy windows & arched icing door -->' +
      '<rect x="22" y="48" width="18" height="18" rx="3" fill="#fef08a" stroke="#ffffff" stroke-width="2"/>' +
      '<rect x="78" y="48" width="18" height="18" rx="3" fill="#fef08a" stroke="#ffffff" stroke-width="2"/>' +
      '<path d="M48 84 L48 56 C48 48 70 48 70 56 L70 84 Z" fill="#78350f" stroke="#ffffff" stroke-width="2.4"/>' +
      '<circle cx="64" cy="68" r="2.2" fill="#fde047"/>' +
      '<!-- Mini candy cane pillars -->' +
      '<line x1="15" y1="42" x2="15" y2="83" stroke="#ffffff" stroke-width="4"/>' +
      '<line x1="15" y1="42" x2="15" y2="83" stroke="#e11d2e" stroke-width="4" stroke-dasharray="4 4"/>' +
      '<line x1="103" y1="42" x2="103" y2="83" stroke="#ffffff" stroke-width="4"/>' +
      '<line x1="103" y1="42" x2="103" y2="83" stroke="#e11d2e" stroke-width="4" stroke-dasharray="4 4"/>' +
      '</g>' +
      '<!-- 3 Cute Gingerbread Men Cookies on festive plates/stands -->' +
      gingerManGroup(172, 42, 0.94, -6) +
      gingerManGroup(216, 46, 0.88, 5) +
      gingerManGroup(394, 44, 0.94, -4) +
      '<!-- Steaming Red Mug of Hot Cocoa with Plump Marshmallows & Candy Cane (center) -->' +
      '<g transform="translate(278,18)">' +
      '<!-- Rising steam wisps -->' +
      '<path class="nn68-steam" style="--dl:-0.2s" d="M24 22 Q18 12 25 2" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" opacity="0.82"/>' +
      '<path class="nn68-steam" style="--dl:-1.1s" d="M38 18 Q44 8 37 -2" fill="none" stroke="#fde68a" stroke-width="2.6" stroke-linecap="round" opacity="0.8"/>' +
      '<path class="nn68-steam" style="--dl:-2.0s" d="M52 22 Q46 12 53 3" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.75"/>' +
      '<!-- Striped candy cane poking out of cocoa -->' +
      '<path d="M54 34 L64 14 C68 6 78 10 74 18" fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round"/>' +
      '<path d="M54 34 L64 14 C68 6 78 10 74 18" fill="none" stroke="#e11d2e" stroke-width="6" stroke-dasharray="5 5" stroke-linecap="round"/>' +
      '<!-- Mug handle & glossy crimson body -->' +
      '<path d="M68 42 C82 42 82 66 68 66" fill="none" stroke="#c8102e" stroke-width="6" stroke-linecap="round"/>' +
      '<rect x="10" y="30" width="60" height="50" rx="10" fill="url(#nn68-gr)" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<rect x="10" y="50" width="60" height="9" fill="#fde047"/>' +
      '<circle cx="24" cy="54.5" r="2.2" fill="#c8102e"/><circle cx="40" cy="54.5" r="2.2" fill="#c8102e"/><circle cx="56" cy="54.5" r="2.2" fill="#c8102e"/>' +
      '<!-- Cocoa rim & floating marshmallows -->' +
      '<ellipse cx="40" cy="31" rx="26" ry="6.5" fill="#451a03" stroke="#ffffff" stroke-width="1.5"/>' +
      '<rect x="20" y="23" width="11" height="9" rx="3.5" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>' +
      '<rect x="33" y="21" width="11" height="9" rx="3.5" fill="#fffbeb" stroke="#e2e8f0" stroke-width="1"/>' +
      '<rect x="46" y="24" width="10" height="8" rx="3" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>' +
      '</g>' +
      '<!-- Crossed Red-White Candy Canes + Glossy Red Gift Box on right -->' +
      '<g transform="translate(454,34)">' +
      '<path d="M22 64 L22 20 C22 8 6 8 6 20" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round"/>' +
      '<path d="M22 64 L22 20 C22 8 6 8 6 20" fill="none" stroke="#e11d2e" stroke-width="7" stroke-dasharray="6 6" stroke-linecap="round"/>' +
      '<path d="M28 64 L28 20 C28 8 44 8 44 20" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round"/>' +
      '<path d="M28 64 L28 20 C28 8 44 8 44 20" fill="none" stroke="#e11d2e" stroke-width="7" stroke-dasharray="6 6" stroke-linecap="round"/>' +
      '<path d="M25 38 C14 30 10 40 20 42 Z M25 38 C36 30 40 40 30 42 Z" fill="#16a34a" stroke="#14532d" stroke-width="1"/>' +
      '<circle cx="25" cy="39" r="3.4" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(514,32)">' +
      '<rect x="4" y="18" width="66" height="48" rx="5" fill="url(#nn68-gr)" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="1" y="10" width="72" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="32" y="10" width="10" height="56" fill="#fde047"/>' +
      '<rect x="4" y="38" width="66" height="9" fill="#fde047"/>' +
      '<path d="M37 10 C24 -4 16 5 30 10 M37 10 C50 -4 58 5 44 10" fill="none" stroke="#f5b400" stroke-width="3.4" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniCookieSvg() {
    return (
      '<svg viewBox="0 0 40 56" width="100%" height="100%" xmlns="' + NS + '">' +
      gingerManGroup(0, 0, 1, 0) +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn68-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn68-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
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
    var layer = el('div', 'nn68-win-layer');
    layer.appendChild(el('div', 'nn68-top-window', topWindowSvg()));
    layer.appendChild(el('div', 'nn68-treat-table', treatTableSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleCookie = el('span', 'nn68-title-cookie', miniCookieSvg());
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleCookie.parentNode !== ct) ct.appendChild(titleCookie);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn68-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn68) return;
      card.dataset.nn68 = '1';
      var ck = el('div', 'nn68-card-cookie', miniCookieSvg());
      ck.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(ck);
      card.appendChild(el('div', 'nn68-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
