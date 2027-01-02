# -*- coding: utf-8 -*-
"""06/12i — bảng "Thông số" của KHÁCH chỉ còn số cơ bản; dòng kỹ thuật chỉ cho ADMIN.
   Chủ shop 06/12 19:03 (ảnh bảng Thông số web): "khách chỉ hiện 2 dòng đầu, dòng dưới phải ẩn hết, hiện tổng chỉ ở admin".
   Admin = máy chủ gửi trường "ctl" trong S_STATS (bluestream 28/11a: chỉ phiên đã qua is_admin() — có mã 2 bước).
   1. Máy chủ: "ctl" chỉ nằm trong khối if self._adm()
   2. Web play.html: khách → 2 dòng (cỡ hình · khung/s / kbps · trễ mạng) · admin → đủ (chạy thật hàm tick bằng node nếu có)
   3. App PC: khách → khung/s · Mbps · trễ mạng · admin → + đường / bộ nén / bỏ khung / dòng UDP
   4. App Android: khách → fps · kbps · ms · admin → + đường / mạng yếu / dòng UDP
"""
import os, re, shutil, subprocess, sys, tempfile, types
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

# ========================================================================= 1
print("1. Máy chủ: trường ctl chỉ gửi cho admin")
BSS = rd("windows", "bluestream.py")
i = BSS.index('if self._adm():                                        # 28/11a: thông số kỹ thuật CHỈ cho admin')
ck("st[\"ctl\"] nằm ngay trong khối if self._adm() · không chỗ nào khác gửi ctl",
   BSS[i:i + 400].count('st["ctl"] = ') == 1 and BSS.count('st["ctl"]') == 1)
ck("_adm() = me.admin (is_admin() của chính phiên, cần mã 2 bước)",
   'return bool((self.me or {}).get("admin"))' in BSS and 'me["admin"] = sb("POST", "/rest/v1/rpc/is_admin", {}, token=token) is True' in BSS)

# ========================================================================= 2
print("2. Web play.html")
WEB = rd("blueroblox-site", "play.html")
ck("VER web-3.36+", re.search(r'const VER = "web-3\.(3[6-9]|[4-9]\d|\d{3,})"', WEB), re.search(r'const VER = "[^"]+"', WEB))
ck("statsAdm() = số liệu máy chủ có ctl",
   'function statsAdm() { const ss = P.sst; return !!(ss && ss.ctl != null); }' in WEB)
i = WEB.index("function tick() {"); TK = WEB[i:WEB.index("\n}\n", i) + 3]
ck("tick: top2 = 2 dòng đầu · khách → chỉ top2 rồi thoát · admin → top2 + phần còn lại",
   "const top2 = `${P.vw}×${P.vh} · ${P.fps} khung/s" in TK and 'if (!statsAdm()) { $("stats").textContent = top2; return; }' in TK
   and '$("stats").textContent = top2 + `' in TK and TK.index("if (!statsAdm())") < TK.index("rtcLine()"))
