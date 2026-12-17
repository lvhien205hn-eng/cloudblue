(function () {
  if (document.documentElement.classList.contains('tt18')) return;
  document.documentElement.classList.add('tt18');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function neonSvg() {
    return '<svg viewBox="0 0 480 360" preserveAspectRatio="xMidYMid meet" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Duong mach dien PCB noi cac bieu tuong -->' +
      '<g fill="none" stroke="#38bdf8" stroke-width="1.7" opacity="0.7">' +
      '<path d="M0 98 H42 L68 124 H104"/><circle cx="104" cy="124" r="3.4" fill="#38bdf8"/>' +
      '<path d="M0 282 H58 L84 306 H154"/><circle cx="154" cy="306" r="3.4" fill="#2dd4bf"/>' +
      '<path d="M480 98 H436 L410 124 H376"/><circle cx="376" cy="124" r="3.4" fill="#fde047"/>' +
      '<path d="M480 282 H422 L396 306 H326"/><circle cx="326" cy="306" r="3.4" fill="#fb7185"/>' +
      '<path d="M104 34 H184 L202 52"/><circle cx="202" cy="52" r="3" fill="#fde047"/>' +
      '<path d="M376 34 H296 L278 52"/><circle cx="278" cy="52" r="3" fill="#fb7185"/>' +
      '</g>' +
      '<!-- Den long neon do ben trai -->' +
      '<g class="tt18-glow-r tt18-pulse" style="--dl:-0.2s" transform="translate(56,34)" fill="none" stroke="#fb7185" stroke-width="2.8" stroke-linecap="round">' +
      '<line x1="0" y1="-34" x2="0" y2="0"/><rect x="-12" y="0" width="24" height="6" rx="2"/>' +
      '<ellipse cx="0" cy="30" rx="23" ry="25"/><path d="M0 4 C-11 18 -11 42 0 55 M0 4 C11 18 11 42 0 55" opacity="0.8"/>' +
      '<rect x="-10" y="55" width="20" height="5" rx="2"/><path d="M-5 60 V76 M0 60 V80 M5 60 V76"/></g>' +
      '<!-- Bong mai neon vang ben phai -->' +
      '<g class="tt18-glow-y tt18-pulse" style="--dl:-1.2s" transform="translate(422,68)" fill="none" stroke="#fde047" stroke-width="2.6">' +
      '<circle cx="0" cy="-18" r="11"/><circle cx="17" cy="-6" r="11"/><circle cx="11" cy="15" r="11"/>' +
      '<circle cx="-11" cy="15" r="11"/><circle cx="-17" cy="-6" r="11"/><circle cx="0" cy="0" r="6" stroke="#fb7185"/></g>' +
      '<!-- Chu neon 2027 xanh ngoc o day giua -->' +
      '<g class="tt18-glow-c tt18-pulse" style="--dl:-0.7s">' +
      '<text x="240" y="330" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="42" font-weight="900" letter-spacing="8" fill="none" stroke="#2dd4bf" stroke-width="2.5">2027</text>' +
      '<text x="240" y="330" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="42" font-weight="900" letter-spacing="8" fill="#ccfbf1" opacity="0.25">2027</text>' +
      '</g></svg>';
  }
  function miniNeonSvg() {
    return '<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="' + NS + '">' +
      '<circle cx="18" cy="18" r="14" fill="#0b1c48" stroke="#38bdf8" stroke-width="1.6"/>' +
      '<g transform="translate(18,18)" fill="none" stroke="#fde047" stroke-width="1.8">' +
      '<circle cx="0" cy="-6" r="3.6"/><circle cx="5.7" cy="-2" r="3.6"/><circle cx="3.5" cy="5" r="3.6"/>' +
      '<circle cx="-3.5" cy="5" r="3.6"/><circle cx="-5.7" cy="-2" r="3.6"/><circle cx="0" cy="0" r="2.2" stroke="#fb7185"/></g></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt18-layer');
    layer.appendChild(el('div', 'tt18-svg', neonSvg()));
    layer.appendChild(el('div', 'tt18-hny', 'Happy New Year 2027'));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt18-title-n', miniNeonSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt18) return;
      card.dataset.tt18 = '1';
      card.appendChild(el('div', 'tt18-card-n', miniNeonSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
