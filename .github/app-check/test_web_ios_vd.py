# -*- coding: utf-8 -*-
"""Kiểm tĩnh + chạy thật bằng Node (02/01 · #166 — web-3.96):
   - Chế độ hình thẳng VD cho iPhone / iPad trong blueroblox-site/play.html
   - Tiếng iPhone (navigator.audioSession), isStandalone / iosTopSync trong app CBiOS/
   - Cầu nối Web ↔ App iOS blueroblox-site/play-ios.js & chỗ neo #cba-app-slot trong play-app.js
   Chỉ dùng thư viện chuẩn Python + Node (không cần trình duyệt).
   Chạy:  python .github/app-check/test_web_ios_vd.py [thư mục gốc repo]"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")
APP_PATH = os.path.join(ROOT, "blueroblox-site", "play-app.js")
IOS_PATH = os.path.join(ROOT, "blueroblox-site", "play-ios.js")
COMPAT_YML = os.path.join(ROOT, ".github", "workflows", "web-compat.yml")
WEB_CTRL_PATH = os.path.join(ROOT, "ios-app", "CloudBlue", "WebController.swift")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:320])


def extract_fn(src, header):
    """Trích 1 hàm top-level (đếm ngoặc nhọn, bỏ qua chuỗi/chú thích cơ bản)."""
    idx = src.find(header)
    if idx < 0:
        return ""
    brace = src.find("{", idx)
    if brace < 0:
        return ""
    depth = 0
    i = brace
    n = len(src)
    in_s = ""
    while i < n:
        c = src[i]
        if in_s:
            if c == "\\":
                i += 2
                continue
            if c == in_s:
                in_s = ""
        else:
            if c == "/" and i + 1 < n and src[i + 1] == "/":
                nl = src.find("\n", i)
                i = n if nl < 0 else nl + 1
                continue
            if c == "/" and i + 1 < n and src[i + 1] == "*":
                end = src.find("*/", i + 2)
                i = n if end < 0 else end + 2
                continue
            if c in ('"', "'", "`"):
                in_s = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return src[idx:i + 1]
        i += 1
    return ""


play = open(PLAY_PATH, encoding="utf-8").read()
app = open(APP_PATH, encoding="utf-8").read()
ios = open(IOS_PATH, encoding="utf-8").read()
compat_yml = open(COMPAT_YML, encoding="utf-8").read()
web_ctrl = open(WEB_CTRL_PATH, encoding="utf-8").read()

print("1. Kiểm tĩnh — play.html (VER web-3.96 · VD · audioSession · CBiOS/)")
m_ver = re.search(r'const VER = "web-(\d+)\.(\d+)";([^\n]*)', play)
ck(
    'VER >= "web-3.96" có ghi chú #166 ở đầu dòng và giữ nguyên ghi chú cũ (web-3.95, web-3.90, web-3.85)',
    bool(m_ver)
    and (int(m_ver.group(1)), int(m_ver.group(2))) >= (3, 96)
    and "web-3.96 · 02/01 · #166" in m_ver.group(3)[:80]
    and "web-3.95" in m_ver.group(3)
    and "web-3.90" in m_ver.group(3)
    and "web-3.85" in m_ver.group(3),
    m_ver and m_ver.group(0)[:200],
)
ck(
    "Khai báo VD và đủ các hàm vdWant / vdPlace / cvSync / vdQual / vdShow / vdHide / vdBlack / vdFrame / rtcDirect / vdLive",
    "const VD = { on: false, siteOff: false, ct: 0, bcN: 0, bcOk: 0, bcT: 0, pf: 0 };" in play
    and all(f"function {fn}(" in play for fn in ("vdWant", "vdPlace", "cvSync", "vdQual", "vdShow", "vdHide", "vdBlack", "vdFrame", "rtcDirect", "vdLive")),
)
ck(
    "02/01 · #166: HAS_VF / HAS_RVFC / HAS_RTC mở UDP hình thẳng cho iOS 15.4–16.3, rtcStats nhận mediaType, thông số quản trị ghi hình thẳng · chip giải mã, bỏ CSS cb-iosapp",
    'const HAS_VF = typeof VideoFrame === "function";' in play
    and '"requestVideoFrameCallback" in HTMLVideoElement.prototype' in play
    and "(x.kind || x.mediaType) === \"video\"" in play
    and "hình thẳng · chip giải mã · ${P.frames} khung" in play
    and 'document.addEventListener("error", logoErr, true);' in play
    and "html.cb-iosapp" not in play
    and 'classList.add("cb-iosapp")' not in play,
)
fn_rtc_close = extract_fn(play, "function rtcClose(")
ck(
    "rtcClose() gọi vdHide(true) TRƯỚC khi gỡ srcObject / remove thẻ video",
    bool(fn_rtc_close)
    and "vdHide(true)" in fn_rtc_close
    and fn_rtc_close.find("vdHide(true)") < fn_rtc_close.find("srcObject = null"),
    fn_rtc_close[:260],
)
fn_rtc_track = extract_fn(play, "function rtcTrack(")
ck(
    "rtcTrack() bỏ MediaStreamTrackProcessor khi vdWant() và nhánh <video> kiểm vdWant() từng khung",
    bool(fn_rtc_track)
    and "!vdWant()" in fn_rtc_track
    and "vd: 1" in fn_rtc_track
    and "if (VD.on) vdHide(false)" in fn_rtc_track,
)
fn_rtc_frame = extract_fn(play, "function rtcFrame(")
ck(
    "rtcFrame() rẽ nhánh f.vd → vdFrame(f) thay cho onFrame(f)",
    bool(fn_rtc_frame) and "f.vd" in fn_rtc_frame and "vdFrame(f)" in fn_rtc_frame and "onFrame(f)" in fn_rtc_frame,
)
fn_raf = extract_fn(play, "function rtcRafFallback(")
ck(
    "rtcRafFallback() không vẽ canvas khi VD.on và chỉ đếm khung khi v.currentTime đổi (VD.ct)",
    bool(fn_raf) and "if (VD.on)" in fn_raf and "v.currentTime !== VD.ct" in fn_raf,
)
fn_bc = extract_fn(play, "function blackCheck(")
ck("blackCheck() bỏ qua khi VD.on", bool(fn_bc) and "VD.on" in fn_bc)
fn_site = extract_fn(play, "function rtcSiteChk(")
ck(
    "rtcSiteChk() đọc settings.data.ios_vd === false → VD.siteOff = true + vdHide(false)",
    bool(fn_site) and "d.ios_vd === false" in fn_site and "VD.siteOff = true" in fn_site and "vdHide(false)" in fn_site,
)
fn_layout = extract_fn(play, "function layout(")
ck(
    "layout() gọi vdPlace(), có MutationObserver style của #cv và ResizeObserver của #stage",
    bool(fn_layout)
    and "if (VD.on) vdPlace();" in fn_layout
    and 'attributeFilter: ["style"]' in play
    and 'observe($("stage"))' in play,
)
fn_sample = extract_fn(play, "function samplePatch(")
fn_snap = extract_fn(play, "function swrSnapTake(")
ck(
    "cvSync() gọi trước khi đọc canvas ở samplePatch() và swrSnapTake()",
    bool(fn_sample) and "cvSync();" in fn_sample and bool(fn_snap) and "cvSync();" in fn_snap,
)
ck(
    'Âm thanh iPhone: navigator.audioSession.type = "playback" lúc bật và "auto" lúc tắt',
    'navigator.audioSession.type = "playback"' in play and 'navigator.audioSession.type = "auto"' in play,
)
fn_sa = extract_fn(play, "function isStandalone(")
fn_top = extract_fn(play, "function iosTopSync(")
ck(
    "isStandalone() nhận CBiOS/ và iosTopSync() giữ --ios-top = 0px trong app CBiOS/",
    bool(fn_sa) and "CBiOS" in fn_sa and bool(fn_top) and "!/\\bCBiOS\\//.test(navigator.userAgent)" in fn_top,
)
ck(
    "play.html chỉ nạp /play-ios.js?v=3.96 (async=false) khi UA có CBiOS/ và nâng /play-app.js?v=web-3.96",
    "/play-ios.js?v=3.96" in play and ".async = false" in play and "/play-app.js?v=web-3.96" in play,
)
fn_view = extract_fn(play, "function view(")
ck(
    "02/01 · #166: view() trên iOS gọi blur() ô chữ đang chọn TRƯỚC khi ẩn màn cũ",
    bool(fn_view)
    and "IS_IOS" in fn_view
    and "v !== document.body.dataset.view" in fn_view
    and ".blur()" in fn_view
    and "$(id).hidden" in fn_view
    and fn_view.find(".blur()") < fn_view.find("$(id).hidden"),
    fn_view[:300],
)

print("2. Kiểm tĩnh — play-app.js, play-ios.js & web-compat.yml")
fn_acc = extract_fn(app, "function renderAccount(")
ck(
    "play-app.js có <div id=\"cba-app-slot\"></div> trước Thông tin & Pháp lý và gọi CBN.account(box)",
    bool(fn_acc)
    and '<div id="cba-app-slot"></div>' in fn_acc
    and fn_acc.find('id="cba-app-slot"') < fn_acc.find("Thông tin & Pháp lý")
    and "CBN.account(box)" in fn_acc
    and fn_acc.find("box.innerHTML = html;") < fn_acc.find("CBN.account(box)"),
)
fn_shell = extract_fn(app, "function buildShell(")
ck(
    "02/01 · #166: play-app.js gọi _cbaShell() sau minePane.appendChild(listEl) và selectTab(saved, true)",
    bool(fn_shell)
    and "minePane.appendChild(listEl);" in fn_shell
    and "selectTab(saved, true);" in fn_shell
    and "window._cbaShell()" in fn_shell
    and fn_shell.rfind("window._cbaShell()") > fn_shell.find("minePane.appendChild(listEl);")
    and fn_shell.rfind("window._cbaShell()") > fn_shell.find("selectTab(saved, true);"),
)
ios_strip = re.sub(r"^\s*/\*[\s\S]*?\*/\s*", "", ios).strip()
ck(
    "play-ios.js là 1 IIFE strict mode và gắn window.CBN = CBN",
    ios_strip.startswith("(function () {") and '"use strict";' in ios_strip[:80] and ios_strip.endswith("})();")
    and "window.CBN = CBN;" in ios,
)
ck(
    "play-ios.js tương thích Safari 14 (không lookbehind, Object.hasOwn, structuredClone, .at(), eval)",
    "(?<=" not in ios and "(?<!" not in ios
    and "Object.hasOwn(" not in ios and "structuredClone(" not in ios
    and not re.search(r"\.at\s*\(", ios)
    and not re.search(r"\beval\s*\(|\bnew\s+Function\b", ios),
)
forbidden = re.search(r"\b(mua|nạp|gia\s*hạn)\b", ios, re.IGNORECASE)
ck("play-ios.js KHÔNG có chữ mua / nạp / gia hạn", forbidden is None, forbidden and forbidden.group(0))
ck(
    "play-ios.js có thẻ App CloudBlue song ngữ Vi + En, role=switch, aria-checked, cao >= 44px",
    "App CloudBlue" in ios and "CloudBlue App" in ios
    and "Khoá app bằng Face ID" in ios and "Khoá app bằng Touch ID" in ios
    and "Nhắc trước khi máy hết hạn" in ios and "Báo trước 24 giờ và 3 giờ." in ios
    and "Bật lại trong Cài đặt của iPhone → CloudBlue → Thông báo." in ios
    and 'role="switch"' in ios and "aria-checked=" in ios and "min-height:44px" in ios,
)
ck(
    "web-compat.yml có blueroblox-site/play-ios.js trong paths và danh sách quét",
    compat_yml.count("blueroblox-site/play-ios.js") >= 3 and 'keep+=("blueroblox-site/play-ios.js")' in compat_yml,
)
ck(
    "02/01 · #166: WebController.swift theo dõi keyboardDidHideNotification, gỡ observer ở deinit và có settleScroll()",
    "UIResponder.keyboardWillShowNotification" in web_ctrl
    and "UIResponder.keyboardDidHideNotification" in web_ctrl
    and "func settleScroll(" in web_ctrl
    and "settleScroll(force: false)" in web_ctrl
    and "removeObserver(self)" in web_ctrl,
)

node = shutil.which("node")
ck("Tìm thấy node để kiểm cú pháp & chạy thử", bool(node))

if node:
    print("3. Kiểm cú pháp (node --check) — play.html, play-app.js, play-ios.js")
    for label, path in [("play-app.js", APP_PATH), ("play-ios.js", IOS_PATH)]:
        r = subprocess.run([node, "--check", path], capture_output=True, text=True)
        ck(f"node --check {label}", r.returncode == 0, r.stderr or r.stdout)

    tmpd = tempfile.mkdtemp(prefix="cb-ios-vd-")
    try:
        blocks = []
        for m in re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script>", play, re.IGNORECASE):
            attrs, code = m.group(1), m.group(2)
            if re.search(r"\bsrc=", attrs) or not code.strip():
                continue
            if re.search(r'type=["\']?(application/(ld\+)?json|text/(template|html|plain)|importmap)', attrs, re.IGNORECASE):
                continue
            blocks.append(code)
        all_ok = True
        bad_err = ""
        for idx, code in enumerate(blocks):
            p = os.path.join(tmpd, f"play_blk_{idx}.js")
            open(p, "w", encoding="utf-8").write(code)
            r = subprocess.run([node, "--check", p], capture_output=True, text=True)
            if r.returncode != 0:
                all_ok = False
                bad_err = f"block #{idx}: {(r.stderr or r.stdout)[:240]}"
                break
        ck(f"node --check {len(blocks)} khối <script> nội tuyến của play.html", all_ok, bad_err)

        print("4. Chạy thật trong Node — VD (vdWant / vdFrame / vdShow / vdHide / vdPlace / vdBlack / rtcClose)")
        m_maxh = re.search(r"const maxhWant = [^\n]+", play)
        m_qwire = re.search(r"const qWire = [^\n]+", play)
        vd_code = "\n".join([
            "const VD = { on: false, siteOff: false, ct: 0, bcN: 0, bcOk: 0, bcT: 0, pf: 0 };",
            extract_fn(play, "function rtcDirect("),
            extract_fn(play, "function vdLive("),
            extract_fn(play, "function vdWant("),
            extract_fn(play, "function vdSetStyle("),
            extract_fn(play, "function vdPlace("),
            extract_fn(play, "function cvSync("),
            extract_fn(play, "function vdQual("),
            extract_fn(play, "function vdShow("),
            extract_fn(play, "function vdHide("),
            extract_fn(play, "function vdBlack("),
            extract_fn(play, "function vdFrame("),
            extract_fn(play, "function rtcClose("),
            extract_fn(play, "function rtcFrame("),
            extract_fn(play, "function rtcTrack("),
            extract_fn(play, "function rtcCan("),
            extract_fn(play, "function fpsWant("),
            extract_fn(play, "function decOver("),
            extract_fn(play, "function qMsg("),
            extract_fn(play, "function onVideo("),
            extract_fn(play, "function swOut("),
            extract_fn(play, "function swPaint("),
            extract_fn(play, "function logoErr("),
            m_maxh.group(0) if m_maxh else "",
            m_qwire.group(0) if m_qwire else "",
        ])
        vd_harness = r"""
