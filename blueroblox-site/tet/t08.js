(function () {
  if (document.documentElement.classList.contains('tt08')) return;
  document.documentElement.classList.add('tt08');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function banhChung(uid, x, y, s) {
    return '<g transform="translate(' + x + ',' + y + ') scale(' + s + ')">' +
      '<rect x="2" y="4" width="44" height="44" rx="6" fill="rgba(0,0,0,0.22)"/>' +
      '<rect x="0" y="0" width="44" height="44" rx="6" fill="url(#tt08-bc-' + uid + ')" stroke="#14532d" stroke-width="1.8"/>' +
      '<path d="M4 12 L40 12 M4 32 L40 32 M12 4 L12 40 M32 4 L32 40" stroke="#fef3c7" stroke-width="3.2" opacity="0.9"/>' +
      '<path d="M4 12 L40 12 M4 32 L40 32 M12 4 L12 40 M32 4 L32 40" stroke="#d97706" stroke-width="0.9" opacity="0.7"/>' +
      '<rect x="5" y="5" width="12" height="4" rx="2" fill="#86efac" opacity="0.4"/>' +
      '</g>';
  }
  function feastSvg() {
    return '<svg viewBox="0 0 640 118" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt08-cl" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#dc2626"/><stop offset="100%" stop-color="#7f1d1d"/></linearGradient>' +
      '<linearGradient id="tt08-bc-m" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#22c55e"/><stop offset="55%" stop-color="#15803d"/><stop offset="100%" stop-color="#14532d"/></linearGradient>' +
      '<radialGradient id="tt08-po" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#bef264"/><stop offset="65%" stop-color="#4d7c0f"/><stop offset="100%" stop-color="#365314"/></radialGradient>' +
      '<pattern id="tt08-pat" width="24" height="16" patternUnits="userSpaceOnUse"><path d="M12 2 L22 8 L12 14 L2 8 Z" fill="none" stroke="#fbbf24" stroke-width="0.9" opacity="0.45"/></pattern></defs>' +
      '<!-- Khan trai ban do vien vang -->' +
      '<rect x="0" y="76" width="640" height="42" fill="url(#tt08-cl)"/>' +
      '<rect x="0" y="76" width="640" height="42" fill="url(#tt08-pat)"/>' +
      '<line x1="0" y1="77" x2="640" y2="77" stroke="#fbbf24" stroke-width="3"/>' +
      '<line x1="0" y1="82" x2="640" y2="82" stroke="#fde68a" stroke-width="1" stroke-dasharray="5 4"/>' +
      '<!-- Binh tra + chen gom ben trai -->' +
      '<g transform="translate(32,36)">' +
      '<path class="tt08-steam" style="--dl:-0.4s" d="M26 8 C22 2 30 -3 26 -8 M34 10 C30 4 38 -1 34 -6" fill="none" stroke="#fef9c3" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M52 28 C64 26 66 44 52 46" fill="none" stroke="#fef3c7" stroke-width="4" stroke-linecap="round"/>' +
      '<path d="M12 36 C2 32 0 24 8 20" fill="none" stroke="#fef3c7" stroke-width="4" stroke-linecap="round"/>' +
      '<ellipse cx="32" cy="38" rx="22" ry="18" fill="#fef3c7" stroke="#b45309" stroke-width="1.6"/>' +
      '<ellipse cx="32" cy="21" rx="12" ry="5" fill="#fde68a" stroke="#b45309" stroke-width="1.3"/>' +
      '<circle cx="32" cy="15" r="3.5" fill="#dc2626"/>' +
      '<circle cx="32" cy="39" r="6" fill="none" stroke="#dc2626" stroke-width="1.4"/>' +
      '<rect x="68" y="42" width="16" height="13" rx="3" fill="#fef3c7" stroke="#b45309" stroke-width="1.3"/>' +
      '<rect x="88" y="44" width="14" height="11" rx="3" fill="#fef3c7" stroke="#b45309" stroke-width="1.3"/>' +
      '</g>' +
      '<!-- 2 banh chung + mam ngu qua ben phai -->' +
      banhChung('m', 430, 44, 1.05) + banhChung('m', 464, 52, 0.96) +
      '<g transform="translate(520,30)">' +
      '<!-- Mam go -->' +
      '<ellipse cx="52" cy="64" rx="48" ry="11" fill="#78350f" stroke="#f5b400" stroke-width="1.8"/>' +
      '<!-- Nai chuoi vang -->' +
      '<path d="M14 58 C24 38 66 36 86 58 C72 48 32 48 14 58 Z" fill="#facc15" stroke="#b45309" stroke-width="1.2"/>' +
      '<path d="M18 52 C32 32 70 30 88 52 C74 44 36 44 18 52 Z" fill="#fde047" stroke="#b45309" stroke-width="1.1"/>' +
      '<!-- Buoi xanh -->' +
      '<circle cx="52" cy="34" r="18" fill="url(#tt08-po)" stroke="#365314" stroke-width="1.3"/>' +
      '<path d="M52 16 Q60 10 66 15 Q58 20 52 16 Z" fill="#22c55e"/>' +
      '<!-- Quat cam + thanh long do -->' +
      '<circle cx="28" cy="52" r="9.5" fill="#f97316" stroke="#c2410c" stroke-width="1.1"/>' +
      '<circle cx="76" cy="50" r="10.5" fill="#e11d48" stroke="#881337" stroke-width="1.1"/>' +
      '<circle cx="62" cy="56" r="8.5" fill="#fb923c" stroke="#c2410c" stroke-width="1"/>' +
      '<circle cx="42" cy="57" r="8" fill="#f97316" stroke="#c2410c" stroke-width="1"/>' +
      '</g></svg>';
  }
  function miniBcSvg(uid) {
    return '<svg viewBox="0 0 48 48" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt08-bc-' + uid + '" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#22c55e"/><stop offset="100%" stop-color="#14532d"/></linearGradient></defs>' +
      banhChung(uid, 2, 2, 1) + '</svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt08-layer');
    var mai = el('img', 'tt08-mai'); mai.src = '/tet/img/mai.webp?v=1'; mai.alt = '';
    layer.appendChild(mai);
    layer.appendChild(el('div', 'tt08-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt08-feast', feastSvg()));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt08-title-bc', miniBcSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt08) return;
      card.dataset.tt08 = '1';
      card.appendChild(el('div', 'tt08-card-bc', miniBcSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
