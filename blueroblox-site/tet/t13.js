(function () {
  if (document.documentElement.classList.contains('tt13')) return;
  document.documentElement.classList.add('tt13');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function cornersSvg() {
    var c = '<path d="M4 38 V10 Q4 4 10 4 H38 M10 28 V12 H28 M4 18 H18 V4" fill="none" stroke="#fde047" stroke-width="2.2" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 640 320" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g>' + c + '</g>' +
      '<g transform="translate(640,0) scale(-1,1)">' + c + '</g>' +
      '<g transform="translate(0,320) scale(1,-1)">' + c + '</g>' +
      '<g transform="translate(640,320) scale(-1,-1)">' + c + '</g></svg>';
  }
  function sycee(uid, x, y, s) {
    return '<g transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<path d="M6 26 Q2 12 16 14 Q26 2 36 14 Q50 12 46 26 Q42 36 26 36 Q10 36 6 26 Z" fill="url(#tt13-g-' + uid + ')" stroke="#92400e" stroke-width="1.5"/>' +
      '<ellipse cx="26" cy="14" rx="11" ry="6.5" fill="#fef08a" stroke="#b45309" stroke-width="1.1"/>' +
      '<path d="M12 24 Q26 30 40 24" fill="none" stroke="#fef9c3" stroke-width="1.4" opacity="0.75"/></g>';
  }
  function ingotsSvg() {
    return '<svg viewBox="0 0 154 88" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt13-g-m" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="48%" stop-color="#f5b400"/><stop offset="100%" stop-color="#92400e"/></linearGradient></defs>' +
      '<circle cx="24" cy="70" r="11" fill="url(#tt13-g-m)" stroke="#78350f" stroke-width="1.2"/><rect x="20.5" y="66.5" width="7" height="7" fill="#78350f"/>' +
      '<circle cx="116" cy="72" r="10" fill="url(#tt13-g-m)" stroke="#78350f" stroke-width="1.2"/><rect x="113" y="69" width="6" height="6" fill="#78350f"/>' +
      sycee('m', 18, 42, 1.05) + sycee('m', 66, 44, 1.0) + sycee('m', 42, 18, 1.08) + '</svg>';
  }
  function miniSyceeSvg(uid) {
    return '<svg viewBox="0 0 52 40" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt13-g-' + uid + '" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#92400e"/></linearGradient></defs>' +
      sycee(uid, 0, 2, 1) + '</svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt13-layer');
    layer.appendChild(el('div', 'tt13-shimmer'));
    layer.appendChild(el('div', 'tt13-corners', cornersSvg()));
    layer.appendChild(el('div', 'tt13-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt13-ingots', ingotsSvg()));
    var lx = el('img', 'tt13-lixi'); lx.src = '/tet/img/lixi.webp?v=1'; lx.alt = '';
    layer.appendChild(lx);
    [[14,22,14,-0.2],[86,20,14,-1.0],[10,64,12,-1.8],[88,62,12,-0.6],[50,10,12,-1.4]].forEach(function (p) {
      var sp = el('div', 'tt13-sp', '<svg viewBox="-10 -10 20 20" width="' + p[2] + '" height="' + p[2] + '"><path d="M0-10 C1-3 3-1 10 0 C3 1 1 3 0 10 C-1 3-3 1-10 0 C-3-1-1-3 0-10Z" fill="#fef08a"/></svg>');
      sp.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + p[3] + 's';
      layer.appendChild(sp);
    });
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt13-title-in', miniSyceeSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt13) return;
      card.dataset.tt13 = '1';
      card.appendChild(el('div', 'tt13-card-in', miniSyceeSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