let nowMs = 1700000000000;
const _origNow = Date.now;
Date.now = () => nowMs;
globalThis.performance = { now: () => nowMs };

let IS_WEBKIT = true, IS_IOS = true, PREVIEW = false, TILE = false, T_FPS = 30, T_MAXH = 0, Q_MAXH = 0;
let HAS_VF = true, HAS_RVFC = true, HAS_RTC = true;
const SW_MAXH = 960;
const maxH = () => 1920;
const qMap = new Map();
const Q = { get: k => (qMap.has(k) ? qMap.get(k) : null) };
const store = {};
const lsGet = k => (k in store ? store[k] : null);
const lsSet = (k, v) => { store[k] = String(v); };

let drawCalls = [], vfCalls = 0, layoutCalls = 0, shownCalls = 0, worCalls = [], onFrameCalls = 0, styleWrites = 0;
let sentJson = [], toasts = [], rtcDowns = [], swVideoCalls = 0, swReused = [], swPaintCalls = 0, rvfcScheds = 0;
let blackPixels = false;

function mkStyle() {
  const backing = {};
  return new Proxy(backing, {
    get(t, k) { return t[k] || ""; },
    set(t, k, v) { styleWrites++; t[k] = v; return true; }
  });
}
function mkClassList() {
  const s = new Set();
  return { add: x => s.add(x), remove: x => s.delete(x), contains: x => s.has(x) };
}

