(function () {
  if (document.documentElement.classList.contains('nn70')) return;
  document.documentElement.classList.add('nn70');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function topSkySvg() {
    return (
      '<svg viewBox="0 0 640 108" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn70-mg" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>' +
      '<stop offset="48%" stop-color="#fde68a" stop-opacity="0.4"/>' +
      '<stop offset="100%" stop-color="#fde68a" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<g fill="#e0f2fe" opacity="0.88">' +
      '<circle cx="156" cy="24" r="1.6"/><circle cx="224" cy="48" r="1.4"/><circle cx="298" cy="20" r="1.9"/>' +
      '<circle cx="378" cy="42" r="1.5"/><circle cx="448" cy="26" r="1.7"/><circle cx="514" cy="48" r="1.4"/>' +
      '</g>' +
      '<path d="M262 28 L264.5 35 L271 37.5 L264.5 40 L262 47 L259.5 40 L253 37.5 L259.5 35 Z" fill="#fde047"/>' +
      '<path d="M418 18 L420 23 L425 25 L420 27 L418 32 L416 27 L411 25 L416 23 Z" fill="#bae6fd"/>' +
      '<!-- Warm full moon on top-left -->' +
      '<circle cx="72" cy="48" r="42" fill="url(#nn70-mg)"/>' +
      '<circle cx="72" cy="48" r="22" fill="#fef08a"/>' +
      '<!-- Festive pine & red berry corner swag top-right -->' +
      '<path d="M474 0 L640 0 L640 54 Q584 42 544 24 Q506 20 474 0 Z" fill="#14532d"/>' +
      '<path d="M484 6 Q526 22 572 24 Q608 36 638 46" fill="none" stroke="#22c55e" stroke-width="3.5" stroke-dasharray="8 6" opacity="0.72"/>' +
      '<circle cx="546" cy="20" r="4.5" fill="#ef4444"/><circle cx="586" cy="28" r="4.5" fill="#fde047"/><circle cx="618" cy="36" r="4.5" fill="#ef4444"/>' +
      '</svg>'
    );
  }

  function snowStageSvg() {
    return (
      '<svg viewBox="0 0 640 136" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn70-snow" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn70-sb" cx="38%" cy="32%" r="65%">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="72%" stop-color="#f0f9ff"/><stop offset="100%" stop-color="#bae6fd"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn70-red" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn70-lg" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.96"/>' +
      '<stop offset="42%" stop-color="#fbbf24" stop-opacity="0.5"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Distant snowy-roofed village cottages on horizon -->' +
      '<g transform="translate(152,58)" opacity="0.92">' +
      '<rect x="6" y="20" width="46" height="32" fill="#1e3a8a" stroke="#0f172a" stroke-width="1"/>' +
      '<polygon points="0,22 29,2 58,22" fill="#991b1b"/>' +
      '<path d="M-2 22 L29 1 L60 22 Q48 27 38 22 Q29 27 18 22 Q8 27 -2 22 Z" fill="#ffffff"/>' +
      '<rect x="14" y="28" width="11" height="12" rx="1.5" fill="#fde047"/>' +
      '<rect x="33" y="28" width="11" height="12" rx="1.5" fill="#fbbf24"/>' +
      '</g>' +
      '<g transform="translate(454,56)" opacity="0.92">' +
      '<rect x="6" y="20" width="48" height="34" fill="#7f1d1d" stroke="#450a0a" stroke-width="1"/>' +
      '<polygon points="0,22 30,2 60,22" fill="#14532d"/>' +
      '<path d="M-2 22 L30 1 L62 22 Q50 27 38 22 Q30 27 18 22 Q8 27 -2 22 Z" fill="#ffffff"/>' +
      '<rect x="14" y="28" width="12" height="13" rx="1.5" fill="#fde047"/>' +
      '<rect x="34" y="28" width="12" height="13" rx="1.5" fill="#fde047"/>' +
      '</g>' +
      '<!-- Crisp white snowy ground -->' +
      '<path d="M0 106 Q160 92 320 104 Q480 116 640 100 L640 136 L0 136 Z" fill="url(#nn70-snow)"/>' +
      '<!-- SNOWMAN #1 (Left) wearing Red Santa Hat, Fluttering Plaid Scarf & Hugging Red Gift -->' +
      '<g transform="translate(54,26)">' +
      '<circle cx="42" cy="74" r="26" fill="url(#nn70-sb)" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<circle cx="42" cy="40" r="18" fill="url(#nn70-sb)" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<!-- Coal eyes, carrot nose, smile & buttons -->' +
      '<circle cx="36" cy="36" r="2.2" fill="#0f172a"/><circle cx="48" cy="36" r="2.2" fill="#0f172a"/>' +
      '<polygon points="42,39 54,42 42,45" fill="#f97316"/>' +
      '<path d="M36 46 Q42 50 48 46" fill="none" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round"/>' +
      '<circle cx="42" cy="68" r="2.5" fill="#0f172a"/><circle cx="42" cy="79" r="2.5" fill="#0f172a"/>' +
      '<!-- Fluttering Red Plaid Scarf (outer translate, inner flutter) -->' +
      '<rect x="26" y="52" width="32" height="8" rx="4" fill="#c8102e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<line x1="33" y1="52" x2="33" y2="60" stroke="#fde047" stroke-width="1.5"/>' +
      '<line x1="42" y1="52" x2="42" y2="60" stroke="#16a34a" stroke-width="1.5"/>' +
      '<line x1="51" y1="52" x2="51" y2="60" stroke="#fde047" stroke-width="1.5"/>' +
      '<g transform="translate(54,55)"><g class="nn70-scarf-flutter" style="--dl:-0.3s">' +
      '<path d="M0 0 C12 -2 20 4 28 2 L26 11 C18 12 10 8 0 8 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<line x1="8" y1="0" x2="8" y2="9" stroke="#fde047" stroke-width="1.5"/>' +
      '<line x1="17" y1="2" x2="17" y2="10" stroke="#16a34a" stroke-width="1.5"/>' +
      '</g></g>' +
      '<!-- Red Santa Hat on Snowman #1 -->' +
      '<path d="M24 28 C27 8 46 4 60 13 C66 17 67 24 62 29 C52 25 40 24 24 28 Z" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="22" y="24" width="38" height="7" rx="3.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<circle cx="64" cy="28" r="4.8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<!-- Twig arms hugging glossy red gift box -->' +
      '<path d="M22 66 L10 58 M62 66 L74 60" stroke="#78350f" stroke-width="3" stroke-linecap="round"/>' +
      '<g transform="translate(46,66)">' +
      '<rect x="2" y="10" width="34" height="26" rx="3.5" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="0" y="6" width="38" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="6" width="6" height="30" fill="#fde047"/>' +
      '<rect x="2" y="20" width="34" height="5" fill="#fde047"/>' +
      '<path d="M19 6 C12 -2 7 3 15 6 M19 6 C26 -2 31 3 23 6" fill="none" stroke="#f5b400" stroke-width="2.2" stroke-linecap="round"/>' +
      '</g>' +
      '</g>' +
      '<!-- SANTA CLAUS & SNOWMAN #2 EXCHANGING A GIFT IN THE CENTER-RIGHT SNOWY STAGE -->' +
      '<!-- Jolly Santa Claus (center-left of pair) handing over a glowing red gift -->' +
      '<g transform="translate(232,20)">' +
      '<rect x="22" y="92" width="14" height="10" rx="3.5" fill="#0f172a"/>' +
      '<rect x="44" y="92" width="14" height="10" rx="3.5" fill="#0f172a"/>' +
      '<path d="M18 52 C16 70 14 88 16 94 L64 94 C66 88 64 70 62 52 Z" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="15" y="74" width="50" height="8" fill="#1e293b"/>' +
      '<rect x="34" y="72" width="12" height="12" rx="2" fill="#fde047" stroke="#92400e" stroke-width="1.2"/>' +
      '<rect x="13" y="88" width="54" height="7.5" rx="3.8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<!-- Santa arm reaching right handing a red gift box to Snowman #2 -->' +
      '<path d="M58 62 L84 62" stroke="#c8102e" stroke-width="11" stroke-linecap="round"/>' +
      '<circle cx="86" cy="62" r="6" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<!-- Santa Head -->' +
      '<circle cx="40" cy="33" r="19" fill="#fbd1bc" stroke="#d99272" stroke-width="1.2"/>' +
      '<circle cx="34" cy="30" r="2.4" fill="#1e293b"/><circle cx="46" cy="30" r="2.4" fill="#1e293b"/>' +
      '<circle cx="30" cy="35" r="3.4" fill="#fb7185" opacity="0.5"/><circle cx="50" cy="35" r="3.4" fill="#fb7185" opacity="0.5"/>' +
      '<path d="M21 36 C19 52 30 62 40 63 C50 62 61 52 59 36 C52 42 28 42 21 36 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="40" cy="35" r="3.8" fill="#ef4444"/>' +
      '<path d="M20 25 C23 6 42 1 60 10 C68 14 70 21 66 28 C56 23 44 22 20 25 Z" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="18" y="21" width="44" height="8" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="67" cy="27" r="5.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '<!-- Exchanged Glossy Red Gift Box held right between Santa & Snowman #2 -->' +
      '<g transform="translate(312,64)">' +
      '<rect x="3" y="12" width="44" height="32" rx="4" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="0" y="6" width="50" height="8.5" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="21" y="6" width="8" height="38" fill="#fde047"/>' +
      '<rect x="3" y="24" width="44" height="6" fill="#fde047"/>' +
      '<path d="M25 6 C16 -3 10 3 19 6 M25 6 C34 -3 40 3 31 6" fill="none" stroke="#f5b400" stroke-width="2.8" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- SNOWMAN #2 (Center-Right) receiving gift from Santa -->' +
      '<g transform="translate(362,32)">' +
      '<circle cx="38" cy="70" r="24" fill="url(#nn70-sb)" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<circle cx="38" cy="38" r="17" fill="url(#nn70-sb)" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<circle cx="32" cy="34" r="2.2" fill="#0f172a"/><circle cx="44" cy="34" r="2.2" fill="#0f172a"/>' +
      '<polygon points="38,37 26,40 38,43" fill="#f97316"/>' +
      '<path d="M32 44 Q38 48 44 44" fill="none" stroke="#0f172a" stroke-width="1.5" stroke-linecap="round"/>' +
      '<circle cx="38" cy="64" r="2.4" fill="#0f172a"/><circle cx="38" cy="75" r="2.4" fill="#0f172a"/>' +
      '<rect x="23" y="50" width="30" height="7.5" rx="3.8" fill="#c8102e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<line x1="31" y1="50" x2="31" y2="57.5" stroke="#fde047" stroke-width="1.5"/>' +
      '<line x1="40" y1="50" x2="40" y2="57.5" stroke="#16a34a" stroke-width="1.5"/>' +
      '<g transform="translate(50,53)"><g class="nn70-scarf-flutter" style="--dl:-1.2s">' +
      '<path d="M0 0 C11 -2 19 4 26 2 L24 10 C17 11 9 7 0 7 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<line x1="8" y1="0" x2="8" y2="8" stroke="#fde047" stroke-width="1.4"/>' +
      '<line x1="16" y1="2" x2="16" y2="9" stroke="#16a34a" stroke-width="1.4"/>' +
      '</g></g>' +
      '<path d="M21 26 C24 8 42 4 56 12 C61 16 62 22 57 27 C48 23 36 22 21 26 Z" fill="url(#nn70-red)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="19" y="22" width="36" height="6.8" rx="3.4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<circle cx="59" cy="26" r="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<path d="M16 62 L-2 52 M58 64 L70 54" stroke="#78350f" stroke-width="3" stroke-linecap="round"/>' +
      '</g>' +
      '<!-- Warm Glowing Street Lamp with Pine Wreath & Golden Bell on far-right -->' +
      '<g transform="translate(526,2)">' +
      '<g transform="translate(26,28)"><g class="nn70-lamp-halo">' +
      '<circle cx="0" cy="0" r="46" fill="url(#nn70-lg)"/>' +
      '</g></g>' +
      '<rect x="23" y="38" width="6" height="86" fill="#1e293b"/>' +
      '<rect x="16" y="116" width="20" height="10" rx="3" fill="#0f172a"/>' +
      '<polygon points="16,40 36,40 39,18 13,18" fill="#fef08a" stroke="#0f172a" stroke-width="2"/>' +
      '<polygon points="10,18 26,6 42,18" fill="#0f172a"/>' +
      '<path d="M12 17 L26 7 L40 17 Z" fill="#ffffff" opacity="0.88"/>' +
      '<!-- Pine Wreath + Red Bow + Golden Bell hanging on lamp post -->' +
      '<circle cx="26" cy="64" r="13" fill="none" stroke="#14532d" stroke-width="6"/>' +
      '<circle cx="26" cy="64" r="13" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-dasharray="4 4"/>' +
      '<path d="M26 51 C19 45 15 51 22 54 Z M26 51 C33 45 37 51 30 54 Z" fill="#e11d2e"/>' +
      '<path d="M26 58 C21 59 20 66 18 72 L34 72 C32 66 31 59 26 58 Z" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<circle cx="26" cy="73" r="2.2" fill="#b45309"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniSnowmanSvg(uid) {
    return (
      '<svg viewBox="0 0 42 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn70-mr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<circle cx="21" cy="36" r="12" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<circle cx="21" cy="20" r="9" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<circle cx="18" cy="18" r="1.4" fill="#0f172a"/><circle cx="24" cy="18" r="1.4" fill="#0f172a"/>' +
      '<polygon points="21,20 28,21.5 21,23" fill="#f97316"/>' +
      '<rect x="13" y="26" width="16" height="4.5" rx="2.2" fill="#c8102e"/>' +
      '<path d="M26 28 L33 32 L31 36 L25 31 Z" fill="#e11d2e"/>' +
      '<circle cx="21" cy="35" r="1.4" fill="#0f172a"/><circle cx="21" cy="40" r="1.4" fill="#0f172a"/>' +
      '<path d="M12 14 C14 4 24 2 31 7 C34 9 34 12 31 14 Z" fill="url(#nn70-mr-' + uid + ')" stroke="#7f1d1d" stroke-width="1"/>' +
      '<rect x="11" y="12" width="19" height="4" rx="2" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '<circle cx="33" cy="13" r="2.8" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn70-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn70-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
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
    var layer = el('div', 'nn70-win-layer');
    layer.appendChild(el('div', 'nn70-top-sky', topSkySvg()));
    layer.appendChild(el('div', 'nn70-snow-stage', snowStageSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleSnowman = el('span', 'nn70-title-snowman', miniSnowmanSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleSnowman.parentNode !== ct) ct.appendChild(titleSnowman);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn70-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn70) return;
      card.dataset.nn70 = '1';
      card.appendChild(el('div', 'nn70-card-snowman', miniSnowmanSvg('c' + idx)));
      card.appendChild(el('div', 'nn70-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
