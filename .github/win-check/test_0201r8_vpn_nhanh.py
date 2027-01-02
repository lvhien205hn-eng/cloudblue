# -*- coding: utf-8 -*-
"""02/01r8 · #184 #183 #185 — « Thay đổi IP máy » mở là dùng được ngay. Chạy cbvpn.exe THẬT ở cổng thử riêng (32098 / 32099), không nối máy VPN nào:
tải hỏng thử lại nhanh · nâng bản mà bản cũ vẫn chạy tới phút chót · file .exe đang chạy / bị giữ · tiến trình treo · nhớ danh sách nước · tên trung tính.
python -X utf8 .github/win-check/test_0201r8_vpn_nhanh.py"""
import ctypes
import hashlib
import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
os.environ["VPN_LUON"] = "0"                         # bài thử không tự nối sẵn máy VPN nào
import cbvpnctl as C  # noqa: E402

OK, BAD = [0, 0], []


def ck(ten, dung, them=""):
    OK[1] += 1
    if dung:
        OK[0] += 1
        print("  ✓", ten, ("· " + str(them)) if them != "" else "", flush=True)
    else:
        BAD.append(ten)
        print("  ✗", ten, "→", str(them)[:500], flush=True)


def doc(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


print("1. Tên trung tính (#183)")
ck("XT ↔ XR", C.ma_vao("xt") == "XR" and C.ma_vao("JP") == "JP" and C.ma_ra("XR") == "XT" and C.ma_ra("XA") == "XA" and C.ma_ra("") == "")
ck("câu lỗi của « IP tốt nhất »", C.cau_loi({"ok": False, "ma": "het_may"}, cc="XR") == "Chưa tìm được IP phù hợp, thử lại sau ít phút.")
ck("bỏ trường nội bộ khỏi danh sách nước", C._nuoc_sach([{"cc": "JP", "rbx": True, "vpn": 3}, 5]) == [{"cc": "JP", "vpn": 3}])
RX_TEN = re.compile(r"web Roblox|VD Roblox|Roblox VN\b|thêm Roblox \(")
for rel in ("cpapi.py", "realphone/real_api.py", "windows/phonectl.py", "windows/realtools.py", "windows/cbvpnctl.py"):
    con = [f"{i}: {l.strip()[:120]}" for i, l in enumerate(doc(rel).splitlines(), 1)
           if RX_TEN.search(l) and not l.lstrip().startswith("#") and not re.search(r"#[^\"]*Roblox", l)]
    ck(f"{rel}: câu gửi cho khách không còn tên game", not con, con)
for rel in ("cpapi.py", "realphone/real_api.py"):
    s = doc(rel)
    ck(f"{rel}: công cụ đang tắt vẫn trả danh sách đã nhớ", "co_nho(HOME)" in s and "ma_vao(" in s)
ck("hai máy chủ đều báo tình trạng lên admin", '"vpn": vpn_info()' in doc("cloudphoned.py") and '"vpn": vpn_info()' in doc("realphone/real_daemon.py"))
ck("luật tường lửa gắn đúng đường dẫn cbvpn.exe", 'os.path.join(home, "vpn", "cbvpn.exe")' in doc("realphone/real_api.py") and 'os.path.join(home, "cbvpn.exe")' not in doc("realphone/real_api.py"))

print("2. Nghỉ sau khi tải hỏng")
vd0 = tempfile.mkdtemp(prefix="cb_vpnr8a_")
ck("bậc nghỉ 10 → 300 giây", C._FAIL_COOL_BAC[0] == 10 and max(C._FAIL_COOL_BAC) == 300)
C._fail_cool_mark(vd0, "a.exe", vi="thu"); d = C._doc_tai_loi(vd0)["a.exe"]
ck("lần 1 nghỉ 10 giây, ghi lý do", C._fail_cool_active(vd0, "a.exe") and d["n"] == 1 and d["vi"] == "thu")
with open(os.path.join(vd0, "tai_loi.json"), "w", encoding="utf-8") as f:
    json.dump({"a.exe": {"t": time.time() - 11, "n": 1}, "b.exe": time.time() - 11, "c.exe": {"t": time.time() - 11, "n": 2}, "d.exe": {"t": "x"}}, f)
ck("quá 10 giây thử lại được (kể cả file của bản cũ)", not C._fail_cool_active(vd0, "a.exe") and not C._fail_cool_active(vd0, "b.exe"))
ck("hỏng 2 lần liền thì nghỉ 20 giây; số liệu lạ thì bỏ qua", C._fail_cool_active(vd0, "c.exe") and not C._fail_cool_active(vd0, "d.exe"))
C._fail_cool_mark(vd0, "a.exe", ok=True)
ck("tải được thì xoá mốc", "a.exe" not in C._doc_tai_loi(vd0))
shutil.rmtree(vd0, ignore_errors=True)

print("2b. File khoá")
vd1 = tempfile.mkdtemp(prefix="cb_vpnr8b_")
lf1 = C._san_sang_lock_acquire(vd1, wait_s=1)
doc_khoa = [True]
def _doc_mai():                                      # 3 nơi khác liên tục đọc file khoá (Windows không cho xoá đúng lúc đó)
    while doc_khoa[0]:
        try:
            with open(lf1, encoding="utf-8") as f: f.read(); time.sleep(0.03)
        except OSError: pass
        time.sleep(0.02)
for _ in range(3): threading.Thread(target=_doc_mai, daemon=True).start()
time.sleep(0.2); t0 = time.time()
C._san_sang_lock_release(lf1); lf3 = C._san_sang_lock_acquire(vd1, wait_s=10); t1 = time.time() - t0; doc_khoa[0] = False; time.sleep(0.1)
ck("nhả khoá rồi nơi khác lấy được ngay, kể cả khi file khoá đang bị đọc liên tục", lf3 and t1 < 5, f"{t1:.1f} giây")
C._san_sang_lock_release(lf3)
with open(lf1, "w", encoding="utf-8") as f: f.write(f"{time.time()} 999999999\n")
os.utime(lf1, (time.time() - 3, time.time() - 3))
t0 = time.time(); lf2 = C._san_sang_lock_acquire(vd1, wait_s=5)
ck("nơi giữ khoá đã chết → lấy được ngay, không chờ 90 giây", os.name != "nt" or (lf2 and time.time() - t0 < 2), f"{time.time() - t0:.1f} giây")
C._san_sang_lock_release(lf2)
with open(lf1, "w", encoding="utf-8") as f: f.write(f"{time.time()}\n")
ck("khoá còn hạn của bản cũ (không ghi số tiến trình) → vẫn tôn trọng", C._san_sang_lock_acquire(vd1, wait_s=0.3) is None)
shutil.rmtree(vd1, ignore_errors=True)

if os.name != "nt" or not os.path.isfile(os.path.join(ROOT, "windows", "cbvpn.exe")):
    print("(không phải Windows → bỏ qua phần chạy cbvpn.exe thật)")
else:
    print("3. Chạy cbvpn.exe thật")
    C.CONG_SOCKS, C.CONG_API = 32099, 32098
    C._FAIL_COOL_BAC = (1, 2, 4)
    home = tempfile.mkdtemp(prefix="cb_vpnr8_")
    vd = os.path.join(home, "vpn")
    GOC = open(os.path.join(ROOT, "windows", "cbvpn.exe"), "rb").read()
    TOR = open(os.path.join(ROOT, "windows", "cbtor.zip"), "rb").read()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    kho = {"cbvpn.exe": GOC, "cbtor.zip": TOR, "hong": False, "cham": 0.0, "lan": 0}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            kho["lan"] += 1
            fn = self.path.split("?")[0].rsplit("/", 1)[-1]
            if kho["hong"] or fn not in kho:
                self.send_error(503); return
            time.sleep(kho["cham"])
            b = kho[fn]
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write(f"REPO_API=http://127.0.0.1:{srv.server_address[1]}\nREPO_RAW=http://127.0.0.1:{srv.server_address[1]}\n")
    C.CBVPN_FILE, C.CBTOR_FILE = ("cbvpn.exe", sha(GOC)), ("cbtor.zip", sha(TOR))
    VER0 = C.VPN_VER
    tt = lambda: C.goi(home, "GET", "/tt", timeout=3)
    exe = os.path.join(vd, "cbvpn.exe")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    giu = lambda fp: k32.CreateFileW(fp, 0x80000000, 1, None, 3, 0, None)      # mở đọc, KHÔNG cho đổi tên / xoá (kiểu phần mềm diệt virus giữ file)

    class Do:
        """Đo khoảng trống dài nhất công cụ không trả lời (hỏi 20 lần / giây)."""
        def __enter__(self):
            self.dai, self.dung = 0.0, False
            def chay():
                cuoi = time.time()
                while not self.dung:
                    if C._cong_mo("127.0.0.1:32098", 0.3):
                        cuoi = time.time()
                    self.dai = max(self.dai, time.time() - cuoi)
                    time.sleep(0.05)
            self.t = threading.Thread(target=chay, daemon=True); self.t.start()
            return self
        def __exit__(self, *a):
            self.dung = True; self.t.join(3)

    def nang(nhan):
        """Đổi bản ghim sang 1 file khác mã SHA-256 (thêm vài byte cuối .exe) và ép phải khởi động lại."""
        kho["cbvpn.exe"] = GOC + nhan.encode()
        C.CBVPN_FILE = ("cbvpn.exe", sha(kho["cbvpn.exe"])); C.VPN_VER = "ep-doi"

    try:
        kho["hong"] = True
        t0 = time.time(); r = C.san_sang(home, cho=20); t1 = time.time() - t0
        ck("GitHub hỏng → báo ngay, không bắt chờ", r[0] is False and t1 < 5 and "HTTP 503" in str(C._doc_tai_loi(vd)), f"{t1:.1f} giây · {r[1]}")
        kho["hong"] = False; time.sleep(1.1)
        t0 = time.time(); r = C.san_sang(home, cho=30); t1 = time.time() - t0
        p1 = tt().get("pid")
        ck("GitHub chạy lại → lần thử kế tiếp lên luôn", r[0] and p1 and t1 < 15, f"{t1:.1f} giây")
        ds = []
        for _ in range(60):
            ds = C.trang(home, "may_thu").get("nuoc") or []
            if len(ds) >= 3: break
            time.sleep(0.5)
        ck("có danh sách nước, mã gửi cho khách là XT", len(ds) >= 3 and not any("rbx" in x for x in ds) and "XR" not in C.trang(home, "may_thu")["chon_nhanh"], f"{len(ds)} nước")
        C._nho_t.clear(); C.trang(home, "may_thu")
        ck("đã nhớ danh sách vào máy chủ", C.co_nho(home))
        kh = C.kham(home, cu=0)
        ck("báo tình trạng cho admin", kh["chay"] and kh["nuoc"] >= 3 and "thieu" not in kh and not any(x in json.dumps(kh) for x in (":32", "khoa")), kh)

        nang("-ban2"); kho["cham"] = 3.0
        with Do() as d:
            t0 = time.time(); r = C.san_sang(home, cho=40); t1 = time.time() - t0; time.sleep(0.3)
        p2 = tt().get("pid")
        ck("nâng bản khi đang chạy: tải chậm mà công cụ vẫn sống", r[0] and p2 and p2 != p1 and C._fsha256(exe) == C.CBVPN_FILE[1], f"cả lượt {t1:.1f} giây, gián đoạn {d.dai:.1f} giây")
        ck("gián đoạn lúc nâng bản dưới 4 giây", d.dai < 4, f"{d.dai:.2f}")
        ck("dọn file bản cũ", not [x for x in os.listdir(vd) if ".cu-" in x or x.endswith((".moi", ".tmp"))], os.listdir(vd))
        kho["cham"] = 0.0

        nang("-ban3"); h = giu(exe)
        threading.Timer(2.0, lambda: k32.CloseHandle(h)).start()
        r = C.san_sang(home, cho=40); p3 = tt().get("pid")
        ck("file bị giữ 2 giây → chờ rồi thay được", r[0] and p3 and p3 != p2 and C._fsha256(exe) == C.CBVPN_FILE[1])

        nang("-ban4"); h = giu(exe)
        with Do() as d:
            t0 = time.time(); r = C.san_sang(home, cho=20); t1 = time.time() - t0
        ck("file bị giữ mãi → bản đang chạy vẫn phục vụ, không gián đoạn", r[0] and tt().get("pid") == p3 and d.dai < 1, f"{t1:.1f} giây · gián đoạn {d.dai:.2f}")
        t0 = time.time(); r = C.san_sang(home, cho=20); t1 = time.time() - t0
        ck("khách bấm ngay sau đó không phải chờ thử lại", r[0] and t1 < 1, f"{t1:.2f} giây")
        ck("ghi lý do cho admin", "bi giu" in json.dumps(C.kham(home, cu=0).get("loi") or {}), C.kham(home, cu=0))
        k32.CloseHandle(h); time.sleep(1.1)
        r = C.san_sang(home, cho=20); p4 = tt().get("pid")
        ck("hết bị giữ → lần canh sau tự thay", r[0] and p4 != p3 and C._fsha256(exe) == C.CBVPN_FILE[1] and "loi" not in C.kham(home, cu=0), C.kham(home, cu=0))

        nang("-ban5"); kho["hong"] = True
        r = C.san_sang(home, cho=10)
        ck("có bản mới mà GitHub hỏng → dùng tiếp bản đang chạy", r[0] and tt().get("pid") == p4)
        kho["hong"] = False; time.sleep(1.1); C.san_sang(home, cho=20); C.VPN_VER = VER0
        p5 = tt().get("pid")

        nt = ctypes.WinDLL("ntdll"); nt.NtSuspendProcess.argtypes = [ctypes.c_void_p]
        k32.OpenProcess.restype = ctypes.c_void_p
        hp = k32.OpenProcess(0x0800, 0, int(p5)); nt.NtSuspendProcess(hp); k32.CloseHandle(ctypes.c_void_p(hp))
        t0 = time.time(); r = C.san_sang(home, cho=25); t1 = time.time() - t0; p6 = tt().get("pid")
        ck("tiến trình treo hẳn → tự tắt và bật lại", r[0] and p6 and p6 != p5, f"{t1:.1f} giây")

        nt.NtResumeProcess.argtypes = [ctypes.c_void_p]
        hp = ctypes.c_void_p(k32.OpenProcess(0x0800, 0, int(p6))); nt.NtSuspendProcess(hp)
        threading.Timer(6.0, lambda: nt.NtResumeProcess(hp)).start()
        r = C.san_sang(home, cho=25); k32.CloseHandle(hp)
        ck("máy nặng tải, công cụ trả lời chậm 6 giây → KHÔNG tắt oan", r[0] and tt().get("pid") == p6)

        C.tat(home); C._cho_thoat(p6, 8); time.sleep(0.3)
        t0 = time.time(); tr = C.trang(home, "may_thu", luu={"cc": "XR", "xoay": "giu", "phut": 30}); t1 = time.time() - t0
        ck("công cụ đang tắt: trả lời nhanh, vẫn có danh sách nước", t1 < 2 and len(tr["nuoc"]) >= 3 and tr["tong"] > 0 and "XT" in tr["chon_nhanh"] and tr["chon"] == "XT", f"{t1:.2f} giây · {len(tr['nuoc'])} nước")
        kq = []
        ths = [threading.Thread(target=lambda: kq.append(C.san_sang(home, cho=25)[0])) for _ in range(4)]
        t0 = time.time(); [x.start() for x in ths]; [x.join(60) for x in ths]; t1 = time.time() - t0
        ck("4 nơi cùng gọi → chỉ bật 1 lần, tất cả dùng được", kq == [True] * 4 and tt().get("ok") and C._tien_trinh(home).count("cbvpn.exe") == 1, f"{t1:.1f} giây · {kq} · {C._tien_trinh(home)}")
        ck("danh sách ít hơn hẳn không đè danh sách tốt", (C._nho_t.clear(), C._nho_ghi(home, [{"cc": "JP"}], 1, []), len(C._nho_doc(home)[0]) >= 3)[2])
    finally:
        try:
            p = tt().get("pid"); C.tat(home); C._cho_thoat(p or 0, 8)
            ck("dọn xong, không còn tiến trình thử", C._tien_trinh(home, tat=True) == [])
        finally:
            srv.shutdown(); shutil.rmtree(home, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt" + ("" if not BAD else " · HỎNG: " + " | ".join(BAD)))
sys.exit(1 if BAD else 0)
