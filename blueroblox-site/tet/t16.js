(function () {
  if (document.documentElement.classList.contains('tt16')) return;
  document.documentElement.classList.add('tt16');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function kite(x, y, s, c1, c2, dl) {
    return '<g class="tt16-k" style="--dl:' + dl + 's" transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<path d="M22 44 Q14 66 28 84 Q38 98 22 114" fill="none" stroke="#ffffff" stroke-width="1.3" opacity="0.75"/>' +
      '<polygon points="22,4 40,22 22,44 4,22" fill="' + c1 + '" stroke="#fff" stroke-width="1.5"/>' +
      '<polygon points="22,4 40,22 22,22" fill="' + c2 + '"/>' +
      '<polygon points="22,22 4,22 22,44" fill="' + c2 + '" opacity="0.85"/>' +
      '<line x1="22" y1="4" x2="22" y2="44" stroke="#fef08a" stroke-width="1"/>' +
      '<line x1="4" y1="22" x2="40" y2="22" stroke="#fef08a" stroke-width="1"/>' +
      '<polygon points="20,58 26,56 26,62" fill="' + c2 + '"/><polygon points="24,74 30,72 30,78" fill="' + c1 + '"/>' +
      '</g>';
  }
  function kitesSvg() {
    return '<svg viewBox="0 0 480 360" preserveAspectRatio="xMidYMid meet" width="100%" height="100%" xmlns="' + NS + '">' +
      kite(34, 18, 0.92, '#ef4444', '#fbbf24', -0.2) +
      kite(118, 10, 0.72, '#14b8a6', '#fde047', -0.9) +
      kite(352, 14, 0.88, '#f59e0b', '#fef08a', -1.4) +
      '</svg>';
  }
  function fieldSvg() {
    return '<svg viewBox="0 0 640 74" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt16-f1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4ade80"/><stop offset="100%" stop-color="#15803d"/></linearGradient>' +
      '<linearGradient id="tt16-f2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#22c55e"/><stop offset="100%" stop-color="#14532d"/></linearGradient></defs>' +
      '<!-- Canh dong lua xanh -->' +
      '<path d="M0 74 V42 Q160 22 320 40 Q480 56 640 34 V74 Z" fill="url(#tt16-f1)"/>' +
      '<path d="M0 74 V52 Q180 42 360 54 Q520 62 640 48 V74 Z" fill="url(#tt16-f2)"/>' +
      '<!-- Luy tre lang ben trai & phai -->' +
      '<g stroke="#14532d" stroke-width="2.4" stroke-linecap="round">' +
      '<path d="M26 70 Q28 38 34 12"/><path d="M40 70 Q44 42 54 18"/><path d="M14 70 Q12 48 6 26"/>' +
      '<path d="M604 70 Q600 40 592 16"/><path d="M618 70 Q616 44 624 20"/>' +
      '</g>' +
      '<g fill="#16a34a" opacity="0.9">' +
      '<ellipse cx="38" cy="18" rx="10" ry="3.5" transform="rotate(-24 38 18)"/>' +
      '<ellipse cx="52" cy="24" rx="10" ry="3.5" transform="rotate(18 52 24)"/>' +
      '<ellipse cx="22" cy="30" rx="9" ry="3" transform="rotate(-30 22 30)"/>' +
      '<ellipse cx="592" cy="20" rx="10" ry="3.5" transform="rotate(24 592 20)"/>' +
      '<ellipse cx="614" cy="28" rx="9" ry="3" transform="rotate(-20 614 28)"/>' +
      '</g></svg>';
  }
  function miniKiteSvg() {
    return '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M19 25 Q15 32 22 36" fill="none" stroke="#f59e0b" stroke-width="1.5"/>' +
      '<polygon points="19,3 31,15 19,27 7,15" fill="#ef4444" stroke="#991b1b" stroke-width="1.2"/>' +
      '<polygon points="19,3 31,15 19,15" fill="#fbbf24"/><polygon points="19,15 7,15 19,27" fill="#14b8a6"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt16-layer');
    var mai = el('img', 'tt16-mai'); mai.src = '/tet/img/mai.webp?v=1'; mai.alt = '';
    layer.appendChild(mai);
    layer.appendChild(el('div', 'tt16-kites', kitesSvg()));
    layer.appendChild(el('div', 'tt16-field', fieldSvg()));
    layer.appendChild(el('div', 'tt16-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt16-title-k', miniKiteSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt16) return;
      card.dataset.tt16 = '1';
      card.appendChild(el('div', 'tt16-card-k', miniKiteSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
