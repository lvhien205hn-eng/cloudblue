/* ============================================================================
   CloudBlue iOS — Cầu nối Web ↔ App iOS (02/01 · #166 · play-ios.js)
   Chỉ tải khi User-Agent có "CBiOS/" và chỉ chạy khi có bridge WKWebView.
   Tương thích Safari 14+ (không regex lookbehind, không Object.hasOwn, không Array.at, không structuredClone).
   ============================================================================ */
(function () {
  "use strict";

  if (typeof TILE !== "undefined" && TILE) return;
  var wk = typeof window !== "undefined" ? window.webkit : null;
  var handler = wk && wk.messageHandlers && wk.messageHandlers.cb;
  if (!handler || typeof handler.postMessage !== "function") return;

  var UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  var BRIDGE_TIMEOUT = 15000;
  var lastViewSig = "";
  var lastMachSig = "";
  var lastHapAt = 0;
  var pendingOpen = null;
  var helloTries = 0;
  var loadedOnce = false;
  var lastLangUi = "";

  function getVer() {
    if (typeof VER !== "undefined" && VER) return String(VER);
    if (window.VER) return String(window.VER);
    return "";
  }
  function getLang() {
    if (typeof LANG !== "undefined" && LANG === "en") return "en";
    if (window.LANG === "en") return "en";
    return "vi";
  }
  function getStateP() {
    if (typeof P !== "undefined" && P) return P;
    return window.P || null;
  }
  function getWall() {
    if (typeof WALL !== "undefined" && WALL) return WALL;
    return window.WALL || null;
  }
  function getSb() {
    if (typeof sb !== "undefined" && sb) return sb;
    return window.sb || null;
  }
  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /* ---------- Gửi lệnh tới app gốc (Promise, bắt lỗi, hết hạn 15 giây) ---------- */
  function send(a, data) {
    var msg = Object.assign({ a: String(a || "") }, data && typeof data === "object" ? data : {});
    return new Promise(function (resolve) {
      var settled = false;
      var tm = setTimeout(function () {
        if (settled) return;
        settled = true;
        resolve(null);
      }, BRIDGE_TIMEOUT);
      function done(val) {
        if (settled) return;
        settled = true;
        clearTimeout(tm);
        resolve(val);
      }
      try {
        var ret = handler.postMessage(msg);
        Promise.resolve(ret).then(done, function () { done(null); });
      } catch (e) {
        done(null);
      }
    });
  }

  /* ---------- 1. Hello (lỗi thử lại 3 lần cách 1 giây) ---------- */
  var helloStarted = false;
  var helloWaitTimer = 0;
  var helloClassObs = null;

  function doHello() {
    return send("hello", { web: getVer() }).then(function (res) {
      if (res && typeof res === "object") {
        CBN.info = res;
        CBN.rot = !!res.rot;
        refreshAccountSlot();
        try {
          if (typeof window.fitApp === "function") window.fitApp();
        } catch (e) {}
        try {
          CBN.sync();
        } catch (e) {}
        return res;
      }
      if (helloTries < 3) {
        helloTries++;
        setTimeout(doHello, 1000);
      }
      return null;
    });
  }

  /* 02/01 · #168: lần gửi hello đầu tiên đợi khung tab xong (tối đa 2500 ms), trừ màn đăng nhập / mở thẳng máy */
  function helloNoWait() {
    var body = document.body;
    if (body && body.classList && typeof body.classList.contains === "function" && body.classList.contains("cba-ready")) {
      return true;
    }
    var w = getWall();
    if (w && w.shell === true) return true;
    var dv = body && body.dataset ? (body.dataset.view || "") : "";
    if (dv === "v-login") return true;
    try {
      var loc = window.location;
      if (loc && typeof loc.search === "string" && /[?&](id|pc|rd)=[^&]/.test(loc.search)) return true;
    } catch (e) {}
    return false;
  }

  function fireHello() {
    if (helloStarted) return;
    helloStarted = true;
    if (helloWaitTimer) {
      clearTimeout(helloWaitTimer);
      helloWaitTimer = 0;
    }
    if (helloClassObs) {
      try { helloClassObs.disconnect(); } catch (e) {}
      helloClassObs = null;
    }
    doHello();
  }

  function startHello() {
    if (helloNoWait()) {
      fireHello();
      return;
    }
    var prevShell = window._cbaShell;
    if (typeof prevShell === "function" && !prevShell._cbIosHelloWrapped) {
      var wrappedShell = function () {
        var ret;
        try { ret = prevShell.apply(this, arguments); }
        finally { fireHello(); }
        return ret;
      };
      wrappedShell._cbIosHelloWrapped = true;
      try { window._cbaShell = wrappedShell; } catch (e) {}
    } else if (typeof prevShell !== "function") {
      var stubShell = function () { fireHello(); };
      stubShell._cbIosHelloWrapped = true;
      try { window._cbaShell = stubShell; } catch (e) {}
    }
    if (typeof MutationObserver === "function" && document.body) {
      try {
        helloClassObs = new MutationObserver(function () {
          if (helloNoWait()) fireHello();
        });
        helloClassObs.observe(document.body, { attributes: true, attributeFilter: ["class", "data-view"] });
      } catch (e) {}
    }
    helloWaitTimer = setTimeout(fireHello, 2500);
  }

  /* ---------- 2. Trạng thái màn hình (view) ---------- */
  function currentViewPayload() {
    var body = document.body;
    if (!body || !body.dataset) return null;
    var raw = body.dataset.view || "";
    if (!raw) return null;
    var v = raw.indexOf("v-") === 0 ? raw.slice(2) : raw;
    var p = getStateP();
    var inPlay = raw === "v-play";
    var allowLand = typeof LAND !== "undefined" ? LAND !== false : true;
    var ccw = typeof LCCW !== "undefined" ? !!LCCW : false;
    var land = inPlay && p && allowLand ? !!(Number(p.vw) > Number(p.vh) * 1.1) : false;
    var dark = !!(document.documentElement && document.documentElement.getAttribute("data-theme") === "dark");
    var lang = getLang();
    return {
      v: v,
      id: inPlay && p && p.id ? String(p.id) : "",
      name: inPlay && p && p.name ? String(p.name) : "",
      kind: inPlay && p && p.kind ? String(p.kind) : "",
      land: land,
      ccw: ccw,
      dark: dark,
      lang: lang
    };
  }

  function syncView() {
    var payload = currentViewPayload();
    if (!payload) return;
    if (payload.v === "login") {
      lastMachSig = "";
      loadedOnce = false;
    }
    if (payload.v === "list" && pendingOpen) flushPendingOpen();
    var sig = JSON.stringify(payload);
    if (sig === lastViewSig) return;
    lastViewSig = sig;
    send("view", payload);
  }

  /* ---------- 3. Danh sách máy (machines) ---------- */
  function isLoggedInView() {
    var body = document.body;
    var raw = body && body.dataset ? (body.dataset.view || "") : "";
    if (!raw || raw === "v-login") return false;
    return raw === "v-list" || raw === "v-play" || raw === "v-multi";
  }

  function collectMachines() {
    var w = getWall();
    if (!w) return [];
    var out = [];
    var rows = Array.isArray(w.rows) ? w.rows : [];
    var vps = Array.isArray(w.vps) ? w.vps : [];
    var vms = Array.isArray(w.vm) ? w.vm : [];
    var i, p, x, v, pcObj, vid;

    var vmPcIds = {};
    for (i = 0; i < vms.length; i++) {
      v = vms[i];
      if (v && v.pc) vmPcIds[String(v.pc)] = true;
    }

    for (i = 0; i < rows.length; i++) {
      p = rows[i];
      if (!p || !p.id || p.status === "cancelled") continue;
      out.push({
        id: String(p.id),
        name: String(p.name || "Cloud Phone"),
        kind: "",
        until: p.expires_at ? String(p.expires_at) : (p.until ? String(p.until) : "")
      });
    }

    for (i = 0; i < vps.length; i++) {
      x = vps[i];
      pcObj = x && x.pc && typeof x.pc === "object" ? x.pc : null;
      vid = pcObj && pcObj.id ? String(pcObj.id) : (x && x.id ? String(x.id) : "");
      if (!vid || vmPcIds[vid]) continue;
      out.push({
        id: vid,
        name: String((x && x.label) || (pcObj && pcObj.name) || "VPS GPU"),
        kind: "pc",
        until: x && x.until ? String(x.until) : (x && x.expires_at ? String(x.expires_at) : "")
      });
    }

    for (i = 0; i < vms.length; i++) {
      v = vms[i];
      if (!v) continue;
      vid = v.pc && UUID_RE.test(String(v.pc)) ? String(v.pc) : (v.id != null ? String(v.id) : "");
      if (!vid) continue;
      out.push({
        id: vid,
        name: String(v.label || v.name || "VPS NVMe"),
        kind: "vm",
        until: v.until ? String(v.until) : (v.expires_at ? String(v.expires_at) : "")
      });
    }

    return out;
  }

  function syncMachines(force) {
    if (!isLoggedInView()) return;
    if (!loadedOnce && !force) {
      var w = getWall();
      if (!w || (!((w.rows && w.rows.length) || (w.vps && w.vps.length) || (w.vm && w.vm.length)))) return;
    }
    var payload = { list: collectMachines(), lang: getLang() };
    var sig = JSON.stringify(payload);
    if (!force && sig === lastMachSig) return;
    lastMachSig = sig;
    send("machines", payload);
  }

  function wrapLoadMine() {
    var orig = window.loadMine;
    if (typeof orig !== "function" || orig._cbIosWrapped) return;
    var wrapped = function () {
      var ret;
      try { ret = orig.apply(this, arguments); }
      catch (e) { return Promise.reject(e); }
      return Promise.resolve(ret).then(function (val) {
        if (val) {
          loadedOnce = true;
          syncMachines(false);
        }
        return val;
      });
    };
    wrapped._cbIosWrapped = true;
    try { window.loadMine = wrapped; } catch (e) {}
  }

  /* ---------- 4. Bộ nhớ tạm qua app gốc ---------- */
  function patchClipboard() {
    try {
      var nav = window.navigator;
      if (!nav) return;
      var orig = nav.clipboard;
      var origRead = orig && typeof orig.readText === "function" ? orig.readText.bind(orig) : null;
      var origWrite = orig && typeof orig.writeText === "function" ? orig.writeText.bind(orig) : null;

      var readText = function () {
        return send("clip.get", {}).then(function (r) {
          if (r && typeof r.s === "string") return r.s;
          return origRead ? origRead() : "";
        });
      };
      var writeText = function (text) {
        var s = text == null ? "" : String(text);
        return send("clip.set", { s: s }).then(function (r) {
          if (r) return undefined;
          return origWrite ? origWrite(s) : undefined;
        });
      };

      if (orig) {
        try {
          Object.defineProperty(orig, "readText", { configurable: true, writable: true, value: readText });
          Object.defineProperty(orig, "writeText", { configurable: true, writable: true, value: writeText });
          return;
        } catch (e) {}
      }
      var bridgeClip = { readText: readText, writeText: writeText };
      Object.defineProperty(nav, "clipboard", {
        configurable: true,
        get: function () { return bridgeClip; }
      });
    } catch (e) {}
  }

  /* ---------- 5. Rung nhẹ khi bấm nút giao diện (không rung trên màn máy) ---------- */
  function onDocClick(e) {
    var t = e && e.target;
    if (!t || typeof t.closest !== "function") return;
    if (t.id === "cv" || t.tagName === "CANVAS" || t.tagName === "VIDEO") return;
    var hit = t.closest('button, [role="button"], [role="switch"], .cba-tab, a.cba-mbtn, input[type="checkbox"]');
    if (!hit || hit.disabled) return;
    var now = Date.now();
    if (now - lastHapAt < 60) return;
    lastHapAt = now;
    send("hap", { k: "sel" });
  }

  /* ---------- 6. Mở thẳng máy từ lời nhắc hoặc phím tắt biểu tượng ---------- */
  function openMachine(id, kind) {
    var rawId = String(id || "").trim();
    if (!UUID_RE.test(rawId)) return false;
    var k = kind == null ? "" : String(kind);
    if (k !== "" && k !== "pc" && k !== "rd") return false;

    if (!isLoggedInView() || typeof window.openPhone !== "function") {
      pendingOpen = { id: rawId, kind: k };
      return true;
    }
    pendingOpen = null;
    var p = getStateP();
    var dv = document.body && document.body.dataset ? document.body.dataset.view : "";
    var curKind = p && p.kind ? String(p.kind) : "";
    if (dv === "v-play" && p && p.id && String(p.id).toLowerCase() === rawId.toLowerCase() && curKind === k && !p.stopped) {
      return true;
    }
    try {
      if (typeof window.wallStop === "function") window.wallStop();
    } catch (e) {}
    if (dv === "v-play" && p && p.id && String(p.id).toLowerCase() !== rawId.toLowerCase()) {
      try {
        if (typeof window.parkOrStop === "function") window.parkOrStop();
        else if (typeof window.stopPlay === "function") window.stopPlay();
      } catch (e) {}
    }
    window.openPhone(rawId, k);
    return true;
  }

  function flushPendingOpen() {
    if (!pendingOpen) return;
    if (!isLoggedInView() || typeof window.openPhone !== "function") return;
    var target = pendingOpen;
    pendingOpen = null;
    openMachine(target.id, target.kind);
  }

  /* ---------- 7. Thẻ cài đặt App CloudBlue trong mục Tài khoản ---------- */
  function refreshAccountSlot() {
    var box = document.getElementById("cba-p-account");
    if (box) renderAppCard(box);
  }

  function renderAppCard(box) {
    var slot = (box && typeof box.querySelector === "function" ? box.querySelector("#cba-app-slot") : null)
      || document.getElementById("cba-app-slot");
    if (!slot) return;

    var info = CBN.info && typeof CBN.info === "object" ? CBN.info : {};
    var en = getLang() === "en";
    var tx = function (vi, enTxt) { return en ? enTxt : vi; };
    var bio = typeof info.bio === "string" ? info.bio : "";
    var lockOn = !!info.lock;
    var notif = typeof info.notif === "string" ? info.notif : "off";
    var notifOn = notif === "on";
    var notifDenied = notif === "denied";

    var bioLbl = bio === "face"
      ? tx("Khoá app bằng Face ID", "Lock app with Face ID")
      : bio === "touch"
        ? tx("Khoá app bằng Touch ID", "Lock app with Touch ID")
        : bio === "optic"
          ? tx("Khoá app bằng Optic ID", "Lock app with Optic ID")
          : "";

    var verParts = [];
    if (info.app) verParts.push("App " + String(info.app) + (info.build ? " (" + String(info.build) + ")" : ""));
    if (info.ios) verParts.push("iOS " + String(info.ios));
    var verLine = verParts.join(" · ");

    var html = '<div class="cba-sec">📱 ' + escHtml(tx("App CloudBlue", "CloudBlue App")) + "</div>"
      + '<div class="cba-card" id="cba-ios-card">';

    if (bioLbl) {
      html += '<label class="cba-row" for="cba-ios-lock" style="min-height:44px;cursor:pointer;flex-wrap:nowrap;padding:2px 0">'
        + "<span><b>" + escHtml(bioLbl) + "</b></span>"
        + '<input type="checkbox" class="tg" id="cba-ios-lock" role="switch" aria-checked="' + (lockOn ? "true" : "false") + '"' + (lockOn ? " checked" : "") + ">"
        + "</label>"
        + '<div class="cba-err" id="cba-ios-lock-err" style="min-height:0;margin:4px 0 8px" hidden></div>'
        + '<div style="height:1px;background:var(--line);margin:8px 0"></div>';
    }

    html += '<label class="cba-row" for="cba-ios-notif" style="min-height:44px;cursor:pointer;flex-wrap:nowrap;padding:2px 0">'
      + '<span><b>' + escHtml(tx("Nhắc trước khi máy hết hạn", "Remind before machines expire")) + "</b>"
      + '<div class="cba-muted">' + escHtml(tx("Báo trước 24 giờ và 3 giờ.", "Alerts 24 hours and 3 hours before.")) + "</div></span>"
      + '<input type="checkbox" class="tg" id="cba-ios-notif" role="switch" aria-checked="' + (notifOn ? "true" : "false") + '"' + (notifOn ? " checked" : "") + ">"
      + "</label>"
      + '<div class="cba-muted" id="cba-ios-notif-note" style="margin-top:6px;color:var(--warn)"' + (notifDenied ? "" : " hidden") + ">"
      + escHtml(tx("Bật lại trong Cài đặt của iPhone → CloudBlue → Thông báo.", "Re-enable in iPhone Settings → CloudBlue → Notifications."))
      + "</div>";

    if (verLine) {
      html += '<div class="cba-muted" style="margin-top:10px;font-size:12px">' + escHtml(verLine) + "</div>";
    }
    html += "</div>";

    slot.innerHTML = html;

    var lockEl = slot.querySelector("#cba-ios-lock");
    var lockErr = slot.querySelector("#cba-ios-lock-err");
    if (lockEl) {
      lockEl.addEventListener("change", function () {
        var want = !!lockEl.checked;
        lockEl.disabled = true;
        if (lockErr) { lockErr.hidden = true; lockErr.textContent = ""; }
        send("lock", { on: want }).then(function (r) {
          lockEl.disabled = false;
          if (r && typeof r.lock === "boolean") {
            if (!CBN.info) CBN.info = {};
            CBN.info.lock = r.lock;
            lockEl.checked = r.lock;
            lockEl.setAttribute("aria-checked", r.lock ? "true" : "false");
            if (r.err && lockErr) { lockErr.textContent = String(r.err); lockErr.hidden = false; }
          } else {
            lockEl.checked = !want;
            lockEl.setAttribute("aria-checked", !want ? "true" : "false");
          }
        });
      });
    }

    var notifEl = slot.querySelector("#cba-ios-notif");
    var notifNote = slot.querySelector("#cba-ios-notif-note");
    if (notifEl) {
      notifEl.addEventListener("change", function () {
        var want = !!notifEl.checked;
        notifEl.disabled = true;
        send("notif", { on: want }).then(function (r) {
          notifEl.disabled = false;
          if (r && typeof r.notif === "string") {
            if (!CBN.info) CBN.info = {};
            CBN.info.notif = r.notif;
            var onNow = r.notif === "on";
            notifEl.checked = onNow;
            notifEl.setAttribute("aria-checked", onNow ? "true" : "false");
            if (notifNote) notifNote.hidden = r.notif !== "denied";
            if (onNow) syncMachines(true);
          } else {
            notifEl.checked = !want;
            notifEl.setAttribute("aria-checked", !want ? "true" : "false");
          }
        });
      });
    }
  }

  /* ---------- 8. Quên mật khẩu ngay trong app (#v-login, 02/01 · #166) ---------- */
  var fgMounted = false;
  var fgStep = 1;
  var fgEmail = "";
  var fgVerified = false;
  var fgCd = 0;
  var fgTimer = 0;
  var fgBusy = false;
  var fgFootEl = null;
  var fgFormEl = null;
  var fgS1El = null;
  var fgS2El = null;
  var fgEmailIn = null;
  var fgCodeIn = null;
  var fgPwIn = null;
  var fgSendBtn = null;
  var fgResendBtn = null;
  var fgApplyBtn = null;
  var fgErr1 = null;
  var fgErr2 = null;

  function fgT(vi, en) {
    return getLang() === "en" ? en : vi;
  }

  function fgErrMsg(err) {
    var m = String((err && err.message) || err || "");
    try {
      if (typeof sysDown === "function") {
        var sd = sysDown(m);
        if (sd) return sd;
      }
    } catch (e) {}
    return m || fgT("Có lỗi xảy ra, vui lòng thử lại.", "Something went wrong, please try again.");
  }

  function fgSendErr(error) {
    var m = String((error && error.message) || "");
    var code = String((error && error.code) || "");
    var s = /(\d+)\s*sec/i.exec(m);
    if (/email rate limit|rate.?limit.*email|over_email_send_rate_limit/i.test(m + " " + code)) {
      return fgT(
        "Hệ thống gửi email đang hết lượt trong giờ này — thử lại sau ít phút. Gấp thì nhắn admin để được cấp mật khẩu tạm.",
        "The email service hit its hourly limit — try again in a few minutes, or message support for a temporary password."
      );
    }
    if (s || /seconds|security purposes|rate/i.test(m)) {
      var n = s ? Number(s[1]) : 60;
      fgStartCool(n);
      return fgT(
        "Vừa gửi xong — chờ " + n + " giây rồi gửi lại.",
        "Just sent — wait " + n + " seconds before resending."
      );
    }
    return fgErrMsg(error);
  }

  function fgPaintCool() {
    if (fgSendBtn) {
      fgSendBtn.textContent = fgCd > 0
        ? fgT("Gửi lại sau " + fgCd + " giây", "Resend in " + fgCd + "s")
        : fgT("Gửi mã", "Send code");
      fgSendBtn.disabled = fgBusy || fgCd > 0;
    }
    if (fgEmailIn) {
      fgEmailIn.addEventListener("input", function () {
        fgVerified = false;
      });
    }

    if (fgResendBtn) {
      fgResendBtn.textContent = fgCd > 0
        ? fgT("Gửi lại mã (" + fgCd + "s)", "Resend code (" + fgCd + "s)")
        : fgT("Gửi lại mã", "Resend code");
      fgResendBtn.disabled = fgBusy || fgCd > 0;
    }
  }

  function fgStartCool(sec) {
    fgCd = Math.max(0, Math.round(Number(sec) || 0));
    if (fgTimer) { clearInterval(fgTimer); fgTimer = 0; }
    fgPaintCool();
    if (fgCd > 0) {
      fgTimer = setInterval(function () {
        fgCd = Math.max(0, fgCd - 1);
        fgPaintCool();
        if (fgCd <= 0 && fgTimer) { clearInterval(fgTimer); fgTimer = 0; }
      }, 1000);
    }
  }

  function fgNotifyAdmin(client, email) {
    function fallback() {
      try {
        if (client && typeof client.rpc === "function") {
          Promise.resolve(client.rpc("pw_forgot_note", { p_email: email })).then(function () {}, function () {});
        }
      } catch (e) {}
    }
    try {
      if (typeof fetch !== "function") { fallback(); return; }
      fetch("/api/pw-forgot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email })
      }).then(function (r) {
        if (!r || !r.ok) fallback();
      }, function () {
        fallback();
      });
    } catch (e) {
      fallback();
    }
  }

  function fgShowStep(step) {
    fgStep = step === 2 ? 2 : 1;
    if (fgS1El) fgS1El.hidden = fgStep !== 1;
    if (fgS2El) fgS2El.hidden = fgStep !== 2;
    fgPaintCool();
  }

  function fgShowFoot(show) {
    if (!fgFootEl) return;
    fgFootEl.hidden = !show;
    try {
      fgFootEl.style.setProperty("display", show ? "block" : "none", "important");
    } catch (e) {}
  }

  function fgOpen() {
    var lf = document.getElementById("lf");
    if (!lf || !fgFormEl) return;
    fgVerified = false;
    var le = document.getElementById("le");
    if (le && fgEmailIn && le.value && le.value.trim()) {
      fgEmailIn.value = le.value.trim();
    }
    if (fgErr1) fgErr1.textContent = "";
    if (fgErr2) fgErr2.textContent = "";
    lf.hidden = true;
    fgShowFoot(false);
    fgFormEl.hidden = false;
    fgShowStep(1);
    setTimeout(function () {
      try { if (fgEmailIn) fgEmailIn.focus(); } catch (e) {}
    }, 30);
  }

  function fgClose(clearEmail) {
    var lf = document.getElementById("lf");
    fgVerified = false;
    if (fgCodeIn) fgCodeIn.value = "";
    if (fgPwIn) fgPwIn.value = "";
    if (clearEmail && fgEmailIn) fgEmailIn.value = "";
    if (clearEmail) fgEmail = "";
    if (fgErr1) fgErr1.textContent = "";
    if (fgErr2) fgErr2.textContent = "";
    if (fgFormEl) fgFormEl.hidden = true;
    if (lf) lf.hidden = false;
    fgShowFoot(true);
    fgShowStep(1);
  }

  function fgPaintText() {
    if (!fgMounted) return;
    var openBtn = document.getElementById("ios-fg-open");
    var footNote = document.getElementById("ios-fg-note");
    if (openBtn) openBtn.textContent = fgT("Quên mật khẩu?", "Forgot password?");
    if (footNote) footNote.textContent = fgT("App dành cho khách đã có tài khoản CloudBlue.", "This app is for existing CloudBlue customers.");

    var el;
    el = document.getElementById("ios-fg-t1");
    if (el) el.textContent = fgT("Quên mật khẩu", "Forgot password");
    el = document.getElementById("ios-fg-d1");
    if (el) el.textContent = fgT("Nhập email tài khoản để nhận mã đặt lại mật khẩu.", "Enter your account email to receive a reset code.");
    el = document.getElementById("ios-fg-le");
    if (el) el.textContent = "Email";

    el = document.getElementById("ios-fg-t2");
    if (el) el.textContent = fgT("Nhập mã & mật khẩu mới", "Enter code & new password");
    el = document.getElementById("ios-fg-d2");
    if (el) el.textContent = fgT("Kiểm tra hộp thư để lấy mã xác nhận, sau đó đặt mật khẩu mới (ít nhất 8 ký tự).", "Check your inbox for the code, then choose a new password (at least 8 characters).");
    el = document.getElementById("ios-fg-lc");
    if (el) el.textContent = fgT("Mã trong email", "Code from email");
    el = document.getElementById("ios-fg-lp");
    if (el) el.textContent = fgT("Mật khẩu mới", "New password");
    if (fgApplyBtn) fgApplyBtn.textContent = fgT("Đổi mật khẩu và vào", "Change password & sign in");

    var backTxt = fgT("‹ Quay lại đăng nhập", "‹ Back to sign in");
    el = document.getElementById("ios-fg-back1");
    if (el) el.textContent = backTxt;
    el = document.getElementById("ios-fg-back2");
    if (el) el.textContent = backTxt;

    fgPaintCool();
  }

  function fgDoSend(email, errBox, goStep2) {
    if (fgBusy || fgCd > 0) return;
    var client = getSb();
    if (!client || !client.auth || typeof client.auth.resetPasswordForEmail !== "function") {
      if (errBox) errBox.textContent = fgT(
        "Không tải được thư viện đăng nhập — kiểm tra mạng rồi tải lại trang.",
        "Sign-in library failed to load — check your connection and reload."
      );
      return;
    }
    fgBusy = true;
    fgVerified = false;
    if (errBox) errBox.textContent = "";
    fgPaintCool();

    fgNotifyAdmin(client, email);

    Promise.resolve(client.auth.resetPasswordForEmail(email, { redirectTo: "https://cloudblue.vn" }))
      .then(function (res) {
        fgBusy = false;
        var err = res && res.error ? res.error : null;
        if (err) {
          if (errBox) errBox.textContent = fgSendErr(err);
          fgPaintCool();
          return;
        }
        fgEmail = email;
        fgVerified = false;
        fgStartCool(60);
        if (goStep2) {
          if (fgErr2) fgErr2.textContent = "";
          fgShowStep(2);
          setTimeout(function () {
            try { if (fgCodeIn) fgCodeIn.focus(); } catch (e) {}
          }, 30);
        }
      }, function (e) {
        fgBusy = false;
        if (errBox) errBox.textContent = fgErrMsg(e);
        fgPaintCool();
      });
  }

  function fgUpdateErr(err) {
    var m = String((err && err.message) || err || "");
    var code = String((err && err.code) || "");
    var s = m + " " + code;
    if (/should be different|same_password/i.test(s)) {
      return fgT(
        "Mật khẩu mới phải khác mật khẩu cũ.",
        "New password must be different from the old one."
      );
    }
    if (/weak|should be at least|at least/i.test(s)) {
      return fgT(
        "Mật khẩu này yếu — chọn mật khẩu khác dài hơn.",
        "That password is too weak — choose a longer one."
      );
    }
    return fgErrMsg(err);
  }

  function fgDoVerifyAndUpdate() {
    if (fgBusy) return;
    var token = fgCodeIn ? String(fgCodeIn.value || "").trim() : "";
    var pw = fgPwIn ? String(fgPwIn.value || "") : "";
    if (!fgVerified && !token) {
      if (fgErr2) fgErr2.textContent = fgT("Nhập mã xác nhận trong email.", "Enter the code from your email.");
      return;
    }
    if (pw.length < 8) {
      if (fgErr2) fgErr2.textContent = fgT("Mật khẩu mới cần ít nhất 8 ký tự.", "New password must be at least 8 characters.");
      return;
    }
    var client = getSb();
    if (!client || !client.auth) {
      if (fgErr2) fgErr2.textContent = fgT(
        "Không tải được thư viện đăng nhập — kiểm tra mạng rồi tải lại trang.",
        "Sign-in library failed to load — check your connection and reload."
      );
      return;
    }
    fgBusy = true;
    if (fgApplyBtn) fgApplyBtn.disabled = true;
    if (fgErr2) fgErr2.textContent = "";

    var emailAtStart = fgEmail;
    var verifyStep = fgVerified
      ? Promise.resolve()
      : Promise.resolve(client.auth.verifyOtp({ email: emailAtStart, token: token, type: "recovery" }))
          .then(function (r1) {
            var e1 = r1 && r1.error ? r1.error : null;
            if (e1) {
              var m1 = String(e1.message || "");
              if (/expired|invalid|token|otp/i.test(m1)) {
                throw new Error(fgT("Mã không đúng hoặc đã hết hạn — thử gửi lại mã.", "Invalid or expired code — try resending."));
              }
              throw e1;
            }
            if (fgEmail === emailAtStart) fgVerified = true;
          });

    verifyStep
      .then(function () {
        return Promise.resolve(client.auth.updateUser({ password: pw })).then(function (r2) {
          var e2 = r2 && r2.error ? r2.error : null;
          if (e2) throw new Error(fgUpdateErr(e2));
          return r2;
        }, function (e2) {
          throw new Error(fgUpdateErr(e2));
        });
      })
      .then(function () {
        try {
          if (typeof client.rpc === "function") {
            Promise.resolve(client.rpc("pw_changed")).then(function () {}, function () {});
          }
        } catch (e) {}
        fgBusy = false;
        if (fgApplyBtn) fgApplyBtn.disabled = false;
        fgClose(true);
        try {
          if (typeof window.boot === "function") window.boot();
          else if (typeof boot === "function") boot();
        } catch (e) {}
      })
      .then(null, function (err) {
        fgBusy = false;
        if (fgApplyBtn) fgApplyBtn.disabled = false;
        if (fgErr2) fgErr2.textContent = fgErrMsg(err);
      });
  }

  function initForgot() {
    if (fgMounted) return;
    var vLogin = document.getElementById("v-login");
    var lf = document.getElementById("lf");
    if (!vLogin || !lf || !lf.parentNode) return;
    var foot = document.getElementById("lg-foot") || vLogin.querySelector(".foot");
    if (!foot) return;

    fgMounted = true;
    fgFootEl = foot;
    foot.setAttribute("data-noi18n", "");
    foot.innerHTML =
      '<button type="button" id="ios-fg-open" style="background:none;border:0;color:var(--sky);font:inherit;font-size:14px;font-weight:600;min-height:44px;padding:8px 14px;display:inline-flex;align-items:center;justify-content:center;cursor:pointer"></button>'
      + '<span id="ios-fg-note" style="display:block;margin-top:4px;color:var(--muted)"></span>';
    fgShowFoot(true);

    var form = document.createElement("form");
    form.className = "card form";
    form.id = "ios-fg";
    form.hidden = true;
    form.noValidate = true;
    form.setAttribute("data-noi18n", "");
    form.innerHTML =
      '<div id="ios-fg-s1">'
      + '  <div id="ios-fg-t1" style="font-size:18px;font-weight:800;color:var(--fg);margin:0 0 4px"></div>'
      + '  <div id="ios-fg-d1" style="font-size:13px;color:var(--muted);margin:0 0 10px"></div>'
      + '  <label for="ios-fg-email" id="ios-fg-le"></label>'
      + '  <input id="ios-fg-email" type="email" inputmode="email" autocomplete="email" required style="font-size:16px">'
      + '  <button class="btn wide" id="ios-fg-send" type="submit"></button>'
      + '  <div class="err" id="ios-fg-err1" role="alert"></div>'
      + '  <button class="btn ghost wide" id="ios-fg-back1" type="button" style="margin-top:10px"></button>'
      + '</div>'
      + '<div id="ios-fg-s2" hidden>'
      + '  <div id="ios-fg-t2" style="font-size:18px;font-weight:800;color:var(--fg);margin:0 0 4px"></div>'
      + '  <div id="ios-fg-d2" style="font-size:13px;color:var(--muted);margin:0 0 10px"></div>'
      + '  <label for="ios-fg-code" id="ios-fg-lc"></label>'
      + '  <input id="ios-fg-code" type="text" inputmode="numeric" autocomplete="one-time-code" required style="font-size:16px">'
      + '  <label for="ios-fg-pw" id="ios-fg-lp"></label>'
      + '  <input id="ios-fg-pw" type="password" autocomplete="new-password" minlength="8" required style="font-size:16px">'
      + '  <button class="btn wide" id="ios-fg-apply" type="submit"></button>'
      + '  <button class="btn ghost wide" id="ios-fg-resend" type="button" style="margin-top:10px"></button>'
      + '  <div class="err" id="ios-fg-err2" role="alert"></div>'
      + '  <button class="btn ghost wide" id="ios-fg-back2" type="button" style="margin-top:10px"></button>'
      + '</div>';

    lf.parentNode.insertBefore(form, lf.nextSibling);
    fgFormEl = form;
    fgS1El = form.querySelector("#ios-fg-s1");
    fgS2El = form.querySelector("#ios-fg-s2");
    fgEmailIn = form.querySelector("#ios-fg-email");
    fgCodeIn = form.querySelector("#ios-fg-code");
    fgPwIn = form.querySelector("#ios-fg-pw");
    fgSendBtn = form.querySelector("#ios-fg-send");
    fgResendBtn = form.querySelector("#ios-fg-resend");
    fgApplyBtn = form.querySelector("#ios-fg-apply");
    fgErr1 = form.querySelector("#ios-fg-err1");
    fgErr2 = form.querySelector("#ios-fg-err2");

    var openBtn = foot.querySelector("#ios-fg-open");
    if (openBtn) openBtn.addEventListener("click", fgOpen);

    var back1 = form.querySelector("#ios-fg-back1");
    var back2 = form.querySelector("#ios-fg-back2");
    if (back1) back1.addEventListener("click", function () { fgClose(false); });
    if (back2) back2.addEventListener("click", function () { fgClose(false); });

    if (fgEmailIn) {
      fgEmailIn.addEventListener("input", function () {
        fgVerified = false;
      });
    }

    if (fgResendBtn) {
      fgResendBtn.addEventListener("click", function () {
        if (!fgEmail) return;
        fgDoSend(fgEmail, fgErr2, false);
      });
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (fgStep === 1) {
        var email = fgEmailIn ? String(fgEmailIn.value || "").trim() : "";
        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
          if (fgErr1) fgErr1.textContent = fgT("Nhập đúng địa chỉ email.", "Enter a valid email address.");
          return;
        }
        fgDoSend(email, fgErr1, true);
      } else {
        fgDoVerifyAndUpdate();
      }
    });

    fgPaintText();
  }

  function syncLangUi() {
    var cur = getLang();
    if (cur === lastLangUi) return;
    lastLangUi = cur;
    fgPaintText();
    refreshAccountSlot();
  }

  /* ---------- Gắn API công khai & khởi chạy ---------- */
  var CBN = {
    v: 1,
    info: null,
    rot: false,
    send: send,
    sync: syncView,
    open: openMachine,
    account: renderAppCard
  };
  window.CBN = CBN;

  patchClipboard();
  wrapLoadMine();
  initForgot();

  if (document && typeof document.addEventListener === "function") {
    document.addEventListener("click", onDocClick, { capture: true, passive: true });
  }
  if (typeof MutationObserver === "function") {
    if (document.body) {
      new MutationObserver(function () {
        syncView();
        syncMachines(false);
      }).observe(document.body, { attributes: true, attributeFilter: ["data-view"] });
    }
    if (document.documentElement) {
      new MutationObserver(function () {
        syncView();
        syncLangUi();
      }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });
    }
  }

  setInterval(function () {
    if (document.hidden) return;
    if (!helloStarted && helloNoWait()) fireHello();
    wrapLoadMine();
    syncView();
    syncMachines(false);
    syncLangUi();
  }, 1000);

  lastLangUi = getLang();
  startHello();
  syncView();
  syncMachines(false);
  refreshAccountSlot();
})();
