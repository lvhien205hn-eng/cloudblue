/* Tet 2027 Shared Fireworks & Celebration FX Engine (ES5-compatible, pure Canvas 2D) */
(function (W, D) {
  'use strict';
  if (W.TetFx) return;

  var H = D.documentElement;
  var PI2 = Math.PI * 2;
  var mql = null;   /* 23/12k: không tắt theo « giảm chuyển động » của Windows — chỉ tắt khi khách bật Chế độ nhẹ (html.lite) */

  function isCalm() {
    return H.classList.contains('lite') || H.classList.contains('tet-calm') || !!(mql && mql.matches);
  }

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function rand(lo, hi) {
    return lo + Math.random() * (hi - lo);
  }

  function pick(arr) {
    return arr[Math.floor(Math.random() * arr.length)];
  }

  /* Authentic Tet 2027 color palettes: red, gold, peach blossom, apricot yellow, dong-leaf green */
  var PALETTES = {
    tet:     ['#ef4444', '#fbbf24', '#f472b6', '#facc15', '#22c55e'],
    crimson: ['#ef4444', '#ffd75e', '#fff6c9', '#fb7185'],
    gold:    ['#ffd75e', '#fbbf24', '#fde047', '#fffbeb'],
    peach:   ['#f472b6', '#fda4af', '#ffd75e', '#fff1f5'],
    mai:     ['#facc15', '#fde047', '#ef4444', '#fffbeb'],
    jade:    ['#22c55e', '#4ade80', '#ffd75e', '#ef4444'],
    neon:    ['#f472b6', '#ffd75e', '#5af0ff', '#ef4444'],
    day:     ['#dc2626', '#f59e0b', '#ec4899', '#eab308', '#16a34a']
  };

  var STYLES = [
    'peony', 'chrys', 'willow', 'ring', 'heart',
    'palm', 'crossette', 'strobe', 'firecracker', 'confetti'
  ];

  var AERIAL_STYLES = [
    'peony', 'chrys', 'willow', 'ring', 'heart', 'palm', 'crossette', 'strobe'
  ];

  /* 26-theme decorative ambient configuration table */
  var THEMES = {
    t01: { mode: 'night_extra', styles: ['crossette', 'palm', 'heart'],      pal: 'gold',    minGap: 7.5, maxGap: 10.0 },
    t02: { mode: 'night_extra', styles: ['heart', 'strobe', 'willow'],       pal: 'peach',   minGap: 7.5, maxGap: 10.0 },
    t03: { mode: 'night_extra', styles: ['crossette', 'willow', 'palm'],     pal: 'tet',     minGap: 7.5, maxGap: 10.0 },
    t04: { mode: 'night_extra', styles: ['palm', 'firecracker', 'crossette'],pal: 'crimson', minGap: 7.5, maxGap: 10.0 },
    t05: { mode: 'night',       styles: ['willow', 'peony', 'strobe'],       pal: 'gold',    minGap: 6.2, maxGap: 9.4  },
    t06: { mode: 'night',       styles: ['firecracker', 'palm', 'confetti'], pal: 'crimson', minGap: 6.2, maxGap: 9.2  },
    t07: { mode: 'night',       styles: ['strobe', 'firecracker', 'peony'],  pal: 'jade',    minGap: 6.4, maxGap: 9.5  },
    t08: { mode: 'day',         styles: ['firecracker', 'confetti'],         pal: 'day',     minGap: 6.8, maxGap: 9.8  },
    t09: { mode: 'night',       styles: ['firecracker', 'palm', 'strobe'],   pal: 'crimson', minGap: 6.2, maxGap: 9.2  },
    t10: { mode: 'day',         styles: ['confetti', 'strobe'],              pal: 'day',     minGap: 6.4, maxGap: 9.4  },
    t11: { mode: 'night',       styles: ['palm', 'crossette', 'willow'],     pal: 'gold',    minGap: 6.4, maxGap: 9.6  },
    t12: { mode: 'night_extra', styles: ['crossette', 'heart', 'strobe'],    pal: 'neon',    minGap: 7.8, maxGap: 10.0 },
    t13: { mode: 'day',         styles: ['strobe', 'confetti'],              pal: 'peach',   minGap: 6.8, maxGap: 9.8  },
    t14: { mode: 'day',         styles: ['confetti', 'firecracker'],         pal: 'day',     minGap: 6.2, maxGap: 9.2  },
    t15: { mode: 'day',         styles: ['confetti', 'strobe'],              pal: 'crimson', minGap: 7.0, maxGap: 10.0 },
    t16: { mode: 'night',       styles: ['willow', 'strobe', 'heart'],       pal: 'gold',    minGap: 6.8, maxGap: 9.8  },
    t17: { mode: 'night_extra', styles: ['palm', 'strobe', 'crossette'],     pal: 'gold',    minGap: 7.5, maxGap: 10.0 },
    t18: { mode: 'day',         styles: ['confetti', 'strobe'],              pal: 'day',     minGap: 6.4, maxGap: 9.4  },
    t19: { mode: 'night_extra', styles: ['peony', 'crossette', 'palm'],      pal: 'crimson', minGap: 7.5, maxGap: 10.0 },
    t20: { mode: 'night_extra', styles: ['willow', 'strobe', 'crossette'],   pal: 'jade',    minGap: 7.5, maxGap: 10.0 },
    t21: { mode: 'day',         styles: ['strobe', 'confetti'],              pal: 'peach',   minGap: 6.8, maxGap: 9.8  },
    t22: { mode: 'day',         styles: ['strobe', 'confetti'],              pal: 'mai',     minGap: 6.8, maxGap: 9.8  },
    t23: { mode: 'day',         styles: ['confetti', 'strobe'],              pal: 'day',     minGap: 6.4, maxGap: 9.4  },
    t24: { mode: 'day_extra',   styles: ['confetti', 'strobe'],              pal: 'mai',     minGap: 7.5, maxGap: 10.0 },
    t25: { mode: 'night_extra', styles: ['crossette', 'strobe'],             pal: 'neon',    minGap: 7.8, maxGap: 10.0, pixel: true },
    t26: { mode: 'night_extra', styles: ['heart', 'crossette', 'strobe'],    pal: 'gold',    minGap: 7.5, maxGap: 10.0, clipWin: true }
  };

  /* Helper: heart curve normalized to [-1, 1] */
  function heartPoints(n) {
    var out = [];
    for (var i = 0; i < n; i++) {
      var a = (i / n) * PI2;
      var s = Math.sin(a);
      var x = 16 * s * s * s;
      var y = -(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a));
      out.push([x / 17, y / 17]);
    }
    return out;
  }

  function isDay() {
    return H.getAttribute('data-theme') !== 'dark';
  }

  var DAY_COL_CACHE = {};
  function dayCol(col) {
    if (typeof col !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(col)) return col;
    if (DAY_COL_CACHE[col]) return DAY_COL_CACHE[col];
    var r = parseInt(col.slice(1, 3), 16) / 255;
    var g = parseInt(col.slice(3, 5), 16) / 255;
    var b = parseInt(col.slice(5, 7), 16) / 255;
    var max = Math.max(r, g, b);
    var min = Math.min(r, g, b);
    var l = (max + min) * 0.5;
    if (l > 0.86) {
      DAY_COL_CACHE[col] = '#f59e0b';
      return '#f59e0b';
    }
    var h = 0, s = 0, d = max - min;
    if (d !== 0) {
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6;
      else if (max === g) h = ((b - r) / d + 2) / 6;
      else h = ((r - g) / d + 4) / 6;
    }
    if (s < 0.85) s = 0.85;
    if (l > 0.50) l = 0.50;
    var q = l < 0.5 ? l * (1 + s) : l + s - l * s;
    var p = 2 * l - q;
    function h2r(t) {
      if (t < 0) t += 1;
      if (t > 1) t -= 1;
      if (t < 1 / 6) return p + (q - p) * 6 * t;
      if (t < 1 / 2) return q;
      if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
      return p;
    }
    function hx(v) {
      var n = Math.max(0, Math.min(255, Math.round(v * 255))).toString(16);
      return n.length < 2 ? '0' + n : n;
    }
    var out = '#' + hx(h2r(h + 1 / 3)) + hx(h2r(h)) + hx(h2r(h - 1 / 3));
    DAY_COL_CACHE[col] = out;
    return out;
  }

  /* Core particle simulation engine instance */
  function createSim(opts) {
    var ambient = !!opts.ambient;
    var page = !!opts.page;
    var day = !!opts.day;
    var pixel = !!opts.pixel;
    var clipWin = !!opts.clipWin;
    var shells = [];
    var parts = [];
    var flashes = [];
    var crackers = [];
    var embers = [];
    var fountains = [];
    var avgDt = 0.0167;
    var perfScale = 1.0;

    function setDay(b) {
      day = !!b;
    }

    function count() {
      return parts.length + shells.length;
    }

    function isMob(w) {
      return (W.innerWidth || w) < 640 || w < 430;
    }

    function maxParts(w) {
      var base = page ? (isMob(w) ? 220 : 700) : (ambient ? (isMob(w) ? 130 : 250) : (isMob(w) ? 350 : 900));
      return Math.max(40, Math.round(base * perfScale));
    }

    function canAdd(w, want) {
      var room = maxParts(w) - parts.length - (page ? shells.length : 0);
      if (room <= 0) return 0;
      if (want <= 1) return 1;
      var scaled = Math.max(4, Math.round(want * perfScale));
      return scaled < room ? scaled : room;
    }

    function spawnFlash(x, y, r, col, dur) {
      flashes.push({ x: x, y: y, r: r, col: col, t: 0, dur: dur || 0.16 });
    }

    function spawnAerial(w, h, style, palColors, xNorm, yNorm, scaleMul) {
      var sx = xNorm !== undefined ? w * xNorm : w * rand(0.14, 0.86);
      var ty = yNorm !== undefined ? h * yNorm : h * rand(0.14, 0.42);
      var tx = clamp(sx + rand(-w * 0.05, w * 0.05), w * 0.08, w * 0.92);
      var dur = ambient ? rand(0.72, 1.02) : rand(0.68, 0.98);
      shells.push({
        sx: sx, sy: h + 6, tx: tx, ty: ty,
        x: sx, y: h + 6, t: 0, dur: dur,
        style: style, pal: palColors, scale: scaleMul || 1,
        trail: [], emberAcc: 0
      });
    }

    function spawnCorner(w, h, style, palColors, side, lane, scaleMul) {
      var mob = isMob(w);
      var isL = side === 'L';
      var sx = isL ? -8 : w + 8;
      var sy = h + 8;
      var fx, fy;
      if (mob) {
        if (lane === 'mid') {
          fx = rand(0.12, 0.24);
          fy = rand(0.30, 0.46);
        } else {
          fx = rand(0.14, 0.26);
          fy = rand(0.10, 0.22);
        }
      } else {
        if (lane === 'mid') {
          fx = rand(0.07, 0.19);
          fy = rand(0.32, 0.50);
        } else if (lane === 'in') {
          fx = rand(0.18, 0.30);
          fy = rand(0.12, 0.30);
        } else {
          fx = rand(0.06, 0.17);
          fy = rand(0.10, 0.24);
        }
      }
      var tx = isL ? w * fx : w * (1 - fx);
      var ty = h * fy;
      shells.push({
        sx: sx, sy: sy, tx: tx, ty: ty,
        x: sx, y: sy, t: 0, dur: rand(0.82, 1.12),
        style: style, pal: palColors, scale: scaleMul || 1,
        trail: [], emberAcc: 0
      });
      return { sx: sx, sy: sy, tx: tx, ty: ty, side: side };
    }

    function spawnFountain(w, h, palColors, side) {
      fountains.push({
        x: side === 'L' ? 10 : w - 10,
        y: h + 4,
        dir: side === 'L' ? 1 : -1,
        t: 0,
        dur: 1.3,
        acc: 0,
        pal: palColors,
        idx: 0
      });
    }

    function spawnConfetti(w, h, palColors, xNorm, yNorm, countMul) {
      var mob = isMob(w);
      var cx = xNorm !== undefined ? w * xNorm : w * rand(0.16, 0.84);
      var cy = yNorm !== undefined ? h * yNorm : h * (ambient ? rand(0.12, 0.34) : rand(0.18, 0.44));
      var baseN = ambient ? (mob ? 22 : 34) : (mob ? 38 : 64);
      var n = canAdd(w, Math.round(baseN * (countMul || 1)));
      var rad = Math.min(w, h) * (ambient ? 0.24 : 0.32);
      spawnFlash(cx, cy, rad * 0.32, '#fff6c9', 0.12);
      for (var i = 0; i < n; i++) {
        var ang = rand(-Math.PI * 0.95, -Math.PI * 0.05) + rand(-0.35, 0.35);
        var spd = rad * rand(0.55, 1.65);
        var col = palColors[i % palColors.length];
        parts.push({
          kind: 'confetti',
          x: cx + rand(-8, 8), y: cy + rand(-6, 6),
          vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd - rand(20, 60),
          drag: rand(1.9, 2.7), g: mob ? rand(58, 88) : rand(76, 118),
          t: 0, life: rand(1.8, 2.8),
          col: col, w: rand(4.5, 8.5), h: rand(2.5, 5.2),
          rot: rand(0, PI2), vr: rand(-6, 6),
          spin: rand(0, PI2), vspin: rand(5, 11),
          swayPh: rand(0, PI2), swayAmp: rand(16, 36), swayFrq: rand(2.5, 4.8)
        });
      }
    }

    function spawnFirecracker(w, h, palColors, side) {
      var mob = isMob(w);
      var left = side === 'L' ? true : (side === 'R' ? false : Math.random() < 0.5);
      var x = ambient
        ? (left ? w * rand(0.08, 0.18) : w * rand(0.82, 0.92))
        : (left ? w * rand(0.08, 0.20) : w * rand(0.80, 0.92));
      var topY = h * (ambient ? 0.18 : 0.16);
      var botY = h * (ambient ? 0.78 : 0.72);
      var pops = mob ? 8 : 11;
      crackers.push({
        x: x, topY: topY, botY: botY,
        total: pops, left: pops,
        t: 0, gap: 0.085, pal: palColors,
        sway: 0, swayV: 0
      });
    }

    function explodeShell(sh, w, h) {
      var mob = isMob(w);
      var amb = ambient || (page && mob);   /* lớp trang: máy tính dùng số hạt đầy đủ, điện thoại dùng số hạt nhẹ */
      var style = sh.style;
      var pal = sh.pal;
      var rad = Math.min(w, h) * (page ? rand(0.17, 0.24) : (ambient ? rand(0.16, 0.23) : rand(0.20, 0.30))) * (sh.scale || 1);
      var x = sh.tx, y = sh.ty;

      spawnFlash(x, y, rad * 0.52, pal[0], 0.16);

      if (style === 'peony') {
        var n = canAdd(w, amb ? (mob ? 26 : 44) : (mob ? 44 : 76));
        for (var i = 0; i < n; i++) {
          var a = (i / n) * PI2 + rand(-0.14, 0.14);
          var sp = rad * rand(1.15, 2.35);
          var c = i % 7 === 0 ? '#ffffff' : pal[i % pal.length];
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            drag: 2.2, g: mob ? 42 : 68, t: 0, life: rand(1.15, 1.55),
            col: c, sz: mob ? 2.2 : 2.9, tr: [], trMax: 5, tw: rand(0, PI2), bright: true
          });
        }
      } else if (style === 'chrys') {
        var n = canAdd(w, amb ? (mob ? 28 : 48) : (mob ? 46 : 82));
        for (var i = 0; i < n; i++) {
          var a = (i / n) * PI2 + rand(-0.08, 0.08);
          var ringMul = (i % 2 === 0) ? rand(1.75, 2.35) : rand(1.1, 1.55);
          var sp = rad * ringMul;
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            drag: 1.95, g: mob ? 48 : 74, t: 0, life: rand(1.35, 1.85),
            col: pal[i % pal.length], sz: mob ? 2.1 : 2.7, tr: [], trMax: mob ? 8 : 12,
            tw: rand(0, PI2), bright: true
          });
        }
      } else if (style === 'willow') {
        var n = canAdd(w, amb ? (mob ? 24 : 40) : (mob ? 38 : 68));
        var wPal = ['#ffd75e', '#fbbf24', '#fde047', '#fff6c9'];
        for (var i = 0; i < n; i++) {
          var a = (i / n) * PI2 + rand(-0.12, 0.12);
          var sp = rad * rand(0.95, 1.85);
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            drag: 1.65, g: mob ? 76 : 116, t: 0, life: rand(1.85, 2.35),
            col: wPal[i % wPal.length], sz: mob ? 2.0 : 2.5, tr: [], trMax: mob ? 10 : 15,
            tw: rand(0, PI2), willow: true
          });
        }
      } else if (style === 'ring') {
        var n = canAdd(w, amb ? (mob ? 24 : 38) : (mob ? 36 : 60));
        var tilt = rand(0.72, 1.0);
        var rot = rand(-0.35, 0.35);
        var cr = Math.cos(rot), sr = Math.sin(rot);
        var innerN = Math.floor(n * 0.35);
        var outerN = n - innerN;
        for (var i = 0; i < outerN; i++) {
          var a = (i / outerN) * PI2;
          var lx = Math.cos(a) * rad * 2.1, ly = Math.sin(a) * rad * 2.1 * tilt;
          parts.push({
            kind: 'spark', x: x, y: y, vx: lx * cr - ly * sr, vy: lx * sr + ly * cr,
            drag: 2.15, g: mob ? 38 : 58, t: 0, life: rand(1.2, 1.55),
            col: pal[0], sz: mob ? 2.3 : 3.0, tr: [], trMax: 6, tw: rand(0, PI2), bright: true
          });
        }
        for (var j = 0; j < innerN; j++) {
          var a2 = (j / innerN) * PI2;
          var lx2 = Math.cos(a2) * rad * 1.15, ly2 = Math.sin(a2) * rad * 1.15 * tilt;
          parts.push({
            kind: 'spark', x: x, y: y, vx: lx2 * cr - ly2 * sr, vy: lx2 * sr + ly2 * cr,
            drag: 2.15, g: mob ? 38 : 58, t: 0, life: rand(1.05, 1.35),
            col: pal[1 % pal.length], sz: mob ? 2.0 : 2.5, tr: [], trMax: 5, tw: rand(0, PI2), bright: true
          });
        }
      } else if (style === 'heart') {
        var n = canAdd(w, amb ? (mob ? 26 : 42) : (mob ? 40 : 66));
        var pts = heartPoints(n);
        var hPal = ['#f472b6', '#ef4444', '#fda4af', '#ffd75e'];
        for (var i = 0; i < n; i++) {
          var pt = pts[i];
          var sp = rad * 2.25;
          parts.push({
            kind: 'spark', x: x, y: y, vx: pt[0] * sp, vy: pt[1] * sp,
            drag: 2.3, g: mob ? 32 : 48, t: 0, life: rand(1.3, 1.75),
            col: hPal[i % hPal.length], sz: mob ? 2.4 : 3.1, tr: [], trMax: 6,
            tw: rand(0, PI2), bright: true
          });
        }
      } else if (style === 'palm') {
        var fronds = mob ? 6 : 8;
        if (page) fronds = canAdd(w, fronds);
        var baseRot = rand(0, PI2);
        for (var f = 0; f < fronds; f++) {
          var a = baseRot + (f / fronds) * PI2 + rand(-0.12, 0.12);
          var sp = rad * rand(1.75, 2.35);
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - rad * 0.25,
            drag: 1.55, g: mob ? 82 : 122, t: 0, life: rand(1.35, 1.75),
            col: f % 2 === 0 ? '#ffd75e' : pal[f % pal.length],
            sz: mob ? 3.2 : 4.2, tr: [], trMax: mob ? 11 : 15,
            tw: rand(0, PI2), palm: true, shedAcc: 0
          });
        }
      } else if (style === 'crossette') {
        var comets = mob ? 5 : 7;
        if (page) comets = canAdd(w, comets);
        var baseA = rand(0, PI2);
        for (var k = 0; k < comets; k++) {
          var a = baseA + (k / comets) * PI2 + rand(-0.1, 0.1);
          var sp = rad * rand(1.55, 1.95);
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            drag: 1.5, g: mob ? 42 : 66, t: 0, life: rand(0.45, 0.56),
            col: pal[k % pal.length], sz: mob ? 3.0 : 3.8, tr: [], trMax: 7,
            tw: rand(0, PI2), cross: true, crossPal: pal, crossRad: rad * 0.58
          });
        }
      } else if (style === 'strobe') {
        var n = canAdd(w, amb ? (mob ? 28 : 46) : (mob ? 46 : 78));
        for (var i = 0; i < n; i++) {
          var a = rand(0, PI2);
          var sp = rad * rand(0.45, 2.15);
          parts.push({
            kind: 'spark', x: x, y: y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            drag: 2.55, g: mob ? 28 : 44, t: 0, life: rand(1.45, 2.15),
            col: i % 3 === 0 ? '#fffbeb' : pal[i % pal.length],
            sz: mob ? 2.4 : 3.1, tr: [], trMax: 3,
            tw: rand(0, PI2), strobe: true, strobeHz: rand(14, 24)
          });
        }
      }
    }

    function splitCrossette(p, w) {
      var mob = isMob(w);
      var subN = canAdd(w, 4);
      if (subN < 2) return;
      spawnFlash(p.x, p.y, p.crossRad * 0.45, '#fffbeb', 0.11);
      var base = Math.atan2(p.vy, p.vx) + Math.PI * 0.25;
      for (var i = 0; i < subN; i++) {
        var a = base + (i / subN) * PI2;
        var sp = p.crossRad * rand(1.45, 1.95);
        parts.push({
          kind: 'spark', x: p.x, y: p.y,
          vx: p.vx * 0.25 + Math.cos(a) * sp, vy: p.vy * 0.25 + Math.sin(a) * sp,
          drag: 2.2, g: mob ? 48 : 74, t: 0, life: rand(0.85, 1.15),
          col: p.crossPal[(i + 1) % p.crossPal.length],
          sz: mob ? 2.1 : 2.7, tr: [], trMax: 6, tw: rand(0, PI2), bright: true
        });
      }
    }

    function stepFirecrackers(dt, w, h) {
      var mob = isMob(w);
      for (var i = crackers.length - 1; i >= 0; i--) {
        var fc = crackers[i];
        fc.t -= dt;
        /* damped pendulum sway after pops */
        fc.swayV += (-22 * fc.sway - 3.6 * fc.swayV) * dt;
        fc.sway += fc.swayV * dt;
        if (fc.left > 0 && fc.t <= 0) {
          var frac = fc.left / fc.total;
          var py = fc.topY + (fc.botY - fc.topY) * frac;
          var px = fc.x + Math.sin(fc.sway) * (py - fc.topY) * 0.25 + (fc.left % 2 === 0 ? -6 : 6);
          fc.left--;
          fc.t = fc.gap * rand(0.72, 1.25);
          fc.swayV += (fc.left % 2 === 0 ? 1 : -1) * rand(1.4, 2.8);

          /* Pop flash */
          spawnFlash(px, py, mob ? 18 : 26, '#fde047', 0.10);

          /* Bright orange-gold crackle sparks */
          var sn = canAdd(w, mob ? 6 : 10);
          for (var s = 0; s < sn; s++) {
            var a = rand(0, PI2);
            var sp = rand(mob ? 48 : 70, mob ? 120 : 180);
            parts.push({
              kind: 'spark', x: px, y: py, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
              drag: 3.1, g: mob ? 90 : 130, t: 0, life: rand(0.28, 0.52),
              col: s % 2 === 0 ? '#fffbeb' : '#fbbf24',
              sz: mob ? 1.8 : 2.3, tr: [], trMax: 4, tw: rand(0, PI2), bright: true
            });
          }

          /* Red paper scraps (xac phao) fluttering out */
          var pn = canAdd(w, mob ? 5 : 9);
          for (var k = 0; k < pn; k++) {
            var pa = rand(-Math.PI, 0) + rand(-0.6, 0.6);
            var psp = rand(mob ? 40 : 55, mob ? 110 : 165);
            parts.push({
              kind: 'confetti',
              x: px, y: py, vx: Math.cos(pa) * psp, vy: Math.sin(pa) * psp - 20,
              drag: rand(2.3, 3.2), g: mob ? rand(62, 92) : rand(80, 120),
              t: 0, life: rand(1.2, 2.0),
              col: k % 4 === 0 ? '#fbbf24' : (k % 2 === 0 ? '#dc2626' : '#ef4444'),
              w: rand(4.0, 7.5), h: rand(2.4, 4.5),
              rot: rand(0, PI2), vr: rand(-8, 8),
              spin: rand(0, PI2), vspin: rand(6, 12),
              swayPh: rand(0, PI2), swayAmp: rand(14, 30), swayFrq: rand(3.0, 5.2)
            });
          }
        }
        if (fc.left <= 0 && Math.abs(fc.sway) < 0.01 && Math.abs(fc.swayV) < 0.02) {
          crackers.splice(i, 1);
        }
      }
    }

    function step(dt, w, h) {
      /* Adaptive FPS smoothing */
      avgDt = avgDt * 0.9 + dt * 0.1;
      if (avgDt > 0.025) {
        perfScale = Math.max(0.45, perfScale - dt * 0.45);
      } else if (avgDt < 0.020 && perfScale < 1.0) {
        perfScale = Math.min(1.0, perfScale + dt * 0.25);
      }

      /* Shells rising with realistic deceleration */
      for (var i = shells.length - 1; i >= 0; i--) {
        var s = shells[i];
        s.t += dt;
        var u = clamp(s.t / s.dur, 0, 1);
        var e = 1 - Math.pow(1 - u, 2.25);
        s.x = s.sx + (s.tx - s.sx) * u;
        s.y = s.sy + (s.ty - s.sy) * e;
        s.trail.push([s.x, s.y]);
        if (s.trail.length > 9) s.trail.shift();

        s.emberAcc += dt;
        if (s.emberAcc > 0.045 && embers.length < 90) {
          s.emberAcc = 0;
          embers.push({
            x: s.x + rand(-1.5, 1.5), y: s.y,
            vx: rand(-14, 14), vy: rand(12, 34),
            t: 0, life: rand(0.22, 0.42), col: '#ffd75e', sz: rand(1.1, 1.9)
          });
        }
        if (s.t >= s.dur) {
          explodeShell(s, w, h);
          shells.splice(i, 1);
        }
      }

      /* Firecracker strings */
      stepFirecrackers(dt, w, h);

      /* Corner fountains */
      var mobF = isMob(w);
      for (var fnIdx = fountains.length - 1; fnIdx >= 0; fnIdx--) {
        var fn = fountains[fnIdx];
        fn.t += dt;
        if (fn.t >= fn.dur) { fountains.splice(fnIdx, 1); continue; }
        fn.acc += dt;
        while (fn.acc >= 0.028) {
          fn.acc -= 0.028;
          if (canAdd(w, 1) > 0) {
            var deg = rand(62, 80);
            var radA = deg * Math.PI / 180;
            var fSpd = rand(0.62, 0.92) * h;
            var fCols = ['#ffd75e', '#fbbf24', '#fde047', (fn.pal && fn.pal[0]) || '#ef4444'];
            var fCol = fCols[(fn.idx++) % fCols.length];
            parts.push({
              kind: 'spark',
              x: fn.x, y: fn.y,
              vx: fn.dir * Math.cos(radA) * fSpd,
              vy: -Math.sin(radA) * fSpd,
              drag: 0.9,
              g: 560 * (h / 768),
              t: 0, life: rand(0.85, 1.25),
              col: fCol, sz: mobF ? 2.0 : 2.6,
              tr: [], trMax: 6, tw: rand(0, PI2), bright: true
            });
          }
        }
      }

      /* Rising embers */
      for (var eIdx = embers.length - 1; eIdx >= 0; eIdx--) {
        var em = embers[eIdx];
        em.t += dt;
        if (em.t >= em.life) { embers.splice(eIdx, 1); continue; }
        em.x += em.vx * dt;
        em.y += em.vy * dt;
        em.vy += 45 * dt;
      }

      /* Particles (sparks + confetti/scraps) */
      for (var pIdx = parts.length - 1; pIdx >= 0; pIdx--) {
        var p = parts[pIdx];
        p.t += dt;
        if (p.t >= p.life) {
          if (p.cross) splitCrossette(p, w);
          parts.splice(pIdx, 1);
          continue;
        }
        var d = Math.exp(-p.drag * dt);
        p.vx *= d;
        p.vy = p.vy * d + p.g * dt;
        if (p.kind === 'confetti') {
          p.swayPh += p.swayFrq * dt;
          p.x += (p.vx + Math.sin(p.swayPh) * p.swayAmp) * dt;
          p.y += p.vy * dt;
          p.rot += p.vr * dt;
          p.spin += p.vspin * dt;
        } else {
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.tr.push([p.x, p.y]);
          if (p.tr.length > p.trMax) p.tr.shift();
          if (p.palm) {
            p.shedAcc += dt;
            if (p.shedAcc > 0.055 && embers.length < 110) {
              p.shedAcc = 0;
              embers.push({
                x: p.x, y: p.y, vx: p.vx * 0.12 + rand(-18, 18), vy: p.vy * 0.12 + rand(-10, 22),
                t: 0, life: rand(0.32, 0.58), col: '#fde047', sz: rand(1.2, 2.0)
              });
            }
          }
        }
      }

      /* Flashes */
      for (var fIdx = flashes.length - 1; fIdx >= 0; fIdx--) {
        flashes[fIdx].t += dt;
        if (flashes[fIdx].t >= flashes[fIdx].dur) flashes.splice(fIdx, 1);
      }
    }

    function draw(ctx, w, h, metrics) {
      ctx.clearRect(0, 0, w, h);
      ctx.save();

      if (clipWin && metrics) {
        ctx.beginPath();
        var sl = metrics.sl || 94, sr = metrics.sr || 94, bt = metrics.bt || 128, bb = metrics.bb || 128;
        ctx.rect(8, Math.max(bt * 0.85, 30), Math.max(24, sl - 16), Math.max(40, h - bt * 1.1 - bb * 0.9));
        ctx.rect(w - Math.max(24, sr - 16) - 8, Math.max(bt * 0.85, 30), Math.max(24, sr - 16), Math.max(40, h - bt * 1.1 - bb * 0.9));
        ctx.rect(sl * 0.6, 4, w - sl * 0.6 - sr * 0.6, Math.max(24, bt - 6));
        ctx.clip();
      }

      /* 1. Draw unpopped hanging firecracker strings (source-over) */
      ctx.globalCompositeOperation = 'source-over';
      for (var ci = 0; ci < crackers.length; ci++) {
        var fc = crackers[ci];
        if (fc.left <= 0) continue;
        var span = fc.botY - fc.topY;
        var curBot = fc.topY + span * (fc.left / fc.total);
        ctx.save();
        ctx.translate(fc.x, fc.topY);
        ctx.rotate(fc.sway * 0.25);
        /* Fuse cord */
        ctx.strokeStyle = '#fbbf24';
        ctx.lineWidth = 2;
        ctx.globalAlpha = 0.88;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(0, curBot - fc.topY);
        ctx.stroke();
        /* Remaining red firecracker tubes */
        for (var j = 0; j < fc.left; j++) {
          var fy = ((j + 0.5) / fc.total) * span;
          var side = (j % 2 === 0) ? -1 : 1;
          ctx.save();
          ctx.translate(side * 5, fy);
          ctx.rotate(side * 0.35);
          ctx.fillStyle = '#dc2626';
          ctx.fillRect(-3, -6, 6, 12);
          ctx.fillStyle = '#fde047';
          ctx.fillRect(-3, -2, 6, 2.2);
          ctx.restore();
        }
        ctx.restore();
      }

      /* 2. Draw confetti & firecracker paper scraps (source-over so vivid on daytime skies) */
      for (var pi = 0; pi < parts.length; pi++) {
        var p = parts[pi];
        if (p.kind !== 'confetti') continue;
        var u = p.t / p.life;
        var al = u > 0.72 ? Math.pow(1 - (u - 0.72) / 0.28, 1.3) : 0.94;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.scale(Math.max(0.18, Math.abs(Math.cos(p.spin))), 1);
        ctx.globalAlpha = al;
        ctx.fillStyle = p.col;
        ctx.fillRect(-p.w * 0.5, -p.h * 0.5, p.w, p.h);
        ctx.restore();
      }

      /* 3. Draw luminous fireworks: flashes, rising shells, embers, sparks (day: source-over, night: lighter) */
      ctx.globalCompositeOperation = day ? 'source-over' : 'lighter';

      for (var fi = 0; fi < flashes.length; fi++) {
        var f = flashes[fi];
        var fa = Math.max(0, 1 - f.t / f.dur);
        var gr = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r * (0.55 + 0.55 * (1 - fa)));
        if (day) {
          gr.addColorStop(0, 'rgba(255,196,60,' + (fa * 0.55).toFixed(2) + ')');
          gr.addColorStop(0.45, 'rgba(255,120,60,' + (fa * 0.25).toFixed(2) + ')');
          gr.addColorStop(1, 'rgba(0,0,0,0)');
          ctx.globalAlpha = fa * 0.7;
        } else {
          gr.addColorStop(0, 'rgba(255,255,245,' + (fa * 0.85).toFixed(2) + ')');
          gr.addColorStop(0.45, f.col);
          gr.addColorStop(1, 'rgba(0,0,0,0)');
          ctx.globalAlpha = fa * 0.85;
        }
        ctx.fillStyle = gr;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, PI2);
        ctx.fill();
      }

      for (var si = 0; si < shells.length; si++) {
        var sh = shells[si];
        var tr = sh.trail;
        for (var tj = 0; tj < tr.length; tj++) {
          var frac = (tj + 1) / tr.length;
          ctx.globalAlpha = day ? (frac * 0.95) : (frac * 0.8);
          ctx.fillStyle = day
            ? (tj === tr.length - 1 ? '#dc2626' : '#ea580c')
            : (tj === tr.length - 1 ? '#ffffff' : '#fff0b3');
          if (pixel) {
            ctx.fillRect(Math.round(tr[tj][0] / 3) * 3, Math.round(tr[tj][1] / 3) * 3, 3, 3);
          } else {
            ctx.beginPath();
            ctx.arc(tr[tj][0], tr[tj][1], day ? (1.4 + frac * 2.0) : (1.1 + frac * 1.6), 0, PI2);
            ctx.fill();
          }
        }
      }

      for (var ei = 0; ei < embers.length; ei++) {
        var em = embers[ei];
        var ea = Math.max(0, 1 - em.t / em.life);
        ctx.globalAlpha = day ? (ea * 0.9) : (ea * 0.72);
        ctx.fillStyle = day ? '#f59e0b' : em.col;
        ctx.beginPath();
        ctx.arc(em.x, em.y, em.sz * (0.5 + 0.5 * ea), 0, PI2);
        ctx.fill();
      }

      for (var ki = 0; ki < parts.length; ki++) {
        var sp = parts[ki];
        if (sp.kind !== 'spark') continue;
        var su = sp.t / sp.life;
        if (su >= 1) continue;
        var sal = Math.pow(1 - su, 1.45);
        if (sp.strobe) {
          var pulse = Math.sin(sp.t * sp.strobeHz + sp.tw);
          sal *= pulse > -0.15 ? (0.45 + 0.55 * Math.abs(pulse)) : 0.08;
        } else if (su > 0.72) {
          sal *= 0.45 + 0.55 * Math.abs(Math.sin(sp.t * 26 + sp.tw));
        }

        var scol = day ? dayCol(sp.col) : sp.col;

        if (pixel) {
          ctx.globalAlpha = Math.ceil(sal * 4) / 4;
          ctx.fillStyle = scol;
          ctx.fillRect(Math.round(sp.x / 3) * 3, Math.round(sp.y / 3) * 3, 3, 3);
          continue;
        }

        if (sp.tr.length > 1) {
          ctx.strokeStyle = scol;
          ctx.lineWidth = (day ? (sp.sz * 1.15) : (sp.sz * (sp.willow ? 0.78 : 0.88))) * (page ? 1.25 : 1);
          ctx.lineCap = 'round';
          ctx.globalAlpha = day ? (sal * 0.9) : (sal * (sp.willow ? 0.65 : 0.72));
          ctx.beginPath();
          ctx.moveTo(sp.tr[0][0], sp.tr[0][1]);
          for (var ti = 1; ti < sp.tr.length; ti++) {
            ctx.lineTo(sp.tr[ti][0], sp.tr[ti][1]);
          }
          ctx.stroke();
        }

        var rr = sp.sz * (1 - su * 0.28) * (page ? 1.25 : 1);
        ctx.globalAlpha = day ? (sal * 0.22) : (sal * 0.34);
        ctx.fillStyle = scol;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, rr * 2.1, 0, PI2);
        ctx.fill();

        ctx.globalAlpha = sal;
        ctx.fillStyle = day ? scol : ((su < 0.24 && sp.bright) ? '#ffffff' : sp.col);
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, rr, 0, PI2);
        ctx.fill();
      }

      ctx.restore();
    }

    function hasWork() {
      return shells.length > 0 || parts.length > 0 || flashes.length > 0 || crackers.length > 0 || embers.length > 0 || fountains.length > 0;
    }

    return {
      spawnAerial: spawnAerial,
      spawnCorner: spawnCorner,
      spawnFountain: spawnFountain,
      spawnConfetti: spawnConfetti,
      spawnFirecracker: spawnFirecracker,
      setDay: setDay,
      count: count,
      step: step,
      draw: draw,
      hasWork: hasWork
    };
  }

  /* ===================== 1. AMBIENT ENGINE (for all 26 themes in .m3h-win) ===================== */
  var AMB = {
    active: false,
    key: null,
    cls: null,
    cv: null,
    ctx: null,
    win: null,
    raf: 0,
    vis: true,
    lastT: 0,
    nextT: 0,
    w: 524,
    h: 446,
    dpr: 1,
    metrics: null,
    sim: null,
    cfg: null,
    idx: 0,
    io: null,
    ro: null,
    mo: null,
    onVis: null,
    onResize: null,
    onMq: null
  };

  function measureWin(win) {
    var wr = win.getBoundingClientRect();
    var w = Math.max(1, Math.round(wr.width || win.clientWidth || 524));
    var h = Math.max(1, Math.round(wr.height || win.clientHeight || 446));
    var lg = D.querySelector('.m3h-logo .cbl-in') || D.querySelector('.m3h-logo');
    var bt = Math.round(h * 0.28), bb = bt, sl = Math.round(w * 0.18), sr = sl;
    if (lg) {
      var lr = lg.getBoundingClientRect();
      if (lr.width > 0 && lr.height > 0) {
        bt = Math.max(24, Math.round(lr.top - wr.top));
        bb = Math.max(24, Math.round(wr.bottom - lr.bottom));
        sl = Math.max(20, Math.round(lr.left - wr.left));
        sr = Math.max(20, Math.round(wr.right - lr.right));
      }
    }
    return { w: w, h: h, bt: bt, bb: bb, sl: sl, sr: sr };
  }

  function stopAmbient() {
    AMB.active = false;
    if (AMB.raf) { cancelAnimationFrame(AMB.raf); AMB.raf = 0; }
    if (AMB.io) { try { AMB.io.disconnect(); } catch (e) {} AMB.io = null; }
    if (AMB.ro) { try { AMB.ro.disconnect(); } catch (e) {} AMB.ro = null; }
    if (AMB.mo) { try { AMB.mo.disconnect(); } catch (e) {} AMB.mo = null; }
    if (AMB.onVis) { D.removeEventListener('visibilitychange', AMB.onVis); AMB.onVis = null; }
    if (AMB.onResize) { W.removeEventListener('resize', AMB.onResize); AMB.onResize = null; }
    if (AMB.onMq && mql && mql.removeEventListener) {
      try { mql.removeEventListener('change', AMB.onMq); } catch (e) {}
      AMB.onMq = null;
    }
    if (AMB.cv) { try { AMB.cv.remove(); } catch (e) {} AMB.cv = null; }
    AMB.ctx = null;
    AMB.win = null;
    AMB.sim = null;
    AMB.cfg = null;
    AMB.key = null;
    AMB.cls = null;
  }

  function triggerAmbientBurst() {
    if (!AMB.sim || !AMB.cfg) return;
    var cfg = AMB.cfg;
    var st = cfg.styles[(AMB.idx++) % cfg.styles.length];
    var pal = PALETTES[cfg.pal] || PALETTES.tet;
    var w = AMB.w, h = AMB.h;
    var r = Math.random();
    /* Prefer side bands and top sky band around the centered logo */
    var xNorm;
    if (cfg.clipWin) {
      xNorm = r < 0.42 ? rand(0.06, 0.14) : (r < 0.84 ? rand(0.86, 0.94) : rand(0.35, 0.65));
    } else {
      xNorm = r < 0.38 ? rand(0.09, 0.24) : (r < 0.76 ? rand(0.76, 0.91) : rand(0.32, 0.68));
    }
    var yNorm = rand(0.14, 0.36);

    if (st === 'confetti') {
      AMB.sim.spawnConfetti(w, h, pal, xNorm, rand(0.14, 0.32), 0.75);
    } else if (st === 'firecracker') {
      AMB.sim.spawnFirecracker(w, h, pal, r < 0.5 ? 'L' : 'R');
    } else {
      AMB.sim.spawnAerial(w, h, st, pal, xNorm, yNorm, 0.86);
    }
  }

  function tetFxAmbTick(now) {
    AMB.raf = 0;
    if (!AMB.active || !AMB.cv || !AMB.cv.isConnected || (AMB.cls && !H.classList.contains(AMB.cls))) {
      stopAmbient();
      return;
    }
    if (isCalm()) {
      stopAmbient();
      return;
    }
    if (!AMB.vis || D.hidden) return;
    var dt = AMB.lastT ? Math.min(0.05, Math.max(0, (now - AMB.lastT) / 1000)) : 0.016;
    AMB.lastT = now;

    AMB.nextT -= dt;
    if (AMB.nextT <= 0) {
      triggerAmbientBurst();
      AMB.nextT = rand(AMB.cfg.minGap || 6.5, AMB.cfg.maxGap || 9.8);
    }

    AMB.sim.step(dt, AMB.w, AMB.h);
    AMB.ctx.setTransform(AMB.dpr, 0, 0, AMB.dpr, 0, 0);
    AMB.sim.draw(AMB.ctx, AMB.w, AMB.h, AMB.metrics);

    if (AMB.active && AMB.cv && AMB.cv.isConnected && !isCalm() && AMB.vis && !D.hidden) {
      AMB.raf = requestAnimationFrame(tetFxAmbTick);
    }
  }

  function startAmbient(themeKey) {
    stopAmbient();
    if (!themeKey || !THEMES[themeKey] || isCalm()) return false;
    var win = D.querySelector('.m3h-win');
    if (!win) return false;
    var cls = 't' + themeKey;
    var layer = win.querySelector('.' + cls + '-layer') || win;
    var cfg = THEMES[themeKey];

    var cv = D.createElement('canvas');
    cv.className = cls + '-amb';
    cv.setAttribute('aria-hidden', 'true');
    cv.setAttribute('data-tet-fx', 'ambient');
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;z-index:1;pointer-events:none';
    if (layer.firstChild) layer.insertBefore(cv, layer.firstChild);
    else layer.appendChild(cv);

    var ctx = cv.getContext && cv.getContext('2d');
    if (!ctx) { cv.remove(); return false; }

    AMB.active = true;
    AMB.key = themeKey;
    AMB.cls = cls;
    AMB.cv = cv;
    AMB.ctx = ctx;
    AMB.win = win;
    AMB.cfg = cfg;
    AMB.idx = Math.floor(Math.random() * cfg.styles.length);
    AMB.vis = true;
    AMB.sim = createSim({ ambient: true, pixel: !!cfg.pixel, clipWin: !!cfg.clipWin });
    /* Prompt subtle first burst so user sees effect quickly, then every 6-10s */
    AMB.nextT = rand(0.55, 1.05);

    function sizeAmb() {
      if (!AMB.active || !AMB.cv || !AMB.cv.isConnected) { stopAmbient(); return; }
      AMB.metrics = measureWin(win);
      AMB.w = AMB.metrics.w;
      AMB.h = AMB.metrics.h;
      AMB.dpr = Math.min(2, W.devicePixelRatio || 1);
      AMB.cv.width = Math.max(1, Math.round(AMB.w * AMB.dpr));
      AMB.cv.height = Math.max(1, Math.round(AMB.h * AMB.dpr));
    }
    sizeAmb();

    function syncAmb() {
      if (!AMB.active || !AMB.cv || !AMB.cv.isConnected || !H.classList.contains(cls)) {
        stopAmbient();
        return;
      }
      if (isCalm()) { stopAmbient(); return; }
      if (AMB.vis && !D.hidden && !AMB.raf) {
        AMB.lastT = performance.now();
        AMB.raf = requestAnimationFrame(tetFxAmbTick);
      } else if ((!AMB.vis || D.hidden) && AMB.raf) {
        cancelAnimationFrame(AMB.raf);
        AMB.raf = 0;
      }
    }

    if (typeof IntersectionObserver !== 'undefined') {
      AMB.io = new IntersectionObserver(function (es) {
        AMB.vis = !!(es[0] && es[0].isIntersecting);
        syncAmb();
      });
      AMB.io.observe(win);
    }
    if (typeof ResizeObserver !== 'undefined') {
      AMB.ro = new ResizeObserver(function () { sizeAmb(); });
      AMB.ro.observe(win);
    }
    AMB.onResize = function () { sizeAmb(); };
    W.addEventListener('resize', AMB.onResize);

    AMB.onVis = function () { syncAmb(); };
    D.addEventListener('visibilitychange', AMB.onVis);

    if (mql && mql.addEventListener) {
      AMB.onMq = function () { syncAmb(); };
      mql.addEventListener('change', AMB.onMq);
    }
    if (typeof MutationObserver !== 'undefined') {
      AMB.mo = new MutationObserver(function () { syncAmb(); });
      AMB.mo.observe(H, { attributes: true, attributeFilter: ['class'] });
    }

    syncAmb();
    return true;
  }

  /* ===================== 2. FULLSCREEN SHOW ENGINE (Celebration 6-7s & Greeting ~5s) ===================== */
  var SHOW = {
    active: false,
    cv: null,
    ctx: null,
    raf: 0,
    sim: null,
    w: 0,
    h: 0,
    dpr: 1,
    tStart: 0,
    lastT: 0,
    duration: 6.5,
    launchUntil: 4.8,
    schedule: [],
    schedIdx: 0,
    onVis: null,
    onResize: null,
    onMq: null,
    mo: null
  };

  function stopShow() {
    SHOW.active = false;
    if (SHOW.raf) { cancelAnimationFrame(SHOW.raf); SHOW.raf = 0; }
    if (SHOW.onVis) { D.removeEventListener('visibilitychange', SHOW.onVis); SHOW.onVis = null; }
    if (SHOW.onResize) { W.removeEventListener('resize', SHOW.onResize); SHOW.onResize = null; }
    if (SHOW.onMq && mql && mql.removeEventListener) {
      try { mql.removeEventListener('change', SHOW.onMq); } catch (e) {}
      SHOW.onMq = null;
    }
    if (SHOW.mo) { try { SHOW.mo.disconnect(); } catch (e) {} SHOW.mo = null; }
    if (SHOW.cv) { try { SHOW.cv.remove(); } catch (e) {} SHOW.cv = null; }
    SHOW.ctx = null;
    SHOW.sim = null;
    SHOW.schedule = [];
    SHOW.schedIdx = 0;
  }

  function buildShowSchedule(durationSec, stylePool, withFirecracker, withConfetti) {
    var list = [];
    var palKeys = ['crimson', 'gold', 'peach', 'mai', 'tet', 'jade'];
    var launchEnd = Math.max(2.2, durationSec - 1.9);
    var t = 0.05;
    var stepIdx = 0;
    var lastStyle = '';

    /* Opening salvo (staggered) */
    list.push({ t: 0.04, style: stylePool[0], x: rand(0.18, 0.30), y: rand(0.18, 0.30), pal: 'crimson' });
    list.push({ t: 0.24, style: stylePool[1 % stylePool.length], x: rand(0.70, 0.82), y: rand(0.16, 0.28), pal: 'gold' });
    if (withFirecracker) {
      list.push({ t: 0.35, style: 'firecracker', side: 'L', pal: 'crimson' });
    }
    t = 0.72;

    while (t < launchEnd) {
      var st = stylePool[stepIdx % stylePool.length];
      if (st === lastStyle && stylePool.length > 1) {
        st = stylePool[(stepIdx + 1) % stylePool.length];
      }
      lastStyle = st;
      stepIdx++;
      var xPos = (stepIdx % 3 === 0) ? rand(0.14, 0.32) : ((stepIdx % 3 === 1) ? rand(0.68, 0.86) : rand(0.36, 0.64));
      list.push({
        t: t,
        style: st,
        x: xPos,
        y: rand(0.14, 0.38),
        pal: palKeys[(stepIdx + Math.floor(Math.random() * 2)) % palKeys.length]
      });
      if (withConfetti && stepIdx % 3 === 2) {
        list.push({ t: t + 0.14, style: 'confetti', x: rand(0.24, 0.76), y: rand(0.18, 0.34), pal: 'tet' });
      }
      t += rand(0.46, 0.78);
    }

    /* Grand finale trio */
    if (withFirecracker && durationSec >= 5.5) {
      list.push({ t: Math.max(1.2, launchEnd - 0.9), style: 'firecracker', side: 'R', pal: 'crimson' });
    }
    list.push({ t: launchEnd - 0.22, style: stylePool[2 % stylePool.length], x: 0.24, y: 0.22, pal: 'gold' });
    list.push({ t: launchEnd - 0.08, style: stylePool[3 % stylePool.length], x: 0.76, y: 0.22, pal: 'peach' });
    list.push({ t: launchEnd + 0.08, style: stylePool[0], x: 0.50, y: 0.16, pal: 'crimson', scale: 1.15 });

    list.sort(function (a, b) { return a.t - b.t; });
    return list;
  }

  function tetFxShowTick(now) {
    SHOW.raf = 0;
    if (!SHOW.active || !SHOW.cv || !SHOW.cv.isConnected || isCalm()) {
      stopShow();
      return;
    }
    if (D.hidden) return;
    var elapsed = (now - SHOW.tStart) / 1000;
    var dt = SHOW.lastT ? Math.min(0.05, Math.max(0, (now - SHOW.lastT) / 1000)) : 0.016;
    SHOW.lastT = now;

    while (SHOW.schedIdx < SHOW.schedule.length && SHOW.schedule[SHOW.schedIdx].t <= elapsed) {
      var ev = SHOW.schedule[SHOW.schedIdx++];
      var pal = PALETTES[ev.pal] || PALETTES.tet;
      if (ev.style === 'firecracker') {
        SHOW.sim.spawnFirecracker(SHOW.w, SHOW.h, pal, ev.side);
      } else if (ev.style === 'confetti') {
        SHOW.sim.spawnConfetti(SHOW.w, SHOW.h, pal, ev.x, ev.y, 0.85);
      } else {
        SHOW.sim.spawnAerial(SHOW.w, SHOW.h, ev.style, pal, ev.x, ev.y, ev.scale || 1.0);
      }
    }

    SHOW.sim.step(dt, SHOW.w, SHOW.h);
    SHOW.ctx.setTransform(SHOW.dpr, 0, 0, SHOW.dpr, 0, 0);
    SHOW.sim.draw(SHOW.ctx, SHOW.w, SHOW.h, null);

    var done = elapsed >= SHOW.duration && !SHOW.sim.hasWork();
    if (!done && elapsed < SHOW.duration + 1.8 && SHOW.active && SHOW.cv && SHOW.cv.isConnected && !isCalm()) {
      SHOW.raf = requestAnimationFrame(tetFxShowTick);
    } else {
      stopShow();
    }
  }

  function pickShowStyles(count) {
    var pool = AERIAL_STYLES.slice();
    var out = [];
    while (out.length < count && pool.length > 0) {
      var idx = Math.floor(Math.random() * pool.length);
      out.push(pool.splice(idx, 1)[0]);
    }
    return out;
  }

  function playShow(opts) {
    stopShow();
    if (isCalm()) return false;
    opts = opts || {};
    var dur = (opts.durationMs || 6600) / 1000;
    var styles = (opts.styles && opts.styles.length) ? opts.styles : pickShowStyles(4);
    var id = opts.id || 'tet-cel-cv';

    var cv = D.createElement('canvas');
    cv.id = id;
    cv.setAttribute('aria-hidden', 'true');
    cv.setAttribute('data-tet-fx', 'show');
    cv.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;pointer-events:none;z-index:2147482400';
    D.body.appendChild(cv);

    var ctx = cv.getContext && cv.getContext('2d');
    if (!ctx) { cv.remove(); return false; }

    SHOW.active = true;
    SHOW.cv = cv;
    SHOW.ctx = ctx;
    SHOW.duration = dur;
    SHOW.sim = createSim({ ambient: false, day: isDay() });
    SHOW.schedule = buildShowSchedule(dur, styles, opts.firecracker !== false, opts.confetti !== false);
    SHOW.schedIdx = 0;

    function sizeShow() {
      if (!SHOW.active || !SHOW.cv) return;
      SHOW.dpr = Math.min(2, W.devicePixelRatio || 1);
      SHOW.w = W.innerWidth || 1024;
      SHOW.h = W.innerHeight || 768;
      SHOW.cv.width = Math.max(1, Math.round(SHOW.w * SHOW.dpr));
      SHOW.cv.height = Math.max(1, Math.round(SHOW.h * SHOW.dpr));
    }
    sizeShow();

    SHOW.onResize = function () { sizeShow(); };
    W.addEventListener('resize', SHOW.onResize);

    SHOW.onVis = function () {
      if (!SHOW.active) return;
      if (D.hidden) {
        if (SHOW.raf) { cancelAnimationFrame(SHOW.raf); SHOW.raf = 0; }
      } else if (!SHOW.raf && !isCalm()) {
        SHOW.lastT = performance.now();
        SHOW.raf = requestAnimationFrame(tetFxShowTick);
      }
    };
    D.addEventListener('visibilitychange', SHOW.onVis);

    if (mql && mql.addEventListener) {
      SHOW.onMq = function () { if (isCalm()) stopShow(); };
      mql.addEventListener('change', SHOW.onMq);
    }
    if (typeof MutationObserver !== 'undefined') {
      SHOW.mo = new MutationObserver(function () {
        if (isCalm()) { stopShow(); return; }
        if (SHOW.sim) SHOW.sim.setDay(isDay());
      });
      SHOW.mo.observe(H, { attributes: true, attributeFilter: ['class', 'data-theme'] });
    }

    SHOW.tStart = performance.now();
    SHOW.lastT = SHOW.tStart;
    SHOW.raf = requestAnimationFrame(tetFxShowTick);
    return true;
  }

  /* ===================== 3. PAGE CORNER FIREWORKS ENGINE (whole page, fixed z-index 39) ===================== */
  var PAGE = {
    active: false,
    key: null,
    cv: null,
    ctx: null,
    raf: 0,
    sim: null,
    w: 0,
    h: 0,
    dpr: 1,
    lastT: 0,
    tms: [],
    styles: [],
    pal: null,
    styleIdx: 0,
    cycleIdx: 0,
    altSide: 'L',
    t0: 0,
    n: 0,
    last: [],
    mo: null,
    onVis: null,
    onResize: null
  };

  var PAGE_DEF_STYLES = ['peony', 'chrys', 'willow', 'ring', 'palm'];

  function hasOpenModal() {
    var ms = D.querySelectorAll('.modal:not([hidden])');
    for (var i = 0; i < ms.length; i++) {
      if (W.getComputedStyle && W.getComputedStyle(ms[i]).display !== 'none') return true;
    }
    return false;
  }

  function pageBlocked() {
    return D.hidden || hasOpenModal() || SHOW.active;
  }

  function pageLater(ms, fn) {
    var id = setTimeout(function () {
      var idx = PAGE.tms.indexOf(id);
      if (idx >= 0) PAGE.tms.splice(idx, 1);
      if (PAGE.active) fn();
    }, ms);
    PAGE.tms.push(id);
    return id;
  }

  function stopPage() {
    PAGE.active = false;
    for (var i = 0; i < PAGE.tms.length; i++) clearTimeout(PAGE.tms[i]);
    PAGE.tms = [];
    if (PAGE.raf) { cancelAnimationFrame(PAGE.raf); PAGE.raf = 0; }
    if (PAGE.mo) { try { PAGE.mo.disconnect(); } catch (e) {} PAGE.mo = null; }
    if (PAGE.onVis) { D.removeEventListener('visibilitychange', PAGE.onVis); PAGE.onVis = null; }
    if (PAGE.onResize) { W.removeEventListener('resize', PAGE.onResize); PAGE.onResize = null; }
    if (PAGE.cv) { try { PAGE.cv.remove(); } catch (e) {} PAGE.cv = null; }
    PAGE.ctx = null;
    PAGE.sim = null;
    PAGE.key = null;
    PAGE.styles = [];
    PAGE.pal = null;
    PAGE.last = [];
    PAGE.n = 0;
    PAGE.w = 0;
    PAGE.h = 0;
    PAGE.dpr = 1;
    PAGE.lastT = 0;
    PAGE.styleIdx = 0;
    PAGE.cycleIdx = 0;
    PAGE.altSide = 'L';
  }

  function tetFxPageTick(now) {
    PAGE.raf = 0;
    if (!PAGE.active || !PAGE.cv || !PAGE.cv.isConnected || isCalm()) {
      stopPage();
      return;
    }
    if (D.hidden) return;
    var dt = PAGE.lastT ? Math.min(0.05, Math.max(0, (now - PAGE.lastT) / 1000)) : 0.016;
    PAGE.lastT = now;

    PAGE.sim.step(dt, PAGE.w, PAGE.h);
    PAGE.ctx.setTransform(PAGE.dpr, 0, 0, PAGE.dpr, 0, 0);
    PAGE.sim.draw(PAGE.ctx, PAGE.w, PAGE.h, null);

    if (PAGE.sim.hasWork()) {
      PAGE.raf = requestAnimationFrame(tetFxPageTick);
    } else {
      PAGE.ctx.setTransform(1, 0, 0, 1, 0, 0);
      PAGE.ctx.clearRect(0, 0, PAGE.cv.width, PAGE.cv.height);
    }
  }

  function ensurePageRaf() {
    if (!PAGE.active || PAGE.raf || D.hidden || isCalm() || !PAGE.sim || !PAGE.sim.hasWork()) return;
    PAGE.lastT = performance.now();
    PAGE.raf = requestAnimationFrame(tetFxPageTick);
  }

  function pageNextStyle() {
    if (!PAGE.styles.length) return 'peony';
    var st = PAGE.styles[PAGE.styleIdx % PAGE.styles.length];
    PAGE.styleIdx++;
    return st;
  }

  function pageSpawn(side, lane, style) {
    var mob = PAGE.w < 640;
    var sc = (lane === 'mid' ? 0.85 : 1.0) * (mob ? 0.9 : 1.0);
    return PAGE.sim.spawnCorner(PAGE.w, PAGE.h, style, PAGE.pal, side, lane, sc);
  }

  function pageScheduleCycle() {
    if (!PAGE.active) return;
    var mob = PAGE.w < 640;
    var lively = (performance.now() - PAGE.t0) < 45000;   /* 45 giây đầu + mỗi lần quay lại tab: rực rỡ; sau đó thư thả cho khách đọc trang */
    var gapMs = Math.round((lively ? (mob ? rand(2.2, 3.4) : rand(1.4, 2.3)) : (mob ? rand(4.5, 6.5) : rand(3.6, 5.6))) * 1000);
    pageLater(gapMs, pageRunCycleBeat);
  }

  function pageRunCycleBeat() {
    if (!PAGE.active || !PAGE.sim || isCalm()) { stopPage(); return; }
    if (pageBlocked()) {
      pageLater(1200, pageRunCycleBeat);
      return;
    }
    var beat = PAGE.cycleIdx % 6;
    PAGE.cycleIdx++;
    var st = pageNextStyle();
    var fired = [];
    var mob = PAGE.w < 640;

    if (beat === 0) {
      fired.push(pageSpawn('L', 'top', st));
      fired.push(pageSpawn('R', 'top', st));
    } else if (beat === 1) {
      fired.push(pageSpawn('L', 'mid', st));
      fired.push(pageSpawn('R', 'top', st));
    } else if (beat === 2) {
      fired.push(pageSpawn('R', 'mid', st));
      fired.push(pageSpawn('L', 'top', st));
    } else if (beat === 3) {
      var ln = PAGE.w >= 900 ? 'in' : 'top';
      fired.push(pageSpawn('L', ln, st));
      fired.push(pageSpawn('R', ln, st));
    } else if (beat === 4) {
      PAGE.sim.spawnFountain(PAGE.w, PAGE.h, PAGE.pal, 'L');
      PAGE.sim.spawnFountain(PAGE.w, PAGE.h, PAGE.pal, 'R');
      fired.push(pageSpawn(PAGE.altSide, 'top', st));
      PAGE.altSide = PAGE.altSide === 'L' ? 'R' : 'L';
      fired.push(pageSpawn(PAGE.altSide, 'mid', st));
    } else {
      if (mob) {
        fired.push(pageSpawn('L', 'mid', st));
        fired.push(pageSpawn('R', 'mid', st));
      } else {
        fired.push(pageSpawn('L', 'top', st));
        fired.push(pageSpawn('R', 'top', st));
        pageLater(180, function () {
          if (!PAGE.active || !PAGE.sim || pageBlocked()) return;
          var sub1 = [pageSpawn('L', 'mid', st), pageSpawn('R', 'mid', st)];
          PAGE.last = sub1;
          ensurePageRaf();
        });
        pageLater(360, function () {
          if (!PAGE.active || !PAGE.sim || pageBlocked()) return;
          var ln2 = PAGE.w >= 900 ? 'in' : 'top';
          var sub2 = [pageSpawn('L', ln2, st), pageSpawn('R', ln2, st)];
          PAGE.last = sub2;
          ensurePageRaf();
        });
      }
    }

    PAGE.n++;
    if (fired.length) PAGE.last = fired;
    ensurePageRaf();
    pageScheduleCycle();
  }

  var PAGE_OPEN_DELAYS = [500, 650, 750, 700];

  function pageRunOpenBeat(stepIdx) {
    if (!PAGE.active || !PAGE.sim || isCalm()) { stopPage(); return; }
    if (pageBlocked()) {
      pageLater(1200, function () { pageRunOpenBeat(stepIdx); });
      return;
    }
    var st = pageNextStyle();
    var fired = [];
    if (stepIdx === 0) {
      fired.push(pageSpawn('L', 'top', st));
      fired.push(pageSpawn('R', 'top', st));
    } else if (stepIdx === 1) {
      fired.push(pageSpawn('L', 'mid', st));
      fired.push(pageSpawn('R', 'mid', st));
    } else if (stepIdx === 2) {
      PAGE.sim.spawnFountain(PAGE.w, PAGE.h, PAGE.pal, 'L');
      PAGE.sim.spawnFountain(PAGE.w, PAGE.h, PAGE.pal, 'R');
    } else {
      var ln = PAGE.w >= 900 ? 'in' : 'top';
      fired.push(pageSpawn('L', ln, st));
      fired.push(pageSpawn('R', ln, st));
    }
    PAGE.n++;
    if (fired.length) PAGE.last = fired;
    ensurePageRaf();

    if (stepIdx + 1 < PAGE_OPEN_DELAYS.length) {
      pageLater(PAGE_OPEN_DELAYS[stepIdx + 1], function () { pageRunOpenBeat(stepIdx + 1); });
    } else {
      pageScheduleCycle();
    }
  }

  function startPage(themeKey) {
    stopPage();
    if (isCalm()) return false;
    var cfg = THEMES[themeKey] || { styles: PAGE_DEF_STYLES, pal: 'tet' };
    var pool = [];
    if (cfg.styles && cfg.styles.length) {
      for (var i = 0; i < cfg.styles.length; i++) {
        var s = cfg.styles[i];
        if (s !== 'confetti' && s !== 'firecracker') pool.push(s);
      }
    }
    if (pool.length < 2) pool = PAGE_DEF_STYLES.slice();
    var rich = ['peony', 'chrys', 'ring'];   /* kiểu dày hạt — nhìn rõ trên cả trang; xen kẽ với kiểu riêng của mẫu */
    var mixed = [];
    for (var ri = 0; ri < Math.max(pool.length, rich.length); ri++) {
      if (ri < rich.length && mixed.indexOf(rich[ri]) < 0) mixed.push(rich[ri]);
      if (ri < pool.length && mixed.indexOf(pool[ri]) < 0) mixed.push(pool[ri]);
    }
    pool = mixed;
    var pal = PALETTES[cfg.pal] || PALETTES.tet;

    var cv = D.createElement('canvas');
    cv.id = 'tet-page-cv';
    cv.setAttribute('aria-hidden', 'true');
    cv.setAttribute('data-tet-fx', 'page');
    cv.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;pointer-events:none;z-index:39';
    D.body.appendChild(cv);

    var ctx = cv.getContext && cv.getContext('2d');
    if (!ctx) { cv.remove(); return false; }

    PAGE.active = true;
    PAGE.key = themeKey || 'petals';
    PAGE.cv = cv;
    PAGE.ctx = ctx;
    PAGE.styles = pool;
    PAGE.pal = pal;
    PAGE.styleIdx = 0;
    PAGE.cycleIdx = 0;
    PAGE.altSide = 'L';
    PAGE.t0 = performance.now();
    PAGE.n = 0;
    PAGE.last = [];
    PAGE.sim = createSim({ page: true, day: isDay(), pixel: !!cfg.pixel });

    function sizePage() {
      if (!PAGE.active || !PAGE.cv) return;
      PAGE.w = W.innerWidth || 1024;
      PAGE.h = W.innerHeight || 768;
      PAGE.dpr = Math.max(0.75, Math.min(1.5, W.devicePixelRatio || 1, Math.sqrt(2200000 / Math.max(1, PAGE.w * PAGE.h))));
      PAGE.cv.width = Math.max(1, Math.round(PAGE.w * PAGE.dpr));
      PAGE.cv.height = Math.max(1, Math.round(PAGE.h * PAGE.dpr));
    }
    sizePage();

    PAGE.onResize = function () { sizePage(); };
    W.addEventListener('resize', PAGE.onResize);

    PAGE.onVis = function () {
      if (!PAGE.active) return;
      if (D.hidden) {
        if (PAGE.raf) { cancelAnimationFrame(PAGE.raf); PAGE.raf = 0; }
      } else {
        PAGE.t0 = performance.now();
        ensurePageRaf();
      }
    };
    D.addEventListener('visibilitychange', PAGE.onVis);

    if (typeof MutationObserver !== 'undefined') {
      PAGE.mo = new MutationObserver(function () {
        if (isCalm()) { stopPage(); return; }
        if (PAGE.sim) PAGE.sim.setDay(isDay());
      });
      PAGE.mo.observe(H, { attributes: true, attributeFilter: ['class', 'data-theme'] });
    }

    pageLater(PAGE_OPEN_DELAYS[0], function () { pageRunOpenBeat(0); });
    return true;
  }

  function pageInfo() {
    return {
      active: PAGE.active,
      w: PAGE.w,
      h: PAGE.h,
      dpr: PAGE.dpr,
      day: isDay(),
      n: PAGE.n,
      parts: PAGE.sim ? PAGE.sim.count() : 0,
      last: PAGE.last.slice()
    };
  }

  function stopAll() {
    stopAmbient();
    stopPage();
    stopShow();
  }

  function activeCount() {
    return (AMB.raf ? 1 : 0) + (PAGE.raf ? 1 : 0) + (SHOW.raf ? 1 : 0);
  }

  W.TetFx = {
    STYLES: STYLES,
    THEMES: THEMES,
    PALETTES: PALETTES,
    isCalm: isCalm,
    startAmbient: startAmbient,
    stopAmbient: stopAmbient,
    startPage: startPage,
    stopPage: stopPage,
    pageInfo: pageInfo,
    playShow: playShow,
    stopShow: stopShow,
    stopAll: stopAll,
    activeCount: activeCount
  };
})(window, document);
