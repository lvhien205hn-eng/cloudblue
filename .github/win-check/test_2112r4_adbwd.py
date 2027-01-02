# -*- coding: utf-8 -*-
"""21/12r6 · #39 #41: canh adbd treo khi Box chuyển USB → LAN + adbd dự phòng cổng 5556 khi adbd kẹt cứng.
Kiểm: (a) parse_status/status/ensure/undo giả lập; (b) chạy SCRIPT thật bằng Git Bash với stub PATH + máy chủ TCP giả lập adbd;
(c) sua-may-that.py FILES/MUST/NEW_WITH & cô lập Cloud Phone; (d) tích hợp real_daemon.py; (e) kiểm an toàn SCRIPT."""
import concurrent.futures
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "realphone"))
import realadbwd as W

n = 0


def ok(cond, msg):
    global n
    if not cond:
        print("✗", msg, flush=True)
        sys.exit(1)
    n += 1


# ── (e) Kiểm an toàn SCRIPT & BOOT_SCRIPT ─────────────────────────────────────
ok(W.ADBWD_VER == "21.12v3", f"ADBWD_VER == 21.12v3 (got {W.ADBWD_VER!r})")
ok(f"# cb_adbwd {W.ADBWD_VER} (CloudBlue)" in W.SCRIPT, "SCRIPT có dòng phiên bản chuẩn")
ok("\r" not in W.SCRIPT and "\r" not in W.BOOT_SCRIPT, "SCRIPT và BOOT_SCRIPT chỉ dùng LF (không có CR)")
ok("reboot" not in W.SCRIPT.lower() and "reboot" not in W.BOOT_SCRIPT.lower(), "SCRIPT/BOOT không chứa reboot")
ok("post-fs-data" not in W.SCRIPT.lower() and "post-fs-data" not in W.BOOT_SCRIPT.lower(), "SCRIPT/BOOT không chứa post-fs-data")
ok("/data/misc/adb" not in W.SCRIPT and "/data/misc/adb" not in W.BOOT_SCRIPT, "SCRIPT/BOOT không đụng /data/misc/adb")
ok("ip6tables" not in W.SCRIPT and "ip6tables" not in W.BOOT_SCRIPT, "SCRIPT/BOOT không đụng ip6tables")
ok(all(ord(ch) < 128 for ch in W.SCRIPT), "SCRIPT chỉ dùng ASCII (chú thích không dấu)")
ok(all(ord(ch) < 128 for ch in W.BOOT_SCRIPT), "BOOT_SCRIPT chỉ dùng ASCII")
ok("/service.d/" in W.BOOT and "post-fs-data" not in W.BOOT, "BOOT nằm trong service.d")

# Mọi xuất hiện của `persist.` trong SCRIPT chỉ được nằm ngay sau `getprop `
for m in re.finditer(r"persist\.[A-Za-z0-9_.-]*", W.SCRIPT):
    before = W.SCRIPT[max(0, m.start() - 16):m.start()]
    ok(before.endswith("getprop "), f"persist. ngoài getprop trong SCRIPT: ...{before}{m.group(0)}")
ok("persist." not in W.BOOT_SCRIPT, "BOOT_SCRIPT không chứa persist.")


# ── (a) parse_status, status, ensure, undo với sh/push giả ────────────────────
def mk_out(read=1, root=1, sha=W.BIN_SHA, bsha=W.BOOT_SHA, ver=W.ADBWD_VER, run="1234", bk="0", rst="0", bcnt="0", log=""):
    lines = []
    if read:
        lines.append("CBA_READ")
    if root:
        lines.extend([
            "CBA_ROOT",
            f"SHA={sha}",
            f"BSHA={bsha}",
            f"VER={ver}",
            f"RUN={run}",
            f"BK={bk}",
            f"RST={rst}",
            f"BCNT={bcnt}",
            f"LOG={log}",
        ])
    return "\r\n".join(lines)


st0 = W.parse_status(mk_out(bk="5678", rst="3", bcnt="2", log="up=100 restart|up=200 backup adbd on 5556"))
ok(
    st0["read"] and st0["root"] and st0["files_ok"] and st0["running"]
    and st0["ver"] == W.ADBWD_VER and st0["restarts"] == 3
    and st0["backup"] is True and st0["backups"] == 2
    and "up=200 backup adbd on 5556" in st0["log"],
    "parse_status đọc đủ trường mới (backup/backups/log) và chuẩn hoá CRLF",
)
st_no_bk = W.parse_status(mk_out(bk="0", bcnt=""))
ok(st_no_bk["backup"] is False and st_no_bk["backups"] == 0, "parse_status khi không có dự phòng")
st_no_read = W.parse_status("error: device offline")
ok(
    not st_no_read["read"] and not st_no_read["root"] and not st_no_read["files_ok"]
    and not st_no_read["running"] and not st_no_read["backup"] and st_no_read["backups"] == 0,
    "parse_status khi mất kết nối",
)
st_no_root = W.parse_status(mk_out(root=0))
ok(st_no_root["read"] and not st_no_root["root"] and not st_no_root["files_ok"] and not st_no_root["running"] and not st_no_root["backup"], "parse_status khi chưa root")
st_stopped = W.parse_status(mk_out(run="0", sha="bad"))
ok(st_stopped["read"] and st_stopped["root"] and not st_stopped["files_ok"] and not st_stopped["running"], "parse_status khi lệch sha và chưa chạy")
ok("tail -n 20" in W._ST_CMD and "adbwd.bcnt" in W._ST_CMD and "/dev/.cb_adbwd/bpid" in W._ST_CMD, "_ST_CMD đọc 20 dòng log, adbwd.bcnt và bpid")


class FakePhone:
    def __init__(self, start_ok=True, push_fail=False, put_fail=False, drop_after_start=False, **kw):
        self.kw = dict(kw)
        self.start_ok = start_ok
        self.push_fail = push_fail
        self.put_fail = put_fail
        self.drop_after_start = drop_after_start
        self.started = False
        self.cmds = []
        self.pushed = []

    def sh(self, cmd, timeout=20):
        if cmd == W._ST_CMD:
            if self.started and self.drop_after_start:
                return 1, "error: device offline"
            return 0, mk_out(**self.kw)
        self.cmds.append(cmd)
        if "CBA_PUT" in cmd:
            if self.put_fail:
                return 1, ""
            self.kw.update(sha=W.BIN_SHA, bsha=W.BOOT_SHA, ver=W.ADBWD_VER)
            return 0, "CBA_PUT"
        if f"sh {W.BIN} stop" in cmd:
            self.kw["run"] = "0"
            return 0, ""
        if f"sh {W.BIN} probe" in cmd:
            return 0, "OK\r\n"
        if f"sh {W.BIN} run" in cmd:
            self.started = True
            if self.start_ok:
                self.kw["run"] = "4321"
            return 0, ""
        return 0, ""

    def push(self, local, remote):
        self.pushed.append((os.path.basename(local), remote))
        return (1 if self.push_fail else 0), "", ""

    def run(self, live=None):
        return W.ensure(self.sh, self.push, live=live, log=lambda _m: None, sleep=lambda _s: None)


# 1. mất kết nối
p = FakePhone(read=0, root=0)
r = p.run()
ok(not r["ok"] and r["state"] == "mat_ket_noi" and not p.cmds and not p.pushed, "ensure: mat_ket_noi không ghi gì")

# 2. chưa root
p = FakePhone(read=1, root=0)
r = p.run()
ok(not r["ok"] and r["state"] == "chua_root" and not p.cmds and not p.pushed, "ensure: chua_root không ghi gì")

# 3. đang chạy đúng bản -> không ghi gì (kể cả khi backup đang bật)
p = FakePhone(sha=W.BIN_SHA, bsha=W.BOOT_SHA, ver=W.ADBWD_VER, run="999")
r = p.run(live=lambda: True)
ok(r["ok"] and r["state"] == "dang_chay" and not p.cmds and not p.pushed, "ensure: dang_chay không ghi gì")