const cv = {
  width: 540, height: 960,
  offsetLeft: 12, offsetTop: 24, offsetWidth: 360, offsetHeight: 640,
  style: { position: "", zIndex: "", transform: "translateY(40px)", transformOrigin: "0 0", transition: "transform .18s", opacity: "0.9", visibility: "visible", filter: "none" },
  parentElement: {
    children: [],
    firstChild: null,
    insertBefore(el) { this.children.unshift(el); this.firstChild = el; }
  }
};
const ctx = {
  drawImage(src, x, y, w, h) { drawCalls.push({ src, x, y, w, h, hadSrc: !!(src && src.srcObject), removed: !!(src && src._removed) }); }
};
let bcv = null, bctx = null;
const document = {
  body: { classList: mkClassList() },
  createElement(tag) {
    if (tag === "canvas") {
      return {
        width: 16, height: 16,
        getContext() {
          return {
            drawImage() {},
            getImageData() {
              const data = new Uint8ClampedArray(16 * 16 * 4);
              if (!blackPixels) { data[0] = 80; data[1] = 120; data[2] = 200; data[3] = 255; }
              return { data };
            }
          };
        }
      };
    }
    if (tag === "video") {
      let rvfcCb = null;
      const el = {
        muted: false, playsInline: false, autoplay: false,
        readyState: 4, videoWidth: 720, videoHeight: 1280, currentTime: 0,
        style: mkStyle(), srcObject: null, _removed: false,
        setAttribute() {},
        remove() { this._removed = true; },
        play() { return Promise.resolve(); },
        requestVideoFrameCallback(cb) { rvfcScheds++; rvfcCb = cb; },
        _tick(now, meta) { const cb = rvfcCb; rvfcCb = null; if (cb) cb(now, meta); }
      };
      return el;
    }
    return {};
  }
};
class MediaStream { constructor(tracks) { this.tracks = tracks; } }
class VideoFrame { constructor() { vfCalls++; } close() {} }
const T = { QUALITY: 0x16 };
const T_RTC = 0x1E;
const RT = { pc: null, dc: null, dcf: null, rx: null, vid: null, rd: null, on: false, seq: 1, t0: 0, n: 0, fails: 0, onT: 0, lastF: 0, fAt: 0, fTs: NaN, nextT: 0 };
const P = { id: "11111111-1111-4111-8111-111111111111", kind: "", q: "auto", pcf: 0, hz: 60, sw: false, fps30: false, wfps: 60, ws: null, stopped: false, ovl: [], vw: 540, vh: 960, frames: 0, bytes: 0, lastVid: 0, lastFrameOut: 0, bootWait0: 1, cx: { vidAt: 0 }, lastErr: "" };
const SW = { w: null, q: 0, n: 0, ids: new Map(), pend: null, raf: 0 };
const rtcWant = () => true;
function rtcLate() {}
function sendJSON(t, obj) { sentJson.push([t, obj]); }
function resetDecoder() {}
function swFlush() {}
function swVideo() { swVideoCalls++; }
function swReuse(b) { swReused.push(b); }
function swGL() { swPaintCalls++; return false; }
function swCPU() { swPaintCalls++; }
function rtcDown(why) { rtcDowns.push(why); }
function toast(msg) { toasts.push(msg); }
function errText(e) { return String(e); }
function worSave(id, w, h) { worCalls.push([id, w, h]); }
function layout() { layoutCalls++; }
function shown() { shownCalls++; }
function onFrame() { onFrameCalls++; }
function requestAnimationFrame(fn) { return 1; }
""" + vd_code + r"""
const out = {};

// 1) vdWant matrix
IS_WEBKIT = false; out.w_nonwebkit = vdWant();
IS_WEBKIT = true;  out.w_webkit = vdWant();
VD.siteOff = true; out.w_siteoff = vdWant(); VD.siteOff = false;
store.cb_vd = String(nowMs + 60000); out.w_future_ts = vdWant();
store.cb_vd = String(nowMs - 60000); out.w_past_ts = vdWant();
store.cb_vd = "0"; out.w_ls0 = vdWant();
store.cb_vd = "1"; IS_WEBKIT = false; out.w_ls1 = vdWant();
qMap.set("vd", "0"); out.w_q0 = vdWant();
qMap.set("vd", "1"); out.w_q1 = vdWant();
qMap.clear(); delete store.cb_vd; IS_WEBKIT = true;

// 2) rtcTrack -> VD mode (no VideoFrame, no canvas draw, vdShow on 1st frame after RT.on)
rtcTrack({ kind: "video" }, RT.seq);
const v = RT.vid;
v._tick(100, { mediaTime: 0.1, presentedFrames: 1 });   // RT.n=1 -> RT.on=true
out.after_f1 = { rtOn: RT.on, vdOn: VD.on, vfCalls, drawLen: drawCalls.length };
nowMs += 1000;
v._tick(116, { mediaTime: 0.116, presentedFrames: 2 }); // first frame after RT.on -> vdShow + resize 720x1280
out.after_f2 = {
  vdOn: VD.on, bodyVd: document.body.classList.contains("vd"),
  vZ: v.style.zIndex, cvZ: cv.style.zIndex,
  vfCalls, onFrameCalls, drawLen: drawCalls.length,
  frames: P.frames, vw: P.vw, vh: P.vh, cvW: cv.width, cvH: cv.height,
  worLen: worCalls.length, layoutCalls, shownCalls,
  vLeft: v.style.left, vTop: v.style.top, vW: v.style.width, vH: v.style.height,
  vFit: v.style.objectFit, vTf: v.style.transform, vTr: v.style.transition
};

// 3) Frame count cap (max 4) + idempotent vdPlace (0 extra writes)
v._tick(150, { mediaTime: 0.15, presentedFrames: 5 });  // +3
const fAfter3 = P.frames;
v._tick(250, { mediaTime: 0.25, presentedFrames: 25 }); // +20 -> capped to +4
out.frame_caps = { fAfter3, fAfterCap: P.frames };

const writesBefore = styleWrites;
vdPlace();
out.place_idempotent_writes = styleWrites - writesBefore;

// 4) vdBlack: 4 consecutive black checks -> auto fallback to canvas + cb_vd 7d
blackPixels = true;
VD.bcOk = 0; VD.bcN = 0; VD.bcT = 0;
for (let k = 0; k < 4; k++) {
  nowMs += 900;
  vdBlack();
}
out.black_fallback = {
  vdOn: VD.on,
  bodyVd: document.body.classList.contains("vd"),
  cvZ: cv.style.zIndex,
  vZ: v.style.zIndex,
  cbVdGtNow: Number(store.cb_vd) > nowMs + 6 * 86400000,
  vdWantNow: vdWant()
};
// Next rVFC frame should automatically take VideoFrame/canvas branch!
v._tick(300, { mediaTime: 0.3, presentedFrames: 26 });
out.after_fallback_vf = { vfCalls, onFrameCalls };

// 5) Re-enable VD and test rtcClose() copies last frame BEFORE clearing srcObject / remove()
delete store.cb_vd;
blackPixels = false;
vdShow();
drawCalls = [];
rtcClose();
out.close_sync = {
  vdOn: VD.on,
  drawCount: drawCalls.length,
  drewBeforeRemove: drawCalls.length === 1 && drawCalls[0].hadSrc === true && drawCalls[0].removed === false,
  vidCleared: RT.vid === null && v.srcObject === null && v._removed === true
};

// 6) 02/01 · #166: rtcCan matrix (5 tổ hợp iOS cũ / WebKit / Chrome)
function evalRtcCan(opts) {
  HAS_VF = !!opts.vf;
  HAS_RVFC = !!opts.rvfc;
  HAS_RTC = HAS_RVFC || (HAS_VF && !!opts.mstp);
  P.sw = !!opts.sw;
  IS_WEBKIT = !!opts.wk;
  VD.siteOff = !!opts.siteOff;
  RT.nextT = 0;
  return rtcCan();
}
out.rtc_can = {
  vf_nosw_wk: evalRtcCan({ vf: true, rvfc: true, sw: false, wk: true }),
  novf_sw_vd_rvfc: evalRtcCan({ vf: false, rvfc: true, sw: true, wk: true }),
  novf_novd: evalRtcCan({ vf: false, rvfc: true, sw: false, wk: false }),
  sw_vf_chrome: evalRtcCan({ vf: true, rvfc: true, mstp: true, sw: true, wk: false }),
  norvfc_novf: evalRtcCan({ vf: false, rvfc: false, sw: false, wk: true }),
};
HAS_VF = true; HAS_RVFC = true; HAS_RTC = true; IS_WEBKIT = true; VD.siteOff = false; P.sw = false;

// 7) fpsWant / maxhWant / qMsg khi sw / fps30 + trước và sau vdLive
P.hz = 60; P.q = "hd"; P.pcf = 0; P.kind = "";
P.sw = true; P.fps30 = false; RT.on = false; VD.on = false;
const sw_before = { fps: fpsWant(), maxh: maxhWant() };
RT.on = true; VD.on = true;
const sw_live = { fps: fpsWant(), maxh: maxhWant() };
P.sw = false; P.fps30 = true; RT.on = false; VD.on = false;
const f30_before = { fps: fpsWant(), qfps: qMsg("hd").fps };
RT.on = true; VD.on = true;
const f30_live = { fps: fpsWant(), qfps: qMsg("hd").fps };
out.qual_want = { sw_before, sw_live, f30_before, f30_live };

// 8) vdShow / vdHide gửi QUALITY đúng 1 lần khi sw, trả lại 30 / 960 khi tắt; không sw/fps30 → không gửi
sentJson = [];
P.ws = {}; P.stopped = false; P.q = "uhd"; P.sw = true; P.fps30 = false;
RT.on = true; VD.on = false; RT.vid = document.createElement("video");
vdShow();
vdShow(); // gọi lặp khi VD.on đã true → không gửi thêm
const qAfterShow = sentJson.filter(([t]) => t === T.QUALITY).map(([, o]) => o);
vdHide(false);
const qAfterHide = sentJson.filter(([t]) => t === T.QUALITY).map(([, o]) => o);
sentJson = [];
P.sw = false; P.fps30 = false; RT.on = true; VD.on = false;
vdShow();
vdHide(false);
const qNoSw = sentJson.filter(([t]) => t === T.QUALITY);
out.vd_qual = { qAfterShow, qAfterHide, qNoSwLen: qNoSw.length };

