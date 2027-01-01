# -*- coding: utf-8 -*-
"""31/12r3 · #143 (chỉ máy thật) — Màn ngang đọc câu CH Play (play_swipe) & giữ khoá xoay sau monkey (monkey_sh).
Kiểm (không chạy adb / không mạng):
  1. realtools.play_swipe: trang Petit Planet ngang (2094x1080 → (1047, 918, 1047, 615)), 1396x720 → (698, 612, 698, 410),
     và mọi nhánh trả None (rỗng/None/123/thiếu <node/dọc/gói khác/thiếu bounds/bounds không từ [0,0]/đang tải <6 chữ/H<400)
  2. real_api._play_read với shell + time.sleep giả: device, country, nút thiết bị khác sau khi vuốt bị bỏ qua,
     có nút ngay lượt 1/2 không vuốt, màn dọc không vuốt, lệnh swipe văng lỗi vẫn đọc tiếp và không vuốt lần 2
  3. realtools.monkey_sh: thứ tự lệnh + chạy thật bằng sh với hàm settings/monkey giả (nếu có sh trong PATH)
  4. real_api act == "launch" và realtools real_probe_run dùng monkey_sh, giữ nguyên am start & __CB_MONKEY_RC
  5. nguồn: cb-gen >= 2026123103, VER 31/12r3, MUST có play_swipe & monkey_sh, 3 tệp không có \\r\\n, cpapi.py gốc không có play_swipe
Chạy: python .github/win-check/test_3112r3_man_ngang.py"""
import importlib.util, os, re, shutil, subprocess, sys, tempfile, time, types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  OK:", name, flush=True)
    else:
        print("  HỎNG:", name, "→", str(extra)[:1000], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def play_xml(*nodes, pkg="com.android.vending", bounds="[0,0][2094,1080]"):
    """Dựng XML uiautomator giả có nút gốc FrameLayout của CH Play và các nút con."""
    p_attr = f' package="{pkg}"' if pkg is not None else ""
    b_attr = f' bounds="{bounds}"' if bounds is not None else ""
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?><hierarchy rotation="1">',
        f'<node index="0" text="" class="android.widget.FrameLayout"{p_attr} content-desc=""{b_attr}>',
    ]
    for i, it in enumerate(nodes):
        if isinstance(it, tuple):
            t = it[0]
            d = it[1] if len(it) > 1 else ""
            nb = it[2] if len(it) > 2 else "[0,0][100,40]"
        else:
            t, d, nb = it, "", "[0,0][100,40]"
        parts.append(
            f'<node index="{i}" text="{t}" content-desc="{d}" class="android.widget.TextView" bounds="{nb}" />'
        )
    parts.append("</node></hierarchy>")
    return "".join(parts)


RT = load("realtools_3112r3", "windows/realtools.py")

home = tempfile.mkdtemp(prefix="cb_3112r3_h_")
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as fh:
    fh.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\nEMU=none\n")
_env = {k: os.environ.get(k) for k in ("HOME", "CB_HOME", "USERPROFILE")}
os.environ.update(HOME=home, CB_HOME=home, USERPROFILE=home)
try:
    RA = load("real_api_3112r3", "realphone/real_api.py")
finally:
    for k, v in _env.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v
    shutil.rmtree(home, ignore_errors=True)

PETIT_NGANG = (
    "Đóng trang tính",
    "Petit Planet-Gamota",
    "HTD Studio",
    "Mua hàng trong ứng dụng",
    "462 MB",
    "Đã tải xuống hơn 100 Nghìn lượt",
    "Tuỳ chọn khác",
    "Đóng",
)
XML_PETIT = play_xml(*PETIT_NGANG)

print("1. realtools.play_swipe")
ck("trang Petit Planet ngang 2094x1080 → (1047, 918, 1047, 615)",
   RT.play_swipe(XML_PETIT) == (1047, 918, 1047, 615), RT.play_swipe(XML_PETIT))
