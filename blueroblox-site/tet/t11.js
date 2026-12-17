(function () {
  if (document.documentElement.classList.contains('tt11')) return;
  document.documentElement.classList.add('tt11');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function frameSvg() {
    return '<svg viewBox="0 0 640 320" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<pattern id="tt11-b" width="24" height="12" patternUnits="userSpaceOnUse">' +
      '<rect width="24" height="12" fill="none"/>' +
      '<path d="M2 10 L6 2 L12 10 L18 2 L22 10" fill="none" stroke="#b91c1c" stroke-width="1.6"/>' +
      '<circle cx="12" cy="4" r="1.4" fill="#d9a441"/>' +
      '</pattern></defs>' +
      '<rect x="2" y="2" width="636" height="316" rx="18" fill="none" stroke="#9a3412" stroke-width="3"/>' +
      '<rect x="8" y="8" width="624" height="304" rx="14" fill="none" stroke="#d9a441" stroke-width="1.4" stroke-dasharray="8 4"/>' +
      '<rect x="18" y="2" width="604" height="12" fill="url(#tt11-b)" opacity="0.8"/>' +
      '<rect x="18" y="306" width="604" height="12" fill="url(#tt11-b)" opacity="0.8"/>' +
      '</svg>';
  }
  function sealSvg() {
    return '<svg viewBox="0 0 56 56" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="4" y="4" width="48" height="48" rx="6" fill="#991b1b" stroke="#f5e6c8" stroke-width="2"/>' +
      '<rect x="8" y="8" width="40" height="40" rx="3" fill="none" stroke="#fde68a" stroke-width="1.2"/>' +
      '<text x="28" y="34" text-anchor="middle" font-family="Georgia, Times New Roman, serif" font-size="16" font-weight="700" fill="#fef3c7">Xuân</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt11-layer');
    layer.appendChild(el('div', 'tt11-frame', frameSvg()));
    layer.appendChild(el('div', 'tt11-seal', sealSvg()));
    layer.appendChild(el('div', 'tt11-hny', 'Happy New Year 2027'));
    var art = el('div', 'tt11-art');
    var im = el('img'); im.src = '/tet/img/de2027.webp?v=1'; im.alt = '';
    art.appendChild(im);
    layer.appendChild(art);
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt11-title-sl', sealSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt11) return;
      card.dataset.tt11 = '1';
      card.appendChild(el('div', 'tt11-card-sl', sealSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