// 9) decOver khi đang nối UDP hình thẳng / vdLive vs khi RT.pc null
sentJson = []; toasts = []; delete store.cb_fps30;
P.fps30 = false; P.ovl = []; P.wfps = 60; P.q = "auto"; IS_WEBKIT = true; HAS_RVFC = true;
RT.pc = {}; RT.on = false; VD.on = false;
for (let i = 0; i < 4; i++) decOver();
const decConnecting = { fps30: P.fps30, cb: store.cb_fps30 || null, qLen: sentJson.length, toastLen: toasts.length };
RT.on = true; VD.on = true;
for (let i = 0; i < 4; i++) decOver();
const decVdLive = { fps30: P.fps30, cb: store.cb_fps30 || null, qLen: sentJson.length, toastLen: toasts.length };
RT.pc = null; RT.on = false; VD.on = false;
for (let i = 0; i < 3; i++) decOver();
const decNoRtc = { fps30: P.fps30, hasCb: !!store.cb_fps30, q: sentJson[0] || null, toastLen: toasts.length };
out.dec_over = { decConnecting, decVdLive, decNoRtc };

// 10) rtcTrack khi !HAS_VF + vdWant()=false → rtcDown, không gọi VideoFrame, không đặt rVFC tiếp
HAS_VF = false; IS_WEBKIT = false; RT.on = false; VD.on = false; RT.seq++;
vfCalls = 0; rtcDowns = [];
rtcTrack({ kind: "video" }, RT.seq);
const v2 = RT.vid;
const schedBefore = rvfcScheds;
v2._tick(400, { mediaTime: 0.4, presentedFrames: 1 });
out.novf_fallback = { rtcDowns, vfCalls, schedDelta: rvfcScheds - schedBefore };
HAS_VF = true; IS_WEBKIT = true;

// 11) Khung TCP / phần mềm về trễ khi RT.on → onVideo chỉ cộng bytes, swOut & swPaint swReuse + không vẽ
P.sw = true; RT.on = true; P.stopped = false; P.bytes = 100; swVideoCalls = 0; swReused = []; swPaintCalls = 0;
onVideo(new Uint8Array(25));
const lateBuf1 = new ArrayBuffer(16), lateBuf2 = new ArrayBuffer(16);
swOut({ buf: lateBuf1, width: 320, height: 640 });
SW.pend = { buf: lateBuf2, width: 320, height: 640 };
const cvWBefore = cv.width;
swPaint();
out.sw_late = {
  bytesAfter: P.bytes, swVideoCalls,
  reusedCount: swReused.length, swPaintCalls,
  cvUnchanged: cv.width === cvWBefore
};

// 12) logoErr: lỗi 4 lần → tải lại đúng 3 lần sau 800 / 2000 / 5000 ms với ?r=1..3
const logoTimers = [];
const _origST = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms) => { logoTimers.push({ fn, ms }); return logoTimers.length; };
const fakeImg = { tagName: "IMG", src: "/icon-192.png", dataset: {}, getAttribute(k) { return k === "src" ? this.src : null; } };
const otherImg = { tagName: "IMG", src: "/other.png", dataset: {} };
logoErr({ target: otherImg });
logoErr({ target: { tagName: "SCRIPT", src: "/icon-192.png" } });
for (let i = 0; i < 4; i++) {
  logoErr({ target: fakeImg });
  if (logoTimers[i]) logoTimers[i].fn();
}
globalThis.setTimeout = _origST;
out.logo = {
  retryCount: logoTimers.length,
  delays: logoTimers.map(x => x.ms),
  finalSrc: fakeImg.src,
  datasetLr: fakeImg.dataset.lr,
  otherSrc: otherImg.src
};

console.log(JSON.stringify(out));
"""
        vd_file = os.path.join(tmpd, "test_vd.js")
        open(vd_file, "w", encoding="utf-8").write(vd_harness)
        r = subprocess.run([node, vd_file], capture_output=True, text=True, encoding="utf-8")
        res = json.loads(r.stdout) if r.returncode == 0 else {"err": r.stderr or r.stdout}
        ck("Node VD chạy không lỗi", not res.get("err"), res)
        if not res.get("err"):
            ck(
                "vdWant(): đủ ưu tiên ?vd=1/0, cb_vd=1/0/mốc thời gian, VD.siteOff, IS_WEBKIT",
                res["w_nonwebkit"] is False and res["w_webkit"] is True and res["w_siteoff"] is False
                and res["w_future_ts"] is False and res["w_past_ts"] is True
                and res["w_ls0"] is False and res["w_ls1"] is True
                and res["w_q0"] is False and res["w_q1"] is True,
                res,
            )
            f1, f2 = res["after_f1"], res["after_f2"]
            ck(
                "Chế độ thẳng (02/01 · #168 R1): không tạo VideoFrame, không vẽ canvas, khung đầu bật RT.on + vdShow ngay + đổi cỡ + vdPlace",
                f1["rtOn"] is True and f1["vdOn"] is True and f1["vfCalls"] == 0 and f1["drawLen"] == 0
                and f2["vdOn"] is True and f2["bodyVd"] is True and f2["vZ"] == "1" and f2["cvZ"] == "0"
                and f2["vfCalls"] == 0 and f2["onFrameCalls"] == 0 and f2["drawLen"] == 0
                and f2["vw"] == 720 and f2["vh"] == 1280 and f2["cvW"] == 720 and f2["cvH"] == 1280
                and f2["worLen"] == 1 and f2["layoutCalls"] == 1 and f2["shownCalls"] == 2
                and f2["vLeft"] == "12px" and f2["vTop"] == "24px" and f2["vW"] == "360px" and f2["vH"] == "640px"
                and f2["vFit"] == "fill" and f2["vTf"] == "translateY(40px)",
                (f1, f2),
            )
            ck(
                "vdFrame() đếm khung theo presentedFrames (tối đa 4) & vdPlace() không ghi lặp (0 ghi thừa)",
                res["frame_caps"]["fAfter3"] == 5 and res["frame_caps"]["fAfterCap"] == 9
                and res["place_idempotent_writes"] == 0,
                (res["frame_caps"], res["place_idempotent_writes"]),
            )
            bf = res["black_fallback"]
            ck(
                "vdBlack(): 4 lần đen liền → vdHide(false), lưu cb_vd 7 ngày, tự về nhánh VideoFrame ngay trong phiên",
                bf["vdOn"] is False and bf["bodyVd"] is False and bf["cvZ"] == "1" and bf["vZ"] == "0"
                and bf["cbVdGtNow"] is True and bf["vdWantNow"] is False
                and res["after_fallback_vf"]["vfCalls"] == 1 and res["after_fallback_vf"]["onFrameCalls"] == 1,
                (bf, res["after_fallback_vf"]),
            )
            cs = res["close_sync"]
            ck(
                "rtcClose(): chép khung cuối (cvSync) TRƯỚC khi gỡ srcObject / remove thẻ video",
                cs["vdOn"] is False and cs["drawCount"] == 1 and cs["drewBeforeRemove"] is True and cs["vidCleared"] is True,
                cs,
            )
            rc = res["rtc_can"]
            ck(
                "rtcCan(): đủ 5 tổ hợp (có VF/WebKit · không VF + sw + vdWant + rVFC · không VF + vdWant=false · sw + VF + Chrome · không rVFC + không VF)",
                rc["vf_nosw_wk"] is True
                and rc["novf_sw_vd_rvfc"] is True
                and rc["novf_novd"] is False
                and rc["sw_vf_chrome"] is False
                and rc["norvfc_novf"] is False,
                rc,
            )
            qw = res["qual_want"]
            ck(
                "fpsWant() / maxhWant() / qMsg(): sw chưa thẳng → 30 / ≤960; sw + vdLive → 60 / maxH(); fps30 + vdLive → 60 & không ép fps=30",
                qw["sw_before"] == {"fps": 30, "maxh": 960}
                and qw["sw_live"] == {"fps": 60, "maxh": 1920}
                and qw["f30_before"]["fps"] == 30 and qw["f30_before"]["qfps"] == 30
                and qw["f30_live"]["fps"] == 60 and "qfps" not in qw["f30_live"],
                qw,
            )
            vq = res["vd_qual"]
            ck(
                "vdShow() gửi QUALITY đúng 1 lần (fps 60, maxh 1920) khi sw; vdHide() gửi lại fps 30 + maxh 960; không sw/fps30 → không gửi",
                len(vq["qAfterShow"]) == 1
                and vq["qAfterShow"][0].get("fps") == 60 and vq["qAfterShow"][0].get("maxh") == 1920
                and vq["qAfterShow"][0].get("q") == "hd" and vq["qAfterShow"][0].get("uhd") == 1
                and len(vq["qAfterHide"]) == 2
                and vq["qAfterHide"][1].get("fps") == 30 and vq["qAfterHide"][1].get("maxh") == 960
                and vq["qNoSwLen"] == 0,
                vq,
            )
            do = res["dec_over"]
            ck(
                "decOver(): đang nối UDP hình thẳng hoặc vdLive → không đặt fps30; RT.pc null → đặt fps30 + nhớ + báo như cũ",
                do["decConnecting"] == {"fps30": False, "cb": None, "qLen": 0, "toastLen": 0}
                and do["decVdLive"] == {"fps30": False, "cb": None, "qLen": 0, "toastLen": 0}
                and do["decNoRtc"]["fps30"] is True and do["decNoRtc"]["hasCb"] is True
                and do["decNoRtc"]["q"] == [0x16, {"q": "auto", "fps": 30}]
                and do["decNoRtc"]["toastLen"] == 1,
                do,
            )
            nf = res["novf_fallback"]
            ck(
                "rtcTrack() khi !HAS_VF + rời hình thẳng: gọi rtcDown, không tạo VideoFrame, không gọi rVFC tiếp",
                nf["rtcDowns"] == ["máy này chỉ xem được hình thẳng"] and nf["vfCalls"] == 0 and nf["schedDelta"] == 0,
                nf,
            )
            sl = res["sw_late"]
            ck(
                "Khung TCP / phần mềm về trễ khi RT.on: onVideo chỉ cộng bytes; swOut & swPaint trả buf (swReuse), không vẽ/đổi cỡ",
                sl["bytesAfter"] == 126 and sl["swVideoCalls"] == 0
                and sl["reusedCount"] == 2 and sl["swPaintCalls"] == 0 and sl["cvUnchanged"] is True,
                sl,
            )
            lg = res["logo"]
            ck(
                "logoErr(): ảnh /icon-192.png lỗi 4 lần → tải lại đúng 3 lần (0,8 / 2 / 5 s, ?r=1..3); bỏ qua ảnh khác",
                lg["retryCount"] == 3 and lg["delays"] == [800, 2000, 5000]
                and lg["finalSrc"] == "/icon-192.png?r=3" and lg["datasetLr"] == "3"
                and lg["otherSrc"] == "/other.png",
                lg,
            )

        print("4b. Chạy thật trong Node — 02/01 · #168 R1: rtcFrame() khung vd hiện ngay vs khung thường bỏ khung đầu")
        r1_harness = r"""
