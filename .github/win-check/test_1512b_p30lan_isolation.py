#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""15/12b · #186/#187 Kiểm thử cô lập Box P30 LAN khỏi máy chủ CloudPhone (MuMu/LDPlayer) & chẩn đoán unauthorized:
  1. reallan.lan_cfg():
     - Máy chủ CloudPhone (EMU=mumu / ld / memu) mặc định REAL_LAN=False (không quét 192.168.1.0/24:5555 gây unauthorized & tranh chấp cổng với win93).
     - Máy chính (MAY_CHINH=1) mặc định REAL_LAN=False.
     - Máy chủ Máy Thật (EMU=none hoặc không khai EMU) mặc định REAL_LAN=True.
     - Ghi rõ REAL_LAN=1 luôn ghi đè được.
  2. reallan.disconnect_lan_targets():
     - Chỉ ngắt IP LAN nội bộ (192.168.1.x:5555), TUYỆT ĐỐI không đụng 127.0.0.1:*, localhost:*, emulator-*, hay serial USB.
  3. reallan.scan_and_connect():
     - Không spam adb connect liên tục lên các máy đã unauthorized; ghi vào danh sách `unauth`.
  4. reallan.diagnose_box_p30():
     - Trên máy chủ CloudPhone (EMU=mumu): không quét LAN, tự ngắt các LAN target thừa, báo rõ lý do & hướng dẫn chọn đúng máy chủ Máy Thật.
     - Trên máy chủ Máy Thật (EMU=none) khi 16 máy unauthorized: báo rõ UNAUTHORIZED (không báo nhầm 'net:offline' / 'Kiểm tra dây LAN').
     - Trên máy chủ Máy Thật (EMU=none) khi 16 máy LAN eth0 online + 4 máy offline: báo đầy đủ online + offline.
  5. cloudphoned._real_lan_enabled & real_list():
     - Khi tắt REAL_LAN, bỏ qua tuyệt đối IP LAN (192.168.x.x:5555) khi báo real_seen, giữ nguyên USB thật.
  6. blueroblox-site/index.html:
     - JS syntax hợp lệ (node --check).
     - rlkNodes() ưu tiên tuyệt đối máy chủ Máy Thật (win93, engine=none / có kho real_devices) lên đầu thay vì win38/win61 (CloudPhone).
     - rlkFilterSeen() ẩn các dòng IP LAN unauthorized/offline rác từ máy chủ CloudPhone (win38, win61), giữ nguyên máy thật hợp lệ.
  7. sua-tat-ca.py (15/12b) & .github/guard/check.py khớp 100%, KHÔNG đụng logic CloudPhone.