p = FakePhone(sha=W.BIN_SHA, bsha=W.BOOT_SHA, ver=W.ADBWD_VER, run="999", bk="5566", bcnt="1")
r = p.run(live=lambda: True)
ok(r["ok"] and r["state"] == "dang_chay" and r["st"]["backup"] is True and not p.cmds and not p.pushed, "ensure: đúng bản + backup bật → không đụng")

# 3b. KHÁC BẢN mà backup đang bật -> KHÔNG stop/nâng, trả dang_du_phong
p = FakePhone(sha="oldsha", bsha="oldbsha", ver="21.12v1", run="888", bk="5566", bcnt="1")
r = p.run(live=lambda: True)
ok(r["ok"] and r["state"] == "dang_du_phong" and r["st"]["backup"] is True and not p.cmds and not p.pushed, "ensure: khác bản mà backup bật → không stop/nâng, trả dang_du_phong")

# 4. có khách -> KHÔNG có lệnh ghi nào, KHÔNG push
p = FakePhone(sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: False)
ok(not r["ok"] and r["state"] == "co_khach" and not p.cmds and not p.pushed, "ensure: co_khach không chạy lệnh ghi hay push")

# 5. lỗi chép (push lỗi & put sha lỗi)
p = FakePhone(push_fail=True, sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: True)
ok(not r["ok"] and r["state"] == "loi_chep" and not p.cmds, "ensure: push lỗi → loi_chep")
p = FakePhone(put_fail=True, sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: True)
ok(not r["ok"] and r["state"] == "loi_chep", "ensure: put/sha lỗi → loi_chep")

# 6. cài mới → da_bat, rồi chạy lại lần 2 → dang_chay (không ghi gì)
p = FakePhone(sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: True)
ok(r["ok"] and r["state"] == "da_bat" and len(p.pushed) == 2, "ensure: cài mới → da_bat")
ok(any("chmod 755" in c and "chown 0:0" in c and "mv -f" in c and "sha256sum" in c for c in p.cmds), "ensure: có chmod 755 + chown + mv + sha256")
ok(any("setsid" in c and "</dev/null >/dev/null 2>&1" in c for c in p.cmds), "ensure: bật tách phiên setsid + đóng stdio")
p.cmds.clear(); p.pushed.clear()
r2 = p.run(live=lambda: True)
ok(r2["ok"] and r2["state"] == "dang_chay" and not p.cmds and not p.pushed, "ensure: chạy lại lần 2 không ghi gì")

# 7. bản cũ v1 đang chạy (không bật backup) → phải stop trước khi thay
p = FakePhone(sha="oldsha", bsha="oldbsha", ver="21.12v1", run="888", bk="0")
r = p.run(live=lambda: True)
ok(r["ok"] and r["state"] == "da_bat", "ensure: nâng cấp bản cũ v1 → v2 đạt da_bat")
ok(f"sh {W.BIN} stop" in p.cmds[0], "ensure: dừng bản cũ trước khi thay tệp")

# 8. cài xong nhưng không lên -> khong_chay
p = FakePhone(start_ok=False, sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: True)
ok(not r["ok"] and r["state"] == "khong_chay", "ensure: không chạy sau bật → khong_chay")

# 9. rớt kết nối ngay sau khi bật -> mat_ket_noi
p = FakePhone(drop_after_start=True, sha="", bsha="", ver="", run="0")
r = p.run(live=lambda: True)
ok(not r["ok"] and r["state"] == "mat_ket_noi", "ensure: mất kết nối sau bật → mat_ket_noi")

# 10. undo: dừng + dự phòng + iptables + xoá đủ tệp (stop trước khi xoá BIN), gọi nhiều lần an toàn
u_cmds = []
ok(W.undo(lambda c, t=0: (u_cmds.append(c), (0, "CBA_GO"))[1]) is True, "undo lần 1 thành công")
ok(W.undo(lambda c, t=0: (u_cmds.append(c), (0, "CBA_GO"))[1]) is True, "undo lần 2 (gọi lặp) vẫn an toàn")
ok(W.undo(lambda c, t=0: (0, "")) is False, "undo: không xác nhận CBA_GO → False")
uc0 = u_cmds[0]
ok(
    W.BIN in uc0 and W.BOOT in uc0 and "adbwd.log" in uc0 and "adbwd.bcnt" in uc0
    and "/dev/.cb_adbwd/bpid" in uc0 and "iptables" in uc0 and "5556" in uc0
    and uc0.index(f"sh {W.BIN} stop") < uc0.index(f"rm -f {W.BOOT}")
    and uc0.count("'") == 2,
    "undo gọi stop trước khi xoá BIN và gỡ đủ bcnt, iptables, bpid, 1 cặp nháy đơn su -c",
)


# ── (c) sua-may-that.py & cô lập Cloud Phone ─────────────────────────────────
rd = lambda *p: open(os.path.join(R, *p), encoding="utf-8").read()
sua_src = rd("realphone", "sua-may-that.py")
d_src = rd("realphone", "real_daemon.py")
w_src = rd("realphone", "realadbwd.py")
cp_sua_src = rd("windows", "sua-tat-ca.py")

spec = importlib.util.spec_from_file_location("sua_may_that_adbwd", os.path.join(R, "realphone", "sua-may-that.py"))
sua = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sua)

