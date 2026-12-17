(function () {
  if (document.documentElement.classList.contains('tt05')) return;
  document.documentElement.classList.add('tt05');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function num2027Svg() {
    return '<svg viewBox="0 0 220 92" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt05-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="48%" stop-color="#facc15"/><stop offset="100%" stop-color="#d97706"/></linearGradient></defs>' +
      '<text x="110" y="68" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="68" font-weight="900" letter-spacing="-2" fill="url(#tt05-g)" stroke="#b91c1c" stroke-width="5" paint-order="stroke">2027</text></svg>';
  }
  function cloudSvg() {
    return '<svg viewBox="0 0 160 52" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt05-c" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffffff"/><stop offset="72%" stop-color="#e0f2fe"/><stop offset="100%" stop-color="#fde68a"/></linearGradient></defs>' +
      '<path d="M18 46 C4 46 4 26 22 24 C28 10 56 8 72 18 C86 8 118 10 126 24 C146 22 154 44 138 46 Z" fill="url(#tt05-c)" stroke="#ffffff" stroke-width="2"/></svg>';
  }
  function badge27Svg() {
    return '<svg viewBox="0 0 48 26" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="1.5" y="1.5" width="45" height="23" rx="11.5" fill="#c8102e" stroke="#f5b400" stroke-width="2"/>' +
      '<text x="24" y="17.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="12" font-weight="900" fill="#fef08a">2027</text></svg>';
  }
  function cardBadgeSvg(uid) {
    return '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt05-b-' + uid + '" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#fef9c3"/><stop offset="55%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/></radialGradient></defs>' +
      '<circle cx="19" cy="19" r="15" fill="url(#tt05-b-' + uid + ')" stroke="#b91c1c" stroke-width="2"/>' +
      '<text x="19" y="23.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="11.5" font-weight="900" fill="#991b1b">27</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt05-layer');
    var mai = el('img', 'tt05-mai'); mai.src = '/tet/img/mai.webp?v=1'; mai.alt = '';
    layer.appendChild(mai);
    layer.appendChild(el('div', 'tt05-num', num2027Svg()));
    var gbox = el('div', 'tt05-goat-box');
    var goat = el('img', 'tt05-goat'); goat.src = '/tet/img/de2027.webp?v=1'; goat.alt = '';
    gbox.appendChild(goat);
    gbox.appendChild(el('div', 'tt05-cloud', cloudSvg()));
    layer.appendChild(gbox);
    layer.appendChild(el('div', 'tt05-hny', 'Happy New Year 2027'));
    [[74, 22, 13, -0.3], [92, 34, 11, -1.2], [12, 74, 10, -0.8]].forEach(function (p) {
      var sp = el('div', 'tt05-sp', '<svg viewBox="-10 -10 20 20" width="' + p[2] + '" height="' + p[2] + '"><path d="M0-10 C1-3 3-1 10 0 C3 1 1 3 0 10 C-1 3-3 1-10 0 C-3-1-1-3 0-10Z" fill="#fef08a"/></svg>');
      sp.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + p[3] + 's';
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt05-title-27', badge27Svg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt05) return;
      card.dataset.tt05 = '1';
      card.appendChild(el('div', 'tt05-card-b', cardBadgeSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
