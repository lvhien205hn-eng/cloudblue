# -*- coding: utf-8 -*-
"""21/12r1 · #392 #34: bo trong Box không có tấm nền → thiếu nhịp quét → chạm trễ. Kiểm realvsync.py bằng máy giả (không cần điện thoại)."""
import os, re, sys, json, threading, time, tempfile, types, urllib.parse
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "realphone"))
import realvsync as V
n = 0
def ok(c, m):
    global n
    if not c: print("✗", m); sys.exit(1)
    n += 1

b = V.payload(); ok(b[:4] == b"\x7fELF" and b[18] == 183, "chương trình phải là ELF arm64")
ok(f"cb_vsync {V.VSYNC_VER} " in V.SCRIPT and "\r" not in V.SCRIPT, "tệp khởi động đúng bản, xuống dòng LF")
ok(V.SCRIPT.replace("\r", "") == open(os.path.join(R, "realphone", "cbvsync", "cb_vsync.sh"), encoding="utf-8").read().replace("\r", ""), "SCRIPT khớp nguồn")

def out(root=1, lcd="-1", node=1, sha=V.BIN_SHA, scr=1, placed=1, old=0, run="123", mnt=1, per="16666667", fk=0, boot=1, up=900, ba="stopped"):
    return "\r\n".join(x for x in ("CBV_ROOT" if root else "", f"lcdtype={lcd}" if lcd is not None else "", "/sys/devices/platform/16030000.decon_f/vsync" if node else "",
        f"SHA={sha}", f"SCR={scr}", V.BOOT if placed else "", V.OLD if old else "", f"RUN={run}", f"MNT={mnt}", f"UP={up}", f"BA={ba}", f"BOOT={boot}", "HWC=[init.svc.vendor.hwcomposer-2-2]: [running]", f"mPeriod: {per} ns (x fps)" if per else "", str(fk)) if x)
new = dict(sha="", scr=0, placed=0, run="", mnt=0)
st = V.parse_status(out()); ok(st["files_ok"] and st["running"] and st["mounted"] and not st["stalled"] and st["hwc"] == "vendor.hwcomposer-2-2", "đọc đủ trạng thái")
ok(V.parse_status(out(per="0"))["stalled"] and V.parse_status(out(per="", fk=5))["stalled"] and not V.parse_status(out(per="", fk=0))["stalled"], "nhận ra máy đói nhịp")
for kw, w in ((dict(), True), (dict(root=0), False), (dict(lcd="7900800"), False), (dict(lcd=None), False), (dict(node=0), False), (dict(lcd="la"), False)):
    ok(V.need(V.parse_status(out(**kw))) is w, f"cần đụng máy? {kw}")
ok(V.need(V.parse_status("")) is False, "không đọc được gì → không đụng")

class May:
    """Máy giả: đếm lệnh; làm mới hiển thị xong thì có nhịp (nếu nhan=True)."""
    def __init__(s, nhan=True, loi_chep=False, **kw): s.kw, s.nhan, s.loi, s.cmd, s.pushed = kw, nhan, loi_chep, [], []
    def sh(s, c, t=0):
        if c == V._ST_CMD: return 0, out(**s.kw)
        s.cmd.append(c)
        if "CBV_PUT" in c: s.kw.update(sha=V.BIN_SHA, scr=1, placed=1); return 0, "CBV_PUT"
        if c.startswith(f"su -c 'rm -f {V.OLD}"): s.kw.update(old=0)
        if f"setsid sh {V.BOOT}" in c:
            s.kw.update(run="9", mnt=1)
            if s.nhan: s.kw.update(per="16666667")
        return 0, ""
    def push(s, a, b): s.pushed.append(b); return (1 if s.loi else 0), "", ""
    def run(s, live): return V.ensure(s.sh, s.push, live=live, log=lambda m: None, sleep=lambda x: None)
    def lam_moi(s): return any("setsid sh" in c for c in s.cmd)

