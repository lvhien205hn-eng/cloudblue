(function () {
  if (document.documentElement.classList.contains('nn45')) return;
  document.documentElement.classList.add('nn45');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function lightsWireSvg(w, h, count) {
    var pts = [];
    for (var i = 0; i <= count; i++) {
      var x = (w / count) * i;
      var sag = (i % 2 === 1) ? h * 0.56 : h * 0.24;
      pts.push([x, sag]);
    }
    var wire = 'M0 ' + (h * 0.22);
    for (var j = 1; j < pts.length; j++) {
      var prev = pts[j - 1], cur = pts[j];
      var mx = (prev[0] + cur[0]) / 2;
      wire += ' Q' + mx.toFixed(1) + ' ' + Math.max(prev[1], cur[1]).toFixed(1) + ' ' + cur[0].toFixed(1) + ' ' + cur[1].toFixed(1);
    }
    var bulbs = '';
    for (var k = 1; k < pts.length; k++) {
      var bx = pts[k][0] - (w / count) * 0.5;
      var by = (pts[k - 1][1] + pts[k][1]) * 0.52 + 4;
      var isRed = k % 2 === 1;
      var col = isRed ? '#ef4444' : '#fde047';
      var halo = isRed ? '#e11d2e' : '#f5b400';
      var cls = isRed ? 'nn45-bulb-red' : 'nn45-bulb-gold';
      bulbs +=
        '<g class="' + cls + '">' +
        '<circle cx="' + bx.toFixed(1) + '" cy="' + (by + 6).toFixed(1) + '" r="9" fill="' + halo + '" opacity="0.28"/>' +
        '<rect x="' + (bx - 2.2).toFixed(1) + '" y="' + (by - 1).toFixed(1) + '" width="4.4" height="4" rx="1" fill="#451a03"/>' +
        '<ellipse cx="' + bx.toFixed(1) + '" cy="' + (by + 6.5).toFixed(1) + '" rx="4.2" ry="6" fill="' + col + '" stroke="#7f1d1d" stroke-width="0.6"/>' +
        '<circle cx="' + (bx - 1.2).toFixed(1) + '" cy="' + (by + 4.5).toFixed(1) + '" r="1.2" fill="#ffffff" opacity="0.8"/>' +
        '</g>';
    }
    return (
      '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="' + wire + '" fill="none" stroke="#1e293b" stroke-width="2" opacity="0.78"/>' +
      bulbs +
      '</svg>'
    );
  }

  function miniChimneySvg(uid) {
    return (
      '<svg viewBox="0 0 48 52" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn45-br-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#dc2626"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient></defs>' +
      '<!-- Santa legs & black boots sticking out -->' +
      '<g class="nn45-boot-l"><rect x="13" y="10" width="9" height="14" rx="3" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<rect x="12" y="11" width="11" height="4" rx="2" fill="#ffffff"/>' +
      '<path d="M12 11 L21 11 L21 4 L9 4 C6 4 6 11 12 11 Z" fill="#1e293b"/></g>' +
      '<g class="nn45-boot-r"><rect x="26" y="8" width="9" height="16" rx="3" fill="#c8102e" stroke="#7f1d1d" stroke-width="1"/>' +
      '<rect x="25" y="9" width="11" height="4" rx="2" fill="#ffffff"/>' +
      '<path d="M26 9 L35 9 L35 2 L39 2 C42 2 42 9 35 9 Z" fill="#1e293b"/></g>' +
      '<!-- Brick chimney body -->' +
      '<rect x="10" y="24" width="28" height="24" rx="2" fill="url(#nn45-br-' + uid + ')" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<path d="M10 32 L38 32 M10 40 L38 40 M20 24 L20 32 M30 32 L30 40 M18 40 L18 48" stroke="#fecaca" stroke-width="1" opacity="0.55"/>' +
      '<!-- Snow rim -->' +
      '<path d="M7 22 L41 22 C43 22 43 27 39 27 Q31 29 24 26 Q16 29 9 27 C5 27 5 22 7 22 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Hero sky window (.m3h-win)
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn45-win-layer');
    layer.appendChild(el('div', 'nn45-top-lights', lightsWireSvg(620, 52, 12)));

    // Snowy red-brick rooftop + chimney + Santa's boots & trousers + smoke puffs + roof gift + red-gold roof lights
    layer.appendChild(el('div', 'nn45-roof-scene',
      '<svg viewBox="0 0 640 162" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn45-roofg" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#c8102e"/><stop offset="55%" stop-color="#991b1b"/><stop offset="100%" stop-color="#6b0f1a"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn45-chimg" x1="0" y1="0" x2="1" y2="0">' +
      '<stop offset="0%" stop-color="#dc2626"/><stop offset="55%" stop-color="#b91c1c"/><stop offset="100%" stop-color="#7f1d1d"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn45-gold" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#fef9c3"/><stop offset="50%" stop-color="#f5b400"/><stop offset="100%" stop-color="#b45309"/>' +
      '</linearGradient>' +
      '</defs>' +

      '<!-- Fluffy white chimney smoke puffs rising gently from right chimney -->' +
      '<g class="nn45-smoke" style="--d:4.4s;--dl:-0.4s"><circle cx="540" cy="36" r="14" fill="#ffffff" opacity="0.82"/><circle cx="556" cy="30" r="11" fill="#f8fafc" opacity="0.78"/></g>' +
      '<g class="nn45-smoke" style="--d:4.8s;--dl:-1.9s"><circle cx="526" cy="18" r="12" fill="#ffffff" opacity="0.72"/><circle cx="540" cy="12" r="9" fill="#f1f5f9" opacity="0.65"/></g>' +

      '<!-- Santa\'s red trousers with fluffy white fur trim + shiny black boots sticking out of brick chimney -->' +
      '<g transform="translate(508,18)">' +
      '<!-- Left leg & boot -->' +
      '<g class="nn45-boot-l">' +
      '<path d="M18 58 L14 26 L34 26 L36 58 Z" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="11" y="21" width="26" height="9" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M14 22 L33 22 L33 6 L8 6 C2 6 0 18 10 22 Z" fill="#1e293b" stroke="#0f172a" stroke-width="1.4"/>' +
      '<rect x="20" y="10" width="8" height="7" rx="1.5" fill="url(#nn45-gold)" stroke="#92400e" stroke-width="0.9"/>' +
      '<path d="M10 11 L16 11" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" opacity="0.7"/>' +
      '</g>' +
      '<!-- Right leg & boot -->' +
      '<g class="nn45-boot-r">' +
      '<path d="M46 58 L48 22 L68 22 L64 58 Z" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.6"/>' +
      '<rect x="45" y="18" width="26" height="9" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M47 19 L66 19 L66 3 L74 3 C81 3 82 15 72 19 Z" fill="#1e293b" stroke="#0f172a" stroke-width="1.4"/>' +
      '<rect x="52" y="7" width="8" height="7" rx="1.5" fill="url(#nn45-gold)" stroke="#92400e" stroke-width="0.9"/>' +
      '<path d="M68 8 L74 8" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" opacity="0.7"/>' +
      '</g>' +
      '</g>' +

      '<!-- Sturdy Red-Brick Chimney -->' +
      '<rect x="502" y="70" width="96" height="62" rx="3" fill="url(#nn45-chimg)" stroke="#7f1d1d" stroke-width="1.8"/>' +
      '<!-- Brick mortar lines -->' +
      '<g stroke="#fecaca" stroke-width="1.4" opacity="0.55">' +
      '<line x1="502" y1="86" x2="598" y2="86"/><line x1="502" y1="102" x2="598" y2="102"/><line x1="502" y1="118" x2="598" y2="118"/>' +
      '<line x1="526" y1="70" x2="526" y2="86"/><line x1="568" y1="70" x2="568" y2="86"/>' +
      '<line x1="514" y1="86" x2="514" y2="102"/><line x1="548" y1="86" x2="548" y2="102"/><line x1="580" y1="86" x2="580" y2="102"/>' +
      '<line x1="532" y1="102" x2="532" y2="118"/><line x1="566" y1="102" x2="566" y2="118"/>' +
      '</g>' +
      '<!-- Thick snow cap on chimney rim -->' +
      '<path d="M494 66 L606 66 C610 66 610 78 600 78 Q584 84 568 76 Q550 86 532 77 Q514 84 500 78 C490 78 490 66 494 66 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>' +

      '<!-- Red Gift Box sitting beside chimney on left roof -->' +
      '<g transform="translate(52,66)">' +
      '<rect x="4" y="14" width="54" height="42" rx="4" fill="#e11d2e" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="1" y="7" width="60" height="10" rx="3" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="26" y="7" width="10" height="49" fill="url(#nn45-gold)"/>' +
      '<rect x="4" y="30" width="54" height="8" fill="url(#nn45-gold)"/>' +
      '<path d="M31 7 C20 -4 12 3 24 7 Z M31 7 C42 -4 50 3 38 7 Z" fill="url(#nn45-gold)" stroke="#92400e" stroke-width="1"/>' +
      '</g>' +

      '<!-- Red-Brick Sloped Roof across bottom of .m3h-win -->' +
      '<path d="M-8 162 L-8 118 Q160 100 320 112 Q480 124 648 108 L648 162 Z" fill="url(#nn45-roofg)" stroke="#580716" stroke-width="1.8"/>' +
      '<!-- Shingle brick texture lines -->' +
      '<path d="M0 134 Q160 118 320 130 Q480 140 640 126 M0 150 Q160 136 320 146 Q480 154 640 142" fill="none" stroke="#fecaca" stroke-width="1.4" stroke-dasharray="16 12" opacity="0.38"/>' +
      '<!-- Fluffy white snow blanket draping roof edge -->' +
      '<path d="M-8 118 Q80 104 164 114 Q246 124 324 112 Q410 104 494 116 Q574 126 648 108 L648 124 Q584 138 518 126 Q442 138 368 124 Q284 138 202 124 Q112 136 36 126 L-8 132 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>' +

      '<!-- String of glowing Red & Gold fairy bulbs along the snowy roof eaves -->' +
      '<path d="M0 124 Q80 144 160 126 Q240 144 320 126 Q400 144 480 126 Q560 144 640 124" fill="none" stroke="#1e293b" stroke-width="2" opacity="0.8"/>' +
      '<g class="nn45-bulb-red"><circle cx="44" cy="136" r="8" fill="#ef4444" opacity="0.35"/><circle cx="44" cy="136" r="4.5" fill="#ef4444"/>' +
      '<circle cx="198" cy="137" r="8" fill="#ef4444" opacity="0.35"/><circle cx="198" cy="137" r="4.5" fill="#ef4444"/>' +
      '<circle cx="358" cy="137" r="8" fill="#ef4444" opacity="0.35"/><circle cx="358" cy="137" r="4.5" fill="#ef4444"/>' +
      '<circle cx="518" cy="137" r="8" fill="#ef4444" opacity="0.35"/><circle cx="518" cy="137" r="4.5" fill="#ef4444"/></g>' +
      '<g class="nn45-bulb-gold"><circle cx="118" cy="136" r="8" fill="#fde047" opacity="0.4"/><circle cx="118" cy="136" r="4.5" fill="#fde047"/>' +
      '<circle cx="278" cy="137" r="8" fill="#fde047" opacity="0.4"/><circle cx="278" cy="137" r="4.5" fill="#fde047"/>' +
      '<circle cx="438" cy="137" r="8" fill="#fde047" opacity="0.4"/><circle cx="438" cy="137" r="4.5" fill="#fde047"/>' +
      '<circle cx="596" cy="136" r="8" fill="#fde047" opacity="0.4"/><circle cx="596" cy="136" r="4.5" fill="#fde047"/></g>' +
      '</svg>'
    ));

    win.appendChild(layer);
  }

  // 2. #cat-title mini chimney & boots icon + MutationObserver
  var titleChimney = el('span', 'nn45-title-chimney', miniChimneySvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titleChimney.parentNode !== ct) ct.appendChild(titleChimney);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. Shop section backdrop + red-gold fairy lights
  var shop = document.getElementById('shop');
  if (shop) {
    var sl = el('div', 'nn45-shop-layer');
    sl.appendChild(el('div', 'nn45-shop-lights', lightsWireSvg(960, 44, 18)));
    shop.insertBefore(sl, shop.firstChild);
  }

  // 4. Product cards (#grid > article): mini roof lights + mini chimney with Santa boots
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn45) return;
      card.dataset.nn45 = '1';
      card.appendChild(el('div', 'nn45-card-lights', lightsWireSvg(220, 28, 6)));
      card.appendChild(el('div', 'nn45-card-chimney', miniChimneySvg('c' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