ck("trang 720x1480 xoay ngang [0,0][1396,720] → (698, 612, 698, 410)",
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds="[0,0][1396,720]")) == (698, 612, 698, 410),
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds="[0,0][1396,720]")))
ck("None / rỗng / 123 / chuỗi không có <node → None",
   RT.play_swipe(None) is None
   and RT.play_swipe("") is None
   and RT.play_swipe(123) is None
   and RT.play_swipe('<?xml version="1.0"?><hierarchy></hierarchy>') is None)
ck("màn dọc [0,0][1080,2220] → None",
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds="[0,0][1080,2220]")) is None)
ck("gói khác (com.garena.game.kgvn) → None",
   RT.play_swipe(play_xml(*PETIT_NGANG, pkg="com.garena.game.kgvn")) is None)
ck("thiếu bounds → None",
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds=None)) is None)
ck("bounds không bắt đầu từ [0,0] → None",
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds="[10,0][2094,1080]")) is None)
ck("trang đang tải (3 chữ) → None",
   RT.play_swipe(play_xml("Đóng trang tính", "Tuỳ chọn khác", "Đóng")) is None)
ck("H < 400 ([0,0][800,399]) → None",
   RT.play_swipe(play_xml(*PETIT_NGANG, bounds="[0,0][800,399]")) is None)

print("2. real_api._play_read với shell + time.sleep giả")
_orig_sh, _orig_time = RA.shell, RA.time
RA.time = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")})
RA.time.sleep = lambda s: None


def run_read(handler, tries=5):
    cmds = []
    def _fake_sh(port, cmd, timeout=60):
        cmds.append(cmd)
        return handler(cmd, cmds)
    RA.shell = _fake_sh
    res = RA._play_read("S1", tries=tries)
    swipes = [c for c in cmds if c.startswith("input swipe ")]
    dumps = [c for c in cmds if "uiautomator dump" in c]
    return res, swipes, dumps


