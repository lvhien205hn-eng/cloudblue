(function () {
  if (document.documentElement.classList.contains('tt10')) return;
  document.documentElement.classList.add('tt10');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function drumSvg(uid) {
    return '<svg viewBox="0 0 110 94" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt10-dr-' + uid + '" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/></linearGradient></defs>' +
      '<path d="M26 86 L40 60 M84 86 L70 60" stroke="#78350f" stroke-width="5" stroke-linecap="round"/>' +
      '<ellipse cx="55" cy="54" rx="36" ry="26" fill="url(#tt10-dr-' + uid + ')" stroke="#fbbf24" stroke-width="2"/>' +
      '<ellipse cx="55" cy="40" rx="34" ry="15" fill="#fef3c7" stroke="#b45309" stroke-width="2"/>' +
      '<ellipse cx="55" cy="40" rx="22" ry="9" fill="none" stroke="#dc2626" stroke-width="1.3" opacity="0.65"/>' +
      '<circle cx="28" cy="52" r="2.3" fill="#fde047"/><circle cx="42" cy="58" r="2.3" fill="#fde047"/><circle cx="55" cy="60" r="2.3" fill="#fde047"/><circle cx="68" cy="58" r="2.3" fill="#fde047"/><circle cx="82" cy="52" r="2.3" fill="#fde047"/>' +
      '<g class="tt10-stick"><line x1="20" y1="12" x2="54" y2="38" stroke="#d97706" stroke-width="4" stroke-linecap="round"/><circle cx="20" cy="12" r="5" fill="#fde047" stroke="#92400e" stroke-width="1.2"/></g>' +
      '<line x1="90" y1="14" x2="62" y2="38" stroke="#d97706" stroke-width="4" stroke-linecap="round"/><circle cx="90" cy="14" r="5" fill="#fde047" stroke="#92400e" stroke-width="1.2"/>' +
      '</svg>';
  }
  function ribSvg() {
    return '<svg viewBox="0 0 250 40" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt10-rb" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></linearGradient></defs>' +
      '<rect x="12" y="5" width="226" height="30" rx="15" fill="url(#tt10-rb)" stroke="#fbbf24" stroke-width="2"/>' +
      '<text x="125" y="25.5" text-anchor="middle" font-family="Be Vietnam Pro, system-ui, sans-serif" font-size="16" font-weight="800" fill="#fef08a">Tết Đến Xuân Về</text></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt10-layer');
    var pts = [[6,16,'#fde047'],[14,28,'#ef4444'],[22,12,'#fbbf24'],[8,44,'#fbbf24'],[16,52,'#ef4444'],
               [84,14,'#ef4444'],[92,26,'#fde047'],[78,24,'#fbbf24'],[90,46,'#ef4444'],[82,56,'#fde047'],
               [26,76,'#fde047'],[72,72,'#ef4444'],[4,64,'#fbbf24'],[95,38,'#fde047']];
    pts.forEach(function (p, i) {
      var cf = el('div', 'tt10-cf', '<svg viewBox="0 0 12 12" width="11" height="11"><polygon points="6,0 12,6 6,12 0,6" fill="' + p[2] + '"/></svg>');
      cf.style.cssText = 'left:' + p[0] + '%;top:' + p[1] + '%;--dl:' + (-0.35 * i).toFixed(2) + 's';
      layer.appendChild(cf);
    });
    layer.appendChild(el('div', 'tt10-rib', ribSvg()));
    layer.appendChild(el('div', 'tt10-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt10-drum', drumSvg('m')));
    var lan = el('img', 'tt10-lan'); lan.src = '/tet/img/lan.webp?v=1'; lan.alt = '';
    layer.appendChild(lan);
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt10-title-dr', drumSvg('ttl'));
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, i) {
      if (card.dataset.tt10) return;
      card.dataset.tt10 = '1';
      card.appendChild(el('div', 'tt10-card-dr', drumSvg('c' + i)));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
