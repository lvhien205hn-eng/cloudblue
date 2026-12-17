(function () {
  if (document.documentElement.classList.contains('tt14')) return;
  document.documentElement.classList.add('tt14');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function geoSvg() {
    return '<svg viewBox="0 0 640 320" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Khoi hinh hoc bo tron pastel goc tren trai -->' +
      '<g class="tt14-pill" style="--dl:0s">' +
      '<rect x="-24" y="-22" width="150" height="86" rx="43" fill="#fbcfe8" opacity="0.82"/>' +
      '<rect x="18" y="32" width="110" height="44" rx="22" fill="#ccfbf1" opacity="0.88"/>' +
      '<circle cx="118" cy="24" r="20" fill="#fef3c7" opacity="0.9"/>' +
      '</g>' +
      '<!-- Khoi hinh hoc pastel goc duoi phai & duoi trai -->' +
      '<g class="tt14-pill" style="--dl:-2.2s">' +
      '<rect x="510" y="246" width="156" height="92" rx="46" fill="#fef3c7" opacity="0.86"/>' +
      '<rect x="466" y="274" width="112" height="54" rx="27" fill="#fbcfe8" opacity="0.85"/>' +
      '<circle cx="592" cy="240" r="24" fill="#ccfbf1" opacity="0.82"/>' +
      '</g>' +
      '<rect x="-18" y="262" width="128" height="68" rx="34" fill="#fff7ed" opacity="0.84"/>' +
      '<circle cx="94" cy="284" r="18" fill="#fbcfe8" opacity="0.8"/></svg>';
  }
  function textSvg() {
    return '<svg viewBox="0 0 210 34" width="100%" height="100%" xmlns="' + NS + '">' +
      '<rect x="12" y="3" width="186" height="28" rx="14" fill="rgba(255,247,237,0.88)" stroke="#f472b6" stroke-width="1.3"/>' +
      '<text x="105" y="22.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="14.5" font-weight="600" letter-spacing="2.4" fill="#be185d">Xuân 2027</text></svg>';
  }
  function miniPastelSvg() {
    return '<svg viewBox="0 0 34 34" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="17" cy="17" r="13" fill="#fff7ed" stroke="#f472b6" stroke-width="1.4"/>' +
      '<circle cx="17" cy="10" r="4" fill="#fbcfe8"/><circle cx="24" cy="17" r="4" fill="#fef3c7"/>' +
      '<circle cx="17" cy="24" r="4" fill="#ccfbf1"/><circle cx="10" cy="17" r="4" fill="#f9a8d4"/>' +
      '<circle cx="17" cy="17" r="3" fill="#f472b6"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt14-layer');
    layer.appendChild(el('div', 'tt14-geo', geoSvg()));
    var dao = el('img', 'tt14-dao'); dao.src = '/tet/img/dao.webp?v=1'; dao.alt = '';
    layer.appendChild(dao);
    layer.appendChild(el('div', 'tt14-txt', textSvg()));
    layer.appendChild(el('div', 'tt14-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt14-title-ic', miniPastelSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt14) return;
      card.dataset.tt14 = '1';
      card.appendChild(el('div', 'tt14-card-ic', miniPastelSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
