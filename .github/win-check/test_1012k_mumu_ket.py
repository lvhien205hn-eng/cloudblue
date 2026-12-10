# -*- coding: utf-8 -*-
"""10/12k — máy MuMu kẹt « đang bật » mà không còn tiến trình (win91 máy 16GB kẹt từ trưa, web khởi động lại / ép khởi động lại đều hỏng).
   Kiểm (không cần MuMu / máy Android):
   1. phonectl.mumu_cmd_match / mumu_wmic_pick (hàm thuần): đúng máy số idx, không nhầm -1 / -100, đầu ra wmic có dòng trống giữa trường
   2. force_stop: MuMu không báo PID → tìm theo dòng lệnh; vẫn kẹt → mở lại MuMuNxMain (_mumu_main_fix), không đụng máy khác
   3. cpapi: lệnh admin cdiag / pkgon / liteundo chỉ admin, tên gói kiểm chặt
   Chạy: python .github/win-check/test_1012k_mumu_ket.py"""
import ast, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def pick(src, names, g):
    for node in ast.parse(src).body:
        nm = getattr(node, "name", None)
        if isinstance(node, ast.Assign): nm = next((getattr(t, "id", None) for t in node.targets if getattr(t, "id", None) in names), None)
        if nm in names: exec(compile(ast.Module(body=[node], type_ignores=[]), "x.py", "exec"), g)
    return g


PC = rd("windows", "phonectl.py")
g = pick(PC, {"_MUMU_VM_IMAGES", "mumu_cmd_match", "mumu_wmic_pick"}, {"re": re})
print("1. tìm tiến trình máy MuMu theo dòng lệnh")
m = g["mumu_cmd_match"]
ck("khớp …MuMuPlayerGlobal-12.0-10 với máy 10", m(r'"C:\x\MuMuVMMHeadless.exe" --comment MuMuPlayerGlobal-12.0-10 --startvm a', 10))
ck("không nhầm máy 100 thành máy 10", not m("MuMuPlayerGlobal-12.0-100", 10))
ck("không nhầm máy 1 thành máy 10", not m("MuMuPlayerGlobal-12.0-1 ", 10))
ck("MuMu Hyper-V (--vm MuMuPlayerGlobal-15.0-0)", m("MuMuNxDevice.exe --vm MuMuPlayerGlobal-15.0-0", 0))
ck("idx lạ → False", not m("MuMuPlayerGlobal-12.0-1", "x") and not m(None, 1))
W = ("\n\nCommandLine=x --comment MuMuPlayerGlobal-12.0-10 --startvm y\n\nName=MuMuVMMHeadless.exe\n\nProcessId=123\n\n\n\n"
     "CommandLine=x MuMuPlayerGlobal-12.0-100\n\nName=MuMuVMMHeadless.exe\n\nProcessId=124\n\n"
     "CommandLine=\n\nName=MuMuNxMain.exe\n\nProcessId=5\n\n"
     "CommandLine=MuMuPlayerGlobal-12.0-10 helper\n\nName=MuMuPlayerRemoteService.exe\n\nProcessId=9\n")
pk = g["mumu_wmic_pick"]
ck("wmic: máy 10 → đúng 1 tiến trình", pk(W, 10) == [(123, "MuMuVMMHeadless.exe")], pk(W, 10))
ck("wmic: máy 100 riêng", pk(W, 100) == [(124, "MuMuVMMHeadless.exe")], pk(W, 100))
ck("wmic: không tắt MuMuNxMain / dịch vụ khác", all(p not in (5, 9) for p, _ in pk(W, 10)))
ck("wmic: đầu ra rỗng → []", pk("", 3) == [] and pk(None, 3) == [])

print("2. force_stop")
fs = PC[PC.index("def force_stop("):PC.index("def cmd_restart(")]
ck("MuMu không báo PID → _mumu_vm_cmd_pids", "_mumu_vm_cmd_pids(i)" in fs and 'if not killed and EMU == "mumu"' in fs)
ck("vẫn kẹt « đang bật » → _mumu_main_fix rồi tắt lại", "_mumu_main_fix(" in fs and fs.index("_mumu_main_fix(") < fs.index("for k in range(20)"))
ck("chỉ mở lại MuMuNxMain khi máy vẫn ghi đang chạy", 'is_running(p["name"], p) and _mumu_main_fix' in fs)
ck("chỉ tắt file chạy máy ảo MuMu", set(eval(re.search(r"_MUMU_VM_IMAGES = (\(.*?\))", PC).group(1))) == {"mumuvmmheadless.exe", "mumunxdevice.exe", "mumuplayer.exe"})

print("3. cpapi lệnh admin dò Chromium")
CP = rd("cpapi.py")
for a in ("cdiag", "pkgon", "liteundo"):
    i = CP.index(f'if act == "{a}"'); blk = CP[i:i + 700]
    ck(f"{a}: chỉ admin", 'if not me["admin"]: return self.send_json(403' in blk)
pb = CP[CP.index('if act == "pkgon"'):CP.index('if act == "liteundo"')]
rx = re.search(r're\.fullmatch\(r"(.*?)", pk\)', pb).group(1)
ck("pkgon: tên gói hợp lệ", bool(re.fullmatch(rx, "com.google.android.as")))
ck("pkgon: chặn lệnh chèn", not any(re.fullmatch(rx, x) for x in ("a;reboot", "com.x y", "com.x$(id)", "x", "com.x&&ls")))

cb = CP[CP.index('if act == "clog"'):CP.index('if act == "pkgon"')]
ck("clog: chỉ admin", 'if not me["admin"]: return self.send_json(403' in cb)
rx2 = re.search(r're\.fullmatch\(r"(.*?)", pat\)', cb).group(1)
ck("clog: mẫu hợp lệ", bool(re.fullmatch(rx2, "chromium_zygote|AppZygote|failed to attach")))
ck("clog: chặn lệnh chèn", not any(re.fullmatch(rx2, x) for x in ("a'b", "a;b", "a$(x)", "x`y`", "a&&b", "a\nb", "a>b")))

# 10/12n · cdrop: chỉ admin, nhãn trong danh sách cố định (không lấy chuỗi khách vào lệnh shell)
i3 = CP.find('if act == "cdrop"'); b3 = CP[i3:CP.find('if act == "pkgon"', i3)]
ck("cdrop: chỉ admin", i3 > 0 and 'if not me["admin"]: return self.send_json(403' in b3[:300])
ck("cdrop: nhãn cố định", 'if tg not in (' in b3 and b3.find("if tg not in (") < b3.find("dumpsys dropbox"))

# 10/12l · mumuhp: chỉ admin, chỉ nhận đúng 4 thao tác, không lấy chuỗi khách đưa vào lệnh shell
i_ = CP.find('if act == "mumuhp"'); blk = CP[i_:CP.find('if act == "gfix"', i_)]
ck("mumuhp: có", i_ > 0)
ck("mumuhp: chỉ admin ngay đầu", 'if not me["admin"]: return self.send_json(403' in blk[:400])
ck("mumuhp: 5 thao tác", all(f'do_ == "{x}"' in blk for x in ("block", "undo", "clean", "unclean")) and 'do_ in ("hpoff", "tag", "fix")' in blk)
ck("mumuhp: do_ không vào lệnh shell", "{do_}" not in blk)
ck("mumuhp: có sao lưu trước khi đổi", "mc.tgz" in blk and blk.find("BK =") < blk.find('do_ == "block"'))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
