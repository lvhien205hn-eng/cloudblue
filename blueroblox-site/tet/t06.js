(function () {
  if (document.documentElement.classList.contains('tt06')) return;
  document.documentElement.classList.add('tt06');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function burst(cx, cy, r, c1, c2, dl) {
    var rays = '';
    for (var i = 0; i < 16; i++) {
      var a = (i * 22.5) * Math.PI / 180;
      var x1 = (Math.cos(a) * r * 0.22).toFixed(1), y1 = (Math.sin(a) * r * 0.22).toFixed(1);
      var x2 = (Math.cos(a) * r).toFixed(1), y2 = (Math.sin(a) * r).toFixed(1);
      var xm = (Math.cos(a) * r * 0.65).toFixed(1), ym = (Math.sin(a) * r * 0.65).toFixed(1);
      var col = (i % 2 === 0) ? c1 : c2;
      rays += '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + col + '" stroke-width="2.8" stroke-linecap="round"/>' +
              '<circle cx="' + x2 + '" cy="' + y2 + '" r="3.4" fill="' + col + '"/>' +
              '<circle cx="' + xm + '" cy="' + ym + '" r="1.8" fill="#ffffff" opacity="0.85"/>';
    }
    return '<g class="tt06-fw" style="--dl:' + dl + 's" transform="translate(' + cx + ',' + cy + ')">' +
      '<circle cx="0" cy="0" r="' + (r * 0.85).toFixed(1) + '" fill="' + c1 + '" opacity="0.26"/>' +
      rays + '<circle cx="0" cy="0" r="4.5" fill="#fffbeb"/></g>';
  }
  function skySvg() {
    // Khung 480x360 khop ty le .m3h-win -> 8 chum phao hoa ruc ro xung quanh vung ria, khong bi cat
    return '<svg viewBox="0 0 480 360" preserveAspectRatio="xMidYMid meet" width="100%" height="100%" xmlns="' + NS + '">' +
      burst(58, 66, 48, '#ff3b5c', '#fde047', -1.2) +
      burst(146, 84, 34, '#38bdf8', '#fef08a', -1.4) +
      burst(422, 68, 50, '#fbbf24', '#f472b6', -1.1) +
      burst(334, 86, 34, '#2dd4bf', '#fde047', -1.5) +
      burst(54, 212, 36, '#f472b6', '#ffffff', -1.0) +
      burst(428, 210, 40, '#ef4444', '#38bdf8', -1.3) +
      burst(240, 272, 26, '#fde047', '#fb7185', -1.2) +
      '</svg>';
  }
  function citySvg() {
    return '<svg viewBox="0 0 640 94" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt06-ct" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1e293b"/><stop offset="100%" stop-color="#070d1f"/></linearGradient></defs>' +
      '<!-- Cau Long Bien cach dieu ben trai -->' +
      '<path d="M0 78 Q35 50 70 78 Q105 50 140 78 Q175 50 210 78" fill="none" stroke="#38bdf8" stroke-width="2" opacity="0.55"/>' +
      '<line x1="0" y1="78" x2="220" y2="78" stroke="#60a5fa" stroke-width="2.5" opacity="0.5"/>' +
      '<!-- Bong nha thanh pho + cua so vang -->' +
      '<path d="M0 94 V64 H32 V52 H64 V68 H92 V46 H124 V66 H156 V56 H192 V74 H254 V58 H292 V76 H356 V60 H396 V48 H430 V66 H468 V42 H504 V64 H538 V52 H578 V68 H612 V54 H640 V94 Z" fill="url(#tt06-ct)"/>' +
      '<!-- Thap Rua cach dieu o giua -->' +
      '<g transform="translate(298,40)">' +
      '<rect x="10" y="34" width="32" height="18" fill="#0f172a" stroke="#fbbf24" stroke-width="1"/>' +
      '<path d="M4 34 Q26 24 48 34 Z" fill="#1e293b" stroke="#fbbf24" stroke-width="1"/>' +
      '<rect x="14" y="18" width="24" height="14" fill="#0f172a" stroke="#fbbf24" stroke-width="1"/>' +
      '<path d="M9 18 Q26 9 43 18 Z" fill="#1e293b" stroke="#fbbf24" stroke-width="1"/>' +
      '<rect x="19" y="8" width="14" height="9" fill="#0f172a" stroke="#fbbf24" stroke-width="0.9"/>' +
      '<path d="M16 8 L26 1 L36 8 Z" fill="#fbbf24"/>' +
      '<rect x="22" y="23" width="8" height="9" rx="3" fill="#fde047" opacity="0.85"/>' +
      '<rect x="22" y="39" width="8" height="10" rx="3" fill="#fde047" opacity="0.85"/>' +
      '</g>' +
      '<!-- Cua so sang am -->' +
      '<g fill="#fde047" opacity="0.8">' +
      '<rect x="38" y="58" width="5" height="6"/><rect x="48" y="58" width="5" height="6"/><rect x="98" y="53" width="6" height="6"/><rect x="110" y="53" width="6" height="6"/>' +
      '<rect x="104" y="65" width="6" height="6"/><rect x="404" y="54" width="6" height="6"/><rect x="416" y="54" width="6" height="6"/><rect x="476" y="48" width="6" height="7"/>' +
      '<rect x="488" y="48" width="6" height="7"/><rect x="476" y="60" width="6" height="7"/><rect x="546" y="58" width="6" height="6"/><rect x="558" y="58" width="6" height="6"/>' +
      '</g></svg>';
  }
  function titleBannerSvg() {
    return '<svg viewBox="0 0 250 38" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="10" y="4" width="230" height="30" rx="15" fill="rgba(11,29,74,0.72)" stroke="#fbbf24" stroke-width="1.6"/>' +
      '<text x="125" y="24.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="16" font-weight="800" fill="#fef08a">Giao Thừa 2027</text></svg>';
  }
  function miniFwSvg() {
    return '<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g transform="translate(18,18)">' +
      '<line x1="0" y1="-4" x2="0" y2="-14" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>' +
      '<line x1="0" y1="4" x2="0" y2="14" stroke="#ef4444" stroke-width="2.2" stroke-linecap="round"/>' +
      '<line x1="-4" y1="0" x2="-14" y2="0" stroke="#fbbf24" stroke-width="2.2" stroke-linecap="round"/>' +
      '<line x1="4" y1="0" x2="14" y2="0" stroke="#fbbf24" stroke-width="2.2" stroke-linecap="round"/>' +
      '<line x1="-3" y1="-3" x2="-10" y2="-10" stroke="#f472b6" stroke-width="2" stroke-linecap="round"/>' +
      '<line x1="3" y1="3" x2="10" y2="10" stroke="#f472b6" stroke-width="2" stroke-linecap="round"/>' +
      '<line x1="3" y1="-3" x2="10" y2="-10" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/>' +
      '<line x1="-3" y1="3" x2="-10" y2="10" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/>' +
      '<circle cx="0" cy="0" r="3.2" fill="#fef08a"/></g></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt06-layer');
    layer.appendChild(el('div', 'tt06-sky', skySvg()));
    layer.appendChild(el('div', 'tt06-title-svg', titleBannerSvg()));
    layer.appendChild(el('div', 'tt06-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt06-city', citySvg()));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt06-title-fw', miniFwSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt06) return;
      card.dataset.tt06 = '1';
      card.appendChild(el('div', 'tt06-card-fw', miniFwSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