m = May(per="0", **new); r = m.run(True); ok(r["ok"] and r["state"] == "da_bat" and len(m.pushed) == 2 and m.lam_moi(), "máy mới: cài + bật ngay")
m.cmd.clear(); r = m.run(True); ok(r["state"] == "muot" and not m.cmd, "chạy lại: không làm gì thêm")
m = May(per="0", **new); r = m.run(False); ok(r["state"] == "cho_lan_bat_may_sau" and m.pushed and not m.lam_moi(), "máy đang có khách: KHÔNG làm mới hiển thị")
m = May(per="16666667", **new); r = m.run(True); ok(r["state"] == "dang_muot" and not m.pushed and not m.cmd, "ROM Box đã có nhịp: để yên")
m = May(per="0", lcd="7900800", **new); r = m.run(True); ok(r["state"] == "khong_can" and not m.cmd, "máy có tấm nền: không đụng")
m = May(per="16666667", sha="cu", scr=0); r = m.run(True); ok(r["state"] == "muot" and len(m.pushed) == 2 and not m.lam_moi(), "bản cũ: thay tệp, không làm mới")
m = May(per="16666667", sha="cu", scr=0, placed=0, old=1); r = m.run(False); ok(r["state"] == "muot" and V.OLD in m.cmd[0] and "rm -f" in m.cmd[0] and len(m.pushed) == 2 and not m.lam_moi(), "bản thử cũ: xoá tệp lúc khởi động ĐẦU TIÊN rồi thay")
m = May(per="0", lcd="7900800", old=1, **new); m.run(True); ok(V.OLD in m.cmd[0] and not m.pushed, "máy có tấm nền mà còn tệp cũ: chỉ xoá tệp cũ")
ok("post-fs-data.d" not in V.BOOT and "/service.d/" in V.BOOT, "không bao giờ chạy lúc khởi động")
ok(V.SCRIPT.index("boot_completed") < V.SCRIPT.index("-mount"), "chờ máy bật xong rồi mới gắn")
m = May(per="0", loi_chep=True, **new); r = m.run(True); ok(not r["ok"] and r["state"] == "loi_chep" and not m.cmd, "chép lỗi: dừng")
m = May(per="0", nhan=False, **new); r = m.run(True); ok(not r["ok"] and r["state"] == "chua_nhan_nhip", "không nhận nhịp: báo lại")
ok(not any(re.search(r"\breboot\b", c) for c in m.cmd), "không bao giờ khởi động lại máy")

# ── 21/12r1: đọc được mới tính, mất kết nối không phải hỏng, gỡ sạch
ok(V.parse_status(out())["lcd"] == "-1" and V.parse_status(out())["period"] == 16666667 and V.parse_status(out(per=""))["period"] is None and V.parse_status(out(up=33))["uptime"] == 33, "đọc thêm lcd / mPeriod / giờ bật")
m = May(per="0", **new); m.sh = lambda c, t=0: (1, "error: device offline"); r = V.ensure(m.sh, m.push, live=True, log=lambda x: None, sleep=lambda x: None)
ok(not r["ok"] and r["state"] == "loi_adb" and not m.pushed, "ADB lỗi: không làm gì, không tính hỏng")
m = May(per="", **new); r = m.run(True); ok(r["state"] == "cho_lan_bat_may_sau" and not m.pushed, "không đọc được mPeriod: chờ, không đoán")
m = May(per="0", up=60); r = m.run(True); ok(r["state"] == "cho_lan_bat_may_sau" and not m.lam_moi(), "vừa bật máy: để tệp service.d tự làm, không chạy chồng")
m = May(per="0", ba="running", **new); r = m.run(True); ok(r["state"] == "cho_lan_bat_may_sau" and not m.lam_moi(), "Android đang dựng màn: chưa làm")
m = May(per="0", **new); r = m.run(lambda: False); ok(r["state"] == "cho_lan_bat_may_sau" and not m.lam_moi(), "vừa có khách ngay trước lúc làm: thôi")
class Doi(May):
    """Sau khi làm mới: k lần đọc đầu không có mPeriod (phần hiển thị đang dựng), rồi ra kết quả `sau`."""
    def __init__(s, k, sau, **kw): super().__init__(nhan=False, **kw); s.k, s.sau, s.doc = k, sau, 0
    def sh(s, c, t=0):
        if c == V._ST_CMD and s.lam_moi():
            s.doc += 1
            if s.doc <= s.k: return 0, out(**dict(s.kw, per=""))
            if s.sau is None: return 1, "error: device not found"
            s.kw.update(s.sau)
        return super().sh(c, t)
