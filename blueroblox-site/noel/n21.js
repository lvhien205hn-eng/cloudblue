(function () {
  if (document.documentElement.classList.contains('nn21')) return;
  document.documentElement.classList.add('nn21');

  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html) n.innerHTML = html;
    n.setAttribute('aria-hidden', 'true');
    return n;
  }

  function flakeSvg(uid) {
    return (
      '<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn21-f' + uid + '" cx="40%" cy="40%" r="60%">' +
      '<stop offset="0%" stop-color="#ffffff"/>' +
      '<stop offset="68%" stop-color="#e0f2fe"/>' +
      '<stop offset="100%" stop-color="#60a5fa" stop-opacity="0.85"/>' +
      '</radialGradient></defs>' +
      '<circle cx="18" cy="18" r="14.5" fill="url(#nn21-f' + uid + ')" opacity="0.45"/>' +
      '<g stroke="#ffffff" stroke-width="2.2" stroke-linecap="round">' +
      '<line x1="18" y1="3" x2="18" y2="33"/>' +
      '<line x1="5" y1="10.5" x2="31" y2="25.5"/>' +
      '<line x1="31" y1="10.5" x2="5" y2="25.5"/>' +
      '<path d="M14 7 L18 11 L22 7 M14 29 L18 25 L22 29" fill="none" stroke-width="1.7"/>' +
      '<path d="M8 15 L12.5 14.5 L11 10 M28 21 L23.5 21.5 L25 26" fill="none" stroke-width="1.7"/>' +
      '<path d="M28 15 L23.5 14.5 L25 10 M8 21 L12.5 21.5 L11 26" fill="none" stroke-width="1.7"/>' +
      '</g>' +
      '<circle cx="18" cy="18" r="3.4" fill="#ffffff"/>' +
      '</svg>'
    );
  }

  // Tall Dad Snowman (red knitted scarf + royal blue pom-pom beanie + waving twig arms)
  function dadSnowmanSvg() {
    return (
      '<svg viewBox="0 0 120 166" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn21-bdad" cx="36%" cy="30%" r="70%">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="70%" stop-color="#f0f9ff"/><stop offset="100%" stop-color="#bfdbfe"/>' +
      '</radialGradient></defs>' +
      '<ellipse cx="60" cy="158" rx="40" ry="7" fill="#93c5fd" opacity="0.48"/>' +
      '<g class="nn21-arm-l"><path d="M32 98 L6 70 M13 78 L8 62 M15 80 L2 78" stroke="#78350f" stroke-width="3.6" stroke-linecap="round"/></g>' +
      '<g class="nn21-arm-r"><path d="M88 98 L114 74 M106 81 L112 67 M107 80 L118 82" stroke="#78350f" stroke-width="3.6" stroke-linecap="round"/></g>' +
      '<circle cx="60" cy="130" r="31" fill="url(#nn21-bdad)" stroke="#93c5fd" stroke-width="1.8"/>' +
      '<circle cx="60" cy="89" r="23.5" fill="url(#nn21-bdad)" stroke="#93c5fd" stroke-width="1.8"/>' +
      '<circle cx="60" cy="52" r="19" fill="url(#nn21-bdad)" stroke="#93c5fd" stroke-width="1.8"/>' +
      '<circle cx="60" cy="86" r="3.1" fill="#1e293b"/>' +
      '<circle cx="60" cy="99" r="3.1" fill="#1e293b"/>' +
      '<circle cx="60" cy="120" r="3.3" fill="#1e293b"/>' +
      '<rect x="41" y="65" width="38" height="10" rx="5" fill="#dc2626" stroke="#991b1b" stroke-width="1.1"/>' +
      '<path d="M66 71 L74 100 L63 102 L57 73 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.1"/>' +
      '<line x1="48" y1="66" x2="48" y2="74" stroke="#fef08a" stroke-width="1.8"/>' +
      '<line x1="58" y1="66" x2="58" y2="74" stroke="#ffffff" stroke-width="1.8"/>' +
      '<line x1="63" y1="88" x2="71" y2="87" stroke="#ffffff" stroke-width="2.1"/>' +
      '<circle cx="53" cy="48" r="2.6" fill="#0f172a"/><circle cx="52.3" cy="47.2" r="0.9" fill="#ffffff"/>' +
      '<circle cx="67" cy="48" r="2.6" fill="#0f172a"/><circle cx="66.3" cy="47.2" r="0.9" fill="#ffffff"/>' +
      '<circle cx="48" cy="53" r="3.6" fill="#fda4af" opacity="0.72"/>' +
      '<circle cx="72" cy="53" r="3.6" fill="#fda4af" opacity="0.72"/>' +
      '<polygon points="60,51 81,55 60,58" fill="#f97316" stroke="#c2410c" stroke-width="1" stroke-linejoin="round"/>' +
      '<path d="M52 59 Q60 65 68 59" fill="none" stroke="#1e293b" stroke-width="2.1" stroke-linecap="round"/>' +
      '<path d="M41 40 C41 16 79 16 79 40 Z" fill="#1d4ed8" stroke="#1e3a8a" stroke-width="1.3"/>' +
      '<path d="M48 25 L48 37 M54 21 L54 37 M60 20 L60 37 M66 21 L66 37 M72 25 L72 37" stroke="#60a5fa" stroke-width="1.4" opacity="0.65"/>' +
      '<rect x="38" y="35" width="44" height="8" rx="4" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<circle cx="60" cy="16" r="7.5" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '</svg>'
    );
  }

  // Medium Mom Snowman (polka-dot red scarf + cobalt beanie with holly + waving arms)
  function momSnowmanSvg() {
    return (
      '<svg viewBox="0 0 112 156" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn21-bmom" cx="36%" cy="30%" r="70%">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="70%" stop-color="#f0f9ff"/><stop offset="100%" stop-color="#bfdbfe"/>' +
      '</radialGradient></defs>' +
      '<ellipse cx="56" cy="148" rx="35" ry="6.5" fill="#93c5fd" opacity="0.48"/>' +
      '<g class="nn21-arm-l"><path d="M30 92 L6 68 M13 75 L9 61 M15 77 L2 75" stroke="#78350f" stroke-width="3.2" stroke-linecap="round"/></g>' +
      '<g class="nn21-arm-r"><path d="M82 92 L106 70 M98 77 L104 64 M100 76 L110 78" stroke="#78350f" stroke-width="3.2" stroke-linecap="round"/></g>' +
      '<circle cx="56" cy="122" r="28" fill="url(#nn21-bmom)" stroke="#93c5fd" stroke-width="1.7"/>' +
      '<circle cx="56" cy="85" r="21" fill="url(#nn21-bmom)" stroke="#93c5fd" stroke-width="1.7"/>' +
      '<circle cx="56" cy="51" r="17.5" fill="url(#nn21-bmom)" stroke="#93c5fd" stroke-width="1.7"/>' +
      '<circle cx="56" cy="84" r="2.8" fill="#dc2626"/>' +
      '<circle cx="56" cy="95" r="2.8" fill="#1d4ed8"/>' +
      '<circle cx="56" cy="114" r="2.8" fill="#dc2626"/>' +
      '<rect x="38" y="63" width="36" height="9.5" rx="4.7" fill="#dc2626" stroke="#991b1b" stroke-width="1.1"/>' +
      '<path d="M43 68 L35 96 L45 98 L52 70 Z" fill="#dc2626" stroke="#991b1b" stroke-width="1.1"/>' +
      '<circle cx="47" cy="67.5" r="1.7" fill="#ffffff"/>' +
      '<circle cx="56" cy="67.5" r="1.7" fill="#ffffff"/>' +
      '<circle cx="65" cy="67.5" r="1.7" fill="#ffffff"/>' +
      '<circle cx="43" cy="84" r="1.7" fill="#ffffff"/>' +
      '<circle cx="49.5" cy="48" r="2.4" fill="#0f172a"/><circle cx="48.8" cy="47.2" r="0.8" fill="#ffffff"/>' +
      '<circle cx="62.5" cy="48" r="2.4" fill="#0f172a"/><circle cx="61.8" cy="47.2" r="0.8" fill="#ffffff"/>' +
      '<circle cx="45" cy="52.5" r="3.3" fill="#fda4af" opacity="0.72"/>' +
      '<circle cx="67" cy="52.5" r="3.3" fill="#fda4af" opacity="0.72"/>' +
      '<polygon points="56,50 37,54 56,56.5" fill="#f97316" stroke="#c2410c" stroke-width="0.9" stroke-linejoin="round"/>' +
      '<path d="M49 58 Q56 63 63 58" fill="none" stroke="#1e293b" stroke-width="1.9" stroke-linecap="round"/>' +
      '<path d="M39 40 C39 19 73 19 73 40 Z" fill="#2563eb" stroke="#1e40af" stroke-width="1.2"/>' +
      '<rect x="36" y="36" width="40" height="7.5" rx="3.7" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<circle cx="56" cy="19" r="6.5" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<ellipse cx="67" cy="36" rx="5" ry="2.4" transform="rotate(-24 67 36)" fill="#16a34a"/>' +
      '<circle cx="65" cy="38.5" r="2.4" fill="#dc2626"/>' +
      '</svg>'
    );
  }

  // Cute Baby Snowman (bright sky-blue beanie + red scarf + happy wave)
  function babySnowmanSvg() {
    return (
      '<svg viewBox="0 0 92 118" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn21-bbaby" cx="36%" cy="30%" r="70%">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="70%" stop-color="#f0f9ff"/><stop offset="100%" stop-color="#bfdbfe"/>' +
      '</radialGradient></defs>' +
      '<ellipse cx="46" cy="111" rx="28" ry="5.5" fill="#93c5fd" opacity="0.45"/>' +
      '<g class="nn21-arm-l"><path d="M25 76 L6 60 M12 65 L8 55" stroke="#78350f" stroke-width="2.8" stroke-linecap="round"/></g>' +
      '<g class="nn21-arm-r"><path d="M67 76 L86 58 M79 64 L84 54" stroke="#78350f" stroke-width="2.8" stroke-linecap="round"/></g>' +
      '<circle cx="46" cy="87" r="23" fill="url(#nn21-bbaby)" stroke="#93c5fd" stroke-width="1.6"/>' +
      '<circle cx="46" cy="52" r="17" fill="url(#nn21-bbaby)" stroke="#93c5fd" stroke-width="1.6"/>' +
      '<circle cx="46" cy="83" r="2.4" fill="#1e293b"/>' +
      '<circle cx="46" cy="92" r="2.4" fill="#1e293b"/>' +
      '<rect x="31" y="64" width="30" height="8" rx="4" fill="#ef4444" stroke="#b91c1c" stroke-width="1"/>' +
      '<path d="M35 69 L29 88 L37 89 L42 70 Z" fill="#ef4444" stroke="#b91c1c" stroke-width="1"/>' +
      '<circle cx="40" cy="49" r="2.3" fill="#0f172a"/><circle cx="39.4" cy="48.3" r="0.8" fill="#ffffff"/>' +
      '<circle cx="52" cy="49" r="2.3" fill="#0f172a"/><circle cx="51.4" cy="48.3" r="0.8" fill="#ffffff"/>' +
      '<circle cx="36" cy="53.5" r="3" fill="#fda4af" opacity="0.75"/>' +
      '<circle cx="56" cy="53.5" r="3" fill="#fda4af" opacity="0.75"/>' +
      '<polygon points="46,51 60,54 46,56.5" fill="#f97316" stroke="#c2410c" stroke-width="0.8" stroke-linejoin="round"/>' +
      '<path d="M40 58 Q46 63 52 58" fill="none" stroke="#1e293b" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M30 42 C30 23 62 23 62 42 Z" fill="#0284c7" stroke="#0369a1" stroke-width="1.1"/>' +
      '<rect x="28" y="38.5" width="36" height="6.5" rx="3.2" fill="#ffffff" stroke="#7dd3fc" stroke-width="1.1"/>' +
      '<circle cx="46" cy="23" r="6" fill="#ef4444" stroke="#b91c1c" stroke-width="0.9"/>' +
      '</svg>'
    );
  }

  function miniSnowmanSvg(hatCol, scarfCol, uid) {
    return (
      '<svg viewBox="0 0 56 64" width="100%" height="100%" xmlns="' + NS + '">' +
      '<defs><radialGradient id="nn21-sb' + uid + '" cx="38%" cy="32%" r="68%">' +
      '<stop offset="0%" stop-color="#ffffff"/><stop offset="72%" stop-color="#eef6ff"/><stop offset="100%" stop-color="#bfdbfe"/>' +
      '</radialGradient></defs>' +
      '<path d="M14 40 L4 32 M7 34 L5 29" stroke="#78350f" stroke-width="2.2" stroke-linecap="round"/>' +
      '<path d="M42 40 L52 30 M48 34 L51 28" stroke="#78350f" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="28" cy="46" r="15" fill="url(#nn21-sb' + uid + ')" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<circle cx="28" cy="43" r="1.9" fill="#1e293b"/><circle cx="28" cy="50" r="1.9" fill="#1e293b"/>' +
      '<circle cx="28" cy="25" r="11.5" fill="url(#nn21-sb' + uid + ')" stroke="#93c5fd" stroke-width="1.3"/>' +
      '<circle cx="24" cy="23" r="1.6" fill="#0f172a"/><circle cx="32" cy="23" r="1.6" fill="#0f172a"/>' +
      '<circle cx="21.5" cy="26.5" r="2.2" fill="#fda4af" opacity="0.7"/><circle cx="34.5" cy="26.5" r="2.2" fill="#fda4af" opacity="0.7"/>' +
      '<polygon points="28,25 38,27.5 28,29" fill="#f97316" stroke="#c2410c" stroke-width="0.6" stroke-linejoin="round"/>' +
      '<path d="M24 30 Q28 33 32 30" fill="none" stroke="#334155" stroke-width="1.3" stroke-linecap="round"/>' +
      '<rect x="17" y="33" width="22" height="5.5" rx="2.7" fill="' + scarfCol + '"/>' +
      '<path d="M32 36 L36 48 L30 49 L28 37 Z" fill="' + scarfCol + '"/>' +
      '<line x1="21" y1="33.5" x2="21" y2="38" stroke="#fecaca" stroke-width="1.2"/>' +
      '<line x1="27" y1="33.5" x2="27" y2="38" stroke="#fecaca" stroke-width="1.2"/>' +
      '<path d="M17 19 C17 9 39 9 39 19 Z" fill="' + hatCol + '"/>' +
      '<rect x="15.5" y="16.5" width="25" height="4.8" rx="2.4" fill="#ffffff" stroke="' + hatCol + '" stroke-width="1"/>' +
      '<circle cx="28" cy="8.5" r="4.2" fill="#ffffff" stroke="#bfdbfe" stroke-width="1"/>' +
      '</svg>'
    );
  }

  // 1. Subtle big snow puffs in page background
  var bgSnow = el('div', 'nn21-bg-snow');
  bgSnow.id = 'nx-n21-snow';
  var puffs = [
    [6, 14, 9.4, -1.2, 20], [18, 18, 11.2, -4.5, -18], [32, 12, 8.8, -2.6, 16],
    [48, 16, 10.6, -6.1, -22], [65, 14, 9.8, -3.3, 20], [79, 20, 11.5, -5.2, -16],
    [91, 16, 9.2, -1.8, 18], [96, 13, 10.0, -7.0, -14]
  ];
  puffs.forEach(function (p, i) {
    var sp = el('span', 'nn21-bg-puff' + (i % 2 === 1 ? ' nn21-mob-hide' : ''));
    sp.style.left = p[0] + '%';
    sp.style.width = p[1] + 'px';
    sp.style.height = p[1] + 'px';
    sp.style.setProperty('--d', p[2] + 's');
    sp.style.setProperty('--dl', p[3] + 's');
    sp.style.setProperty('--dx', p[4] + 'px');
    bgSnow.appendChild(sp);
  });
  document.body.appendChild(bgSnow);

  // 2. Hero sky window (.m3h-win): snowy hills + 3 waving snowmen (Dad left, Baby bottom-left-center, Mom right) + big slow snowflakes
  var win = document.querySelector('.m3h-win');
  if (win) {
    var layer = el('div', 'nn21-win-layer');

    layer.appendChild(el('div', 'nn21-win-top',
      '<svg viewBox="0 0 640 44" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L640 0 L640 16 Q565 34 495 16 Q420 30 345 14 Q265 32 185 14 Q105 34 0 18 Z" fill="#ffffff" opacity="0.92"/>' +
      '<path d="M0 18 Q105 34 185 14 Q265 32 345 14 Q420 30 495 16 Q565 34 640 16" fill="none" stroke="#93c5fd" stroke-width="1.6"/>' +
      '</svg>'
    ));

    layer.appendChild(el('div', 'nn21-ground',
      '<svg viewBox="0 0 640 112" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 112 L0 56 Q160 28 320 58 Q480 84 640 46 L640 112 Z" fill="#dbeafe" opacity="0.92"/>' +
      '<path d="M0 112 L0 72 Q150 50 310 74 Q470 96 640 62 L640 112 Z" fill="#ffffff"/>' +
      '<!-- Cozy snow-topped pine & gift box on bottom-right-center -->' +
      '<g transform="translate(432,26)">' +
      '<polygon points="22,0 2,42 42,42" fill="#15803d"/>' +
      '<polygon points="22,16 0,62 44,62" fill="#166534"/>' +
      '<path d="M22 0 L12 19 Q22 24 32 19 Z" fill="#ffffff"/>' +
      '<circle cx="16" cy="36" r="2.8" fill="#fde047"/><circle cx="28" cy="48" r="2.8" fill="#ef4444"/>' +
      '</g>' +
      '<g transform="translate(378,66)">' +
      '<rect x="0" y="6" width="24" height="20" rx="3" fill="#dc2626" stroke="#991b1b" stroke-width="1.2"/>' +
      '<rect x="10" y="6" width="4.5" height="20" fill="#fef08a"/>' +
      '<rect x="0" y="13" width="24" height="4.5" fill="#fef08a"/>' +
      '<path d="M12 6 C7 0 4 5 10 6 M12 6 C17 0 20 5 14 6" fill="none" stroke="#fde047" stroke-width="2" stroke-linecap="round"/>' +
      '</g>' +
      '<circle cx="348" cy="86" r="6" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '<circle cx="360" cy="89" r="4.5" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>' +
      '</svg>'
    ));

    // 3 Snowmen positioned independently with clean CSS percentages so ALL 3 are 100% visible on PC & Mobile
    var dad = el('div', 'nn21-sm nn21-sm-dad', dadSnowmanSvg());
    dad.style.setProperty('--bd', '4.3s');
    dad.style.setProperty('--bdl', '-0.4s');
    layer.appendChild(dad);

    var baby = el('div', 'nn21-sm nn21-sm-baby', babySnowmanSvg());
    baby.style.setProperty('--bd', '3.5s');
    baby.style.setProperty('--bdl', '-1.2s');
    layer.appendChild(baby);

    var mom = el('div', 'nn21-sm nn21-sm-mom', momSnowmanSvg());
    mom.style.setProperty('--bd', '3.9s');
    mom.style.setProperty('--bdl', '-2.0s');
    layer.appendChild(mom);

    // Big fluffy slow snowflakes drifting inside .m3h-win
    var flakes = [
      [6, 30, 8.2, -1.0, 14], [17, 22, 9.4, -3.6, -12], [30, 26, 7.8, -5.0, 12],
      [45, 22, 9.0, -2.0, -10], [60, 24, 8.6, -4.4, 14], [74, 28, 8.0, -1.6, -14],
      [85, 32, 9.2, -6.0, 12], [92, 24, 7.6, -2.8, -10]
    ];
    flakes.forEach(function (f, i) {
      var sp = el('span', 'nn21-flake' + (i === 3 || i === 4 ? ' nn21-mob-hide' : ''), flakeSvg('w' + i));
      sp.style.left = f[0] + '%';
      sp.style.width = f[1] + 'px';
      sp.style.height = f[1] + 'px';
      sp.style.setProperty('--d', f[2] + 's');
      sp.style.setProperty('--dl', f[3] + 's');
      sp.style.setProperty('--dx', f[4] + 'px');
      layer.appendChild(sp);
    });

    win.appendChild(layer);
  }

  // 3. Shop section (#shop)
  var catTitle = document.getElementById('cat-title');
  if (catTitle) {
    catTitle.appendChild(el('span', 'nn21-title-sm', miniSnowmanSvg('#1d4ed8', '#dc2626', 'ttl')));
  }

  var shop = document.getElementById('shop');
  if (shop) {
    var shopLayer = el('div', 'nn21-shop-layer');
    shopLayer.appendChild(el('div', 'nn21-shop-top',
      '<svg viewBox="0 0 1200 36" preserveAspectRatio="none" width="100%" height="100%" xmlns="' + NS + '">' +
      '<path d="M0 0 L1200 0 L1200 16 Q1060 34 920 14 Q780 32 640 14 Q500 32 360 14 Q220 34 80 14 Q40 24 0 16 Z" fill="#ffffff" opacity="0.92"/>' +
      '</svg>'
    ));
    var sfWrap = el('div', 'nn21-shop-flakes');
    var shopFlakes = [
      [4, 30, 8.8, -1.5, 16], [19, 24, 9.6, -4.0, -14], [38, 28, 8.4, -2.4, 12],
      [58, 26, 9.2, -5.2, -16], [77, 28, 8.6, -1.0, 14], [93, 24, 9.4, -3.2, -12]
    ];
    shopFlakes.forEach(function (f, i) {
      var sp = el('span', 'nn21-flake' + (i === 2 || i === 3 ? ' nn21-mob-hide' : ''), flakeSvg('s' + i));
      sp.style.left = f[0] + '%';
      sp.style.width = f[1] + 'px';
      sp.style.height = f[1] + 'px';
      sp.style.setProperty('--d', f[2] + 's');
      sp.style.setProperty('--dl', f[3] + 's');
      sp.style.setProperty('--dx', f[4] + 'px');
      sfWrap.appendChild(sp);
    });
    shopLayer.appendChild(sfWrap);
    shop.insertBefore(shopLayer, shop.firstChild);
  }

  // 4. Product cards (#grid > article)
  var cardColors = [
    ['#1d4ed8', '#dc2626'],
    ['#0284c7', '#ef4444'],
    ['#15803d', '#dc2626'],
    ['#2563eb', '#e11d48']
  ];
  function decorateCards() {
    document.querySelectorAll('#grid > article').forEach(function (card, idx) {
      if (card.dataset.nn21) return;
      card.dataset.nn21 = '1';
      var c = cardColors[idx % cardColors.length];
      var sm = el('div', 'nn21-card-sm', miniSnowmanSvg(c[0], c[1], 'c' + idx));
      sm.style.setProperty('--bd', (3.6 + (idx % 3) * 0.45).toFixed(2) + 's');
      sm.style.setProperty('--bdl', (-idx * 0.7).toFixed(2) + 's');
      card.appendChild(sm);

      var cap = el('div', 'nn21-card-cap',
        '<svg viewBox="0 0 60 18" width="100%" height="100%" xmlns="' + NS + '">' +
        '<path d="M2 6 C10 1 22 1 30 6 C38 11 48 2 58 6 C54 14 42 15 32 12 C22 16 8 15 2 6 Z" fill="#ffffff" stroke="#bfdbfe" stroke-width="1.2"/>' +
        '</svg>'
      );
      card.appendChild(cap);
    });
  }
  decorateCards();
  var grid = document.getElementById('grid');
  if (grid && typeof MutationObserver !== 'undefined') {
    new MutationObserver(decorateCards).observe(grid, { childList: true });
  }
})();