try:
    def _h_after_swipe(after_xml):
        sw = [False]
        def _h(cmd, _cmds):
            if cmd.startswith("input swipe "):
                sw[0] = True
                return types.SimpleNamespace(stdout=b"", stderr=b"")
            x = after_xml if sw[0] else XML_PETIT
            return types.SimpleNamespace(stdout=x.encode("utf-8"), stderr=b"")
        return _h

    xml_dev = play_xml(*PETIT_NGANG, "Ứng dụng này chỉ dùng được trên các thiết bị khác của bạn")
    res, swipes, dumps = run_read(_h_after_swipe(xml_dev))
    ck("ngang + câu thiết bị sau vuốt → device, đúng 1 lệnh swipe chuẩn, 3 lần dump",
       res == "device" and swipes == ["input swipe 1047 918 1047 615 700"] and len(dumps) == 3,
       (res, swipes, len(dumps)))

    xml_ctry = play_xml(*PETIT_NGANG, "Mục này không có sẵn ở quốc gia của bạn.")
    res, swipes, dumps = run_read(_h_after_swipe(xml_ctry))
    ck("ngang + câu quốc gia sau vuốt → country, đúng 1 lệnh swipe chuẩn, 3 lần dump",
       res == "country" and swipes == ["input swipe 1047 918 1047 615 700"] and len(dumps) == 3,
       (res, swipes, len(dumps)))

    xml_other_dev = play_xml(*PETIT_NGANG, "Cài đặt được trên thiết bị khác", "Gỡ cài đặt", "Cài đặt")
    res, swipes, dumps = run_read(_h_after_swipe(xml_other_dev))
    ck("ngang + sau vuốt chỉ thấy Gỡ cài đặt + Cài đặt (thiết bị khác) → '' và chỉ 1 lệnh swipe",
       res == "" and len(swipes) == 1 and len(dumps) == 5,
       (res, swipes, len(dumps)))

    xml_ok = play_xml(*PETIT_NGANG, "Cài đặt")
    res, swipes, dumps = run_read(lambda cmd, _c: types.SimpleNamespace(stdout=xml_ok.encode("utf-8"), stderr=b""))
    ck("ngang có nút Cài đặt ngay lượt đầu → ok, 0 lệnh swipe",
       res == "ok" and len(swipes) == 0 and len(dumps) == 1,
       (res, swipes, len(dumps)))

    luot = [0]
    def _h_ok_luot2(cmd, _c):
        luot[0] += 1
        x = xml_ok if luot[0] >= 2 else XML_PETIT
        return types.SimpleNamespace(stdout=x.encode("utf-8"), stderr=b"")
    res, swipes, dumps = run_read(_h_ok_luot2)
    ck("ngang lượt 2 mới có nút Cài đặt → ok, 0 lệnh swipe",
       res == "ok" and len(swipes) == 0 and len(dumps) == 2,
       (res, swipes, len(dumps)))

    xml_doc = play_xml(*PETIT_NGANG, bounds="[0,0][1080,2220]")
    res, swipes, dumps = run_read(lambda cmd, _c: types.SimpleNamespace(stdout=xml_doc.encode("utf-8"), stderr=b""))
    ck("màn dọc 5 lượt đều không có gì → '', 0 lệnh swipe",
       res == "" and len(swipes) == 0 and len(dumps) == 5,
       (res, swipes, len(dumps)))

    dmp_err = [0]
    def _h_swipe_err(cmd, _c):
        if cmd.startswith("input swipe "):
            raise RuntimeError("swipe timeout")
        dmp_err[0] += 1
        x = xml_dev if dmp_err[0] >= 4 else XML_PETIT
        return types.SimpleNamespace(stdout=x.encode("utf-8"), stderr=b"")
    res, swipes, dumps = run_read(_h_swipe_err)
    ck("lệnh swipe văng lỗi → không văng ra ngoài, vẫn đọc tiếp, không vuốt lần 2",
       res == "device" and len(swipes) == 1 and len(dumps) == 4,
       (res, swipes, len(dumps)))
finally:
    RA.shell, RA.time = _orig_sh, _orig_time

print("3. realtools.monkey_sh")
mk = RT.monkey_sh("com.a.b")
ck("monkey_sh có monkey -p com.a.b và đúng thứ tự settings get → monkey → settings put",
   "monkey -p com.a.b -c android.intent.category.LAUNCHER 1" in mk
   and mk.index("settings get") < mk.index("monkey -p com.a.b") < mk.index("settings put"),
   mk)

sh_bin = shutil.which("sh")
if not sh_bin:
    print("  bỏ qua: không có sh trong PATH để chạy thử monkey_sh", flush=True)