let nowMs = 1700000000000;
Date.now = () => nowMs;
globalThis.performance = { now: () => nowMs };
const T_RTC = 0x1E;
let RT, P, sent, vdCalls, onCalls, resetCalls, flushCalls;
function rtcLate() {}
function sendJSON(t, obj) { sent.push([t, obj]); }
function resetDecoder() { resetCalls++; }
function swFlush() { flushCalls++; }
function vdFrame(f) { vdCalls.push(f); }
function onFrame(f) { onCalls.push(f); }
""" + extract_fn(play, "function rtcFrame(") + r"""
function init() {
  RT = { on: false, n: 0, lastF: 0, onT: 0, t0: nowMs - 120, fails: 0 };
  P = { lastVid: 0, cx: { vidAt: 0 } };
  sent = []; vdCalls = []; onCalls = []; resetCalls = 0; flushCalls = 0;
}
// (1) Khung vd đầu tiên
init();
let vdClosed = 0;
const vdF = { vd: 1, close() { vdClosed++; } };
rtcFrame(vdF);
const vdRes = {
  rtOn: RT.on,
  sentOn: sent.filter(([t, o]) => t === T_RTC && o && o.t === "on").length,
  vdCalls: vdCalls.length,
  onCalls: onCalls.length,
  closed: vdClosed,
  lastVid: P.lastVid,
  vidAt: P.cx.vidAt,
};
// (2) Khung thường (VideoFrame) đầu tiên
init();
let vfClosed = 0;
const vfF = { close() { vfClosed++; } };
rtcFrame(vfF);
const vfRes = {
  rtOn: RT.on,
  sentOn: sent.filter(([t, o]) => t === T_RTC && o && o.t === "on").length,
  vdCalls: vdCalls.length,
  onCalls: onCalls.length,
  closed: vfClosed,
  lastVid: P.lastVid,
  vidAt: P.cx.vidAt,
};
console.log(JSON.stringify({ vdRes, vfRes }));
"""
        r1_file = os.path.join(tmpd, "test_r1_rtcframe.js")
        open(r1_file, "w", encoding="utf-8").write(r1_harness)
        r1p = subprocess.run([node, r1_file], capture_output=True, text=True, encoding="utf-8")
        r1_out = json.loads(r1p.stdout) if r1p.returncode == 0 else {"err": r1p.stderr or r1p.stdout}
        ck("Node R1 rtcFrame chạy không lỗi", not r1_out.get("err"), r1_out)
        if not r1_out.get("err"):
            vr, fr = r1_out["vdRes"], r1_out["vfRes"]
            ck(
                "02/01 · #168 R1: khung vd đầu tiên gọi vdFrame đúng 1 lần, RT.on=true, gửi 'on' 1 lần, không close(), cập nhật lastVid & vidAt",
                vr["rtOn"] is True and vr["sentOn"] == 1 and vr["vdCalls"] == 1 and vr["onCalls"] == 0
                and vr["closed"] == 0 and vr["lastVid"] > 0 and vr["vidAt"] > 0,
                vr,
            )
            ck(
                "02/01 · #168 R1: khung thường (VideoFrame) đầu tiên giữ nguyên — không gọi onFrame, có close(), RT.on=true, gửi 'on' 1 lần",
                fr["rtOn"] is True and fr["sentOn"] == 1 and fr["vdCalls"] == 0 and fr["onCalls"] == 0
                and fr["closed"] == 1 and fr["lastVid"] == 0 and fr["vidAt"] == 0,
                fr,
            )

        print("5. Chạy thật trong Node — play-ios.js (hello / view / machines / clipboard / open / account / hap)")
        ios_harness = r"""
const fs = require("fs");
const vm = require("vm");
const code = fs.readFileSync(process.argv[2], "utf8");

const sent = [];
let helloFailOnce = true;
const timeouts = [];
const intervals = [];
const docListeners = {};
const bodyObs = [];
const htmlObs = [];
const opened = [];
let clipStore = "tu-iphone";

const slotEl = {
  id: "cba-app-slot",
  _html: "",
  _els: {},
  set innerHTML(v) {
    this._html = String(v);
    this._els = {};
    if (this._html.includes('id="cba-ios-lock"')) {
      this._els["#cba-ios-lock"] = {
        checked: this._html.includes('id="cba-ios-lock" role="switch" aria-checked="true"'),
        disabled: false,
        attrs: {},
        listeners: {},
        setAttribute(k, val) { this.attrs[k] = val; },
        addEventListener(ev, fn) { this.listeners[ev] = fn; }
      };
    }
    if (this._html.includes('id="cba-ios-lock-err"')) {
      this._els["#cba-ios-lock-err"] = { hidden: true, textContent: "" };
    }
    if (this._html.includes('id="cba-ios-notif"')) {
      this._els["#cba-ios-notif"] = {
        checked: this._html.includes('id="cba-ios-notif" role="switch" aria-checked="true"'),
        disabled: false,
        attrs: {},
        listeners: {},
        setAttribute(k, val) { this.attrs[k] = val; },
        addEventListener(ev, fn) { this.listeners[ev] = fn; }
      };
    }
    if (this._html.includes('id="cba-ios-notif-note"')) {
      this._els["#cba-ios-notif-note"] = { hidden: this._html.includes('id="cba-ios-notif-note" style="margin-top:6px;color:var(--warn)" hidden') };
    }
  },
  get innerHTML() { return this._html; },
  querySelector(sel) { return this._els[sel] || null; }
};
const accBox = {
  id: "cba-p-account",
  querySelector(sel) { return sel === "#cba-app-slot" ? slotEl : null; }
};

class FakeMO {
  constructor(cb) { this.cb = cb; }
  observe(target) {
    if (target === sandbox.document.body) bodyObs.push(this.cb);
    else htmlObs.push(this.cb);
  }
}

