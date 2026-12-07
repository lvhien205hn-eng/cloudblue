(function () {
  if (document.documentElement.classList.contains('nn35')) return;
  document.documentElement.classList.add('nn35');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Intricate handcrafted cotton-yarn crochet lace snowflake (6-fold doily with picot loops & chain stitches)
  function crochetDoilyGroup(cx, cy, r, withBerry, animCls, dur, dl) {
    var arms = '';
    for (var i = 0; i < 6; i++) {
      var a = i * 60;
      arms +=
        '<g transform="rotate(' + a + ' ' + cx + ' ' + cy + ')">' +
        '<!-- Inner crochet petal loop -->' +
        '<path d="M' + cx + ' ' + (cy - r * 0.24) + ' Q' + (cx - r * 0.16) + ' ' + (cy - r * 0.5) + ' ' + cx + ' ' + (cy - r * 0.62) + ' Q' + (cx + r * 0.16) + ' ' + (cy - r * 0.5) + ' ' + cx + ' ' + (cy - r * 0.24) + '" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>' +
        '<!-- Main spoked yarn stem -->' +
        '<line x1="' + cx + '" y1="' + (cy - r * 0.2) + '" x2="' + cx + '" y2="' + (cy - r * 0.92) + '" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round"/>' +
        '<!-- Crocheted side picot branches -->' +
        '<path d="M' + cx + ' ' + (cy - r * 0.54) + ' L' + (cx - r * 0.22) + ' ' + (cy - r * 0.72) + ' M' + cx + ' ' + (cy - r * 0.54) + ' L' + (cx + r * 0.22) + ' ' + (cy - r * 0.72) + '" stroke="#ffffff" stroke-width="2.1" stroke-linecap="round"/>' +
        '<!-- Tip picot lace crown (3 tiny yarn loops) -->' +
        '<circle cx="' + cx + '" cy="' + (cy - r * 0.96) + '" r="' + (r * 0.085).toFixed(1) + '" fill="none" stroke="#ffffff" stroke-width="1.8"/>' +
        '<circle cx="' + (cx - r * 0.24) + '" cy="' + (cy - r * 0.75) + '" r="' + (r * 0.065).toFixed(1) + '" fill="#ffffff"/>' +
        '<circle cx="' + (cx + r * 0.24) + '" cy="' + (cy - r * 0.75) + '" r="' + (r * 0.065).toFixed(1) + '" fill="#ffffff"/>' +
        '<!-- Connecting scalloped lace chain arch to next spoke -->' +
        '<path d="M' + (cx + r * 0.14) + ' ' + (cy - r * 0.48) + ' Q' + (cx + r * 0.36) + ' ' + (cy - r * 0.44) + ' ' + (cx + r * 0.41) + ' ' + (cy - r * 0.24) + '" fill="none" stroke="#f8fafc" stroke-width="1.6" stroke-dasharray="2.5 2.5"/>' +
        '</g>';
    }
    var centerAccent = withBerry
      ? '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.11).toFixed(1) + '" fill="#e11d48" stroke="#ffffff" stroke-width="1.5"/>'
      : '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.09).toFixed(1) + '" fill="#bae6fd" stroke="#ffffff" stroke-width="1.5"/>';

    var wrapStart = animCls ? '<g class="' + animCls + '" style="--d:' + dur + 's;--dl:' + dl + 's">' : '<g>';
    return (
      wrapStart +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.26).toFixed(1) + '" fill="rgba(255,255,255,0.22)" stroke="#ffffff" stroke-width="2.2" stroke-dasharray="3 2.5"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.62).toFixed(1) + '" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-dasharray="3.5 3"/>' +
      arms +
      centerAccent +
      '</g>'
    );
  }

  function standaloneLaceSvg(withBerry) {
    return (
      '<svg viewBox="0 0 64 64" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="32" cy="32" r="28" fill="#dbeafe" opacity="0.65"/>' +
      crochetDoilyGroup(32, 32, 26, withBerry, '', 0, 0) +
      '</svg>'
    );
  }

  // 1. Hero window (.m3h-win): 4-corner white crochet lace snowflakes + scalloped yarn bunting + hanging doily ornaments
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn35-win-layer');
    layer.appendChild(el('div', 'nn35-lace-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Delicate crocheted scalloped lace frame trim along top & bottom edges -->' +
      '<path d="M0 14 Q30 34 60 14 Q90 34 120 14 Q150 34 180 14 Q210 34 240 14 Q270 34 300 14 Q330 34 360 14 Q390 34 420 14 Q450 34 480 14 Q510 34 540 14" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-dasharray="4 3"/>' +
      '<path d="M0 6 L540 6" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="6 4" opacity="0.85"/>' +
      '<path d="M0 386 Q30 368 60 386 Q90 368 120 386 Q150 368 180 386 Q210 368 240 386 Q270 368 300 386 Q330 368 360 386 Q390 368 420 386 Q450 368 480 386 Q510 368 540 386" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-dasharray="4 3"/>' +

      '<!-- White cotton yarn hanging cords from top scallop -->' +
      '<g class="nn35-sway" style="--d:4.6s;--dl:-0.4s"><line x1="152" y1="18" x2="152" y2="54" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2.5"/>' + crochetDoilyGroup(152, 68, 18, true, '', 0, 0) + '</g>' +
      '<g class="nn35-sway" style="--d:5.1s;--dl:-1.8s"><line x1="270" y1="18" x2="270" y2="42" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2.5"/>' + crochetDoilyGroup(270, 56, 16, false, '', 0, 0) + '</g>' +
      '<g class="nn35-sway" style="--d:4.4s;--dl:-2.5s"><line x1="388" y1="18" x2="388" y2="54" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2.5"/>' + crochetDoilyGroup(388, 68, 18, true, '', 0, 0) + '</g>' +

      '<!-- 4 Grand Corner Crochet Lace Snowflakes (pinned prominently at all 4 corners!) -->' +
      crochetDoilyGroup(56, 62, 52, true, 'nn35-turn', 32, -2) +
      crochetDoilyGroup(484, 62, 52, true, 'nn35-turn', 36, -6) +
      crochetDoilyGroup(58, 336, 54, true, 'nn35-turn', 34, -4) +
      crochetDoilyGroup(482, 336, 54, true, 'nn35-turn', 30, -8) +

      '<!-- Side hanging mini crochet lace ornaments linked by white yarn -->' +
      '<path d="M56 114 Q36 168 56 218 Q74 260 58 282" fill="none" stroke="#ffffff" stroke-width="1.7" stroke-dasharray="4 3" opacity="0.88"/>' +
      '<path d="M484 114 Q504 168 484 218 Q466 260 482 282" fill="none" stroke="#ffffff" stroke-width="1.7" stroke-dasharray="4 3" opacity="0.88"/>' +
      crochetDoilyGroup(44, 198, 22, false, '', 0, 0) +
      crochetDoilyGroup(496, 198, 22, false, '', 0, 0) +

      '<!-- Center bottom miniature crochet Christmas pine tree stitched in white yarn & berry red -->' +
      '<g transform="translate(232,320)">' +
      '<polygon points="38,6 14,42 62,42" fill="rgba(255,255,255,0.38)" stroke="#ffffff" stroke-width="2.2" stroke-dasharray="4 2.5" stroke-linejoin="round"/>' +
      '<polygon points="38,24 6,66 70,66" fill="rgba(255,255,255,0.45)" stroke="#ffffff" stroke-width="2.2" stroke-dasharray="4 2.5" stroke-linejoin="round"/>' +
      '<circle cx="38" cy="6" r="4" fill="#e11d48" stroke="#ffffff" stroke-width="1.4"/>' +
      '<circle cx="28" cy="36" r="2.6" fill="#e11d48"/><circle cx="48" cy="40" r="2.6" fill="#e11d48"/><circle cx="38" cy="54" r="3" fill="#e11d48"/>' +
      '</g>' +

      '<!-- Delicate red yarn bow loops pinning bottom corners -->' +
      '<path d="M126 368 Q190 352 232 368 M308 368 Q350 352 414 368" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3.5 3"/>' +
      '</svg>'
    ));

    // Soft falling cotton-puff snowflakes
    for (var i = 0; i < 12; i++) {
      var pf = el('span', 'nn35-puff' + (i >= 6 ? ' nn35-mob-hide' : ''));
      var sz = 5 + (i % 3) * 2;
      pf.style.left = (6 + ((i * 19) % 88)) + '%';
      pf.style.width = sz + 'px';
      pf.style.height = sz + 'px';
      pf.style.setProperty('--d', (5.6 + (i % 4) * 0.95).toFixed(2) + 's');
      pf.style.setProperty('--dl', (-((i * 0.9) % 5.6)).toFixed(2) + 's');
      pf.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 3) * 5)) + 'px');
      layer.appendChild(pf);
    }
    win.appendChild(layer);
  }

  // 2. Shop section: white yarn crochet lace swag & medallion beside #cat-title
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn35-title-lace', standaloneLaceSvg(true)));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn35-shop-layer');
    shopLayer.appendChild(el('div', 'nn35-shop-lace',
      '<svg viewBox="0 0 1200 118" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 14 Q150 52 300 16 Q450 52 600 14 Q750 52 900 16 Q1050 52 1200 14" fill="none" stroke="#ffffff" stroke-width="3" stroke-dasharray="5 3.5"/>' +
      '<line x1="150" y1="34" x2="150" y2="56" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2"/>' +
      '<line x1="600" y1="16" x2="600" y2="44" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2"/>' +
      '<line x1="1050" y1="34" x2="1050" y2="56" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="3 2"/>' +
      crochetDoilyGroup(150, 78, 24, true, '', 0, 0) +
      crochetDoilyGroup(600, 68, 22, false, '', 0, 0) +
      crochetDoilyGroup(1050, 78, 24, true, '', 0, 0) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent delicate white crochet lace snowflake charm
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn35) return;
      card.dataset.nn35 = '1';
      var ch = el('div', 'nn35-card-lace', standaloneLaceSvg(idx % 2 === 0));
      ch.style.setProperty('--d', (24 + (idx % 3) * 6) + 's');
      ch.style.setProperty('--dl', (-idx * 2.5) + 's');
      card.appendChild(ch);
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
