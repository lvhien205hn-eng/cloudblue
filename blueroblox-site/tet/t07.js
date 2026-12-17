(function () {
  if (document.documentElement.classList.contains('tt07')) return;
  document.documentElement.classList.add('tt07');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function scrollSvg(uid, words) {
    var y0 = 66, step = 48;
    var txt = words.map(function (w, i) {
      return '<text x="34" y="' + (y0 + i * step) + '" text-anchor="middle" font-family="Georgia, Times New Roman, serif" font-style="italic" font-size="14.5" font-weight="700" fill="#fef08a" stroke="#450a0a" stroke-width="1.2" paint-order="stroke">' + w + '</text>';
    }).join('');
    return '<svg viewBox="0 0 68 260" preserveAspectRatio="xMidYMid meet" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt07-p-' + uid + '" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#991b1b"/><stop offset="50%" stop-color="#dc2626"/><stop offset="100%" stop-color="#991b1b"/></linearGradient>' +
      '<linearGradient id="tt07-w-' + uid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#b45309"/><stop offset="50%" stop-color="#78350f"/><stop offset="100%" stop-color="#451a03"/></linearGradient></defs>' +
      '<line x1="34" y1="0" x2="34" y2="12" stroke="#fbbf24" stroke-width="1.6"/>' +
      '<rect x="4" y="10" width="60" height="9" rx="4.5" fill="url(#tt07-w-' + uid + ')" stroke="#f5b400" stroke-width="1.2"/>' +
      '<rect x="9" y="19" width="50" height="218" rx="2" fill="url(#tt07-p-' + uid + ')" stroke="#fbbf24" stroke-width="2"/>' +
      '<rect x="13" y="24" width="42" height="208" fill="none" stroke="#fde68a" stroke-width="0.9" stroke-dasharray="4 3" opacity="0.75"/>' +
      txt +
      '<rect x="4" y="236" width="60" height="9" rx="4.5" fill="url(#tt07-w-' + uid + ')" stroke="#f5b400" stroke-width="1.2"/>' +
      '<path d="M32 245 L30 258 M34 245 L34 259 M36 245 L38 258" stroke="#f5b400" stroke-width="1.4" stroke-linecap="round"/></svg>';
  }
  function phucSvg(uid) {
    return '<svg viewBox="0 0 68 68" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt07-d-' + uid + '" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></linearGradient></defs>' +
      '<g transform="translate(34,34) rotate(45)">' +
      '<rect x="-21" y="-21" width="42" height="42" rx="4" fill="url(#tt07-d-' + uid + ')" stroke="#fbbf24" stroke-width="2.5"/>' +
      '<rect x="-17" y="-17" width="34" height="34" rx="2" fill="none" stroke="#fde68a" stroke-width="1" opacity="0.8"/>' +
      '</g>' +
      '<text x="34" y="40" text-anchor="middle" font-family="Georgia, Times New Roman, serif" font-style="italic" font-size="18" font-weight="700" fill="#fef08a" stroke="#7f1d1d" stroke-width="1.5" paint-order="stroke">Phúc</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt07-layer');
    var mai = el('img', 'tt07-mai'); mai.src = '/tet/img/mai.webp?v=1'; mai.alt = '';
    layer.appendChild(mai);
    layer.appendChild(el('div', 'tt07-scroll tt07-scroll-l', scrollSvg('l', ['An', 'Khang', 'Thịnh', 'Vượng'])));
    layer.appendChild(el('div', 'tt07-scroll tt07-scroll-r', scrollSvg('r', ['Vạn', 'Sự', 'Như', 'Ý'])));
    layer.appendChild(el('div', 'tt07-phuc', phucSvg('top')));
    layer.appendChild(el('div', 'tt07-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt07-title-ph', phucSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt07) return;
      card.dataset.tt07 = '1';
      card.appendChild(el('div', 'tt07-card-ph', phucSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
