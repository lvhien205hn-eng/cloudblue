(function () {
  if (document.documentElement.classList.contains('nn37')) return;
  document.documentElement.classList.add('nn37');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Adorable plump white CloudBlue cloud wearing tilted red Santa hat & striped cozy scarf with smiling face
  function santaCloudGroup(x, y, scale, flip, scarfCol, dur, dl) {
    var inner =
      '<!-- Cozy hanging scarf tails -->' +
      '<path d="M58 66 L64 85 L54 83 L50 68 Z" fill="' + scarfCol + '" stroke="#0f172a" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<line x1="53" y1="74" x2="61" y2="75" stroke="#fde047" stroke-width="2.2"/>' +
      '<line x1="55" y1="80" x2="63" y2="81" stroke="#ffffff" stroke-width="1.8"/>' +
      '<!-- Plump fluffy marshmallow white cloud body -->' +
      '<path d="M22 68 C9 68 4 54 14 46 C11 32 28 22 40 31 C49 18 74 20 78 37 C91 37 96 54 84 64 C81 67 76 68 70 68 Z" fill="#ffffff" stroke="#3b82f6" stroke-width="2" stroke-linejoin="round"/>' +
      '<!-- Soft baby-blue underside shading -->' +
      '<path d="M16 62 Q48 69 80 62" fill="none" stroke="#dbeafe" stroke-width="4" stroke-linecap="round"/>' +
      '<!-- Cozy knit Christmas scarf wrapped along lower cheek -->' +
      '<path d="M18 61 Q48 70 78 61 L75 68 Q48 76 21 68 Z" fill="' + scarfCol + '" stroke="#1e293b" stroke-width="1.3" stroke-linejoin="round"/>' +
      '<line x1="30" y1="64" x2="29" y2="70" stroke="#fde047" stroke-width="2.4"/>' +
      '<line x1="44" y1="66" x2="44" y2="72" stroke="#ffffff" stroke-width="2.4"/>' +
      '<line x1="58" y1="65" x2="59" y2="71" stroke="#fde047" stroke-width="2.4"/>' +
      '<!-- Cute smiling eyes, rosy cheeks & happy mouth -->' +
      '<path d="M34 46 Q38 41 42 46" fill="none" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round"/>' +
      '<path d="M56 46 Q60 41 64 46" fill="none" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round"/>' +
      '<ellipse cx="30" cy="52" rx="4.5" ry="2.8" fill="#fda4af" opacity="0.85"/>' +
      '<ellipse cx="68" cy="52" rx="4.5" ry="2.8" fill="#fda4af" opacity="0.85"/>' +
      '<path d="M44 51 Q49 57 54 51" fill="none" stroke="#1e293b" stroke-width="2.2" stroke-linecap="round"/>' +
      '<!-- Tilted Red Santa Hat with fluffy white brim & bouncing pom-pom -->' +
      '<g transform="rotate(-10 52 24)">' +
      '<path d="M32 28 C38 4 64 2 76 16 C68 18 65 24 66 28 Z" fill="#ef4444" stroke="#991b1b" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<path d="M38 24 C44 10 56 8 64 14" fill="none" stroke="#fca5a5" stroke-width="2" stroke-linecap="round" opacity="0.65"/>' +
      '<rect x="28" y="24" width="42" height="9" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '<circle cx="78" cy="17" r="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>' +
      '</g>';

    var xf = flip
      ? 'translate(' + (x + 100 * scale) + ',' + y + ') scale(' + (-scale) + ',' + scale + ')'
      : 'translate(' + x + ',' + y + ') scale(' + scale + ')';
    return '<g transform="' + xf + '"><g class="nn37-float" style="--d:' + dur + 's;--dl:' + dl + 's">' + inner + '</g></g>';
  }

  function miniCloudBadgeSvg(scarfCol) {
    return (
      '<svg viewBox="0 0 100 88" width="100%" height="100%" xmlns="' + NS + '">' +
      santaCloudGroup(0, 2, 1, false, scarfCol, 4.2, 0) +
      '</svg>'
    );
  }

  // 1. Hero window (.m3h-win): 4 playful Santa-hat smiling clouds framing .m3h-logo + snowy pines & gift boxes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn37-win-layer');
    layer.appendChild(el('div', 'nn37-clouds-svg',
      '<svg viewBox="0 0 540 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Cheerful festive red-white candy ribbon swag across very top -->' +
      '<path d="M0 10 Q135 28 270 10 Q405 28 540 10" fill="none" stroke="#ef4444" stroke-width="4" stroke-linecap="round"/>' +
      '<path d="M0 10 Q135 28 270 10 Q405 28 540 10" fill="none" stroke="#ffffff" stroke-width="4" stroke-dasharray="7 9" stroke-linecap="round"/>' +
      '<!-- Twinkling joyful golden stars in blue sky -->' +
      '<g fill="#fef08a" stroke="#f59e0b" stroke-width="0.6">' +
      '<path d="M188 26 L190 32 L196 34 L190 36 L188 42 L186 36 L180 34 L186 32 Z"/>' +
      '<path d="M352 24 L354 30 L360 32 L354 34 L352 40 L350 34 L344 32 L350 30 Z"/>' +
      '<path d="M270 18 L272.5 25 L279.5 27.5 L272.5 30 L270 37 L267.5 30 L260.5 27.5 L267.5 25 Z"/>' +
      '</g>' +

      '<!-- Soft fluffy white snowy cloud bank at bottom of .m3h-win -->' +
      '<path d="M-10 400 L-10 340 Q46 314 96 340 Q158 310 226 342 Q274 316 330 342 Q402 310 462 340 Q506 318 550 338 L550 400 Z" fill="#ffffff"/>' +
      '<path d="M-10 340 Q46 314 96 340 Q158 310 226 342 Q274 316 330 342 Q402 310 462 340 Q506 318 550 338" fill="none" stroke="#93c5fd" stroke-width="2"/>' +

      '<!-- Mini festive Christmas trees & gift boxes on the fluffy cloud bank -->' +
      '<g transform="translate(154,322)">' +
      '<polygon points="22,6 6,36 38,36" fill="#16a34a" stroke="#15803d" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<polygon points="22,20 2,52 42,52" fill="#15803d" stroke="#14532d" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<circle cx="22" cy="5" r="3.5" fill="#fde047"/><circle cx="16" cy="30" r="2.4" fill="#ef4444"/><circle cx="28" cy="40" r="2.4" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(342,322)">' +
      '<polygon points="22,6 6,36 38,36" fill="#16a34a" stroke="#15803d" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<polygon points="22,20 2,52 42,52" fill="#15803d" stroke="#14532d" stroke-width="1.2" stroke-linejoin="round"/>' +
      '<circle cx="22" cy="5" r="3.5" fill="#fde047"/><circle cx="27" cy="30" r="2.4" fill="#ef4444"/><circle cx="15" cy="40" r="2.4" fill="#fde047"/>' +
      '</g>' +
      '<g transform="translate(244,344)">' +
      '<rect x="0" y="6" width="24" height="20" rx="3" fill="#ef4444" stroke="#991b1b" stroke-width="1.2"/>' +
      '<rect x="10" y="6" width="4.5" height="20" fill="#fde047"/>' +
      '<rect x="0" y="13.5" width="24" height="4.5" fill="#fde047"/>' +
      '<rect x="28" y="10" width="22" height="16" rx="3" fill="#1e6bff" stroke="#1d4ed8" stroke-width="1.2"/>' +
      '<rect x="37" y="10" width="4" height="16" fill="#ffffff"/>' +
      '<rect x="28" y="16" width="22" height="4" fill="#ffffff"/>' +
      '</g>' +

      '<!-- 4 Smiling Plump CloudBlue Clouds Wearing Red Santa Hats & Scarves at All 4 Corners! -->' +
      santaCloudGroup(14, 16, 1.05, false, '#16a34a', 4.4, -0.3) +
      santaCloudGroup(418, 16, 1.05, true, '#dc2626', 4.8, -1.6) +
      santaCloudGroup(12, 294, 0.96, false, '#dc2626', 4.2, -1.1) +
      santaCloudGroup(430, 294, 0.96, true, '#16a34a', 4.6, -2.4) +
      '</svg>'
    ));

    // Falling snow inside .m3h-win
    for (var i = 0; i < 14; i++) {
      var sn = el('span', 'nn37-snow' + (i >= 7 ? ' nn37-mob-hide' : ''));
      var sz = 4 + (i % 3) * 2.2;
      sn.style.left = (4 + ((i * 19) % 90)) + '%';
      sn.style.width = sz + 'px';
      sn.style.height = sz + 'px';
      sn.style.setProperty('--d', (5.0 + (i % 4) * 0.85).toFixed(2) + 's');
      sn.style.setProperty('--dl', (-((i * 0.8) % 5.0)).toFixed(2) + 's');
      sn.style.setProperty('--dx', ((i % 2 === 0 ? 1 : -1) * (10 + (i % 3) * 5)) + 'px');
      layer.appendChild(sn);
    }
    win.appendChild(layer);
  }

  // 2. Shop section: smiling Santa-hat CloudBlue cloud right beside #cat-title + floating clouds in shop sky
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn37-title-cloud', miniCloudBadgeSvg('#16a34a')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn37-shop-layer');
    shopLayer.appendChild(el('div', 'nn37-shop-clouds',
      '<svg viewBox="0 0 1200 144" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      santaCloudGroup(26, 22, 1.0, false, '#dc2626', 4.6, -0.5) +
      santaCloudGroup(470, 14, 0.82, false, '#16a34a', 5.0, -1.8) +
      santaCloudGroup(1068, 22, 1.0, true, '#16a34a', 4.4, -1.2) +
      '</svg>'
    ));
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 3. Product cards: idempotent cute peeking Santa-hat CloudBlue cloud mascot
  function decoCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn37) return;
      card.dataset.nn37 = '1';
      var cl = el('div', 'nn37-card-cloud', miniCloudBadgeSvg(idx % 2 === 0 ? '#16a34a' : '#dc2626'));
      cl.style.setProperty('--d', (3.9 + (idx % 3) * 0.5).toFixed(2) + 's');
      cl.style.setProperty('--dl', (-idx * 0.7).toFixed(2) + 's');
      card.appendChild(cl);
    });
  }
  decoCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decoCards).observe(grid, { childList: true });
  }
})();
