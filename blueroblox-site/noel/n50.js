(function () {
  if (document.documentElement.classList.contains('nn50')) return;
  document.documentElement.classList.add('nn50');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Detailed 3D-shaded Santa Hat SVG with fluffy white fur trim & swaying pom-pom
  function santaHatSvg(uid, dl) {
    return (
      '<svg viewBox="0 0 112 96" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn50-hr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#f87171"/><stop offset="42%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn50-hf-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="72%" stop-color="#f8fafc"/><stop offset="100%" stop-color="#e2e8f0"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Soft cast shadow under fur brim -->' +
      '<ellipse cx="48" cy="82" rx="38" ry="6" fill="#7f1d1d" opacity="0.22"/>' +
      '<!-- Slouching red velvet crown -->' +
      '<path d="M14 68 C16 24 48 6 82 22 C94 28 100 40 94 52 C84 44 76 42 72 52 C68 60 66 64 78 68 Z" fill="url(#nn50-hr-' + uid + ')" stroke="#7f1d1d" stroke-width="2" stroke-linejoin="round"/>' +
      '<!-- Specular velvet highlight fold -->' +
      '<path d="M28 46 C34 26 54 18 74 24" fill="none" stroke="#fecaca" stroke-width="4" stroke-linecap="round" opacity="0.48"/>' +
      '<!-- Fluffy scalloped white fur trim brim -->' +
      '<path d="M10 66 C18 58 30 60 38 62 C46 58 58 58 66 62 C74 60 82 62 84 70 C85 78 76 82 66 80 C56 83 42 83 32 80 C20 83 8 79 10 66 Z" fill="url(#nn50-hf-' + uid + ')" stroke="#cbd5e1" stroke-width="1.6"/>' +
      '<!-- Gold holly ornament pinned on brim -->' +
      '<circle cx="24" cy="70" r="3.4" fill="#c8102e"/><circle cx="30" cy="72" r="2.8" fill="#ef4444"/><circle cx="27" cy="66" r="2.6" fill="#16a34a"/>' +
      '<!-- Gently swaying fluffy white pom-pom -->' +
      '<g class="nn50-pom" style="--d:2.8s;--dl:' + (dl || '0s') + '">' +
      '<circle cx="94" cy="54" r="12" fill="url(#nn50-hf-' + uid + ')" stroke="#cbd5e1" stroke-width="1.5"/>' +
      '<circle cx="90" cy="50" r="3.8" fill="#ffffff" opacity="0.9"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniGiftSvg() {
    return (
      '<svg viewBox="0 0 42 44" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="6" y="16" width="30" height="24" rx="3.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="4" y="11" width="34" height="8" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="18" y="11" width="6" height="29" fill="#fde047"/>' +
      '<rect x="6" y="25" width="30" height="5" fill="#fde047"/>' +
      '<path d="M21 11 C13 2 7 7 15 11 Z M21 11 C29 2 35 7 27 11 Z" fill="#f5b400" stroke="#92400e" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win): rosy snow-dot backdrop + bottom-right gifts; big Santa hat on .m3h-stage top-left corner
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn50-win-layer');
    layer.appendChild(el('div', 'nn50-win-corner',
      '<svg viewBox="0 0 128 84" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="60" y="26" width="56" height="46" rx="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="57" y="18" width="62" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="84" y="18" width="9" height="54" fill="#fde047"/><rect x="60" y="44" width="56" height="8" fill="#fde047"/>' +
      '<path d="M88.5 18 C77 6 70 12 81 18 Z M88.5 18 C100 6 107 12 96 18 Z" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<rect x="10" y="38" width="44" height="34" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.4"/>' +
      '<rect x="7" y="32" width="50" height="9" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="28" y="32" width="8" height="40" fill="#c8102e"/><rect x="10" y="51" width="44" height="6" fill="#c8102e"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  var stage = document.querySelector('.m3h-stage');
  if (stage) {
    stage.appendChild(el('div', 'nn50-stage-hat', santaHatSvg('stage', '-0.4s')));
  }

  // 2. #cat-title Santa hat perched on 'S' of "Sản phẩm" + MutationObserver
  var titleHat = el('span', 'nn50-title-hat', santaHatSvg('ttl', '-0.8s'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleHat.parentNode !== ct) ct.appendChild(titleHat);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section soft rosy snow-dot backdrop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn50-shop-layer'), shop.firstChild);
  }

  // 4. Product cards (#grid > article): Santa hat perched on every .thumb + mini corner gift
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn50) return;
      card.dataset.nn50 = '1';
      var thumb = card.querySelector('.thumb');
      if (thumb && !thumb.querySelector('.nn50-thumb-hat')) {
        thumb.appendChild(el('div', 'nn50-thumb-hat', santaHatSvg('c' + idx, (-idx * 0.55).toFixed(2) + 's')));
      }
      card.appendChild(el('div', 'nn50-card-gift', miniGiftSvg()));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
