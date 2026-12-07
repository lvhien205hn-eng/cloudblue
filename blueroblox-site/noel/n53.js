(function () {
  if (document.documentElement.classList.contains('nn53')) return;
  document.documentElement.classList.add('nn53');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function giftLanternMarkup(cx, topY, dl) {
    return (
      '<g class="nn53-lantern" style="--d:3.8s;--dl:' + dl + '">' +
      '<line x1="' + cx + '" y1="' + topY + '" x2="' + cx + '" y2="' + (topY + 13) + '" stroke="#92400e" stroke-width="1.8"/>' +
      '<circle class="nn53-l-glow" style="--dl:' + dl + '" cx="' + cx + '" cy="' + (topY + 28) + '" r="22" fill="#fde047" opacity="0.34"/>' +
      '<rect x="' + (cx - 12) + '" y="' + (topY + 16) + '" width="24" height="22" rx="3.5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="' + (cx - 14) + '" y="' + (topY + 12) + '" width="28" height="6.5" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="' + (cx - 2.5) + '" y="' + (topY + 12) + '" width="5" height="26" fill="#fef08a"/>' +
      '<rect x="' + (cx - 12) + '" y="' + (topY + 24) + '" width="24" height="4.5" fill="#fef08a"/>' +
      '<circle cx="' + cx + '" cy="' + (topY + 26.2) + '" r="3.5" fill="#fffbeb" opacity="0.9"/>' +
      '<line x1="' + cx + '" y1="' + (topY + 38) + '" x2="' + cx + '" y2="' + (topY + 45) + '" stroke="#f5b400" stroke-width="2" stroke-linecap="round"/>' +
      '</g>'
    );
  }

  function awningSvg(uid, w, h, stripes, withLanterns, withSign) {
    var sw = w / stripes;
    var awningBody = '';
    for (var i = 0; i < stripes; i++) {
      var x = i * sw;
      var isRed = i % 2 === 0;
      var colTop = isRed ? '#c8102e' : '#ffffff';
      var colBot = isRed ? '#991b1b' : '#f1f5f9';
      var ry = withLanterns ? 32 : h * 0.72;
      var rScallop = withLanterns ? 11 : h * 0.26;
      awningBody +=
        '<rect x="' + x.toFixed(1) + '" y="0" width="' + (sw + 0.5).toFixed(1) + '" height="' + ry.toFixed(1) + '" fill="' + colTop + '"/>' +
        '<path d="M' + x.toFixed(1) + ' ' + ry.toFixed(1) + ' L' + (x + sw + 0.5).toFixed(1) + ' ' + ry.toFixed(1) +
        ' A' + (sw / 2).toFixed(1) + ' ' + rScallop.toFixed(1) + ' 0 0 1 ' + x.toFixed(1) + ' ' + ry.toFixed(1) + ' Z" fill="' + colBot + '" stroke="#cbd5e1" stroke-width="0.6"/>';
    }
    var lanterns = '';
    if (withLanterns) {
      var lPos = [0.12, 0.34, 0.56, 0.76];
      for (var k = 0; k < lPos.length; k++) {
        lanterns += giftLanternMarkup(Math.round(w * lPos[k]), 34, (-k * 0.8).toFixed(2) + 's');
      }
    }
    var sign = '';
    if (withSign) {
      var sx = w - 156;
      sign =
        '<g transform="translate(' + sx + ',34)">' +
        '<line x1="26" y1="0" x2="26" y2="12" stroke="#78350f" stroke-width="2.4"/>' +
        '<line x1="114" y1="0" x2="114" y2="12" stroke="#78350f" stroke-width="2.4"/>' +
        '<rect x="6" y="10" width="128" height="36" rx="7" fill="#78350f" stroke="#fde68a" stroke-width="2.2"/>' +
        '<rect x="11" y="14" width="118" height="28" rx="4.5" fill="#92400e" stroke="#f5b400" stroke-width="1" stroke-dasharray="4 3"/>' +
        '<text x="70" y="33.5" text-anchor="middle" font-family="Georgia, serif" font-size="16" font-weight="700" fill="#fef08a" letter-spacing="0.8">Gift Shop</text>' +
        '<circle cx="19" cy="28" r="3" fill="#ef4444"/><circle cx="121" cy="28" r="3" fill="#ef4444"/>' +
        '</g>';
    }
    return (
      '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      lanterns +
      awningBody +
      '<line x1="0" y1="' + (withLanterns ? 32 : (h * 0.72).toFixed(1)) + '" x2="' + w + '" y2="' + (withLanterns ? 32 : (h * 0.72).toFixed(1)) + '" stroke="#fde68a" stroke-width="2.2"/>' +
      sign +
      '</svg>'
    );
  }

  function singleLanternSvg() {
    return (
      '<svg viewBox="0 0 44 58" width="100%" height="100%" xmlns="' + NS + '">' +
      giftLanternMarkup(22, 0, '-0.3s') +
      '</svg>'
    );
  }

  // 1. Red-white scalloped shop awning + gift lanterns + wooden "Gift Shop" sign atop hero
  var hero = document.querySelector('section.m3h');
  if (hero) {
    hero.appendChild(el('div', 'nn53-hero-awning', awningSvg('hero', 1120, 90, 22, true, true)));
  }

  // 2. Hero sky window (.m3h-win): matching mini awning + glowing lanterns + corner gifts
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn53-win-layer');
    layer.appendChild(el('div', 'nn53-win-awning', awningSvg('win', 600, 84, 14, true, false)));
    layer.appendChild(el('div', 'nn53-win-gifts',
      '<svg viewBox="0 0 128 78" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="8" y="24" width="54" height="46" rx="4.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="5" y="17" width="60" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="31" y="17" width="9" height="53" fill="#fde047"/><rect x="8" y="42" width="54" height="7" fill="#fde047"/>' +
      '<path d="M35.5 17 C25 6 18 12 29 17 Z M35.5 17 C46 6 53 12 42 17 Z" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<rect x="68" y="34" width="46" height="36" rx="4" fill="#ffffff" stroke="#c8102e" stroke-width="1.4"/>' +
      '<rect x="65" y="28" width="52" height="9" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="87" y="28" width="8" height="42" fill="#c8102e"/><rect x="68" y="47" width="46" height="6" fill="#c8102e"/>' +
      '</svg>'
    ));
    win.appendChild(layer);
  }

  // 3. #cat-title mini glowing gift lantern + MutationObserver
  var titleLantern = el('span', 'nn53-title-lantern', singleLanternSvg());
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleLantern.parentNode !== ct) ct.appendChild(titleLantern);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 4. Shop section: Red-and-white scalloped shop awning + lanterns + wooden Gift Shop sign
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn53-shop-layer');
    sl.appendChild(el('div', 'nn53-shop-awning', awningSvg('shop', 1120, 88, 22, true, true)));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 5. Product cards (#grid > article): mini striped awning strip + glowing gift lantern
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn53) return;
      card.dataset.nn53 = '1';
      card.appendChild(el('div', 'nn53-card-awning', awningSvg('c' + idx, 260, 24, 8, false, false)));
      var lt = el('div', 'nn53-card-lantern', singleLanternSvg());
      lt.style.setProperty('--dl', (-idx * 0.6).toFixed(2) + 's');
      card.appendChild(lt);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
