# -*- coding: utf-8 -*-
"""06/12f — web-3.34: đường UDP (WebRTC) BẬT cho mọi khách web (sau khi máy chủ 06/12e có đường UDP qua VPS)
    1. play.html: RTC_DEF = true · rtcWant() tôn trọng ?rtc=0 / cb_rtc=0 / công tắc admin (RT.siteOff) · ?rtc=1 / cb_rtc=1 vẫn ép bật
       rtcSiteChk(): hỏi settings.data.rtc 1 lần / trang, false / "0" / "off" / "tat" → RT.siteOff + rtcDown khi đang nối
       (chạy thật logic qua node với Supabase giả) · rtcLine() ghi "qua VPS trong nước" khi cặp ứng viên là …→relay
    2. index.html (admin): nút "📶 UDP web" (cpa-rtc) đọc / ghi settings.data.rtc, nodeRelay() hiện "📶 UDP" khi metrics.relay.udp
    3. Cú pháp mọi <script> trong play.html + index.html (node --check)
"""
import json, os, re, shutil, subprocess, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


WEB = rd("blueroblox-site", "play.html")
ADM = rd("blueroblox-site", "index.html")
NODE = shutil.which("node")


def fn_src(src, name):
    """lấy nguyên văn function name(...) { ... } (đếm ngoặc, bỏ qua chuỗi / regex đơn giản đủ cho đoạn này)"""
    i = src.find("function " + name + "(")
    if i < 0: return ""
    j = src.find("{", i); d = 0; k = j; q = None
    while k < len(src):
        c = src[k]
        if q:
            if c == "\\": k += 2; continue
            if c == q: q = None
        elif c in "\"'`": q = c
        elif c == "{": d += 1
        elif c == "}":
            d -= 1
            if d == 0: return src[i:k + 1]
        k += 1
    return ""


# ========================================================================= 1. play.html
print("1. Web play.html (web-3.34 · UDP bật cho mọi khách)")
ck("VER web-3.34+", re.search(r'const VER = "web-3\.(3[4-9]|[4-9]\d|\d{3,})"', WEB), re.search(r'const VER = "[^"]+"', WEB))
ck("RTC_DEF = true", re.search(r"^const RTC_DEF = true;", WEB, re.M))
m = re.search(r"^const rtcWant = \(\) => (.+);\s*$", WEB, re.M)
ck("rtcWant: ?rtc=1 / cb_rtc=1 ép bật · mặc định cần RTC_DEF && !RT.siteOff && không ?rtc=0 / cb_rtc=0",
   m and 'Q.get("rtc") === "1" || lsGet("cb_rtc") === "1" || (RTC_DEF && !RT.siteOff && Q.get("rtc") !== "0" && lsGet("cb_rtc") !== "0")' in m.group(1), m and m.group(1))
ck("RT có siteOff / siteChk", re.search(r"const RT = \{[^}]*siteOff: false, siteChk: false", WEB))
ck("WELCOME: rtcSiteChk() trước rtcStart()", "RT.want = !!j.rtc; if (RT.want) rtcSiteChk(); if (RT.want && rtcCan()) rtcStart();" in WEB)
SC = fn_src(WEB, "rtcSiteChk")
ck("rtcSiteChk: hỏi 1 lần / trang · bỏ qua khi TEST / chưa có sb · đọc settings id=1",
   SC and "if (RT.siteChk || !sb || TEST) return; RT.siteChk = true;" in SC and 'sb.from("settings").select("data").eq("id", 1).maybeSingle()' in SC, SC[:300])
ck("rtcLine: cặp …→relay ghi 'qua VPS trong nước'", '(/relay$/.test(RT.pair) ? " = qua VPS trong nước" : "")' in fn_src(WEB, "rtcLine"))
ck("rtcCan vẫn chặn ô lưới / xem trước / máy PC / đang vuốt", "function rtcCan() { return HAS_RTC && (HAS_VF || rtcDirect()) && !PREVIEW && !TILE && P.kind !== \"pc\" && (!P.sw || rtcDirect()) && rtcWant() && Date.now() >= RT.nextT; }" in WEB)