m = Doi(4, dict(per="16666667"), per="0", **new); r = m.run(True); ok(r["state"] == "da_bat" and m.doc == 5, "chưa đọc được mPeriod thì KHÔNG báo xong oan")
m = Doi(2, dict(per="16666667", ba="running"), per="0", **new); r = m.run(True); ok(r["state"] == "chua_nhan_nhip", "màn hình Android chưa lên lại: chưa tính đạt")
m = Doi(2, None, per="0", **new); r = m.run(True); ok(r["state"] == "mat_ket_noi" and not r["ok"], "mất kết nối giữa chừng: báo mất kết nối, không phải hỏng")
g = []; ok(V.undo(lambda c, t=0: (g.append(c), (0, "CBV_GO"))[1]) is True and V.undo(lambda c, t=0: (0, "")) is False, "gỡ: chỉ báo xong khi máy xác nhận")
ok(V.BOOT in g[0] and V.BIN in g[0] and "umount -l" in g[0] and "pkill -f" not in g[0] and "pidof cbvsync" in g[0] and "nsenter -t 1 -m" in g[0], "gỡ đủ tệp + chương trình + chỗ gắn, không tự giết lệnh gỡ")
ok(g[0].count("'") == 2, "lệnh gỡ nằm gọn trong 1 cặp nháy đơn của su -c")

rd = lambda *p: open(os.path.join(R, *p), encoding="utf-8").read()
d, s, w = rd("realphone", "real_daemon.py"), rd("realphone", "sua-may-that.py"), rd("windows", "bang-may-that.pyw")
ok(d.count("real_vsync_fix(d, sr)") == 3 and "real_vsync_due(sr):" in d and 'info["vsync"] = dict(_vsm)' in d, "máy chủ gọi đủ 2 chỗ + giữ kết quả trong info")
code = d[d.index("REAL_VSYNC_F = os.path.join("):d.index("_REAL_ADM = {}")]

def may_chu(kq, khach=(), ver=None, home=None):
    """Dựng phần nhịp quét của real_daemon với web giả + realvsync giả: kq[serial] = kết quả ensure."""
    H = home or tempfile.mkdtemp(); os.makedirs(os.path.join(H, "logs"), exist_ok=True)
    G = dict(os=os, json=json, time=time, threading=threading, urllib=__import__("urllib.parse"), HOME=H, REAL_VSYNC=True, NODE_ID="winX", _rl={}, adb=[], bao=[], goi=[], go=[], ghi=[])
    G["now"] = lambda: types.SimpleNamespace(isoformat=lambda: "2026-12-21T09:00:00")
    G["notify"] = G["bao"].append; G["real_adb"] = lambda sr, *a, **k: (G["adb"].append((sr, a)), (0, "", ""))[1]
    G["sb"] = lambda me, q, *a: ([{"info": '{"gsf":"giu"}'}] if q.endswith("select=info") else [{"status": "rented" if q.split("id=eq.")[1].split("&")[0] in khach else "ready", "phone_id": 9 if q.split("id=eq.")[1].split("&")[0] in khach else None}])
    G["_real_set"] = lambda i, body, *a: G["ghi"].append((i, body)); G["print"] = lambda *a, **k: None
    F = types.ModuleType("realvsync"); F.VSYNC_VER = ver or V.VSYNC_VER; F.tail = lambda sh: "log"; F.undo = lambda sh: (G["go"].append(1), True)[1]
    def ens(sh, push, live, log): G["goi"].append(G["dang"]); r = kq[G["dang"]]; return r(G) if callable(r) else r
    F.ensure = ens; G["F"] = F; exec(code, G); return G
def chay(G, sr, st="ready", ph=None):
    G["dang"] = sr; old = sys.modules["realvsync"]; sys.modules["realvsync"] = G["F"]
    try: return G["real_vsync_fix"]({"id": sr, "status": st, "phone_id": ph}, sr)
    finally: sys.modules["realvsync"] = old
tot = {"ok": True, "state": "da_bat", "st": {"lcd": "-1"}}; hong = {"ok": False, "state": "chua_nhan_nhip", "st": {}}