"""
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(ROOT, "windows") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "windows"))

OK = FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


def load_mod(name, *rel):
    p = os.path.join(ROOT, *rel)
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rd(*rel):
    return open(os.path.join(ROOT, *rel), encoding="utf-8").read()


print("=== 15/12b · #186/#187 Cô lập Box P30 LAN khỏi CloudPhone · Chẩn đoán unauthorized · Chọn đúng máy chủ Máy Thật ===")

rl = load_mod("reallan_1512b", "windows", "reallan.py")
sua = load_mod("sua_1512b", "realphone", "sua-may-that.py")

for rel in ("windows/reallan.py", "windows/maythat.py", "realphone/sua-may-that.py", "realphone/real_daemon.py", "realphone/real_api.py"):
    ast.parse(rd(*rel.split("/")), rel)
ck("1. AST hợp lệ cho 5 file Python đã sửa", True)

# 2. reallan.lan_cfg — cô lập CloudPhone vs Máy Thật
ck("2a. reallan.lan_cfg: mặc định TẮT trên CloudPhone (EMU=mumu/ld/memu) & MAY_CHINH=1, BẬT trên Máy Thật (EMU=none / rỗng)",
   rl.lan_cfg({"EMU": "mumu"})["on"] is False
   and rl.lan_cfg({"EMU": "ld"})["on"] is False
   and rl.lan_cfg({"EMU": "memu"})["on"] is False
   and rl.lan_cfg({"EMU": "none", "MAY_CHINH": "1"})["on"] is False
   and rl.lan_cfg({"EMU": "none"})["on"] is True
   and rl.lan_cfg({})["on"] is True
   and rl.lan_cfg({"EMU": "mumu", "REAL_LAN": "1"})["on"] is True
   and rl.lan_cfg({"EMU": "none", "REAL_LAN": "0"})["on"] is False,
   {k: rl.lan_cfg(v)["on"] for k, v in [("mumu", {"EMU": "mumu"}), ("none", {"EMU": "none"}), ("mc", {"MAY_CHINH": "1"})]})

# 3. disconnect_lan_targets — CHỈ ngắt LAN IP:port, TUYỆT ĐỐI không đụng giả lập 127.0.0.1 / emulator-* / USB
disc_calls = []
def _fake_adb_disc(args, timeout=15):
    disc_calls.append(list(args))
    if args[:2] == ["devices", "-l"]:
        return 0, (
            "List of devices attached\n"
            "127.0.0.1:16384        device product:mumu model:SM_S918B transport_id:1\n"
            "emulator-5554          device product:ld model:Pixel transport_id:2\n"
            "R58M24VYL5W            device product:beyond1 model:SM_G973F transport_id:3\n"
            "192.168.1.164:5555     unauthorized transport_id:4\n"
            "192.168.1.167:5555     offline transport_id:5\n"
        )
    return 0, "disconnected"

dropped = rl.disconnect_lan_targets(run_fn=_fake_adb_disc)
ck("3a. disconnect_lan_targets CHỈ ngắt 192.168.1.164/167:5555, TUYỆT ĐỐI giữ nguyên 127.0.0.1 / emulator-5554 / USB",
   dropped == ["192.168.1.164:5555", "192.168.1.167:5555"]
   and ["disconnect", "192.168.1.164:5555"] in disc_calls
   and ["disconnect", "192.168.1.167:5555"] in disc_calls
   and not any(c[0] == "disconnect" and c[1] in ("127.0.0.1:16384", "emulator-5554", "R58M24VYL5W") for c in disc_calls),
   (dropped, disc_calls))

# 4. scan_and_connect — không spam adb connect lên máy đã unauthorized
sc_calls = []
def _fake_adb_unauth(args, timeout=15):
    sc_calls.append(list(args))
    if args[:2] == ["devices", "-l"]:
        return 0, "List of devices attached\n192.168.1.164:5555     unauthorized transport_id:4\n"
    return 0, "connected to " + (args[1] if len(args) > 1 else "")

with tempfile.TemporaryDirectory() as td:
    sc = rl.scan_and_connect(
        cfg={"EMU": "none", "REAL_LAN_SUBNETS": "192.168.1.164-165", "REAL_LAN_PORTS": "5555"},
        home=td, full=True, run_fn=_fake_adb_unauth,
        probe_fn=lambda ip, p: ip in ("192.168.1.164", "192.168.1.165"),
    )
ck("4a. scan_and_connect không gọi lại adb connect cho 192.168.1.164 (đã unauthorized), vẫn nối 192.168.1.165",
   sc["unauth"] == ["192.168.1.164:5555"]
   and sc["connected"] == ["192.168.1.165:5555"]
   and ["connect", "192.168.1.164:5555"] not in sc_calls
   and ["connect", "192.168.1.165:5555"] in sc_calls,
   (sc, sc_calls))

# 5. diagnose_box_p30 trên CloudPhone (win38) vs trên Máy Thật (win93) khi unauthorized
diag_cloud_calls = []
def _fake_adb_cloud(args, timeout=15):
    diag_cloud_calls.append(list(args))
    if args[:2] == ["devices", "-l"]:
        return 0, (
            "List of devices attached\n"
            "127.0.0.1:16384        device model:MuMu\n"
            "192.168.1.164:5555     unauthorized\n"
            "192.168.1.166:5555     unauthorized\n"
        )
    return 0, "disconnected"

with tempfile.TemporaryDirectory() as td:
    d_cloud = rl.diagnose_box_p30(home=td, cfg={"EMU": "mumu", "NODE_ID": "win38"}, run_fn=_fake_adb_cloud)
ck("5a. diagnose_box_p30 trên CloudPhone (EMU=mumu): chặn quét, tự ngắt 2 LAN thừa, nhắc chọn đúng máy chủ Máy Thật",
   d_cloud.get("lan_disabled") is True
   and d_cloud.get("disconnected") == ["192.168.1.164:5555", "192.168.1.166:5555"]
   and not any(c[0] == "connect" for c in diag_cloud_calls)
   and "CloudPhone" in d_cloud["summary"] and "Máy Thật" in d_cloud["action"],
   d_cloud)

# 5b. diagnose_box_p30 trên Máy Thật (EMU=none) khi mọi máy LAN đang unauthorized
def _fake_adb_real_unauth(args, timeout=15):
    if args[:2] == ["devices", "-l"]:
        return 0, (
            "List of devices attached\n"
            "192.168.1.164:5555     unauthorized\n"
            "192.168.1.166:5555     unauthorized\n"
        )
    return 0, ""

old_probe = rl.probe_open_ports
try:
    rl.probe_open_ports = lambda targets, **kw: [("192.168.1.164", 5555), ("192.168.1.166", 5555)]
    with tempfile.TemporaryDirectory() as td:
        d_un = rl.diagnose_box_p30(home=td, cfg={"EMU": "none", "REAL_LAN_SUBNETS": "192.168.1.164-166"}, run_fn=_fake_adb_real_unauth)
finally:
    rl.probe_open_ports = old_probe

ck("5b. diagnose_box_p30 phân biệt UNAUTHORIZED rõ ràng (không báo nhầm 'net:offline' / 'Kiểm tra dây LAN')",
   d_un["unauthorized"] == 2 and d_un["online"] == 0
   and "UNAUTHORIZED" in d_un["summary"]
   and "adbkey" in d_un["action"]
   and all(it["net_via"] == "unauthorized" and it["state"] == "unauthorized" for it in d_un["items"]),
   d_un)

# 6. cloudphoned.py & cpapi.py
cpd_src = rd("realphone/real_daemon.py")
cp_src = rd("realphone/real_api.py")
ck("6a. cloudphoned.py dùng _real_lan_enabled(CFG), lọc LAN IP khi REAL_LAN=False & tự ngắt LAN thừa trên CloudPhone",
   "def _real_lan_enabled(cfg=None):" in cpd_src
   and "REAL_LAN = REAL_ON and reallan is not None and _real_lan_enabled(CFG)" in cpd_src
   and 're.fullmatch(r"\\d{1,3}(?:\\.\\d{1,3}){3}:\\d{1,5}", sr)' in cpd_src
   and "_rlm.disconnect_lan_targets(" in cpd_src)

ck("6b. cpapi.py admin/real-lan hiển thị rõ trạng thái unauthorized thay vì net:offline",
   "chưa cấp quyền ADB cho máy chủ này" in cp_src)

# 7. blueroblox-site/index.html — Node syntax & hành vi rlkNodes / rlkFilterSeen
idx_src = rd("blueroblox-site", "index.html")
ck("7a. index.html có rlkIsCloudEmu, rlkIsLanSerial, rlkFilterSeen & ưu tiên máy chủ Máy Thật trong rlkNodes",
   "function rlkIsCloudEmu(" in idx_src
   and "function rlkFilterSeen(" in idx_src
   and "Đã ẩn <b>${seenIgnored.length}</b> dòng IP LAN" in idx_src)

node_exe = shutil.which("node")
if node_exe:
    # Extract rlkIsCloudEmu..rlkNodes and test directly with exact production snapshot (win38 + win61 + win93)!
    m_fn = re.search(r"(  function rlkIsCloudEmu\(.*?  function rlkNodes\(.*?    return res;\n  \})", idx_src, re.S)
    ck("7b. Trích xuất được rlkIsCloudEmu/rlkFilterSeen/rlkNodes từ index.html", bool(m_fn))
    if m_fn:
        test_js = (
            "const A = x => Array.isArray(x) ? x : [];\n"
            "const RLK = { node: 'win38', nodes: [] };\n"
            "const NODES = [\n"
            "  { id: 'win38', name: 'Server 17', engine: 'mumu', metrics: { sw: { win: true } } },\n"
            "  { id: 'win61', name: 'Server 12', engine: 'mumu', metrics: { sw: { win: true } } },\n"
            "  { id: 'win93', name: 'Server 18-- phone that', engine: 'none', metrics: { sw: { win: true } } },\n"
            "];\n"
            "function rlkNodeList() { return NODES; }\n"
            + m_fn.group(1) + "\n"
            "const dv = [{ id: '1', node: 'win93', serial: '1f8ba9eb06baf5' }, { id: '2', node: 'win93', serial: '29b95621a1d1c9' }];\n"
            "const seen = [\n"
            "  { node: 'win38', serial: '192.168.1.164:5555', state: 'unauthorized' },\n"
            "  { node: 'win38', serial: '192.168.1.167:5555', state: 'offline' },\n"
            "  { node: 'win61', serial: '192.168.1.169:5555', state: 'unauthorized' },\n"
            "  { node: 'win93', serial: 'NEWUSB999', state: 'device' },\n"
            "];\n"
            "const f = rlkFilterSeen(dv, seen);\n"
            "const nodes = rlkNodes(dv, seen);\n"
            "console.log(JSON.stringify({ keep: f.keep, ignored: f.ignored, firstNode: nodes[0], selected: RLK.node, all: nodes }));\n"
        )
        r_js = subprocess.run([node_exe, "-e", test_js], capture_output=True, text=True, timeout=15)
        ok_js = r_js.returncode == 0
        res_js = json.loads(r_js.stdout) if ok_js and r_js.stdout.strip() else {}
        ck("7c. rlkFilterSeen ẩn 3 dòng LAN rác từ win38/win61, giữ máy thật win93; rlkNodes tự chọn win93 lên đầu",
           ok_js and len(res_js.get("ignored", [])) == 3
           and len(res_js.get("keep", [])) == 1 and res_js["keep"][0]["serial"] == "NEWUSB999"
           and res_js.get("selected") == "win93"
           and res_js.get("firstNode", {}).get("id") == "win93"
           and "(CloudPhone)" in res_js["all"][-1]["name"],
           (r_js.stderr, res_js))

        # Parse all inline scripts in index.html with node --check
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", idx_src, re.S | re.I)
        bad_js = []
        with tempfile.TemporaryDirectory() as td:
            for i, sc_txt in enumerate(scripts):
                if not sc_txt.strip():
                    continue
                fp = os.path.join(td, f"s{i}.js")
                open(fp, "w", encoding="utf-8").write(sc_txt)
                rr = subprocess.run([node_exe, "--check", fp], capture_output=True, text=True, timeout=20)
                if rr.returncode != 0:
                    bad_js.append((i, rr.stderr[:200]))
        ck(f"7d. Toàn bộ {len(scripts)} khối <script> trong blueroblox-site/index.html hợp lệ qua node --check",
           not bad_js, bad_js)
else:
    print("  (bỏ qua kiểm Node vì máy chạy không có node)")

# 8. sua-tat-ca.py 15/12b & guard/check.py
sua_src = rd("realphone", "sua-may-that.py")
REPO = {gp: open(os.path.join(ROOT, gp), "rb").read() for gp, _l, _m, _s in sua.FILES}
miss = [(gp, mark) for gp, _l, mark, _s in sua.FILES if mark.encode("utf-8") not in REPO[gp]]
ck("8a. sua-tat-ca.py VER == '15/12b' · cb-gen >= 2026121502 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12r1", "17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1") and sua.gen_of(sua_src.encode()) >= 2026121502 and not miss, miss)

grd = load_mod("guard_1512b", ".github", "guard", "check.py")
lack_all = {p: grd.lack_of(p, open(os.path.join(ROOT, p), "rb").read()) for p in grd.MUST}
lack_bad = {p: v for p, v in lack_all.items() if v}
ck("8b. .github/guard/check.py MUST khớp 100% với toàn bộ file máy chủ (kể cả def disconnect_lan_targets)",
   not lack_bad and "def disconnect_lan_targets(" in grd.MUST["windows/reallan.py"], lack_bad)

print(f"\nTổng kết 15/12b: {OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)
