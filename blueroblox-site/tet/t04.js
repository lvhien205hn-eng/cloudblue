(function () {
  if (document.documentElement.classList.contains('tt04')) return;
  document.documentElement.classList.add('tt04');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function miniLixiSvg(uid) {
    return '<svg viewBox="0 0 32 42" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt04-r-' + uid + '" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/></linearGradient></defs>' +
      '<rect x="3" y="3" width="26" height="36" rx="4" fill="url(#tt04-r-' + uid + ')" stroke="#fbbf24" stroke-width="1.6"/>' +
      '<path d="M3 13 Q16 21 29 13" fill="none" stroke="#fde047" stroke-width="1.5"/>' +
      '<circle cx="16" cy="17" r="4.8" fill="#fbbf24" stroke="#92400e" stroke-width="0.9"/>' +
      '<rect x="14.2" y="15.2" width="3.6" height="3.6" fill="#991b1b"/>' +
      '<rect x="6" y="6" width="20" height="30" rx="2.5" fill="none" stroke="#fde68a" stroke-width="0.7" opacity="0.55"/></svg>';
  }
  function miniCoinSvg(uid) {
    return '<svg viewBox="0 0 30 30" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<radialGradient id="tt04-c-' + uid + '" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#fef9c3"/><stop offset="55%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/></radialGradient></defs>' +
      '<circle cx="15" cy="15" r="13" fill="url(#tt04-c-' + uid + ')" stroke="#92400e" stroke-width="1.2"/>' +
      '<circle cx="15" cy="15" r="10" fill="none" stroke="#fef08a" stroke-width="0.9"/>' +
      '<rect x="11" y="11" width="8" height="8" rx="1" fill="#78350f" stroke="#fde047" stroke-width="0.9"/></svg>';
  }
  function ribSvg() {
    return '<svg viewBox="0 0 230 44" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt04-rb" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></linearGradient></defs>' +
      '<path d="M16 9 L2 13 L10 22 L2 32 L20 32 Z" fill="#7f1d1d"/>' +
      '<path d="M214 9 L228 13 L220 22 L228 32 L210 32 Z" fill="#7f1d1d"/>' +
      '<rect x="16" y="6" width="198" height="30" rx="15" fill="url(#tt04-rb)" stroke="#fbbf24" stroke-width="2"/>' +
      '<text x="115" y="26.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="16" font-weight="800" fill="#fef08a">Lộc Xuân 2027</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt04-layer');
    var items = [
      ['lx', 4, 14, 30, -0.2, false], ['cn', 14, 24, 24, -1.4, false], ['lx', 6, 56, 28, -2.5, true],
      ['cn', 88, 16, 26, -0.8, false], ['lx', 92, 34, 30, -1.9, false], ['cn', 78, 26, 22, -3.1, true],
      ['cn', 18, 66, 22, -0.5, true], ['lx', 82, 54, 26, -2.2, true]
    ];
    items.forEach(function (it, idx) {
      var d = el('div', 'tt04-float' + (it[5] ? ' tt04-mob-hide' : ''), it[0] === 'lx' ? miniLixiSvg('f' + idx) : miniCoinSvg('f' + idx));
      d.style.cssText = 'left:' + it[1] + '%;top:' + it[2] + '%;width:' + it[3] + 'px;height:' + (it[0] === 'lx' ? Math.round(it[3] * 1.3) : it[3]) + 'px;--dl:' + it[4] + 's';
      layer.appendChild(d);
    });
    var main = el('img', 'tt04-lixi-main'); main.src = '/tet/img/lixi.webp?v=1'; main.alt = '';
    layer.appendChild(main);
    layer.appendChild(el('div', 'tt04-rib', ribSvg()));
    layer.appendChild(el('div', 'tt04-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt04-title-lx', miniLixiSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt04) return;
      card.dataset.tt04 = '1';
      card.appendChild(el('div', 'tt04-card-lx', miniLixiSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
