(function () {
  if (document.documentElement.classList.contains('tt09')) return;
  document.documentElement.classList.add('tt09');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function quatSvg(uid) {
    return '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt09-o-' + uid + '" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#fed7aa"/><stop offset="45%" stop-color="#f97316"/><stop offset="100%" stop-color="#c2410c"/></radialGradient></defs>' +
      '<path d="M19 10 C19 5 22 3 25 3" fill="none" stroke="#15803d" stroke-width="2" stroke-linecap="round"/>' +
      '<path d="M19 10 C11 4 6 8 11 13 C14 14 17 12 19 10 Z" fill="#22c55e" stroke="#14532d" stroke-width="1"/>' +
      '<path d="M20 9 C27 4 32 8 28 13 C25 14 22 12 20 9 Z" fill="#16a34a" stroke="#14532d" stroke-width="1"/>' +
      '<circle cx="19" cy="22" r="12" fill="url(#tt09-o-' + uid + ')" stroke="#9a3412" stroke-width="1.3"/>' +
      '<ellipse cx="14.5" cy="18" rx="3.2" ry="2.2" transform="rotate(-25 14.5 18)" fill="#fff7ed" opacity="0.65"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt09-layer');
    var ql = el('img', 'tt09-quat tt09-quat-l'); ql.src = '/tet/img/quat.webp?v=1'; ql.alt = '';
    var qr = el('img', 'tt09-quat tt09-quat-r'); qr.src = '/tet/img/quat.webp?v=1'; qr.alt = '';
    layer.appendChild(ql); layer.appendChild(qr);
    layer.appendChild(el('div', 'tt09-hny', 'Happy New Year 2027'));
    [[8, 62, 13, -0.2], [14, 72, 10, -1.3], [86, 56, 14, -0.7], [93, 68, 11, -1.8], [82, 74, 10, -0.4]].forEach(function (p) {
      var sp = el('div', 'tt09-sp', '<svg viewBox="-10 -10 20 20" width="' + p[2] + '" height="' + p[2] + '"><path d="M0-10 C1-3 3-1 10 0 C3 1 1 3 0 10 C-1 3-3 1-10 0 C-3-1-1-3 0-10Z" fill="#fffbeb"/></svg>');
      sp.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + p[3] + 's';
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt09-title-q', quatSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt09) return;
      card.dataset.tt09 = '1';
      card.appendChild(el('div', 'tt09-card-q', quatSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
