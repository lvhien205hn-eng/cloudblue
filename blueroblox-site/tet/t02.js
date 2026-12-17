(function () {
  if (document.documentElement.classList.contains('tt02')) return;
  document.documentElement.classList.add('tt02');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function daoSvg(uid) {
    return '<svg viewBox="0 0 40 40" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt02-p-' + uid + '" cx="40%" cy="35%" r="70%"><stop offset="0%" stop-color="#fdf2f8"/><stop offset="55%" stop-color="#f472b6"/><stop offset="100%" stop-color="#be185d"/></radialGradient></defs>' +
      '<g transform="translate(20,20)">' +
      '<ellipse cx="0" cy="-9" rx="6" ry="8" fill="url(#tt02-p-' + uid + ')" stroke="#9d174d" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6" ry="8" transform="rotate(72)" fill="url(#tt02-p-' + uid + ')" stroke="#9d174d" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6" ry="8" transform="rotate(144)" fill="url(#tt02-p-' + uid + ')" stroke="#9d174d" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6" ry="8" transform="rotate(216)" fill="url(#tt02-p-' + uid + ')" stroke="#9d174d" stroke-width="0.9"/>' +
      '<ellipse cx="0" cy="-9" rx="6" ry="8" transform="rotate(288)" fill="url(#tt02-p-' + uid + ')" stroke="#9d174d" stroke-width="0.9"/>' +
      '<circle cx="0" cy="0" r="4" fill="#fde047" stroke="#be185d" stroke-width="1"/>' +
      '</g></svg>';
  }
  function lantern(x, y, dl) {
    return '<g class="tt02-lan" style="--dl:' + dl + 's" transform="translate(' + x + ',' + y + ')">' +
      '<line x1="0" y1="0" x2="0" y2="8" stroke="#fde68a" stroke-width="1.2"/>' +
      '<ellipse cx="0" cy="16" rx="7.5" ry="9" fill="url(#tt02-lg)" stroke="#7f1d1d" stroke-width="1"/>' +
      '<rect x="-4" y="6.5" width="8" height="2.4" rx="1" fill="#f5b400"/>' +
      '<rect x="-3.5" y="24" width="7" height="2.2" rx="1" fill="#f5b400"/>' +
      '<line x1="0" y1="26" x2="0" y2="33" stroke="#f5b400" stroke-width="1.5"/>' +
      '</g>';
  }
  function roofsSvg() {
    return '<svg viewBox="0 0 640 112" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt02-r1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#9a3412"/><stop offset="100%" stop-color="#5c1d1d"/></linearGradient>' +
      '<linearGradient id="tt02-r2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7f1d1d"/><stop offset="100%" stop-color="#450a0a"/></linearGradient>' +
      '<radialGradient id="tt02-lg" cx="40%" cy="35%" r="65%"><stop offset="0%" stop-color="#fef08a"/><stop offset="45%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></radialGradient></defs>' +
      '<!-- Lop mai ngoi xa -->' +
      '<path d="M-10 112 L-10 68 Q40 50 96 64 Q146 42 204 60 Q268 48 330 62 Q390 42 454 58 Q514 48 574 62 Q610 52 650 64 L650 112 Z" fill="url(#tt02-r1)" opacity="0.65"/>' +
      '<!-- Lop mai ngoi cong pho co gan -->' +
      '<path d="M-10 112 L-10 82 Q24 80 42 64 Q86 80 132 66 L154 78 Q194 74 218 56 Q262 76 310 66 L334 80 Q374 74 398 58 Q448 76 498 64 L526 78 Q568 74 598 58 Q624 72 650 74 L650 112 Z" fill="url(#tt02-r2)" stroke="#f59e0b" stroke-width="1.3"/>' +
      '<!-- Cua so pho co am vang -->' +
      '<rect x="64" y="88" width="14" height="16" rx="2" fill="#fde68a" opacity="0.72"/><rect x="86" y="88" width="14" height="16" rx="2" fill="#fde68a" opacity="0.55"/>' +
      '<rect x="244" y="86" width="15" height="17" rx="2" fill="#fde68a" opacity="0.75"/><rect x="424" y="86" width="15" height="17" rx="2" fill="#fde68a" opacity="0.7"/>' +
      '<rect x="556" y="88" width="14" height="16" rx="2" fill="#fde68a" opacity="0.72"/>' +
      '<!-- Den long do nho treo duoi mai -->' +
      lantern(42, 64, -0.3) + lantern(132, 66, -1.2) + lantern(218, 56, -0.7) + lantern(398, 58, -1.8) + lantern(498, 64, -0.5) + lantern(598, 58, -1.4) +
      '</svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt02-layer');
    var dao = el('img', 'tt02-dao'); dao.src = '/tet/img/dao.webp?v=1'; dao.alt = '';
    layer.appendChild(dao);
    layer.appendChild(el('div', 'tt02-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt02-roofs', roofsSvg()));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt02-title-dao', daoSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt02) return;
      card.dataset.tt02 = '1';
      card.appendChild(el('div', 'tt02-card-dao', daoSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