const sandbox = {
  console,
  Promise,
  Object,
  Array,
  String,
  Number,
  Boolean,
  JSON,
  Date,
  RegExp,
  Error,
  MutationObserver: FakeMO,
  setTimeout(fn, ms) { const id = timeouts.length + 1; timeouts.push({ id, fn, ms, cleared: false }); return id; },
  clearTimeout(id) { const t = timeouts.find(x => x.id === id); if (t) t.cleared = true; },
  setInterval(fn, ms) { const id = intervals.length + 1; intervals.push({ id, fn, ms }); return id; },
  clearInterval() {},
  VER: "web-3.96",
  LANG: "vi",
  P: { id: "", name: "", kind: "", vw: 540, vh: 960 },
  WALL: { rows: [], vps: [], vm: [], shell: true },
  openPhone(id, kind) { opened.push([id, kind]); },
  wallStop() {},
  loadMine: async function () {
    return { rows: sandbox.WALL.rows, vps: sandbox.WALL.vps, vm: sandbox.WALL.vm };
  },
  document: {
    body: { dataset: { view: "" } },
    documentElement: {
      _theme: "light",
      getAttribute(k) { return k === "data-theme" ? this._theme : null; }
    },
    getElementById(id) {
      if (id === "cba-p-account") return accBox;
      if (id === "cba-app-slot") return slotEl;
      return null;
    },
    addEventListener(ev, fn) { docListeners[ev] = fn; }
  },
  navigator: {
    userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) CBiOS/1.0",
    clipboard: {
      readText: () => Promise.resolve("orig"),
      writeText: () => Promise.resolve()
    }
  },
  webkit: {
    messageHandlers: {
      cb: {
        postMessage(msg) {
          sent.push(msg);
          if (msg.a === "hello") {
            if (helloFailOnce) { helloFailOnce = false; return Promise.reject(new Error("busy")); }
            return Promise.resolve({ v: 1, app: "1.0", build: "12", ios: "18.1", model: "iPhone15,2", pad: false, bio: "face", lock: false, notif: "off", hz: 120, rot: true });
          }
          if (msg.a === "clip.get") return Promise.resolve({ s: clipStore });
          if (msg.a === "clip.set") { clipStore = msg.s; return Promise.resolve(true); }
          if (msg.a === "lock") return Promise.resolve({ lock: !!msg.on, err: "" });
          if (msg.a === "notif") return Promise.resolve({ notif: msg.on ? "denied" : "off" });
          return Promise.resolve(true);
        }
      }
    }
  }
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(code, sandbox);

(async () => {
  const flush = () => new Promise(r => setImmediate(r));
  await flush(); await flush();

  // Trigger hello retry timer (1000ms)
  const retryT = timeouts.find(t => !t.cleared && t.ms === 1000);
  if (retryT) retryT.fn();
  await flush(); await flush();

  const helloMsgs = sent.filter(m => m.a === "hello");
  const viewsBeforeInit = sent.filter(m => m.a === "view").length;

  // View changes: login -> list -> unchanged -> play
  sandbox.document.body.dataset.view = "v-login";
  bodyObs.forEach(fn => fn());
  // Try machines while logged out -> should NOT send
  sandbox.WALL.rows = [{ id: "11111111-1111-4111-8111-111111111111", name: "Phone A", expires_at: "2027-01-05T00:00:00Z" }];
  intervals.forEach(x => x.fn());
  const machWhileLogin = sent.filter(m => m.a === "machines").length;

  // CBN.open while logged out: reject bad uuid, queue valid uuid
  const badOpen1 = sandbox.CBN.open("not-a-uuid", "");
  const badOpen2 = sandbox.CBN.open("11111111-1111-4111-8111-111111111111", "evil");
  const queuedOpen = sandbox.CBN.open("11111111-1111-4111-8111-111111111111", "");
  const openedWhileLogin = opened.length;

  // Enter v-list -> flushes pending open + sends view once (clear WALL first so loadMine sends the single full list)
  sandbox.WALL.rows = [];
  sandbox.document.body.dataset.view = "v-list";
  bodyObs.forEach(fn => fn());
  bodyObs.forEach(fn => fn()); // duplicate -> should not re-send view

  // loadMine with all 3 kinds (rows incl. shared, vps, vm with shared pc deduplication)
  const vmPcId = "33333333-3333-4333-8333-333333333333";
  sandbox.WALL.rows = [
    { id: "11111111-1111-4111-8111-111111111111", name: "Phone A", expires_at: "2027-01-05T00:00:00Z", status: "active" },
    { id: "11111111-1111-4111-8111-111111111112", name: "Shared B", shared: true, expires_at: "2027-01-06T00:00:00Z" }
  ];
  sandbox.WALL.vps = [
    { until: "2027-01-07T00:00:00Z", label: "GPU 1", pc: { id: "22222222-2222-4222-8222-222222222222", name: "PC 1" } },
    { until: "2027-01-08T00:00:00Z", label: "Dup VM PC", pc: { id: vmPcId, name: "Dup" } }
  ];
  sandbox.WALL.vm = [
    { id: 99, pc: vmPcId, label: "NVMe 1", until: "2027-01-08T00:00:00Z" }
  ];
  await sandbox.loadMine();
  await sandbox.loadMine(); // unchanged -> should not re-send
  await flush();
  const machCountAfterDupLoad = sent.filter(m => m.a === "machines").length;

  // Switch to v-play (landscape + dark + en)
  sandbox.P.id = "22222222-2222-4222-8222-222222222222";
  sandbox.P.name = "GPU 1";
  sandbox.P.kind = "pc";
  sandbox.P.vw = 1280;
  sandbox.P.vh = 720;
  sandbox.document.documentElement._theme = "dark";
  sandbox.LANG = "en";
  sandbox.document.body.dataset.view = "v-play";
  bodyObs.forEach(fn => fn());

  // Direct open while logged in: (a) other machine -> openPhone once, (b) same active machine -> true & no call, (c) same machine with P.stopped = true -> openPhone again
  const openOther = sandbox.CBN.open("44444444-4444-4444-8444-444444444444", "pc");
  const openedAfterOther = opened.length;
  const openSame = sandbox.CBN.open("22222222-2222-4222-8222-222222222222", "pc");
  const openedAfterSame = opened.length;
  sandbox.P.stopped = true;
  const openStopped = sandbox.CBN.open("22222222-2222-4222-8222-222222222222", "pc");
  sandbox.P.stopped = false;

  // Clipboard via bridge
  const read1 = await sandbox.navigator.clipboard.readText();
  await sandbox.navigator.clipboard.writeText("xin-chao");
  const read2 = await sandbox.navigator.clipboard.readText();

  // Account card rendering + toggle lock & notif
  sandbox.LANG = "vi";
  sandbox.CBN.account(accBox);
  const accHtmlVi = slotEl.innerHTML;
  const lockEl = slotEl.querySelector("#cba-ios-lock");
  lockEl.checked = true;
  lockEl.listeners.change();
  const notifEl = slotEl.querySelector("#cba-ios-notif");
  notifEl.checked = true;
  notifEl.listeners.change();
  await flush(); await flush();
  const notifDeniedHidden = slotEl.querySelector("#cba-ios-notif-note").hidden;

  // Hide bio row when bio === ""
  sandbox.CBN.info.bio = "";
  sandbox.CBN.account(accBox);
  const hasLockWhenNoBio = slotEl.innerHTML.includes("cba-ios-lock");

  // Haptics: button triggers hap, canvas does not
  if (docListeners.click) {
    docListeners.click({ target: { id: "cv", tagName: "CANVAS", closest: () => null } });
    docListeners.click({ target: { id: "b1", tagName: "BUTTON", disabled: false, closest: () => ({ disabled: false }) } });
    docListeners.click({ target: { id: "b2", tagName: "BUTTON", disabled: false, closest: () => ({ disabled: false }) } }); // throttled < 60ms
  }

  console.log(JSON.stringify({
    helloCount: helloMsgs.length,
    helloWeb: helloMsgs[0] && helloMsgs[0].web,
    info: sandbox.CBN.info,
    rot: sandbox.CBN.rot,
    viewsBeforeInit,
    views: sent.filter(m => m.a === "view"),
    machWhileLogin,
    machCountAfterDupLoad,
    machinesMsgs: sent.filter(m => m.a === "machines"),
    badOpen1, badOpen2, queuedOpen, openedWhileLogin, openOther, openedAfterOther, openSame, openedAfterSame, openStopped, opened,
    read1, read2,
    accHasTitle: accHtmlVi.includes("App CloudBlue"),
    accHasFace: accHtmlVi.includes("Khoá app bằng Face ID"),
    accHasVer: accHtmlVi.includes("App 1.0 (12) · iOS 18.1"),
    lockStateAfter: sandbox.CBN.info.lock,
    notifStateAfter: sandbox.CBN.info.notif,
    notifDeniedHidden,
    hasLockWhenNoBio,
    haps: sent.filter(m => m.a === "hap")
  }));
})();
"""
        ios_test_file = os.path.join(tmpd, "test_ios.js")
        open(ios_test_file, "w", encoding="utf-8").write(ios_harness)
        r2 = subprocess.run([node, ios_test_file, IOS_PATH], capture_output=True, text=True, encoding="utf-8")
        res2 = json.loads(r2.stdout) if r2.returncode == 0 else {"err": r2.stderr or r2.stdout}
        ck("Node play-ios.js chạy không lỗi", not res2.get("err"), res2)
        if not res2.get("err"):
            ck(
                "hello: gửi {web: VER} ngay, lỗi tự thử lại và lưu trả lời vào CBN.info + CBN.rot === true",
                res2["helloCount"] == 2 and res2["helloWeb"] == "web-3.96"
                and res2["info"] and res2["info"]["app"] == "1.0" and res2["info"]["build"] == "12"
                and res2["rot"] is True,
                (res2["helloCount"], res2["info"], res2["rot"]),
            )
            views = res2["views"]
            ck(
                "view: chưa có data-view không gửi; chỉ gửi khi đổi; v-list có id rỗng; v-play gửi đủ id/name/kind/land/ccw/dark/lang",
                res2["viewsBeforeInit"] == 0
                and len(views) == 3
                and views[0]["v"] == "login" and views[0]["id"] == ""
                and views[1]["v"] == "list" and views[1]["id"] == ""
                and views[2]["v"] == "play" and views[2]["id"] == "22222222-2222-4222-8222-222222222222"
                and views[2]["name"] == "GPU 1" and views[2]["kind"] == "pc"
                and views[2]["land"] is True and "ccw" in views[2] and isinstance(views[2]["ccw"], bool)
                and views[2]["dark"] is True and views[2]["lang"] == "en",
                views,
            )
            mms = res2["machinesMsgs"]
            m_list = mms[0]["list"] if mms else []
            kinds = [x["kind"] for x in m_list]
            ck(
                "machines: không gửi khi chưa đăng nhập; gửi đủ 3 loại ('' + shared, 'pc', 'vm'), loại trùng, không gửi lặp, đổi lang thì gửi lại",
                res2["machWhileLogin"] == 0
                and res2["machCountAfterDupLoad"] == 1
                and len(mms) == 2
                and mms[0]["lang"] == "vi" and mms[1]["lang"] == "en"
                and len(m_list) == 4
                and kinds.count("") == 2 and kinds.count("pc") == 1 and kinds.count("vm") == 1
                and any(x["name"] == "Shared B" and x["until"] == "2027-01-06T00:00:00Z" for x in m_list),
                (res2["machCountAfterDupLoad"], mms),
            )
            ck(
                "clipboard: readText/writeText đi qua clip.get / clip.set của app",
                res2["read1"] == "tu-iphone" and res2["read2"] == "xin-chao",
                (res2["read1"], res2["read2"]),
            )
            ck(
                "CBN.open: từ chối UUID / kind sai; nhớ khi chưa đăng nhập rồi mở khi vào danh sách; mở thẳng khi đã đăng nhập (máy khác / đang xem / đã dừng)",
                res2["badOpen1"] is False and res2["badOpen2"] is False
                and res2["queuedOpen"] is True and res2["openedWhileLogin"] == 0
                and res2["openOther"] is True and res2["openedAfterOther"] == 2
                and res2["openSame"] is True and res2["openedAfterSame"] == 2
                and res2["openStopped"] is True
                and res2["opened"] == [
                    ["11111111-1111-4111-8111-111111111111", ""],
                    ["44444444-4444-4444-8444-444444444444", "pc"],
                    ["22222222-2222-4222-8222-222222222222", "pc"],
                ],
                (res2["openOther"], res2["openedAfterOther"], res2["openSame"], res2["openedAfterSame"], res2["openStopped"], res2["opened"]),
            )
            ck(
                "CBN.account + hap: dựng thẻ Face ID / nhắc hạn / phiên bản, ẩn Face ID khi bio rỗng, rung nút & không rung canvas",
                res2["accHasTitle"] and res2["accHasFace"] and res2["accHasVer"]
                and res2["lockStateAfter"] is True and res2["notifStateAfter"] == "denied"
                and res2["notifDeniedHidden"] is False
                and res2["hasLockWhenNoBio"] is False
                and len(res2["haps"]) == 1 and res2["haps"][0]["k"] == "sel",
                {k: res2[k] for k in ("accHasTitle", "accHasFace", "accHasVer", "lockStateAfter", "notifStateAfter", "notifDeniedHidden", "hasLockWhenNoBio", "haps")},
            )

        print("6. Chạy thật trong Node — 02/01 · #166: wallRender / wallWatch / _cbaShell / wallStop (chống nạp iframe 2 lần)")
        m_wall = re.search(r"const WALL = [^\n]+", play)
        m_can_phone = re.search(r"const canPhone = [^\n]+", play)
        m_can_pc = re.search(r"const canPc = [^\n]+", play)
        wall_code = "\n".join([
            m_wall.group(0) if m_wall else "",
            m_can_phone.group(0) if m_can_phone else "",
            m_can_pc.group(0) if m_can_pc else "",
            extract_fn(play, "function wallLeft("),
            extract_fn(play, "function wallStop("),
            extract_fn(play, "function wallWatch("),
            extract_fn(play, "window._cbaShell = function") + ";",
            extract_fn(play, "function wallAttach("),
            extract_fn(play, "function wallDetach("),
            extract_fn(play, "function wallRender("),
        ])
        wall_harness = r"""
