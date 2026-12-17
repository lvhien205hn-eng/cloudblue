(function () {
  if (document.documentElement.classList.contains('tt15')) return;
  document.documentElement.classList.add('tt15');
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }
  function skySvg() {
    return '<svg viewBox="0 0 640 96" preserveAspectRatio="xMidYMin slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<!-- Trang non vang -->' +
      '<path d="M56 16 A22 22 0 1 0 74 52 A17 17 0 1 1 56 16 Z" fill="#fef08a" stroke="#f59e0b" stroke-width="1"/>' +
      '<!-- Cac ngoi sao dem 30 -->' +
      '<circle class="tt15-star" style="--dl:-0.2s" cx="122" cy="24" r="2.2" fill="#fef9c3"/>' +
      '<circle class="tt15-star" style="--dl:-1.4s" cx="176" cy="46" r="1.8" fill="#fde68a"/>' +
      '<circle class="tt15-star" style="--dl:-0.8s" cx="482" cy="26" r="2.4" fill="#fef9c3"/>' +
      '<circle class="tt15-star" style="--dl:-1.9s" cx="546" cy="42" r="2" fill="#fde68a"/>' +
      '<circle class="tt15-star" style="--dl:-0.5s" cx="592" cy="22" r="2.5" fill="#fef08a"/>' +
      '<circle class="tt15-star" style="--dl:-1.1s" cx="428" cy="18" r="1.6" fill="#fffbeb"/>' +
      '</svg>';
  }
  function hearthSvg() {
    return '<svg viewBox="0 0 640 118" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '"><defs>' +
      '<linearGradient id="tt15-pot" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#92400e"/><stop offset="45%" stop-color="#d97706"/><stop offset="100%" stop-color="#78350f"/></linearGradient>' +
      '<linearGradient id="tt15-fl" x1="0" y1="1" x2="0" y2="0"><stop offset="0%" stop-color="#dc2626"/><stop offset="55%" stop-color="#f97316"/><stop offset="100%" stop-color="#fef08a"/></linearGradient></defs>' +
      '<!-- Bep lua + 3 ong dau rau goc duoi trai -->' +
      '<g transform="translate(26,30)">' +
      '<ellipse cx="64" cy="80" rx="56" ry="12" fill="#451a03" opacity="0.8"/>' +
      '<line x1="20" y1="78" x2="108" y2="70" stroke="#78350f" stroke-width="8" stroke-linecap="round"/>' +
      '<line x1="24" y1="70" x2="104" y2="80" stroke="#5c2d0c" stroke-width="7" stroke-linecap="round"/>' +
      '<path class="tt15-flame" style="--dl:-0.2s" d="M40 72 C34 48 54 32 62 12 C72 34 90 48 84 72 Z" fill="url(#tt15-fl)"/>' +
      '<path class="tt15-flame" style="--dl:-0.7s" d="M50 72 C48 56 58 46 64 34 C72 48 78 58 74 72 Z" fill="#fef08a" opacity="0.9"/>' +
      '<path d="M22 76 Q26 56 36 58 Q40 68 38 78 Z M88 78 Q92 56 102 58 Q106 68 102 78 Z M54 82 Q60 66 70 68 Q74 76 70 84 Z" fill="#9a3412" stroke="#451a03" stroke-width="1.3"/>' +
      '<circle class="tt15-ember" style="--dl:-0.4s" cx="52" cy="36" r="2.2" fill="#fde047"/>' +
      '<circle class="tt15-ember" style="--dl:-1.3s" cx="72" cy="30" r="2" fill="#fb923c"/>' +
      '<circle class="tt15-ember" style="--dl:-2.0s" cx="62" cy="24" r="1.8" fill="#fef08a"/>' +
      '</g>' +
      '<!-- Noi banh chung dong dang soi + hoi nuoc boc len goc duoi phai -->' +
      '<g transform="translate(474,18)">' +
      '<path class="tt15-steam" style="--dl:-0.3s" d="M48 24 C40 12 56 4 48 -6" fill="none" stroke="#fef3c7" stroke-width="3" stroke-linecap="round"/>' +
      '<path class="tt15-steam" style="--dl:-1.4s" d="M72 22 C64 10 80 2 72 -8" fill="none" stroke="#fef3c7" stroke-width="3" stroke-linecap="round"/>' +
      '<path class="tt15-steam" style="--dl:-0.9s" d="M96 26 C88 14 104 6 96 -4" fill="none" stroke="#fde68a" stroke-width="2.5" stroke-linecap="round"/>' +
      '<!-- Lua duoi day noi -->' +
      '<path class="tt15-flame" style="--dl:-0.5s" d="M46 92 C44 76 62 72 72 62 C82 74 100 76 96 92 Z" fill="url(#tt15-fl)"/>' +
      '<line x1="28" y1="92" x2="116" y2="88" stroke="#78350f" stroke-width="7" stroke-linecap="round"/>' +
      '<!-- Than noi dong -->' +
      '<rect x="30" y="34" width="84" height="48" rx="10" fill="url(#tt15-pot)" stroke="#451a03" stroke-width="1.8"/>' +
      '<path d="M22 44 C14 44 14 58 22 58 L30 58 V44 Z M122 44 C130 44 130 58 122 58 L114 58 V44 Z" fill="#b45309" stroke="#451a03" stroke-width="1.5"/>' +
      '<ellipse cx="72" cy="34" rx="44" ry="8" fill="#f59e0b" stroke="#451a03" stroke-width="1.6"/>' +
      '<path d="M62 28 Q72 18 82 28" fill="none" stroke="#fef08a" stroke-width="3" stroke-linecap="round"/>' +
      '<!-- Banh chung lo tren mieng noi -->' +
      '<rect x="44" y="46" width="22" height="22" rx="3" fill="#15803d" opacity="0.35"/>' +
      '</g></svg>';
  }
  function miniFlameSvg() {
    return '<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M18 4 C24 12 28 18 26 26 C24 31 20 33 18 33 C14 33 10 30 10 24 C10 18 14 12 18 4 Z" fill="#f97316" stroke="#9a3412" stroke-width="1.4"/>' +
      '<path d="M18 14 C21 19 23 23 22 27 C21 30 19 31 18 31 C16 31 14 29 14 25 C14 21 16 18 18 14 Z" fill="#fef08a"/></svg>';
  }
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'tt15-layer');
    layer.appendChild(el('div', 'tt15-sky', skySvg()));
    layer.appendChild(el('div', 'tt15-hny', 'Happy New Year 2027'));
    layer.appendChild(el('div', 'tt15-hearth', hearthSvg()));
    win.appendChild(layer);
  }
  var tIcon = el('span', 'tt15-title-ic', miniFlameSvg());
  function decTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && tIcon.parentNode !== ct) ct.prepend(tIcon);
  }
  decTitle();
  var ct = document.getElementById('cat-title');
  if (ct && typeof MutationObserver !== 'undefined') new MutationObserver(decTitle).observe(ct, { childList: true });
  function decCards() {
    document.querySelectorAll('#grid > article').forEach(function (card) {
      if (card.dataset.tt15) return;
      card.dataset.tt15 = '1';
      card.appendChild(el('div', 'tt15-card-ic', miniFlameSvg()));
    });
  }
  decCards();
  var g = document.getElementById('grid');
  if (g && typeof MutationObserver !== 'undefined') new MutationObserver(decCards).observe(g, { childList: true });
})();