G = may_chu({"a": tot}); ok(chay(G, "a", "rented", 5) is None and chay(G, "a", "rented") is None and chay(G, "a", "ready", 5) is None and not G["adb"] and not G["goi"], "máy đang thuê: không nhận lệnh nào")
G = may_chu({"a": tot}, khach=("a",)); ok(chay(G, "a")["state"] == "co_khach" and not G["adb"] and not G["goi"], "vừa có khách trên web: thôi")
gate = may_chu({})["vs_gate"]
ok(gate({}, [], "a", 0) == "di" and gate({}, ["b"], "a", 0) == "cho", "chưa bo nào đạt: chỉ 1 bo / lúc")
ok(gate({"ok": {"x": 1}}, ["b", "c", "d"], "a", 0) == "di" and gate({"ok": {"x": 1}}, ["b", "c", "d", "e"], "a", 0) == "cho", "có bo đạt: tối đa 4 bo / lúc")
b2 = {"b": {"ts": 0, "n": 1}, "c": {"ts": 0, "n": 1}}
ok(gate({"bad": b2}, [], "a", 9e9) == "dung" and gate({"bad": b2, "ok": {"x": 1}}, [], "a", 9e9) == "di", "2 bo hỏng, chưa bo nào đạt: cầu dao")
ok(gate({"bad": {"a": {"ts": 100, "n": 1}}}, [], "a", 200) == "hong" and gate({"bad": {"a": {"ts": 100, "n": 1}}}, [], "a", 100 + 6 * 3600) == "di" and gate({"bad": {"a": {"ts": 0, "n": 3}}}, [], "a", 9e9) == "hong", "bo hỏng: nghỉ 6 giờ, quá 3 lần thì thôi")

def kiem_cho(G):                                                      # đang làm bo a thì bo b phải chờ
    G["phu"] = G["real_vsync_fix"]({"id": "b", "status": "ready", "phone_id": None}, "b"); return tot
G = may_chu({"a": kiem_cho, "b": tot}); r = chay(G, "a")
ok(r["state"] == "da_bat" and G["phu"] == {"state": "cho"} and G["goi"] == ["a"] and 0 < G["_vs"]["due"]["b"] - time.time() <= 60, "bo thứ 2 chờ bo thử xong, 60 giây sau xem lại")
ok(chay(G, "b")["state"] == "da_bat" and not G["_vs"]["live"], "bo thử đạt → làm tiếp, trả chỗ")
inf = json.loads(G["ghi"][0][1]["info"]); ok(inf["gsf"] == "giu" and inf["vsync"]["state"] == "da_bat" and inf["vsync"]["lcd"] == "-1", "ghi kết quả lên web, giữ khoá khác")
n_ghi = len(G["ghi"]); chay(G, "a"); ok(len(G["ghi"]) == n_ghi, "kết quả không đổi: không ghi lại web")
so = json.load(open(G["REAL_VSYNC_F"], encoding="utf-8")); ok(set(so["ok"]) == {"a", "b"} and so["ver"] == V.VSYNC_VER, "sổ còn sau khi máy chủ bật lại")

G = may_chu({"a": hong, "b": hong, "c": tot}); chay(G, "a"); chay(G, "b"); r = chay(G, "c"); chay(G, "c")
ok(r == {"state": "dung"} and G["goi"] == ["a", "b"] and len(G["go"]) == 2 and len(G["bao"]) == 1, "2 bo hỏng: gỡ cả 2, dừng, báo đúng 1 lần")
G2 = may_chu({"c": tot}, ver="ban-moi", home=G["HOME"]); ok(chay(G2, "c")["state"] == "da_bat", "có bản mới: làm lại từ đầu")
G = may_chu({k: {"ok": False, "state": s_, "st": {}} for k, s_ in (("a", "loi_adb"), ("b", "mat_ket_noi"), ("c", "loi_chep"))})
for k in "abc": chay(G, k)
ok(not G["go"] and not G["_vs_load"](V.VSYNC_VER)["bad"] and all(500 < G["_vs"]["due"][k] - time.time() <= 600 for k in "abc"), "lỗi ADB / mất kết nối: không tính hỏng, 10 phút sau thử lại")
G = may_chu({"a": lambda G: 1 / 0}); ok(chay(G, "a") is None and not G["_vs"]["live"], "lỗi lạ: không ném ra vòng lặp, trả chỗ")
ok("reboot" not in code, "phần máy chủ không khởi động lại bo")
ok('"realphone/realvsync.py"' in s and f'VSYNC_VER = "{V.VSYNC_VER}"' in s and '"realvsync.py": "realphone.py"' in s and '"def undo("' in s and '"realphone/realvsync.py"' in w, "bộ cập nhật có tệp mới")
print(f"OK test_1912e_nhipquet: {n} phép kiểm")