const window = globalThis;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const CBA_STORE = false, MULTI = false, TEST = false, sb = {}, PAGE = "/play.html";
const ST = { active: ["Đang chạy", "ok"] };
const lsGet = () => null;
const lsSet = () => {};
const L = (vi) => vi;
const esc = s => String(s == null ? "" : s);
const fmtT = () => "";

let timers = [], nextTid = 1;
globalThis.setTimeout = (fn, ms) => { const id = nextTid++; timers.push({ id, fn, ms, cleared: false }); return id; };
globalThis.clearTimeout = (id) => { const t = timers.find(x => x.id === id); if (t) t.cleared = true; };

let obsCreated = 0, obsDisc = 0, observed = [], iframesCreated = 0;
globalThis.IntersectionObserver = class FakeIO {
  constructor(cb) { obsCreated++; this.cb = cb; }
  observe(el) { observed.push(el); }
  disconnect() { obsDisc++; }
};

const listBox = {
  _html: "",
  _boxes: [],
  set innerHTML(v) {
    this._html = String(v);
    this._boxes = [];
    const re = /data-wid="([^"]+)"/g;
    let m;
    while ((m = re.exec(this._html)) !== null) {
      this._boxes.push({
        dataset: { wid: m[1], wkind: "", wname: "Phone" },
        firstChild: null,
        classList: { remove() {} },
        insertBefore(fr) { this.firstChild = fr; }
      });
    }
  },
  get innerHTML() { return this._html; },
  querySelectorAll(sel) { return sel === ".wbox[data-wid]" ? this._boxes : []; }
};
const $ = id => (id === "list" ? listBox : null);
const document = {
  readyState: "interactive",
  body: { dataset: { view: "v-list" } },
  createElement(tag) {
    if (tag === "iframe") { iframesCreated++; return { title: "", src: "", remove() {} }; }
    return {};
  }
};
""" + wall_code + r"""
const sampleRows = [{ id: "11111111-1111-4111-8111-111111111111", name: "Phone 1", status: "active" }];
const out = {};

// (a) wallRender lúc chưa có khung -> chưa gắn iframe / chưa tạo observer; gọi _cbaShell -> tạo đúng 1 observer
WALL.rows = sampleRows;
WALL.shell = false;
document.readyState = "interactive";
wallRender();
const aBefore = { obsCreated, frames: WALL.frames.size, iframesCreated, gt: WALL.gt, tMs: timers[0] && timers[0].ms };
window._cbaShell();
const aAfter = { obsCreated, shell: WALL.shell, gt: WALL.gt, cleared: timers[0] && timers[0].cleared, obsLen: observed.length };
out.a = { before: aBefore, after: aAfter };

// (b) khung đã dựng -> tạo ngay (và readyState === "complete" cũng tạo ngay)
obsCreated = 0; observed = []; timers = [];
WALL.shell = true;
document.readyState = "interactive";
wallRender();
const bShell = { obsCreated, gt: WALL.gt, timersLen: timers.length, obsLen: observed.length };
obsCreated = 0; observed = []; timers = [];
WALL.shell = false;
document.readyState = "complete";
wallRender();
const bComplete = { obsCreated, gt: WALL.gt, timersLen: timers.length, obsLen: observed.length };
out.b = { bShell, bComplete };

// (c) quá 2,5 giây không có khung -> tự tạo
obsCreated = 0; observed = []; timers = [];
WALL.shell = false;
document.readyState = "interactive";
wallRender();
const cBefore = { obsCreated, gt: WALL.gt, tMs: timers[0] && timers[0].ms };
timers[0].fn();
const cAfter = { obsCreated, gt: WALL.gt, obsLen: observed.length };
out.c = { before: cBefore, after: cAfter };

// (d) wallStop xoá hẹn giờ
obsCreated = 0; observed = []; timers = [];
WALL.shell = false;
document.readyState = "interactive";
wallRender();
const dBefore = { gt: WALL.gt, cleared: timers[0] && timers[0].cleared };
wallStop();
const dAfter = { gt: WALL.gt, cleared: timers[0] && timers[0].cleared, obs: WALL.obs };
out.d = { before: dBefore, after: dAfter };

