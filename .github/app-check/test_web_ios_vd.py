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
    "Khai báo VD và đủ các hàm vdWant / vdPlace / cvSync / vdShow / vdHide / vdBlack / vdFrame",
    "const VD = { on: false, siteOff: false, ct: 0, bcN: 0, bcOk: 0, bcT: 0, pf: 0 };" in play
    and all(f"function {fn}(" in play for fn in ("vdWant", "vdPlace", "cvSync", "vdShow", "vdHide", "vdBlack", "vdFrame")),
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
        vd_code = "\n".join([
            "const VD = { on: false, siteOff: false, ct: 0, bcN: 0, bcOk: 0, bcT: 0, pf: 0 };",
            extract_fn(play, "function vdWant("),
            extract_fn(play, "function vdSetStyle("),
            extract_fn(play, "function vdPlace("),
            extract_fn(play, "function cvSync("),
            extract_fn(play, "function vdShow("),
            extract_fn(play, "function vdHide("),
            extract_fn(play, "function vdBlack("),
            extract_fn(play, "function vdFrame("),
            extract_fn(play, "function rtcClose("),
            extract_fn(play, "function rtcFrame("),
            extract_fn(play, "function rtcTrack("),
        ])
        vd_harness = r"""
let nowMs = 1700000000000;
const _origNow = Date.now;
Date.now = () => nowMs;
globalThis.performance = { now: () => nowMs };

let IS_WEBKIT = true;
const qMap = new Map();
const Q = { get: k => (qMap.has(k) ? qMap.get(k) : null) };
const store = {};
const lsGet = k => (k in store ? store[k] : null);
const lsSet = (k, v) => { store[k] = String(v); };

let drawCalls = [], vfCalls = 0, layoutCalls = 0, shownCalls = 0, worCalls = [], onFrameCalls = 0, styleWrites = 0;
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
        requestVideoFrameCallback(cb) { rvfcCb = cb; },
        _tick(now, meta) { const cb = rvfcCb; rvfcCb = null; if (cb) cb(now, meta); }
      };
      return el;
    }
    return {};
  }
};
class MediaStream { constructor(tracks) { this.tracks = tracks; } }
class VideoFrame { constructor() { vfCalls++; } close() {} }
const T_RTC = 0x1E;
const RT = { pc: null, dc: null, dcf: null, rx: null, vid: null, rd: null, on: false, seq: 1, t0: 0, n: 0, fails: 0, onT: 0, lastF: 0, fAt: 0, fTs: NaN };
const P = { id: "11111111-1111-4111-8111-111111111111", vw: 540, vh: 960, frames: 0, lastVid: 0, lastFrameOut: 0, bootWait0: 1, cx: { vidAt: 0 }, lastErr: "" };
function rtcLate() {}
function sendJSON() {}
function resetDecoder() {}
function swFlush() {}
function errText(e) { return String(e); }
function worSave(id, w, h) { worCalls.push([id, w, h]); }
function layout() { layoutCalls++; }
function shown() { shownCalls++; }
function onFrame() { onFrameCalls++; }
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
                "Chế độ thẳng: không tạo VideoFrame, không vẽ canvas, khung đầu sau RT.on bật vdShow + đổi cỡ + vdPlace",
                f1["rtOn"] is True and f1["vdOn"] is False and f1["vfCalls"] == 0 and f1["drawLen"] == 0
                and f2["vdOn"] is True and f2["bodyVd"] is True and f2["vZ"] == "1" and f2["cvZ"] == "0"
                and f2["vfCalls"] == 0 and f2["onFrameCalls"] == 0 and f2["drawLen"] == 0
                and f2["vw"] == 720 and f2["vh"] == 1280 and f2["cvW"] == 720 and f2["cvH"] == 1280
                and f2["worLen"] == 1 and f2["layoutCalls"] == 1 and f2["shownCalls"] == 1
                and f2["vLeft"] == "12px" and f2["vTop"] == "24px" and f2["vW"] == "360px" and f2["vH"] == "640px"
                and f2["vFit"] == "fill" and f2["vTf"] == "translateY(40px)",
                f2,
            )
            ck(
                "vdFrame() đếm khung theo presentedFrames (tối đa 4) & vdPlace() không ghi lặp (0 ghi thừa)",
                res["frame_caps"]["fAfter3"] == 4 and res["frame_caps"]["fAfterCap"] == 8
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
  WALL: { rows: [], vps: [], vm: [] },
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
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

print(f"\n{PASS} đạt · {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
