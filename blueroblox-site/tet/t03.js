(function () {
  if (document.documentElement.classList.contains('tt03')) return;
  document.documentElement.classList.add('tt03');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function miniLanternSvg(uid) {
    return '<svg viewBox="0 0 36 46" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt03-g-' + uid + '" cx="42%" cy="38%" r="65%"><stop offset="0%" stop-color="#fef08a"/><stop offset="45%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></radialGradient></defs>' +
      '<line x1="18" y1="0" x2="18" y2="8" stroke="#fbbf24" stroke-width="1.6"/>' +
      '<rect x="11" y="7" width="14" height="3.2" rx="1.4" fill="#f5b400" stroke="#92400e" stroke-width="0.8"/>' +
      '<ellipse cx="18" cy="21" rx="11" ry="12" fill="url(#tt03-g-' + uid + ')" stroke="#7f1d1d" stroke-width="1.1"/>' +
      '<path d="M18 9 C12 15 12 27 18 33 M18 9 C24 15 24 27 18 33" fill="none" stroke="#fde68a" stroke-width="0.9" opacity="0.6"/>' +
      '<rect x="12" y="32" width="12" height="3" rx="1.2" fill="#f5b400" stroke="#92400e" stroke-width="0.8"/>' +
      '<path d="M16 35 L15 44 M18 35 L18 45 M20 35 L21 44" stroke="#f5b400" stroke-width="1.3" stroke-linecap="round"/></svg>';
  }
  function wireSvg() {
    return '<svg viewBox="0 0 640 40" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 4 Q160 22 320 10 Q480 22 640 4" fill="none" stroke="#f5b400" stroke-width="1.8" opacity="0.85"/>' +
      '<circle cx="160" cy="14" r="3" fill="#fef08a"/><circle cx="320" cy="10" r="3" fill="#fef08a"/><circle cx="480" cy="14" r="3" fill="#fef08a"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt03-layer');
    layer.appendChild(el('div', 'tt03-wire', wireSvg()));
    ['tt03-dl-1', 'tt03-dl-2', 'tt03-dl-3'].forEach(function (c) {
      var im = el('img', 'tt03-dl ' + c); im.src = '/tet/img/denlong.webp?v=1'; im.alt = '';
      layer.appendChild(im);
    });
    layer.appendChild(el('div', 'tt03-glow-bot'));
    layer.appendChild(el('div', 'tt03-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt03-title-dl', miniLanternSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt03) return;
      card.dataset.tt03 = '1';
      card.appendChild(el('div', 'tt03-card-dl', miniLanternSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