else:
    def run_monkey_case(init_acc, init_usr):
        td = tempfile.mkdtemp(prefix="cb_3112r3_sh_")
        try:
            with open(os.path.join(td, "acc"), "w", encoding="utf-8", newline="\n") as f:
                f.write(str(init_acc))
            with open(os.path.join(td, "usr"), "w", encoding="utf-8", newline="\n") as f:
                f.write(str(init_usr))
            script = (
                'settings() {\n'
                '  if [ "$1" = "get" ] && [ "$2" = "system" ]; then\n'
                '    case "$3" in\n'
                '      accelerometer_rotation) cat acc ;;\n'
                '      user_rotation) cat usr ;;\n'
                '    esac\n'
                '  elif [ "$1" = "put" ] && [ "$2" = "system" ]; then\n'
                '    case "$3" in\n'
                '      accelerometer_rotation) printf "%s" "$4" > acc ;;\n'
                '      user_rotation) printf "%s" "$4" > usr ;;\n'
                '    esac\n'
                '  fi\n'
                '}\n'
                'monkey() {\n'
                '  printf "1" > acc\n'
                '  printf "0" > usr\n'
                '  return 3\n'
                '}\n'
                + mk + "\n"
                'printf "RC=%s\\n" "$_r"\n'
            )
            p = subprocess.run([sh_bin, "-c", script], cwd=td, capture_output=True, text=True, timeout=15)
            acc = open(os.path.join(td, "acc"), encoding="utf-8").read().strip()
            usr = open(os.path.join(td, "usr"), encoding="utf-8").read().strip()
            return p.returncode, p.stdout.strip(), acc, usr
        finally:
            shutil.rmtree(td, ignore_errors=True)

    rc1, out1, a1, u1 = run_monkey_case("0", "1")
    ck("sh: đang khoá 0/1 → sau khi chạy vẫn 0/1 và $_r == 3",
       rc1 == 0 and a1 == "0" and u1 == "1" and "RC=3" in out1, (rc1, out1, a1, u1))
    rc2, out2, a2, u2 = run_monkey_case("1", "0")
    ck("sh: đang tự xoay 1/0 → giữ 1 và $_r == 3",
       rc2 == 0 and a2 == "1" and "RC=3" in out2, (rc2, out2, a2, u2))
    rc3, out3, a3, u3 = run_monkey_case("0", "null")
    ck("sh: user_rotation rác 'null' → 0/0 và $_r == 3",
       rc3 == 0 and a3 == "0" and u3 == "0" and "RC=3" in out3, (rc3, out3, a3, u3))

print("4. real_api (act == 'launch') & realtools (real_probe_run)")
S_RT = rd("windows/realtools.py")
S_RA = rd("realphone/real_api.py")
S_MT = rd("realphone/sua-may-that.py")
S_CP = rd("cpapi.py")

i_launch = S_RA.index('if act == "launch":')
sec_launch = S_RA[i_launch:S_RA.index('elif act == "stop":', i_launch)]
ck("real_api act == 'launch' dùng monkey_sh, chỉ giữ 1 chuỗi monkey ở nhánh dự phòng và giữ nguyên am start",
   "realtools.monkey_sh(pkg)" in sec_launch
   and sec_launch.count("monkey -p ") == 1
   and "else " in sec_launch
   and 'am start $W {AS_ICON} -n "$C"' in sec_launch,
   sec_launch)

i_probe = S_RT.index("def real_probe_run(")
sec_probe = S_RT[i_probe:S_RT.index("launch_l = launch_out.lower()", i_probe)]
ck("realtools real_probe_run dùng monkey_sh và giữ __CB_MONKEY_RC",
   "monkey_sh(pkg)" in sec_probe and "__CB_MONKEY_RC=$_r" in sec_probe and "monkey -p " not in sec_probe,
   sec_probe)

print("5. Nguồn, số đời, VER, MUST, xuống dòng LF & không đụng cpapi.py gốc")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("3 tệp realtools.py, real_api.py, sua-may-that.py cb-gen >= 2026123103",
   all(gen(x) >= 2026123103 for x in (S_RT, S_RA, S_MT)),
   (gen(S_RT), gen(S_RA), gen(S_MT)))
ck('VER trong sua-may-that.py là 31/12r3/r4 và còn nhật ký 31/12r3',
   bool(re.search(r'(?m)^VER = "(?:31/12r[34]|01/01r[123])"$', S_MT)) and "31/12r3 — " in S_MT)
ck("MUST có def play_swipe(, def monkey_sh( và realtools.play_swipe(",
   '"def play_swipe("' in S_MT and '"def monkey_sh("' in S_MT and '"realtools.play_swipe("' in S_MT)
def khong_crlf(p):
    with open(os.path.join(ROOT, p), "rb") as fh:
        return b"\r\n" not in fh.read()
ck("3 tệp không có \\r\\n",
   all(khong_crlf(p) for p in ("windows/realtools.py", "realphone/real_api.py", "realphone/sua-may-that.py")))
ck("cpapi.py ở gốc kho không có play_swipe",
   "play_swipe" not in S_CP)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