ok(sua.VER in ("21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER in (21/12r6..21/12r9) (got {sua.VER!r})")
ok(sua.gen_of(sua_src.encode("utf-8")) >= 2026122106, "sua-may-that.py cb-gen >= 2026122106")
ok(sua.gen_of(w_src.encode("utf-8")) >= 2026122106, "realadbwd.py cb-gen >= 2026122106")
ok(sua.gen_of(d_src.encode("utf-8")) >= 2026122106, "real_daemon.py cb-gen >= 2026122106")

file_names = [row[1] for row in sua.FILES]
ok("realadbwd.py" in file_names and file_names.index("realadbwd.py") == file_names.index("realvsync.py") + 1, "FILES đặt realadbwd.py ngay sau realvsync.py")
ok(
    ("realphone/realadbwd.py", "realadbwd.py", f'ADBWD_VER = "{W.ADBWD_VER}"', "cloudphoned") in sua.FILES,
    "FILES dòng realadbwd.py đúng định dạng",
)
ok("realadbwd.py" in sua.MUST and "start_backup" in sua.MUST["realadbwd.py"] and "stop_backup" in sua.MUST["realadbwd.py"], "MUST có realadbwd.py + start_backup + stop_backup")
for mk in sua.MUST["realadbwd.py"]:
    ok(mk in w_src, f"realadbwd.py thiếu dấu MUST: {mk}")
ok("def real_adbwd_fix(" in sua.MUST["cloudphoned.py"], "MUST['cloudphoned.py'] có def real_adbwd_fix(")
for mk in sua.MUST["cloudphoned.py"]:
    ok(mk in d_src, f"real_daemon.py thiếu dấu MUST: {mk}")
ok(sua.NEW_WITH.get("realadbwd.py") == "realphone.py", "NEW_WITH có realadbwd.py -> realphone.py")
ok("realadbwd" not in cp_sua_src, "windows/sua-tat-ca.py KHÔNG chứa realadbwd (cô lập Cloud Phone)")


# ── (d) Tích hợp real_daemon.py ──────────────────────────────────────────────
ok('REAL_ADBWD = REAL_AUTO and _f("REAL_ADBWD", 1) > 0' in d_src, "real_daemon.py có cờ REAL_ADBWD")
ok('info["adbwd"] = dict(_awm)' in d_src, "_real_publish_check giữ lại info.adbwd")
ok("real_adbwd_note_via(" in d_src, "real_daemon.py gọi real_adbwd_note_via khi đọc seen/via")
idx_aw_loop = d_src.index('real_job(sr, "adbwd",')
idx_vs_loop = d_src.index("# 21/12r1 · #392: nhịp quét 60 Hz — máy rảnh")
ok(0 < idx_aw_loop < idx_vs_loop and idx_vs_loop - idx_aw_loop < 300, "vòng máy thật gọi real_job adbwd ngay trước nhánh vsync")

code_block = d_src[d_src.index("REAL_VSYNC_F = os.path.join("):d_src.index("_REAL_ADM = {}")]


def make_daemon_env(res_map, rented_web=()):
    H = tempfile.mkdtemp(prefix="cbaw_d_")
    os.makedirs(os.path.join(H, "logs"), exist_ok=True)
    G = dict(
        os=os, json=json, time=time, threading=threading, urllib=__import__("urllib.parse"),
        HOME=H, REAL_VSYNC=True, REAL_ADBWD=True, NODE_ID="winX", _rl={},
        adb=[], called=[], pub_writes=[],
    )
    G["now"] = lambda: types.SimpleNamespace(isoformat=lambda: "2026-12-21T10:00:00")
    G["notify"] = lambda _m: None
    G["real_adb"] = lambda sr, *a, **k: (G["adb"].append((sr, a)), (0, "", ""))[1]
    G["sb"] = lambda me, q, *a: (
        [{"info": '{"gsf":"keep-me"}'}]
        if q.endswith("select=info")
        else [{
            "status": "rented" if q.split("id=eq.")[1].split("&")[0] in rented_web else "ready",
            "phone_id": 7 if q.split("id=eq.")[1].split("&")[0] in rented_web else None,
        }]
    )
    G["_real_set"] = lambda i, body, *a: G["pub_writes"].append((i, body))
    G["print"] = lambda *a, **k: None
    M = types.ModuleType("realadbwd")
    M.ADBWD_VER = W.ADBWD_VER

    def fake_ensure(sh, push, live=None, log=None):
        sr = G["cur_sr"]
        G["called"].append(sr)
        val = res_map[sr]
        return val(G) if callable(val) else val

    M.ensure = fake_ensure
    G["M"] = M
    exec(code_block, G)
    return G


def run_aw(G, sr, st="ready", ph=None):
    G["cur_sr"] = sr
    old = sys.modules.get("realadbwd")
    sys.modules["realadbwd"] = G["M"]
    try:
        return G["real_adbwd_fix"]({"id": sr, "status": st, "phone_id": ph}, sr)
    finally:
        if old is not None:
            sys.modules["realadbwd"] = old


long_log = "X" * 5000 + "TAIL_END"
ok_res = {"ok": True, "state": "da_bat", "st": {"ver": W.ADBWD_VER, "restarts": 2, "backup": False, "backups": 0, "log": long_log}}
G = make_daemon_env({"s1": ok_res})
ok(
    run_aw(G, "s1", "rented", 9) is None
    and run_aw(G, "s1", "rented", None) is None
    and run_aw(G, "s1", "ready", 9) is None
    and run_aw(G, "s1", "off", None) is None
    and not G["adb"] and not G["called"],
    "real_adbwd_fix: máy đang thuê / off không bao giờ gọi được",
)

G = make_daemon_env({"s1": ok_res}, rented_web=("s1",))
r_rent = run_aw(G, "s1", "ready", None)
ok(r_rent == {"state": "co_khach"} and not G["adb"] and not G["called"], "real_adbwd_fix: vừa có khách trên web → co_khach, không gọi ensure")

# Hẹn giờ + ghi info.adbwd giữ khoá khác + backup/backups/log 4000 ký tự + không ghi lại nếu không đổi + đổi backup/backups thì ghi lại
s1_state = [dict(ok_res)]
G = make_daemon_env({
    "s1": lambda _G: s1_state[0],
    "s2": {"ok": False, "state": "chua_root", "st": {"ver": "", "restarts": 0, "backup": False, "backups": 0, "log": "ignored"}},
    "s3": {"ok": False, "state": "mat_ket_noi", "st": {}},
    "s4": lambda _G: 1 / 0,
    "s5": {"ok": True, "state": "dang_du_phong", "st": {"ver": "21.12v1", "restarts": 0, "backup": True, "backups": 1, "log": "backup log"}},
})
r1 = run_aw(G, "s1")
ok(r1["state"] == "da_bat" and 3500 < G["_aw"]["due"]["s1"] - time.time() <= 3605, "real_adbwd_fix: da_bat hẹn lại 3600s")
inf = json.loads(G["pub_writes"][0][1]["info"])
ok(
    inf["gsf"] == "keep-me" and inf["adbwd"]["state"] == "da_bat" and inf["adbwd"]["restarts"] == 2
    and inf["adbwd"]["ver"] == W.ADBWD_VER and inf["adbwd"]["backup"] is False and inf["adbwd"]["backups"] == 0
    and len(inf["adbwd"]["log"]) == 4000 and inf["adbwd"]["log"].endswith("TAIL_END"),
    "info.adbwd giữ khoá cũ, đủ backup/backups và cắt log 4000 ký tự cuối",
)
w_cnt = len(G["pub_writes"])
run_aw(G, "s1")
ok(len(G["pub_writes"]) == w_cnt, "info.adbwd không đổi thì không ghi lại web")
s1_state[0] = {"ok": True, "state": "da_bat", "st": {"ver": W.ADBWD_VER, "restarts": 2, "backup": True, "backups": 1, "log": "bk"}}
run_aw(G, "s1")
ok(len(G["pub_writes"]) == w_cnt + 1, "info.adbwd đổi backup/backups thì phải ghi lại web")
inf_bk = json.loads(G["pub_writes"][-1][1]["info"])
ok(inf_bk["adbwd"]["backup"] is True and inf_bk["adbwd"]["backups"] == 1, "info.adbwd cập nhật backup=True, backups=1")

run_aw(G, "s2")
ok(21500 < G["_aw"]["due"]["s2"] - time.time() <= 21605, "real_adbwd_fix: chua_root hẹn lại 21600s")
inf_s2 = json.loads(G["pub_writes"][-1][1]["info"])
ok("log" not in inf_s2["adbwd"], "restarts=0 và backups=0 thì không gắn log")

run_aw(G, "s3")
ok(250 < G["_aw"]["due"]["s3"] - time.time() <= 305, "real_adbwd_fix: lỗi khác hẹn lại 300s")
ok(run_aw(G, "s4") is None and not G["_aw"]["live"], "real_adbwd_fix: ngoại lệ không văng ra ngoài và trả slot")

r5 = run_aw(G, "s5")
ok(r5["state"] == "dang_du_phong" and 3500 < G["_aw"]["due"]["s5"] - time.time() <= 3605, "real_adbwd_fix: dang_du_phong hẹn lại 3600s")
inf_s5 = json.loads(G["pub_writes"][-1][1]["info"])
ok(inf_s5["adbwd"]["backup"] is True and inf_s5["adbwd"]["backups"] == 1 and inf_s5["adbwd"]["log"] == "backup log", "dang_du_phong ghi backup/backups/log")

# Đổi đường nối via usb <-> lan -> hẹn +90s đúng 1 lần, không đụng máy đang thuê
t0 = 10000.0
G["_aw"]["due"]["s_via"] = t0 + 3600
ok(G["real_adbwd_note_via"]("s_via", "usb", rented=False, t_now=t0) is False and G["_aw"]["due"]["s_via"] == t0 + 3600, "lần đầu thấy via=usb không đổi lịch")
ok(G["real_adbwd_note_via"]("s_via", "lan", rented=False, t_now=t0 + 10) is True and G["_aw"]["due"]["s_via"] == t0 + 100, "đổi usb → lan hẹn due = now + 90s")
ok(G["real_adbwd_note_via"]("s_via", "lan", rented=False, t_now=t0 + 50) is False and G["_aw"]["due"]["s_via"] == t0 + 100, "vòng sau vẫn lan không đặt lại lịch")
ok(G["real_adbwd_note_via"]("s_via", "usb", rented=False, t_now=t0 + 60) is True and G["_aw"]["due"]["s_via"] == t0 + 150, "đổi lan → usb hẹn due = now + 90s")
G["_aw"]["due"]["s_rent"] = t0 + 3600
G["real_adbwd_note_via"]("s_rent", "usb", rented=True, t_now=t0)
ok(G["real_adbwd_note_via"]("s_rent", "lan", rented=True, t_now=t0 + 10) is False and G["_aw"]["due"]["s_rent"] == t0 + 3600, "máy đang thuê đổi via không đụng lịch")

# Giới hạn tối đa 5 bo cùng lúc -> bo thứ 6 bị hẹn lại 30s
G = make_daemon_env({"s6": ok_res})
G["_aw"]["live"].update({"a1", "a2", "a3", "a4", "a5"})
r6 = run_aw(G, "s6")
ok(r6 == {"state": "cho"} and 0 < G["_aw"]["due"]["s6"] - time.time() <= 35 and not G["called"], "real_adbwd_fix: tối đa 5 bo cùng lúc, bo thứ 6 hẹn lại 30s")


# ── (b) Chạy SCRIPT THẬT bằng Git Bash với stub PATH + máy chủ TCP giả ───────
BASH = r"C:\Program Files\Git\bin\bash.exe"
if not os.path.isfile(BASH):
    BASH = shutil.which("bash") or ""


def to_posix(p: str) -> str:
    p = os.path.abspath(p)
    if os.name == "nt" and len(p) >= 2 and p[1] == ":":
        return "/" + p[0].lower() + p[2:].replace("\\", "/")
    return p.replace("\\", "/")


EXPECTED_CNXN = bytes.fromhex("434e584e00000001000004000700000032020000bcb1a7b1") + b"host::\x00"
assert len(EXPECTED_CNXN) == 31


class MockAdbdServer:
    def __init__(self, mode="auth"):
        self.mode = mode
        self.received = []
        self.conns = 0
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self.port = self._sock.getsockname()[1]
        self._sock.listen(16)
        self._sock.settimeout(0.2)
        self._th = threading.Thread(target=self._serve, daemon=True)
        self._th.start()

    def _handle(self, conn):
        self.conns += 1
        try:
            conn.settimeout(2.0)
            buf = b""
            while len(buf) < 31:
                try:
                    chunk = conn.recv(64)
                except socket.timeout:
                    break
                if not chunk:
                    break
                buf += chunk
            self.received.append(buf)
            mode = self.mode
            if mode == "auth":
                conn.sendall(b"AUTH\x01\x00\x00\x00\x00\x00\x00\x00\x14\x00\x00\x00\x00\x00\x00\x00\xbe\xba\xab\xbe" + b"T" * 20)
            elif mode == "cnxn":
                conn.sendall(b"CNXN" + b"\x00" * 20)
            elif mode == "stls":
                conn.sendall(b"STLS" + b"\x00" * 20)
            elif mode == "hang":
                conn.settimeout(0.2)
                while not self._stop.is_set():
                    try:
                        more = conn.recv(16)
                        if not more:
                            break
                    except socket.timeout:
                        continue
                    except OSError:
                        break
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def close(self):
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass


NC_HELPER_PY = r"""import os, socket, sys, threading
if os.name == "nt":
    import msvcrt
    msvcrt.setmode(0, os.O_BINARY)
    msvcrt.setmode(1, os.O_BINARY)
if len(sys.argv) < 3 or sys.argv[1] != "127.0.0.1" or sys.argv[2] not in ("5555", "5556"):
    sys.stderr.write(f"nc_helper bad args: {sys.argv[1:]}\n")
    sys.exit(2)
target_port = sys.argv[2]
logf = os.environ.get("CB_TEST_NC_LOG", "")
if logf:
    with open(logf, "a", encoding="utf-8") as f:
        f.write(f"{sys.argv[1]}:{target_port}\n")
port_env = "CB_TEST_PORT" if target_port == "5555" else "CB_TEST_PORT_5556"
port_str = os.environ.get(port_env, "0")
if not port_str.isdigit() or int(port_str) <= 0:
    sys.stderr.write(f"nc_helper no mapped port for {target_port}\n")
    sys.exit(1)
port = int(port_str)
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(10.0)
try:
    s.connect(("127.0.0.1", port))
except OSError as e:
    sys.stderr.write(f"nc_helper connect 127.0.0.1:{port} (for {target_port}) failed: {e}\n")
    sys.exit(1)
s.settimeout(None)
done = threading.Event()
def r2out():
    try:
        while not done.is_set():
            d = s.recv(4096)
            if not d:
                break
            os.write(1, d)
    except OSError:
        pass
    finally:
        done.set()
t = threading.Thread(target=r2out, daemon=True)
t.start()
try:
    while not done.is_set():
        d = os.read(0, 4096)
        if not d:
            break
        s.sendall(d)
except OSError:
    pass
try:
    s.shutdown(socket.SHUT_RDWR)
except OSError:
    pass
try:
    s.close()
except OSError:
    pass
done.set()
t.join(timeout=0.5)
sys.exit(0)
"""


IPT_HELPER_PY = r"""import os, sys
args = sys.argv[1:]
logf = os.environ.get("CB_TEST_IPT_LOG", "")
rulesf = os.environ.get("CB_TEST_IPT_RULES", "")
if logf:
    with open(logf, "a", encoding="utf-8") as f:
        f.write(" ".join(args) + "\n")
if os.environ.get("CB_TEST_IPT_FAIL") == "1":
    sys.stderr.write("iptables: simulated failure\n")
    sys.exit(1)
if "-w" in args:
    if os.environ.get("CB_TEST_IPT_NO_W") == "1":
        sys.stderr.write('iptables: unknown option "-w"\n')
        sys.exit(2)
    args = [a for a in args if a != "-w"]
op = ""
for cand in ("-C", "-A", "-D"):
    if cand in args:
        op = cand
        break
if not op:
    sys.stderr.write(f"iptables: unsupported args {args}\n")
    sys.exit(2)
rule = " ".join(a for a in args if a != op)
rules = []
if os.path.isfile(rulesf):
    with open(rulesf, encoding="utf-8") as f:
        rules = [ln.strip() for ln in f if ln.strip()]
if op == "-C":
    if rule in rules:
        sys.exit(0)
    sys.stderr.write("iptables: Bad rule (does a matching rule exist in that chain?).\n")
    sys.exit(1)
if op == "-A":
    rules.append(rule)
    with open(rulesf, "w", encoding="utf-8") as f:
        f.write("\n".join(rules) + ("\n" if rules else ""))
    sys.exit(0)
if op == "-D":
    if rule not in rules:
        sys.stderr.write("iptables: Bad rule (does a matching rule exist in that chain?).\n")
        sys.exit(1)
    rules.remove(rule)
    with open(rulesf, "w", encoding="utf-8") as f:
        f.write("\n".join(rules) + ("\n" if rules else ""))
    sys.exit(0)
"""


FAKE_ADBD_SERVER_PY = r"""import os, signal, socket, sys, threading
port = int(sys.argv[1])
mode = sys.argv[2]
stop = threading.Event()
def _sig(_s, _f):
    stop.set()
signal.signal(signal.SIGTERM, _sig)
signal.signal(signal.SIGINT, _sig)
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1", port))
sock.listen(16)
sock.settimeout(0.2)
def handle(c):
    try:
        c.settimeout(2.0)
        buf = b""
        while len(buf) < 31:
            try:
                ch = c.recv(64)
            except socket.timeout:
                break
            if not ch:
                break
            buf += ch
        if mode == "auth":
            c.sendall(b"AUTH\x01\x00\x00\x00\x00\x00\x00\x00\x14\x00\x00\x00\x00\x00\x00\x00\xbe\xba\xab\xbe" + b"B" * 20)
    except OSError:
        pass
    finally:
        try:
            c.close()
        except OSError:
            pass
while not stop.is_set():
    try:
        conn, _ = sock.accept()
    except socket.timeout:
        continue
    except OSError:
        break
    threading.Thread(target=handle, args=(conn,), daemon=True).start()
try:
    sock.close()
except OSError:
    pass
"""


def write_lf(path, text):
    with open(path, "wb") as f:
        f.write(text.replace("\r\n", "\n").encode("utf-8"))


def reserve_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def make_bash_sandbox(
    port=0,
    port_5556=0,
    with_nc=True,
    with_backup_stubs=False,
    backup_mode="auth",
    ipt_no_w=False,
    ipt_fail=False,
    eth0_ip="192.0.2.50",
    tcp_port="5555",
    adbd_svc="running",
    boot_completed="1",
):
    base = tempfile.mkdtemp(prefix="cbaw_sh_")
    root = os.path.join(base, "root")
    bin_d = os.path.join(base, "bin")
    proc_d = os.path.join(base, "proc")
    os.makedirs(os.path.join(root, "data", "adb", "cloudblue"), exist_ok=True)
    os.makedirs(os.path.join(root, "dev"), exist_ok=True)
    os.makedirs(bin_d, exist_ok=True)
    os.makedirs(proc_d, exist_ok=True)

    script_path = os.path.join(root, "data", "adb", "cloudblue", "cb_adbwd.sh")
    write_lf(script_path, W.SCRIPT)

    props = {
        "sys.boot_completed": boot_completed,
        "service.adb.tcp.port": tcp_port,
        "persist.adb.tcp.port": "",
        "init.svc.adbd": adbd_svc,
    }
    props_d = os.path.join(base, "props")
    os.makedirs(props_d, exist_ok=True)
    for k, v in props.items():
        write_lf(os.path.join(props_d, k), v + "\n")

    setprop_log = os.path.join(base, "setprop.log")
    nc_log = os.path.join(base, "nc.log")
    ipt_log = os.path.join(base, "ipt.log")
    ipt_rules = os.path.join(base, "ipt_rules.txt")
    ip6t_log = os.path.join(base, "ip6t.log")
    setsid_log = os.path.join(base, "setsid.log")
    eth0_file = os.path.join(base, "eth0.txt")
    if eth0_ip:
        write_lf(
            eth0_file,
            f"5: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP\n"
            f"    inet {eth0_ip}/24 brd 192.0.2.255 scope global eth0\n",
        )
    else:
        write_lf(eth0_file, "")

    write_lf(
        os.path.join(bin_d, "getprop"),
        f'#!/bin/sh\ncat "{to_posix(props_d)}/$1" 2>/dev/null\n',
    )
    write_lf(
        os.path.join(bin_d, "setprop"),
        f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{to_posix(setprop_log)}"\nprintf "%s\\n" "$2" > "{to_posix(props_d)}/$1"\n',
    )
    write_lf(
        os.path.join(bin_d, "ip"),
        f'#!/bin/sh\ncat "{to_posix(eth0_file)}" 2>/dev/null\n',
    )

    py_posix = to_posix(sys.executable)
    if with_nc:
        nc_py = os.path.join(base, "nc_helper.py")
        write_lf(nc_py, NC_HELPER_PY)
        write_lf(
            os.path.join(bin_d, "nc"),
            f'#!/bin/sh\nexec "{py_posix}" -X utf8 "{to_posix(nc_py)}" "$@"\n',
        )

    fake_adbd_sh = os.path.join(base, "fake_adbd.sh")
    if with_backup_stubs:
        ipt_py = os.path.join(base, "ipt_helper.py")
        write_lf(ipt_py, IPT_HELPER_PY)
        write_lf(
            os.path.join(bin_d, "iptables"),
            f'#!/bin/sh\nexec "{py_posix}" -X utf8 "{to_posix(ipt_py)}" "$@"\n',
        )
        write_lf(
            os.path.join(bin_d, "ip6tables"),
            f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{to_posix(ip6t_log)}"\nexit 0\n',
        )
        write_lf(
            os.path.join(bin_d, "setsid"),
            f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{to_posix(setsid_log)}"\nexec "$@"\n',
        )
        write_lf(
            os.path.join(bin_d, "pidof"),
            '#!/bin/sh\n'
            'target="$1"\n'
            'out=""\n'
            f'for d in "{to_posix(proc_d)}"/*; do\n'
            '    [ -d "$d" ] || continue\n'
            '    p="${d##*/}"\n'
            '    case "$p" in *[!0-9]*) continue ;; esac\n'
            '    c=$(cat "$d/comm" 2>/dev/null | tr -d "\\r\\n")\n'
            '    if [ "$c" = "$target" ] && kill -0 "$p" 2>/dev/null; then\n'
            '        out="${out:+$out }$p"\n'
            '    fi\n'
            'done\n'
            '[ -n "$out" ] && printf "%s\\n" "$out"\n',
        )
        srv_py = os.path.join(base, "fake_adbd_srv.py")
        write_lf(srv_py, FAKE_ADBD_SERVER_PY)
        if backup_mode == "auth":
            write_lf(
                fake_adbd_sh,
                '#!/bin/sh\n'
                f'PDIR="{to_posix(proc_d)}/$$"\n'
                'mkdir -p "$PDIR"\n'
                'printf "adbd\\n" > "$PDIR/comm"\n'
                'printf "State:\\tS (sleeping)\\n" > "$PDIR/status"\n'
                f'"{py_posix}" -X utf8 "{to_posix(srv_py)}" "{port_5556}" auth &\n'
                'cpid=$!\n'
                'trap \'kill "$cpid" 2>/dev/null; wait "$cpid" 2>/dev/null; exit 0\' TERM INT HUP\n'
                'wait "$cpid"\n',
            )
        else:
            # Backup starts as a real adbd process but never listens on 5556 -> probe5556 fails and stop_backup must kill it
            write_lf(
                fake_adbd_sh,
                '#!/bin/sh\n'
                f'PDIR="{to_posix(proc_d)}/$$"\n'
                'mkdir -p "$PDIR"\n'
                'printf "adbd\\n" > "$PDIR/comm"\n'
                'printf "State:\\tS (sleeping)\\n" > "$PDIR/status"\n'
                'sleep 60 &\n'
                'cpid=$!\n'
                'trap \'kill "$cpid" 2>/dev/null; exit 0\' TERM INT HUP\n'
                'wait "$cpid"\n',
            )
        os.chmod(fake_adbd_sh, 0o755)

    env = dict(os.environ)
    env["CB_ROOT"] = to_posix(root)
    env["CB_TEST_PORT"] = str(port)
    env["CB_TEST_PORT_5556"] = str(port_5556)
    env["CB_TEST_NC_LOG"] = nc_log
    env["CB_TEST_IPT_LOG"] = ipt_log
    env["CB_TEST_IPT_RULES"] = ipt_rules
    if ipt_no_w:
        env["CB_TEST_IPT_NO_W"] = "1"
    if ipt_fail:
        env["CB_TEST_IPT_FAIL"] = "1"
    if with_backup_stubs:
        env["CB_PROC"] = to_posix(proc_d)
        env["CB_WD_ADBD"] = to_posix(fake_adbd_sh)
    env["PATH"] = to_posix(bin_d) + ":/usr/bin:/bin"
    return {
        "base": base,
        "root": root,
        "proc_d": proc_d,
        "props_d": props_d,
        "eth0_file": eth0_file,
        "script": to_posix(script_path),
        "setprop_log": setprop_log,
        "nc_log": nc_log,
        "ipt_log": ipt_log,
        "ipt_rules": ipt_rules,
        "ip6t_log": ip6t_log,
        "setsid_log": setsid_log,
        "adbwd_log": os.path.join(root, "data", "adb", "cloudblue", "adbwd.log"),
        "adbwd_cnt": os.path.join(root, "data", "adb", "cloudblue", "adbwd.cnt"),
        "adbwd_bcnt": os.path.join(root, "data", "adb", "cloudblue", "adbwd.bcnt"),
        "lock_dir": os.path.join(root, "dev", ".cb_adbwd"),
        "env": env,
    }


def spawn_fake_proc(sbx, comm="adbd", state="D (disk sleep)", with_task=True):
    """Spawn a real background bash sleep process, populate CB_PROC/<msys_pid>/..., return (Popen, msys_pid)."""
    pid_f = os.path.join(sbx["base"], f"sp_{comm}_{time.time_ns()}.pid")
    p = subprocess.Popen(
        [BASH, "-c", f'printf "%s\\n" "$$" > "{to_posix(pid_f)}"; trap "exit 0" TERM INT; while :; do sleep 1; done'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    mpid = ""
    for _ in range(50):
        lines = read_lines(pid_f)
        if lines and lines[0].isdigit():
            mpid = lines[0]
            break
        time.sleep(0.05)
    assert mpid, "không lấy được msys pid của tiến trình giả"
    pdir = os.path.join(sbx["proc_d"], mpid)
    os.makedirs(pdir, exist_ok=True)
    write_lf(os.path.join(pdir, "comm"), comm + "\n")
    write_lf(os.path.join(pdir, "status"), f"Name:\t{comm}\nState:\t{state}\n")
    if with_task:
        tdir = os.path.join(pdir, "task", mpid)
        os.makedirs(tdir, exist_ok=True)
        write_lf(os.path.join(tdir, "comm"), comm + "\n")
        write_lf(os.path.join(tdir, "status"), f"Name:\t{comm}\nState:\t{state}\n")
        write_lf(os.path.join(tdir, "wchan"), "ffs_ep0_write\n")
        write_lf(
            os.path.join(tdir, "stack"),
            "\n".join(f"[<0>] frame_{i}+0x10/0x20" for i in range(1, 9)) + "\n",
        )
    return p, mpid


def attach_dstate_hook(sbx, dstate_pid):
    hook = os.path.join(sbx["base"], "dstate_hook.sh")
    write_lf(
        hook,
        'kill() {\n'
        '    if [ "$1" = "-9" ] && [ "$2" = "$CB_TEST_DSTATE_PID" ]; then\n'
        '        return 0\n'
        '    fi\n'
        '    builtin kill "$@"\n'
        '}\n',
    )
    sbx["env"]["BASH_ENV"] = to_posix(hook)
    sbx["env"]["CB_TEST_DSTATE_PID"] = str(dstate_pid)


def read_lines(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        return [ln.strip() for ln in f if ln.strip()]


def wait_until(pred, timeout=30.0, step=0.15):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return False


if not BASH:
    print("SKIP (b): không tìm thấy bash (C:\\Program Files\\Git\\bin\\bash.exe)", flush=True)
else:
    # Kiểm cú pháp sh trước
    syn = subprocess.run([BASH, "-n"], input=W.SCRIPT.encode("utf-8"), capture_output=True)
    ok(syn.returncode == 0, f"bash -n SCRIPT lỗi: {syn.stderr.decode('utf-8', 'replace')}")
    syn2 = subprocess.run([BASH, "-n"], input=W.BOOT_SCRIPT.encode("utf-8"), capture_output=True)
    ok(syn2.returncode == 0, f"bash -n BOOT_SCRIPT lỗi: {syn2.stderr.decode('utf-8', 'replace')}")

    def case_packet_and_probe():
        for mode in ("auth", "cnxn", "stls"):
            srv = MockAdbdServer(mode=mode)
            srv56 = MockAdbdServer(mode=mode)
            sbx = make_bash_sandbox(port=srv.port, port_5556=srv56.port, with_nc=True)
            try:
                res = subprocess.run([BASH, sbx["script"], "probe"], env=sbx["env"], capture_output=True, text=True, timeout=20)
                assert res.returncode == 0 and res.stdout.strip() == "OK", f"probe {mode} sai: rc={res.returncode} out={res.stdout!r} err={res.stderr!r}"
                assert srv.received and srv.received[0] == EXPECTED_CNXN, f"gói 31 byte sai: got={srv.received}"
                res56 = subprocess.run([BASH, sbx["script"], "probe", "5556"], env=sbx["env"], capture_output=True, text=True, timeout=20)
                assert res56.returncode == 0 and res56.stdout.strip() == "OK", f"probe 5556 {mode} sai: rc={res56.returncode} out={res56.stdout!r}"
                assert srv56.received and srv56.received[0] == EXPECTED_CNXN, "gói 31 byte cổng 5556 sai"
            finally:
                srv.close()
                srv56.close()
                shutil.rmtree(sbx["base"], ignore_errors=True)
        return "packet_and_probe"

    def case_auth_no_restart():
        srv = MockAdbdServer(mode="auth")
        sbx = make_bash_sandbox(port=srv.port, with_nc=True)
        try:
            env = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="4")
            res = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=30)
            assert res.returncode == 0, f"run auth rc={res.returncode} err={res.stderr!r}"
            assert srv.conns == 1, f"sau OK chỉ nên probe 1 lần trong 60s (got {srv.conns})"
            assert read_lines(sbx["setprop_log"]) == [], f"AUTH mà vẫn restart: {read_lines(sbx['setprop_log'])}"
            assert read_lines(sbx["adbwd_log"]) == [], "AUTH mà vẫn ghi log restart"
        finally:
            srv.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "auth_no_restart"

    def case_hang_restart_once_and_backoff():
        srv = MockAdbdServer(mode="hang")
        sbx = make_bash_sandbox(port=srv.port, with_nc=True)
        try:
            env = dict(sbx["env"], CB_WD_NAP="0.5", CB_WD_LOOPS="14")
            res = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=55)
            assert res.returncode == 0, f"run hang rc={res.returncode} err={res.stderr!r}"
            sp_lines = read_lines(sbx["setprop_log"])
            assert sp_lines == ["ctl.restart adbd"], f"HANG phải restart đúng 1 lần rồi tôn trọng giãn cách 30s (got {sp_lines}, conns={srv.conns})"
            assert srv.conns >= 3, f"cần tối thiểu 3 lần probe để kiểm chứng giãn cách (got {srv.conns})"
            log_lines = read_lines(sbx["adbwd_log"])
            assert len(log_lines) == 1 and "up=" in log_lines[0] and "192.0.2.50" not in log_lines[0], f"log restart sai: {log_lines}"
            cnt_lines = read_lines(sbx["adbwd_cnt"])
            assert cnt_lines == ["1"], f"bộ đếm restart phải là 1 (got {cnt_lines})"
        finally:
            srv.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "hang_restart_once_and_backoff"

    def case_refused_na():
        dead_port = reserve_free_port()
        sbx = make_bash_sandbox(port=dead_port, with_nc=True)
        try:
            pr = subprocess.run([BASH, sbx["script"], "probe"], env=sbx["env"], capture_output=True, text=True, timeout=15)
            assert pr.stdout.strip() == "NA", f"refused probe phải ra NA (got {pr.stdout!r})"
            env = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="3")
            r = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=30)
            assert r.returncode == 0
            assert read_lines(sbx["setprop_log"]) == [], "refused (NA) không bao giờ được restart"
        finally:
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "refused_na"

    def case_no_nc_na():
        sbx = make_bash_sandbox(port=1, with_nc=False)
        try:
            pr = subprocess.run([BASH, sbx["script"], "probe"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert pr.stdout.strip() == "NA", f"không có nc phải ra NA (got {pr.stdout!r})"
            env = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="3")
            r = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=25)
            assert r.returncode == 0
            assert read_lines(sbx["setprop_log"]) == [], "không có nc (NA) không bao giờ được restart"
        finally:
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "no_nc_na"

    def case_no_eth0_no_probe():
        srv = MockAdbdServer(mode="hang")
        sbx = make_bash_sandbox(port=srv.port, with_nc=True, eth0_ip="")
        try:
            env = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="3")
            r = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=15)
            assert r.returncode == 0
            assert srv.conns == 0 and read_lines(sbx["nc_log"]) == [], f"không có eth0 mà vẫn gọi nc (conns={srv.conns})"
            assert read_lines(sbx["setprop_log"]) == [], "không có eth0 không được restart"
        finally:
            srv.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "no_eth0_no_probe"

    def case_lock_no_overlap_and_stop():
        sbx = make_bash_sandbox(port=1, with_nc=False, eth0_ip="")
        p1 = None
        try:
            os.makedirs(sbx["lock_dir"], exist_ok=True)
            write_lf(os.path.join(sbx["lock_dir"], "pid"), "999999\n")

            env1 = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="60")
            p1 = subprocess.Popen([BASH, sbx["script"], "run"], env=env1, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            pid_file = os.path.join(sbx["lock_dir"], "pid")
            pid1 = ""
            for _ in range(40):
                lines = read_lines(pid_file)
                if lines and lines[0] != "999999":
                    pid1 = lines[0]
                    break
                time.sleep(0.1)
            assert pid1 and pid1.isdigit(), f"tiến trình 1 không lấy được khoá từ pid chết (pid={pid1!r})"

            env2 = dict(sbx["env"], CB_WD_NAP="1", CB_WD_LOOPS="60")
            t0 = time.time()
            r2 = subprocess.run([BASH, sbx["script"], "run"], env=env2, capture_output=True, text=True, timeout=10)
            dt = time.time() - t0
            assert r2.returncode == 0 and dt < 5.0, f"run lần 2 không thoát ngay (rc={r2.returncode}, dt={dt:.1f}s)"
            assert read_lines(pid_file) == [pid1], "run lần 2 đã ghi đè khoá của lần 1"
            assert p1.poll() is None, "tiến trình 1 bị chết khi chạy lần 2"

            rs = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert rs.returncode == 0
            p1.wait(timeout=8)
            assert not os.path.exists(sbx["lock_dir"]), "stop xong vẫn còn thư mục khoá"
        finally:
            if p1 is not None and p1.poll() is None:
                p1.kill()
                p1.wait(timeout=5)
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "lock_no_overlap_and_stop"

    def case_hard_stuck_backup_and_eth0_lost():
        srv55 = MockAdbdServer(mode="hang")
        p56 = reserve_free_port()
        sbx = make_bash_sandbox(port=srv55.port, port_5556=p56, with_nc=True, with_backup_stubs=True, backup_mode="auth", adbd_svc="stopped", ipt_no_w=True)
        main_p = None
        wd = None
        try:
            main_p, main_pid = spawn_fake_proc(sbx, comm="adbd", state="D (disk sleep)", with_task=True)
            attach_dstate_hook(sbx, main_pid)
            env = dict(sbx["env"], CB_WD_NAP="0.5", CB_WD_BNAP="0.5", CB_WD_BCHK55="60", CB_WD_BCHK56="30")
            wd = subprocess.Popen([BASH, sbx["script"], "run"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            bpid_file = os.path.join(sbx["lock_dir"], "bpid")
            assert wait_until(lambda: read_lines(sbx["adbwd_bcnt"]) == ["1"] and bool(read_lines(bpid_file)), timeout=38), (
                f"dự phòng không bật: log={read_lines(sbx['adbwd_log'])} setprop={read_lines(sbx['setprop_log'])} ipt={read_lines(sbx['ipt_log'])}"
            )
            bpid = read_lines(bpid_file)[0]
            assert bpid != main_pid and bpid.isdigit(), f"bpid sai: {bpid!r} vs main={main_pid}"

            # Kiểm luật iptables thêm đúng 1 lần (kể cả khi -w không được hỗ trợ), không đụng ip6tables
            rules = read_lines(sbx["ipt_rules"])
            assert len(rules) == 1 and "--dport 5555" in rules[0] and "--to-ports 5556" in rules[0], f"luật iptables sai: {rules}"
            assert read_lines(sbx["ip6t_log"]) == [], f"không được đụng ip6tables: {read_lines(sbx['ip6t_log'])}"
            assert read_lines(sbx["setsid_log"]), "phải chạy backup adbd qua setsid"

            # Cổng service.adb.tcp.port phải được trả về 5555
            assert read_lines(os.path.join(sbx["props_d"], "service.adb.tcp.port")) == ["5555"], "cổng phải trả về 5555"
            sp_lines = read_lines(sbx["setprop_log"])
            assert "service.adb.tcp.port 5556" in sp_lines and sp_lines[-1] == "service.adb.tcp.port 5555", f"setprop log sai: {sp_lines}"

            # Chẩn đoán diag_adbd đủ State/comm/wchan/6 dòng stack, không ghi IP
            logs = read_lines(sbx["adbwd_log"])
            assert any("diag=pre_kill" in ln and "State: D (disk sleep)" in ln for ln in logs), f"thiếu diag pre_kill: {logs}"
            assert any("diag=stuck" in ln and "wchan=ffs_ep0_write" in ln and "frame_6" in ln and "frame_7" not in ln for ln in logs), f"thiếu diag stuck chuẩn 6 dòng stack: {logs}"
            assert any("backup adbd on 5556" in ln for ln in logs), f"thiếu log backup adbd on 5556: {logs}"
            assert all("192.0.2.50" not in ln for ln in logs), f"không được ghi IP vào log: {logs}"

            # Đổi IP eth0 (vẫn có IP) -> giữ nguyên dự phòng
            write_lf(sbx["eth0_file"], "5: eth0: <UP> state UP\n    inet 192.0.2.99/24 scope global eth0\n")
            time.sleep(1.5)
            assert read_lines(bpid_file) == [bpid] and len(read_lines(sbx["ipt_rules"])) == 1, "đổi IP eth0 phải giữ nguyên dự phòng"

            # Mất IP eth0 -> dọn NGAY trong 1 vòng (BNAP=0.5)
            write_lf(sbx["eth0_file"], "")
            t_drop = time.time()
            assert wait_until(
                lambda: not os.path.exists(bpid_file)
                and read_lines(sbx["ipt_rules"]) == []
                and any("reason=eth0_lost" in ln for ln in read_lines(sbx["adbwd_log"])),
                timeout=6,
            ), (
                f"eth0 mất mà không dọn dự phòng: bpid={read_lines(bpid_file)} rules={read_lines(sbx['ipt_rules'])} log={read_lines(sbx['adbwd_log'])}"
            )
            assert time.time() - t_drop < 5.0, "eth0 mất phải dọn trong 1 vòng"
            assert main_p.poll() is None, "stop_backup không được giết adbd chính"

            rs = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert rs.returncode == 0
            wd.wait(timeout=8)
        finally:
            if wd is not None and wd.poll() is None:
                wd.kill()
                wd.wait(timeout=5)
            if main_p is not None and main_p.poll() is None:
                main_p.kill()
                main_p.wait(timeout=5)
            srv55.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "hard_stuck_backup_and_eth0_lost"

    def case_normal_death_no_backup():
        srv55 = MockAdbdServer(mode="hang")
        p56 = reserve_free_port()
        sbx = make_bash_sandbox(port=srv55.port, port_5556=p56, with_nc=True, with_backup_stubs=True, backup_mode="auth", adbd_svc="stopped")
        main_p = None
        try:
            # Không gắn D-state hook -> kill -9 giết được adbd bình thường
            main_p, _main_pid = spawn_fake_proc(sbx, comm="adbd", state="S (sleeping)", with_task=True)
            env = dict(sbx["env"], CB_WD_NAP="0.5", CB_WD_LOOPS="10")
            res = subprocess.run([BASH, sbx["script"], "run"], env=env, capture_output=True, text=True, timeout=45)
            assert res.returncode == 0, f"run normal death rc={res.returncode} err={res.stderr!r}"
            assert main_p.poll() is not None, "adbd thường phải chết sau kill -9"
            assert read_lines(sbx["adbwd_bcnt"]) == [], "adbd chết bình thường thì KHÔNG bật dự phòng"
            assert read_lines(sbx["setsid_log"]) == [], "adbd chết bình thường không được chạy setsid backup"
            assert read_lines(sbx["ipt_rules"]) == [], "không được thêm luật iptables"
            assert read_lines(sbx["ip6t_log"]) == [], "không được đụng ip6tables"
            sp = read_lines(sbx["setprop_log"])
            assert sp == ["ctl.restart adbd"], f"setprop phải chỉ có ctl.restart adbd (got {sp})"
            logs = read_lines(sbx["adbwd_log"])
            assert any("diag=pre_kill" in ln for ln in logs) and not any("diag=stuck" in ln for ln in logs), f"diag sai: {logs}"
        finally:
            if main_p is not None and main_p.poll() is None:
                main_p.kill()
                main_p.wait(timeout=5)
            srv55.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "normal_death_no_backup"

    def case_backup_fail_cleanup():
        srv55 = MockAdbdServer(mode="hang")
        p56 = reserve_free_port()
        sbx = make_bash_sandbox(port=srv55.port, port_5556=p56, with_nc=True, with_backup_stubs=True, backup_mode="fail")
        main_p = None
        wd = None
        try:
            main_p, main_pid = spawn_fake_proc(sbx, comm="adbd", state="D (disk sleep)", with_task=True)
            attach_dstate_hook(sbx, main_pid)
            env = dict(sbx["env"], CB_WD_NAP="0.5", CB_WD_BNAP="0.5")
            wd = subprocess.Popen([BASH, sbx["script"], "run"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            assert wait_until(lambda: any("backup fail" in ln for ln in read_lines(sbx["adbwd_log"])), timeout=45), (
                f"không ghi log backup fail: {read_lines(sbx['adbwd_log'])}"
            )
            assert not os.path.exists(os.path.join(sbx["lock_dir"], "bpid")), "dự phòng hỏng phải xoá bpid"
            assert read_lines(sbx["ipt_rules"]) == [], "dự phòng hỏng không được để lại luật iptables"
            assert read_lines(sbx["ip6t_log"]) == [], "không được đụng ip6tables"
            assert read_lines(os.path.join(sbx["props_d"], "service.adb.tcp.port")) == ["5555"], "dự phòng hỏng vẫn phải trả cổng về 5555"
            assert read_lines(sbx["adbwd_bcnt"]) == [], "dự phòng hỏng không tăng adbwd.bcnt"

            rs = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert rs.returncode == 0
            wd.wait(timeout=8)
        finally:
            if wd is not None and wd.poll() is None:
                wd.kill()
                wd.wait(timeout=5)
            if main_p is not None and main_p.poll() is None:
                main_p.kill()
                main_p.wait(timeout=5)
            srv55.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "backup_fail_cleanup"

    def case_5555_recovers_cleanup():
        srv55 = MockAdbdServer(mode="hang")
        p56 = reserve_free_port()
        sbx = make_bash_sandbox(port=srv55.port, port_5556=p56, with_nc=True, with_backup_stubs=True, backup_mode="auth")
        main_p = None
        wd = None
        try:
            main_p, main_pid = spawn_fake_proc(sbx, comm="adbd", state="D (disk sleep)", with_task=True)
            attach_dstate_hook(sbx, main_pid)
            env = dict(sbx["env"], CB_WD_NAP="0.5", CB_WD_BNAP="0.5", CB_WD_BCHK55="1", CB_WD_BCHK56="30")
            wd = subprocess.Popen([BASH, sbx["script"], "run"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            bpid_file = os.path.join(sbx["lock_dir"], "bpid")
            assert wait_until(lambda: read_lines(sbx["adbwd_bcnt"]) == ["1"] and bool(read_lines(bpid_file)), timeout=38), (
                f"dự phòng không bật: {read_lines(sbx['adbwd_log'])}"
            )
            # Cổng 5555 sống lại -> phải tự dọn dự phòng
            srv55.mode = "auth"
            assert wait_until(lambda: any("reason=main_5555_ok" in ln for ln in read_lines(sbx["adbwd_log"])), timeout=15), (
                f"5555 OK lại mà không dọn dự phòng: {read_lines(sbx['adbwd_log'])}"
            )
            assert not os.path.exists(bpid_file), "5555 OK lại phải xoá bpid"
            assert read_lines(sbx["ipt_rules"]) == [], "5555 OK lại phải xoá luật iptables"
            assert read_lines(os.path.join(sbx["props_d"], "service.adb.tcp.port")) == ["5555"], "cổng phải là 5555"
            assert main_p.poll() is None, "không được giết adbd chính"

            rs = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert rs.returncode == 0
            wd.wait(timeout=8)
        finally:
            if wd is not None and wd.poll() is None:
                wd.kill()
                wd.wait(timeout=5)
            if main_p is not None and main_p.poll() is None:
                main_p.kill()
                main_p.wait(timeout=5)
            srv55.close()
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "5555_recovers_cleanup"

    def case_only_kills_bpid_and_stop_idempotent():
        sbx = make_bash_sandbox(port=1, port_5556=1, with_nc=False, with_backup_stubs=True)
        other_adbd = None
        backup_adbd = None
        non_adbd = None
        try:
            other_adbd, _other_pid = spawn_fake_proc(sbx, comm="adbd", state="S (sleeping)", with_task=False)
            backup_adbd, backup_pid = spawn_fake_proc(sbx, comm="adbd", state="S (sleeping)", with_task=False)
            non_adbd, non_pid = spawn_fake_proc(sbx, comm="sh", state="S (sleeping)", with_task=False)

            os.makedirs(sbx["lock_dir"], exist_ok=True)
            write_lf(os.path.join(sbx["lock_dir"], "bpid"), backup_pid + "\n")
            write_lf(sbx["ipt_rules"], "-t nat PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556\n")
            write_lf(os.path.join(sbx["props_d"], "service.adb.tcp.port"), "5556\n")

            # stop lần 1: giết đúng backup_pid, KHÔNG giết other_adbd, xoá luật, trả cổng 5555
            rs = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=12)
            assert rs.returncode == 0
            backup_adbd.wait(timeout=5)
            assert other_adbd.poll() is None, "stop_backup TUYỆT ĐỐI không được giết adbd khác"
            assert read_lines(sbx["ipt_rules"]) == [], "stop phải xoá luật iptables"
            assert read_lines(os.path.join(sbx["props_d"], "service.adb.tcp.port")) == ["5555"], "stop phải trả cổng 5555"
            assert read_lines(sbx["ip6t_log"]) == [], "không được đụng ip6tables"

            # bpid trỏ vào tiến trình không phải comm=adbd -> KHÔNG giết
            os.makedirs(sbx["lock_dir"], exist_ok=True)
            write_lf(os.path.join(sbx["lock_dir"], "bpid"), non_pid + "\n")
            rs2 = subprocess.run([BASH, sbx["script"], "stop"], env=sbx["env"], capture_output=True, text=True, timeout=10)
            assert rs2.returncode == 0
            assert non_adbd.poll() is None, "stop_backup không được giết tiến trình comm != adbd"
            assert other_adbd.poll() is None, "gọi stop lần 2 vẫn an toàn"
        finally:
            for proc in (other_adbd, backup_adbd, non_adbd):
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
            shutil.rmtree(sbx["base"], ignore_errors=True)
        return "only_kills_bpid_and_stop_idempotent"

    cases = [
        case_packet_and_probe,
        case_auth_no_restart,
        case_hang_restart_once_and_backoff,
        case_refused_na,
        case_no_nc_na,
        case_no_eth0_no_probe,
        case_lock_no_overlap_and_stop,
        case_hard_stuck_backup_and_eth0_lost,
        case_normal_death_no_backup,
        case_backup_fail_cleanup,
        case_5555_recovers_cleanup,
        case_only_kills_bpid_and_stop_idempotent,
    ]
    t_start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(cases)) as ex:
        futs = {ex.submit(fn): fn.__name__ for fn in cases}
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            try:
                fut.result()
                ok(True, f"bash case {name}")
            except Exception as e:
                ok(False, f"bash case {name} hỏng: {e}")
    elapsed = time.time() - t_start
    ok(elapsed < 75, f"bộ bash test quá chậm: {elapsed:.1f}s")

ok('kill -9 "$op"' in W.SCRIPT and W.SCRIPT.count("restart_adbd") == 2, "adbd đứng hẳn không chết theo ctl.restart → phải buộc tắt tiến trình cũ (thử thật 21/12)")
ok('[ -n "$(pidof adbd 2>/dev/null)" ]' in W.SCRIPT, "bo đã root bị che init.svc.adbd=stopped → phải dựa vào tiến trình adbd thật (21/12r6)")
print(f"OK test_2112r4_adbwd: {n} phép kiểm")
