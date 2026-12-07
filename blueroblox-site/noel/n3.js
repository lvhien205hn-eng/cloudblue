(function () {
  if (document.documentElement.classList.contains('nn3')) return;
  document.documentElement.classList.add('nn3');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Steaming hot cocoa mug SVG (wine-red ceramic, marshmallow topping, cinnamon stick, rising steam)
  function cocoaSvg() {
    return (
      '<svg viewBox="0 0 54 58" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g class="nn3-steam" style="--sd:3.2s;--dl:-0.5s" fill="none" stroke="#fffbeb" stroke-width="2" stroke-linecap="round" opacity="0.9">' +
      '<path d="M18 18 Q14 12 19 6"/><path d="M26 16 Q30 10 25 3"/><path d="M33 19 Q37 13 32 7"/>' +
      '</g>' +
      '<rect x="33" y="15" width="4" height="14" rx="1.6" fill="#92400e" stroke="#451a03" stroke-width="0.9" transform="rotate(20 35 22)"/>' +
      '<path d="M39 30 C48 30 49 44 39 44" fill="none" stroke="#991b1b" stroke-width="3.6" stroke-linecap="round"/>' +
      '<path d="M11 25 L41 25 L39 46 C39 50 35 53 31 53 L21 53 C17 53 13 50 13 46 Z" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<path d="M12 37 L40 37" stroke="#f59e0b" stroke-width="2.6"/>' +
      '<circle cx="26" cy="43" r="3" fill="#fde047"/>' +
      '<ellipse cx="26" cy="25" rx="15" ry="4.5" fill="#451a03" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<circle cx="19" cy="24" r="3.4" fill="#fffbeb" stroke="#fde68a" stroke-width="0.8"/>' +
      '<circle cx="26" cy="23.5" r="3.8" fill="#ffffff" stroke="#fde68a" stroke-width="0.8"/>' +
      '<circle cx="32" cy="24.5" r="3.2" fill="#fffbeb" stroke="#fde68a" stroke-width="0.8"/>' +
      '</svg>'
    );
  }

  // Wine-gold candlestick SVG for shop & cards
  function miniCandleSvg(uid, h) {
    return (
      '<svg viewBox="0 0 44 62" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn3-cg-' + uid + '" cx="50%" cy="32%" r="48%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="48%" stop-color="#f59e0b" stop-opacity="0.38"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<circle class="nn3-glow" style="--gd:2.3s;--dl:-0.4s" cx="22" cy="19" r="18" fill="url(#nn3-cg-' + uid + ')"/>' +
      '<rect x="16" y="' + (52 - h) + '" width="12" height="' + h + '" rx="2.5" fill="#fffbeb" stroke="#d97706" stroke-width="1.1"/>' +
      '<path d="M16 ' + (55 - h) + ' Q19 ' + (59 - h) + ' 22 ' + (55 - h) + ' Q25 ' + (58 - h) + ' 28 ' + (54 - h) + '" fill="none" stroke="#fef3c7" stroke-width="2" stroke-linecap="round"/>' +
      '<path d="M12 52 L32 52 L28 57 L16 57 Z" fill="#d97706" stroke="#92400e" stroke-width="1"/>' +
      '<ellipse cx="22" cy="58" rx="11" ry="2.6" fill="#f59e0b" stroke="#92400e" stroke-width="1"/>' +
      '<line x1="22" y1="' + (52 - h) + '" x2="22" y2="' + (48 - h) + '" stroke="#451a03" stroke-width="1.2"/>' +
      '<g class="nn3-flame" style="--fd:1.25s;--dl:-0.2s">' +
      '<path d="M22 ' + (35 - h) + ' C26 ' + (40 - h) + ' 26.5 ' + (46 - h) + ' 22 ' + (48.5 - h) + ' C17.5 ' + (46 - h) + ' 18 ' + (40 - h) + ' 22 ' + (35 - h) + ' Z" fill="#ea580c"/>' +
      '<path d="M22 ' + (39 - h) + ' C24.4 ' + (42 - h) + ' 24.6 ' + (46 - h) + ' 22 ' + (47.8 - h) + ' C19.4 ' + (46 - h) + ' 19.6 ' + (42 - h) + ' 22 ' + (39 - h) + ' Z" fill="#fef08a"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function hollySvg() {
    return (
      '<svg viewBox="0 0 36 26" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M18 14 C10 6 3 9 2 16 C9 16 12 20 18 16 Z" fill="#15803d" stroke="#14532d" stroke-width="1"/>' +
      '<path d="M18 14 C26 6 33 9 34 16 C27 16 24 20 18 16 Z" fill="#166534" stroke="#14532d" stroke-width="1"/>' +
      '<circle cx="18" cy="14" r="3.4" fill="#dc2626" stroke="#7f1d1d" stroke-width="0.9"/>' +
      '<circle cx="14.5" cy="17" r="2.7" fill="#b91c1c" stroke="#7f1d1d" stroke-width="0.8"/>' +
      '<circle cx="21.5" cy="17" r="2.7" fill="#ef4444" stroke="#7f1d1d" stroke-width="0.8"/>' +
      '<circle cx="17.2" cy="13" r="0.9" fill="#fecaca"/>' +
      '</svg>'
    );
  }

  // 1. Grand Christmas Eve Banquet Table Strip at bottom of hero section (.m3h)
  var hero = document.querySelector('section.m3h');
  if (hero) {
    var strip = el('div', 'nn3-feast-strip',
      '<svg viewBox="0 0 1140 86" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn3-runner" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#7f1d1d"/>' +
      '<stop offset="25%" stop-color="#991b1b"/>' +
      '<stop offset="50%" stop-color="#b91c1c"/>' +
      '<stop offset="75%" stop-color="#991b1b"/>' +
      '<stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn3-goldbar" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#b45309"/>' +
      '<stop offset="50%" stop-color="#fde047"/>' +
      '<stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn3-halo" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="50%" stop-color="#f59e0b" stop-opacity="0.38"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +

      '<!-- Burgundy velvet banquet tablecloth runner with gold braided edges -->' +
      '<rect x="6" y="64" width="1128" height="18" rx="9" fill="url(#nn3-runner)" stroke="#fde047" stroke-width="1.8"/>' +
      '<line x1="18" y1="69" x2="1122" y2="69" stroke="url(#nn3-goldbar)" stroke-width="1.4" stroke-dasharray="10 6" opacity="0.88"/>' +
      '<line x1="18" y1="77" x2="1122" y2="77" stroke="url(#nn3-goldbar)" stroke-width="1.2" opacity="0.72"/>' +
      '<!-- Pine garland sprigs woven along the table -->' +
      '<path d="M30 64 Q140 56 260 64 Q390 56 540 64 Q690 56 840 64 Q990 56 1110 64" fill="none" stroke="#15803d" stroke-width="5.5" stroke-linecap="round"/>' +
      '<path d="M30 64 Q140 56 260 64 Q390 56 540 64 Q690 56 840 64 Q990 56 1110 64" fill="none" stroke="#22c55e" stroke-width="1.6" stroke-dasharray="6 8"/>' +
      '<!-- Red holly berries along garland -->' +
      '<g fill="#ef4444" stroke="#7f1d1d" stroke-width="0.7">' +
      '<circle cx="155" cy="61" r="3.4"/><circle cx="163" cy="63" r="3"/><circle cx="378" cy="61" r="3.4"/><circle cx="386" cy="63" r="3"/>' +
      '<circle cx="715" cy="61" r="3.4"/><circle cx="723" cy="63" r="3"/><circle cx="965" cy="61" r="3.4"/><circle cx="973" cy="63" r="3"/>' +
      '</g>' +

      '<!-- Left Brass Candlestick Trio -->' +
      '<g transform="translate(56,4)">' +
      '<circle class="nn3-glow" style="--gd:2.2s;--dl:-0.2s" cx="26" cy="18" r="20" fill="url(#nn3-halo)"/>' +
      '<circle class="nn3-glow" style="--gd:2.6s;--dl:-1.1s" cx="56" cy="10" r="22" fill="url(#nn3-halo)"/>' +
      '<rect x="21" y="28" width="10" height="28" rx="2" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>' +
      '<rect x="50" y="20" width="12" height="36" rx="2.5" fill="#fef3c7" stroke="#d97706" stroke-width="1"/>' +
      '<path d="M14 56 L68 56 L62 62 L20 62 Z" fill="#d97706" stroke="#92400e" stroke-width="1.2"/>' +
      '<g class="nn3-flame" style="--fd:1.2s;--dl:-0.3s"><path d="M26 12 C30 18 30 25 26 27 C22 25 22 18 26 12 Z" fill="#ea580c"/><path d="M26 16 C28.2 20 28.2 24 26 26 C23.8 24 23.8 20 26 16 Z" fill="#fef08a"/></g>' +
      '<g class="nn3-flame" style="--fd:1.4s;--dl:-0.8s"><path d="M56 3 C60.5 9.5 60.5 17 56 19.5 C51.5 17 51.5 9.5 56 3 Z" fill="#ea580c"/><path d="M56 7.5 C58.5 11.5 58.5 16 56 18.2 C53.5 16 53.5 11.5 56 7.5 Z" fill="#fef08a"/></g>' +
      '</g>' +

      '<!-- Steaming Hot Cocoa Mug (Left-Center) -->' +
      '<g transform="translate(212,10)">' +
      '<g class="nn3-steam" style="--sd:3.4s;--dl:-0.4s" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round">' +
      '<path d="M18 20 Q13 12 19 4"/><path d="M28 18 Q33 10 27 2"/><path d="M36 21 Q41 13 35 6"/>' +
      '</g>' +
      '<path d="M44 33 C53 33 53 47 44 47" fill="none" stroke="#991b1b" stroke-width="4" stroke-linecap="round"/>' +
      '<path d="M12 27 L45 27 L43 49 C43 53 39 56 34 56 L22 56 C17 56 14 53 14 49 Z" fill="#991b1b" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<line x1="13" y1="40" x2="44" y2="40" stroke="#fde047" stroke-width="2.6"/>' +
      '<ellipse cx="28.5" cy="27" rx="16.5" ry="4.6" fill="#451a03"/>' +
      '<circle cx="21" cy="26" r="3.6" fill="#fffbeb"/><circle cx="28.5" cy="25" r="4.2" fill="#ffffff"/><circle cx="35.5" cy="26.5" r="3.4" fill="#fffbeb"/>' +
      '</g>' +

      '<!-- Centerpiece Bûche de Noël (Christmas Yule Log Cake) on Gold Platter -->' +
      '<g transform="translate(446,12)">' +
      '<!-- Gold-rimmed porcelain platter -->' +
      '<ellipse cx="96" cy="54" rx="92" ry="9" fill="#fffbeb" stroke="#d97706" stroke-width="2"/>' +
      '<!-- Rolled dark chocolate Yule Log body -->' +
      '<rect x="26" y="22" width="136" height="32" rx="14" fill="#5c2810" stroke="#3b1607" stroke-width="1.8"/>' +
      '<!-- Bark texture lines -->' +
      '<path d="M44 29 Q78 26 112 30 M50 38 Q94 35 138 39 M46 46 Q86 44 128 47" fill="none" stroke="#7c3a1d" stroke-width="2" stroke-linecap="round"/>' +
      '<!-- Side branch stub -->' +
      '<path d="M98 22 L114 10 L128 14 L118 24 Z" fill="#5c2810" stroke="#3b1607" stroke-width="1.4"/>' +
      '<!-- Cream spiral cut end (left) -->' +
      '<ellipse cx="32" cy="38" rx="12" ry="15" fill="#fef3c7" stroke="#3b1607" stroke-width="1.8"/>' +
      '<path d="M32 38 C32 34 36 33 37 37 C38 42 32 45 27 41 C24 37 26 30 33 28" fill="none" stroke="#78350f" stroke-width="2" stroke-linecap="round"/>' +
      '<!-- Snow-dusted icing drape across top -->' +
      '<path d="M38 22 Q56 30 74 23 Q92 31 112 22 Q130 30 152 24 C150 20 42 20 38 22 Z" fill="#fffdf8" opacity="0.94"/>' +
      '<!-- Holly leaves & bright red berries on top of Yule Log -->' +
      '<path d="M84 22 C74 12 64 15 62 22 C70 22 76 26 84 22 Z" fill="#15803d"/>' +
      '<path d="M88 22 C98 12 108 15 110 22 C102 22 96 26 88 22 Z" fill="#166534"/>' +
      '<circle cx="86" cy="20" r="4" fill="#dc2626" stroke="#7f1d1d" stroke-width="0.9"/>' +
      '<circle cx="81" cy="23.5" r="3.2" fill="#ef4444"/><circle cx="91" cy="23.5" r="3.2" fill="#b91c1c"/>' +
      '<!-- Cute meringue mushroom beside log -->' +
      '<rect x="164" y="44" width="6" height="9" rx="2" fill="#fffbeb" stroke="#d97706" stroke-width="0.8"/>' +
      '<path d="M158 45 C158 37 176 37 176 45 Z" fill="#fef3c7" stroke="#b45309" stroke-width="1"/>' +
      '</g>' +

      '<!-- Glowing Wine Goblets & Gold Ornament Cluster (Right-Center) -->' +
      '<g transform="translate(766,14)">' +
      '<path d="M14 14 L34 14 L31 32 C29 38 19 38 17 32 Z" fill="#991b1b" stroke="#fde047" stroke-width="1.5"/>' +
      '<path d="M16 17 L32 17 L30 22 L18 22 Z" fill="#ef4444" opacity="0.45"/>' +
      '<line x1="24" y1="36" x2="24" y2="52" stroke="#fde047" stroke-width="2.2"/>' +
      '<ellipse cx="24" cy="53" rx="9" ry="2.5" fill="#f59e0b"/>' +
      '<circle cx="58" cy="42" r="11" fill="#dc2626" stroke="#fde047" stroke-width="1.6"/>' +
      '<circle cx="54" cy="38" r="3" fill="#fecaca" opacity="0.7"/>' +
      '<circle cx="78" cy="46" r="8.5" fill="#f59e0b" stroke="#fffbeb" stroke-width="1.3"/>' +
      '</g>' +

      '<!-- Second Steaming Cocoa Mug (Right) -->' +
      '<g transform="translate(888,10)">' +
      '<g class="nn3-steam" style="--sd:3.7s;--dl:-1.4s" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round">' +
      '<path d="M18 20 Q13 12 19 4"/><path d="M28 18 Q33 10 27 2"/>' +
      '</g>' +
      '<path d="M44 33 C53 33 53 47 44 47" fill="none" stroke="#b45309" stroke-width="4" stroke-linecap="round"/>' +
      '<path d="M12 27 L45 27 L43 49 C43 53 39 56 34 56 L22 56 C17 56 14 53 14 49 Z" fill="#fffbeb" stroke="#b45309" stroke-width="1.5"/>' +
      '<line x1="13" y1="40" x2="44" y2="40" stroke="#991b1b" stroke-width="2.8"/>' +
      '<ellipse cx="28.5" cy="27" rx="16.5" ry="4.6" fill="#451a03"/>' +
      '<circle cx="22" cy="26" r="3.6" fill="#fffbeb"/><circle cx="30" cy="25" r="4" fill="#ffffff"/><circle cx="36" cy="26.5" r="3.2" fill="#fffbeb"/>' +
      '</g>' +

      '<!-- Right Brass Candlestick Trio -->' +
      '<g transform="translate(1008,4)">' +
      '<circle class="nn3-glow" style="--gd:2.5s;--dl:-0.9s" cx="26" cy="10" r="22" fill="url(#nn3-halo)"/>' +
      '<circle class="nn3-glow" style="--gd:2.1s;--dl:-1.7s" cx="56" cy="18" r="20" fill="url(#nn3-halo)"/>' +
      '<rect x="20" y="20" width="12" height="36" rx="2.5" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>' +
      '<rect x="51" y="28" width="10" height="28" rx="2" fill="#fef3c7" stroke="#d97706" stroke-width="1"/>' +
      '<path d="M14 56 L68 56 L62 62 L20 62 Z" fill="#d97706" stroke="#92400e" stroke-width="1.2"/>' +
      '<g class="nn3-flame" style="--fd:1.35s;--dl:-0.5s"><path d="M26 3 C30.5 9.5 30.5 17 26 19.5 C21.5 17 21.5 9.5 26 3 Z" fill="#ea580c"/><path d="M26 7.5 C28.5 11.5 28.5 16 26 18.2 C23.5 16 23.5 11.5 26 7.5 Z" fill="#fef08a"/></g>' +
      '<g class="nn3-flame" style="--fd:1.15s;--dl:-1.0s"><path d="M56 12 C60 18 60 25 56 27 C52 25 52 18 56 12 Z" fill="#ea580c"/><path d="M56 16 C58.2 20 58.2 24 56 26 C53.8 24 53.8 20 56 16 Z" fill="#fef08a"/></g>' +
      '</g>' +
      '</svg>'
    );
    hero.appendChild(strip);
  }

  // 2. Hero sky window (.m3h-win): burgundy swag curtain, candlelit banquet ledge & warm sparks
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn3-win-layer');

    // Burgundy velvet swag drapery with golden tassels across top of .m3h-win
    layer.appendChild(el('div', 'nn3-win-swag',
      '<svg viewBox="0 0 540 46" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L540 0 L540 18 Q472 40 405 16 Q338 38 270 14 Q202 38 135 16 Q68 40 0 18 Z" fill="#881337" opacity="0.92"/>' +
      '<path d="M0 18 Q68 40 135 16 Q202 38 270 14 Q338 38 405 16 Q472 40 540 18" fill="none" stroke="#fbbf24" stroke-width="2.6"/>' +
      '<path d="M0 14 Q68 35 135 12 Q202 33 270 10 Q338 33 405 12 Q472 35 540 14" fill="none" stroke="#fef08a" stroke-width="1" stroke-dasharray="4 5" opacity="0.8"/>' +
      '<g fill="#fbbf24" stroke="#92400e" stroke-width="0.9">' +
      '<circle cx="135" cy="17" r="4.5"/><circle cx="270" cy="15" r="5"/><circle cx="405" cy="17" r="4.5"/>' +
      '</g>' +
      '<circle cx="68" cy="27" r="3" fill="#fef08a"/><circle cx="202" cy="26" r="3" fill="#fef08a"/><circle cx="338" cy="26" r="3" fill="#fef08a"/><circle cx="472" cy="27" r="3" fill="#fef08a"/>' +
      '</svg>'
    ));

    // Candlelit banquet table framing bottom corners of .m3h-win
    layer.appendChild(el('div', 'nn3-win-table',
      '<svg viewBox="0 0 540 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn3-whalo" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fef08a" stop-opacity="0.95"/>' +
      '<stop offset="48%" stop-color="#f59e0b" stop-opacity="0.4"/>' +
      '<stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>' +
      '</radialGradient></defs>' +
      '<!-- Wine-red table surface -->' +
      '<rect x="0" y="88" width="540" height="24" fill="#7f1d1d"/>' +
      '<line x1="0" y1="88" x2="540" y2="88" stroke="#fbbf24" stroke-width="2.4"/>' +
      '<path d="M12 88 Q90 76 170 88 M370 88 Q450 76 528 88" fill="none" stroke="#15803d" stroke-width="5" stroke-linecap="round"/>' +
      '<!-- Left tall brass candelabra -->' +
      '<g transform="translate(24,18)">' +
      '<circle class="nn3-glow" style="--gd:2.3s;--dl:-0.4s" cx="22" cy="22" r="24" fill="url(#nn3-whalo)"/>' +
      '<circle class="nn3-glow" style="--gd:2.7s;--dl:-1.3s" cx="52" cy="14" r="24" fill="url(#nn3-whalo)"/>' +
      '<rect x="17" y="34" width="10" height="30" rx="2" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>' +
      '<rect x="46" y="24" width="12" height="40" rx="2" fill="#fef3c7" stroke="#d97706" stroke-width="1"/>' +
      '<path d="M10 64 L64 64 L58 70 L16 70 Z" fill="#d97706" stroke="#92400e" stroke-width="1.2"/>' +
      '<g class="nn3-flame" style="--fd:1.2s;--dl:-0.2s"><path d="M22 18 C26 24 26 31 22 33 C18 31 18 24 22 18 Z" fill="#ea580c"/><path d="M22 22 C24.2 26 24.2 30 22 32 C19.8 30 19.8 26 22 22 Z" fill="#fef08a"/></g>' +
      '<g class="nn3-flame" style="--fd:1.4s;--dl:-0.9s"><path d="M52 8 C56.5 14 56.5 22 52 24 C47.5 22 47.5 14 52 8 Z" fill="#ea580c"/><path d="M52 12 C54.5 16 54.5 20.5 52 22.5 C49.5 20.5 49.5 16 52 12 Z" fill="#fef08a"/></g>' +
      '</g>' +
      '<!-- Right tall brass candelabra -->' +
      '<g transform="translate(442,18)">' +
      '<circle class="nn3-glow" style="--gd:2.6s;--dl:-0.7s" cx="22" cy="14" r="24" fill="url(#nn3-whalo)"/>' +
      '<circle class="nn3-glow" style="--gd:2.2s;--dl:-1.6s" cx="52" cy="22" r="24" fill="url(#nn3-whalo)"/>' +
      '<rect x="16" y="24" width="12" height="40" rx="2" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>' +
      '<rect x="47" y="34" width="10" height="30" rx="2" fill="#fef3c7" stroke="#d97706" stroke-width="1"/>' +
      '<path d="M10 64 L64 64 L58 70 L16 70 Z" fill="#d97706" stroke="#92400e" stroke-width="1.2"/>' +
      '<g class="nn3-flame" style="--fd:1.3s;--dl:-0.6s"><path d="M22 8 C26.5 14 26.5 22 22 24 C17.5 22 17.5 14 22 8 Z" fill="#ea580c"/><path d="M22 12 C24.5 16 24.5 20.5 22 22.5 C19.5 20.5 19.5 16 22 12 Z" fill="#fef08a"/></g>' +
      '<g class="nn3-flame" style="--fd:1.15s;--dl:-1.1s"><path d="M52 18 C56 24 56 31 52 33 C48 31 48 24 52 18 Z" fill="#ea580c"/><path d="M52 22 C54.2 26 54.2 30 52 32 C49.8 30 49.8 26 52 22 Z" fill="#fef08a"/></g>' +
      '</g>' +
      '<!-- Small festive holly & golden berries along bottom center rim -->' +
      '<g transform="translate(248,74)">' +
      '<path d="M22 12 C12 2 2 6 0 14 C10 14 14 19 22 14 Z" fill="#15803d"/>' +
      '<path d="M22 12 C32 2 42 6 44 14 C34 14 30 19 22 14 Z" fill="#166534"/>' +
      '<circle cx="22" cy="12" r="4.2" fill="#dc2626" stroke="#fde047" stroke-width="1"/>' +
      '<circle cx="17" cy="16" r="3.2" fill="#ef4444"/><circle cx="27" cy="16" r="3.2" fill="#b91c1c"/>' +
      '</g>' +
      '</svg>'
    ));

    // Warm golden candle sparks rising gently inside .m3h-win
    var sparks = [
      [10, 6, 4.8, -0.6, 12], [18, 5, 5.4, -2.1, -10], [82, 6, 5.0, -1.4, 14],
      [90, 5, 4.6, -3.2, -12], [14, 4, 5.8, -2.8, 10], [86, 4, 5.2, -0.9, -10]
    ];
    sparks.forEach(function (s, i) {
      var sp = el('span', 'nn3-spark' + (i >= 4 ? ' nn3-mob-hide' : ''));
      sp.style.left = s[0] + '%';
      sp.style.width = s[1] + 'px';
      sp.style.height = s[1] + 'px';
      sp.style.setProperty('--d', s[2] + 's');
      sp.style.setProperty('--dl', s[3] + 's');
      sp.style.setProperty('--dx', s[4] + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop): cocoa emblem beside #cat-title + warm scattered banquet candles
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn3-title-cup', cocoaSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn3-shop-layer');
    var shopCandles = [
      { l: '3%',  t: '116px', h: 24 },
      { l: '21%', t: '124px', h: 20, mobHide: true },
      { l: '45%', t: '114px', h: 22, mobHide: true },
      { r: '22%', t: '122px', h: 20, mobHide: true },
      { r: '3%',  t: '114px', h: 26 },
      { l: '1%',  t: '54%',   h: 22, mobHide: true },
      { r: '1%',  t: '56%',   h: 24, mobHide: true }
    ];
    shopCandles.forEach(function (c, i) {
      var node = el('div', 'nn3-shop-candle' + (c.mobHide ? ' nn3-mob-hide' : ''), miniCandleSvg('s' + i, c.h));
      if (c.l) node.style.left = c.l;
      if (c.r) node.style.right = c.r;
      node.style.top = c.t;
      shopLayer.appendChild(node);
    });
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article): idempotent corner holly & warm candle accent
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn3) return;
      card.dataset.nn3 = '1';
      card.appendChild(el('div', 'nn3-card-accent', miniCandleSvg('c' + idx, 18 + (idx % 3) * 3)));
      card.appendChild(el('div', 'nn3-card-holly', hollySvg()));
    });
  }

  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
