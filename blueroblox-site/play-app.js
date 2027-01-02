/* ============================================================================
   CloudBlue — Web iPhone / iOS App Shell (play-app.js · #113 · web-3.90)
   Bọc app iOS (WKWebView):
     - Load URL: https://cloudblue.vn/play.html
     - Custom User-Agent suffix:
         * "CBiOS/1.0"           → App Store mode (ẩn thuê máy / nạp tiền / mã giảm giá / Blue / giới thiệu / crypto)
         * "CBiOS/1.0 CBiOSPay"  → Cho phép đầy đủ thanh toán & thuê máy
     - Bật allowsInlineMediaPlayback = true, mediaTypesRequiringUserActionForPlayback = []
     - JS API công khai: window.CBApp = { open(tab), renew(id, kind), upgrade(id), topup(amount), manage(id, kind) }
   Tương thích Safari 14+ (không regex lookbehind, không Object.hasOwn, không Array.at, không structuredClone).
   ============================================================================ */
(function () {
  "use strict";

  if (typeof TILE !== "undefined" && TILE) return;
  if (typeof MULTI !== "undefined" && MULTI) return;
  if (typeof TEST !== "undefined" && TEST && (typeof sb === "undefined" || !sb)) return;
  if (typeof sb === "undefined" || !sb) return;

  const SHOP = !/\bCBiOS\b/.test(navigator.userAgent) || /\bCBiOSPay\b/.test(navigator.userAgent);
  if (!SHOP) document.documentElement.classList.add("cba-store");
  if (document.body) document.body.classList.add("cba-ready");

  const CFG_CACHE_KEY = "cba_cfg_v1";
  const CFG_TTL = 10 * 60 * 1000;
  const TAB_TTL = 60 * 1000;
  const QR_LIB_URL = "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/qrcode.min.js";

  /* ---------- Hằng số & mặc định (đồng bộ blueroblox-site/index.html) ---------- */
  // idx:5627 BANKS
  const BANKS = [
    ["970422", "MB Bank"], ["970436", "Vietcombank"], ["970407", "Techcombank"],
    ["970416", "ACB"], ["970432", "VPBank"], ["970418", "BIDV"],
    ["970415", "VietinBank"], ["970423", "TPBank"], ["970403", "Sacombank"],
    ["970405", "Agribank"], ["970441", "VIB"], ["970443", "SHB"],
    ["970448", "OCB"], ["970426", "MSB"]
  ];
  // idx:5628 DEF_SITE
  const DEF_SITE = {
    bankBin: "970422", bankAcc: "", bankName: "", minTop: 10000, rate: 25000, prefix: "BR",
    linkDc: "", linkTg: "", linkZl: "", joinZl: "", joinDc: "", zalo: "", email: "", discord: "",
    n1: "", n2: "", n3: "", n1_en: "", n2_en: "", n3_en: "",
    notice_on: false, notice_title: "", notice_body: "", notice_title_en: "", notice_body_en: "",
    ref_on: true, ref_pct: 5, switch_limit: 3, cp_expire_grace_min: 0, play_share: false
  };
  // idx:10806-10811 CP_HARD, CP_AND_LIM, CP_DEF
  const CP_HARD = { ram: 16, cpu: 16, fps: 60 };
  const CP_AND_LIM = { "9": { ram: 8, cpu: 8 }, "12": { ram: 16, cpu: 16 }, "15": { ram: 16, cpu: 16 }, "7": { ram: 16, cpu: 16 } };
  const CP_RAM = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16];
  const CP_CPU = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16];
  const CP_DAYS = [7, 15, 30, 60];
  const CP_FPS_LIST = [15, 20, 30, 45, 60, 90, 120];
  const CP_QTY = [1, 2, 5, 10];
  const CP_RES = [["540x960", "Nhẹ máy", "Light"], ["720x1280", "HD", "HD"], ["720x1600", "HD+ dài", "HD+ tall"], ["1080x1920", "Full HD", "Full HD"]];
  const CP_DEF = { price_ram_gb_day: 2500, price_cpu_day: 2000, min_ram: 1, max_ram: 16, min_cpu: 1, max_cpu: 16, min_days: 1, max_days: 90, min_fps: 10, max_fps: 120, android_versions: "12,9,15" };
  // idx:17464 CPT_DEF
  const CPT_DEF = [
    { id: "lite", on: true, icon: "💬", name: "Blue Lite", vi: "Treo app · nuôi acc", en: "Apps · account farming", ram: 2, cpu: 2, fps: 30, res: "", badge: "" },
    { id: "game", on: true, icon: "🎮", name: "Blue Game", vi: "Game nhẹ · treo cả ngày", en: "Light games · all-day idle", ram: 4, cpu: 2, fps: 30, res: "", badge: "" },
    { id: "roblox", on: true, icon: "🕹️", name: "Blue Plus", vi: "Treo game 1 tab mượt", en: "Smooth gaming · 1 tab", ram: 4, cpu: 4, fps: 30, res: "", badge: "🔥 Bán chạy" },
    { id: "pro", on: true, icon: "🚀", name: "Blue Pro", vi: "Treo 2–4 tab game", en: "2–4 game tabs", ram: 8, cpu: 8, fps: 30, res: "", badge: "⭐ Đề xuất" },
    { id: "max", on: true, icon: "🔥", name: "Blue Max", vi: "Game nặng 3D · 60 FPS", en: "Heavy 3D games · 60 FPS", ram: 12, cpu: 8, fps: 60, res: "", badge: "" }
  ];

  const ERR_MAP = {
    INSUFFICIENT_BALANCE: ["Số dư không đủ.", "Not enough balance."],
    OUT_OF_STOCK: ["Kho không còn đủ số lượng.", "Out of stock."],
    OUT_OF_CAPACITY: ["Máy chủ đã hết chỗ cho cấu hình này.", "Server is out of capacity for this config."],
    SERVER_OFFLINE: ["Máy chủ bản Android này đang bảo trì.", "Server for this Android version is under maintenance."],
    MAINTENANCE: ["Hệ thống đang bảo trì, vui lòng thử lại sau.", "System under maintenance, please try again later."],
    MAINT: ["Hệ thống đang bảo trì, vui lòng thử lại sau.", "System under maintenance, please try again later."],
    MAX_PER_USER: ["Bạn đã đạt số máy tối đa cho phép.", "You reached the maximum allowed machines."],
    PHONE_LOCKED: ["Máy đang bị khoá.", "This phone is locked."],
    PHONE_NOT_ACTIVE: ["Máy phải đang chạy mới thao tác được.", "Machine must be active."],
    PHONE_GONE: ["Máy đã bị xoá do quá hạn.", "Phone was deleted after expiry."],
    FREE_NO_RENEW: ["Máy miễn phí không gia hạn được.", "Free phones cannot be renewed."],
    FREE_NO_UPGRADE: ["Máy miễn phí không nâng cấp được.", "Free phones cannot be upgraded."],
    PROMO_INVALID: ["Mã không đúng hoặc đã bị tắt.", "Invalid or disabled code."],
    PROMO_EXPIRED: ["Mã đã hết hạn.", "Code has expired."],
    PROMO_USED_UP: ["Mã đã hết lượt dùng.", "Code has no uses left."],
    PROMO_USER_LIMIT: ["Bạn đã dùng hết lượt mã này.", "You reached the usage limit for this code."],
    PROMO_SCOPE: ["Mã không áp dụng cho đơn này.", "Code does not apply to this order type."],
    PROMO_MIN_ORDER: ["Đơn chưa đạt giá trị tối thiểu cho mã này.", "Order is below minimum for this code."],
    PROMO_TOO_MANY: ["Nhập sai quá nhiều lần — thử lại sau 10 phút.", "Too many attempts — try again in 10 minutes."],
    TEST_OFF: ["Gói test đang tắt.", "Test plan is disabled."],
    TEST_USED: ["Bạn đã dùng hết lượt mua gói test.", "You already used your test plan quota."],
    BAD_CODE: ["Mã không đúng, đã dùng hoặc đã hết hạn.", "Invalid, used, or expired code."],
    OWN_CODE: ["Đây là mã của chính bạn.", "This is your own code."],
    ALREADY_SHARED: ["Máy này đã được chia sẻ cho bạn rồi.", "Already shared with you."],
    DISK_SHOP_OFF: ["Hiện chưa bán thêm bộ nhớ.", "Extra storage is not on sale."],
    LOCKED: ["Tài khoản đã bị khoá.", "Account is locked."],
    MIN_AMOUNT: ["Số tiền thấp hơn mức nạp tối thiểu.", "Amount is below minimum top-up."],
    TOO_MANY: ["Bạn có quá nhiều lệnh đang chờ. Thử lại sau ít phút.", "Too many pending requests. Try again shortly."],
    REAL_NO_PRICE: ["Mẫu máy này chưa mở bán.", "This model is not for sale yet."],
    REAL_TEST_NO_RENEW: ["Máy thật thuê thử không gia hạn được — hết giờ máy tự trả, hãy thuê máy thường.", "Trial real phones cannot be renewed — the phone returns automatically when time is up; rent a regular phone instead."],
    REAL_TEST_OFF: ["Bán thử máy thật hiện đang tắt.", "Real phone trial is currently turned off."],
    REAL_TEST_TOPUP: ["Tài khoản chưa nạp đủ mức tối thiểu để thuê thử máy thật.", "Your account hasn't reached the minimum top-up required for a real phone trial."],
    REAL_TEST_USED: ["Bạn đã dùng hết lượt thuê thử máy thật — thuê giá thường để dùng tiếp.", "You have already used your real phone trial — rent at the regular price to continue."],
    REAL_TEST_MODEL: ["Mẫu máy này không áp dụng cho gói thuê thử.", "This model is not available for the trial."],
    REAL_TEST_BAD: ["Cấu hình bán thử máy thật chưa hợp lệ — vui lòng báo admin.", "Real phone trial configuration is invalid — please contact support."]
  };

  /* ---------- Trạng thái toàn cục ---------- */
  const S = {
    inited: false,
    tab: "mine",
    uid: "",
    email: "",
    profile: null,
    profileAt: 0,
    site: Object.assign({}, DEF_SITE),
    pricing: Object.assign({}, CP_DEF),
    cfgAt: 0,
    blue: null,
    blueAt: 0,
    promoPub: null,
    promoPubAt: 0,
    cpStatus: null,
    cpStatusAt: 0,
    realCat: null,
    realCatAt: 0,
    pcInfo: null,
    pcInfoAt: 0,
    pcProd: null,
    vmInfo: null,
    vmInfoAt: 0,
    topups: null,
    topupsAt: 0,
    orders: null,
    ordersAt: 0,
    ref: null,
    refAt: 0,
    sessions: null,
    rendered: {},
    tabAt: {},
    rentSeg: "cp",
    rentCp: { ram: 4, cpu: 4, days: 30, res: "720x1280", fps: 30, qty: 1, android: "12", promo: "", promoRes: null, promoKey: "", useBlue: false, autoRenew: false },
    rentReal: { model: "", days: 7, qty: 1, promo: "", promoRes: null, promoKey: "", useBlue: false },
    rentPc: { days: 0, os: "", promo: "", promoRes: null, promoKey: "", autoRenew: false },
    rentVm: { plan: "", image: "", days: 0, promo: "", autoRenew: false },
    topupAmt: 50000,
    topupCur: null,
    topupPoll: 0,
    topupPollInFlight: false,
    cryptoCoin: "usdttrc20",
    cryptoUsd: 10,
    cryptoCur: null,
    cryptoPoll: 0,
    cryptoPollInFlight: false,
    qrPromise: null,
    sheetClose: null,
    sheetBody: null,
    sheetBusy: false
  };

  /* ---------- Tiện ích chung ---------- */
  const N = v => (+v || 0);
  const A = v => (Array.isArray(v) ? v : []);
  const O = v => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
  const hasOwn = (o, k) => !!(o && Object.prototype.hasOwnProperty.call(o, k));
  const vnd = n => Math.round(N(n)).toLocaleString("vi-VN") + "đ";
  const fmtNum = n => Math.round(N(n)).toLocaleString("vi-VN");
  const normCode = v => String(v || "").trim().toUpperCase().replace(/[^A-Z0-9]/g, "");
  const fmtDate = iso => {
    if (!iso) return "";
    try { return new Date(iso).toLocaleString(LANG === "en" ? "en-GB" : "vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric" }); }
    catch (e) { return ""; }
  };
  const leftMs = iso => {
    if (!iso) return null;
    const t = Date.parse(iso);
    return Number.isFinite(t) ? t - Date.now() : null;
  };
  const leftTxt = iso => {
    const ms = leftMs(iso);
    if (ms === null) return "";
    if (ms <= 0) return L("Đã hết hạn", "Expired");
    const m = Math.floor(ms / 60000), h = Math.floor(m / 60), d = Math.floor(h / 24);
    if (d > 0) return L(d + " ngày " + (h % 24) + "g", d + "d " + (h % 24) + "h");
    if (h > 0) return L(h + " giờ " + (m % 60) + "p", h + "h " + (m % 60) + "m");
    return L(Math.max(1, m) + " phút", Math.max(1, m) + "m");
  };

  function fmtErr(err) {
    const raw = typeof err === "string" ? err : ((err && (err.message || err.error || err.details)) || String(err || ""));
    if (typeof sysDown === "function") {
      const sd = sysDown(raw);
      if (sd) return sd;
    }
    const keys = Object.keys(ERR_MAP).sort((a, b) => b.length - a.length);
    for (let i = 0; i < keys.length; i++) {
      if (raw.indexOf(keys[i]) >= 0) return L(ERR_MAP[keys[i]][0], ERR_MAP[keys[i]][1]);
    }
    return raw || L("Có lỗi xảy ra, vui lòng thử lại.", "Something went wrong, please try again.");
  }

  async function timedOp(promise, ms) {
    const t = ms || 15000;
    const r = typeof timed === "function"
      ? await timed(promise, t)
      : await Promise.race([
          Promise.resolve(promise).then(v => ({ v }), err => ({ err })),
          new Promise(res => setTimeout(() => res({ timeout: true }), t))
        ]);
    if (r && r.timeout) return { data: null, error: { message: L("Kết nối quá lâu — kiểm tra mạng rồi thử lại.", "Request timed out — check your network.") } };
    if (r && r.err) return { data: null, error: r.err };
    return (r && r.v) || { data: null, error: null };
  }

  function rpc(name, args, ms) {
    return timedOp(args !== undefined ? sb.rpc(name, args) : sb.rpc(name), ms || 15000);
  }

  function copyText(txt) {
    const val = String(txt || "");
    if (!val) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(val).then(
        () => toast(L("Đã sao chép: ", "Copied: ") + (val.length > 28 ? val.slice(0, 28) + "…" : val)),
        () => copyFallback(val)
      );
    } else {
      copyFallback(val);
    }
  }
  function copyFallback(val) {
    try {
      const ta = document.createElement("textarea");
      ta.value = val;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;font-size:16px";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, val.length);
      document.execCommand("copy");
      ta.remove();
      toast(L("Đã sao chép.", "Copied."));
    } catch (e) {
      toast(val, null, 6000);
    }
  }

  async function runBusy(btn, fn) {
    if (!btn || btn.disabled) return;
    const shBody = btn.closest ? btn.closest(".cba-sh-inner") : null;
    if (shBody && (shBody._busy || S.sheetBusy)) return;
    const orig = btn.innerHTML;
    btn.disabled = true;
    btn.dataset.cbaBusy = "1";
    btn.textContent = L("Đang xử lý…", "Processing…");
    if (shBody) {
      shBody._busy = true;
      S.sheetBusy = true;
      shBody.querySelectorAll("button").forEach(b => {
        if (b !== btn && !b.disabled) {
          b.disabled = true;
          b.dataset.cbaSheetLock = "1";
        }
      });
    }
    try { return await fn(); }
    finally {
      if (shBody) {
        shBody._busy = false;
        if (S.sheetBody === shBody) S.sheetBusy = false;
        if (shBody.isConnected) {
          shBody.querySelectorAll("button[data-cba-sheet-lock]").forEach(b => {
            delete b.dataset.cbaSheetLock;
            b.disabled = false;
          });
        }
      }
      btn.disabled = false;
      delete btn.dataset.cbaBusy;
      if (btn.isConnected && btn.textContent === L("Đang xử lý…", "Processing…")) btn.innerHTML = orig;
    }
  }

  // idx:5981 prmEnsure — kiểm tra mã giảm giá trước khi trừ tiền nếu ô mã có chữ mà chưa hợp lệ cho ngữ cảnh hiện tại
  async function ensurePromo(opts) {
    const inp = opts.inpId ? $(opts.inpId) : null;
    const code = normCode(inp ? inp.value : opts.code);
    if (opts.setCode) opts.setCode(code);
    if (!code) return { ok: true, res: null, useCode: "" };
    if (opts.res && opts.res.ok && opts.res.kind === "discount" && opts.key === opts.curKey) {
      return { ok: true, res: opts.res, useCode: opts.res.use_promo ? code : "" };
    }
    const r = await rpc(opts.rpcName || "promo_check", Object.assign({ p_code: code }, opts.args));
    const pr = r.error ? { ok: false, err: r.error.message } : O(r.data);
    if (opts.setRes) opts.setRes(pr, opts.curKey);
    if (opts.redraw) opts.redraw();
    if (pr && pr.ok && pr.kind === "discount") {
      return { ok: true, res: pr, useCode: pr.use_promo ? code : "" };
    }
    const errEl = opts.errId ? $(opts.errId) : null;
    if (errEl) {
      errEl.textContent = fmtErr((pr && pr.err) || "PROMO_INVALID") + " " + L("Sửa hoặc xoá mã giảm giá để thanh toán.", "Fix or clear the discount code to pay.");
    }
    return { ok: false, res: pr, useCode: "" };
  }

  function restoreInputFocus(id, pos) {
    const el = $(id);
    if (!el) return;
    try {
      el.focus();
      if (typeof pos === "number") el.setSelectionRange(pos, pos);
    } catch (e) {}
  }

  /* ---------- Công thức giá (chép đúng từ blueroblox-site/index.html) ---------- */
  // idx:13377 cv(v) — chiết khấu CTV
  function ctvPct() {
    const p = S.profile;
    return p && p.ctv_status === "approved" && N(p.ctv_discount) > 0 ? Math.min(90, Math.max(0, N(p.ctv_discount))) : 0;
  }
  function cv(v) {
    const pct = ctvPct();
    return pct > 0 ? Math.round(N(v) * (100 - pct) / 100) : N(v);
  }
  // idx:5810-5874 qdOn, qdRawTiers, qdTiers, xsPctAll, xsJoin, qdPct, qdApply, xsApply
  function qdOn() { return Number(S.site.qty_disc_v) >= 86; }
  function qdRawTiers(key) {
    const m = S.site.qty_disc;
    const arr = key && m && typeof m === "object" && !Array.isArray(m) ? m[key] : null;
    if (!Array.isArray(arr)) return [];
    const byQ = new Map();
    for (let i = 0; i < arr.length; i++) {
      const x = arr[i];
      if (!x || typeof x !== "object") continue;
      const q = x.q, p = x.p;
      if (typeof q !== "number" || typeof p !== "number" || !Number.isInteger(q) || !Number.isInteger(p)) continue;
      if (q < 2 || q > 999999999 || p < 1 || p > 90) continue;
      byQ.set(q, p);
    }
    return Array.from(byQ.entries()).sort((a, b) => a[0] - b[0]).slice(0, 5).map(e => ({ q: e[0], p: e[1] }));
  }
  function qdTiers(key) { return qdOn() ? qdRawTiers(key) : []; }
  function xsPctAll() {
    if (!S.site || S.site.xmas_sale !== true || !(Number(S.site.xmas_sale_v) >= 91)) return 0;
    const u = S.site.xmas_sale_until;
    if (typeof u === "string" && /^\d{4}-\d{2}-\d{2}$/.test(u) && Date.now() > Date.parse(u + "T23:59:59+07:00")) return 0;
    const r = S.site.xmas_sale_pct == null ? "" : String(S.site.xmas_sale_pct);
    const v = /^\d{1,2}$/.test(r) ? +r : 25;
    return Math.max(0, Math.min(90, v));
  }
  const xsJoin = (a, b) => Math.min(90, 100 - Math.floor((100 - a) * (100 - b) / 100));
  function xsApply(v, key) {
    const s = Math.max(0, Math.round(N(v))), p = xsPctAll();
    return p > 0 ? Math.floor(s * (100 - p) / 100) : s;
  }
  // 02/01 · #172: SQL v128 (xmas_sale_renew_v >= 128) — gia hạn / nâng cấp / mua thêm bộ nhớ / gói test cũng được giảm
  function xsNy() { return !!(S.site && S.site.xmas_sale_by === "tet"); }
  function xsEmo() { return xsNy() ? "🎉" : "🎄"; }
  function xsSaleTxt(p) { return xsNy() ? L(`Giảm giá năm mới ${p}%`, `New Year sale ${p}% off`) : L(`Giảm giá Noel ${p}%`, `Christmas sale ${p}% off`); }
  function xsRnOn() { return !!(S.site && Number(S.site.xmas_sale_renew_v) >= 128); }
  function xsRnPct(key) { return xsRnOn() ? xsPctAll() : 0; }
  function xsRn(v, key) {
    const s = Math.max(0, Math.round(N(v))), p = xsRnPct(key);
    return p > 0 ? Math.floor(s * (100 - p) / 100) : s;
  }
  function xsOldHtml(oldV, newV) {
    return oldV > newV ? `<s class="cba-oldp">${esc(vnd(oldV))}</s> ${esc(vnd(newV))}` : esc(vnd(newV));
  }
  function xsRnPriceHtml(v, key) {
    const base = Math.max(0, Math.round(N(v))), pay = xsRn(base, key);
    return xsOldHtml(base, pay);
  }
  function xsSaleRow(saved, pct) {
    if (!(saved > 0 && pct > 0)) return "";
    return `<div class="cba-sum"><span>${xsEmo()} ${esc(xsSaleTxt(pct))}</span><span style="color:var(--ok)">−${esc(vnd(saved))}</span></div>`;
  }
  function qdPct(key, qty) {
    const n = Math.floor(N(qty));
    let pct = 0;
    if (n >= 2) {
      const ts = qdTiers(key);
      for (let i = 0; i < ts.length; i++) if (ts[i].q <= n) pct = ts[i].p;
    }
    const x = xsPctAll();
    return x ? xsJoin(pct, x) : pct;
  }
  function qdApply(sub, key, qty) {
    const s = Math.max(0, Math.round(N(sub))), p = qdPct(key, qty);
    return p > 0 ? Math.floor(s * (100 - p) / 100) : s;
  }

  // idx:10815-10820, 10952, 11237-11260 Cloud Phone helpers
  function cpAndList() {
    const raw = String((S.pricing && S.pricing.android_versions) || "9").split(",");
    const out = [];
    for (let i = 0; i < raw.length; i++) {
      const v = raw[i].trim();
      if (/^\d{1,2}$/.test(v) && out.indexOf(v) < 0) out.push(v);
    }
    return out.length ? out : ["9"];
  }
  function cpAndLim(v) {
    const b = S.pricing || CP_DEF;
    const al = b.android_limits && typeof b.android_limits === "object" ? b.android_limits : {};
    const d = Object.assign({}, CP_AND_LIM[v] || CP_AND_LIM["9"], al[v] || {});
    return {
      ram: Math.max(1, Math.min(N(b.max_ram) || N(d.ram), N(d.ram) || 8, CP_HARD.ram)),
      cpu: Math.max(1, Math.min(N(b.max_cpu) || N(d.cpu), N(d.cpu) || 8, CP_HARD.cpu))
    };
  }
  function cpPerDay(ram, cpu) {
    const pr = S.pricing || CP_DEF;
    return N(ram) * N(pr.price_ram_gb_day) + N(cpu) * N(pr.price_cpu_day);
  }
  function cpSlots(a, ram, cpu) {
    if (!a || !Array.isArray(a.rooms)) return null;
    const r0 = Math.max(N(ram), 0.01), c0 = Math.max(N(cpu), 0.01);
    let n = 0;
    for (let i = 0; i < a.rooms.length; i++) {
      const x = a.rooms[i];
      if (Array.isArray(x)) n += Math.max(0, Math.min(Math.floor((N(x[0]) + 1e-6) / r0), Math.floor((N(x[1]) + 1e-6) / c0)));
    }
    return n;
  }
  function cpFits(a, ram, cpu, q) {
    const qty = Math.max(1, N(q) || 1);
    const n = cpSlots(a, ram, cpu);
    return n !== null ? n >= qty : !(N(a.free_ram) < ram * qty || N(a.free_cpu) < cpu * qty);
  }
  function cpAndWhy(v, ram, cpu, qty) {
    const m = S.cpStatus && S.cpStatus.android && typeof S.cpStatus.android === "object" ? S.cpStatus.android : null;
    if (!m) return "";
    const a = m[v];
    if (!a || a.online === false) return "off";
    const lim = cpAndLim(v);
    return cpFits(a, Math.min(ram, lim.ram), Math.min(cpu, lim.cpu), qty) ? "" : "full";
  }
  function cpDiskTiers() {
    const t = A(S.pricing && S.pricing.disk_tiers);
    return t.filter(x => x && isFinite(+x.ram) && +x.gb >= 4).map(x => ({ ram: +x.ram, gb: Math.floor(+x.gb) })).sort((a, b) => a.ram - b.ram);
  }
  function cpDiskFree(ram) {
    const t = cpDiskTiers();
    if (!t.length) return null;
    let g = null, lo = Infinity;
    for (let i = 0; i < t.length; i++) {
      lo = Math.min(lo, t[i].gb);
      if (N(ram) >= t[i].ram) g = t[i].gb;
    }
    return Math.max(4, Math.min(g === null ? lo : g, N(S.pricing.disk_max_gb) || 64));
  }
  function cpDiskPkgs() {
    return A(S.pricing && S.pricing.disk_pkgs)
      .filter(x => x && N(x.gb) >= 1 && N(x.price) > 0)
      .map(x => ({ gb: Math.floor(N(x.gb)), price: Math.floor(N(x.price)) }))
      .sort((a, b) => a.gb - b.gb);
  }
  function cpDiskAllowed(p) {
    return SHOP && !!p && p.status === "active" && !p.shared && !p.is_free && !p.real_device
      && ["9", "7"].indexOf(String(p.android || "9")) < 0
      && !!(S.pricing && S.pricing.disk_shop_on) && cpDiskPkgs().length > 0;
  }
  function cpDiskAfter(p, gb) {
    return Math.max((cpDiskFree(p.ram) || 0) + N(p.disk_extra) + gb, N(p.disk_gb) + gb);
  }
  // idx:11030 cpGraceMin — mặc định 0, không sàn 1
  function cpGraceMin() {
    const v = S.site && S.site.cp_expire_grace_min;
    if (v === undefined || v === null || String(v).trim() === "") return 0;
    const n = Math.floor(+v);
    return Number.isFinite(n) && n >= 0 ? Math.min(1440, n) : 0;
  }
  // idx:15132 cpHost — chỉ gửi bearer tới https trên cloudblue.vn / blueroblox.shop
  function cpAllowedHost(url) {
    try {
      const u = new URL(String(url || ""));
      if (u.protocol === "https:" && /(^|\.)(cloudblue\.vn|blueroblox\.shop)$/.test(u.hostname)) return u.origin;
    } catch (e) {}
    return "";
  }
  // idx:15620-15623 cpTestCfg / cpTestReady / cpTestOk / cpTestLive
  function cpTestCfg() { const c = S.site && S.site.cp_test; return c && typeof c === "object" ? c : {}; }
  function cpTestReady() { return N(S.site && S.site.cp_test_v) >= 94; }
  function cpTestOk(c) { return +c.days >= 1 && +c.days <= 365 && +c.ram >= 1 && +c.cpu >= 1 && c.price !== "" && c.price != null && isFinite(+c.price) && +c.price >= 0; }
  function cpTestLive() { const c = cpTestCfg(); return cpTestReady() && c.on === true && cpTestOk(c); }

  // idx:11901 blueUse
  function blueCalc(pay, enabled) {
    if (!SHOP || !enabled || !S.blue || !S.blue.on || !S.blue.can_use) return 0;
    const pct = Math.max(0, Math.min(100, N(O(S.blue.cfg).max_pct ?? 100)));
    return Math.max(0, Math.min(N(S.blue.blue), Math.floor(Math.max(0, N(pay)) * pct / 100)));
  }

  // idx:24478-24667 dpPrice (Real Phone day pricing)
  const dpIsV107 = c => !!(c && typeof c === "object" && Number.isInteger(c.split_days) && c.split_days >= 2 && c.split_days <= 365);
  function dpNorm(raw, maxD) {
    const mx = Math.max(1, Math.min(90, Math.floor(N(maxD || (S.realCat && S.realCat.max_days) || 90))));
    if (!raw || typeof raw !== "object") {
      return { on: false, split_days: null, price_short: 0, price_long: 0, model_prices: {}, chips: [], custom: true, price_1: 0, price_1_model: "", rules: [], def_on: false, min_days: 1, tiers: [] };
    }
    const rules = [], seen = new Set();
    for (const r of A(raw.rules)) {
      if (!r || typeof r !== "object") continue;
      const md = typeof r.model === "string" ? r.model.trim().slice(0, 40) : "";
      const dy = Math.floor(+r.days || 0), pr = Math.floor(+r.price || 0);
      if (dy >= 1 && dy <= 90 && pr >= 1 && pr <= 100000000) {
        const k = md + "|" + dy;
        if (!seen.has(k)) { seen.add(k); rules.push({ model: md, days: dy, price: pr }); }
      }
      if (rules.length >= 20) break;
    }
    const tiers = [], tSeen = new Set();
    for (const tr of A(raw.tiers)) {
      if (!tr || typeof tr !== "object") continue;
      const dy = Math.floor(+tr.days || 0), pc = Math.floor(+tr.pct || 0);
      if (dy >= 2 && dy <= 365 && pc >= 1 && pc <= 70 && !tSeen.has(dy)) {
        tSeen.add(dy); tiers.push({ days: dy, pct: pc });
      }
      if (tiers.length >= 8) break;
    }
    tiers.sort((a, b) => a.days - b.days);
    const sdRaw = raw.split_days != null && raw.split_days !== "" && isFinite(+raw.split_days) ? Math.floor(+raw.split_days) : 0;
    const split_days = sdRaw >= 2 && sdRaw <= 365 ? sdRaw : null;
    const price_short = isFinite(+raw.price_short) ? Math.max(0, Math.min(10000000, Math.floor(+raw.price_short))) : 0;
    const price_long = isFinite(+raw.price_long) ? Math.max(0, Math.min(10000000, Math.floor(+raw.price_long))) : 0;
    const model_prices = {};
    if (raw.model_prices && typeof raw.model_prices === "object" && !Array.isArray(raw.model_prices)) {
      for (const k of Object.keys(raw.model_prices)) {
        const v = raw.model_prices[k];
        const mid = String(k || "").trim().slice(0, 40);
        if (!mid || !v || typeof v !== "object") continue;
        const ms = isFinite(+v.short) ? Math.max(0, Math.min(10000000, Math.floor(+v.short))) : 0;
        const ml = isFinite(+v.long) ? Math.max(0, Math.min(10000000, Math.floor(+v.long))) : 0;
        if (ms > 0 || ml > 0) model_prices[mid] = { short: ms, long: ml };
      }
    }
    const chips = [], cSeen = new Set();
    for (const x of A(raw.chips)) {
      const v = Math.floor(+x || 0);
      if (v >= 1 && v <= mx && !cSeen.has(v)) { cSeen.add(v); chips.push(v); }
    }
    chips.sort((a, b) => a - b);
    if (chips.length > 10) chips.length = 10;
    const custom = raw.custom !== false && String(raw.custom).toLowerCase() !== "false";
    const p1 = isFinite(+raw.price_1) ? Math.max(0, Math.min(100000000, Math.floor(+raw.price_1))) : 0;
    const p1m = typeof raw.price_1_model === "string" ? raw.price_1_model.trim().slice(0, 40) : "";
    const def_on = raw.def_on === true;
    const mdRaw = Math.floor(+raw.min_days || 0);
    const min_days = isFinite(+raw.min_days) && mdRaw >= 1 && mdRaw <= 90 ? mdRaw : 1;
    return { on: raw.on === true, split_days, price_short, price_long, model_prices, chips, custom, price_1: p1, price_1_model: p1m, rules, def_on, min_days, tiers };
  }
  function dpActive() {
    const cd = S.realCat && S.realCat.day_price;
    const v7 = N(S.site.real_day_price_v) >= 107 || !!(cd && typeof cd === "object" && isFinite(+cd.split_days) && Math.floor(+cd.split_days) >= 2);
    const v4 = v7 || N(S.site.real_day_price_v) >= 104 || !!(S.realCat && (A(S.realCat.models).some(m => m && m.from_day != null) || (cd && typeof cd === "object" && (hasOwn(cd, "def_on") || hasOwn(cd, "min_days") || hasOwn(cd, "tiers")))));
    const strip = n => {
      let out = n;
      if (!v7) out = Object.assign({}, out, { split_days: null, price_short: 0, price_long: 0, model_prices: {}, chips: [], custom: true });
      if (!v4) out = Object.assign({}, out, { def_on: false, min_days: 1, tiers: [] });
      return out;
    };
    const has = n => !!(n && n.on && (dpIsV107(n) || n.price_1 > 0 || n.rules.length > 0 || n.def_on || n.tiers.length > 0));
    if (cd && typeof cd === "object") {
      const n = strip(dpNorm(cd));
      return has(n) ? n : null;
    }
    if (N(S.site.real_day_price_v) >= 101) {
      const n = strip(dpNorm(S.site.real_day_price));
      return has(n) ? n : null;
    }
    return null;
  }
  function dpRuleFor(mid, d, cfg) {
    const c = cfg === undefined ? dpActive() : cfg;
    if (!c || !c.on) return null;
    const id = String(mid || "").trim(), dy = Math.floor(N(d));
    if (dy < 1) return null;
    return c.rules.find(r => r.model === id && r.days === dy && r.price > 0) || c.rules.find(r => !r.model && r.days === dy && r.price > 0) || null;
  }
  function dpEffDay(m, cfg) {
    const b = N(m && m.price_day);
    if (b <= 0) return 0;
    const c = cfg === undefined ? dpActive() : cfg;
    if (!c || !c.on) return b;
    if (dpIsV107(c)) return dpLongDay(m, c);
    if (c.price_1 <= 0) return b;
    const id = String((m && m.id) || "").trim();
    return (!c.price_1_model || c.price_1_model === id) ? c.price_1 : b;
  }
  function dpShortDay(m, cfg) {
    const b = Math.max(0, N(m && m.price_day));
    if (b <= 0) return 0;
    const c = cfg === undefined ? dpActive() : cfg;
    if (!c || !c.on || !dpIsV107(c)) return dpEffDay(m, c);
    const id = String((m && m.id) || "").trim();
    const mp = id && c.model_prices && c.model_prices[id];
    if (mp && mp.short > 0) return mp.short;
    return c.price_short > 0 ? c.price_short : b;
  }
  function dpLongDay(m, cfg) {
    const b = Math.max(0, N(m && m.price_day));
    if (b <= 0) return 0;
    const c = cfg === undefined ? dpActive() : cfg;
    if (!c || !c.on || !dpIsV107(c)) return dpEffDay(m, c);
    const id = String((m && m.id) || "").trim();
    const mp = id && c.model_prices && c.model_prices[id];
    if (mp && mp.long > 0) return mp.long;
    return c.price_long > 0 ? c.price_long : b;
  }
  const dpDisc = (x, pct) => (pct > 0 ? Math.floor((x * (100 - pct)) / 10000) * 100 : x);
  function dpTierObj(d, cfg) {
    const c = cfg === undefined ? dpActive() : cfg;
    if (!c || !c.on || !A(c.tiers).length) return null;
    const dy = Math.floor(N(d));
    let best = null;
    for (const tr of c.tiers) if (tr.days <= dy && (!best || tr.pct > best.pct)) best = tr;
    return best;
  }
  function dpPrice(m, d, cfg) {
    const c = cfg === undefined ? dpActive() : cfg;
    const dy = Math.max(1, Math.floor(N(d) || 1));
    const rawDay = Math.max(0, N(m && m.price_day));
    const mid = String((m && m.id) || "").trim();
    if (!c || !c.on) {
      return { total: rawDay * dy, perDay: rawDay, kind: "legacy", pct: 0, tierDays: 0, rule: null, err: "", minDays: 1, baseDay: rawDay, unitDay: rawDay, splitDays: 0, baseTotal: rawDay * dy };
    }
    const rule = dpRuleFor(mid, dy, c);
    const pk = rule ? rule.price : null;
    const tObj = dpTierObj(dy, c);
    const pct = tObj ? tObj.pct : 0;
    const tierDays = tObj ? tObj.days : 0;
    if (dpIsV107(c)) {
      const sd = c.split_days;
      const sDay = dpShortDay(m, c), lDay = dpLongDay(m, c);
      if (dy < sd) {
        const calc = sDay * dy;
        if (pk !== null) return { total: pk, perDay: pk / dy, kind: "pkg", pct: 0, tierDays: 0, rule, err: "", minDays: 1, baseDay: sDay, unitDay: sDay, splitDays: sd, baseTotal: calc };
        return { total: calc, perDay: sDay, kind: "short", pct: 0, tierDays: 0, rule: null, err: "", minDays: 1, baseDay: sDay, unitDay: sDay, splitDays: sd, baseTotal: calc };
      }
      const rawTot = lDay * dy;
      const calc = dpDisc(rawTot, pct);
      if (pk !== null && pk <= calc) return { total: pk, perDay: pk / dy, kind: "pkg", pct: 0, tierDays: 0, rule, err: "", minDays: 1, baseDay: lDay, unitDay: lDay, splitDays: sd, baseTotal: rawTot };
      return { total: calc, perDay: calc / dy, kind: "long", pct, tierDays, rule: null, err: "", minDays: 1, baseDay: lDay, unitDay: lDay, splitDays: sd, baseTotal: rawTot };
    }
    const baseDay = dpEffDay(m, c);
    const rawTot = baseDay * dy;
    const discTot = dpDisc(rawTot, pct);
    if (c.def_on) {
      const minD = Math.max(1, Math.min(90, Math.floor(N(c.min_days) || 1)));
      const dp = dy >= minD ? discTot : null;
      if (pk === null && dp === null) return { total: 0, perDay: 0, kind: "def", pct: 0, tierDays: 0, rule: null, err: "REAL_MIN_DAYS:" + minD, minDays: minD, baseDay, unitDay: baseDay, splitDays: 0, baseTotal: rawTot };
      if (pk !== null && (dp === null || pk <= dp)) return { total: pk, perDay: pk / dy, kind: "pkg", pct: 0, tierDays: 0, rule, err: "", minDays: minD, baseDay, unitDay: baseDay, splitDays: 0, baseTotal: rawTot };
      return { total: dp, perDay: dp / dy, kind: "def", pct, tierDays, rule: null, err: "", minDays: minD, baseDay, unitDay: baseDay, splitDays: 0, baseTotal: rawTot };
    }
    if (pk !== null) return { total: pk, perDay: pk / dy, kind: "pkg", pct: 0, tierDays: 0, rule, err: "", minDays: 1, baseDay, unitDay: baseDay, splitDays: 0, baseTotal: rawTot };
    return { total: discTot, perDay: discTot / dy, kind: pct > 0 ? "def" : "legacy", pct, tierDays, rule: null, err: "", minDays: 1, baseDay, unitDay: baseDay, splitDays: 0, baseTotal: rawTot };
  }

  // idx:6018-6024 VietQR (EMVCo / NAPAS 247)
  const tlv = (id, v) => id + String(v.length).padStart(2, "0") + v;
  function crc16(s) {
    let c = 0xFFFF;
    for (let i = 0; i < s.length; i++) {
      c ^= s.charCodeAt(i) << 8;
      for (let j = 0; j < 8; j++) c = (c & 0x8000) ? ((c << 1) ^ 0x1021) & 0xFFFF : (c << 1) & 0xFFFF;
    }
    return c.toString(16).toUpperCase().padStart(4, "0");
  }
  function vietqr(bin, acc, amount, memo) {
    const cons = tlv("00", "A000000727") + tlv("01", tlv("00", bin) + tlv("01", acc)) + tlv("02", "QRIBFTTA");
    const p = tlv("00", "01") + tlv("01", "12") + tlv("38", cons) + tlv("53", "704") + tlv("54", String(Math.round(amount))) + tlv("58", "VN") + tlv("62", tlv("08", memo)) + "6304";
    return p + crc16(p);
  }
  function loadQrLib() {
    if (typeof window.qrcode === "function") return Promise.resolve(window.qrcode);
    if (S.qrPromise) return S.qrPromise;
    S.qrPromise = new Promise((res, rej) => {
      const sc = document.createElement("script");
      sc.src = QR_LIB_URL;
      sc.async = true;
      sc.onload = () => (typeof window.qrcode === "function" ? res(window.qrcode) : rej(new Error("QR lib missing")));
      sc.onerror = () => { S.qrPromise = null; rej(new Error("QR load failed")); };
      document.head.appendChild(sc);
    });
    return S.qrPromise;
  }

  /* ---------- Tải dữ liệu & bộ nhớ đệm ---------- */
  function loadCfgCache() {
    try {
      const raw = lsGet(CFG_CACHE_KEY);
      if (!raw) return false;
      const d = JSON.parse(raw);
      if (!d || Date.now() - N(d.at) > CFG_TTL) return false;
      if (d.site) S.site = Object.assign({}, DEF_SITE, d.site);
      if (d.pricing) S.pricing = Object.assign({}, CP_DEF, d.pricing);
      S.cfgAt = N(d.at);
      return true;
    } catch (e) { return false; }
  }
  function saveCfgCache() {
    try { lsSet(CFG_CACHE_KEY, JSON.stringify({ at: Date.now(), site: S.site, pricing: S.pricing })); } catch (e) {}
  }
  async function loadConfig(force) {
    if (!force && S.cfgAt && Date.now() - S.cfgAt < CFG_TTL) return;
    if (!force && !S.cfgAt && loadCfgCache()) return;
    const [stRes, prRes] = await Promise.all([
      timedOp(sb.from("settings").select("data").eq("id", 1).maybeSingle(), 12000),
      timedOp(sb.from("cloudphone_pricing").select("*").eq("id", 1).maybeSingle(), 12000)
    ]);
    if (stRes && !stRes.error && stRes.data && stRes.data.data) {
      S.site = Object.assign({}, DEF_SITE, stRes.data.data);
    }
    if (prRes && !prRes.error && prRes.data) {
      const pr = Object.assign({}, CP_DEF);
      for (const k in prRes.data) if (prRes.data[k] != null) pr[k] = prRes.data[k];
      pr.max_ram = Math.min(N(pr.max_ram) || CP_HARD.ram, CP_HARD.ram);
      pr.max_cpu = Math.min(N(pr.max_cpu) || CP_HARD.cpu, CP_HARD.cpu);
      pr.max_fps = Math.min(N(pr.max_fps) || CP_HARD.fps, CP_HARD.fps);
      S.pricing = pr;
    }
    S.cfgAt = Date.now();
    saveCfgCache();
  }

  function resetUserState() {
    stopTopupPolls();
    closeSheet();
    S.uid = "";
    S.email = "";
    S.profile = null;
    S.profileAt = 0;
    S.blue = null;
    S.blueAt = 0;
    S.topups = null;
    S.topupsAt = 0;
    S.orders = null;
    S.ordersAt = 0;
    S.ref = null;
    S.refAt = 0;
    S.sessions = null;
    S.topupCur = null;
    S.cryptoCur = null;
    S.topupPollInFlight = false;
    S.cryptoPollInFlight = false;
    S.rentCp.promo = ""; S.rentCp.promoRes = null; S.rentCp.promoKey = ""; S.rentCp.useBlue = false;
    S.rentReal.promo = ""; S.rentReal.promoRes = null; S.rentReal.promoKey = ""; S.rentReal.useBlue = false;
    S.rentPc.promo = ""; S.rentPc.promoRes = null; S.rentPc.promoKey = "";
    S.rentVm.promo = "";
    ["home", "rent", "topup", "account"].forEach(k => {
      delete S.rendered[k];
      delete S.tabAt[k];
      const el = $("cba-p-" + k);
      if (el) el.innerHTML = "";
    });
    paintHeader();
  }

  async function loadProfile(force) {
    const s = await session();
    const curUid = (s && s.user && s.user.id) || "";
    if (!curUid) {
      if (S.uid || S.profile) resetUserState();
      else paintHeader();
      return null;
    }
    if (S.uid && curUid !== S.uid) {
      resetUserState();
    }
    if (!force && S.profile && S.uid === curUid && Date.now() - S.profileAt < TAB_TTL) return S.profile;
    S.uid = curUid;
    S.email = s.user.email || "";
    const r = await timedOp(
      sb.from("profiles").select("balance,username,email,role,ctv_status,ctv_discount,locked").eq("id", S.uid).maybeSingle(),
      12000
    );
    if (r && !r.error && r.data) {
      S.profile = r.data;
      S.profileAt = Date.now();
    }
    paintHeader();
    return S.profile;
  }

  async function loadBlue(force) {
    if (!SHOP) return null;
    if (!force && S.blue && Date.now() - S.blueAt < TAB_TTL) return S.blue;
    const r = await rpc("blue_info");
    if (r && !r.error && r.data) { S.blue = r.data; S.blueAt = Date.now(); }
    return S.blue;
  }

  async function loadPromoPub(force) {
    if (!SHOP) return null;
    if (!force && S.promoPub && Date.now() - S.promoPubAt < TAB_TTL) return S.promoPub;
    const r = await rpc("promo_public");
    if (r && !r.error && r.data) { S.promoPub = r.data; S.promoPubAt = Date.now(); }
    return S.promoPub;
  }

  async function refreshMachinesKeepScroll() {
    const sy = window.scrollY || document.documentElement.scrollTop || 0;
    try {
      await Promise.all([loadProfile(true), loadMine()]);
      wallRender();
      if (S.rendered.home) renderHome();
    } catch (e) {}
    requestAnimationFrame(() => window.scrollTo(0, sy));
  }

  /* ---------- CSS tiêm 1 lần (#cbapp-css) ---------- */
  function injectCss() {
    if ($("cbapp-css")) return;
    const st = document.createElement("style");
    st.id = "cbapp-css";
    st.textContent = `
#v-list.cba-on{padding-top:calc(12px + var(--sat));padding-bottom:calc(82px + max(8px,env(safe-area-inset-bottom,0px)))}
#v-list.cba-on>.wrap>.top,#v-list.cba-on>.wrap>h1,#v-list.cba-on>.wrap>.foot{display:none!important}
#cba-hdr{display:flex;align-items:center;justify-content:space-between;margin:0 0 14px;padding:6px 2px}
#cba-hdr>*+*{margin-left:10px}
.cba-brand{display:flex;align-items:center;text-decoration:none;color:var(--fg)}
.cba-brand>*+*{margin-left:9px}
.cba-brand img{width:34px;height:34px;border-radius:10px}
.cba-brand b{font-size:19px;font-weight:800;letter-spacing:-.4px}
.cba-brand b em{font-style:normal;color:var(--blue)}
.cba-bal{display:inline-flex;align-items:center;padding:7px 13px;border-radius:999px;border:1px solid var(--line2);background:var(--card);color:var(--money);font-size:13.5px;font-weight:700;box-shadow:var(--shadow);transition:transform .16s ease}
.cba-bal>*+*{margin-left:6px}
.cba-bal:active{transform:scale(.97)}
.cba-bal .cba-plus{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;background:var(--grad);color:#fff;font-size:13px;line-height:1}
html.cba-store .cba-shop-only,html.cba-store #cba-bal-btn,html.cba-store #tb-nap,html.cba-store #di-nap,html.cba-store #di-renew,html.cba-store #tb-renew,html.cba-store #tb-bal-box{display:none!important}

#cba-nav{position:fixed;left:0;right:0;bottom:0;z-index:35;display:flex;align-items:stretch;justify-content:space-around;
  background:var(--card);border-top:1px solid var(--line);box-shadow:0 -6px 24px -12px rgba(0,0,0,.22);
  padding:6px calc(6px + var(--sar,0px)) max(8px,env(safe-area-inset-bottom,0px)) calc(6px + var(--sal,0px))}
body:not([data-view="v-list"]) #cba-nav{display:none!important}
#cba-nav button{flex:1 1 0;min-width:0;display:flex;flex-direction:column;align-items:center;justify-content:center;
  border:0;background:transparent;color:var(--muted);padding:4px 2px;border-radius:12px;font-size:11px;font-weight:600;line-height:1.2;transition:color .16s,transform .16s}
#cba-nav button:active{transform:scale(.95)}
#cba-nav button.on{color:var(--blue)}
#cba-nav button .cba-ic{font-size:20px;line-height:1.1;margin-bottom:3px}
#cba-nav button span{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

.cba-pane{display:none}
.cba-pane.on{display:block;animation:cba-in .16s ease}
@keyframes cba-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

.cba-card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:15px;box-shadow:var(--shadow);margin-bottom:12px}
.cba-hero{background:var(--grad);color:#fff;border:0}
.cba-hero .cba-muted{color:rgba(255,255,255,.82)}
.cba-hero-amt{font-size:28px;font-weight:800;letter-spacing:-.5px;margin:4px 0 10px}
.cba-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap}
.cba-row>*{margin:2px 0}
.cba-row>*+*{margin-left:8px}
.cba-sec{font-size:13px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.03em;margin:14px 4px 8px}
.cba-muted{color:var(--muted);font-size:13px}
.cba-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px}
.cba-stat{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:11px 8px;text-align:center}
.cba-stat b{display:block;font-size:20px;font-weight:800}
.cba-stat small{color:var(--muted);font-size:11.5px}
.cba-stat.ok b{color:var(--ok)} .cba-stat.warn b{color:var(--warn)} .cba-stat.bad b{color:var(--bad)}

.cba-btn{display:inline-flex;align-items:center;justify-content:center;border:0;border-radius:12px;padding:10px 15px;font-weight:700;font-size:14px;
  background:var(--grad);color:#fff;min-height:42px;text-decoration:none;transition:transform .16s ease}
.cba-btn>*+*{margin-left:6px}
.cba-btn:active{transform:scale(.97)}
.cba-btn:disabled{opacity:.5;cursor:default;transform:none}
.cba-btn.ghost{background:var(--card2);border:1px solid var(--line2);color:var(--fg)}
.cba-btn.white{background:#fff;color:#0b5fff}
.cba-btn.danger{background:var(--bad);color:#fff}
.cba-btn.warn{background:var(--warn);color:#fff}
.cba-btn.sm{min-height:34px;padding:6px 11px;font-size:12.5px;border-radius:10px}
.cba-btn.wide{width:100%}

.cba-in{width:100%;font:inherit;font-size:16px;color:var(--fg);background:var(--card2);border:1px solid var(--line2);border-radius:12px;padding:11px 13px}
.cba-in:focus{outline:none;border-color:var(--blue)}
.cba-inrow{display:flex;align-items:stretch}
.cba-inrow>*+*{margin-left:8px}
.cba-inrow .cba-in{flex:1;min-width:0}
.cba-inrow .cba-btn{flex:none}

.cba-chips{display:flex;flex-wrap:wrap;margin:8px -7px 1px 0}
.cba-chips>*{margin:0 7px 7px 0}
.cba-chip{border:1px solid var(--line2);background:var(--card2);color:var(--fg);border-radius:10px;padding:8px 12px;font-size:13px;font-weight:600;min-height:36px;transition:transform .16s}
.cba-chip:active{transform:scale(.97)}
.cba-chip.on{background:var(--blue);border-color:var(--blue);color:#fff}
.cba-chip:disabled{opacity:.45;cursor:default}

.cba-seg{display:grid;grid-template-columns:repeat(4,1fr);gap:5px;padding:4px;border-radius:13px;background:var(--card2);border:1px solid var(--line);margin-bottom:12px}
.cba-seg button{border:0;background:transparent;color:var(--muted);border-radius:9px;padding:9px 4px;font-size:12px;font-weight:700;line-height:1.25}
.cba-seg button.on{background:var(--blue);color:#fff;box-shadow:0 3px 10px -4px rgba(11,95,255,.7)}

.cba-tiers{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:12px}
@media (min-width:640px){.cba-tiers{grid-template-columns:repeat(3,minmax(0,1fr))}}
.cba-tier{border:1px solid var(--line);background:var(--card);border-radius:14px;padding:11px;text-align:left;display:flex;flex-direction:column;transition:transform .16s}
.cba-tier>*+*{margin-top:3px}
.cba-tier:active{transform:scale(.97)}
.cba-tier.on{border-color:var(--blue);box-shadow:0 0 0 2px var(--blue)}
.cba-tier b{font-size:14px}
.cba-tier small{color:var(--muted);font-size:11.5px}
.cba-tier .cba-tprice{color:var(--money);font-weight:800;font-size:13px;margin-top:4px}

.cba-list{display:flex;flex-direction:column}
.cba-list>*+*{margin-top:8px}
.cba-item{display:flex;align-items:center;justify-content:space-between;padding:11px 12px;border-radius:12px;background:var(--card2);border:1px solid var(--line)}
.cba-item>*+*{margin-left:10px}
.cba-item-l{min-width:0;flex:1}
.cba-item-l b{display:block;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cba-item-l small{display:block;color:var(--muted);font-size:12px}

.cba-card-acts{grid-column:1/-1;display:flex;flex-wrap:wrap;margin:8px -6px -6px 0;padding-top:8px;border-top:1px solid var(--line)}
.cba-card-acts>*{margin:0 6px 6px 0}
.cba-tile-more{position:absolute;top:5px;left:5px;z-index:6;width:28px;height:28px;border-radius:999px;border:1px solid rgba(255,255,255,.3);background:rgba(7,18,38,.78);color:#fff;font-size:15px;line-height:1;display:grid;place-items:center}
.cba-tile-more:active{transform:scale(.93)}

.cba-ticker{padding:9px 12px;border-radius:12px;background:var(--warn-bg);border:1px solid rgba(178,107,0,.28);color:var(--warn);font-size:13px;font-weight:600;margin-bottom:12px}
.cba-notice{padding:12px 14px;border-radius:14px;background:var(--card);border:1px solid var(--line2);margin-bottom:12px}
.cba-notice b{display:block;margin-bottom:4px;font-size:14.5px}
.cba-err{color:var(--bad);font-size:13px;margin-top:8px;min-height:18px;font-weight:600}
.cba-ok{color:var(--ok);font-size:13px;margin-top:6px;font-weight:600}
.cba-warn-box{padding:11px 13px;border-radius:12px;background:var(--warn-bg);color:var(--warn);font-size:13px;line-height:1.45;margin:8px 0}
.cba-bad-box{padding:11px 13px;border-radius:12px;background:var(--bad-bg);color:var(--bad);font-size:13px;line-height:1.45;margin:8px 0}
.cba-sum{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px}
.cba-sum:last-child{border-bottom:0}
.cba-sum b{color:var(--money);font-size:16px}
.cba-oldp{opacity:.62;font-weight:500;font-size:.88em;margin-right:3px;text-decoration:line-through}

.cba-qrbox{display:flex;flex-direction:column;align-items:center;padding:14px;background:#fff;border-radius:14px;margin:10px 0;color:#0a1a3a}
.cba-qrbox>*+*{margin-top:8px}
.cba-qrbox svg{width:210px;height:210px;max-width:100%;display:block}
.cba-copyrow{display:flex;align-items:center;justify-content:space-between;padding:9px 11px;border-radius:10px;background:var(--card2);border:1px solid var(--line);margin-bottom:6px;font-size:13.5px}
.cba-copyrow>*+*{margin-left:8px}
.cba-copyrow b{word-break:break-all}

.cba-mbtn{width:100%;display:flex;align-items:center;padding:13px 12px;border:1px solid var(--line);border-radius:13px;background:var(--card2);color:var(--fg);text-align:left;font-size:14.5px;font-weight:600;margin-bottom:7px;transition:transform .16s}
.cba-mbtn>*+*{margin-left:11px}
.cba-mbtn:active{transform:scale(.98)}
.cba-mbtn.bad{color:var(--bad);border-color:rgba(224,53,79,.32);background:var(--bad-bg)}
.cba-mbtn .cba-arr{margin-left:auto;color:var(--muted)}

.cba-skel{height:16px;border-radius:8px;background:linear-gradient(90deg,var(--card2) 25%,var(--line) 50%,var(--card2) 75%);background-size:200% 100%;animation:cba-sk 1.2s infinite;margin:8px 0}
.cba-skel.lg{height:72px;border-radius:14px}
@keyframes cba-sk{0%{background-position:200% 0}100%{background-position:-200% 0}}

#cba-sheet-root{position:fixed;top:0;right:0;bottom:0;left:0;z-index:55;display:flex;align-items:flex-end;justify-content:center;background:rgba(2,6,18,.58)}
#cba-sheet-root[hidden]{display:none!important}
.cba-sheet-in{width:100%;max-width:500px;max-height:88vh;overflow-y:auto;-webkit-overflow-scrolling:touch;background:var(--card);color:var(--fg);
  border:1px solid var(--line2);border-bottom:0;border-radius:22px 22px 0 0;padding:8px 16px calc(20px + max(8px,env(safe-area-inset-bottom,0px)));
  box-shadow:0 -12px 40px rgba(0,0,0,.35);animation:cba-up .2s ease}
@media (min-width:680px){#cba-sheet-root{align-items:center}.cba-sheet-in{border-radius:20px;border-bottom:1px solid var(--line2);padding-bottom:20px}}
@keyframes cba-up{from{transform:translateY(40px);opacity:.4}to{transform:none;opacity:1}}
.cba-handle-zone{padding:4px 0 10px;cursor:grab;touch-action:none}
.cba-handle{width:40px;height:5px;border-radius:3px;background:var(--line2);margin:0 auto}
.cba-sh-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}
.cba-sh-hd>*+*{margin-left:10px}
.cba-sh-hd b{font-size:17px;font-weight:800}
.cba-sh-x{border:0;background:var(--card2);color:var(--fg);width:32px;height:32px;border-radius:999px;font-size:17px;line-height:1;display:grid;place-items:center}
body.cba-lock{overflow:hidden!important}
#toast{z-index:70}

@media (prefers-reduced-motion:reduce){
  .cba-pane.on,.cba-sheet-in,.cba-skel,.cba-btn,.cba-chip,.cba-tier,.cba-mbtn,#cba-nav button{animation:none!important;transition:none!important}
}
`;
    document.head.appendChild(st);
  }

  /* ---------- Sheet dùng chung (global overlay, trên cả #v-play) ---------- */
  function ensureSheetRoot() {
    let root = $("cba-sheet-root");
    if (root) return root;
    root = document.createElement("div");
    root.id = "cba-sheet-root";
    root.hidden = true;
    root.setAttribute("data-noi18n", "");
    root.innerHTML = '<div class="cba-sheet-in" id="cba-sheet-in" role="dialog" aria-modal="true"><div class="cba-handle-zone" id="cba-handle-zone"><div class="cba-handle"></div></div><div class="cba-sh-hd"><b id="cba-sh-title"></b><button type="button" class="cba-sh-x" id="cba-sh-x" aria-label="Đóng">✕</button></div><div id="cba-sh-body"></div></div>';
    document.body.appendChild(root);

    root.addEventListener("click", e => {
      if (e.target === root || e.target.closest("#cba-sh-x")) closeSheet();
    });
    // Chặn bàn phím lọt sang VPS (pcKey) khi sheet đang mở; tự xử lý Escape đóng sheet
    ["keydown", "keyup", "keypress"].forEach(evName => {
      root.addEventListener(evName, e => {
        if (root.hidden) return;
        if (evName === "keydown" && e.key === "Escape") {
          e.preventDefault();
          closeSheet();
        }
        e.stopPropagation();
      }, true);
    });
    document.addEventListener("keydown", e => {
      if (e.key === "Escape" && !root.hidden) closeSheet();
    });
    // Giữ mọi nút trong sheet bị khoá nếu sheet vẽ lại khi đang xử lý giao dịch/xoá
    new MutationObserver(() => {
      if (!S.sheetBusy || !S.sheetBody) return;
      S.sheetBody.querySelectorAll("button").forEach(b => {
        if (!b.disabled) {
          b.disabled = true;
          b.dataset.cbaSheetLock = "1";
        }
      });
    }).observe($("cba-sh-body"), { childList: true, subtree: true });

    // Kéo tay cầm xuống để đóng sheet trên iPhone
    const hz = $("cba-handle-zone"), box = $("cba-sheet-in");
    let sy = 0, dy = 0, dragging = false;
    hz.addEventListener("pointerdown", e => {
      dragging = true; sy = e.clientY; dy = 0;
      box.style.transition = "none";
      try { hz.setPointerCapture(e.pointerId); } catch (er) {}
    });
    hz.addEventListener("pointermove", e => {
      if (!dragging) return;
      dy = Math.max(0, e.clientY - sy);
      box.style.transform = "translateY(" + dy + "px)";
    });
    function endDrag() {
      if (!dragging) return;
      dragging = false;
      box.style.transition = "";
      if (dy > 80) { box.style.transform = ""; closeSheet(); }
      else box.style.transform = "";
    }
    hz.addEventListener("pointerup", endDrag);
    hz.addEventListener("pointercancel", endDrag);
    return root;
  }

  function openSheet(title, html, onClose) {
    const root = ensureSheetRoot();
    if (typeof S.sheetClose === "function") { try { S.sheetClose(); } catch (e) {} }
    S.sheetClose = onClose || null;
    S.sheetBusy = false;
    $("cba-sh-title").textContent = title;
    const host = $("cba-sh-body");
    host.innerHTML = "";
    const body = document.createElement("div");
    body.className = "cba-sh-inner";
    body.innerHTML = html || "";
    host.appendChild(body);
    S.sheetBody = body;
    root.hidden = false;
    document.body.classList.add("cba-lock");
    $("cba-sheet-in").scrollTop = 0;
    return body;
  }

  function closeSheet() {
    const root = $("cba-sheet-root");
    if (!root || root.hidden) return;
    root.hidden = true;
    document.body.classList.remove("cba-lock");
    S.sheetBody = null;
    S.sheetBusy = false;
    $("cba-sh-body").innerHTML = "";
    if (typeof S.sheetClose === "function") {
      const fn = S.sheetClose; S.sheetClose = null;
      try { fn(); } catch (e) {}
    }
  }

  /* ---------- Dựng App Shell trong #v-list ---------- */
  function buildShell() {
    if (S.inited) return;
    const vList = $("v-list");
    const wrap = vList && vList.querySelector(".wrap");
    const listEl = $("list");
    if (!vList || !wrap || !listEl) {
      /* 02/01 · #166: thiếu phần tử vẫn báo để lưới xem trước không phải chờ 2,5 giây */
      if (typeof window._cbaShell === "function") window._cbaShell();
      return;
    }
    S.inited = true;
    document.body.classList.add("cba-ready");
    injectCss();
    vList.classList.add("cba-on");

    // Header
    const hdr = document.createElement("div");
    hdr.id = "cba-hdr";
    hdr.setAttribute("data-noi18n", "");
    hdr.innerHTML = '<div class="cba-brand"><img src="/icon-192.png" alt=""><b>Cloud<em>Blue</em></b></div>'
      + '<button type="button" class="cba-bal" id="cba-bal-btn"><span>💰</span><span id="cba-bal-val">—</span><span class="cba-plus">+</span></button>';
    wrap.insertBefore(hdr, wrap.firstChild);

    // Panes: KHÔNG đặt data-noi18n trên #cba-panes hay #cba-p-mine (để I18X dịch #list/#who/#a2hs)
    const panes = document.createElement("div");
    panes.id = "cba-panes";
    panes.innerHTML = '<div class="cba-pane" id="cba-p-home" data-noi18n></div>'
      + '<div class="cba-pane" id="cba-p-mine"></div>'
      + '<div class="cba-pane cba-shop-only" id="cba-p-rent" data-noi18n></div>'
      + '<div class="cba-pane cba-shop-only" id="cba-p-topup" data-noi18n></div>'
      + '<div class="cba-pane" id="cba-p-account" data-noi18n></div>';
    wrap.appendChild(panes);

    // Di chuyển #who, #a2hs, #list vào tab mine (giữ nguyên node & listener!)
    const minePane = $("cba-p-mine");
    const who = $("who"), a2hs = $("a2hs");
    if (who) minePane.appendChild(who);
    if (a2hs) minePane.appendChild(a2hs);
    minePane.appendChild(listEl);

    // Thanh tab dưới (fixed, chỉ hiện khi body[data-view="v-list"])
    const nav = document.createElement("nav");
    nav.id = "cba-nav";
    nav.setAttribute("data-noi18n", "");
    nav.setAttribute("aria-label", "Navigation");
    document.body.appendChild(nav);
    paintNav();

    // Events header & nav
    $("cba-bal-btn").addEventListener("click", () => { if (SHOP) openTab("topup"); });
    nav.addEventListener("click", e => {
      const b = e.target.closest("button[data-tab]");
      if (!b) return;
      if (document.body.dataset.view === "v-list") selectTab(b.dataset.tab);
      else openTab(b.dataset.tab);
    });

    // Ủy quyền sự kiện cho từng tab & danh sách máy
    $("cba-p-home").addEventListener("click", onHomeClick);
    $("cba-p-rent").addEventListener("click", onRentClick);
    $("cba-p-rent").addEventListener("input", onRentInput);
    $("cba-p-rent").addEventListener("change", onRentChange);
    $("cba-p-topup").addEventListener("click", onTopupClick);
    $("cba-p-topup").addEventListener("input", onTopupInput);
    $("cba-p-account").addEventListener("click", onAccountClick);

    listEl.addEventListener("click", e => {
      const act = e.target.closest("[data-cba]");
      if (!act) return;
      e.preventDefault();
      e.stopPropagation();
      const op = act.dataset.cba, id = act.dataset.id, kind = act.dataset.kind || "cp";
      if (op === "renew") openRenew(id, kind);
      else if (op === "upgrade") openUpgrade(id);
      else if (op === "manage") openManage(id, kind);
    });

    // Chặn link #tb-nap, #di-nap, #di-renew, #tb-renew, #secbtn (pha capture)
    document.addEventListener("click", e => {
      const t = e.target && e.target.closest ? e.target.closest("#tb-nap,#di-nap,#di-renew,#tb-renew,#secbtn") : null;
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      if (t.id === "tb-nap" || t.id === "di-nap") {
        if (SHOP) openTopupSheet();
      } else if (t.id === "di-renew" || t.id === "tb-renew") {
        if (SHOP && typeof P !== "undefined" && P && P.id) {
          if (P.kind === "pc") {
            const vmHit = A(WALL && WALL.vm).find(v => v && v.pc === P.id);
            openRenew(vmHit ? String(vmHit.id) : P.id, vmHit ? "vm" : "pc");
          } else {
            openRenew(P.id, "cp");
          }
        }
      } else if (t.id === "secbtn") {
        openSecuritySheet();
      }
    }, true);

    // M1: Đăng xuất hoặc đổi tài khoản → xoá sạch dữ liệu & pane người cũ
    if (sb && sb.auth && sb.auth.onAuthStateChange) {
      sb.auth.onAuthStateChange((ev, sess) => {
        if (ev === "SIGNED_OUT") {
          resetUserState();
        } else if (ev === "SIGNED_IN") {
          const nu = sess && sess.user && sess.user.id ? sess.user.id : "";
          if (nu && S.uid && nu !== S.uid) resetUserState();
        }
      });
    }

    // M5: Quay lại tab trình duyệt → làm mới số dư
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) return;
      loadProfile(true).then(() => {
        paintHeader();
        if (S.inited && document.body.dataset.view === "v-list") {
          const ae = document.activeElement;
          const inInput = ae && ae.closest && ae.closest("input,textarea,select");
          if (S.tab === "home" && S.rendered.home && !inInput) renderHome();
          else if (S.tab === "rent" && SHOP && S.rendered.rent && !inInput) renderRent();
          else if (S.tab === "topup" && SHOP && S.rendered.topup && !inInput) renderTopup();
        }
      });
    });

    // C1: Khôi phục tab cuối cùng CHỈ bật/tắt pane + thanh tab, KHÔNG đổi view (không đá khỏi v-play)
    let saved = "mine";
    try { saved = sessionStorage.getItem("cba_tab") || "mine"; } catch (e) {}
    if (!validTab(saved)) saved = "mine";
    selectTab(saved, true);

    // Theo dõi chuyển view để cập nhật số dư & dữ liệu khi quay về v-list
    new MutationObserver(() => {
      if (document.body.dataset.view === "v-list") {
        loadConfig(false);
        loadProfile(false);
        if (!S.rendered[S.tab]) selectTab(S.tab, false);
        else if (S.tab === "home") renderHome();
      }
    }).observe(document.body, { attributes: true, attributeFilter: ["data-view"] });

    // Tải cấu hình & hồ sơ ban đầu
    loadCfgCache();
    loadConfig(false).then(() => {
      if (typeof wallRender === "function" && document.body.dataset.view === "v-list" && WALL && WALL.mode === "list" && A(WALL.rows).some(p => p && p.status === "expired")) {
        wallRender();
      }
      loadProfile(false).then(() => {
        if (S.rendered[S.tab]) repaintCurrentTab();
      });
    });

    /* 02/01 · #166: đã dời #list và chọn tab → báo play.html gắn iframe xem trước 1 lần */
    if (typeof window._cbaShell === "function") window._cbaShell();
  }

  function validTab(t) {
    const all = SHOP ? ["home", "mine", "rent", "topup", "account"] : ["home", "mine", "account"];
    return all.indexOf(t) >= 0;
  }

  function paintNav() {
    const nav = $("cba-nav");
    if (!nav) return;
    const tabs = [
      { id: "home", ic: "🏠", lb: L("Trang chủ", "Home") },
      { id: "mine", ic: "📱", lb: L("Máy của tôi", "My phones") },
      { id: "rent", ic: "🛒", lb: L("Thuê máy", "Rent"), shop: true },
      { id: "topup", ic: "💳", lb: L("Nạp tiền", "Top up"), shop: true },
      { id: "account", ic: "👤", lb: L("Tài khoản", "Account") }
    ];
    nav.innerHTML = tabs.map(t =>
      `<button type="button" data-tab="${t.id}" class="${t.id === S.tab ? "on" : ""}${t.shop ? " cba-shop-only" : ""}" aria-current="${t.id === S.tab ? "page" : "false"}"><span class="cba-ic">${t.ic}</span><span>${esc(t.lb)}</span></button>`
    ).join("");
  }

  function paintHeader() {
    const txt = S.profile ? vnd(S.profile.balance) : "—";
    const el = $("cba-bal-val");
    if (el) el.textContent = txt;
    document.querySelectorAll(".cba-bal-live").forEach(n => { n.textContent = txt; });
  }

  function selectTab(tab, silent) {
    if (!validTab(tab)) tab = "mine";
    S.tab = tab;
    try { sessionStorage.setItem("cba_tab", tab); } catch (e) {}
    const nav = $("cba-nav");
    if (nav) nav.querySelectorAll("button[data-tab]").forEach(b => {
      const on = b.dataset.tab === tab;
      b.classList.toggle("on", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
    ["home", "mine", "rent", "topup", "account"].forEach(k => {
      const p = $("cba-p-" + k);
      if (p) p.classList.toggle("on", k === tab);
    });
    if (document.body.dataset.view !== "v-list") return;
    const stale = !S.tabAt[tab] || (Date.now() - S.tabAt[tab] > TAB_TTL);
    if (!S.rendered[tab]) {
      S.rendered[tab] = true;
      initTab(tab);
    } else if (stale && !silent) {
      refreshTab(tab);
    } else if (tab === "topup" && SHOP) {
      renderTopup();
    }
  }

  function openTab(tab, silent) {
    if (!S.inited) buildShell();
    if (!validTab(tab)) tab = "mine";
    if (document.body.dataset.view !== "v-list" && typeof showList === "function") {
      showList();
    }
    selectTab(tab, silent);
  }

  function repaintCurrentTab() {
    paintNav();
    paintHeader();
    if (S.rendered.home) renderHome();
    if (S.rendered.rent && SHOP) renderRent();
    if (S.rendered.topup && SHOP) renderTopup();
    if (S.rendered.account) renderAccount();
  }

  window._cbaLangPaint = function () {
    if (!S.inited) return;
    repaintCurrentTab();
    if (typeof wallRender === "function" && document.body.dataset.view === "v-list") wallRender();
  };

  window._cbaRenderDone = function () {
    if (S.inited && S.rendered.home) renderHome();
  };

  function skelHtml() {
    return '<div class="cba-card"><div class="cba-skel lg"></div><div class="cba-skel"></div><div class="cba-skel" style="width:65%"></div></div>';
  }

  async function initTab(tab) {
    if (tab === "mine") return;
    const box = $("cba-p-" + tab);
    if (box) box.innerHTML = skelHtml();
    await refreshTab(tab);
  }

  async function refreshTab(tab) {
    S.tabAt[tab] = Date.now();
    if (tab === "home") {
      await Promise.all([loadConfig(false), loadProfile(false), loadBlue(false), loadPromoPub(false)]);
      renderHome();
    } else if (tab === "rent" && SHOP) {
      await Promise.all([loadConfig(false), loadProfile(false), loadBlue(false), loadRentSegment(S.rentSeg, false)]);
      renderRent();
    } else if (tab === "topup" && SHOP) {
      await Promise.all([loadConfig(false), loadProfile(false), loadTopupHistory(false)]);
      renderTopup();
    } else if (tab === "account") {
      await Promise.all([loadConfig(false), loadProfile(false), loadOrders(false), loadTopupHistory(false), SHOP ? loadRef(false) : Promise.resolve()]);
      renderAccount();
    }
  }

  /* ==========================================================================
     3.1 TRANG CHỦ (home)
     ========================================================================== */
  function gatherMachines() {
    const phones = A(WALL && WALL.rows);
    const vms = A(WALL && WALL.vm);
    const vmPcs = new Set(vms.map(v => v && v.pc).filter(Boolean));
    const pcs = A(WALL && WALL.vps).filter(x => !(x && x.pc && vmPcs.has(x.pc.id)));
    let running = 0, expiring = [], expired = 0;
    const soonLim = 48 * 3600 * 1000;

    phones.forEach(p => {
      const ms = leftMs(p.expires_at);
      if (p.status === "active") {
        running++;
        if (ms !== null && ms > 0 && ms <= soonLim && !p.shared && !p.is_free && !(N(p.trial_hours) > 0) && !(p.real_device && p.real_test)) {
          expiring.push({ id: p.id, kind: "cp", name: p.name || "Cloud Phone", iso: p.expires_at, ms });
        }
      } else if (p.status === "expired") {
        expired++;
      }
    });
    pcs.forEach(x => {
      const pc = O(x.pc);
      const ms = leftMs(x.until);
      if (x.state === "active") {
        if (pc.online) running++;
        if (ms !== null && ms > 0 && ms <= soonLim) expiring.push({ id: pc.id, kind: "pc", name: x.label || pc.name || "VPS GPU", iso: x.until, ms });
        else if (ms !== null && ms <= 0) expired++;
      }
    });
    vms.forEach(v => {
      const ms = leftMs(v.until);
      if (v.expired || (ms !== null && ms <= 0)) expired++;
      else {
        if (v.status === "running" || v.online) running++;
        if (ms !== null && ms > 0 && ms <= soonLim) expiring.push({ id: String(v.id), kind: "vm", name: v.label || v.name || "VPS NVMe", iso: v.until, ms });
      }
    });
    expiring.sort((a, b) => a.ms - b.ms);
    return { running, expiring, expired };
  }

  function renderHome() {
    const box = $("cba-p-home");
    if (!box) return;
    const p = S.profile || {};
    const uname = p.username || (S.email ? S.email.split("@")[0] : L("bạn", "there"));
    const st = gatherMachines();
    const site = S.site || DEF_SITE;
    const en = LANG === "en";

    let html = "";
    // Promo ticker (SHOP only)
    if (SHOP && S.promoPub && S.promoPub.ticker) {
      const tk = typeof S.promoPub.ticker === "string" ? S.promoPub.ticker : (en && S.promoPub.ticker.en ? S.promoPub.ticker.en : (S.promoPub.ticker.vi || S.promoPub.ticker.text || ""));
      if (tk) html += `<div class="cba-ticker">📢 ${esc(tk)}</div>`;
    }

    // Greeting + balance card
    html += `<div class="cba-card cba-hero">
      <div class="cba-muted">${esc(L("Xin chào", "Hello"))}, <b>${esc(uname)}</b></div>
      ${SHOP ? `<div class="cba-hero-amt cba-bal-live">${esc(vnd(p.balance))}</div>
        <div class="cba-row">
          <button type="button" class="cba-btn white sm" data-hact="topup">💳 ${esc(L("Nạp tiền", "Top up"))}</button>
          <button type="button" class="cba-btn ghost sm" style="background:rgba(255,255,255,.16);border-color:rgba(255,255,255,.35);color:#fff" data-hact="rent">🛒 ${esc(L("Thuê máy", "Rent"))}</button>
        </div>` : `<div style="font-size:18px;font-weight:800;margin-top:6px">CloudBlue</div>`}
    </div>`;

    // Machine counts
    html += `<div class="cba-stats">
      <div class="cba-stat ok" data-hact="mine"><b>${st.running}</b><small>${esc(L("Đang chạy", "Running"))}</small></div>
      <div class="cba-stat warn" data-hact="mine"><b>${st.expiring.length}</b><small>${esc(L("Sắp hết hạn", "Expiring ≤48h"))}</small></div>
      <div class="cba-stat bad" data-hact="mine"><b>${st.expired}</b><small>${esc(L("Hết hạn", "Expired"))}</small></div>
    </div>`;

    // Expiring <= 48h list
    if (st.expiring.length) {
      html += `<div class="cba-sec">⏰ ${esc(L("Sắp hết hạn (≤ 48 giờ)", "Expiring soon (≤ 48h)"))}</div><div class="cba-card"><div class="cba-list">`
        + st.expiring.map(x => `<div class="cba-item">
          <div class="cba-item-l"><b>${esc(x.name)}</b><small style="color:var(--warn)">⏳ ${esc(leftTxt(x.iso))}</small></div>
          ${SHOP ? `<button type="button" class="cba-btn sm" data-hrenew="${esc(x.id)}" data-hkind="${esc(x.kind)}">${esc(L("Gia hạn", "Renew"))}</button>` : ""}
        </div>`).join("") + "</div></div>";
    }

    // Blue points card (SHOP only)
    if (SHOP && S.blue && S.blue.on) {
      const doneToday = !!S.blue.today;
      html += `<div class="cba-card">
        <div class="cba-row">
          <div>
            <b>💎 ${esc(fmtNum(S.blue.blue))} Blue</b>
            <div class="cba-muted">${esc(S.blue.can_use ? L("1 Blue = 1đ khi thuê / gia hạn máy", "1 Blue = 1đ on rentals & renewals") : L("Nạp tiền lần đầu để dùng điểm Blue", "Top up once to unlock Blue points"))}</div>
          </div>
          <button type="button" class="cba-btn sm${doneToday ? " ghost" : ""}" id="cba-blue-in" data-hact="checkin"${doneToday ? " disabled" : ""}>${esc(doneToday ? L("✓ Đã điểm danh", "✓ Checked in") : L("Điểm danh", "Check in"))}</button>
        </div>
      </div>`;
    }

    // Enter code box
    html += `<div class="cba-card">
      <b style="display:block;margin-bottom:4px">🔑 ${esc(L("Nhập mã nhận máy", "Enter machine code"))}</b>
      <div class="cba-muted" style="margin-bottom:8px">${esc(SHOP
        ? L("Mã chia sẻ / chuyển nhượng ĐT (8 ký tự), VPS (V + 8 ký tự), hoặc mã tặng máy.", "Share/transfer code for phone (8 chars), VPS (V + 8 chars), or gift code.")
        : L("Nhập mã chia sẻ / chuyển nhượng ĐT (8 ký tự) hoặc VPS (V + 8 ký tự).", "Enter a share/transfer code for phone (8 chars) or VPS (V + 8 chars)."))}</div>
      <div class="cba-inrow">
        <input type="text" class="cba-in" id="cba-code-in" maxlength="32" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="${esc(L("Dán hoặc nhập mã…", "Paste or enter code…"))}">
        <button type="button" class="cba-btn" id="cba-code-go" data-hact="claim">${esc(L("Nhận", "Claim"))}</button>
      </div>
      <div class="cba-err" id="cba-code-err"></div>
    </div>`;

    // Notice & n1..n3
    const nTitle = en && site.notice_title_en ? site.notice_title_en : site.notice_title;
    const nBody = en && site.notice_body_en ? site.notice_body_en : site.notice_body;
    const notes = [1, 2, 3].map(i => (en && site["n" + i + "_en"]) ? site["n" + i + "_en"] : site["n" + i]).filter(Boolean);
    if ((site.notice_on && (nTitle || nBody)) || notes.length) {
      html += `<div class="cba-notice">
        ${site.notice_on && (nTitle || nBody) ? `<b>📢 ${esc(nTitle || L("Thông báo", "Notice"))}</b><div class="cba-muted" style="margin-bottom:${notes.length ? "8px" : "0"}">${esc(nBody || "")}</div>` : ""}
        ${notes.map(t => `<div class="cba-muted" style="margin-top:4px">• ${esc(t)}</div>`).join("")}
      </div>`;
    }

    // Support links
    const sups = [];
    const zl = site.joinZl || site.linkZl || site.zalo;
    if (zl) sups.push({ lb: "💬 Zalo", href: /^https?:\/\//i.test(zl) ? zl : "https://zalo.me/" + zl.replace(/^\+?/, "") });
    if (site.linkTg) sups.push({ lb: "✈ Telegram", href: site.linkTg });
    const dc = site.joinDc || site.linkDc;
    if (dc) sups.push({ lb: "🎮 Discord", href: dc });
    if (sups.length) {
      html += `<div class="cba-sec">💬 ${esc(L("Hỗ trợ", "Support"))}</div>
        <div class="cba-chips">${sups.map(x => `<a class="cba-btn ghost sm" href="${esc(x.href)}" target="_blank" rel="noopener">${esc(x.lb)}</a>`).join("")}</div>`;
    }

    box.innerHTML = html;
  }

  async function onHomeClick(e) {
    const ren = e.target.closest("[data-hrenew]");
    if (ren) return openRenew(ren.dataset.hrenew, ren.dataset.hkind || "cp");
    const act = e.target.closest("[data-hact]");
    if (!act) return;
    const k = act.dataset.hact;
    if (k === "topup") return openTab("topup");
    if (k === "rent") return openTab("rent");
    if (k === "mine") return openTab("mine");
    if (k === "checkin") {
      return runBusy(act, async () => {
        const r = await rpc("blue_checkin");
        if (r.error) return toast(fmtErr(r.error), null, 5000);
        const d = O(r.data);
        toast(L(`💎 Điểm danh thành công +${fmtNum(d.got || 0)} Blue` + (N(d.bonus) > 0 ? ` (+${fmtNum(d.bonus)} thưởng chuỗi)` : ""), `💎 Checked in +${fmtNum(d.got || 0)} Blue`));
        await loadBlue(true);
        renderHome();
      });
    }
    if (k === "claim") {
      const inp = $("cba-code-in"), errEl = $("cba-code-err");
      if (errEl) errEl.textContent = "";
      const code = normCode(inp && inp.value);
      if (code.length < 4) {
        if (errEl) errEl.textContent = L("Hãy nhập mã hợp lệ.", "Please enter a valid code.");
        return;
      }
      return runBusy(act, async () => {
        let r;
        if (code.length === 9 && code.charAt(0) === "V") {
          r = await rpc("pc_share_claim", { p_code: code });
          if (r.error) { if (errEl) errEl.textContent = fmtErr(r.error); return; }
          if (r.data && r.data.ok === false) { if (errEl) errEl.textContent = fmtErr(r.data.err || "BAD_CODE"); return; }
          toast(L(`✓ Đã nhận VPS "${(r.data && r.data.name) || ""}"`, `✓ Claimed VPS "${(r.data && r.data.name) || ""}"`));
        } else if (code.length === 8) {
          r = await rpc("cp_share_claim", { p_code: code });
          if (r.error) { if (errEl) errEl.textContent = fmtErr(r.error); return; }
          toast(L(`✓ Đã nhận máy "${(r.data && r.data.name) || ""}"`, `✓ Claimed phone "${(r.data && r.data.name) || ""}"`));
        } else {
          if (!SHOP) {
            if (errEl) errEl.textContent = L("Mã chia sẻ gồm 8 ký tự (ĐT) hoặc V + 8 ký tự (VPS).", "Share codes are 8 characters (phone) or V + 8 (VPS).");
            return;
          }
          r = await rpc("promo_redeem_gift", { p_code: code });
          if (r.error) { if (errEl) errEl.textContent = fmtErr(r.error); return; }
          if (r.data && r.data.ok === false) { if (errEl) errEl.textContent = fmtErr(r.data.err || "PROMO_INVALID"); return; }
          const g = O(r.data);
          toast(L(`🎁 Nhận máy tặng thành công (Android ${g.android || ""} · ${g.ram || ""}GB · ${g.days || ""} ngày)`, `🎁 Gift phone claimed!`));
        }
        if (inp) inp.value = "";
        await refreshMachinesKeepScroll();
        openTab("mine");
      });
    }
  }

  /* ==========================================================================
     3.2 QUẢN LÝ MÁY (manage / renew / upgrade / fps / rename / share / switch / disk / cancel)
     ========================================================================== */
  function findCp(id) { return A(WALL && WALL.rows).find(x => x && x.id === id) || null; }
  function findPc(id) { return A(WALL && WALL.vps).find(x => x && x.pc && x.pc.id === id) || null; }
  function findVm(id) { return A(WALL && WALL.vm).find(x => x && String(x.id) === String(id)) || null; }

  function canRenewCp(p) {
    if (!SHOP || !p || p.shared || p.is_free || N(p.trial_hours) > 0 || (p.real_device && p.real_test)) return false;
    const locked = p.locked && (!p.locked_until || Date.parse(p.locked_until) > Date.now());
    if (locked) return false;
    if (p.status === "active") return true;
    if (p.status === "expired") {
      const gm = cpGraceMin();
      if (gm <= 0) return false;
      const exp = Date.parse(p.expires_at || "");
      return !Number.isFinite(exp) || (exp + gm * 60000 > Date.now());
    }
    return false;
  }
  window._cbaCanRenewCp = canRenewCp;

  async function openManage(id, kind) {
    kind = kind || "cp";
    await loadConfig(false);
    if (kind === "pc") return openManagePc(id);
    if (kind === "vm") return openManageVm(id);

    const p = findCp(id);
    if (!p) return toast(L("Không tìm thấy máy.", "Machine not found."));
    const locked = p.locked && (!p.locked_until || Date.parse(p.locked_until) > Date.now());
    const active = p.status === "active" && !locked;
    const real = !!p.real_device;
    const canShare = !p.shared && !locked && (p.status === "active" || p.status === "pending") && (SHOP || S.site.play_share === true);
    const canCancel = !p.shared && (p.status === "active" || p.status === "expired" || p.status === "error");

    const meta = `Android ${esc(p.android || "9")} · ${esc(p.ram)}GB · ${esc(p.cpu)} ${esc(L("nhân", "cores"))} · ${esc(p.fps || 30)} FPS`;
    const expStr = p.expires_at ? `⏳ ${esc(leftTxt(p.expires_at))} (${esc(fmtDate(p.expires_at))})` : "";

    let rows = "";
    if (p.shared) {
      rows += `<button type="button" class="cba-mbtn bad" data-mg="leave"><span>🚪 ${esc(L("Rời máy được chia sẻ", "Leave shared phone"))}</span><span class="cba-arr">›</span></button>`;
    } else {
      if (canRenewCp(p)) rows += `<button type="button" class="cba-mbtn" data-mg="renew"><span>⏳ ${esc(L("Gia hạn máy", "Renew phone"))}</span><span class="cba-arr">›</span></button>`;
      if (SHOP && active && !real && !p.is_free) rows += `<button type="button" class="cba-mbtn" data-mg="upgrade"><span>⬆ ${esc(L("Nâng cấp RAM / CPU", "Upgrade RAM / CPU"))}</span><span class="cba-arr">›</span></button>`;
      if (active && !real) rows += `<button type="button" class="cba-mbtn" data-mg="fps"><span>🎞 ${esc(L("Tốc độ khung hình (FPS)", "Frame rate (FPS)"))}</span><span class="cba-arr">›</span></button>`;
      rows += `<button type="button" class="cba-mbtn" data-mg="rename"><span>✏️ ${esc(L("Đổi tên máy", "Rename phone"))}</span><span class="cba-arr">›</span></button>`;
      if (canShare) rows += `<button type="button" class="cba-mbtn" data-mg="share"><span>👥 ${esc(L("Chia sẻ / Chuyển nhượng", "Share / Transfer"))}</span><span class="cba-arr">›</span></button>`;
      if (active && !real && !p.is_free) rows += `<button type="button" class="cba-mbtn" data-mg="switch"><span>🤖 ${esc(L("Đổi Android / Đổi máy chủ", "Switch Android / Server"))}</span><span class="cba-arr">›</span></button>`;
      if (cpDiskAllowed(p)) rows += `<button type="button" class="cba-mbtn" data-mg="disk"><span>💾 ${esc(L("Mua thêm bộ nhớ", "Buy extra storage"))}</span><span class="cba-arr">›</span></button>`;
      if (canCancel) rows += `<button type="button" class="cba-mbtn bad" data-mg="cancel"><span>🗑 ${esc(L("Huỷ máy", "Cancel phone"))}</span><span class="cba-arr">›</span></button>`;
    }

    const body = openSheet(p.name || L("Quản lý máy", "Manage phone"),
      `<div class="cba-card" style="margin-bottom:12px">
        <b>${esc(p.name || "Phone")}</b>${real ? ` <span class="cba-muted">(${esc(L("Máy thật", "Real phone"))})</span>` : ""}
        <div class="cba-muted" style="margin-top:3px">${meta}</div>
        ${expStr ? `<div class="cba-muted" style="margin-top:3px">${expStr}</div>` : ""}
        <div class="cba-muted" style="margin-top:3px">${esc(L("Trạng thái", "Status"))}: <b>${esc(p.status)}</b></div>
      </div>${rows}`);

    body.addEventListener("click", async e => {
      const b = e.target.closest("[data-mg]");
      if (!b) return;
      const a = b.dataset.mg;
      if (a === "renew") openRenew(id, "cp");
      else if (a === "upgrade") openUpgrade(id);
      else if (a === "fps") openFpsSheet(p);
      else if (a === "rename") openRenameSheet("cp", p.id, p.name || "");
      else if (a === "share") openShareSheet("cp", p.id, p.name || "");
      else if (a === "switch") openSwitchSheet(p);
      else if (a === "disk") openDiskSheet(p);
      else if (a === "cancel") openCancelSheet("cp", p.id, p.name || "");
      else if (a === "leave") {
        await runBusy(b, async () => {
          const r = await rpc("cp_share_revoke", { p_id: p.share_id || p.id });
          if (r.error) return toast(fmtErr(r.error), null, 5000);
          toast(L("Đã rời máy chia sẻ.", "Left shared phone."));
          closeSheet();
          await refreshMachinesKeepScroll();
        });
      }
    });
  }

  /* ---- Gia hạn (Cloud Phone / Real Phone / VPS GPU / VPS NVMe) ---- */
  async function openRenew(id, kind) {
    if (!SHOP) return;
    kind = kind || "cp";
    await Promise.all([loadConfig(false), loadProfile(true), loadBlue(false)]);
    if (kind === "pc") return openRenewPc(id);
    if (kind === "vm") return openRenewVm(id);

    let p = findCp(id);
    if (!p && id) {
      const q = await timedOp(sb.from("cloud_phones").select("id,name,android,ram,cpu,status,expires_at,locked,locked_until,real_device,real_model,is_free,trial_hours,disk_gb,paid_ram,paid_cpu,real_test,disk_extra").eq("id", id).maybeSingle(), 12000);
      if (q && !q.error && q.data) p = q.data;
    }
    if (!p) return toast(L("Không tìm thấy máy.", "Phone not found."));
    if (p.real_device && (p.real_test || N(p.trial_hours) > 0)) return toast(fmtErr("REAL_TEST_NO_RENEW"), null, 5000);
    if (!canRenewCp(p)) return toast(L("Máy này hiện không thể gia hạn.", "This phone cannot be renewed right now."), null, 5000);
    if (p.real_device) return openRenewReal(p);

    const maxD = Math.max(1, Math.floor(N(S.pricing.max_days) || 90));
    const chips = [7, 15, 30, 60, 90].filter(d => d <= maxD);
    // M2 · idx:11474 + Android MainActivity:1471: tính theo ram/cpu ĐANG CHẠY
    const pRam = N(p.ram);
    const pCpu = N(p.cpu);
    const rawPerDay = cpPerDay(N(p.ram), N(p.cpu));
    const perDay = cv(cpPerDay(N(p.ram), N(p.cpu)));
    let days = Math.min(30, maxD);
    let promoCode = "", promoRes = null, promoKey = "", useBlue = false;
    const rnKey = () => JSON.stringify([promoCode, "cp_renew", p.id, days]);

    const body = openSheet(L("Gia hạn máy", "Renew phone"), "");
    function draw() {
      const okD = days >= 1 && days <= maxD;
      const baseCost = okD ? cv(rawPerDay * days) : 0;
      const salePct = okD ? xsRnPct("cp") : 0;
      const saleCost = okD ? xsRn(baseCost, "cp") : 0;
      const saleSaved = Math.max(0, baseCost - saleCost);
      const afterPromo = (promoRes && promoRes.ok && promoRes.kind === "discount" && promoRes.use_promo && promoRes.price != null) ? N(promoRes.price) : saleCost;
      const disc = Math.max(0, saleCost - afterPromo);
      const blueUsed = blueCalc(afterPromo, useBlue);
      const pay = Math.max(0, afterPromo - blueUsed);
      const bal = N(S.profile && S.profile.balance);
      const balAfter = bal - pay;
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">📱 <b>${esc(p.name || "Phone")}</b> · ${esc(pRam)}GB · ${esc(pCpu)} ${esc(L("nhân", "cores"))} · ${xsRnPriceHtml(perDay, "cp")}/${esc(L("ngày", "day"))}</div>
        <div class="cba-chips">${chips.map(d => `<button type="button" class="cba-chip${d === days ? " on" : ""}" data-rd="${d}">${d} ${esc(L("ngày", "days"))}</button>`).join("")}</div>
        <input type="number" inputmode="numeric" min="1" max="${maxD}" class="cba-in" id="cba-rn-days" value="${days}" placeholder="${esc(L("Số ngày (1–" + maxD + ")", "Days (1–" + maxD + ")"))}">
        <div class="cba-inrow" style="margin-top:10px">
          <input type="text" class="cba-in" id="cba-rn-promo" maxlength="40" value="${esc(promoCode)}" placeholder="${esc(L("Mã giảm giá (nếu có)", "Promo code (optional)"))}">
          <button type="button" class="cba-btn ghost" id="cba-rn-pbtn">${esc(L("Áp dụng", "Apply"))}</button>
        </div>
        <div id="cba-rn-pmsg" class="${promoRes ? (promoRes.ok ? "cba-ok" : "cba-err") : "cba-muted"}" style="min-height:0">${promoRes ? (promoRes.ok ? esc(L("✓ Giảm ", "✓ Discount ") + vnd(disc)) : esc(fmtErr(promoRes.err || "PROMO_INVALID"))) : ""}</div>
        ${S.blue && S.blue.on && S.blue.can_use && N(S.blue.blue) > 0 ? `<label class="cba-row" style="margin-top:10px;padding:10px;border-radius:12px;background:var(--card2)">
          <span>💎 ${esc(L("Dùng điểm Blue", "Use Blue points"))} (${esc(fmtNum(S.blue.blue))})</span>
          <input type="checkbox" class="tg" id="cba-rn-blue"${useBlue ? " checked" : ""}>
        </label>` : ""}
        <div class="cba-card" style="margin-top:10px">
          <div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(baseCost))}</span></div>
          ${xsSaleRow(saleSaved, salePct)}
          ${disc > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá", "Discount"))}</span><span style="color:var(--ok)">−${esc(vnd(disc))}</span></div>` : ""}
          ${blueUsed > 0 ? `<div class="cba-sum"><span>💎 Blue</span><span style="color:var(--ok)">−${esc(vnd(blueUsed))}</span></div>` : ""}
          <div class="cba-sum"><span>${esc(L("Thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
          <div class="cba-sum"><span>${esc(L("Số dư sau khi trả", "Balance after"))}</span><span style="color:${balAfter < 0 ? "var(--bad)" : "var(--ok)"}">${esc(vnd(balAfter))}</span></div>
        </div>
        <div class="cba-err" id="cba-rn-err">${!okD ? esc(L("Số ngày từ 1 đến " + maxD, "Days 1–" + maxD)) : ""}</div>
        ${missing > 0 && okD
          ? `<button type="button" class="cba-btn warn wide" id="cba-rn-top" data-top="${topNeed}">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-rn-go"${!okD ? " disabled" : ""}>${esc(L("Xác nhận gia hạn +" + days + " ngày", "Confirm renew +" + days + " days"))}</button>`}`;

      body.querySelectorAll("[data-rd]").forEach(b => b.addEventListener("click", () => {
        days = +b.dataset.rd; promoRes = null; promoKey = ""; draw();
      }));
      const din = $("cba-rn-days");
      if (din) din.addEventListener("change", () => {
        const v = Math.floor(+din.value || 0);
        if (v >= 1 && v <= maxD) { days = v; promoRes = null; promoKey = ""; draw(); }
      });
      const pin = $("cba-rn-promo");
      if (pin) pin.addEventListener("input", () => {
        const had = !!promoRes;
        promoCode = normCode(pin.value);
        promoRes = null;
        promoKey = "";
        if (had) { const pos = pin.selectionStart; draw(); restoreInputFocus("cba-rn-promo", pos); }
      });
      const pb = $("cba-rn-pbtn");
      if (pb) pb.addEventListener("click", () => runBusy(pb, async () => {
        promoCode = normCode($("cba-rn-promo").value);
        if (!promoCode) { promoRes = null; promoKey = ""; draw(); return; }
        const r = await rpc("promo_check", { p_code: promoCode, p_scope: "cp_renew", p_phone: p.id, p_days: days });
        promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        promoKey = rnKey();
        draw();
      }));
      const bl = $("cba-rn-blue");
      if (bl) bl.addEventListener("change", () => { useBlue = bl.checked; draw(); });
      const tb = $("cba-rn-top");
      if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-rn-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const err = $("cba-rn-err"); if (err) err.textContent = "";
        const pm = await ensurePromo({
          inpId: "cba-rn-promo", code: promoCode, res: promoRes, key: promoKey, curKey: rnKey(),
          rpcName: "promo_check", args: { p_scope: "cp_renew", p_phone: p.id, p_days: days },
          setCode: c => { promoCode = c; }, setRes: (res, k) => { promoRes = res; promoKey = k; },
          redraw: draw, errId: "cba-rn-err"
        });
        if (!pm.ok) return;
        const ap = (pm.res && pm.res.ok && pm.res.kind === "discount" && pm.res.use_promo && pm.res.price != null) ? N(pm.res.price) : saleCost;
        const bu = blueCalc(ap, useBlue);
        const r = await rpc("cloudphone_renew", Object.assign({ p_id: p.id, p_days: days },
          pm.useCode ? { p_promo: pm.useCode } : {},
          bu > 0 ? { p_blue: true } : {}));
        if (r.error) { const el = $("cba-rn-err"); if (el) el.textContent = fmtErr(r.error); return; }
        toast(L(`✓ Đã gia hạn +${days} ngày.`, `✓ Renewed +${days} days.`));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  async function openRenewReal(p) {
    if (p.real_test || N(p.trial_hours) > 0) return toast(fmtErr("REAL_TEST_NO_RENEW"), null, 5000);
    const body = openSheet(L("Gia hạn máy thật", "Renew real phone"), skelHtml());
    await loadRealCatalog(false);
    const md = A(S.realCat && S.realCat.models).find(m => m && m.id === p.real_model) || null;
    if (!md || !dpEffDay(md)) { body.innerHTML = `<div class="cba-err">${esc(fmtErr("REAL_NO_PRICE"))}</div>`; return; }
    const maxD = Math.max(1, Math.min(90, N(S.realCat && S.realCat.max_days) || 90));
    const cfg = dpActive();
    const chips = (cfg && cfg.chips && cfg.chips.length ? cfg.chips : [7, 15, 30, 60]).filter(d => d <= maxD && !dpPrice(md, d, cfg).err);
    let days = chips.indexOf(30) >= 0 ? 30 : (chips[0] || 7);
    let promoCode = "", promoRes = null, promoKey = "", useBlue = false;
    const rrKey = () => JSON.stringify([promoCode, "cp_renew", p.id, days]);

    function draw() {
      const u = dpPrice(md, days, cfg);
      const okD = days >= 1 && days <= maxD && !u.err;
      const baseCost = okD ? cv(u.total) : 0;
      const salePct = okD ? xsRnPct("real") : 0;
      const saleCost = okD ? xsRn(baseCost, "real") : 0;
      const saleSaved = Math.max(0, baseCost - saleCost);
      const afterPromo = (promoRes && promoRes.ok && promoRes.kind === "discount" && promoRes.use_promo && promoRes.price != null) ? N(promoRes.price) : saleCost;
      const disc = Math.max(0, saleCost - afterPromo);
      const blueUsed = blueCalc(afterPromo, useBlue);
      const pay = Math.max(0, afterPromo - blueUsed);
      const bal = N(S.profile && S.profile.balance);
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">📲 <b>${esc(p.name || md.name)}</b> · ${esc(md.name || "")}</div>
        <div class="cba-chips">${chips.map(d => `<button type="button" class="cba-chip${d === days ? " on" : ""}" data-rrd="${d}">${d} ${esc(L("ngày", "days"))}</button>`).join("")}</div>
        <input type="number" inputmode="numeric" min="1" max="${maxD}" class="cba-in" id="cba-rr-days" value="${days}">
        <div class="cba-inrow" style="margin-top:10px">
          <input type="text" class="cba-in" id="cba-rr-promo" maxlength="40" value="${esc(promoCode)}" placeholder="${esc(L("Mã giảm giá", "Promo code"))}">
          <button type="button" class="cba-btn ghost" id="cba-rr-pbtn">${esc(L("Áp dụng", "Apply"))}</button>
        </div>
        <div class="${promoRes ? (promoRes.ok ? "cba-ok" : "cba-err") : "cba-muted"}" style="min-height:0">${promoRes ? (promoRes.ok ? esc(L("✓ Giảm ", "✓ Discount ") + vnd(disc)) : esc(fmtErr(promoRes.err || "PROMO_INVALID"))) : ""}</div>
        ${S.blue && S.blue.on && S.blue.can_use && N(S.blue.blue) > 0 ? `<label class="cba-row" style="margin-top:10px;padding:10px;border-radius:12px;background:var(--card2)">
          <span>💎 ${esc(L("Dùng điểm Blue", "Use Blue points"))}</span><input type="checkbox" class="tg" id="cba-rr-blue"${useBlue ? " checked" : ""}>
        </label>` : ""}
        <div class="cba-card" style="margin-top:10px">
          ${(saleSaved > 0 || disc > 0) ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(baseCost))}</span></div>` : ""}
          ${xsSaleRow(saleSaved, salePct)}
          ${disc > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá", "Discount"))}</span><span style="color:var(--ok)">−${esc(vnd(disc))}</span></div>` : ""}
          ${blueUsed > 0 ? `<div class="cba-sum"><span>💎 Blue</span><span style="color:var(--ok)">−${esc(vnd(blueUsed))}</span></div>` : ""}
          <div class="cba-sum"><span>${esc(L("Thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
          <div class="cba-sum"><span>${esc(L("Số dư sau khi trả", "Balance after"))}</span><span style="color:${bal - pay < 0 ? "var(--bad)" : "var(--ok)"}">${esc(vnd(bal - pay))}</span></div>
        </div>
        <div class="cba-err" id="cba-rr-err">${u.err ? esc(u.err) : ""}</div>
        ${missing > 0 && okD
          ? `<button type="button" class="cba-btn warn wide" id="cba-rr-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-rr-go"${!okD ? " disabled" : ""}>${esc(L("Gia hạn +" + days + " ngày", "Renew +" + days + " days"))}</button>`}`;

      body.querySelectorAll("[data-rrd]").forEach(b => b.addEventListener("click", () => { days = +b.dataset.rrd; promoRes = null; promoKey = ""; draw(); }));
      const din = $("cba-rr-days");
      if (din) din.addEventListener("change", () => { const v = Math.floor(+din.value || 0); if (v >= 1 && v <= maxD) { days = v; promoRes = null; promoKey = ""; draw(); } });
      const pin = $("cba-rr-promo");
      if (pin) pin.addEventListener("input", () => {
        const had = !!promoRes;
        promoCode = normCode(pin.value);
        promoRes = null;
        promoKey = "";
        if (had) { const pos = pin.selectionStart; draw(); restoreInputFocus("cba-rr-promo", pos); }
      });
      const pb = $("cba-rr-pbtn");
      if (pb) pb.addEventListener("click", () => runBusy(pb, async () => {
        promoCode = normCode($("cba-rr-promo").value);
        if (!promoCode) { promoRes = null; promoKey = ""; draw(); return; }
        const r = await rpc("realphone_promo_check", { p_code: promoCode, p_scope: "cp_renew", p_phone: p.id, p_days: days });
        promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        promoKey = rrKey();
        draw();
      }));
      const bl = $("cba-rr-blue");
      if (bl) bl.addEventListener("change", () => { useBlue = bl.checked; draw(); });
      const tb = $("cba-rr-top");
      if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-rr-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const err = $("cba-rr-err"); if (err) err.textContent = "";
        const pm = await ensurePromo({
          inpId: "cba-rr-promo", code: promoCode, res: promoRes, key: promoKey, curKey: rrKey(),
          rpcName: "realphone_promo_check", args: { p_scope: "cp_renew", p_phone: p.id, p_days: days },
          setCode: c => { promoCode = c; }, setRes: (res, k) => { promoRes = res; promoKey = k; },
          redraw: draw, errId: "cba-rr-err"
        });
        if (!pm.ok) return;
        const ap = (pm.res && pm.res.ok && pm.res.kind === "discount" && pm.res.use_promo && pm.res.price != null) ? N(pm.res.price) : saleCost;
        const bu = blueCalc(ap, useBlue);
        const r = await rpc("realphone_renew", Object.assign({ p_id: p.id, p_days: days },
          pm.useCode ? { p_promo: pm.useCode } : {},
          bu > 0 ? { p_blue: true } : {}));
        if (r.error) { const el = $("cba-rr-err"); if (el) el.textContent = fmtErr(r.error); return; }
        toast(L(`✓ Đã gia hạn máy thật +${days} ngày.`, `✓ Renewed real phone +${days} days.`));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Nâng cấp RAM/CPU (Cloud Phone) ---- */
  async function openUpgrade(id) {
    if (!SHOP) return;
    await Promise.all([loadConfig(false), loadProfile(true)]);
    const p = findCp(id);
    if (!p) return toast(L("Không tìm thấy máy.", "Phone not found."));
    if (p.real_device || p.is_free || p.shared || p.status !== "active") {
      return toast(L("Máy này không hỗ trợ nâng cấp.", "This phone cannot be upgraded."));
    }
    const lim = cpAndLim(p.android || "9");
    const R0 = N(p.ram), C0 = N(p.cpu);
    const rams = Array.from(new Set([2, 3, 4, 6, 8, 10, 12, 16, lim.ram])).filter(v => v > R0 && v <= lim.ram).sort((a, b) => a - b);
    const cpus = Array.from(new Set([2, 3, 4, 6, 8, 10, 12, 16, lim.cpu])).filter(v => v > C0 && v <= lim.cpu).sort((a, b) => a - b);
    let nr = R0, nc = C0, quote = 0, quoteBusy = false, quoteErr = "", quoteSeq = 0, promoCode = "", promoRes = null, promoKey = "";
    const upKey = () => JSON.stringify([promoCode, "cp_upgrade", p.id, nr, nc]);

    const body = openSheet(L("Nâng cấp RAM / CPU", "Upgrade RAM / CPU"), "");
    // Fallback idx:15916 nếu cloudphone_upgrade_quote chưa có trên SQL
    // Lưu ý v128: cloudphone_upgrade_quote trên máy chủ trả số ĐÃ giảm — chỉ nhánh dự phòng mới nhân xsRn
    function fallbackBase() {
      const left = Math.max(0, (Date.parse(p.expires_at || "") - Date.now()) / 864e5);
      const raw = ((nr - R0) * N(S.pricing.price_ram_gb_day) + (nc - C0) * N(S.pricing.price_cpu_day)) * left;
      return Math.ceil(Math.round(raw) * (100 - ctvPct()) / 100);
    }
    function fallbackQuote() {
      return xsRn(fallbackBase(), "cp");
    }
    async function fetchQuote() {
      quoteErr = "";
      if (nr === R0 && nc === C0) { quote = 0; quoteBusy = false; draw(); return; }
      const qr = nr, qc = nc, seq = ++quoteSeq;
      quoteBusy = true; draw();
      const r = await rpc("cloudphone_upgrade_quote", { p_id: p.id, p_ram: qr, p_cpu: qc });
      if (seq !== quoteSeq || qr !== nr || qc !== nc) return;
      quoteBusy = false;
      if (r.error) {
        if (/Could not find the function|PGRST202|does not exist/i.test(String(r.error.message || ""))) {
          quote = fallbackQuote();
        } else {
          quote = 0;
          quoteErr = fmtErr(r.error);
        }
      } else {
        quote = typeof r.data === "number" ? r.data : N(O(r.data).price || r.data);
      }
      draw();
    }

    function draw() {
      const same = nr === R0 && nc === C0;
      const salePct = (!same && !quoteErr) ? xsRnPct("cp") : 0;
      const baseQuote = (salePct > 0 && !same && !quoteErr && !quoteBusy) ? fallbackBase() : quote;
      const saleSaved = (salePct > 0 && !quoteBusy && baseQuote > quote) ? (baseQuote - quote) : 0;
      const pay = (!same && !quoteErr && promoRes && promoRes.ok && promoRes.kind === "discount" && promoRes.use_promo && promoRes.price != null) ? N(promoRes.price) : quote;
      const disc = Math.max(0, quote - pay);
      const bal = N(S.profile && S.profile.balance);
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">📱 <b>${esc(p.name)}</b> · ${esc(L("Hiện tại", "Current"))}: <b>${R0}GB · ${C0} ${esc(L("nhân", "cores"))}</b></div>
        <div class="cba-sec">RAM</div>
        <div class="cba-chips"><button type="button" class="cba-chip${nr === R0 ? " on" : ""}" data-ur="${R0}">${esc(L("Giữ", "Keep"))} ${R0}GB</button>${rams.map(v => `<button type="button" class="cba-chip${nr === v ? " on" : ""}" data-ur="${v}">${v}GB</button>`).join("")}</div>
        <div class="cba-sec">CPU</div>
        <div class="cba-chips"><button type="button" class="cba-chip${nc === C0 ? " on" : ""}" data-uc="${C0}">${esc(L("Giữ", "Keep"))} ${C0}</button>${cpus.map(v => `<button type="button" class="cba-chip${nc === v ? " on" : ""}" data-uc="${v}">${v} ${esc(L("nhân", "cores"))}</button>`).join("")}</div>
        <div class="cba-inrow" style="margin-top:8px">
          <input type="text" class="cba-in" id="cba-up-promo" maxlength="40" value="${esc(promoCode)}" placeholder="${esc(L("Mã giảm giá (nếu có)", "Promo code (optional)"))}">
          <button type="button" class="cba-btn ghost" id="cba-up-pbtn"${same ? " disabled" : ""}>${esc(L("Áp dụng", "Apply"))}</button>
        </div>
        <div class="${promoRes ? (promoRes.ok ? "cba-ok" : "cba-err") : "cba-muted"}" style="min-height:0">${promoRes ? (promoRes.ok ? esc(L("✓ Giảm ", "✓ Discount ") + vnd(disc)) : esc(fmtErr(promoRes.err || "PROMO_INVALID"))) : ""}</div>
        <div class="cba-card" style="margin-top:10px">
          ${(saleSaved > 0 || disc > 0) ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(saleSaved > 0 ? baseQuote : quote))}</span></div>` : ""}
          ${xsSaleRow(saleSaved, salePct)}
          ${disc > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá", "Discount"))}</span><span style="color:var(--ok)">−${esc(vnd(disc))}</span></div>` : ""}
          <div class="cba-sum"><span>${esc(L("Trả thêm cho hạn còn lại", "Upgrade cost"))}</span><b>${same || quoteErr ? "—" : quoteBusy ? "…" : (saleSaved > 0 && disc === 0 ? xsOldHtml(baseQuote, pay) : esc(vnd(pay)))}</b></div>
          <div class="cba-sum"><span>${esc(L("Số dư hiện tại", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
        </div>
        <div class="cba-warn-box">⚠️ ${esc(L("Máy sẽ tự khởi động lại khoảng 1–3 phút để áp dụng cấu hình mới (dữ liệu và app được giữ nguyên).", "The phone will restart (1–3 min) to apply the new config (data is kept)."))}</div>
        <div class="cba-err" id="cba-up-err">${esc(quoteErr)}</div>
        ${!same && !quoteErr && missing > 0 && !quoteBusy
          ? `<button type="button" class="cba-btn warn wide" id="cba-up-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-up-go"${same || quoteBusy || !!quoteErr ? " disabled" : ""}>⬆ ${esc(L("Xác nhận nâng cấp", "Confirm upgrade"))}</button>`}`;

      body.querySelectorAll("[data-ur]").forEach(b => b.addEventListener("click", () => { nr = +b.dataset.ur; promoRes = null; promoKey = ""; fetchQuote(); }));
      body.querySelectorAll("[data-uc]").forEach(b => b.addEventListener("click", () => { nc = +b.dataset.uc; promoRes = null; promoKey = ""; fetchQuote(); }));
      const pin = $("cba-up-promo");
      if (pin) pin.addEventListener("input", () => {
        const had = !!promoRes;
        promoCode = normCode(pin.value);
        promoRes = null;
        promoKey = "";
        if (had) { const pos = pin.selectionStart; draw(); restoreInputFocus("cba-up-promo", pos); }
      });
      const pb = $("cba-up-pbtn");
      if (pb) pb.addEventListener("click", () => runBusy(pb, async () => {
        promoCode = normCode($("cba-up-promo").value);
        if (!promoCode) { promoRes = null; promoKey = ""; draw(); return; }
        const r = await rpc("promo_check", { p_code: promoCode, p_scope: "cp_upgrade", p_phone: p.id, p_ram: nr, p_cpu: nc });
        promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        promoKey = upKey();
        draw();
      }));
      const tb = $("cba-up-top");
      if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-up-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const err = $("cba-up-err"); if (err) err.textContent = "";
        const pm = await ensurePromo({
          inpId: "cba-up-promo", code: promoCode, res: promoRes, key: promoKey, curKey: upKey(),
          rpcName: "promo_check", args: { p_scope: "cp_upgrade", p_phone: p.id, p_ram: nr, p_cpu: nc },
          setCode: c => { promoCode = c; }, setRes: (res, k) => { promoRes = res; promoKey = k; },
          redraw: draw, errId: "cba-up-err"
        });
        if (!pm.ok) return;
        const r = await rpc("cloudphone_upgrade", Object.assign({ p_id: p.id, p_ram: nr, p_cpu: nc },
          pm.useCode ? { p_promo: pm.useCode } : {}));
        if (r.error) { const el = $("cba-up-err"); if (el) el.textContent = fmtErr(r.error); return; }
        toast(L(`✓ Đã nâng cấp lên ${nr}GB · ${nc} nhân — máy đang khởi động lại.`, `✓ Upgraded to ${nr}GB · ${nc} cores — restarting.`));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Đổi FPS ---- */
  function openFpsSheet(p) {
    const minF = Math.max(10, N(S.pricing.min_fps) || 10);
    const maxF = Math.min(N(p.cpu) < 4 ? 60 : 120, N(S.pricing.max_fps) || 60);
    const opts = Array.from(new Set([30, 60].concat(CP_FPS_LIST))).filter(v => v >= minF && v <= maxF).sort((a, b) => a - b);
    let sel = N(p.fps) || 30;
    const body = openSheet(L("Tốc độ khung hình (FPS)", "Frame rate (FPS)"), "");
    function draw() {
      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">📱 <b>${esc(p.name)}</b> · ${esc(L("Hiện tại", "Current"))}: <b>${esc(p.fps || 30)} FPS</b>${N(p.cpu) < 4 ? " · " + esc(L("Dưới 4 nhân tối đa 60 FPS", "Under 4 cores max 60 FPS")) : ""}</div>
        <div class="cba-chips">${opts.map(v => `<button type="button" class="cba-chip${v === sel ? " on" : ""}" data-fps="${v}">${v} FPS</button>`).join("")}</div>
        <div class="cba-muted" style="margin:8px 0">${esc(L("Miễn phí, giữ nguyên dữ liệu. Android 12/15 sẽ khởi động lại 1 lần (~1–2 phút) để áp dụng.", "Free, data kept. Android 12/15 restarts once (~1–2 min) to apply."))}</div>
        <div class="cba-err" id="cba-fps-err"></div>
        <button type="button" class="cba-btn wide" id="cba-fps-go"${sel === (N(p.fps) || 30) ? " disabled" : ""}>${esc(L("Lưu " + sel + " FPS", "Save " + sel + " FPS"))}</button>`;
      body.querySelectorAll("[data-fps]").forEach(b => b.addEventListener("click", () => { sel = +b.dataset.fps; draw(); }));
      const gb = $("cba-fps-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const err = $("cba-fps-err"); err.textContent = "";
        // Dùng lại mfSet của play.html nếu đang ở màn điều khiển chính máy này với 30/60
        if (typeof P !== "undefined" && P && P.id === p.id && !P.stopped && (sel === 30 || sel === 60) && typeof mfSet === "function") {
          closeSheet();
          return mfSet(sel);
        }
        const r = await rpc("cloudphone_set_fps", { p_id: p.id, p_fps: sel });
        if (r.error) { err.textContent = typeof mfErr === "function" ? mfErr(r.error) : fmtErr(r.error); return; }
        if (r.data && r.data.reboot) {
          let host = cpAllowedHost(p.stream_url);
          if (!host) {
            const ep = await rpc("cloudphone_endpoint", { p_id: p.id });
            if (ep && ep.data && ep.data.stream && ep.data.stream.api) host = cpAllowedHost(ep.data.stream.api);
          }
          if (host && typeof apiAt === "function") {
            try { await apiAt(host, p.id + "/reboot"); } catch (e) {}
          }
          toast(L(`✓ Đã lưu ${sel} FPS — đang khởi động lại máy (1–2 phút).`, `✓ Saved ${sel} FPS — restarting phone (1–2 min).`));
        } else {
          toast(L(`✓ Đã đổi sang ${sel} FPS.`, `✓ Changed to ${sel} FPS.`));
        }
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Đổi tên (CP / PC / VM) ---- */
  function openRenameSheet(kind, id, current) {
    const maxLen = kind === "cp" ? 40 : 32;
    const body = openSheet(L("Đổi tên máy", "Rename machine"),
      `<input type="text" class="cba-in" id="cba-ren-in" maxlength="${maxLen}" value="${esc(current)}" placeholder="${esc(L("Nhập tên mới…", "Enter new name…"))}">
       <div class="cba-err" id="cba-ren-err"></div>
       <button type="button" class="cba-btn wide" id="cba-ren-go" style="margin-top:10px">💾 ${esc(L("Lưu tên", "Save name"))}</button>`);
    const inp = $("cba-ren-in"), btn = $("cba-ren-go");
    setTimeout(() => { try { inp.focus(); inp.select(); } catch (e) {} }, 60);
    btn.addEventListener("click", () => runBusy(btn, async () => {
      const err = $("cba-ren-err"); err.textContent = "";
      const name = String(inp.value || "").trim().slice(0, maxLen);
      let r;
      if (kind === "cp") {
        if (!name) { err.textContent = L("Hãy nhập tên máy.", "Please enter a name."); return; }
        r = await rpc("cloudphone_rename", { p_id: id, p_name: name });
      } else if (kind === "pc") {
        r = await rpc("pc_my_rename", { p_pc: id, p_name: name });
      } else {
        r = await rpc("vm_my_label", { p_id: N(id), p_label: name });
      }
      if (r.error) { err.textContent = fmtErr(r.error); return; }
      toast(L("✓ Đã đổi tên máy.", "✓ Renamed."));
      closeSheet();
      await refreshMachinesKeepScroll();
    }));
  }

  /* ---- Chia sẻ / Chuyển nhượng (CP & VPS GPU) ---- */
  async function openShareSheet(kind, id, name) {
    const isPc = kind === "pc";
    let selDays = 7, created = null, list = [];

    const body = openSheet("👥 " + L("Chia sẻ", "Share") + " · " + name, skelHtml());
    async function loadList() {
      const r = isPc ? await rpc("pc_share_list", { p_pc: id }) : await rpc("cp_share_list", { p_phone: id });
      list = (!r.error && Array.isArray(r.data)) ? r.data : [];
      draw();
    }
    function draw() {
      const opts = [[1, L("1 ngày", "1d")], [3, L("3 ngày", "3d")], [7, L("7 ngày", "7d")], [30, L("30 ngày", "30d")], [0, L("♾ Vĩnh viễn", "♾ Forever")]];
      body.innerHTML = `<div class="cba-card">
          <b>${esc(L("Chia sẻ dùng chung", "Share access"))}</b>
          <div class="cba-muted" style="margin:4px 0 8px">${esc(isPc ? (SHOP ? L("Tối đa 5 người dùng chung. Không thể gia hạn / huỷ / cài lại.", "Up to 5 shared users. Cannot renew/cancel/reinstall.") : L("Tối đa 5 người dùng chung. Không thể huỷ / cài lại.", "Up to 5 shared users. Cannot cancel/reinstall.")) : L("Người nhập mã điều khiển máy như bạn, thu hồi lúc nào cũng được.", "Whoever enters the code can control the phone; revoke anytime."))}</div>
          <div class="cba-chips">${opts.map(o => `<button type="button" class="cba-chip${o[0] === selDays ? " on" : ""}" data-shd="${o[0]}">${esc(o[1])}</button>`).join("")}</div>
          <button type="button" class="cba-btn wide" id="cba-sh-mk">${esc(L("Tạo mã chia sẻ", "Create share code"))}</button>
        </div>
        ${created ? `<div class="cba-card" style="border-color:var(--ok)">
          <div class="cba-muted">${esc(created.kind === "transfer" ? L("Mã chuyển nhượng:", "Transfer code:") : L("Mã chia sẻ mới:", "New share code:"))}</div>
          <div class="cba-copyrow" style="margin-top:6px"><b style="font-size:18px;letter-spacing:1px">${esc(created.code)}</b><button type="button" class="cba-btn sm" data-shcp="${esc(created.code)}">📋 ${esc(L("Copy", "Copy"))}</button></div>
          ${created.expires_at ? `<div class="cba-muted">⏳ ${esc(fmtDate(created.expires_at))}</div>` : `<div class="cba-muted">♾ ${esc(L("Không tự hết hạn", "Never expires"))}</div>`}
        </div>` : ""}
        <div class="cba-card">
          <b>🔁 ${esc(L("Chuyển nhượng máy", "Transfer ownership"))}</b>
          <div class="cba-warn-box">⚠️ ${esc(L("Người nhập mã chuyển nhượng sẽ trở thành chủ mới của máy — bạn sẽ MẤT máy này.", "Whoever enters the transfer code becomes the new owner — you will LOSE this machine."))}</div>
          <button type="button" class="cba-btn ghost wide" id="cba-sh-tr">${esc(L("Tạo mã chuyển nhượng", "Create transfer code"))}</button>
        </div>
        <div class="cba-err" id="cba-sh-err"></div>
        ${list.length ? `<div class="cba-sec">${esc(L("Mã đang hoạt động", "Active codes"))} (${list.length})</div>
          <div class="cba-list">${list.map(s => `<div class="cba-item">
            <div class="cba-item-l"><b>${esc(s.code)}</b><small>${s.user ? "👤 " + esc(s.user) : esc(L("Chưa dùng", "Unused"))} · ${s.kind === "transfer" ? esc(L("Chuyển nhượng", "Transfer")) : (s.expires_at ? esc(fmtDate(s.expires_at)) : "♾")}</small></div>
            <button type="button" class="cba-btn ghost sm" data-shcp="${esc(s.code)}">📋</button>
            <button type="button" class="cba-btn danger sm" data-shrv="${esc(s.id)}">${esc(L("Thu hồi", "Revoke"))}</button>
          </div>`).join("")}</div>
          <button type="button" class="cba-btn danger wide" id="cba-sh-stop" style="margin-top:10px">⛔ ${esc(L("Tắt chia sẻ tất cả", "Stop all sharing"))}</button>` : ""}`;

      body.querySelectorAll("[data-shd]").forEach(b => b.addEventListener("click", () => { selDays = +b.dataset.shd; draw(); }));
      body.querySelectorAll("[data-shcp]").forEach(b => b.addEventListener("click", () => copyText(b.dataset.shcp)));
      body.querySelectorAll("[data-shrv]").forEach(b => b.addEventListener("click", () => runBusy(b, async () => {
        const r = isPc ? await rpc("pc_share_revoke", { p_id: b.dataset.shrv }) : await rpc("cp_share_revoke", { p_id: b.dataset.shrv });
        if (r.error) { $("cba-sh-err").textContent = fmtErr(r.error); return; }
        toast(L("Đã thu hồi mã.", "Revoked."));
        await loadList();
      })));
      $("cba-sh-mk").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        $("cba-sh-err").textContent = "";
        const r = isPc
          ? await rpc("pc_share_create", { p_pc: id, p_kind: "share", p_days: selDays })
          : await rpc("cp_share_create", { p_phone: id, p_kind: "share", p_days: selDays });
        if (r.error) { $("cba-sh-err").textContent = fmtErr(r.error); return; }
        created = Object.assign({ kind: "share" }, O(r.data));
        await loadList();
      }));
      $("cba-sh-tr").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        if (!confirm(L("Tạo mã chuyển nhượng? Người nhập mã sẽ lấy luôn máy này.", "Create transfer code? The recipient takes ownership of this machine."))) return;
        $("cba-sh-err").textContent = "";
        const r = isPc
          ? await rpc("pc_share_create", { p_pc: id, p_kind: "transfer", p_days: null })
          : await rpc("cp_share_create", { p_phone: id, p_kind: "transfer", p_days: null });
        if (r.error) { $("cba-sh-err").textContent = fmtErr(r.error); return; }
        created = Object.assign({ kind: "transfer" }, O(r.data));
        await loadList();
      }));
      const stopBtn = $("cba-sh-stop");
      if (stopBtn) stopBtn.addEventListener("click", () => runBusy(stopBtn, async () => {
        const r = isPc ? await rpc("pc_share_stop", { p_pc: id }) : await rpc("cp_share_stop", { p_phone: id });
        if (r.error) { $("cba-sh-err").textContent = fmtErr(r.error); return; }
        created = null;
        toast(L("Đã tắt toàn bộ chia sẻ.", "All shares stopped."));
        await loadList();
      }));
    }
    await loadList();
  }

  /* ---- Đổi Android / Đổi máy chủ ---- */
  async function openSwitchSheet(p) {
    const body = openSheet(L("Đổi Android / Đổi máy chủ", "Switch Android / Server"), skelHtml());
    const cur = String(p.android || "9");
    const vers = cpAndList().filter(v => v !== cur);
    const limit = Math.max(1, N(S.site.switch_limit) || 3);
    let used = 0;
    try {
      const since = new Date(Date.now() - 86400e3).toISOString();
      const q = await timedOp(sb.from("cloud_phones").select("id", { count: "exact", head: true }).eq("user_id", S.uid).not("replaces", "is", null).gte("created_at", since), 10000);
      if (q && !q.error && q.count != null) used = q.count;
    } catch (e) {}
    const leftCount = Math.max(0, limit - used);
    let target = vers.indexOf("12") >= 0 ? "12" : (vers[0] || "srv");
    let ack = false;

    function draw() {
      body.innerHTML = `<div class="cba-muted" style="margin-bottom:6px">📱 <b>${esc(p.name)}</b> · ${esc(L("Đang dùng Android " + cur, "Currently Android " + cur))}</div>
        <div class="cba-muted" style="margin-bottom:10px">${esc(L(`Lượt đổi trong 24 giờ: còn ${leftCount}/${limit}`, `Switches left in 24h: ${leftCount}/${limit}`))}</div>
        <div class="cba-chips">
          <button type="button" class="cba-chip${target === "srv" ? " on" : ""}" data-sw="srv">🔀 ${esc(L("Giữ Android " + cur + " · Đổi máy chủ", "Keep Android " + cur + " · Other server"))}</button>
          ${vers.map(v => `<button type="button" class="cba-chip${target === v ? " on" : ""}" data-sw="${esc(v)}">Android ${esc(v)}</button>`).join("")}
        </div>
        <div class="cba-bad-box">⚠️ ${esc(L("Thao tác này sẽ XOÁ SẠCH toàn bộ dữ liệu trong máy (app, game, tài khoản). Miễn phí, giữ nguyên hạn dùng (2–5 phút).", "This ERASES ALL data on the phone. Free, expiry kept (2–5 min)."))}</div>
        <label class="cba-row" style="justify-content:flex-start;margin:10px 0;font-size:13.5px">
          <input type="checkbox" id="cba-sw-ack"${ack ? " checked" : ""} style="width:20px;height:20px">
          <span>${esc(L("Tôi hiểu, toàn bộ dữ liệu trong máy sẽ bị xoá", "I understand all data on this phone will be erased"))}</span>
        </label>
        <div class="cba-err" id="cba-sw-err"></div>
        <button type="button" class="cba-btn danger wide" id="cba-sw-go"${ack ? "" : " disabled"}>${esc(target === "srv" ? L("Đổi sang máy chủ khác", "Move to another server") : L("Đổi sang Android " + target, "Switch to Android " + target))}</button>`;

      body.querySelectorAll("[data-sw]").forEach(b => b.addEventListener("click", () => { target = b.dataset.sw; draw(); }));
      $("cba-sw-ack").addEventListener("change", e => { ack = e.target.checked; $("cba-sw-go").disabled = !ack; });
      $("cba-sw-go").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        const err = $("cba-sw-err"); err.textContent = "";
        const r = target === "srv"
          ? await rpc("cloudphone_change_server", { p_id: p.id })
          : await rpc("cloudphone_switch_android", { p_id: p.id, p_android: target });
        if (r.error) { err.textContent = fmtErr(r.error); return; }
        toast(L("✓ Đang chuyển máy mới (2–5 phút).", "✓ Switching phone (2–5 min)."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Mua thêm bộ nhớ ---- */
  async function openDiskSheet(p) {
    if (!cpDiskAllowed(p)) return toast(L("Máy này không mua thêm bộ nhớ được.", "Extra storage unavailable."));
    await Promise.all([loadConfig(false), loadProfile(true)]);
    const pk = cpDiskPkgs(), maxGb = N(S.pricing.disk_max_gb) || 64;
    const valid = pk.filter(x => cpDiskAfter(p, x.gb) <= maxGb);
    let sel = valid.length ? valid[0].gb : 0;
    const body = openSheet("💾 " + L("Mua thêm bộ nhớ", "Buy extra storage"), "");
    function draw() {
      const item = pk.find(x => x.gb === sel);
      const baseCost = item ? cv(item.price) : 0;
      const salePct = item ? xsRnPct("cp") : 0;
      const pay = item ? xsRn(baseCost, "cp") : 0;
      const saleSaved = Math.max(0, baseCost - pay);
      const bal = N(S.profile && S.profile.balance);
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);
      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">📱 <b>${esc(p.name)}</b> · ${esc(L("Hiện tại", "Current"))}: <b>${p.disk_gb ? esc(p.disk_gb) + "GB" : esc(L("mặc định", "default"))}</b>${N(p.disk_extra) > 0 ? " · " + esc(L("đã mua thêm ", "bought ")) + N(p.disk_extra) + "GB" : ""}</div>
        <div class="cba-chips">${pk.map(x => {
          const over = cpDiskAfter(p, x.gb) > maxGb;
          const pr = cv(x.price);
          return `<button type="button" class="cba-chip${sel === x.gb ? " on" : ""}" data-dk="${x.gb}"${over ? " disabled" : ""}>+${x.gb}GB · ${xsRnPriceHtml(pr, "cp")}</button>`;
        }).join("")}</div>
        <div class="cba-card">
          <div class="cba-sum"><span>${esc(L("Bộ nhớ sau khi mua", "Storage after"))}</span><b>${sel ? cpDiskAfter(p, sel) + "GB" : "—"}</b></div>
          ${saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(baseCost))}</span></div>` : ""}
          ${xsSaleRow(saleSaved, salePct)}
          <div class="cba-sum"><span>${esc(L("Thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
        </div>
        <div class="cba-err" id="cba-dk-err"></div>
        ${missing > 0 && sel
          ? `<button type="button" class="cba-btn warn wide" id="cba-dk-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-dk-go"${!sel ? " disabled" : ""}>${esc(L("Mua thêm +" + sel + "GB", "Buy +" + sel + "GB"))}</button>`}`;
      body.querySelectorAll("[data-dk]").forEach(b => b.addEventListener("click", () => { sel = +b.dataset.dk; draw(); }));
      const tb = $("cba-dk-top");
      if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-dk-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const err = $("cba-dk-err"); err.textContent = "";
        const r = await rpc("cloudphone_disk_buy", { p_id: p.id, p_gb: sel });
        if (r.error) { err.textContent = fmtErr(r.error); return; }
        toast(L(`✓ Đã mua thêm ${sel}GB bộ nhớ.`, `✓ Added ${sel}GB storage.`));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Huỷ máy (2 bước, nút đỏ mở sau 2 giây) ---- */
  function openCancelSheet(kind, id, name) {
    let timer = 0, sec = 2;
    const body = openSheet("🗑 " + L("Huỷ máy", "Cancel machine"),
      `<div class="cba-bad-box">⚠️ ${esc(L(`Huỷ máy "${name}"? Máy và toàn bộ dữ liệu sẽ bị XOÁ, không hoàn tiền.`, `Cancel "${name}"? The machine and all data will be DELETED, with no refund.`))}</div>
       <div class="cba-err" id="cba-cx-err"></div>
       <div class="cba-row" style="margin-top:12px">
         <button type="button" class="cba-btn ghost" id="cba-cx-no" style="flex:1">${esc(L("Giữ lại", "Keep"))}</button>
         <button type="button" class="cba-btn danger" id="cba-cx-go" style="flex:1" disabled>${esc(L("Huỷ máy (2s)", "Cancel (2s)"))}</button>
       </div>`,
      () => { clearInterval(timer); });

    const goBtn = $("cba-cx-go");
    timer = setInterval(() => {
      sec--;
      if (!goBtn.isConnected) { clearInterval(timer); return; }
      if (sec <= 0) {
        clearInterval(timer);
        goBtn.disabled = false;
        goBtn.textContent = L("Xác nhận huỷ máy", "Confirm cancel");
      } else {
        goBtn.textContent = L("Huỷ máy (" + sec + "s)", "Cancel (" + sec + "s)");
      }
    }, 1000);
    $("cba-cx-no").addEventListener("click", closeSheet);
    goBtn.addEventListener("click", () => runBusy(goBtn, async () => {
      const err = $("cba-cx-err"); err.textContent = "";
      let r;
      if (kind === "cp") r = await rpc("cloudphone_cancel", { p_id: id });
      else if (kind === "pc") r = await rpc("pc_my_cancel", { p_pc: id });
      else r = await rpc("vm_my_cancel", { p_id: N(id) });
      if (r.error) { err.textContent = fmtErr(r.error); return; }
      toast(L("Đã gửi yêu cầu huỷ máy.", "Cancellation requested."));
      closeSheet();
      await refreshMachinesKeepScroll();
    }));
  }

  /* ---- Quản lý VPS GPU ---- */
  function openManagePc(id) {
    const it = findPc(id);
    if (!it) return toast(L("Không tìm thấy VPS GPU.", "GPU VPS not found."));
    const pc = O(it.pc), meta = O(WALL && WALL.pcMeta);
    const nm = it.label || pc.name || "VPS GPU";
    const canShare = SHOP || S.site.play_share === true;
    let rows = "";
    if (SHOP) rows += `<button type="button" class="cba-mbtn" data-pmg="renew"><span>⏳ ${esc(L("Gia hạn VPS GPU", "Renew GPU VPS"))}</span><span class="cba-arr">›</span></button>`;
    if (meta.power) rows += `<button type="button" class="cba-mbtn" data-pmg="power"><span>⏻ ${esc(L("Khởi động lại / Tắt máy", "Reboot / Shutdown"))}</span><span class="cba-arr">›</span></button>`;
    if (N(meta.reinstall_max) > 0 && N(it.left) > 0) rows += `<button type="button" class="cba-mbtn" data-pmg="reinstall"><span>💿 ${esc(L("Cài lại hệ điều hành", "Reinstall OS"))} (${N(it.left)})</span><span class="cba-arr">›</span></button>`;
    if (meta.rename) rows += `<button type="button" class="cba-mbtn" data-pmg="rename"><span>✏️ ${esc(L("Đổi tên máy", "Rename"))}</span><span class="cba-arr">›</span></button>`;
    if (canShare) rows += `<button type="button" class="cba-mbtn" data-pmg="share"><span>👥 ${esc(L("Chia sẻ / Chuyển nhượng", "Share / Transfer"))}</span><span class="cba-arr">›</span></button>`;
    if (meta.cancel) rows += `<button type="button" class="cba-mbtn bad" data-pmg="cancel"><span>🗑 ${esc(L("Huỷ máy", "Cancel machine"))}</span><span class="cba-arr">›</span></button>`;

    const body = openSheet(nm, `<div class="cba-card" style="margin-bottom:12px">
      <b>🖥 ${esc(nm)}</b>
      <div class="cba-muted">${esc(it.os_name || "Windows")}${it.until ? " · ⏳ " + esc(leftTxt(it.until)) : ""}</div>
    </div>${rows}`);
    body.addEventListener("click", e => {
      const b = e.target.closest("[data-pmg]"); if (!b) return;
      const a = b.dataset.pmg;
      if (a === "renew") openRenew(id, "pc");
      else if (a === "power") openPowerPc(id, nm);
      else if (a === "reinstall") openReinstallPc(it);
      else if (a === "rename") openRenameSheet("pc", id, it.label || "");
      else if (a === "share") openShareSheet("pc", id, nm);
      else if (a === "cancel") openCancelSheet("pc", id, nm);
    });
  }

  async function ensurePcProduct() {
    if (S.pcProd) return S.pcProd;
    await loadPcShopInfo(false);
    const pid = (WALL && WALL.pcMeta && WALL.pcMeta.product) || (S.pcInfo && S.pcInfo.product);
    if (!pid) return null;
    const r = await timedOp(sb.from("product_list").select("*").eq("id", pid).maybeSingle(), 12000);
    if (r && !r.error && r.data) S.pcProd = r.data;
    return S.pcProd;
  }

  async function openRenewPc(id) {
    const it = findPc(id);
    if (!it) return toast(L("Không tìm thấy VPS GPU.", "GPU VPS not found."));
    const body = openSheet(L("Gia hạn VPS GPU", "Renew GPU VPS"), skelHtml());
    const prod = await ensurePcProduct();
    const plans = A(prod && prod.plans).filter(x => N(x.days) > 0).sort((a, b) => N(a.days) - N(b.days));
    if (!plans.length) { body.innerHTML = `<div class="cba-err">${esc(L("Chưa tải được bảng giá VPS GPU.", "GPU VPS pricing unavailable."))}</div>`; return; }
    const xk = "prod:" + ((prod && prod.id) || "");
    let days = N(plans[0].days);
    function draw() {
      const pl = plans.find(x => N(x.days) === days) || plans[0];
      const baseCost = cv(pl.price);
      const salePct = xsRnPct(xk);
      const pay = xsRn(baseCost, xk);
      const saleSaved = Math.max(0, baseCost - pay);
      const bal = N(S.profile && S.profile.balance);
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);
      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">🖥 <b>${esc(it.label || O(it.pc).name || "VPS GPU")}</b></div>
        <div class="cba-chips">${plans.map(x => `<button type="button" class="cba-chip${N(x.days) === days ? " on" : ""}" data-prd="${N(x.days)}">+${N(x.days)} ${esc(L("ngày", "days"))} · ${xsRnPriceHtml(cv(x.price), xk)}</button>`).join("")}</div>
        <div class="cba-card">
          ${saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(baseCost))}</span></div>` : ""}
          ${xsSaleRow(saleSaved, salePct)}
          <div class="cba-sum"><span>${esc(L("Thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
          <div class="cba-sum"><span>${esc(L("Số dư", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
        </div>
        <div class="cba-err" id="cba-pr-err"></div>
        ${missing > 0
          ? `<button type="button" class="cba-btn warn wide" id="cba-pr-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-pr-go">${esc(L("Gia hạn +" + days + " ngày", "Renew +" + days + " days"))}</button>`}`;
      body.querySelectorAll("[data-prd]").forEach(b => b.addEventListener("click", () => { days = +b.dataset.prd; draw(); }));
      const tb = $("cba-pr-top"); if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-pr-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const r = await rpc("pc_my_renew", { p_pc: id, p_days: days });
        if (r.error) { $("cba-pr-err").textContent = fmtErr(r.error); return; }
        toast(L("✓ Đã gia hạn VPS GPU.", "✓ GPU VPS renewed."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  function openPowerPc(id, nm) {
    const body = openSheet("⏻ " + L("Nguồn máy", "Power") + " · " + nm,
      `<div class="cba-card"><b>🔁 ${esc(L("Khởi động lại", "Reboot"))}</b><div class="cba-muted" style="margin:4px 0 8px">${esc(L("Tắt rồi tự bật lại trong 1–3 phút.", "Reboots in 1–3 min."))}</div>
        <button type="button" class="cba-btn wide" data-ppw="reboot">${esc(L("Khởi động lại ngay", "Reboot now"))}</button></div>
       <div class="cba-card"><b>⏻ ${esc(L("Tắt máy", "Shut down"))}</b><div class="cba-warn-box">${esc(L("Máy tắt hẳn — muốn bật lại phải nhắn shop.", "Turns completely off — contact support to power back on."))}</div>
        <button type="button" class="cba-btn danger wide" data-ppw="shutdown">${esc(L("Tắt máy", "Shut down"))}</button></div>
       <div class="cba-err" id="cba-pp-err"></div>`);
    body.querySelectorAll("[data-ppw]").forEach(b => b.addEventListener("click", () => runBusy(b, async () => {
      const cmd = b.dataset.ppw;
      if (cmd === "shutdown" && !confirm(L("Tắt hẳn máy này?", "Shut down this machine?"))) return;
      const r = await rpc("pc_my_power", { p_pc: id, p_cmd: cmd });
      if (r.error) { $("cba-pp-err").textContent = fmtErr(r.error); return; }
      toast(L("✓ Đã gửi lệnh nguồn.", "✓ Power command sent."));
      closeSheet();
      await refreshMachinesKeepScroll();
    })));
  }

  async function openReinstallPc(it) {
    const body = openSheet("💿 " + L("Cài lại hệ điều hành", "Reinstall OS"), skelHtml());
    await loadPcShopInfo(false);
    const osList = A((S.pcInfo && S.pcInfo.os) || (WALL && WALL.pcMeta && WALL.pcMeta.os));
    if (!osList.length) { body.innerHTML = `<div class="cba-err">${esc(L("Chưa có danh sách hệ điều hành.", "No OS list available."))}</div>`; return; }
    let selOs = osList[0].id, ack = false;
    function draw() {
      body.innerHTML = `<div class="cba-chips">${osList.map(o => `<button type="button" class="cba-chip${o.id === selOs ? " on" : ""}" data-pos="${esc(o.id)}">${esc(o.name || o.id)}</button>`).join("")}</div>
        <div class="cba-bad-box">⚠️ ${esc(L("Cài lại sẽ XOÁ SẠCH ổ C / hệ điều hành và mất 15–45 phút.", "Reinstall WIPES drive C / OS and takes 15–45 min."))}</div>
        <label class="cba-row" style="justify-content:flex-start;margin:10px 0"><input type="checkbox" id="cba-pre-ack"${ack ? " checked" : ""} style="width:20px;height:20px"><span>${esc(L("Tôi hiểu, dữ liệu ổ C sẽ bị xoá", "I understand drive C will be erased"))}</span></label>
        <div class="cba-err" id="cba-pre-err"></div>
        <button type="button" class="cba-btn danger wide" id="cba-pre-go"${ack ? "" : " disabled"}>💿 ${esc(L("Cài lại ngay", "Reinstall now"))}</button>`;
      body.querySelectorAll("[data-pos]").forEach(b => b.addEventListener("click", () => { selOs = b.dataset.pos; draw(); }));
      $("cba-pre-ack").addEventListener("change", e => { ack = e.target.checked; $("cba-pre-go").disabled = !ack; });
      $("cba-pre-go").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        const r = await rpc("pc_my_reinstall", { p_pc: O(it.pc).id, p_os: selOs });
        if (r.error) { $("cba-pre-err").textContent = fmtErr(r.error); return; }
        toast(L("✓ Đã gửi lệnh cài lại hệ điều hành.", "✓ Reinstall started."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ---- Quản lý VPS NVMe ---- */
  function openManageVm(id) {
    const v = findVm(id);
    if (!v) return toast(L("Không tìm thấy VPS NVMe.", "NVMe VPS not found."));
    const nm = v.label || v.name || "VPS NVMe";
    const meta = O(WALL && WALL.vmMeta);
    let rows = "";
    if (SHOP && A(v.prices).length) rows += `<button type="button" class="cba-mbtn" data-vmg="renew"><span>⏳ ${esc(L("Gia hạn VPS", "Renew VPS"))}</span><span class="cba-arr">›</span></button>`;
    if (SHOP && meta.upgrade) rows += `<button type="button" class="cba-mbtn" data-vmg="upgrade"><span>⬆ ${esc(L("Nâng cấp cấu hình", "Upgrade specs"))}</span><span class="cba-arr">›</span></button>`;
    rows += `<button type="button" class="cba-mbtn" data-vmg="power"><span>⏻ ${esc(L("Bật / Tắt / Khởi động lại", "Start / Stop / Reset"))}</span><span class="cba-arr">›</span></button>`;
    if (N(v.left) > 0) rows += `<button type="button" class="cba-mbtn" data-vmg="reinstall"><span>💿 ${esc(L("Cài lại hệ điều hành", "Reinstall OS"))} (${N(v.left)})</span><span class="cba-arr">›</span></button>`;
    rows += `<button type="button" class="cba-mbtn" data-vmg="rename"><span>✏️ ${esc(L("Đổi tên VPS", "Rename VPS"))}</span><span class="cba-arr">›</span></button>`;
    rows += `<button type="button" class="cba-mbtn bad" data-vmg="cancel"><span>🗑 ${esc(L("Xoá VPS", "Delete VPS"))}</span><span class="cba-arr">›</span></button>`;

    const body = openSheet(nm, `<div class="cba-card" style="margin-bottom:12px">
      <b>💽 ${esc(nm)}</b>
      <div class="cba-muted">${N(v.cores)} vCPU · ${Math.round(N(v.ram_mb) / 1024)}GB RAM · ${N(v.disk_gb)}GB NVMe${v.until ? " · ⏳ " + esc(leftTxt(v.until)) : ""}</div>
    </div>${rows}`);
    body.addEventListener("click", e => {
      const b = e.target.closest("[data-vmg]"); if (!b) return;
      const a = b.dataset.vmg;
      if (a === "renew") openRenew(id, "vm");
      else if (a === "upgrade") openUpgradeVm(v);
      else if (a === "power") openPowerVm(v);
      else if (a === "reinstall") openReinstallVm(v);
      else if (a === "rename") openRenameSheet("vm", v.id, v.label || "");
      else if (a === "cancel") openCancelSheet("vm", v.id, nm);
    });
  }

  function openRenewVm(id) {
    const v = findVm(id);
    if (!v) return toast(L("Không tìm thấy VPS NVMe.", "NVMe VPS not found."));
    const prices = A(v.prices).sort((a, b) => N(a.days) - N(b.days));
    if (!prices.length) return toast(L("Không có gói gia hạn.", "No renewal plans."));
    let days = N((prices.find(x => N(x.days) === 30) || prices[0]).days), promo = "";
    const body = openSheet(L("Gia hạn VPS NVMe", "Renew NVMe VPS"), "");
    function draw() {
      const pl = prices.find(x => N(x.days) === days) || prices[0];
      const baseCost = cv(pl.price);
      const salePct = xsRnPct("vm");
      const pay = xsRn(baseCost, "vm");
      const saleSaved = Math.max(0, baseCost - pay);
      const bal = N(S.profile && S.profile.balance);
      const missing = Math.max(0, pay - bal);
      const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);
      body.innerHTML = `<div class="cba-chips">${prices.map(x => `<button type="button" class="cba-chip${N(x.days) === days ? " on" : ""}" data-vrd="${N(x.days)}">+${N(x.days)} ${esc(L("ngày", "days"))} · ${xsRnPriceHtml(cv(x.price), "vm")}</button>`).join("")}</div>
        <input type="text" class="cba-in" id="cba-vr-promo" maxlength="40" value="${esc(promo)}" placeholder="${esc(L("Mã giảm giá (nếu có)", "Promo code (optional)"))}">
        <div class="cba-card" style="margin-top:10px">
          ${saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(baseCost))}</span></div>` : ""}
          ${xsSaleRow(saleSaved, salePct)}
          <div class="cba-sum"><span>${esc(L("Tổng", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
          <div class="cba-sum"><span>${esc(L("Số dư", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
        </div>
        <div class="cba-err" id="cba-vr-err"></div>
        ${!promo && missing > 0
          ? `<button type="button" class="cba-btn warn wide" id="cba-vr-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
          : `<button type="button" class="cba-btn wide" id="cba-vr-go">${esc(L("Gia hạn +" + days + " ngày", "Renew +" + days + " days"))}</button>`}`;
      body.querySelectorAll("[data-vrd]").forEach(b => b.addEventListener("click", () => { days = +b.dataset.vrd; draw(); }));
      $("cba-vr-promo").addEventListener("input", e => { promo = normCode(e.target.value); });
      const tb = $("cba-vr-top"); if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
      const gb = $("cba-vr-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const r = await rpc("vm_my_renew", Object.assign({ p_id: N(v.id), p_days: days }, promo ? { p_promo: promo } : {}));
        if (r.error) { $("cba-vr-err").textContent = fmtErr(r.error); return; }
        toast(L("✓ Đã gia hạn VPS NVMe.", "✓ NVMe VPS renewed."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  function openPowerVm(v) {
    const body = openSheet("⏻ " + (v.label || v.name || "VPS NVMe"),
      `<div class="cba-list">
        <button type="button" class="cba-btn wide" data-vpw="start">▶ ${esc(L("Bật VPS", "Start VPS"))}</button>
        <button type="button" class="cba-btn ghost wide" data-vpw="reset">🔁 ${esc(L("Khởi động lại (Reset)", "Hard reset"))}</button>
        <button type="button" class="cba-btn danger wide" data-vpw="stop">⏻ ${esc(L("Tắt VPS", "Stop VPS"))}</button>
      </div><div class="cba-err" id="cba-vp-err"></div>`);
    body.querySelectorAll("[data-vpw]").forEach(b => b.addEventListener("click", () => runBusy(b, async () => {
      const r = await rpc("vm_my_power", { p_id: N(v.id), p_act: b.dataset.vpw });
      if (r.error) { $("cba-vp-err").textContent = fmtErr(r.error); return; }
      toast(L("✓ Đã gửi lệnh điều khiển nguồn.", "✓ Power action sent."));
      closeSheet();
      await refreshMachinesKeepScroll();
    })));
  }

  function openReinstallVm(v) {
    const imgs = A(WALL && WALL.vmMeta && WALL.vmMeta.images).filter(i => N(i.min_ram) <= N(v.ram_mb) && N(i.min_disk) <= N(v.disk_gb));
    if (!imgs.length) return toast(L("Không có hệ điều hành phù hợp.", "No compatible OS images."));
    let selImg = v.image || imgs[0].id, ack = false;
    const body = openSheet("💿 " + L("Cài lại VPS NVMe", "Reinstall NVMe VPS"), "");
    function draw() {
      body.innerHTML = `<div class="cba-chips">${imgs.map(i => `<button type="button" class="cba-chip${i.id === selImg ? " on" : ""}" data-vi="${esc(i.id)}">${esc(i.name || i.id)}</button>`).join("")}</div>
        <div class="cba-bad-box">⚠️ ${esc(L("Cài lại sẽ XOÁ SẠCH ổ đĩa VPS. Hạn dùng giữ nguyên.", "Reinstall WIPES the VPS disk. Expiry is kept."))}</div>
        <label class="cba-row" style="justify-content:flex-start;margin:10px 0"><input type="checkbox" id="cba-vi-ack"${ack ? " checked" : ""} style="width:20px;height:20px"><span>${esc(L("Tôi hiểu: mất hết dữ liệu trong VPS", "I understand all VPS data is lost"))}</span></label>
        <div class="cba-err" id="cba-vi-err"></div>
        <button type="button" class="cba-btn danger wide" id="cba-vi-go"${ack ? "" : " disabled"}>💿 ${esc(L("Cài lại ngay", "Reinstall"))}</button>`;
      body.querySelectorAll("[data-vi]").forEach(b => b.addEventListener("click", () => { selImg = b.dataset.vi; draw(); }));
      $("cba-vi-ack").addEventListener("change", e => { ack = e.target.checked; $("cba-vi-go").disabled = !ack; });
      $("cba-vi-go").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        const r = await rpc("vm_my_reinstall", { p_id: N(v.id), p_image: selImg });
        if (r.error) { $("cba-vi-err").textContent = fmtErr(r.error); return; }
        toast(L("✓ Đang cài lại VPS (vài phút).", "✓ Reinstalling VPS (a few minutes)."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  async function openUpgradeVm(v) {
    await Promise.all([loadConfig(false), loadProfile(true)]);
    const c0 = N(v.cores), r0 = Math.max(1, Math.ceil(N(v.ram_mb) / 1024)), d0 = N(v.disk_gb);
    let cores = c0, ram = r0, disk = d0, quote = null, errTxt = "", busyQ = false, qSeq = 0;
    const body = openSheet("⬆ " + L("Nâng cấp VPS NVMe", "Upgrade NVMe VPS"), "");
    async function dryQuote() {
      if (cores === c0 && ram === r0 && disk === d0) { quote = null; errTxt = ""; busyQ = false; draw(); return; }
      const qc = cores, qr = ram, qd = disk, seq = ++qSeq;
      busyQ = true; errTxt = ""; draw();
      const r = await rpc("vm_my_upgrade", { p_id: N(v.id), p_cores: qc, p_ram_gb: qr, p_disk_gb: qd, p_dry: true });
      if (seq !== qSeq || qc !== cores || qr !== ram || qd !== disk) return;
      busyQ = false;
      if (r.error) { errTxt = fmtErr(r.error); quote = null; }
      else quote = O(r.data);
      draw();
    }
    function draw() {
      const same = cores === c0 && ram === r0 && disk === d0;
      const price = quote ? N(quote.price) : 0;
      const listPrice = quote && quote.list_price != null ? N(quote.list_price) : price;
      const salePct = quote && N(quote.sale_pct) > 0 ? N(quote.sale_pct) : (listPrice > price ? xsRnPct("vm") : 0);
      const saleSaved = Math.max(0, listPrice - price);
      body.innerHTML = `<div class="cba-muted" style="margin-bottom:8px">${esc(L("Hiện tại", "Current"))}: <b>${c0} vCPU · ${r0}GB RAM · ${d0}GB</b></div>
        <div class="cba-list">
          <div class="cba-item"><b>vCPU: ${cores}</b><div><button type="button" class="cba-btn ghost sm" data-vu="c-"${cores <= c0 ? " disabled" : ""}>−</button> <button type="button" class="cba-btn ghost sm" data-vu="c+">+</button></div></div>
          <div class="cba-item"><b>RAM: ${ram} GB</b><div><button type="button" class="cba-btn ghost sm" data-vu="r-"${ram <= r0 ? " disabled" : ""}>−</button> <button type="button" class="cba-btn ghost sm" data-vu="r+">+</button></div></div>
          <div class="cba-item"><b>NVMe: ${disk} GB</b><div><button type="button" class="cba-btn ghost sm" data-vu="d-"${disk <= d0 ? " disabled" : ""}>−</button> <button type="button" class="cba-btn ghost sm" data-vu="d+">+10</button></div></div>
        </div>
        <div class="cba-card" style="margin-top:10px">
          ${!same && !busyQ && quote && saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(listPrice))}</span></div>${xsSaleRow(saleSaved, salePct)}` : ""}
          <div class="cba-sum"><span>${esc(L("Phải trả", "To pay"))}</span><b>${same ? "—" : busyQ ? "…" : quote ? xsOldHtml(listPrice, price) : "—"}</b></div>
        </div>
        <div class="cba-err" id="cba-vu-err">${esc(errTxt)}</div>
        <button type="button" class="cba-btn wide" id="cba-vu-go"${same || busyQ || !quote ? " disabled" : ""}>⬆ ${esc(L("Xác nhận nâng cấp", "Confirm upgrade"))}</button>`;
      body.querySelectorAll("[data-vu]").forEach(b => b.addEventListener("click", () => {
        const k = b.dataset.vu;
        if (k === "c+") cores = Math.min(16, cores + 1);
        else if (k === "c-") cores = Math.max(c0, cores - 1);
        else if (k === "r+") ram = Math.min(32, ram + 1);
        else if (k === "r-") ram = Math.max(r0, ram - 1);
        else if (k === "d+") disk = Math.min(200, disk + 10);
        else if (k === "d-") disk = Math.max(d0, disk - 10);
        dryQuote();
      }));
      const gb = $("cba-vu-go");
      if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
        const r = await rpc("vm_my_upgrade", { p_id: N(v.id), p_cores: cores, p_ram_gb: ram, p_disk_gb: disk });
        if (r.error) { $("cba-vu-err").textContent = fmtErr(r.error); return; }
        toast(L("✓ Đã nâng cấp VPS NVMe.", "✓ NVMe VPS upgraded."));
        closeSheet();
        await refreshMachinesKeepScroll();
      }));
    }
    draw();
  }

  /* ==========================================================================
     3.3 THUÊ MÁY (rent) — SHOP ONLY
     ========================================================================== */
  async function loadCpStatus(force) {
    if (!force && S.cpStatus && Date.now() - S.cpStatusAt < TAB_TTL) return S.cpStatus;
    const r = await rpc("cloudphone_status");
    if (!r.error && r.data) { S.cpStatus = r.data; S.cpStatusAt = Date.now(); }
    return S.cpStatus;
  }
  async function loadRealCatalog(force) {
    if (!force && S.realCat && Date.now() - S.realCatAt < TAB_TTL) return S.realCat;
    const r = await rpc("realphone_catalog");
    if (!r.error && r.data) { S.realCat = r.data; S.realCatAt = Date.now(); }
    return S.realCat;
  }
  async function loadPcShopInfo(force) {
    if (!force && S.pcInfo && Date.now() - S.pcInfoAt < TAB_TTL) return S.pcInfo;
    const r = await rpc("pc_shop_info");
    if (!r.error && r.data) { S.pcInfo = r.data; S.pcInfoAt = Date.now(); }
    return S.pcInfo;
  }
  async function loadVmShopInfo(force) {
    if (!force && S.vmInfo && Date.now() - S.vmInfoAt < TAB_TTL) return S.vmInfo;
    const r = await rpc("vm_shop_info");
    if (!r.error && r.data) { S.vmInfo = r.data; S.vmInfoAt = Date.now(); }
    return S.vmInfo;
  }

  async function loadRentSegment(seg, force) {
    if (seg === "cp") await loadCpStatus(force);
    else if (seg === "real") await loadRealCatalog(force);
    else if (seg === "pc") { await loadPcShopInfo(force); await ensurePcProduct(); }
    else if (seg === "vm") await loadVmShopInfo(force);
  }

  function renderRent() {
    if (!SHOP) return;
    const box = $("cba-p-rent");
    if (!box) return;
    const segs = [
      { id: "cp", lb: "📱 " + L("ĐT đám mây", "Cloud") },
      { id: "real", lb: "📲 " + L("Máy thật", "Real") },
      { id: "pc", lb: "🖥 VPS GPU" },
      { id: "vm", lb: "💽 VPS NVMe" }
    ];
    let html = `<div class="cba-seg">${segs.map(s => `<button type="button" data-rseg="${s.id}" class="${S.rentSeg === s.id ? "on" : ""}">${esc(s.lb)}</button>`).join("")}</div>`;
    if (S.rentSeg === "cp") html += renderRentCp();
    else if (S.rentSeg === "real") html += renderRentReal();
    else if (S.rentSeg === "pc") html += renderRentPc();
    else if (S.rentSeg === "vm") html += renderRentVm();
    box.innerHTML = html;
  }

  function renderRentCp() {
    const pr = S.pricing || CP_DEF, st = S.cpStatus || {}, sel = S.rentCp;
    if (st.maint || pr.maintenance || S.site.maint) {
      return `<div class="cba-card"><div class="cba-warn-box">🛠️ ${esc(st.maint_msg || pr.maint_msg || L("Điện thoại đám mây đang bảo trì, vui lòng quay lại sau.", "Cloud phone shop is under maintenance."))}</div></div>`;
    }
    const ands = cpAndList();
    if (ands.indexOf(sel.android) < 0) sel.android = ands.indexOf("12") >= 0 ? "12" : ands[0];
    const lim = cpAndLim(sel.android);
    sel.ram = Math.min(Math.max(sel.ram, N(pr.min_ram) || 1), lim.ram);
    sel.cpu = Math.min(Math.max(sel.cpu, N(pr.min_cpu) || 1), lim.cpu);
    const maxFps = Math.min(sel.cpu < 4 ? 60 : 120, N(pr.max_fps) || 60);
    if (sel.fps > maxFps) sel.fps = maxFps;

    const tiers = (Array.isArray(S.site.cp_tiers) && S.site.cp_tiers.length ? S.site.cp_tiers : CPT_DEF)
      .filter(t => t && t.on !== false && N(t.ram) > 0 && N(t.cpu) > 0).slice(0, 8);
    const testOn = cpTestLive();
    const tc = cpTestCfg();

    // Công thức giá live: idx:10952, 11392-11411
    const baseSub = cv(cpPerDay(sel.ram, sel.cpu) * sel.days) * sel.qty;
    const afterQd = qdApply(baseSub, "cp", sel.qty);
    const qdSaved = Math.max(0, baseSub - afterQd);
    const afterPromo = (sel.promoRes && sel.promoRes.ok && sel.promoRes.kind === "discount" && sel.promoRes.use_promo && sel.promoRes.price != null) ? N(sel.promoRes.price) : afterQd;
    const promoSaved = Math.max(0, afterQd - afterPromo);
    const blueUsed = blueCalc(afterPromo, sel.useBlue);
    const pay = Math.max(0, afterPromo - blueUsed);
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, pay - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);
    const whyAnd = cpAndWhy(sel.android, sel.ram, sel.cpu, sel.qty);
    const ramOpts = CP_RAM.filter(v => v >= (N(pr.min_ram) || 1) && v <= lim.ram);
    const cpuOpts = CP_CPU.filter(v => v >= (N(pr.min_cpu) || 1) && v <= lim.cpu);
    const fpsOpts = [30, 60].filter(v => v >= (N(pr.min_fps) || 10) && v <= maxFps);
    const dayOpts = CP_DAYS.filter(v => v >= (N(pr.min_days) || 1) && v <= (N(pr.max_days) || 90));

    let html = "";
    if (testOn) {
      const testRaw = Math.max(0, Math.floor(N(tc.price)));
      html += `<div class="cba-card" style="border-color:var(--ok)">
        <div class="cba-row">
          <div><b>🧪 ${esc(tc.name || L("Gói test trải nghiệm", "Test plan"))}</b>
          <div class="cba-muted">${N(tc.ram)}GB RAM · ${N(tc.cpu)} ${esc(L("nhân", "cores"))} · ${N(tc.days)} ${esc(L("ngày", "days"))} · <b>${xsRnPriceHtml(testRaw, "cp")}</b></div></div>
          <button type="button" class="cba-btn sm" data-ract="cp-test">${esc(L("Thuê thử", "Try now"))}</button>
        </div>
      </div>`;
    }

    html += `<div class="cba-sec">⚡ ${esc(L("Chọn nhanh cấu hình", "Quick presets"))}</div>
      <div class="cba-tiers">${tiers.map(t => {
        const on = sel.ram === N(t.ram) && sel.cpu === N(t.cpu);
        const pDay = cv(cpPerDay(t.ram, t.cpu));
        return `<button type="button" class="cba-tier${on ? " on" : ""}" data-rtier="${esc(t.id)}">
          <b>${esc(t.icon || "📱")} ${esc(t.name)}</b>
          <small>${N(t.ram)}GB · ${N(t.cpu)} ${esc(L("nhân", "cores"))}</small>
          <small>${esc(LANG === "en" ? (t.en || t.vi || "") : (t.vi || ""))}</small>
          <span class="cba-tprice">${esc(vnd(pDay))}/${esc(L("ngày", "day"))}</span>
        </button>`;
      }).join("")}</div>`;

    html += `<div class="cba-card">
      <div class="cba-sec" style="margin-top:0">${esc(L("Hệ điều hành", "Android version"))}</div>
      <div class="cba-chips">${ands.map(v => {
        const w = cpAndWhy(v, sel.ram, sel.cpu, sel.qty);
        return `<button type="button" class="cba-chip${sel.android === v ? " on" : ""}" data-rcp="android" data-v="${esc(v)}"${w ? " disabled" : ""}>Android ${esc(v)}${w ? " (" + esc(L("Hết chỗ", "Full")) + ")" : ""}</button>`;
      }).join("")}</div>
      <div class="cba-sec">RAM (GB)</div>
      <div class="cba-chips">${ramOpts.map(v => `<button type="button" class="cba-chip${sel.ram === v ? " on" : ""}" data-rcp="ram" data-v="${v}">${v}GB</button>`).join("")}</div>
      <div class="cba-sec">CPU (${esc(L("nhân", "cores"))})</div>
      <div class="cba-chips">${cpuOpts.map(v => `<button type="button" class="cba-chip${sel.cpu === v ? " on" : ""}" data-rcp="cpu" data-v="${v}">${v}</button>`).join("")}</div>
      <div class="cba-sec">FPS</div>
      <div class="cba-chips">${fpsOpts.map(v => `<button type="button" class="cba-chip${sel.fps === v ? " on" : ""}" data-rcp="fps" data-v="${v}">${v} FPS</button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Số ngày", "Days"))}</div>
      <div class="cba-chips">${dayOpts.map(v => `<button type="button" class="cba-chip${sel.days === v ? " on" : ""}" data-rcp="days" data-v="${v}">${v} ${esc(L("ngày", "d"))}</button>`).join("")}</div>
      <input type="number" inputmode="numeric" min="${N(pr.min_days) || 1}" max="${N(pr.max_days) || 90}" class="cba-in" id="cba-rcp-days" value="${sel.days}" placeholder="${esc(L("Hoặc tự nhập số ngày", "Custom days"))}">
      <div class="cba-sec">${esc(L("Số lượng máy (1–20)", "Quantity (1–20)"))}</div>
      <div class="cba-chips">${CP_QTY.map(v => `<button type="button" class="cba-chip${sel.qty === v ? " on" : ""}" data-rcp="qty" data-v="${v}">${v}</button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Độ phân giải", "Resolution"))}</div>
      <select class="cba-in" id="cba-rcp-res">${CP_RES.map(r => `<option value="${r[0]}"${sel.res === r[0] ? " selected" : ""}>${esc(LANG === "en" ? r[2] : r[1])} (${r[0]})</option>`).join("")}</select>
      <div class="cba-inrow" style="margin-top:10px">
        <input type="text" class="cba-in" id="cba-rcp-promo" maxlength="40" value="${esc(sel.promo)}" placeholder="${esc(L("Mã giảm giá (nếu có)", "Promo code"))}">
        <button type="button" class="cba-btn ghost" data-ract="cp-promo">${esc(L("Áp dụng", "Apply"))}</button>
      </div>
      ${sel.promoRes ? `<div class="${sel.promoRes.ok ? "cba-ok" : "cba-err"}" style="min-height:0">${sel.promoRes.ok ? esc(L("✓ Đã áp dụng mã giảm giá", "✓ Promo applied")) : esc(fmtErr(sel.promoRes.err || "PROMO_INVALID"))}</div>` : ""}
      ${S.blue && S.blue.on && S.blue.can_use && N(S.blue.blue) > 0 ? `<label class="cba-row" style="margin-top:10px;padding:10px;border-radius:12px;background:var(--card2)">
        <span>💎 ${esc(L("Dùng điểm Blue", "Use Blue points"))} (${esc(fmtNum(S.blue.blue))})</span>
        <input type="checkbox" class="tg" id="cba-rcp-blue"${sel.useBlue ? " checked" : ""}>
      </label>` : ""}
      <label class="cba-row" style="margin-top:8px;padding:10px;border-radius:12px;background:var(--card2)">
        <span>🔄 ${esc(L("Tự gia hạn khi sắp hết hạn", "Auto-renew before expiry"))}</span>
        <input type="checkbox" class="tg" id="cba-rcp-ar"${sel.autoRenew ? " checked" : ""}>
      </label>
      <div style="margin-top:12px">
        <div class="cba-sum"><span>${esc(L("Tạm tính", "Subtotal"))}</span><span>${esc(vnd(baseSub))}</span></div>
        ${qdSaved > 0 ? `<div class="cba-sum"><span>🏷️ ${esc(L("Giảm số lượng / KM", "Discount"))}</span><span style="color:var(--ok)">−${esc(vnd(qdSaved))}</span></div>` : ""}
        ${promoSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá (mã)", "Promo discount"))}</span><span style="color:var(--ok)">−${esc(vnd(promoSaved))}</span></div>` : ""}
        ${blueUsed > 0 ? `<div class="cba-sum"><span>💎 Blue</span><span style="color:var(--ok)">−${esc(vnd(blueUsed))}</span></div>` : ""}
        <div class="cba-sum"><span>${esc(L("Tổng thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư hiện tại", "Balance"))}</span><span class="cba-bal-live">${esc(vnd(bal))}</span></div>
      </div>
      <div class="cba-err" id="cba-rcp-err">${whyAnd ? esc(L("Bản Android này đang hết chỗ hoặc bảo trì.", "This Android version is unavailable.")) : ""}</div>
      ${missing > 0 && !whyAnd
        ? `<button type="button" class="cba-btn warn wide" data-ract="go-topup" data-amt="${topNeed}">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" data-ract="cp-buy"${whyAnd ? " disabled" : ""}>🛒 ${esc(L("Thanh toán & tạo máy", "Pay & create"))}</button>`}
    </div>`;
    return html;
  }

  function renderRentReal() {
    const cat = S.realCat;
    if (!cat || cat.on === false || S.site.real_maint) {
      return `<div class="cba-card"><div class="cba-warn-box">🛠️ ${esc(S.site.real_maint_msg || L("Cửa hàng Máy thật hiện đang tạm tắt hoặc bảo trì.", "Real phone shop is currently unavailable."))}</div></div>`;
    }
    const models = A(cat.models).filter(m => m && !m.hidden);
    if (!models.length) return `<div class="cba-card"><div class="cba-muted">${esc(L("Hiện chưa có mẫu máy thật nào.", "No real phone models available."))}</div></div>`;
    const sel = S.rentReal;
    if (!models.some(m => m.id === sel.model)) sel.model = models[0].id;
    const md = models.find(m => m.id === sel.model) || models[0];
    const maxD = Math.max(1, Math.min(90, N(cat.max_days) || 90));
    const cfg = dpActive();
    const chips = (cfg && cfg.chips && cfg.chips.length ? cfg.chips : [7, 15, 30, 60]).filter(d => d <= maxD && !dpPrice(md, d, cfg).err);
    const u = dpPrice(md, sel.days, cfg);
    const okD = sel.days >= 1 && sel.days <= maxD && !u.err;
    const sub0 = okD ? cv(u.total * sel.qty) : 0;
    const afterQd = qdApply(sub0, "real", sel.qty);
    const afterPromo = (sel.promoRes && sel.promoRes.ok && sel.promoRes.kind === "discount" && sel.promoRes.use_promo && sel.promoRes.price != null) ? N(sel.promoRes.price) : afterQd;
    const promoSaved = Math.max(0, afterQd - afterPromo);
    const blueUsed = blueCalc(afterPromo, sel.useBlue);
    const pay = Math.max(0, afterPromo - blueUsed);
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, pay - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

    let html = "";
    if (cat.test && cat.test.on) {
      const testRaw = Math.max(0, Math.floor(N(cat.test.price)));
      html += `<div class="cba-card" style="border-color:var(--ok)"><div class="cba-row">
        <div><b>🧪 ${esc(L("Thuê thử máy thật", "Real phone trial"))} (${N(cat.test.hours) || 2}h)</b>
        <div class="cba-muted">${xsRnPriceHtml(testRaw, "real")}</div></div>
        <button type="button" class="cba-btn sm" data-ract="real-test">${esc(L("Thuê thử", "Try now"))}</button>
      </div></div>`;
    }
    html += `<div class="cba-card">
      <div class="cba-sec" style="margin-top:0">${esc(L("Chọn mẫu máy thật", "Select model"))}</div>
      <div class="cba-list">${models.map(m => `<button type="button" class="cba-mbtn${m.id === sel.model ? "" : ""}" style="${m.id === sel.model ? "border-color:var(--blue);box-shadow:0 0 0 1px var(--blue)" : ""}" data-rreal="model" data-v="${esc(m.id)}">
        <span><b>📲 ${esc(m.name)}</b><div class="cba-muted">Android ${esc(m.android || "")} · ${esc(vnd(cv(m.from_day || m.price_day)))}/${esc(L("ngày", "day"))}</div></span>
      </button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Số ngày", "Days"))}</div>
      <div class="cba-chips">${chips.map(d => `<button type="button" class="cba-chip${d === sel.days ? " on" : ""}" data-rreal="days" data-v="${d}">${d} ${esc(L("ngày", "d"))}</button>`).join("")}</div>
      <input type="number" inputmode="numeric" min="1" max="${maxD}" class="cba-in" id="cba-rrl-days" value="${sel.days}">
      <div class="cba-sec">${esc(L("Số lượng", "Quantity"))}</div>
      <div class="cba-chips">${[1, 2, 3, 5].map(q => `<button type="button" class="cba-chip${q === sel.qty ? " on" : ""}" data-rreal="qty" data-v="${q}">${q}</button>`).join("")}</div>
      <div class="cba-inrow" style="margin-top:10px">
        <input type="text" class="cba-in" id="cba-rrl-promo" maxlength="40" value="${esc(sel.promo)}" placeholder="${esc(L("Mã giảm giá", "Promo code"))}">
        <button type="button" class="cba-btn ghost" data-ract="real-promo">${esc(L("Áp dụng", "Apply"))}</button>
      </div>
      ${sel.promoRes ? `<div class="${sel.promoRes.ok ? "cba-ok" : "cba-err"}" style="min-height:0">${sel.promoRes.ok ? esc(L("✓ Đã áp dụng mã", "✓ Promo applied")) : esc(fmtErr(sel.promoRes.err || "PROMO_INVALID"))}</div>` : ""}
      ${S.blue && S.blue.on && S.blue.can_use && N(S.blue.blue) > 0 ? `<label class="cba-row" style="margin-top:10px;padding:10px;border-radius:12px;background:var(--card2)">
        <span>💎 ${esc(L("Dùng điểm Blue", "Use Blue points"))}</span><input type="checkbox" class="tg" id="cba-rrl-blue"${sel.useBlue ? " checked" : ""}>
      </label>` : ""}
      <div style="margin-top:12px">
        ${promoSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá (mã)", "Promo discount"))}</span><span style="color:var(--ok)">−${esc(vnd(promoSaved))}</span></div>` : ""}
        ${blueUsed > 0 ? `<div class="cba-sum"><span>💎 Blue</span><span style="color:var(--ok)">−${esc(vnd(blueUsed))}</span></div>` : ""}
        <div class="cba-sum"><span>${esc(L("Tổng thanh toán", "Total"))}</span><b>${okD ? esc(vnd(pay)) : "—"}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư", "Balance"))}</span><span class="cba-bal-live">${esc(vnd(bal))}</span></div>
      </div>
      <div class="cba-err" id="cba-rrl-err">${u.err ? esc(u.err) : ""}</div>
      ${missing > 0 && okD
        ? `<button type="button" class="cba-btn warn wide" data-ract="go-topup" data-amt="${topNeed}">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" data-ract="real-buy"${!okD ? " disabled" : ""}>🛒 ${esc(L("Thanh toán & thuê máy", "Pay & rent"))}</button>`}
    </div>`;
    return html;
  }

  function renderRentPc() {
    const info = S.pcInfo, prod = S.pcProd;
    if (!info || info.on !== true || S.site.pc_maint) {
      return `<div class="cba-card"><div class="cba-warn-box">🛠️ ${esc(S.site.pc_maint_msg || L("VPS GPU hiện đang tạm tắt hoặc bảo trì.", "GPU VPS shop is currently unavailable."))}</div></div>`;
    }
    const osList = A(info.os), plans = A(prod && prod.plans).filter(x => N(x.days) > 0).sort((a, b) => N(a.days) - N(b.days));
    const sel = S.rentPc;
    if (!osList.some(o => o.id === sel.os) && osList.length) sel.os = (osList.find(o => o.fast) || osList[0]).id;
    if (!plans.some(x => N(x.days) === sel.days) && plans.length) sel.days = N(plans[0].days);
    const pl = plans.find(x => N(x.days) === sel.days);
    const base = pl ? xsApply(cv(pl.price), "prod:" + prod.id) : 0;
    const pay = (sel.promoRes && sel.promoRes.ok && sel.promoRes.kind === "discount" && sel.promoRes.use_promo && sel.promoRes.price != null) ? N(sel.promoRes.price) : base;
    const promoSaved = Math.max(0, base - pay);
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, pay - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

    return `<div class="cba-card">
      <b>🖥 ${esc((prod && prod.name) || "VPS GPU")}</b>
      <div class="cba-sec">${esc(L("Chọn hệ điều hành", "Choose OS"))}</div>
      <div class="cba-chips">${osList.map(o => `<button type="button" class="cba-chip${o.id === sel.os ? " on" : ""}" data-rpc="os" data-v="${esc(o.id)}">${esc(o.name || o.id)}${o.fast ? " ⚡" : ""}</button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Chọn thời gian thuê", "Rental duration"))}</div>
      <div class="cba-chips">${plans.map(x => `<button type="button" class="cba-chip${N(x.days) === sel.days ? " on" : ""}" data-rpc="days" data-v="${N(x.days)}">${N(x.days)} ${esc(L("ngày", "d"))} · ${esc(vnd(xsApply(cv(x.price), "prod:" + prod.id)))}</button>`).join("")}</div>
      <div class="cba-inrow" style="margin-top:10px">
        <input type="text" class="cba-in" id="cba-rpc-promo" maxlength="40" value="${esc(sel.promo)}" placeholder="${esc(L("Mã giảm giá", "Promo code"))}">
        <button type="button" class="cba-btn ghost" data-ract="pc-promo">${esc(L("Áp dụng", "Apply"))}</button>
      </div>
      ${sel.promoRes ? `<div class="${sel.promoRes.ok ? "cba-ok" : "cba-err"}" style="min-height:0">${sel.promoRes.ok ? esc(L("✓ Đã áp dụng mã", "✓ Promo applied")) : esc(fmtErr(sel.promoRes.err || "PROMO_INVALID"))}</div>` : ""}
      <label class="cba-row" style="margin-top:8px;padding:10px;border-radius:12px;background:var(--card2)">
        <span>🔄 ${esc(L("Tự gia hạn", "Auto-renew"))}</span>
        <input type="checkbox" class="tg" id="cba-rpc-ar"${sel.autoRenew ? " checked" : ""}>
      </label>
      <div style="margin-top:12px">
        ${promoSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giảm giá (mã)", "Promo discount"))}</span><span style="color:var(--ok)">−${esc(vnd(promoSaved))}</span></div>` : ""}
        <div class="cba-sum"><span>${esc(L("Tổng thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư", "Balance"))}</span><span class="cba-bal-live">${esc(vnd(bal))}</span></div>
      </div>
      <div class="cba-err" id="cba-rpc-err"></div>
      ${missing > 0
        ? `<button type="button" class="cba-btn warn wide" data-ract="go-topup" data-amt="${topNeed}">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" data-ract="pc-buy"${!pl || !sel.os ? " disabled" : ""}>🛒 ${esc(L("Thanh toán & thuê VPS GPU", "Pay & rent GPU VPS"))}</button>`}
    </div>`;
  }

  function renderRentVm() {
    const info = S.vmInfo;
    if (!info || info.sell !== true || info.maint || S.site.vm_maint) {
      return `<div class="cba-card"><div class="cba-warn-box">🛠️ ${esc(S.site.vm_maint_msg || L("VPS NVMe hiện đang tạm tắt hoặc bảo trì.", "NVMe VPS shop is currently unavailable."))}</div></div>`;
    }
    const plans = A(info.plans).filter(p => A(p.prices).length);
    if (!plans.length) return `<div class="cba-card"><div class="cba-muted">${esc(L("Chưa có gói VPS NVMe.", "No NVMe VPS plans."))}</div></div>`;
    const sel = S.rentVm;
    if (!plans.some(p => p.id === sel.plan)) sel.plan = (plans.find(p => p.free) || plans[0]).id;
    const plan = plans.find(p => p.id === sel.plan) || plans[0];
    const imgs = A(info.images).filter(i => i && N(i.min_ram) <= N(plan.ram_mb) && N(i.min_disk) <= N(plan.disk_gb));
    if (!imgs.some(i => i.id === sel.image) && imgs.length) sel.image = imgs[0].id;
    const prices = A(plan.prices).sort((a, b) => N(a.days) - N(b.days));
    if (!prices.some(x => N(x.days) === sel.days) && prices.length) sel.days = N((prices.find(x => N(x.days) === 30) || prices[0]).days);
    const pr = prices.find(x => N(x.days) === sel.days);
    const pay = pr ? xsApply(cv(pr.price), "vm") : 0;
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, pay - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

    return `<div class="cba-card">
      <div class="cba-sec" style="margin-top:0">${esc(L("Chọn gói VPS NVMe", "Choose NVMe plan"))}</div>
      <div class="cba-list">${plans.map(p => `<button type="button" class="cba-mbtn" style="${p.id === sel.plan ? "border-color:var(--blue);box-shadow:0 0 0 1px var(--blue)" : ""}" data-rvm="plan" data-v="${esc(p.id)}"${p.free ? "" : " disabled"}>
        <span><b>💽 ${esc(p.name)}</b><div class="cba-muted">${N(p.cores)} vCPU · ${Math.round(N(p.ram_mb) / 1024)}GB RAM · ${N(p.disk_gb)}GB NVMe${p.free ? "" : " · " + esc(L("Hết chỗ", "Full"))}</div></span>
      </button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Hệ điều hành", "OS image"))}</div>
      <div class="cba-chips">${imgs.map(i => `<button type="button" class="cba-chip${i.id === sel.image ? " on" : ""}" data-rvm="image" data-v="${esc(i.id)}">${esc(i.name || i.id)}</button>`).join("")}</div>
      <div class="cba-sec">${esc(L("Thời gian thuê", "Duration"))}</div>
      <div class="cba-chips">${prices.map(x => `<button type="button" class="cba-chip${N(x.days) === sel.days ? " on" : ""}" data-rvm="days" data-v="${N(x.days)}">${N(x.days)} ${esc(L("ngày", "d"))} · ${esc(vnd(xsApply(cv(x.price), "vm")))}</button>`).join("")}</div>
      <input type="text" class="cba-in" id="cba-rvm-promo" maxlength="40" value="${esc(sel.promo)}" placeholder="${esc(L("Mã giảm giá (nếu có)", "Promo code (optional)"))}">
      <label class="cba-row" style="margin-top:8px;padding:10px;border-radius:12px;background:var(--card2)">
        <span>🔄 ${esc(L("Tự gia hạn", "Auto-renew"))}</span>
        <input type="checkbox" class="tg" id="cba-rvm-ar"${sel.autoRenew ? " checked" : ""}>
      </label>
      <div style="margin-top:12px">
        <div class="cba-sum"><span>${esc(L("Tổng thanh toán", "Total"))}</span><b>${esc(vnd(pay))}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
      </div>
      <div class="cba-err" id="cba-rvm-err"></div>
      ${!sel.promo && missing > 0
        ? `<button type="button" class="cba-btn warn wide" data-ract="go-topup" data-amt="${topNeed}">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" data-ract="vm-buy"${!pr || !sel.image ? " disabled" : ""}>🛒 ${esc(L("Thanh toán & thuê VPS NVMe", "Pay & rent NVMe VPS"))}</button>`}
    </div>`;
  }

  function showOrderSuccess() {
    const body = openSheet("🎉 " + L("Đã thuê xong", "Order placed"),
      `<div class="cba-card" style="text-align:center">
        <div style="font-size:40px;margin-bottom:8px">✅</div>
        <b>${esc(L("Đã thuê xong — máy đang được tạo (1–3 phút)", "Order placed — creating your machine (1–3 min)"))}</b>
        <div class="cba-muted" style="margin-top:6px">${esc(L("Bạn có thể vào mục Máy của tôi để theo dõi và mở máy ngay khi sẵn sàng.", "Open My phones to watch progress and launch as soon as ready."))}</div>
      </div>
      <button type="button" class="cba-btn wide" id="cba-ord-mine">📱 ${esc(L("Xem máy", "View my machines"))}</button>`);
    $("cba-ord-mine").addEventListener("click", async () => {
      closeSheet();
      openTab("mine");
      await refreshMachinesKeepScroll();
    });
  }

  /* ---- M6: Sheet xác nhận thuê thử (tránh trừ tiền 1 chạm) ---- */
  async function openCpTestConfirm() {
    if (!SHOP) return;
    await Promise.all([loadConfig(false), loadProfile(true)]);
    if (!cpTestLive()) return toast(fmtErr("TEST_OFF"), null, 4000);
    const tc = cpTestCfg();
    const basePrice = Math.max(0, Math.floor(N(tc.price)));
    const salePct = xsRnPct("cp");
    const price = xsRn(basePrice, "cp");
    const saleSaved = Math.max(0, basePrice - price);
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, price - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);
    const lst = cpAndList();
    let andVer = String(tc.android || "").trim();
    if (!andVer || lst.indexOf(andVer) < 0) {
      const fit = v => { const l = cpAndLim(v); return N(tc.ram) <= l.ram && N(tc.cpu) <= l.cpu; };
      andVer = fit(S.rentCp.android) ? S.rentCp.android : (lst.find(fit) || S.rentCp.android || lst[0] || "12");
    }
    const fps = N(tc.cpu) < 4 && S.rentCp.fps > 60 ? 60 : (S.rentCp.fps || 30);

    const body = openSheet("🧪 " + (tc.name || L("Thuê thử máy đám mây", "Cloud phone test plan")),
      `<div class="cba-card">
        <b>${esc(tc.name || L("Gói test trải nghiệm", "Test plan"))}</b>
        <div class="cba-muted" style="margin-top:4px">Android ${esc(andVer)} · ${N(tc.ram)}GB RAM · ${N(tc.cpu)} ${esc(L("nhân", "cores"))} · ${N(tc.days)} ${esc(L("ngày", "days"))} · ${fps} FPS</div>
      </div>
      <div class="cba-card">
        ${saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(basePrice))}</span></div>${xsSaleRow(saleSaved, salePct)}` : ""}
        <div class="cba-sum"><span>${esc(L("Giá gói thử", "Test plan price"))}</span><b>${esc(vnd(price))}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư hiện tại", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
        <div class="cba-sum"><span>${esc(L("Số dư sau khi trả", "Balance after"))}</span><span style="color:${bal - price < 0 ? "var(--bad)" : "var(--ok)"}">${esc(vnd(bal - price))}</span></div>
      </div>
      <div class="cba-err" id="cba-cpt-err"></div>
      ${missing > 0
        ? `<button type="button" class="cba-btn warn wide" id="cba-cpt-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" id="cba-cpt-go">🧪 ${esc(L("Xác nhận thuê thử · ", "Confirm trial · ") + vnd(price))}</button>`}`);
    const tb = body.querySelector("#cba-cpt-top");
    if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
    const gb = body.querySelector("#cba-cpt-go");
    if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
      const el = body.querySelector("#cba-cpt-err"); if (el) el.textContent = "";
      const r = await rpc("cloudphone_order_test", { p_android: andVer, p_res: S.rentCp.res, p_fps: fps, p_name: null });
      if (r.error) { if (el) el.textContent = fmtErr(r.error); return; }
      closeSheet();
      await refreshMachinesKeepScroll();
      showOrderSuccess();
    }));
  }

  async function openRealTestConfirm() {
    if (!SHOP) return;
    await Promise.all([loadConfig(false), loadProfile(true), loadRealCatalog(false)]);
    const cat = S.realCat;
    if (!cat || !cat.test || !cat.test.on) return toast(fmtErr("REAL_TEST_OFF"), null, 4000);
    const md = A(cat.models).find(m => m && m.id === S.rentReal.model);
    const basePrice = Math.max(0, Math.floor(N(cat.test.price)));
    const salePct = xsRnPct("real");
    const price = xsRn(basePrice, "real");
    const saleSaved = Math.max(0, basePrice - price);
    const hrs = N(cat.test.hours) || 2;
    const bal = N(S.profile && S.profile.balance);
    const missing = Math.max(0, price - bal);
    const topNeed = Math.max(N(S.site.minTop) || 10000, Math.ceil(missing / 1000) * 1000);

    const body = openSheet("🧪 " + L("Thuê thử máy thật", "Real phone trial"),
      `<div class="cba-card">
        <b>📲 ${esc((md && md.name) || S.rentReal.model || L("Máy thật", "Real phone"))}</b>
        <div class="cba-muted" style="margin-top:4px">${esc(L("Thời lượng dùng thử: ", "Trial duration: "))}<b>${hrs} ${esc(L("giờ", "hours"))}</b></div>
      </div>
      <div class="cba-card">
        ${saleSaved > 0 ? `<div class="cba-sum"><span>${esc(L("Giá gốc", "Price"))}</span><span>${esc(vnd(basePrice))}</span></div>${xsSaleRow(saleSaved, salePct)}` : ""}
        <div class="cba-sum"><span>${esc(L("Giá thuê thử", "Trial price"))}</span><b>${esc(vnd(price))}</b></div>
        <div class="cba-sum"><span>${esc(L("Số dư hiện tại", "Balance"))}</span><span>${esc(vnd(bal))}</span></div>
        <div class="cba-sum"><span>${esc(L("Số dư sau khi trả", "Balance after"))}</span><span style="color:${bal - price < 0 ? "var(--bad)" : "var(--ok)"}">${esc(vnd(bal - price))}</span></div>
      </div>
      <div class="cba-err" id="cba-rlt-err"></div>
      ${missing > 0
        ? `<button type="button" class="cba-btn warn wide" id="cba-rlt-top">💳 ${esc(L("Nạp thêm ", "Top up ") + vnd(topNeed))}</button>`
        : `<button type="button" class="cba-btn wide" id="cba-rlt-go">🧪 ${esc(L("Xác nhận thuê thử · ", "Confirm trial · ") + vnd(price))}</button>`}`);
    const tb = body.querySelector("#cba-rlt-top");
    if (tb) tb.addEventListener("click", () => { closeSheet(); openTopupSheet(topNeed); });
    const gb = body.querySelector("#cba-rlt-go");
    if (gb) gb.addEventListener("click", () => runBusy(gb, async () => {
      const el = body.querySelector("#cba-rlt-err"); if (el) el.textContent = "";
      const r = await rpc("realphone_order_test", { p_model: S.rentReal.model, p_name: null });
      if (r.error) { if (el) el.textContent = fmtErr(r.error); return; }
      closeSheet();
      await refreshMachinesKeepScroll();
      showOrderSuccess();
    }));
  }

  async function onRentClick(e) {
    const segBtn = e.target.closest("[data-rseg]");
    if (segBtn) {
      S.rentSeg = segBtn.dataset.rseg;
      const box = $("cba-p-rent");
      if (box) box.innerHTML = skelHtml();
      await loadRentSegment(S.rentSeg, false);
      renderRent();
      return;
    }
    const tierBtn = e.target.closest("[data-rtier]");
    if (tierBtn) {
      const list = (Array.isArray(S.site.cp_tiers) && S.site.cp_tiers.length ? S.site.cp_tiers : CPT_DEF);
      const t = list.find(x => x && String(x.id) === tierBtn.dataset.rtier);
      if (t) {
        S.rentCp.ram = N(t.ram); S.rentCp.cpu = N(t.cpu); S.rentCp.fps = N(t.fps) || 30;
        if (t.res) S.rentCp.res = t.res;
        S.rentCp.promoRes = null; S.rentCp.promoKey = "";
        renderRent();
      }
      return;
    }
    const cpBtn = e.target.closest("[data-rcp]");
    if (cpBtn && !cpBtn.disabled) {
      const k = cpBtn.dataset.rcp, v = cpBtn.dataset.v;
      S.rentCp[k] = k === "android" ? v : +v;
      S.rentCp.promoRes = null; S.rentCp.promoKey = "";
      renderRent();
      return;
    }
    const rlBtn = e.target.closest("[data-rreal]");
    if (rlBtn) {
      const k = rlBtn.dataset.rreal, v = rlBtn.dataset.v;
      S.rentReal[k] = k === "model" ? v : +v;
      S.rentReal.promoRes = null; S.rentReal.promoKey = "";
      renderRent();
      return;
    }
    const pcBtn = e.target.closest("[data-rpc]");
    if (pcBtn) {
      const k = pcBtn.dataset.rpc, v = pcBtn.dataset.v;
      S.rentPc[k] = k === "days" ? +v : v;
      S.rentPc.promoRes = null; S.rentPc.promoKey = "";
      renderRent();
      return;
    }
    const vmBtn = e.target.closest("[data-rvm]");
    if (vmBtn && !vmBtn.disabled) {
      const k = vmBtn.dataset.rvm, v = vmBtn.dataset.v;
      S.rentVm[k] = k === "days" ? +v : v;
      renderRent();
      return;
    }
    const act = e.target.closest("[data-ract]");
    if (!act) return;
    const a = act.dataset.ract;

    if (a === "go-topup") {
      S.topupAmt = N(act.dataset.amt) || 50000;
      openTab("topup");
      if (S.rendered.topup) renderTopup();
      return;
    }
    if (a === "cp-promo") {
      return runBusy(act, async () => {
        const code = normCode($("cba-rcp-promo") && $("cba-rcp-promo").value);
        S.rentCp.promo = code;
        if (!code) { S.rentCp.promoRes = null; S.rentCp.promoKey = ""; renderRent(); return; }
        const r = await rpc("promo_check", { p_code: code, p_scope: "cp_new", p_ram: S.rentCp.ram, p_cpu: S.rentCp.cpu, p_days: S.rentCp.days, p_qty: S.rentCp.qty });
        S.rentCp.promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        S.rentCp.promoKey = JSON.stringify([code, "cp_new", S.rentCp.ram, S.rentCp.cpu, S.rentCp.days, S.rentCp.qty]);
        renderRent();
      });
    }
    if (a === "cp-test") {
      return openCpTestConfirm();
    }
    if (a === "cp-buy") {
      return runBusy(act, async () => {
        const err = $("cba-rcp-err"); if (err) err.textContent = "";
        const pr = S.pricing || CP_DEF, s = S.rentCp;
        if (N(pr.max_per_user) > 0) {
          const have = A(WALL && WALL.rows).filter(x => !x.shared && ["pending", "creating", "active", "expired", "cancelling"].indexOf(x.status) >= 0).length;
          if (have + s.qty > N(pr.max_per_user)) {
            if (err) err.textContent = L(`Tài khoản tối đa ${pr.max_per_user} máy (đang có ${have}).`, `Max ${pr.max_per_user} phones per account (you have ${have}).`);
            return;
          }
        }
        const curCode = normCode(($("cba-rcp-promo") && $("cba-rcp-promo").value) || s.promo);
        const curKey = JSON.stringify([curCode, "cp_new", s.ram, s.cpu, s.days, s.qty]);
        const pm = await ensurePromo({
          inpId: "cba-rcp-promo", code: curCode, res: s.promoRes, key: s.promoKey, curKey,
          rpcName: "promo_check", args: { p_scope: "cp_new", p_ram: s.ram, p_cpu: s.cpu, p_days: s.days, p_qty: s.qty },
          setCode: c => { s.promo = c; }, setRes: (res, k) => { s.promoRes = res; s.promoKey = k; },
          redraw: renderRent, errId: "cba-rcp-err"
        });
        if (!pm.ok) return;
        const baseSub = cv(cpPerDay(s.ram, s.cpu) * s.days) * s.qty;
        const afterQd = qdApply(baseSub, "cp", s.qty);
        const afterPromo = (pm.res && pm.res.ok && pm.res.kind === "discount" && pm.res.use_promo && pm.res.price != null) ? N(pm.res.price) : afterQd;
        const bu = blueCalc(afterPromo, s.useBlue);
        const r = await rpc("cloudphone_order_custom", Object.assign(
          { p_ram: s.ram, p_cpu: s.cpu, p_days: s.days, p_res: s.res, p_name: null, p_fps: s.fps, p_qty: s.qty, p_android: s.android || "12" },
          pm.useCode ? { p_promo: pm.useCode } : {},
          bu > 0 ? { p_blue: true } : {}
        ));
        if (r.error) { const el = $("cba-rcp-err"); if (el) el.textContent = fmtErr(r.error); return; }
        if (s.autoRenew) {
          try { await rpc("auto_renew_set", { p_kind: "cp", p_target: "__latest__", p_enabled: true, p_days: s.days || 30 }); } catch (ex) {}
        }
        s.promo = ""; s.promoRes = null; s.promoKey = ""; s.useBlue = false;
        await refreshMachinesKeepScroll();
        showOrderSuccess();
      });
    }
    if (a === "real-promo") {
      return runBusy(act, async () => {
        const code = normCode($("cba-rrl-promo") && $("cba-rrl-promo").value);
        S.rentReal.promo = code;
        if (!code) { S.rentReal.promoRes = null; S.rentReal.promoKey = ""; renderRent(); return; }
        const r = await rpc("realphone_promo_check", { p_code: code, p_scope: "cp_new", p_model: S.rentReal.model, p_days: S.rentReal.days, p_qty: S.rentReal.qty });
        S.rentReal.promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        S.rentReal.promoKey = JSON.stringify([code, "cp_new", S.rentReal.model, S.rentReal.days, S.rentReal.qty]);
        renderRent();
      });
    }
    if (a === "real-test") {
      return openRealTestConfirm();
    }
    if (a === "real-buy") {
      return runBusy(act, async () => {
        const err = $("cba-rrl-err"); if (err) err.textContent = "";
        const s = S.rentReal;
        const curCode = normCode(($("cba-rrl-promo") && $("cba-rrl-promo").value) || s.promo);
        const curKey = JSON.stringify([curCode, "cp_new", s.model, s.days, s.qty]);
        const pm = await ensurePromo({
          inpId: "cba-rrl-promo", code: curCode, res: s.promoRes, key: s.promoKey, curKey,
          rpcName: "realphone_promo_check", args: { p_scope: "cp_new", p_model: s.model, p_days: s.days, p_qty: s.qty },
          setCode: c => { s.promo = c; }, setRes: (res, k) => { s.promoRes = res; s.promoKey = k; },
          redraw: renderRent, errId: "cba-rrl-err"
        });
        if (!pm.ok) return;
        const md = A(S.realCat && S.realCat.models).find(m => m && m.id === s.model);
        const u = md ? dpPrice(md, s.days, dpActive()) : { total: 0 };
        const afterQd = qdApply(cv(N(u.total) * s.qty), "real", s.qty);
        const afterPromo = (pm.res && pm.res.ok && pm.res.kind === "discount" && pm.res.use_promo && pm.res.price != null) ? N(pm.res.price) : afterQd;
        const bu = blueCalc(afterPromo, s.useBlue);
        const r = await rpc("realphone_order", Object.assign(
          { p_model: s.model, p_days: s.days, p_name: null },
          s.qty > 1 ? { p_qty: s.qty } : {},
          pm.useCode ? { p_promo: pm.useCode } : {},
          bu > 0 ? { p_blue: true } : {}
        ));
        if (r.error) { const el = $("cba-rrl-err"); if (el) el.textContent = fmtErr(r.error); return; }
        s.promo = ""; s.promoRes = null; s.promoKey = ""; s.useBlue = false;
        await refreshMachinesKeepScroll();
        showOrderSuccess();
      });
    }
    if (a === "pc-promo") {
      return runBusy(act, async () => {
        const code = normCode($("cba-rpc-promo") && $("cba-rpc-promo").value);
        S.rentPc.promo = code;
        if (!code || !S.pcProd) { S.rentPc.promoRes = null; S.rentPc.promoKey = ""; renderRent(); return; }
        const r = await rpc("promo_check", { p_code: code, p_scope: "vps_new", p_product: S.pcProd.id, p_days: S.rentPc.days, p_qty: 1 });
        S.rentPc.promoRes = r.error ? { ok: false, err: r.error.message } : O(r.data);
        S.rentPc.promoKey = JSON.stringify([code, "vps_new", S.pcProd.id, S.rentPc.days]);
        renderRent();
      });
    }
    if (a === "pc-buy") {
      return runBusy(act, async () => {
        const err = $("cba-rpc-err"); if (err) err.textContent = "";
        const s = S.rentPc;
        const curCode = normCode(($("cba-rpc-promo") && $("cba-rpc-promo").value) || s.promo);
        const curKey = JSON.stringify([curCode, "vps_new", S.pcProd && S.pcProd.id, s.days]);
        const pm = await ensurePromo({
          inpId: "cba-rpc-promo", code: curCode, res: s.promoRes, key: s.promoKey, curKey,
          rpcName: "promo_check", args: { p_scope: "vps_new", p_product: S.pcProd.id, p_days: s.days, p_qty: 1 },
          setCode: c => { s.promo = c; }, setRes: (res, k) => { s.promoRes = res; s.promoKey = k; },
          redraw: renderRent, errId: "cba-rpc-err"
        });
        if (!pm.ok) return;
        const r = await rpc("pc_buy", Object.assign(
          { p_product: S.pcProd.id, p_days: s.days, p_os: s.os },
          pm.useCode ? { p_promo: pm.useCode } : {}
        ));
        if (r.error) { const el = $("cba-rpc-err"); if (el) el.textContent = fmtErr(r.error); return; }
        if (s.autoRenew) {
          try { await rpc("auto_renew_set", { p_kind: "pc", p_target: (r.data && r.data.pc) ? String(r.data.pc) : "__latest__", p_enabled: true, p_days: s.days || 30 }); } catch (ex) {}
        }
        s.promo = ""; s.promoRes = null; s.promoKey = "";
        await refreshMachinesKeepScroll();
        showOrderSuccess();
      });
    }
    if (a === "vm-buy") {
      return runBusy(act, async () => {
        const err = $("cba-rvm-err"); if (err) err.textContent = "";
        const s = S.rentVm;
        const r = await rpc("vm_buy", Object.assign(
          { p_plan: s.plan, p_image: s.image, p_days: s.days },
          s.promo ? { p_promo: s.promo } : {}
        ));
        if (r.error) { if (err) err.textContent = fmtErr(r.error); return; }
        if (s.autoRenew) {
          try { await rpc("auto_renew_set", { p_kind: "vm", p_target: (r.data && r.data.id) ? String(r.data.id) : "__latest__", p_enabled: true, p_days: s.days || 30 }); } catch (ex) {}
        }
        await refreshMachinesKeepScroll();
        showOrderSuccess();
      });
    }
  }

  function onRentInput(e) {
    const id = e.target && e.target.id;
    if (id === "cba-rcp-promo") {
      const had = !!S.rentCp.promoRes;
      S.rentCp.promo = normCode(e.target.value);
      S.rentCp.promoRes = null; S.rentCp.promoKey = "";
      if (had) { const pos = e.target.selectionStart; renderRent(); restoreInputFocus(id, pos); }
    } else if (id === "cba-rrl-promo") {
      const had = !!S.rentReal.promoRes;
      S.rentReal.promo = normCode(e.target.value);
      S.rentReal.promoRes = null; S.rentReal.promoKey = "";
      if (had) { const pos = e.target.selectionStart; renderRent(); restoreInputFocus(id, pos); }
    } else if (id === "cba-rpc-promo") {
      const had = !!S.rentPc.promoRes;
      S.rentPc.promo = normCode(e.target.value);
      S.rentPc.promoRes = null; S.rentPc.promoKey = "";
      if (had) { const pos = e.target.selectionStart; renderRent(); restoreInputFocus(id, pos); }
    } else if (id === "cba-rvm-promo") {
      S.rentVm.promo = normCode(e.target.value);
    }
  }
  function onRentChange(e) {
    const id = e.target && e.target.id;
    if (id === "cba-rcp-days") { const v = Math.floor(+e.target.value || 0); if (v >= 1) { S.rentCp.days = v; S.rentCp.promoRes = null; S.rentCp.promoKey = ""; renderRent(); } }
    else if (id === "cba-rcp-res") { S.rentCp.res = e.target.value; }
    else if (id === "cba-rcp-blue") { S.rentCp.useBlue = e.target.checked; renderRent(); }
    else if (id === "cba-rcp-ar") { S.rentCp.autoRenew = e.target.checked; }
    else if (id === "cba-rrl-days") { const v = Math.floor(+e.target.value || 0); if (v >= 1) { S.rentReal.days = v; S.rentReal.promoRes = null; S.rentReal.promoKey = ""; renderRent(); } }
    else if (id === "cba-rrl-blue") { S.rentReal.useBlue = e.target.checked; renderRent(); }
    else if (id === "cba-rpc-ar") { S.rentPc.autoRenew = e.target.checked; }
    else if (id === "cba-rvm-ar") { S.rentVm.autoRenew = e.target.checked; }
  }

  /* ==========================================================================
     3.4 NẠP TIỀN (topup) — SHOP ONLY
     ========================================================================== */
  async function loadTopupHistory(force) {
    if (!S.uid) await loadProfile(false);
    if (!S.uid) return [];
    if (!force && S.topups && Date.now() - S.topupsAt < TAB_TTL) return S.topups;
    const r = await timedOp(
      sb.from("topups").select("memo,amount,status,via,created_at").eq("user_id", S.uid).order("created_at", { ascending: false }).limit(50),
      12000
    );
    if (r && !r.error && Array.isArray(r.data)) { S.topups = r.data; S.topupsAt = Date.now(); }
    return S.topups || [];
  }

  function stopTopupPolls() {
    clearInterval(S.topupPoll); S.topupPoll = 0;
    clearInterval(S.cryptoPoll); S.cryptoPoll = 0;
  }

  function renderTopup() {
    if (!SHOP) return;
    const box = $("cba-p-topup");
    if (!box) return;
    const amts = [20000, 50000, 100000, 200000, 500000, 1000000, 2000000, 5000000];
    const minTop = N(S.site.minTop) || 10000;
    const rate = N(S.site.rate) || 25000;
    const hist = A(S.topups);

    let html = `<div class="cba-card">
      <b>💳 ${esc(L("Nạp tiền chuyển khoản (VietQR)", "Bank transfer (VietQR)"))}</b>
      <div class="cba-muted" style="margin:3px 0 8px">${esc(L("Tự động cộng tiền sau 5–30 giây. Tối thiểu ", "Auto-credited in 5–30s. Minimum ") + vnd(minTop))}</div>
      <div class="cba-chips">${amts.map(v => `<button type="button" class="cba-chip${v === S.topupAmt ? " on" : ""}" data-tpa="${v}">${v >= 1000000 ? (v / 1000000) + "M" : (v / 1000) + "k"}</button>`).join("")}</div>
      <input type="text" inputmode="numeric" class="cba-in" id="cba-tp-in" value="${esc(fmtNum(S.topupAmt))}" placeholder="${esc(L("Nhập số tiền (VNĐ)", "Amount (VND)"))}">
      <div class="cba-err" id="cba-tp-err"></div>
      <button type="button" class="cba-btn wide" id="cba-tp-make" style="margin-top:8px" data-tpact="bank">🏦 ${esc(L("Tạo mã QR chuyển khoản", "Create VietQR"))}</button>
      <div id="cba-tp-qrarea"></div>
    </div>`;

    // Crypto collapsed section (idx:6888-6975)
    html += `<details class="cba-card" id="cba-cr-det">
      <summary style="font-weight:700;cursor:pointer">💱 ${esc(L("Nạp bằng USDT / LTC", "Top up with USDT / LTC"))}</summary>
      <div style="margin-top:10px">
        <div class="cba-chips">
          <button type="button" class="cba-chip${S.cryptoCoin === "usdttrc20" ? " on" : ""}" data-coin="usdttrc20">USDT (TRC20 · min $10)</button>
          <button type="button" class="cba-chip${S.cryptoCoin === "ltc" ? " on" : ""}" data-coin="ltc">LTC (min $1)</button>
        </div>
        <input type="number" inputmode="decimal" min="${S.cryptoCoin === "ltc" ? 1 : 10}" step="0.01" class="cba-in" id="cba-cr-usd" value="${S.cryptoUsd}" placeholder="USD">
        <div class="cba-muted" style="margin-top:5px" id="cba-cr-vnd">≈ ${esc(vnd(Math.round(S.cryptoUsd * rate)))} (1 USD = ${esc(vnd(rate))})</div>
        <div class="cba-err" id="cba-cr-err"></div>
        <button type="button" class="cba-btn ghost wide" style="margin-top:8px" data-tpact="crypto">${esc(L("Tạo thanh toán Crypto", "Create Crypto payment"))}</button>
        <div id="cba-cr-area"></div>
      </div>
    </details>`;

    // History
    html += `<div class="cba-sec">📜 ${esc(L("Lịch sử nạp tiền", "Top-up history"))}</div>
      <div class="cba-card">${hist.length ? `<div class="cba-list">${hist.map(x => `<div class="cba-item">
        <div class="cba-item-l"><b>${esc(x.memo || "")}</b><small>${esc(fmtDate(x.created_at))}${x.via === "play" ? " · Google Play" : ""}</small></div>
        <div style="text-align:right"><b style="color:${x.status === "done" ? "var(--ok)" : "var(--warn)"}">${x.status === "done" ? "+" : ""}${esc(vnd(x.amount))}</b><div class="cba-muted" style="font-size:11px">${esc(x.status === "done" ? L("Thành công", "Done") : L("Chờ CK", "Pending"))}</div></div>
      </div>`).join("")}</div>` : `<div class="cba-muted">${esc(L("Chưa có giao dịch nạp tiền nào.", "No top-ups yet."))}</div>`}</div>`;

    box.innerHTML = html;
    if (S.topupCur) {
      paintBankQr($("cba-tp-qrarea"), S.topupCur);
      if (!S.topupCur.done && !S.topupPoll) startBankPoll(S.topupCur, () => $("cba-tp-stat"));
    }
    if (S.cryptoCur) {
      paintCryptoQr($("cba-cr-area"), S.cryptoCur);
      if (!S.cryptoCur.done && !S.cryptoPoll) startCryptoPoll(S.cryptoCur);
    }
  }

  async function paintBankQr(container, top) {
    if (!container || !top) return;
    const bankPair = BANKS.find(b => b[0] === S.site.bankBin);
    const bankLabel = bankPair ? bankPair[1] : (S.site.bankBin || "");
    const accClean = String(S.site.bankAcc || "").replace(/\D/g, "");
    container.innerHTML = `<div class="cba-qrbox"><div id="cba-qr-svg">${esc(L("Đang tạo mã QR…", "Generating QR…"))}</div>
        <small style="color:#4a5d82">${esc(L("💡 iPhone: nhấn giữ vào ảnh QR để lưu hoặc quét từ app ngân hàng", "💡 iPhone: long-press QR to save or scan in banking app"))}</small>
      </div>
      <div class="cba-copyrow"><span>${esc(L("Ngân hàng", "Bank"))}: <b>${esc(bankLabel)}</b></span></div>
      ${S.site.bankName ? `<div class="cba-copyrow"><span>${esc(L("Chủ TK", "Account name"))}: <b>${esc(S.site.bankName)}</b></span></div>` : ""}
      <div class="cba-copyrow"><span>${esc(L("Số TK", "Account"))}: <b>${esc(S.site.bankAcc)}</b></span><button type="button" class="cba-btn ghost sm" data-copy="${esc(S.site.bankAcc)}">📋</button></div>
      <div class="cba-copyrow"><span>${esc(L("Số tiền", "Amount"))}: <b>${esc(vnd(top.amount))}</b></span><button type="button" class="cba-btn ghost sm" data-copy="${esc(String(top.amount))}">📋</button></div>
      <div class="cba-copyrow"><span>${esc(L("Nội dung CK", "Transfer note"))}: <b>${esc(top.memo)}</b></span><button type="button" class="cba-btn ghost sm" data-copy="${esc(top.memo)}">📋</button></div>
      <div class="${top.done ? "cba-ok" : "cba-warn-box"}" id="cba-tp-stat">${esc(top.done ? L("✅ Đã cộng tiền thành công!", "✅ Balance credited!") : L("⏳ Đang chờ ngân hàng báo có… Giữ đúng nội dung chuyển khoản.", "⏳ Waiting for bank transfer… Keep exact transfer note."))}</div>`;
    try {
      const qrFn = await loadQrLib();
      const qr = qrFn(0, "M");
      qr.addData(vietqr(S.site.bankBin || "970422", accClean, top.amount, top.memo));
      qr.make();
      const el = container.querySelector("#cba-qr-svg");
      if (el) el.innerHTML = qr.createSvgTag(4, 0);
    } catch (e) {
      const el = container.querySelector("#cba-qr-svg");
      if (el) el.textContent = L("Không tạo được ảnh QR — hãy chuyển khoản theo thông tin bên dưới.", "QR unavailable — transfer using details below.");
    }
  }

  function startBankPoll(top, statElGetter) {
    clearInterval(S.topupPoll);
    S.topupPoll = 0;
    if (!top || top.done) return;
    if (!top.startedAt) top.startedAt = Date.now();
    S.topupPoll = setInterval(async () => {
      if (Date.now() - top.startedAt > 30 * 60 * 1000) { clearInterval(S.topupPoll); S.topupPoll = 0; return; }
      if (document.hidden || S.topupPollInFlight) return;
      S.topupPollInFlight = true;
      try {
        const r = await timedOp(sb.from("topups").select("status,amount").eq("id", top.id).maybeSingle(), 10000);
        if (r && !r.error && r.data && r.data.status === "done") {
          clearInterval(S.topupPoll); S.topupPoll = 0;
          top.done = true;
          const st = typeof statElGetter === "function" ? statElGetter() : $("cba-tp-stat");
          if (st) { st.className = "cba-ok"; st.textContent = L("✅ Đã nhận " + vnd(r.data.amount) + ". Số dư đã được cộng.", "✅ Received " + vnd(r.data.amount) + "."); }
          await Promise.all([loadProfile(true), loadTopupHistory(true)]);
          if (S.rendered.topup && S.tab === "topup") renderTopup();
          if (S.rendered.home && S.tab === "home") renderHome();
          toast(L("✅ Nạp thành công +", "✅ Top-up successful +") + vnd(r.data.amount));
        }
      } finally {
        S.topupPollInFlight = false;
      }
    }, 5000);
  }

  async function paintCryptoQr(container, cr) {
    if (!container || !cr) return;
    const coinLbl = cr.coin === "ltc" ? "LTC (Litecoin)" : "USDT (TRC20)";
    container.innerHTML = `<div class="cba-bad-box">⚠️ ${esc(L("CHỈ gửi đúng " + coinLbl + ". Sai mạng sẽ mất tiền!", "ONLY send " + coinLbl + ". Wrong network loses funds!"))}</div>
      <div class="cba-qrbox"><div id="cba-cr-svg">${esc(L("Đang tạo QR…", "Generating QR…"))}</div></div>
      <div class="cba-copyrow"><span>${esc(L("Số lượng gửi", "Amount"))}: <b>${esc(cr.pay_amount)} ${cr.coin === "ltc" ? "LTC" : "USDT"}</b></span><button type="button" class="cba-btn ghost sm" data-copy="${esc(String(cr.pay_amount))}">📋</button></div>
      <div class="cba-copyrow"><span>${esc(L("Địa chỉ ví", "Address"))}: <b>${esc(cr.pay_address)}</b></span><button type="button" class="cba-btn ghost sm" data-copy="${esc(cr.pay_address)}">📋</button></div>
      <div class="cba-warn-box" id="cba-cr-stat">${esc(cr.statusText || L("⏳ Đang chờ xác nhận trên blockchain…", "⏳ Waiting for blockchain confirmation…"))}</div>`;
    try {
      const qrFn = await loadQrLib();
      const qr = qrFn(0, "M");
      qr.addData(cr.pay_address);
      qr.make();
      const el = container.querySelector("#cba-cr-svg");
      if (el) el.innerHTML = qr.createSvgTag(4, 0);
    } catch (e) {}
  }

  function startCryptoPoll(cr) {
    clearInterval(S.cryptoPoll);
    S.cryptoPoll = 0;
    if (!cr || cr.done) return;
    if (!cr.startedAt) cr.startedAt = Date.now();
    S.cryptoPoll = setInterval(async () => {
      if (Date.now() - cr.startedAt > 60 * 60 * 1000) { clearInterval(S.cryptoPoll); S.cryptoPoll = 0; return; }
      if (document.hidden || S.cryptoPollInFlight) return;
      S.cryptoPollInFlight = true;
      try {
        try {
          const res = await fetch("/api/crypto-status", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ payment_id: cr.payment_id }) });
          const j = await res.json();
          if (j && j.payment_status) {
            cr.statusText = "⛓ " + j.payment_status;
            const st = $("cba-cr-stat");
            if (st) st.textContent = cr.statusText;
          }
        } catch (e) {}
        const r = await timedOp(sb.from("topups").select("status,amount").eq("id", cr.topId).maybeSingle(), 10000);
        if (r && !r.error && r.data && r.data.status === "done") {
          clearInterval(S.cryptoPoll); S.cryptoPoll = 0;
          cr.done = true;
          const st = $("cba-cr-stat");
          if (st) { st.className = "cba-ok"; st.textContent = L("✅ Hoàn tất! Đã cộng " + vnd(r.data.amount), "✅ Credited " + vnd(r.data.amount)); }
          await Promise.all([loadProfile(true), loadTopupHistory(true)]);
          toast(L("✅ Nạp crypto thành công +", "✅ Crypto credited +") + vnd(r.data.amount));
        }
      } finally {
        S.cryptoPollInFlight = false;
      }
    }, 8000);
  }

  async function onTopupClick(e) {
    const cp = e.target.closest("[data-copy]");
    if (cp) return copyText(cp.dataset.copy);
    const amtBtn = e.target.closest("[data-tpa]");
    if (amtBtn) {
      S.topupAmt = +amtBtn.dataset.tpa;
      renderTopup();
      return;
    }
    const coinBtn = e.target.closest("[data-coin]");
    if (coinBtn) {
      S.cryptoCoin = coinBtn.dataset.coin;
      S.cryptoUsd = S.cryptoCoin === "ltc" ? 1 : 10;
      renderTopup();
      const det = $("cba-cr-det"); if (det) det.open = true;
      return;
    }
    const act = e.target.closest("[data-tpact]");
    if (!act) return;
    const k = act.dataset.tpact;

    if (k === "bank") {
      return runBusy(act, async () => {
        const err = $("cba-tp-err"); err.textContent = "";
        const raw = String($("cba-tp-in").value || "").replace(/\D/g, "");
        const amt = Math.round(+raw || 0);
        const minTop = N(S.site.minTop) || 10000;
        if (amt < minTop) { err.textContent = L("Số tiền tối thiểu là ", "Minimum amount is ") + vnd(minTop); return; }
        if (!S.site.bankAcc) { err.textContent = L("Shop chưa cài tài khoản ngân hàng.", "Bank transfer not configured."); return; }
        const r = await rpc("create_topup", { p_amount: amt });
        if (r.error) { err.textContent = fmtErr(r.error); return; }
        S.topupAmt = amt;
        S.topupCur = Object.assign({ done: false, startedAt: Date.now() }, O(r.data));
        await paintBankQr($("cba-tp-qrarea"), S.topupCur);
        startBankPoll(S.topupCur, () => $("cba-tp-stat"));
      });
    }
    if (k === "crypto") {
      return runBusy(act, async () => {
        const err = $("cba-cr-err"); err.textContent = "";
        const usd = +($("cba-cr-usd").value || 0);
        const minUsd = S.cryptoCoin === "ltc" ? 1 : 10;
        if (usd < minUsd) { err.textContent = L("Tối thiểu $" + minUsd, "Minimum $" + minUsd); return; }
        const rate = N(S.site.rate) || 25000;
        const vndAmt = Math.round(usd * rate);
        const r = await rpc("create_topup", { p_amount: vndAmt });
        if (r.error) { err.textContent = fmtErr(r.error); return; }
        try {
          const crRes = await timedOp(fetch("/api/crypto-create", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ order_id: r.data.memo, coin: S.cryptoCoin })
          }).then(x => x.json().then(j => ({ ok: x.ok, j }))), 15000);
          if (crRes.error || !crRes.ok || !crRes.j || !crRes.j.pay_address) {
            err.textContent = (crRes.j && crRes.j.error) || L("Không tạo được thanh toán Crypto.", "Failed to create Crypto payment.");
            return;
          }
          S.cryptoCur = { topId: r.data.id, coin: S.cryptoCoin, pay_address: crRes.j.pay_address, pay_amount: crRes.j.pay_amount, payment_id: String(crRes.j.payment_id || ""), done: false, startedAt: Date.now() };
          await paintCryptoQr($("cba-cr-area"), S.cryptoCur);
          startCryptoPoll(S.cryptoCur);
        } catch (ex) {
          err.textContent = L("Lỗi kết nối Crypto, thử lại.", "Crypto connection error.");
        }
      });
    }
  }

  function onTopupInput(e) {
    if (e.target && e.target.id === "cba-tp-in") {
      const digits = String(e.target.value || "").replace(/\D/g, "");
      S.topupAmt = +digits || 0;
      if (digits) e.target.value = fmtNum(S.topupAmt);
    } else if (e.target && e.target.id === "cba-cr-usd") {
      S.cryptoUsd = +e.target.value || 0;
      const el = $("cba-cr-vnd");
      if (el) el.textContent = "≈ " + vnd(Math.round(S.cryptoUsd * (N(S.site.rate) || 25000)));
    }
  }

  /* ---- Sheet Nạp tiền nhanh (dùng từ màn điều khiển #v-play hoặc thiếu số dư) ---- */
  async function openTopupSheet(prefill) {
    if (!SHOP) return;
    await Promise.all([loadConfig(false), loadProfile(true)]);
    const minTop = N(S.site.minTop) || 10000;
    let amt = Math.max(minTop, N(prefill) || 50000);
    // M5: đóng sheet vẫn giữ poll nền nếu đơn chưa xong (tối đa thời hạn đơn)
    const body = openSheet("💳 " + L("Nạp tiền nhanh", "Quick top-up"), "");
    body.addEventListener("click", ev => {
      const c = ev.target.closest("[data-copy]");
      if (c) copyText(c.dataset.copy);
    });
    const chips = [20000, 50000, 100000, 200000, 500000, 1000000];
    function draw() {
      body.innerHTML = `<div class="cba-chips">${chips.map(v => `<button type="button" class="cba-chip${v === amt ? " on" : ""}" data-sta="${v}">${v >= 1000000 ? "1M" : (v / 1000) + "k"}</button>`).join("")}</div>
        <input type="text" inputmode="numeric" class="cba-in" id="cba-st-in" value="${esc(fmtNum(amt))}">
        <div class="cba-err" id="cba-st-err"></div>
        <button type="button" class="cba-btn wide" id="cba-st-go" style="margin-top:8px">🏦 ${esc(L("Tạo mã QR", "Create QR"))}</button>
        <div id="cba-st-qr"></div>`;
      body.querySelectorAll("[data-sta]").forEach(b => b.addEventListener("click", () => { amt = +b.dataset.sta; draw(); }));
      $("cba-st-in").addEventListener("input", e => { const d = String(e.target.value || "").replace(/\D/g, ""); amt = +d || 0; if (d) e.target.value = fmtNum(amt); });
      $("cba-st-go").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        const err = $("cba-st-err"); err.textContent = "";
        if (amt < minTop) { err.textContent = L("Tối thiểu ", "Minimum ") + vnd(minTop); return; }
        if (!S.site.bankAcc) { err.textContent = L("Shop chưa cài tài khoản ngân hàng.", "Bank not configured."); return; }
        const r = await rpc("create_topup", { p_amount: amt });
        if (r.error) { err.textContent = fmtErr(r.error); return; }
        const cur = Object.assign({ done: false, startedAt: Date.now() }, O(r.data));
        S.topupCur = cur;
        const qBox = $("cba-st-qr");
        await paintBankQr(qBox, cur);
        startBankPoll(cur, () => (qBox.isConnected ? qBox.querySelector("#cba-tp-stat") : $("cba-tp-stat")));
      }));
    }
    draw();
  }

  /* ==========================================================================
     3.5 TÀI KHOẢN (account)
     ========================================================================== */
  async function loadOrders(force) {
    if (!S.uid) await loadProfile(false);
    if (!S.uid) return [];
    if (!force && S.orders && Date.now() - S.ordersAt < TAB_TTL) return S.orders;
    const r = await timedOp(
      sb.from("orders").select("id,product_name,qty,total,status,days,created_at").eq("user_id", S.uid).order("created_at", { ascending: false }).limit(100),
      12000
    );
    if (r && !r.error && Array.isArray(r.data)) { S.orders = r.data; S.ordersAt = Date.now(); }
    return S.orders || [];
  }

  async function loadRef(force) {
    if (!SHOP || !S.site.ref_on) return null;
    if (!force && S.ref && Date.now() - S.refAt < TAB_TTL) return S.ref;
    const r = await rpc("ref_info");
    if (!r.error && r.data) { S.ref = r.data; S.refAt = Date.now(); }
    return S.ref;
  }

  function setTheme(mode) {
    const t = mode === "dark" ? "dark" : "light";
    lsSet("br_theme", t);
    document.documentElement.setAttribute("data-theme", t);
    const m = document.querySelector('meta[name="theme-color"]');
    if (m) m.setAttribute("content", t === "dark" ? "#071226" : "#e6f3ff");
    renderAccount();
  }

  function setLanguage(lang) {
    const target = lang === "en" ? "en" : "vi";
    if (LANG === target) return;
    // Dùng đúng nút .langb có sẵn trong play.html để giữ đồng bộ LANG + I18X
    const btn = document.querySelector(".langb");
    if (btn) btn.click();
    else {
      lsSet("br_lang", target);
      if (typeof langPaint === "function") langPaint();
      repaintCurrentTab();
    }
  }

  function renderAccount() {
    const box = $("cba-p-account");
    if (!box) return;
    const p = S.profile || {};
    const theme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const ctv = p.ctv_status === "approved" && N(p.ctv_discount) > 0;
    const site = S.site || DEF_SITE;

    let html = `<div class="cba-card">
      <div class="cba-row">
        <div>
          <b style="font-size:17px">👤 ${esc(p.username || S.email || "User")}</b>
          <div class="cba-muted">${esc(p.email || S.email || "")}</div>
        </div>
        <div>
          ${p.role === "admin" ? '<span class="cba-chip on" style="padding:4px 9px;min-height:0">Admin</span>' : ""}
          ${ctv ? `<span class="cba-chip on" style="padding:4px 9px;min-height:0">CTV −${N(p.ctv_discount)}%</span>` : ""}
        </div>
      </div>
    </div>`;

    // Giao diện & Ngôn ngữ
    html += `<div class="cba-card">
      <div class="cba-row" style="margin-bottom:10px">
        <b>🎨 ${esc(L("Giao diện", "Theme"))}</b>
        <div class="cba-chips" style="margin:0">
          <button type="button" class="cba-chip${theme === "light" ? " on" : ""}" data-aact="theme" data-v="light">☀️ ${esc(L("Sáng", "Light"))}</button>
          <button type="button" class="cba-chip${theme === "dark" ? " on" : ""}" data-aact="theme" data-v="dark">🌙 ${esc(L("Tối", "Dark"))}</button>
        </div>
      </div>
      <div class="cba-row">
        <b>🌐 ${esc(L("Ngôn ngữ", "Language"))}</b>
        <div class="cba-chips" style="margin:0">
          <button type="button" class="cba-chip${LANG !== "en" ? " on" : ""}" data-aact="lang" data-v="vi">Tiếng Việt</button>
          <button type="button" class="cba-chip${LANG === "en" ? " on" : ""}" data-aact="lang" data-v="en">English</button>
        </div>
      </div>
    </div>`;

    // Bảo mật & Lịch sử (02/01 · #166: ẩn Lịch sử đơn hàng & Nạp tiền khi !SHOP)
    html += `<button type="button" class="cba-mbtn" data-aact="security"><span>🔐 ${esc(L("Bảo mật & Phiên đăng nhập", "Security & Sessions"))}</span><span class="cba-arr">›</span></button>`
      + (SHOP ? `<button type="button" class="cba-mbtn cba-shop-only" data-aact="history"><span>📜 ${esc(L("Lịch sử đơn hàng & Nạp tiền", "Orders & Top-ups history"))}</span><span class="cba-arr">›</span></button>` : "");

    // Ưu đãi (SHOP only)
    if (SHOP && site.ref_on) {
      const refCode = S.ref && S.ref.code ? String(S.ref.code) : "";
      const refLink = refCode ? (location.origin + "/?ref=" + encodeURIComponent(refCode)) : "";
      html += `<div class="cba-sec">🎁 ${esc(L("Ưu đãi & Giới thiệu", "Perks & Referral"))}</div>
        <div class="cba-card">
          <b>🤝 ${esc(L("Giới thiệu bạn bè", "Refer a friend"))} (${N(site.ref_pct) || 5}%)</b>
          ${refCode ? `<div class="cba-copyrow" style="margin-top:8px"><b>${esc(refCode)}</b><div class="cba-inrow"><button type="button" class="cba-btn ghost sm" data-acopy="${esc(refLink)}">📋 ${esc(L("Link", "Link"))}</button><button type="button" class="cba-btn sm" data-aact="share-ref" data-v="${esc(refLink)}">📤</button></div></div>` : ""}
          <div class="cba-inrow" style="margin-top:8px">
            <input type="text" class="cba-in" id="cba-ref-in" maxlength="32" placeholder="${esc(L("Nhập mã giới thiệu", "Enter referral code"))}">
            <button type="button" class="cba-btn ghost" data-aact="ref-claim">${esc(L("Nhận", "Claim"))}</button>
          </div>
          <div class="cba-err" id="cba-ref-err"></div>
        </div>`;
    }

    // Hỗ trợ
    const sups = [];
    const zl = site.joinZl || site.linkZl || site.zalo;
    if (zl) sups.push({ lb: "💬 Zalo", href: /^https?:\/\//i.test(zl) ? zl : "https://zalo.me/" + zl.replace(/^\+?/, "") });
    if (site.linkTg) sups.push({ lb: "✈ Telegram", href: site.linkTg });
    const dc = site.joinDc || site.linkDc || site.discord;
    if (dc && /^https?:\/\//i.test(dc)) sups.push({ lb: "🎮 Discord", href: dc });
    if (site.email) sups.push({ lb: "📧 " + site.email, href: "mailto:" + site.email });
    if (sups.length) {
      html += `<div class="cba-sec">💬 ${esc(L("Hỗ trợ", "Support"))}</div>
        <div class="cba-chips">${sups.map(x => `<a class="cba-btn ghost sm" href="${esc(x.href)}" target="_blank" rel="noopener">${esc(x.lb)}</a>`).join("")}</div>`;
    }

    // 02/01 · #166: chỗ neo cho thẻ cài đặt app iOS (play-ios.js)
    html += `<div id="cba-app-slot"></div>`;

    // Pháp lý & Xoá tài khoản (luôn hiện kể cả !SHOP theo quy định App Store)
    html += `<div class="cba-sec">⚖️ ${esc(L("Thông tin & Pháp lý", "Legal & Account"))}</div>
      <a class="cba-mbtn" href="/privacy.html"><span>🔒 ${esc(L("Chính sách bảo mật", "Privacy Policy"))}</span><span class="cba-arr">›</span></a>
      <a class="cba-mbtn bad" href="/xoa-tai-khoan.html"><span>🗑 ${esc(L("Xoá tài khoản", "Delete account"))}</span><span class="cba-arr">›</span></a>
      <button type="button" class="cba-mbtn" data-aact="logout"><span>🚪 ${esc(L("Đăng xuất", "Sign out"))}</span><span class="cba-arr">›</span></button>
      <div class="cba-muted" style="text-align:center;margin:14px 0 6px">CloudBlue · ${esc(typeof VER !== "undefined" ? VER : "web-3.102")}</div>`;

    box.innerHTML = html;
    if (window.CBN && typeof CBN.account === "function") { try { CBN.account(box); } catch (e) {} }
  }

  function uaDevice(ua) {
    const s = String(ua || "");
    if (/iPhone/i.test(s)) return "iPhone";
    if (/iPad/i.test(s)) return "iPad";
    if (/Android/i.test(s)) return "Android";
    if (/Windows/i.test(s)) return "Windows";
    if (/Macintosh|Mac OS/i.test(s)) return "Mac";
    return s.slice(0, 28) || L("Thiết bị không rõ", "Unknown device");
  }

  async function openSecuritySheet() {
    const body = openSheet("🔐 " + L("Bảo mật tài khoản", "Account Security"), skelHtml());
    const sesRes = await rpc("my_sessions");
    const sessions = (!sesRes.error && Array.isArray(sesRes.data)) ? sesRes.data : [];
    const ggR = await rpc("google_after"), GG = ggR && !ggR.error && ggR.data && typeof ggR.data === "object" ? ggR.data : null, noPw = !!GG && !GG.co_mk;   // 02/01 · #169

    function draw(list) {
      body.innerHTML = `<div class="cba-card">
          <b>🔑 ${esc(noPw ? L("Đặt mật khẩu", "Set a password") : L("Đổi mật khẩu", "Change password"))}</b>
          ${GG && GG.gg ? `<div class="cba-muted" style="margin-top:6px">${esc(L("Đã liên kết Google: ", "Google linked: "))}${esc(GG.gg_mail || "")}</div>` : ""}
          <div class="cba-list" style="margin-top:8px">
            <input type="password" class="cba-in" id="cba-pw-cur"${noPw ? ' style="display:none"' : ""} autocomplete="current-password" placeholder="${esc(L("Mật khẩu hiện tại", "Current password"))}">
            <input type="password" class="cba-in" id="cba-pw-n1" autocomplete="new-password" placeholder="${esc(L("Mật khẩu mới (≥ 8 ký tự)", "New password (≥ 8 chars)"))}">
            <input type="password" class="cba-in" id="cba-pw-n2" autocomplete="new-password" placeholder="${esc(L("Nhập lại mật khẩu mới", "Confirm new password"))}">
          </div>
          <div class="cba-err" id="cba-pw-err"></div>
          <button type="button" class="cba-btn wide" id="cba-pw-go" style="margin-top:8px">${esc(noPw ? L("Đặt mật khẩu", "Set a password") : L("Đổi mật khẩu", "Change password"))}</button>
        </div>
        <div class="cba-sec">📱 ${esc(L("Phiên đăng nhập", "Active sessions"))} (${list.length})</div>
        <div class="cba-list">${list.length ? list.map(x => `<div class="cba-item">
          <div class="cba-item-l">
            <b>${esc(uaDevice(x.user_agent))}${x.is_current ? ` <span style="color:var(--ok)">(${esc(L("Thiết bị này", "Current"))})</span>` : ""}</b>
            <small>${esc(x.ip || "")} · ${esc(fmtDate(x.last_at || x.created_at))}</small>
          </div>
          ${x.is_current ? "" : `<button type="button" class="cba-btn danger sm" data-srev="${esc(x.id)}">${esc(L("Đăng xuất", "Revoke"))}</button>`}
        </div>`).join("") : `<div class="cba-muted">${esc(L("Không tải được danh sách phiên.", "No sessions listed."))}</div>`}</div>
        <button type="button" class="cba-btn ghost wide" id="cba-pw-others" style="margin-top:12px">🚪 ${esc(L("Đăng xuất mọi thiết bị khác", "Sign out all other devices"))}</button>`;

      // idx:6830-6865 đổi mật khẩu
      $("cba-pw-go").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        const er = $("cba-pw-err"); er.textContent = "";
        const cur = $("cba-pw-cur").value, n1 = $("cba-pw-n1").value, n2 = $("cba-pw-n2").value;
        if (!cur && !noPw) { er.textContent = L("Nhập mật khẩu hiện tại.", "Enter current password."); return; }
        if (n1.length < 8) { er.textContent = L("Mật khẩu mới cần ít nhất 8 ký tự.", "New password needs at least 8 characters."); return; }
        if (n1 !== n2) { er.textContent = L("Hai mật khẩu mới không khớp.", "Passwords do not match."); return; }
        if (n1 === cur) { er.textContent = L("Mật khẩu mới phải khác mật khẩu hiện tại.", "New password must differ from current."); return; }
        const em = S.email || (S.profile && S.profile.email) || "";
        if (!em) { er.textContent = L("Không đọc được email tài khoản.", "Account email unavailable."); return; }

        let vr, ac = null, tm = 0;
        if (!noPw) {                                                       // tài khoản tạo bằng Google, chưa có mật khẩu → đặt luôn
        try {
          const opts = {
            method: "POST", headers: { apikey: CFG.key, "Content-Type": "application/json" },
            body: JSON.stringify({ email: em, password: cur })
          };
          if (typeof AbortController === "function") {
            ac = new AbortController();
            opts.signal = ac.signal;
            tm = setTimeout(() => { try { ac.abort(); } catch (e) {} }, 15000);
            vr = await fetch(CFG.url + "/auth/v1/token?grant_type=password", opts);
          } else {
            vr = await Promise.race([
              fetch(CFG.url + "/auth/v1/token?grant_type=password", opts),
              new Promise((_, rej) => { tm = setTimeout(() => rej(new Error(L("Kết nối quá lâu — kiểm tra mạng rồi thử lại.", "Request timed out — check your network."))), 15000); })
            ]);
          }
        } catch (ex) {
          er.textContent = (ex && ex.name === "AbortError")
            ? L("Kết nối quá lâu — kiểm tra mạng rồi thử lại.", "Request timed out — check your network.")
            : fmtErr(ex);
          return;
        } finally {
          clearTimeout(tm);
        }
        if (vr.status === 400 || vr.status === 401) { er.textContent = L("Mật khẩu hiện tại không đúng.", "Current password is incorrect."); return; }
        if (vr.status === 429) { er.textContent = L("Thử quá nhiều lần — đợi vài phút.", "Too many attempts — wait a few minutes."); return; }
        if (!vr.ok) { er.textContent = L("Xác thực thất bại (HTTP " + vr.status + ").", "Verification failed."); return; }
        const vd = await vr.json().catch(() => ({}));
        if (vd && vd.access_token) {
          fetch(CFG.url + "/auth/v1/logout?scope=local", {
            method: "POST", headers: { apikey: CFG.key, Authorization: "Bearer " + vd.access_token }
          }).catch(() => {});
        }
        }
        const upd = await timedOp(sb.auth.updateUser({ password: n1 }), 15000);
        if (upd.error) { er.textContent = fmtErr(upd.error); return; }
        try { await sb.auth.signOut({ scope: "others" }); } catch (ex) {}
        try { await rpc("pw_changed"); } catch (ex) {}
        $("cba-pw-cur").value = ""; $("cba-pw-n1").value = ""; $("cba-pw-n2").value = "";
        toast(L("✅ Đã đổi mật khẩu & đăng xuất các thiết bị khác.", "✅ Password changed."));
        if (noPw) return openSecuritySheet();
        const nr = await rpc("my_sessions");
        draw((!nr.error && Array.isArray(nr.data)) ? nr.data : []);
      }));

      body.querySelectorAll("[data-srev]").forEach(b => b.addEventListener("click", () => runBusy(b, async () => {
        const r = await rpc("my_session_revoke", { p_id: b.dataset.srev });
        if (r.error) return toast(fmtErr(r.error), null, 5000);
        toast(L("Đã đăng xuất phiên đó.", "Session revoked."));
        const nr = await rpc("my_sessions");
        draw((!nr.error && Array.isArray(nr.data)) ? nr.data : []);
      })));

      $("cba-pw-others").addEventListener("click", e => runBusy(e.currentTarget, async () => {
        if (!confirm(L("Đăng xuất mọi thiết bị khác?", "Sign out all other devices?"))) return;
        const r = await timedOp(sb.auth.signOut({ scope: "others" }), 12000);
        if (r.error) return toast(fmtErr(r.error), null, 5000);
        toast(L("✅ Đã đăng xuất mọi thiết bị khác.", "✅ Signed out other devices."));
        const nr = await rpc("my_sessions");
        draw((!nr.error && Array.isArray(nr.data)) ? nr.data : []);
      }));
    }
    draw(sessions);
  }

  async function openHistorySheet() {
    if (!SHOP) return; // 02/01 · #166
    const body = openSheet("📜 " + L("Lịch sử giao dịch", "History"), skelHtml());
    const [ords, tops] = await Promise.all([loadOrders(true), loadTopupHistory(true)]);
    const oHtml = ords.length ? ords.map(x => `<div class="cba-item">
      <div class="cba-item-l"><b>${esc(x.product_name || "Order")} × ${N(x.qty) || 1}</b><small>${esc(fmtDate(x.created_at))}${x.days ? " · " + N(x.days) + " " + esc(L("ngày", "d")) : ""} · ${esc(x.status)}</small></div>
      <b style="color:${x.status === "refunded" ? "var(--muted)" : "var(--bad)"}">${x.status === "refunded" ? esc(L("Hoàn", "Refund")) : "−" + esc(vnd(x.total))}</b>
    </div>`).join("") : `<div class="cba-muted">${esc(L("Chưa có đơn hàng nào.", "No orders yet."))}</div>`;

    const tHtml = tops.length ? tops.map(x => `<div class="cba-item">
      <div class="cba-item-l"><b>${esc(x.memo || L("Nạp tiền", "Top-up"))}</b><small>${esc(fmtDate(x.created_at))} · ${esc(x.status)}</small></div>
      <b style="color:${x.status === "done" ? "var(--ok)" : "var(--warn)"}">+${esc(vnd(x.amount))}</b>
    </div>`).join("") : `<div class="cba-muted">${esc(L("Chưa có lịch sử nạp tiền.", "No top-ups yet."))}</div>`;

    body.innerHTML = `<div class="cba-sec" style="margin-top:0">🛒 ${esc(L("Đơn hàng", "Orders"))} (${ords.length})</div><div class="cba-list">${oHtml}</div>
      <div class="cba-sec">💳 ${esc(L("Nạp tiền", "Top-ups"))} (${tops.length})</div><div class="cba-list">${tHtml}</div>`;
  }

  async function onAccountClick(e) {
    const cp = e.target.closest("[data-acopy]");
    if (cp) return copyText(cp.dataset.acopy);
    const act = e.target.closest("[data-aact]");
    if (!act) return;
    const k = act.dataset.aact;
    if (k === "theme") return setTheme(act.dataset.v);
    if (k === "lang") return setLanguage(act.dataset.v);
    if (k === "security") return openSecuritySheet();
    if (k === "history") return openHistorySheet();
    if (k === "share-ref") {
      const link = act.dataset.v || "";
      if (navigator.share) {
        navigator.share({ title: "CloudBlue", url: link }).catch(() => copyText(link));
      } else copyText(link);
      return;
    }
    if (k === "ref-claim") {
      return runBusy(act, async () => {
        const er = $("cba-ref-err"); if (er) er.textContent = "";
        const code = normCode($("cba-ref-in") && $("cba-ref-in").value);
        if (!code) { if (er) er.textContent = L("Hãy nhập mã giới thiệu.", "Enter referral code."); return; }
        const r = await rpc("ref_claim", { p_code: code });
        if (r.error) { if (er) er.textContent = fmtErr(r.error); return; }
        toast(L("✅ Đã áp dụng mã giới thiệu.", "✅ Referral code applied."));
        if ($("cba-ref-in")) $("cba-ref-in").value = "";
      });
    }
    if (k === "logout") {
      const btn = $("logout");
      if (btn) btn.click();
      else {
        try { localStorage.setItem("cb_out_t", String(Date.now())); } catch (ex) {}
        try { await sb.auth.signOut({ scope: "local" }); } catch (ex) {}
        if (typeof showLogin === "function") showLogin();
      }
    }
  }

  /* ---------- API công khai window.CBApp ---------- */
  window.CBApp = {
    open(tab) { openTab(tab); },
    renew(id, kind) { openRenew(id, kind || "cp"); },
    upgrade(id) { openUpgrade(id); },
    topup(amount) { if (SHOP) openTopupSheet(amount); },
    manage(id, kind) { openManage(id, kind || "cp"); },
    security() { openSecuritySheet(); } // 02/01 · #166
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", buildShell);
  } else {
    buildShell();
  }
})();