node = shutil.which("node")
if node:
    js = ("const P = {vw:720, vh:1280, fps:30, kbps:2500, rtt:40, frames:10, bytes:0, f0:0, b0:0, f0t:0, srv:{enc:'scrcpy'}, sst:null, path:'thẳng', cands:[]};\n"
          "const RT = {on:true, rtt:12, pair:'prflx→relay', n:5, pc:null}; const SW = {}; const IS_WEBKIT = false; const DRN = {};\n"
          "const EL = {stats:{hidden:false, textContent:''}}; const $ = id => EL[id]; function dmName(){return 'avcC';} function rtcLine(){return '\\nUDP: đang nhận hình';} function vdLive(){return false;}\n"
          "function statsAdm() { const ss = P.sst; return !!(ss && ss.ctl != null); }\n"
          + TK +
          "\nconst out = {};\nP.sst = {fps:30, kbps:2400, drop:0};\ntick(); out.khach = EL.stats.textContent;\n"
          "P.sst = {fps:30, kbps:2400, drop:0, ctl:'thẳng', efps:30, rs:0};\ntick(); out.admin = EL.stats.textContent;\n"
          "vdLive = () => true; tick(); out.admin_vd = EL.stats.textContent; vdLive = () => false;\n"
          "P.sst = null;\ntick(); out.chua = EL.stats.textContent;\nconsole.log(JSON.stringify(out));\n")
    fd, fp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(fp, "w", encoding="utf-8").write(js)
    try:
        r = subprocess.run([node, fp], capture_output=True, text=True, encoding="utf-8", timeout=30)
    finally:
        os.remove(fp)
    import json
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {}
    kh, ad, ad_vd, ch = o.get("khach", ""), o.get("admin", ""), o.get("admin_vd", ""), o.get("chua", "")
    ck("chạy thật: KHÁCH thấy đúng 2 dòng '720×1280 · 30 khung/s' / '… kbps · trễ mạng 12 ms (UDP)'",
       kh.split("\n") == ["720×1280 · 30 khung/s", "2500 kbps · trễ mạng 12 ms (UDP)"], (o, r.stderr[-400:]))
    ck("chạy thật: khách KHÔNG thấy đường / máy chủ gửi / bộ nén / vẽ / UDP", not any(w in kh for w in ("đường:", "máy chủ gửi", "bộ nén", "vẽ:", "UDP:", "scrcpy")), kh)
    ck("chạy thật: ADMIN thấy đủ (đường · máy chủ gửi · bộ nén Android ra · vẽ · UDP)",
       all(w in ad for w in ("đường:", "máy chủ gửi", "bộ nén Android ra", "vẽ:", "UDP: đang nhận hình")) and ad.startswith(kh.split("\n")[0]), ad)
    ck("chạy thật: ADMIN khi vdLive() trả true thấy 'vẽ: hình thẳng'", "vẽ: hình thẳng" in ad_vd, ad_vd)
    ck("chạy thật: chưa có số liệu máy chủ → như khách (2 dòng)", len(ch.split("\n")) == 2, ch)
else:
    print("  (không có node — bỏ phần chạy thật web)")

# ========================================================================= 3
print("3. App PC")
BP = rd("pc-client", "bluepc.py")
i = BP.index("    def _stats_adm(self):"); SA = BP[i:BP.index("\n\n", i)]
ns = {}
exec("class W:\n" + SA, ns)
w = ns["W"]()
w.stats = {"fps": 30}; a1 = w._stats_adm()
w.stats = {"fps": 30, "ctl": "thẳng"}; a2 = w._stats_adm()
w.stats = None; a3 = w._stats_adm()
ck("_stats_adm: chỉ True khi số liệu máy chủ có ctl (không có / None → khách)", a1 is False and a2 is True and a3 is False)
i = BP.index("        if self.show_info and st == \"connected\":"); IB = BP[i:i + 1700]
ck("ô thông tin: khách = khung/s · Mbps · trễ mạng · đường / bộ nén / mạng yếu / bỏ khung / dòng UDP chỉ khi adm",
   "adm = self._stats_adm()" in IB
   and 'txt = T(f"{self.fps_show:.0f} khung/s · {d.get(\'kbps\', 0) / 1000:.1f} Mbps · trễ mạng {self._ping_ui()} ms")' in IB
   and "            if adm:\n                txt += T(f\" · {T(self.path)}\")" in IB
   and 'rtc_ln = self._rtc_info_line() if adm else ""' in IB
   and IB.index("if adm:") < IB.index("if self.weak:") and IB.index("if adm:") < IB.index('if d.get("drop"):'))

# ========================================================================= 4
print("4. App Android")
CA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
ck("statsAdm cập nhật từ số liệu máy chủ (server.has(\"ctl\"))", "private boolean statsAdm = false;" in CA and 'if (server != null) statsAdm = server.has("ctl");' in CA)
i = CA.index("@Override public void onStats(int fps, int kbps, int ping, boolean direct, JSONObject server) {"); OS = CA[i:i + 2200]
ck("onStats: khách = fps · kbps · ms · đường / mạng yếu / dòng UDP chỉ khi statsAdm",
   'String line = fps + " fps · " + kbps + " kbps · " + (ping >= 0 ? ping + " ms" : "– ms");' in OS
   and "if (statsAdm) {" in OS and OS.index("if (statsAdm) {") < OS.index("rtc.statusLine()") and OS.index("if (statsAdm) {") < OS.index("mạng yếu"))
i = CA.index("@Override public void onWelcome(JSONObject w, boolean direct) {"); OW = CA[i:i + 1200]
ck("onWelcome: khách thấy '…' thay vì đường đi + dòng UDP", 'stats.setText(statsAdm ? line : "…");' in OW)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
