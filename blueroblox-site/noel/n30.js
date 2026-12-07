(function () {
  if (document.documentElement.classList.contains('nn30')) return;
  document.documentElement.classList.add('nn30');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Woodcut engraved stamp badges (black ink + vermilion red on antique cream paper seal)
  function stampTreeSvg() {
    return (
      '<svg viewBox="0 0 50 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="25" cy="25" r="22" fill="#faf3e3" stroke="#1c1917" stroke-width="2"/>' +
      '<circle cx="25" cy="25" r="18.5" fill="none" stroke="#b91c1c" stroke-width="1" stroke-dasharray="3 2"/>' +
      '<path d="M25 8 L35 21 L30 21 L38 32 L32 32 L40 40 L10 40 L18 32 L12 32 L20 21 L15 21 Z" fill="#1c1917"/>' +
      '<path d="M25 11 L25 39 M18 25 L32 25 M15 35 L35 35" stroke="#faf3e3" stroke-width="1.3"/>' +
      '<circle cx="25" cy="8" r="3" fill="#b91c1c"/>' +
      '<circle cx="21" cy="28" r="2.1" fill="#b91c1c"/><circle cx="29" cy="34" r="2.1" fill="#b91c1c"/>' +
      '</svg>'
    );
  }

  function stampDeerSvg() {
    return (
      '<svg viewBox="0 0 50 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="25" cy="25" r="22" fill="#faf3e3" stroke="#1c1917" stroke-width="2"/>' +
      '<circle cx="25" cy="25" r="18.5" fill="none" stroke="#b91c1c" stroke-width="1" stroke-dasharray="3 2"/>' +
      '<!-- Side-profile engraved reindeer silhouette -->' +
      '<path d="M14 34 L16 25 L28 24 L33 17 L38 19 L36 22 L32 23 L31 31 L34 39 L31 39 L28 31 L20 31 L18 39 L15 39 Z" fill="#1c1917"/>' +
      '<path d="M32 17 L28 9 M32 17 L35 9 M29 12 L25 11 M34 12 L38 11" stroke="#1c1917" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M27 24 L32 27" stroke="#b91c1c" stroke-width="3" stroke-linecap="round"/>' +
      '<circle cx="15" cy="15" r="2.6" fill="#b91c1c"/>' +
      '</svg>'
    );
  }

  function stampHouseSvg() {
    return (
      '<svg viewBox="0 0 50 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="25" cy="25" r="22" fill="#faf3e3" stroke="#1c1917" stroke-width="2"/>' +
      '<circle cx="25" cy="25" r="18.5" fill="none" stroke="#b91c1c" stroke-width="1" stroke-dasharray="3 2"/>' +
      '<polygon points="10,25 25,12 40,25" fill="#b91c1c" stroke="#1c1917" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<rect x="14" y="25" width="22" height="14" fill="#faf3e3" stroke="#1c1917" stroke-width="1.8"/>' +
      '<rect x="22" y="30" width="6" height="9" fill="#1c1917"/>' +
      '<rect x="16.5" y="28" width="4" height="4" fill="#b91c1c"/>' +
      '<rect x="29.5" y="28" width="4" height="4" fill="#b91c1c"/>' +
      '</svg>'
    );
  }

  function stampStarSvg() {
    return (
      '<svg viewBox="0 0 50 50" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="25" cy="25" r="22" fill="#faf3e3" stroke="#1c1917" stroke-width="2"/>' +
      '<circle cx="25" cy="25" r="18.5" fill="none" stroke="#b91c1c" stroke-width="1"/>' +
      '<path d="M25 7 L28.5 21.5 L43 25 L28.5 28.5 L25 43 L21.5 28.5 L7 25 L21.5 21.5 Z" fill="#1c1917"/>' +
      '<path d="M13 13 L23 23 M37 13 L27 23 M13 37 L23 27 M37 37 L27 27" stroke="#b91c1c" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="25" cy="25" r="3.4" fill="#faf3e3" stroke="#b91c1c" stroke-width="1.6"/>' +
      '</svg>'
    );
  }

  // 1. Decorate .m3h-win: Vintage cream woodblock print with black-ink double ornamental frame, engraved pines, alpine cottage & side-profile reindeer
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn30-win-layer');

    // Classic vintage double-rule woodcut border with corner medallions
    layer.appendChild(el('div', 'nn30-frame',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="10" y="10" width="620" height="380" rx="18" fill="none" stroke="#1c1917" stroke-width="2.4"/>' +
      '<rect x="17" y="17" width="606" height="366" rx="13" fill="none" stroke="#b91c1c" stroke-width="1.4" stroke-dasharray="8 4"/>' +
      '<!-- Corner woodcut diamond rosettes -->' +
      '<polygon points="24,24 32,16 40,24 32,32" fill="#b91c1c" stroke="#1c1917" stroke-width="1.2"/>' +
      '<polygon points="600,24 608,16 616,24 608,32" fill="#b91c1c" stroke="#1c1917" stroke-width="1.2"/>' +
      '<polygon points="24,376 32,368 40,376 32,384" fill="#b91c1c" stroke="#1c1917" stroke-width="1.2"/>' +
      '<polygon points="600,376 608,368 616,376 608,384" fill="#b91c1c" stroke="#1c1917" stroke-width="1.2"/>' +
      '</svg>'
    ));

    // Top engraved woodcut sunburst stars & linocut holly garland (cleanly above .m3h-logo)
    layer.appendChild(el('div', 'nn30-top-print',
      '<svg viewBox="0 0 640 92" preserveAspectRatio="xMidYMin meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Left woodcut Bethlehem starburst -->' +
      '<g transform="translate(86,44)"><g class="nn30-star-pulse" style="--dl:-0.3s">' +
      '<path d="M0 -24 L4 -5 L22 0 L4 5 L0 24 L-4 5 L-22 0 L-4 -5 Z" fill="#1c1917"/>' +
      '<path d="M-14 -14 L14 14 M14 -14 L-14 14" stroke="#b91c1c" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="0" cy="0" r="4" fill="#faf3e3" stroke="#1c1917" stroke-width="1.4"/>' +
      '</g></g>' +
      '<!-- Center engraved crest ribbon & star -->' +
      '<path d="M188 32 Q254 48 320 32 Q386 48 452 32" fill="none" stroke="#1c1917" stroke-width="1.8"/>' +
      '<circle cx="254" cy="40" r="3.2" fill="#b91c1c"/><circle cx="386" cy="40" r="3.2" fill="#b91c1c"/>' +
      '<g transform="translate(320,34)"><g class="nn30-star-pulse" style="--dl:-1.2s">' +
      '<path d="M0 -18 L3.2 -4 L17 0 L3.2 4 L0 18 L-3.2 4 L-17 0 L-3.2 -4 Z" fill="#b91c1c"/>' +
      '<circle cx="0" cy="0" r="3" fill="#faf3e3"/>' +
      '</g></g>' +
      '<!-- Right woodcut Bethlehem starburst -->' +
      '<g transform="translate(554,44)"><g class="nn30-star-pulse" style="--dl:-2.0s">' +
      '<path d="M0 -24 L4 -5 L22 0 L4 5 L0 24 L-4 5 L-22 0 L-4 -5 Z" fill="#1c1917"/>' +
      '<path d="M-14 -14 L14 14 M14 -14 L-14 14" stroke="#b91c1c" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="0" cy="0" r="4" fill="#faf3e3" stroke="#1c1917" stroke-width="1.4"/>' +
      '</g></g>' +
      '<!-- Engraved dotted snow flecks in upper print sky -->' +
      '<circle cx="152" cy="28" r="2.2" fill="#1c1917"/><circle cx="212" cy="24" r="2" fill="#1c1917"/>' +
      '<circle cx="428" cy="24" r="2" fill="#1c1917"/><circle cx="488" cy="28" r="2.2" fill="#1c1917"/>' +
      '</svg>'
    ));

    // Bottom classic woodcut scene: engraved pine forest, alpine house & proud side-profile reindeer on carved snow hatching
    layer.appendChild(el('div', 'nn30-bottom-print',
      '<svg viewBox="0 0 640 186" preserveAspectRatio="xMidYMax meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Carved woodcut snow-hill contour & linocut hatching lines -->' +
      '<path d="M18 168 L18 136 Q160 118 320 138 Q480 156 622 132 L622 168 Z" fill="#f2e7ce" stroke="#1c1917" stroke-width="2"/>' +
      '<path d="M30 146 Q170 130 320 148 Q470 164 610 142" fill="none" stroke="#1c1917" stroke-width="1.2" stroke-dasharray="10 6"/>' +
      '<path d="M40 158 Q200 146 350 160 Q490 170 600 154" fill="none" stroke="#78716c" stroke-width="1" stroke-dasharray="6 8"/>' +

      '<!-- === FAR LEFT: Bold Woodcut Crosshatched Pine Tree === -->' +
      '<g transform="translate(22,22)">' +
      '<rect x="33" y="106" width="10" height="18" fill="#1c1917"/>' +
      '<path d="M38 6 L60 44 L48 44 L68 78 L54 78 L74 110 L2 110 L22 78 L8 78 L28 44 L16 44 Z" fill="#1c1917"/>' +
      '<!-- White carved linocut gouge strokes on pine needles -->' +
      '<path d="M38 14 L38 106 M26 36 L50 36 M20 56 L56 56 M14 76 L62 76 M10 96 L66 96" stroke="#faf3e3" stroke-width="2" stroke-linecap="round"/>' +
      '<path d="M38 18 L24 32 M38 38 L52 52 M38 60 L20 74 M38 82 L58 96" stroke="#faf3e3" stroke-width="1.6"/>' +
      '<!-- Vermilion red woodblock star & ornaments -->' +
      '<circle cx="38" cy="6" r="5" fill="#b91c1c"/>' +
      '<circle cx="28" cy="48" r="3.4" fill="#b91c1c"/><circle cx="48" cy="68" r="3.4" fill="#b91c1c"/><circle cx="30" cy="90" r="3.4" fill="#b91c1c"/>' +
      '</g>' +

      '<!-- === LEFT-BOTTOM: Vintage Woodcut Alpine House with Chimney Smoke === -->' +
      '<g transform="translate(94,76)">' +
      '<!-- Engraved curling smoke lines -->' +
      '<path d="M74 12 C72 4 82 2 84 -6 M79 14 C80 7 89 5 92 -2" fill="none" stroke="#1c1917" stroke-width="1.6" stroke-linecap="round"/>' +
      '<!-- Chimney -->' +
      '<rect x="68" y="14" width="11" height="22" fill="#1c1917"/>' +
      '<!-- Vermilion pitched roof with black woodcut hatching -->' +
      '<polygon points="4,44 48,12 92,44" fill="#b91c1c" stroke="#1c1917" stroke-width="2.4" stroke-linejoin="round"/>' +
      '<path d="M18 38 L48 18 L78 38" fill="none" stroke="#faf3e3" stroke-width="1.6" stroke-dasharray="4 4"/>' +
      '<!-- Cream timber cottage walls with black ink cross-beams -->' +
      '<rect x="12" y="44" width="72" height="44" fill="#faf3e3" stroke="#1c1917" stroke-width="2.4"/>' +
      '<line x1="12" y1="62" x2="84" y2="62" stroke="#1c1917" stroke-width="1.6"/>' +
      '<line x1="36" y1="44" x2="36" y2="88" stroke="#1c1917" stroke-width="1.6"/>' +
      '<line x1="60" y1="44" x2="60" y2="88" stroke="#1c1917" stroke-width="1.6"/>' +
      '<!-- Arched vermilion door + glowing woodcut windows -->' +
      '<path d="M42 88 L42 68 A6 6 0 0 1 54 68 L54 88 Z" fill="#b91c1c" stroke="#1c1917" stroke-width="1.8"/>' +
      '<rect x="18" y="50" width="12" height="9" fill="#1c1917"/><line x1="24" y1="50" x2="24" y2="59" stroke="#faf3e3" stroke-width="1.2"/>' +
      '<rect x="66" y="50" width="12" height="9" fill="#1c1917"/><line x1="72" y1="50" x2="72" y2="59" stroke="#faf3e3" stroke-width="1.2"/>' +
      '</g>' +

      '<!-- === CENTER-BOTTOM: Mini Engraved Pines & Vermilion Stars === -->' +
      '<g transform="translate(230,114)">' +
      '<polygon points="18,0 2,42 34,42" fill="#1c1917"/>' +
      '<path d="M18 6 L18 40 M10 22 L26 22 M7 33 L29 33" stroke="#faf3e3" stroke-width="1.5"/>' +
      '<circle cx="18" cy="2" r="3" fill="#b91c1c"/>' +
      '</g>' +
      '<g transform="translate(370,114)">' +
      '<polygon points="18,0 2,42 34,42" fill="#1c1917"/>' +
      '<path d="M18 6 L18 40 M10 22 L26 22 M7 33 L29 33" stroke="#faf3e3" stroke-width="1.5"/>' +
      '<circle cx="18" cy="2" r="3" fill="#b91c1c"/>' +
      '</g>' +

      '<!-- === RIGHT-BOTTOM: Proud Side-Profile Woodcut Reindeer (facing left toward house) === -->' +
      '<g transform="translate(432,70)">' +
      '<!-- Branching engraved antlers -->' +
      '<path d="M36 22 C30 10 22 4 14 4 M26 12 L20 14 M30 14 L32 4 M42 22 C44 10 50 4 58 6 M46 12 L54 14" ' +
      'fill="none" stroke="#1c1917" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<!-- Reindeer head, arched neck, slender body & leaping legs in bold black woodcut silhouette -->' +
      '<path d="M16 32 L28 24 L37 22 L44 26 L46 42 C58 40 76 40 88 46 L94 42 C96 46 94 52 90 54 L88 64 L96 86 L90 88 L81 66 L73 64 L76 86 L70 88 L64 62 C54 63 45 62 39 60 L34 86 L28 86 L31 58 L20 76 L14 73 L28 50 L32 34 L18 37 Z" ' +
      'fill="#1c1917" stroke="#1c1917" stroke-width="1" stroke-linejoin="round"/>' +
      '<!-- Carved white woodcut highlight hatching along reindeer flank & neck -->' +
      '<path d="M46 49 Q64 46 80 50 M50 55 Q64 53 76 56" fill="none" stroke="#faf3e3" stroke-width="1.8" stroke-linecap="round"/>' +
      '<circle cx="27" cy="29" r="1.8" fill="#faf3e3"/>' +
      '<!-- Vermilion red festive saddle cloth & collar ribbon -->' +
      '<path d="M34 38 L45 43" stroke="#b91c1c" stroke-width="4.5" stroke-linecap="round"/>' +
      '<path d="M52 43 Q65 42 74 46 L71 54 Q61 52 51 53 Z" fill="#b91c1c" stroke="#faf3e3" stroke-width="1"/>' +
      '</g>' +

      '<!-- === FAR RIGHT: Tall Woodcut Crosshatched Pine Tree === -->' +
      '<g transform="translate(540,22)">' +
      '<rect x="33" y="106" width="10" height="18" fill="#1c1917"/>' +
      '<path d="M38 6 L60 44 L48 44 L68 78 L54 78 L74 110 L2 110 L22 78 L8 78 L28 44 L16 44 Z" fill="#1c1917"/>' +
      '<path d="M38 14 L38 106 M26 36 L50 36 M20 56 L56 56 M14 76 L62 76 M10 96 L66 96" stroke="#faf3e3" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="38" cy="6" r="5" fill="#b91c1c"/>' +
      '<circle cx="48" cy="48" r="3.4" fill="#b91c1c"/><circle cx="28" cy="68" r="3.4" fill="#b91c1c"/><circle cx="46" cy="90" r="3.4" fill="#b91c1c"/>' +
      '</g>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 2. Shop section (#shop): classic engraved woodblock frieze ribbon + engraved pine seal beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn30-title-cut', stampTreeSvg()));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn30-shop-layer');
    shopLayer.appendChild(el('div', 'nn30-shop-frieze',
      '<svg viewBox="0 0 1200 58" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<line x1="180" y1="20" x2="1180" y2="20" stroke="#1c1917" stroke-width="1.6"/>' +
      '<line x1="180" y1="25" x2="1180" y2="25" stroke="#b91c1c" stroke-width="1" stroke-dasharray="6 4"/>' +
      '<g fill="#1c1917">' +
      '<polygon points="240,12 246,22 240,32 234,22"/>' +
      '<polygon points="480,12 486,22 480,32 474,22"/>' +
      '<polygon points="720,12 726,22 720,32 714,22"/>' +
      '<polygon points="960,12 966,22 960,32 954,22"/>' +
      '</g>' +
      '<g fill="#b91c1c">' +
      '<circle cx="360" cy="22" r="4"/><circle cx="600" cy="22" r="4"/><circle cx="840" cy="22" r="4"/><circle cx="1080" cy="22" r="4"/>' +
      '</g>' +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards (#grid > article): alternating engraved woodcut wax/ink seals + vintage corner rules
  var stamps = [stampTreeSvg, stampDeerSvg, stampHouseSvg, stampStarSvg];
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn30) return;
      card.dataset.nn30 = '1';
      card.appendChild(el('div', 'nn30-card-stamp', stamps[idx % stamps.length]()));
      card.appendChild(el('div', 'nn30-card-corner',
        '<svg viewBox="0 0 32 32" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M2 24 L2 2 L24 2" fill="none" stroke="#1c1917" stroke-width="2.2"/>' +
        '<path d="M7 18 L7 7 L18 7" fill="none" stroke="#b91c1c" stroke-width="1.4"/>' +
        '<polygon points="7,7 11,4 11,11 4,11" fill="#b91c1c"/>' +
        '</svg>'
      ));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