if NODE:
    W = m.group(0) if m else ""
    js = r"""
const out = [];
function mk(q, ls) {
  const Q = new URLSearchParams(q); const lsGet = k => ls[k] ?? null;
  const RT = { siteOff: false, siteChk: false, pc: null }; const RTC_DEF = true;
  %WANT%
  return { RT, rtcWant };
}
for (const [q, ls, off, want] of [["", {}, false, true], ["rtc=0", {}, false, false], ["", { cb_rtc: "0" }, false, false],
     ["", {}, true, false], ["rtc=1", {}, true, true], ["", { cb_rtc: "1" }, true, true], ["rtc=1", { cb_rtc: "0" }, false, true]]) {
  const o = mk(q, ls); o.RT.siteOff = off; out.push(["want", q, JSON.stringify(ls), off, o.rtcWant() === want]);
}
// rtcSiteChk với Supabase giả
async function site(val, opts) {
  const Q = new URLSearchParams(opts.q || ""); const lsGet = k => (opts.ls || {})[k] ?? null;
  const TEST = !!opts.test; let calls = 0, downs = [];
  const RT = { siteOff: false, siteChk: false, pc: opts.pc ? {} : null };
  const sb = opts.nosb ? null : { from(t) { calls++; const self = { select() { return self; }, eq() { return self; },
      maybeSingle() { return opts.err ? Promise.reject(new Error("x")) : Promise.resolve({ data: val === undefined ? null : { data: val } }); } }; return self; } };
  const timed = (p, ms) => p.then(v => ({ v }), err => ({ err }));
  const rtcDown = why => downs.push(why);
  %SITE%
  rtcSiteChk(); rtcSiteChk();
  await new Promise(r => setTimeout(r, 20));
  return { off: RT.siteOff, calls, downs };
}
(async () => {
  const cases = [
    ["chưa đặt → bật", undefined, {}, false, 1, 0],
    ["data không có rtc → bật", {}, {}, false, 1, 0],
    ["rtc:true → bật", { rtc: true }, {}, false, 1, 0],
    ["rtc:false → tắt (chưa nối: không rtcDown)", { rtc: false }, {}, true, 1, 0],
    ["rtc:false + đang nối → rtcDown", { rtc: false }, { pc: 1 }, true, 1, 1],
    ["rtc:'off' → tắt", { rtc: "off" }, { pc: 1 }, true, 1, 1],
    ["rtc:'0' → tắt", { rtc: "0" }, {}, true, 1, 0],
    ["rtc:'tat' → tắt", { rtc: " TAT " }, {}, true, 1, 0],
    ["rtc:false + ?rtc=1 đang nối → tắt cờ nhưng KHÔNG cắt", { rtc: false }, { pc: 1, q: "rtc=1" }, true, 1, 0],
    ["rtc:false + cb_rtc=1 đang nối → KHÔNG cắt", { rtc: false }, { pc: 1, ls: { cb_rtc: "1" } }, true, 1, 0],
    ["lỗi mạng → giữ bật", { rtc: false }, { err: 1 }, false, 1, 0],
    ["TEST → không hỏi", { rtc: false }, { test: 1 }, false, 0, 0],
    ["chưa có sb → không hỏi", { rtc: false }, { nosb: 1 }, false, 0, 0],
  ];
  for (const [name, val, opts, off, calls, downs] of cases) {
    const r = await site(val, opts);
    out.push(["site", name, r.off === off && r.calls === calls && r.downs.length === downs, JSON.stringify(r)]);
  }
  console.log(JSON.stringify(out));
})();
"""
    js = js.replace("%WANT%", W).replace("%SITE%", SC)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t.js"); open(p, "w", encoding="utf-8").write(js)
        r = subprocess.run([NODE, p], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        res = []; ck("chạy logic rtcWant / rtcSiteChk qua node", False, r.stdout + r.stderr)
    for x in res:
        if x[0] == "want": ck("rtcWant ?%s ls=%s siteOff=%s" % (x[1] or "-", x[2], x[3]), x[4])
        else: ck("rtcSiteChk: " + x[1], x[2], x[3])
else:
    print("  (không có node — bỏ qua phần chạy thật logic)")

# 06/12g (web-3.35): quy tắc "đứng hình UDP" dùng số la của máy chủ
TK = fn_src(WEB, "rtcTick")
mS = re.search(r"\n(  const srvLast = [^\n]+;\n  const sending = [^\n]+;)\n", TK)
ck("web-3.35 rtcTick: srvLast = P.sstT - la·1000 · sending theo la (máy chủ cũ: fps ≥ 3) · vẫn kiểm disconnected / failed",
   mS and "fresh && ss.la != null ? P.sstT - ss.la * 1000 : 0" in mS.group(1) and "srvLast - RT.lastF > 1000 && now - srvLast > 1000 : ss.fps >= 3" in mS.group(1)
   and 'if (sending || cs === "disconnected" || cs === "failed") return rtcDown("đứng hình UDP "' in TK and re.search(r'const VER = "web-3\.(3[5-9]|[4-9]\d|\d{3,})"', WEB), TK[:600])
if NODE and mS:
    js2 = """
function f(now, lastF, sstT, ss) { const P = {sstT}, RT = {lastF}; const fresh = ss && now - (P.sstT || 0) < 4500;
%BODY%
  return !!sending; }
const cases = [
  ["màn đứng yên: khung cuối máy chủ gửi = khung cuối ta nhận (số liệu cũ fps 8) → không", f(103000, 100000, 102600, {fps: 8, la: 2.55}), false],
  ["máy chủ gửi khung sau đó 1,5 giây, không tới → đứng hình", f(103000, 100000, 102600, {fps: 8, la: 1.1}), true],
  ["máy chủ vừa gửi < 1 giây → chưa tính", f(103000, 100000, 102900, {fps: 8, la: 0.2}), false],
  ["số liệu cũ > 4,5 giây → không", f(108000, 100000, 103000, {fps: 8, la: 0.1}), false],
  ["máy chủ cũ không có la: fps 3 → có · fps 2,9 → không", f(103000, 100000, 102600, {fps: 3}) && !f(103000, 100000, 102600, {fps: 2.9}), true],
  ["la = 0 vẫn tính (máy chủ đang gửi liên tục)", f(103000, 100000, 101800, {fps: 30, la: 0}), true],
];
console.log(JSON.stringify(cases));
""".replace("%BODY%", mS.group(1))
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t2.js"); open(p, "w", encoding="utf-8").write(js2)
        r = subprocess.run([NODE, p], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        res2 = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        res2 = []; ck("chạy quy tắc đứng hình UDP qua node", False, r.stdout + r.stderr)
    for nm, got, want in res2: ck("rtcTick: " + nm, got == want, got)

# ========================================================================= 2. index.html (admin)
print("2. Trang admin (index.html)")
ck("nút cpa-rtc '📶 UDP web' nằm trước cpa-cpufair", re.search(r'id="cpa-rtc"[^>]*>📶 UDP web</button><button class="btn ghost sm" type="button" id="cpa-cpufair"', ADM))
RS = fn_src(ADM, "rtcSiteOn")
ck("rtcSiteOn: đọc SITE.rtc, chưa đặt = BẬT, false / 0 / off / no / tat = TẮT",
   "SITE.rtc" in RS and '["0", "false", "off", "no", "tat"]' in RS and "v === false" in RS, RS)
ck("rtcBtn hiện BẬT / TẮT · gọi trong renderNodes + lúc tải", "function rtcBtn()" in ADM and "nodeBulkBar(); cfBtn(); rtcBtn();" in ADM and "\nrtcBtn();\n" in ADM)
ck("bấm: hỏi xác nhận khi TẮT · saveSettings({ rtc: !on }) → rtcBtn",
   re.search(r'\$\("cpa-rtc"\)\.onclick = \(\) => \{[^}]*if \(on && !confirm\("Tắt đường UDP cho MỌI khách web\?\\n', ADM)
   and "saveSettings({ rtc: !on }, $(\"cpa-rtc\")" in ADM and ".then(rtcBtn);" in ADM)
NR = fn_src(ADM, "nodeRelay")
ck("nodeRelay: metrics.relay.udp hoặc msg '· UDP qua VPS' → '· 📶 UDP' + giải thích",
   'const udp = r.udp === 1 || r.udp === true || /· UDP qua VPS/.test(String(r.msg || ""));' in NR and 'udp ? " · 📶 UDP" : ""' in NR
   and '(udp ? " 📶 UDP (máy chủ 06/12e)' in NR and "r.udp ?" not in NR)

# ========================================================================= 2b. cloudphoned chuyển khoá udp của vnrelay lên web
print("2b. cloudphoned relay_info")
import tempfile as _tf
src = rd("cloudphoned.py")
m2 = re.search(r"^def relay_info\(path=None\):.*?^    return out\n", src, re.S | re.M)
ns = {"json": json, "RELAY_STATE_F": ""}
try:
    exec(m2.group(0), ns)
    with _tf.TemporaryDirectory() as td:
        def ri(d):
            p = os.path.join(td, "r.json"); json.dump(d, open(p, "w", encoding="utf-8")); return ns["relay_info"](p)
        ck("relay.json udp:1 → metrics.relay.udp = 1", ri({"st": "on", "n": 7, "udp": 1}).get("udp") == 1)
        ck("relay.json udp:true → 1 · không có / 0 / 'x' → không gửi",
           ri({"st": "on", "udp": True}).get("udp") == 1 and "udp" not in ri({"st": "on"}) and "udp" not in ri({"st": "on", "udp": 0})
           and "udp" not in ri({"st": "on", "udp": "x"}))
except Exception as e:
    ck("chạy relay_info", False, repr(e))

# ========================================================================= 3. cú pháp
print("3. Cú pháp <script>")
if NODE:
    bad = []; n = 0
    for fn, src in (("play.html", WEB), ("index.html", ADM)):
        for i, s in enumerate(re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*type=\"(?:application/ld\+json|importmap)\")[^>]*>(.*?)</script>", src, re.S)):
            if not s.strip(): continue
            n += 1
            with tempfile.TemporaryDirectory() as td:
                p = os.path.join(td, "s.mjs" if "import " in s[:2000] and "from " in s[:2000] else "s.js"); open(p, "w", encoding="utf-8").write(s)
                r = subprocess.run([NODE, "--check", p], capture_output=True, text=True, encoding="utf-8", timeout=60)
                if r.returncode: bad.append("%s#%d: %s" % (fn, i, r.stderr[-400:]))
    ck("node --check %d đoạn script không lỗi" % n, n >= 3 and not bad, bad)
else:
    print("  (không có node — bỏ qua)")

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
