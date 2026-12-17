(function () {
  if (document.documentElement.classList.contains('tt12')) return;
  document.documentElement.classList.add('tt12');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function roadSvg() {
    return '<svg viewBox="0 0 640 34" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<pattern id="tt12-br" width="32" height="16" patternUnits="userSpaceOnUse">' +
      '<rect width="32" height="16" fill="#d6b99c"/>' +
      '<path d="M0 0 H32 M0 8 H32 M16 0 V8 M0 8 V16 M32 8 V16" stroke="#b08968" stroke-width="1.1"/></pattern></defs>' +
      '<rect x="0" y="6" width="640" height="28" fill="url(#tt12-br)"/>' +
      '<rect x="0" y="3" width="640" height="5" fill="#f5e6d3" stroke="#b08968" stroke-width="1"/></svg>';
  }
  function wheel(cx, cy) {
    var sp = '';
    for (var i = 0; i < 8; i++) {
      var a = i * 45 * Math.PI / 180;
      sp += '<line x1="0" y1="0" x2="' + (Math.cos(a) * 19).toFixed(1) + '" y2="' + (Math.sin(a) * 19).toFixed(1) + '" stroke="#e2e8f0" stroke-width="1.2"/>';
    }
    return '<g transform="translate(' + cx + ',' + cy + ')"><g class="tt12-wheel">' +
      '<circle cx="0" cy="0" r="20" fill="none" stroke="#334155" stroke-width="3.2"/>' +
      '<circle cx="0" cy="0" r="17" fill="none" stroke="#fbbf24" stroke-width="1.1"/>' +
      sp + '<circle cx="0" cy="0" r="3" fill="#c8102e"/></g></g>';
  }
  function bikeSvg() {
    return '<svg viewBox="0 0 164 112" width="100%" height="100%" xmlns="' + NS + '">' +
      wheel(40, 86) + wheel(126, 86) +
      '<!-- Khung xe dap co do son -->' +
      '<path d="M40 86 L68 56 L112 56 L126 86 M68 56 L80 86 L40 86 M80 86 L112 56 M112 56 L108 42 L119 40 M66 49 L76 49" fill="none" stroke="#c8102e" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<ellipse cx="66" cy="48" rx="9" ry="3.5" fill="#78350f"/>' +
      '<!-- Gio may sau + truoc day hoa mai va dao -->' +
      '<path d="M18 50 L54 50 L49 69 L23 69 Z" fill="#d97706" stroke="#78350f" stroke-width="1.5"/>' +
      '<path d="M22 56 H52 M24 62 H50 M30 50 V69 M42 50 V69" stroke="#fef3c7" stroke-width="1" opacity="0.6"/>' +
      '<path d="M116 42 L144 42 L140 60 L120 60 Z" fill="#d97706" stroke="#78350f" stroke-width="1.5"/>' +
      '<!-- Cum hoa mai vang & dao hong no ro tren gio -->' +
      '<g>' +
      '<circle cx="24" cy="44" r="7" fill="#f472b6" stroke="#be185d" stroke-width="1"/><circle cx="24" cy="44" r="2.2" fill="#fef08a"/>' +
      '<circle cx="36" cy="36" r="8" fill="#facc15" stroke="#b45309" stroke-width="1"/><circle cx="36" cy="36" r="2.5" fill="#dc2626"/>' +
      '<circle cx="48" cy="43" r="7.5" fill="#fb7185" stroke="#be185d" stroke-width="1"/><circle cx="48" cy="43" r="2.2" fill="#fef08a"/>' +
      '<circle cx="30" cy="46" r="6" fill="#fde047" stroke="#b45309" stroke-width="1"/><circle cx="30" cy="46" r="2" fill="#dc2626"/>' +
      '<circle cx="44" cy="34" r="6" fill="#f9a8d4" stroke="#be185d" stroke-width="1"/>' +
      '<circle cx="124" cy="36" r="7" fill="#facc15" stroke="#b45309" stroke-width="1"/><circle cx="124" cy="36" r="2.2" fill="#dc2626"/>' +
      '<circle cx="136" cy="34" r="7.5" fill="#f472b6" stroke="#be185d" stroke-width="1"/><circle cx="136" cy="34" r="2.2" fill="#fef08a"/>' +
      '<circle cx="130" cy="27" r="6" fill="#fde047" stroke="#b45309" stroke-width="1"/>' +
      '<path d="M16 42 Q26 24 38 30 M132 30 Q144 20 150 26" fill="none" stroke="#15803d" stroke-width="1.8" stroke-linecap="round"/>' +
      '</g></svg>';
  }
  function miniBasketSvg() {
    return '<svg viewBox="0 0 38 38" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="12" cy="14" r="6" fill="#f472b6" stroke="#be185d" stroke-width="1"/><circle cx="12" cy="14" r="2" fill="#fef08a"/>' +
      '<circle cx="24" cy="13" r="6.5" fill="#facc15" stroke="#b45309" stroke-width="1"/><circle cx="24" cy="13" r="2" fill="#dc2626"/>' +
      '<circle cx="18" cy="9" r="5.5" fill="#fbcfe8" stroke="#be185d" stroke-width="1"/>' +
      '<path d="M8 18 L30 18 L27 32 L11 32 Z" fill="#d97706" stroke="#78350f" stroke-width="1.4"/>' +
      '<path d="M10 23 H28 M11 28 H27" stroke="#fef3c7" stroke-width="1" opacity="0.65"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt12-layer');
    [[12,24,'#f472b6',-0.3],[22,16,'#facc15',-1.5],[78,20,'#f472b6',-0.8],[88,30,'#fde047',-2.1],[84,54,'#fbcfe8',-1.1]].forEach(function (p) {
      var pt = el('div', 'tt12-ptl', '<svg viewBox="0 0 14 14" width="14" height="14"><ellipse cx="7" cy="7" rx="5.5" ry="3.6" fill="' + p[2] + '" stroke="#fff" stroke-width="0.8"/></svg>');
      pt.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + p[3] + 's';
      layer.appendChild(pt);
    });
    layer.appendChild(el('div', 'tt12-road', roadSvg()));
    layer.appendChild(el('div', 'tt12-bike', bikeSvg()));
    layer.appendChild(el('div', 'tt12-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt12-title-fl', miniBasketSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt12) return;
      card.dataset.tt12 = '1';
      card.appendChild(el('div', 'tt12-card-fl', miniBasketSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
