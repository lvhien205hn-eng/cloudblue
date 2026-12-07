(function () {
  if (document.documentElement.classList.contains('nn63')) return;
  document.documentElement.classList.add('nn63');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  // Glowing CloudBlue smartphone wrapped as a vertical red Christmas gift box
  function phoneGiftGroup(uid, x, y, scale) {
    return (
      '<g transform="translate(' + x + ',' + y + ') scale(' + scale + ')">' +
      '<!-- Vertical red gift-wrapped phone body -->' +
      '<rect x="6" y="12" width="32" height="52" rx="6" fill="url(#nn63-red-' + uid + ')" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<!-- Glowing CloudBlue smartphone screen inside gift frame -->' +
      '<rect x="10" y="18" width="24" height="36" rx="3.5" fill="url(#nn63-scr-' + uid + ')" stroke="#bae6fd" stroke-width="1"/>' +
      '<!-- Tiny white cloud icon on phone screen -->' +
      '<path d="M16 39 C13.5 39 13 35.5 15.8 35 C16.2 32 20.5 31.5 22 33.8 C24.5 32.5 28.5 34.5 27.5 37.5 C29.5 37.8 29.2 39 27.5 39 Z" fill="#ffffff" opacity="0.95"/>' +
      '<!-- Golden cross ribbon wrapping the phone gift -->' +
      '<rect x="20" y="12" width="4" height="52" fill="#fde047" opacity="0.92"/>' +
      '<rect x="6" y="47" width="32" height="4" fill="#fde047" opacity="0.92"/>' +
      '<!-- Sculpted golden bow atop phone -->' +
      '<path d="M22 12 C14 2 8 8 16 12 Z M22 12 C30 2 36 8 28 12 Z" fill="#f5b400" stroke="#92400e" stroke-width="1"/>' +
      '<circle cx="22" cy="12" r="3" fill="#fef08a" stroke="#b45309" stroke-width="1"/>' +
      '</g>'
    );
  }

  function santaOnCloudSvg() {
    return (
      '<svg viewBox="0 0 230 245" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn63-red-sc" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="50%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<radialGradient id="nn63-skin-sc" cx="42%" cy="38%" r="60%">' +
      '<stop offset="0%" stop-color="#ffe7db"/><stop offset="75%" stop-color="#f8c1a7"/><stop offset="100%" stop-color="#e89e7c"/>' +
      '</radialGradient>' +
      '<linearGradient id="nn63-cld-sc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="55%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#0ea5e9"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-scr-sc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Santa standing proudly on the CloudBlue cloud -->' +
      '<g transform="translate(86,6)">' +
      '<!-- Boots -->' +
      '<rect x="26" y="106" width="16" height="12" rx="4" fill="#1e293b"/>' +
      '<rect x="52" y="106" width="16" height="12" rx="4" fill="#1e293b"/>' +
      '<!-- Red Santa coat -->' +
      '<path d="M22 62 C20 82 18 104 20 110 L74 110 C76 104 74 82 72 62 Z" fill="url(#nn63-red-sc)" stroke="#7f1d1d" stroke-width="1.5"/>' +
      '<rect x="19" y="88" width="56" height="9" fill="#1e293b"/>' +
      '<rect x="40" y="85" width="14" height="14" rx="2.5" fill="#fde047" stroke="#92400e" stroke-width="1.3"/>' +
      '<rect x="44" y="89" width="6" height="6" rx="1" fill="#1e293b"/>' +
      '<rect x="17" y="103" width="60" height="8" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<!-- Left arm reaching out holding golden ribbon -->' +
      '<path d="M24 72 C8 74 -4 80 -14 88" fill="none" stroke="url(#nn63-red-sc)" stroke-width="14" stroke-linecap="round"/>' +
      '<circle cx="-16" cy="90" r="7.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<!-- Right arm waving -->' +
      '<path d="M70 72 C84 62 94 50 96 38" fill="none" stroke="url(#nn63-red-sc)" stroke-width="13" stroke-linecap="round"/>' +
      '<circle cx="96" cy="36" r="7.5" fill="#c8102e" stroke="#7f1d1d" stroke-width="1.2"/>' +
      '<!-- Santa Head -->' +
      '<circle cx="47" cy="40" r="22" fill="url(#nn63-skin-sc)" stroke="#d99272" stroke-width="1.2"/>' +
      '<ellipse cx="35" cy="44" rx="5" ry="3.4" fill="#fb7185" opacity="0.5"/>' +
      '<ellipse cx="59" cy="44" rx="5" ry="3.4" fill="#fb7185" opacity="0.5"/>' +
      '<circle cx="39" cy="37" r="2.8" fill="#1e293b"/><circle cx="55" cy="37" r="2.8" fill="#1e293b"/>' +
      '<path d="M25 44 C22 62 34 75 47 76 C60 75 72 62 69 44 C62 50 54 50 47 49 C40 50 32 50 25 44 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>' +
      '<path d="M47 46 C40 42 32 45 31 50 C37 52 43 50 47 48 C51 50 57 52 63 50 C62 45 54 42 47 46 Z" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>' +
      '<circle cx="47" cy="43" r="4.2" fill="#ef4444"/>' +
      '<!-- Red Santa Hat -->' +
      '<path d="M24 30 C27 8 48 2 69 12 C78 16 82 24 78 32 C68 27 56 26 24 30 Z" fill="url(#nn63-red-sc)" stroke="#7f1d1d" stroke-width="1.4"/>' +
      '<rect x="22" y="25" width="50" height="9" rx="4.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '<circle cx="80" cy="31" r="6.5" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.1"/>' +
      '</g>' +
      '<!-- Fluffy CloudBlue Cloud beneath Santa -->' +
      '<path d="M48 134 C24 134 18 106 42 100 C46 80 78 72 98 86 C116 68 158 72 168 94 C194 88 218 106 210 128 C206 136 196 136 186 136 Z" fill="url(#nn63-cld-sc)" stroke="#e0f2fe" stroke-width="1.8"/>' +
      '<!-- LED light rim along cloud edge -->' +
      '<g class="nn63-led-a">' +
      '<circle cx="52" cy="131" r="3.6" fill="#ef4444"/><circle cx="96" cy="133" r="3.6" fill="#fde047"/>' +
      '<circle cx="144" cy="133" r="3.6" fill="#22c55e"/><circle cx="190" cy="130" r="3.6" fill="#ef4444"/>' +
      '</g>' +
      '<g class="nn63-led-b">' +
      '<circle cx="74" cy="133" r="3.6" fill="#38bdf8"/><circle cx="120" cy="134" r="3.6" fill="#ef4444"/>' +
      '<circle cx="168" cy="132" r="3.6" fill="#fde047"/>' +
      '</g>' +
      '<!-- Golden delivery ribbon lowering a glowing CloudBlue Smartphone Gift cleanly in open upper sky -->' +
      '<g transform="translate(8,14)">' +
      '<g class="nn63-phone-swing" style="--dl:-0.4s">' +
      '<line x1="22" y1="0" x2="22" y2="26" stroke="#fde047" stroke-width="2.4" stroke-dasharray="4 3"/>' +
      phoneGiftGroup('sc', 0, 18, 0.96) +
      '</g>' +
      '</g>' +
      '</svg>'
    );
  }

  function leftCloudSvg() {
    return (
      '<svg viewBox="0 0 186 154" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn63-red-lc" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-cld-lc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="60%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#0ea5e9"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-scr-lc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<path d="M20 56 C4 56 2 34 22 30 C26 14 54 8 72 20 C88 6 124 10 132 28 C154 24 170 40 162 56 Z" fill="url(#nn63-cld-lc)" stroke="#e0f2fe" stroke-width="1.6"/>' +
      '<g class="nn63-led-a"><circle cx="30" cy="52" r="3.4" fill="#fde047"/><circle cx="76" cy="54" r="3.4" fill="#ef4444"/><circle cx="122" cy="53" r="3.4" fill="#22c55e"/></g>' +
      '<g class="nn63-led-b"><circle cx="52" cy="54" r="3.4" fill="#38bdf8"/><circle cx="98" cy="54" r="3.4" fill="#fde047"/><circle cx="146" cy="52" r="3.4" fill="#ef4444"/></g>' +
      '<g class="nn63-phone-swing" style="--dl:-1.5s">' +
      '<line x1="66" y1="54" x2="66" y2="86" stroke="#fde047" stroke-width="2.2"/>' +
      phoneGiftGroup('lc', 46, 78, 0.92) +
      '</g>' +
      '</svg>'
    );
  }

  function bottomCloudsSvg() {
    return (
      '<svg viewBox="0 0 640 124" preserveAspectRatio="xMidYMax slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn63-red-bc" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="55%" stop-color="#c8102e"/><stop offset="100%" stop-color="#8b0d1f"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-scr-bc" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-bc-top" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="55%" stop-color="#bae6fd"/><stop offset="100%" stop-color="#0ea5e9"/>' +
      '</linearGradient>' +
      '</defs>' +
      '<!-- Floating cloud-phone gifts hovering clearly along the lower cloud bank -->' +
      '<g class="nn63-phone-float" style="--dl:-0.5s">' + phoneGiftGroup('bc', 202, 34, 0.92) + '</g>' +
      '<g class="nn63-phone-float" style="--dl:-1.4s">' + phoneGiftGroup('bc', 386, 36, 0.92) + '</g>' +
      '<g class="nn63-phone-float" style="--dl:-2.2s">' + phoneGiftGroup('bc', 294, 40, 0.86) + '</g>' +
      '<!-- Layered CloudBlue cloud bank across bottom of .m3h-win -->' +
      '<path d="M-20 124 L-20 82 C10 62 56 64 82 82 C112 58 170 60 202 84 C242 64 298 68 332 88 C368 62 430 62 464 84 C504 58 566 58 600 82 C620 72 645 76 660 88 L660 124 Z" fill="url(#nn63-bc-top)" stroke="#e0f2fe" stroke-width="2"/>' +
      '<!-- Twinkling LED rim on bottom cloud ridge -->' +
      '<g class="nn63-led-a">' +
      '<circle cx="48" cy="76" r="4" fill="#ef4444"/><circle cx="144" cy="72" r="4" fill="#fde047"/>' +
      '<circle cx="268" cy="78" r="4" fill="#22c55e"/><circle cx="398" cy="72" r="4" fill="#ef4444"/>' +
      '<circle cx="534" cy="70" r="4" fill="#fde047"/>' +
      '</g>' +
      '<g class="nn63-led-b">' +
      '<circle cx="96" cy="82" r="4" fill="#fde047"/><circle cx="206" cy="84" r="4" fill="#ef4444"/>' +
      '<circle cx="332" cy="86" r="4" fill="#38bdf8"/><circle cx="466" cy="82" r="4" fill="#22c55e"/>' +
      '<circle cx="596" cy="80" r="4" fill="#ef4444"/>' +
      '</g>' +
      '<!-- Red gift boxes perched on the bottom clouds -->' +
      '<g transform="translate(106,68)">' +
      '<rect x="2" y="10" width="38" height="28" rx="4" fill="url(#nn63-red-bc)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="0" y="6" width="42" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="18" y="6" width="6" height="32" fill="#fde047"/>' +
      '<rect x="2" y="21" width="38" height="5" fill="#fde047"/>' +
      '<path d="M21 6 C14 -2 8 3 16 6 M21 6 C28 -2 34 3 26 6" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</g>' +
      '<g transform="translate(476,66)">' +
      '<rect x="2" y="10" width="38" height="28" rx="4" fill="url(#nn63-red-bc)" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="0" y="6" width="42" height="7" rx="2.5" fill="#ef4444" stroke="#7f1d1d" stroke-width="1.3"/>' +
      '<rect x="18" y="6" width="6" height="32" fill="#fde047"/>' +
      '<rect x="2" y="21" width="38" height="5" fill="#fde047"/>' +
      '<path d="M21 6 C14 -2 8 3 16 6 M21 6 C28 -2 34 3 26 6" fill="none" stroke="#f5b400" stroke-width="2.4" stroke-linecap="round"/>' +
      '</g>' +
      '</svg>'
    );
  }

  function miniPhoneGiftSvg(uid) {
    return (
      '<svg viewBox="0 0 44 66" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs>' +
      '<linearGradient id="nn63-red-' + uid + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/>' +
      '</linearGradient>' +
      '<linearGradient id="nn63-scr-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#7dd3fc"/><stop offset="100%" stop-color="#0284c7"/>' +
      '</linearGradient>' +
      '</defs>' +
      phoneGiftGroup(uid, 0, 0, 1) +
      '</svg>'
    );
  }

  function miniCloudSvg(uid) {
    return (
      '<svg viewBox="0 0 46 28" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><linearGradient id="nn63-mc-' + uid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#38bdf8"/>' +
      '</linearGradient></defs>' +
      '<path d="M10 24 C3 24 2 15 9 13 C10 6 20 3 26 8 C32 3 41 7 40 15 C45 16 44 24 38 24 Z" fill="url(#nn63-mc-' + uid + ')" stroke="#0ea5e9" stroke-width="1.2"/>' +
      '<circle cx="15" cy="21" r="1.8" fill="#ef4444"/><circle cx="24" cy="22" r="1.8" fill="#fde047"/><circle cx="33" cy="21" r="1.8" fill="#22c55e"/>' +
      '</svg>'
    );
  }

  // 1. Hero .m3h-win
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn63-win-layer');
    layer.appendChild(el('div', 'nn63-sky-stars',
      '<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" xmlns="' + NS + '">' +
      '<g fill="#e0f2fe" opacity="0.85">' +
      '<circle cx="212" cy="26" r="1.8"/><circle cx="272" cy="54" r="1.4"/><circle cx="336" cy="22" r="2"/>' +
      '<circle cx="394" cy="48" r="1.5"/><circle cx="248" cy="84" r="1.3"/><circle cx="366" cy="76" r="1.6"/>' +
      '<circle cx="176" cy="146" r="1.5"/><circle cx="446" cy="166" r="1.4"/>' +
      '</g>' +
      '<path d="M312 18 L314.5 25 L321 27.5 L314.5 30 L312 37 L309.5 30 L303 27.5 L309.5 25 Z" fill="#fde047"/>' +
      '<path d="M226 42 L228 47 L233 49 L228 51 L226 56 L224 51 L219 49 L224 47 Z" fill="#38bdf8"/>' +
      '</svg>'
    ));
    layer.appendChild(el('div', 'nn63-left-cloud', leftCloudSvg()));
    layer.appendChild(el('div', 'nn63-santa-cloud', santaOnCloudSvg()));
    layer.appendChild(el('div', 'nn63-bottom-clouds', bottomCloudsSvg()));
    win.appendChild(layer);
  }

  // 2. #cat-title
  var titlePhone = el('span', 'nn63-title-phone', miniPhoneGiftSvg('ttl'));
  function decorateTitle() {
    var ct = document.getElementById('cat-title');
    if (ct && titlePhone.parentNode !== ct) ct.appendChild(titlePhone);
  }
  decorateTitle();
  var catTitle = document.getElementById('cat-title');
  if (catTitle && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateTitle).observe(catTitle, { childList: true });
  }

  // 3. #shop
  var shop = document.getElementById('shop');
  if (shop) {
    shop.insertBefore(el('div', 'nn63-shop-layer'), shop.firstChild);
  }

  // 4. Product cards
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn63) return;
      card.dataset.nn63 = '1';
      var ph = el('div', 'nn63-card-phone', miniPhoneGiftSvg('c' + idx));
      ph.style.setProperty('--dl', (-idx * 0.5).toFixed(2) + 's');
      card.appendChild(ph);
      card.appendChild(el('div', 'nn63-card-cloud', miniCloudSvg('cl' + idx)));
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
