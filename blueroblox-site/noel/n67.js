(function () {
  if (document.documentElement.classList.contains('nn67')) return;
  document.documentElement.classList.add('nn67');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function festoonSvg(uid, withSanta) {
    var row1 = [
      [34, 22, '#ef4444', 'a'], [94, 34, '#fde047', 'b'], [158, 38, '#22c55e', 'a'],
      [224, 32, '#ef4444', 'b'], [288, 22, '#38bdf8', 'a'], [352, 32, '#fde047', 'b'],
      [416, 38, '#ef4444', 'a'], [480, 34, '#22c55e', 'b'], [544, 26, '#fde047', 'a'],
      [604, 18, '#ef4444', 'b']
    ];
    var row2 = [
      [64, 18, '#fde047', 'b'], [128, 24, '#ef4444', 'a'], [194, 20, '#fde047', 'b'],
      [260, 14, '#22c55e', 'a'], [326, 22, '#ef4444', 'b'], [392, 24, '#fde047', 'a'],
      [458, 20, '#38bdf8', 'b'], [524, 16, '#ef4444', 'a'], [586, 22, '#22c55e', 'b']
    ];
    var out =
      '<svg viewBox="0 0 640 ' + (withSanta ? 112 : 54) + '" preserveAspectRatio="' + (withSanta ? 'xMidYMin slice' : 'none') + '" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn67-glow-' + uid + '" cx="50%" cy="50%" r="50%">' +
      '<stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>' +
      '<stop offset="45%" stop-color="#fde047" stop-opacity="0.45"/>' +
      '<stop offset="100%" stop-color="#fde047" stop-opacity="0"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn67-sr-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Back draped festoon wire -->' +
      '<path d="M0 12 Q140 32 260 12 Q390 34 524 14 Q585 26 640 12" fill="none" stroke="#334155" stroke-width="2"/>' +
      '<!-- Front deeper draped festoon wire -->' +
      '<path d="M0 10 Q158 54 290 20 Q426 54 640 12" fill="none" stroke="#1e293b" stroke-width="2.6"/>';
    row2.forEach(function (b) {
      out +=
        '<g class="nn67-bulb-' + b[3] + '">' +
        '<circle cx="' + b[0] + '" cy="' + (b[1] + 5) + '" r="10" fill="url(#nn67-glow-' + uid + ')" opacity="0.52"/>' +
        '<circle cx="' + b[0] + '" cy="' + (b[1] + 5) + '" r="4.4" fill="' + b[2] + '" stroke="#ffffff" stroke-width="0.6"/>' +
        '</g>';
    });
    row1.forEach(function (b) {
      out +=
        '<g class="nn67-bulb-' + b[3] + '">' +
        '<circle cx="' + b[0] + '" cy="' + (b[1] + 7) + '" r="14" fill="url(#nn67-glow-' + uid + ')" opacity="0.7"/>' +
        '<rect x="' + (b[0] - 2.2) + '" y="' + (b[1] - 2) + '" width="4.4" height="4.5" rx="1" fill="#475569"/>' +
        '<circle cx="' + b[0] + '" cy="' + (b[1] + 7) + '" r="5.6" fill="' + b[2] + '" stroke="#fffbeb" stroke-width="0.7"/>' +
        '<circle cx="' + (b[0] - 1.6) + '" cy="' + (b[1] + 5.2) + '" r="1.5" fill="#ffffff" opacity="0.8"/>' +
        '</g>';
    });
    if (withSanta) {
      out +=
        '<!-- Cute miniature Santa Claus sitting joyfully right on the dipped LED wire! -->' +
        '<g transform="translate(454,10)">' +
        '<g class="nn67-santa-bob">' +
        '<!-- Dangling legs & black boots below wire -->' +
        '<path d="M24 62 L20 82" stroke="#c8102e" stroke-width="8" stroke-linecap="round"/>' +
        '<path d="M40 62 L44 82" stroke="#c8102e" stroke-width="8" stroke-linecap="round"/>' +
        '<rect x="13" y="79" width="13" height="9" rx="3.5" fill="#0f172a"/>' +
        '<rect x="38" y="79" width="13" height="9" rx="3.5" fill="#0f172a"/>' +
        '<!-- Plump red coat torso -->' +
        '<ellipse cx="32" cy="52" rx="18" ry="16" fill="url(#nn67-sr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
        '<rect x="14" y="51" width="36" height="6" fill="#1e293b"/>' +
        '<rect x="27" y="49" width="10" height="10" rx="2" fill="#fde047" stroke="#92400e" stroke-width="1"/>' +
        '<rect x="14" y="61" width="36" height="6" rx="3" fill="#ffffff"/>' +
        '<!-- Little hand holding a glowing red gift -->' +
        '<g transform="translate(-14,34)">' +
        '<rect x="2" y="8" width="24" height="19" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.2"/>' +
        '<rect x="0" y="4" width="28" height="6" rx="2" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.2"/>' +
        '<rect x="11" y="4" width="5" height="23" fill="#fde047"/>' +
        '<rect x="2" y="15" width="24" height="4" fill="#fde047"/>' +
        '</g>' +
        '<!-- Waving right arm -->' +
        '<path d="M46 46 C58 40 64 30 64 22" fill="none" stroke="#c8102e" stroke-width="8" stroke-linecap="round"/>' +
        '<circle cx="64" cy="20" r="5" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
        '<!-- Rosy face & fluffy beard -->' +
        '<circle cx="32" cy="28" r="14" fill="#fbd1bc" stroke="#d99272" stroke-width="1.1"/>' +
        '<circle cx="27" cy="26" r="2" fill="#1e293b"/><circle cx="37" cy="26" r="2" fill="#1e293b"/>' +
        '<circle cx="24" cy="30" r="2.6" fill="#fb7185" opacity="0.55"/><circle cx="40" cy="30" r="2.6" fill="#fb7185" opacity="0.55"/>' +
        '<path d="M18 31 C16 44 24 52 32 52 C40 52 48 44 46 31 C40 36 24 36 18 31 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
        '<circle cx="32" cy="30" r="3" fill="#ef4444"/>' +
        '<!-- Red Santa Hat -->' +
        '<path d="M17 22 C19 6 35 2 48 9 C54 12 56 18 52 24 C44 20 34 19 17 22 Z" fill="url(#nn67-sr-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
        '<rect x="15" y="18" width="34" height="7" rx="3.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
        '<circle cx="53" cy="23" r="4.8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
        '</g></g>';
    }
    out += '</svg>';
    return out;
  }

  function leftBaublesSvg(uid) {
    return (
      '<svg viewBox="0 0 120 130" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<radialGradient id="nn67-br-' + uid + '" cx="34%" cy="28%" r="65%">' +
      '<stop offset="0%" stop-color="#fecaca"/><stop offset="42%" stop-color="#e11d2e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</radialGradient>' +
      '<radialGradient id="nn67-bg-' + uid + '" cx="34%" cy="28%" r="65%">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="45%" stop-color="#f5b400"/><stop offset="100%" stop-color="#92400e"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<!-- Left tall red glossy bauble -->' +
      '<g class="nn67-bauble-sway" style="--dl:-0.2s">' +
      '<line x1="34" y1="0" x2="34" y2="56" stroke="#fde68a" stroke-width="2"/>' +
      '<rect x="28" y="54" width="12" height="7" rx="2" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="34" cy="82" r="22" fill="url(#nn67-br-' + uid + ')" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<path d="M16 84 Q34 94 52 84" fill="none" stroke="#fde047" stroke-width="2.4" opacity="0.85"/>' +
      '<ellipse cx="26" cy="72" rx="5.5" ry="3.5" fill="#ffffff" opacity="0.52" transform="rotate(-26 26 72)"/>' +
      '</g>' +
      '<!-- Right gold glossy bauble -->' +
      '<g class="nn67-bauble-sway" style="--dl:-1.4s">' +
      '<line x1="78" y1="0" x2="78" y2="38" stroke="#fde68a" stroke-width="1.8"/>' +
      '<rect x="73" y="36" width="10" height="6" rx="2" fill="#c8102e"/>' +
      '<circle cx="78" cy="58" r="17" fill="url(#nn67-bg-' + uid + ')" stroke="#92400e" stroke-width="1.3"/>' +
      '<ellipse cx="72" cy="50" rx="4.5" ry="2.8" fill="#ffffff" opacity="0.62" transform="rotate(-24 72 50)"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function bottomGiftsSvg() {
    return (
      '<svg viewBox="0 0 640 92" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn67-gr" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient></defs>' +
      '<g transform="translate(56,22)">' +
      '<rect x="4" y="16" width="60" height="46" rx="5" fill="url(#nn67-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="9" width="66" height="11" rx="3.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="29" y="9" width="10" height="53" fill="#fde047"/>' +
      '<rect x="4" y="34" width="60" height="8" fill="#fde047"/>' +
      '<path d="M34 9 C22 -3 14 4 27 9 M34 9 C46 -3 54 4 41 9" fill="none" stroke="#f5b400" stroke-width="3.2" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(514,24)">' +
      '<rect x="4" y="14" width="58" height="44" rx="5" fill="url(#nn67-gr)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="8" width="64" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="28" y="8" width="9" height="50" fill="#fde047"/>' +
      '<rect x="4" y="32" width="58" height="8" fill="#fde047"/>' +
      '<path d="M32 8 C21 -3 14 4 26 8 M32 8 C43 -3 50 4 38 8" fill="none" stroke="#f5b400" stroke-width="3" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(456,42)">' +
      '<rect x="3" y="10" width="46" height="32" rx="4" fill="#15803d" stroke="#14532d" stroke-width="1.4"/>' +
      '<rect x="1" y="5" width="50" height="8" rx="2.5" fill="#16a34a" stroke="#14532d" stroke-width="1.4"/>' +
      '<rect x="22" y="5" width="7" height="37" fill="#fde047"/>' +
      '<rect x="3" y="23" width="46" height="6" fill="#fde047"/>' +
      '<path d="M25 5 C17 -2 11 3 20 5 M25 5 C33 -2 39 3 30 5" fill="none" stroke="#ef4444" stroke-width="2.6" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 38 40" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn67-mg-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient></defs>' +
      '<rect x="5" y="15" width="28" height="21" rx="3" fill="url(#nn67-mg-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="3" y="10" width="32" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="16" y="10" width="6" height="26" fill="#fde047"/>' +
      '<rect x="5" y="23" width="28" height="4.5" fill="#fde047"/>' +
      '<path d="M19 10 C12 2 7 7 14 10 M19 10 C26 2 31 7 24 10" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win dreamy bokeh & festoon lights
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn67-win-layer');
    var bokehDots = [
      [8, 16, 36, 'rgba(239, 68, 68, 0.56)', 3.8, -0.2],
      [22, 10, 26, 'rgba(253, 224, 71, 0.58)', 4.2, -1.3],
      [36, 18, 32, 'rgba(34, 197, 94, 0.48)', 3.6, -0.7],
      [50, 12, 24, 'rgba(239, 68, 68, 0.52)', 4.0, -2.0],
      [66, 16, 34, 'rgba(253, 224, 71, 0.55)', 3.5, -0.9],
      [84, 14, 30, 'rgba(239, 68, 68, 0.54)', 4.4, -1.6],
      [92, 34, 24, 'rgba(56, 189, 248, 0.48)', 3.9, -0.4],
      [6, 46, 28, 'rgba(253, 224, 71, 0.5)', 4.1, -1.8],
      [14, 72, 34, 'rgba(34, 197, 94, 0.48)', 3.7, -0.6],
      [28, 82, 28, 'rgba(239, 68, 68, 0.54)', 4.3, -2.2],
      [44, 84, 32, 'rgba(253, 224, 71, 0.56)', 3.6, -1.1],
      [60, 82, 26, 'rgba(56, 189, 248, 0.46)', 4.0, -0.5],
      [76, 80, 34, 'rgba(239, 68, 68, 0.52)', 3.8, -1.5],
      [90, 68, 30, 'rgba(253, 224, 71, 0.52)', 4.2, -0.8],
      [18, 34, 20, 'rgba(253, 224, 71, 0.46)', 3.4, -1.9],
      [82, 46, 22, 'rgba(34, 197, 94, 0.44)', 3.9, -1.0]
    ];
    bokehDots.forEach(function (b, i) {
      var dot = el('span', 'nn67-bokeh' + (i >= 10 ? ' nn67-mob-hide' : ''));
      dot.style.left = b[0] + '%';
      dot.style.top = b[1] + '%';
      dot.style.width = b[2] + 'px';
      dot.style.height = b[2] + 'px';
      dot.style.background = b[3];
      dot.style.setProperty('--d', b[4] + 's');
      dot.style.setProperty('--dl', b[5] + 's');
      layer.appendChild(dot);
    });
    layer.appendChild(el('div', 'nn67-left-baubles', leftBaublesSvg('hero')));
    layer.appendChild(el('div', 'nn67-bottom-gifts', bottomGiftsSvg()));
    layer.appendChild(el('div', 'nn67-top-festoon', festoonSvg('hero', true)));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titleBauble = el('span', 'nn67-title-bauble', leftBaublesSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleBauble.parentNode !== ct) ct.appendChild(titleBauble);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop with 2 alternating LED festoon strings across top
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn67-shop-layer');
    sl.appendChild(el('div', 'nn67-shop-festoon', festoonSvg('shop', false)));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn67) return;
      card.dataset.nn67 = '1';
      card.appendChild(el('div', 'nn67-card-bauble', leftBaublesSvg('c' + idx)));
      card.appendChild(el('div', 'nn67-card-gift', miniGiftSvg('g' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