console.log(JSON.stringify(out));
"""
        wall_test_file = os.path.join(tmpd, "test_wall.js")
        open(wall_test_file, "w", encoding="utf-8").write(wall_harness)
        r3 = subprocess.run([node, wall_test_file], capture_output=True, text=True, encoding="utf-8")
        res3 = json.loads(r3.stdout) if r3.returncode == 0 else {"err": r3.stderr or r3.stdout}
        ck("Node wallWatch / _cbaShell chạy không lỗi", not res3.get("err"), res3)
        if not res3.get("err"):
            ck(
                "(a) wallRender lúc chưa có khung → chưa gắn iframe / chưa tạo observer; gọi _cbaShell → huỷ hẹn giờ & tạo đúng 1 observer",
                res3["a"]["before"]["obsCreated"] == 0
                and res3["a"]["before"]["frames"] == 0
                and res3["a"]["before"]["iframesCreated"] == 0
                and res3["a"]["before"]["gt"] > 0
                and res3["a"]["before"]["tMs"] == 2500
                and res3["a"]["after"]["obsCreated"] == 1
                and res3["a"]["after"]["shell"] is True
                and res3["a"]["after"]["gt"] == 0
                and res3["a"]["after"]["cleared"] is True
                and res3["a"]["after"]["obsLen"] == 1,
                res3["a"],
            )
            ck(
                "(b) khung đã dựng (WALL.shell=true) hoặc readyState=complete → tạo observer ngay, không đặt hẹn giờ",
                res3["b"]["bShell"] == {"obsCreated": 1, "gt": 0, "timersLen": 0, "obsLen": 1}
                and res3["b"]["bComplete"] == {"obsCreated": 1, "gt": 0, "timersLen": 0, "obsLen": 1},
                res3["b"],
            )
            ck(
                "(c) quá 2,5 giây không có khung → tự tạo observer dự phòng",
                res3["c"]["before"]["obsCreated"] == 0
                and res3["c"]["before"]["gt"] > 0
                and res3["c"]["before"]["tMs"] == 2500
                and res3["c"]["after"]["obsCreated"] == 1
                and res3["c"]["after"]["gt"] == 0
                and res3["c"]["after"]["obsLen"] == 1,
                res3["c"],
            )
            ck(
                "(d) wallStop() xoá hẹn giờ WALL.gt",
                res3["d"]["before"]["gt"] > 0
                and res3["d"]["before"]["cleared"] is False
                and res3["d"]["after"]["gt"] == 0
                and res3["d"]["after"]["cleared"] is True
                and res3["d"]["after"]["obs"] is None,
                res3["d"],
            )

        print("7. Chạy thật trong Node — 02/01 · #168 R6: play-ios.js hello đợi khung tab / không đợi / hết 2500 ms")
        r6_harness = r"""
const fs = require("fs");
const vm = require("vm");
const code = fs.readFileSync(process.argv[2], "utf8");

function runCase(opts) {
  const sent = [];
  const timeouts = [];
  const bodyObs = [];
  let origShellCalled = 0;
  const cls = new Set(opts.classes || []);

  class FakeMO {
    constructor(cb) { this.cb = cb; this.disconnected = false; }
    observe(target) { if (target === sandbox.document.body) bodyObs.push(this); }
    disconnect() { this.disconnected = true; }
  }

  const sandbox = {
    console, Promise, Object, Array, String, Number, Boolean, JSON, Date, RegExp, Error,
    MutationObserver: FakeMO,
    setTimeout(fn, ms) { const id = timeouts.length + 1; timeouts.push({ id, fn, ms, cleared: false }); return id; },
    clearTimeout(id) { const t = timeouts.find(x => x.id === id); if (t) t.cleared = true; },
    setInterval() { return 1; },
    clearInterval() {},
    VER: "web-3.96",
    LANG: "vi",
    P: { id: "", name: "", kind: "", vw: 540, vh: 960 },
    WALL: { rows: [], vps: [], vm: [], shell: !!opts.wallShell },
    location: { search: opts.search || "" },
    document: {
      body: {
        dataset: { view: opts.view || "" },
        classList: {
          add(c) { cls.add(c); },
          remove(c) { cls.delete(c); },
          contains(c) { return cls.has(c); }
        }
      },
      documentElement: { getAttribute() { return null; } },
      getElementById() { return null; },
      addEventListener() {}
    },
    navigator: { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) CBiOS/1.0" },
    webkit: {
      messageHandlers: {
        cb: {
          postMessage(msg) {
            sent.push(msg);
            return Promise.resolve({ v: 1, app: "1.0", build: "1", ios: "18.1", rot: true });
          }
        }
      }
    }
  };
  if (opts.hasOrigShell) {
    sandbox._cbaShell = function () { origShellCalled++; return "orig-ok"; };
  }
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  const helloCount = () => sent.filter(m => m.a === "hello").length;
  return { sandbox, sent, timeouts, bodyObs, helloCount, getOrigShell: () => origShellCalled };
}

// (1) Đợi _cbaShell (giữ nguyên hàm cũ + huỷ hẹn giờ 2500ms)
const c1 = runCase({ hasOrigShell: true });
const c1Before = c1.helloCount();
const c1Timer = c1.timeouts.find(t => t.ms === 2500);
const c1ShellRet = c1.sandbox._cbaShell();
const c1After = c1.helloCount();
// Gọi lại không gửi thêm
c1.sandbox._cbaShell();
const c1AfterDup = c1.helloCount();

// (2) Đợi class cba-ready qua MutationObserver
const c2 = runCase({});
const c2Before = c2.helloCount();
c2.sandbox.document.body.classList.add("cba-ready");
c2.bodyObs.forEach(o => { if (!o.disconnected) o.cb(); });
const c2After = c2.helloCount();

// (3) Hết 2500 ms vẫn chưa xong → tự gửi
const c3 = runCase({});
const c3Before = c3.helloCount();
const c3Timer = c3.timeouts.find(t => t.ms === 2500 && !t.cleared);
if (c3Timer) c3Timer.fn();
const c3After = c3.helloCount();

// (4) Không đợi: đã có cba-ready / WALL.shell / v-login / ?id= / ?pc= / ?rd=
const nwReady = runCase({ classes: ["cba-ready"] }).helloCount();
const nwShell = runCase({ wallShell: true }).helloCount();
const nwLogin = runCase({ view: "v-login" }).helloCount();
const nwId = runCase({ search: "?id=11111111-1111-4111-8111-111111111111" }).helloCount();
const nwPc = runCase({ search: "?pc=11111111-1111-4111-8111-111111111111" }).helloCount();
const nwRd = runCase({ search: "?rd=11111111-1111-4111-8111-111111111111" }).helloCount();

console.log(JSON.stringify({
  c1: { before: c1Before, has2500: !!c1Timer, cleared: !!(c1Timer && c1Timer.cleared), shellRet: c1ShellRet, origCalls: c1.getOrigShell(), after: c1After, afterDup: c1AfterDup },
  c2: { before: c2Before, after: c2After },
  c3: { before: c3Before, has2500: !!c3Timer, after: c3After },
  nw: { nwReady, nwShell, nwLogin, nwId, nwPc, nwRd }
}));
"""
        r6_file = os.path.join(tmpd, "test_r6_hello.js")
        open(r6_file, "w", encoding="utf-8").write(r6_harness)
        r6p = subprocess.run([node, r6_file, IOS_PATH], capture_output=True, text=True, encoding="utf-8")
        r6_out = json.loads(r6p.stdout) if r6p.returncode == 0 else {"err": r6p.stderr or r6p.stdout}
        ck("Node R6 hello wait chạy không lỗi", not r6_out.get("err"), r6_out)
        if not r6_out.get("err"):
            ck(
                "02/01 · #168 R6: đợi _cbaShell → chưa gửi ngay, gọi _cbaShell giữ hàm cũ + huỷ timer 2500ms + gửi hello đúng 1 lần",
                r6_out["c1"]["before"] == 0 and r6_out["c1"]["has2500"] is True and r6_out["c1"]["cleared"] is True
                and r6_out["c1"]["shellRet"] == "orig-ok" and r6_out["c1"]["origCalls"] == 2
                and r6_out["c1"]["after"] == 1 and r6_out["c1"]["afterDup"] == 1,
                r6_out["c1"],
            )
            ck(
                "02/01 · #168 R6: đợi class cba-ready qua MutationObserver → thêm cba-ready gửi hello ngay",
                r6_out["c2"]["before"] == 0 and r6_out["c2"]["after"] == 1,
                r6_out["c2"],
            )
            ck(
                "02/01 · #168 R6: hết 2500 ms không thấy khung tab → tự gửi hello",
                r6_out["c3"]["before"] == 0 and r6_out["c3"]["has2500"] is True and r6_out["c3"]["after"] == 1,
                r6_out["c3"],
            )
            ck(
                "02/01 · #168 R6: không đợi khi đã cba-ready / WALL.shell / v-login / ?id= / ?pc= / ?rd=",
                r6_out["nw"] == {"nwReady": 1, "nwShell": 1, "nwLogin": 1, "nwId": 1, "nwPc": 1, "nwRd": 1},
                r6_out["nw"],
            )
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

print(f"\n{PASS} đạt · {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
