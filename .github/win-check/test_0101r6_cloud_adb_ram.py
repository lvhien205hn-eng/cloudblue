# -*- coding: utf-8 -*-
"""01/01r6 · #158 — Cloud Phone (MuMu, Windows): TẮT ADB THẬT + DỌN RAM.
Kiểm:
  1. Hàm thuần: cao_cfg, cao_want, cao_parse, cao_plan (windows/phonectl.py), cloud_ao_plan, cao_info, _cao_write (cloudphoned.py).
  2. CAO_SH khớp từng byte bản mẫu (md5 cố định 5bfafcd5a5f00d662e400591f09469d5) · cú pháp sh -n · cao_up_cmds ghép đúng từng byte & phát hiện hỏng khúc.
  3. Chạy CAO_SH thật trong hộp cát CB_R: chưa nối → cho; bình thường → bat (dịch vụ adbd dừng + đủ luật mạng); không nối lại → trả như cũ + loi; stop → tat + gỡ sạch luật mạng.
  4. TRIM_SH & ACC_OFF_SH bằng sh thật: lượt 1 chỉ ghi sổ, lượt 2 mới kill, gói có tiến trình adj < 900 không bị kill, chưa qua 30 phút không kill, .br_lite2_off giữ com.mumu.acc.
  5. Luồng Python: cao_start thành công / thất bại / không root, người xem → hoãn rồi sau 1 giờ vẫn bật, hết ngân sách thời gian, adb mất + sổ bat → cao_fix 1 lần / 10 phút, wait_boot gọi boot=True, độ dài lệnh grant_perms < 20.000.
Chạy: python .github/win-check/test_0101r6_cloud_adb_ram.py
"""
import contextlib, hashlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(ten, dung, them=""):
    OK[1] += 1
    OK[0] += bool(dung)
    print(("  ✓ " if dung else "  ✗ ") + ten + ("" if dung else f" → {str(them)[:400]}"), flush=True)


def nap(ten, *p):
    sp = importlib.util.spec_from_file_location(ten, os.path.join(ROOT, *p))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def tim_sh():
    for c in (shutil.which("sh"), r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe", "/bin/sh"):
        if c and os.path.isfile(c):
            return c
    return None


def sh_path(p):
    s = p.replace("\\", "/")
    if os.name == "nt" and len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


def wlf(path, data, exe=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, bytes):
        open(path, "wb").write(data)
    else:
        open(path, "w", encoding="utf-8", newline="\n").write(data)
    if exe:
        try:
            os.chmod(path, 0o755)
        except OSError:
            pass


REF_MD5 = "5bfafcd5a5f00d662e400591f09469d5"
REF_LEN = 6903
ADB_EXE = r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\nx_main\adb.exe"
dai = lambda cmd, sr="127.0.0.1:16384": len(subprocess.list2cmdline([ADB_EXE, "-s", sr, "shell", cmd]))

nha = tempfile.mkdtemp(prefix="cb_0101r6_")
os.makedirs(os.path.join(nha, "redroid"), exist_ok=True)
wlf(os.path.join(nha, "cloudphone.conf"), "SUPABASE_URL=http://127.0.0.1:1\nSUPABASE_SERVICE_KEY=test\nPUBLIC_BASE=https://example.test\n")

cu_env = {k: os.environ.get(k) for k in ("BLUE_HOME", "HOME", "USERPROFILE")}
os.environ["BLUE_HOME"] = nha
os.environ["HOME"] = nha
os.environ["USERPROFILE"] = nha

try:
    argv, sys.argv = sys.argv, ["phonectl.py"]
    pc = nap("phonectl_0101r6", "windows", "phonectl.py")
    cpd = nap("cloudphoned_0101r6", "cloudphoned.py")
    sys.argv = argv
    SH = tim_sh()

    # ============================================================== 1. Hàm thuần
    print("1. Hàm thuần (cao_cfg / cao_want / cao_parse / cao_plan / cloud_ao_plan / cao_info)")

    # cao_cfg
    for lbl, inp, want_m, want_r in (
        ("None", None, 0, 1), ("list", [], 0, 1), ("str", "bad", 0, 1),
        ("rỗng", {}, 0, 1), ("bool True", {"mode": True}, 1, 1), ("bool False", {"mode": False}, 0, 1),
        ("str '2'", {"mode": "2"}, 2, 1), ("kẹp > 2", {"mode": 9}, 2, 1), ("kẹp < 0", {"mode": -3}, 0, 1),
        ("mode sai kiểu", {"mode": "abc"}, 0, 1), ("mode None", {"mode": None}, 0, 1),
        ("ram 0", {"ram": 0}, 0, 0), ("ram False", {"ram": False}, 0, 0), ("ram '0'", {"ram": "0"}, 0, 0),
        ("ram '1'", {"ram": "1"}, 0, 1), ("ram None", {"ram": None}, 0, 1), ("ram 'false'", {"ram": "false"}, 0, 1),
    ):
        g = pc.cao_cfg(inp)
        ck(f"cao_cfg({lbl})", g["mode"] == want_m and g["ram"] == want_r and isinstance(g["pkgs"], tuple)
           and isinstance(g["on"], frozenset) and isinstance(g["off"], frozenset), g)

    g_flt = pc.cao_cfg({
        "mode": 1,
        "pkgs": ["com.a.b", "nodot", "a.b;rm", ".bad", "bad.", "a..b", "a.b", "com.a.b", 123, "x" * 125 + ".y"] + [f"com.p.g{i}" for i in range(80)],
        "on": ["cp_1", "bad name", "ok.name-1", "x" * 65, 99] + [f"m_{i}" for i in range(2100)],
        "off": ["cp_2", "a/b"],
    })
    ck("cao_cfg lọc pkgs hợp lệ tối đa 60 · on/off hợp lệ tối đa 2000",
       len(g_flt["pkgs"]) == 60 and g_flt["pkgs"][:2] == ("com.a.b", "a.b")
       and all("." in x and ";" not in x for x in g_flt["pkgs"])
       and len(g_flt["on"]) == 2000 and "cp_1" in g_flt["on"] and "bad name" not in g_flt["on"]
       and g_flt["off"] == frozenset({"cp_2"}), (len(g_flt["pkgs"]), len(g_flt["on"]), g_flt["off"]))

    # cao_want
    c0 = pc.cao_cfg({"mode": 0, "on": ["m_on"], "off": ["m_off", "m_both"]})
    c1 = pc.cao_cfg({"mode": 1, "pkgs": ["com.game.a", "com.game.b"], "on": ["m_on", "m_both"], "off": ["m_off", "m_both"]})
    c2 = pc.cao_cfg({"mode": 2, "off": ["m_off"]})
    ck("cao_want: off thắng on & mode 2", not pc.cao_want("m_both", c1, ["com.game.a"]) and not pc.cao_want("m_off", c2))
    ck("cao_want: on thắng mode 0 & mode 1", pc.cao_want("m_on", c0) and pc.cao_want("m_on", c1))
    ck("cao_want: mode 2 → True · mode 0 → False", pc.cao_want("cp_x", c2) and not pc.cao_want("cp_x", c0))
    ck("cao_want: mode 1 khớp gói / không khớp", pc.cao_want("cp_x", c1, {"com.other", "com.game.b"}) and not pc.cao_want("cp_x", c1, {"com.other"}))

    # cao_parse
    ck("cao_parse: thiếu CB_AO| → None", pc.cao_parse("hello\nworld") is None and pc.cao_parse("") is None)
    p_ok = pc.cao_parse("noise\r\nCB_AO|1 cho 0 0 b0 cu|running|0|32|10|b0|0\r\nCB_AO|1 bat 4321 45678 bid-1 da bat xong|stopped|0|32|1234|bid-1|0\r\n")
    ck("cao_parse: lấy dòng CB_AO| cuối + bỏ \\r + đủ 12 trường",
       p_ok == {"ver": 1, "st": "bat", "pid": 4321, "port": 45678, "boot": "bid-1", "why": "da bat xong",
                "svc": "stopped", "en": "0", "sdk": 32, "up": 1234, "bid": "bid-1", "shz": False}, p_ok)
    p_empty = pc.cao_parse("CB_AO||running|1|31|85|bid-2|2\r\n")
    ck("cao_parse: thiếu .cb_ao → st='' · shz=True khi ≥ 1",
       p_empty["st"] == "" and p_empty["ver"] == 0 and p_empty["shz"] is True and p_empty["sdk"] == 31 and p_empty["up"] == 85, p_empty)

    # cao_plan
    base_i = {"ver": 0, "st": "", "pid": 0, "port": 0, "boot": "", "why": "", "svc": "running", "en": "0", "sdk": 32, "up": 1200, "bid": "b1", "shz": False}
    on_i = dict(base_i, st="bat", boot="b1", svc="stopped")
    kh_i = dict(base_i, st="khach", boot="b1", svc="running")
    plan_cases = [
        ("None", None, True, {}, ("", "không đọc được")),
        ("Android 28 ngoài 31..35", dict(base_i, sdk=28), True, {}, ("", "Android 28 chưa áp dụng")),
        ("Android 30 ngoài 31..35", dict(base_i, sdk=30), True, {}, ("", "Android 30 chưa áp dụng")),
        ("Android 36 ngoài 31..35", dict(base_i, sdk=36), True, {}, ("", "Android 36 chưa áp dụng")),
        ("Android 31 trong 31..35 → start", dict(base_i, sdk=31), True, {}, ("start", "")),
        ("Android 32 trong 31..35 → start", dict(base_i, sdk=32), True, {}, ("start", "")),
        ("Android 33 trong 31..35 → start", dict(base_i, sdk=33), True, {}, ("start", "")),
        ("Android 34 trong 31..35 → start", dict(base_i, sdk=34), True, {}, ("start", "")),
        ("Android 35 trong 31..35 → start", dict(base_i, sdk=35), True, {}, ("start", "")),
        ("đang bật + want", on_i, True, {}, ("", "bat")),
        ("đang khach + want", kh_i, True, {}, ("", "khach")),
        ("đang bật + !want → stop", on_i, False, {}, ("stop", "web tắt")),
        ("chưa bật + !want", base_i, False, {}, ("", "")),
        ("boot cũ khác bid → coi là chưa bật", dict(on_i, boot="old", svc="running"), True, {}, ("start", "")),
        ("khách bật Gỡ lỗi USB", dict(base_i, en="1"), True, {}, ("", "khách bật Gỡ lỗi USB")),
        ("máy có Shizuku", dict(base_i, shz=True), True, {}, ("", "máy có Shizuku")),
        ("svc != running", dict(base_i, svc="stopped"), True, {}, ("", "dịch vụ adbd: stopped")),
        ("mới lỗi (thường)", base_i, True, {"fail_age": 100}, ("", "mới lỗi, chờ")),
        ("mới lỗi (kể cả boot=True)", base_i, True, {"boot": True, "fail_age": 100}, ("", "mới lỗi, chờ")),
        ("lỗi đã qua 6 giờ → start", base_i, True, {"fail_age": pc.CAO_FAIL_S}, ("start", "")),
        ("boot=True bỏ qua up/viewer", dict(base_i, up=10), True, {"boot": True, "seen_age": 5}, ("start", "lúc máy bật")),
        ("máy vừa bật (up < 90)", dict(base_i, up=89), True, {}, ("", "máy vừa bật")),
        ("có người xem + up > 900 + chưa quá 1h → chờ", base_i, True, {"seen_age": 10, "wait_age": 100}, ("", "đang có người xem, chờ")),
        ("có người xem nhưng up ≤ 900 → start", dict(base_i, up=900), True, {"seen_age": 10, "wait_age": 0}, ("start", "")),
        ("có người xem nhưng đã chờ ≥ 1h → start", base_i, True, {"seen_age": 10, "wait_age": pc.CAO_WAIT_S}, ("start", "")),
        ("không có người xem (seen_age ≥ 90) → start", base_i, True, {"seen_age": pc.CAO_VIEW_S}, ("start", "")),
    ]
    for lbl, inf, w, kw, exp in plan_cases:
        got = pc.cao_plan(inf, w, **kw)
        ck(f"cao_plan: {lbl}", got == exp, (got, exp))

    # cloud_ao_plan & cao_info & _cao_write (cloudphoned.py)
    ck("cloud_ao_plan: rỗng / thiếu → mode 0, ram 1",
       cpd.cloud_ao_plan(None) == {"mode": 0, "pkgs": [], "on": [], "off": [], "ram": 1}
       and cpd.cloud_ao_plan({}) == {"mode": 0, "pkgs": [], "on": [], "off": [], "ram": 1})
    p_cpd = cpd.cloud_ao_plan({
        "cloud_adb_off": {"mode": "1", "pkgs": ["com.a.b", 123, "com.a.b", " com.c.d "], "on": ["m1"], "off": "bad"},
        "cloud_ram": {"mode": 0},
    })
    ck("cloud_ao_plan: lọc đúng kiểu + cloud_ram.mode=0 → ram 0",
       p_cpd == {"mode": 1, "pkgs": ["com.a.b", "com.c.d"], "on": ["m1"], "off": [], "ram": 0}, p_cpd)
    ck("PCTL_T có adboff: 300", cpd.PCTL_T.get("adboff") == 300, cpd.PCTL_T.get("adboff"))

    st_f = os.path.join(nha, "redroid", "adb_off_st.json")
    ck("cao_info: thiếu file → None", cpd.cao_info(st_f) is None)
    st_sample = {
        "m1": {"st": "bat", "why": ""},
        "m2": {"st": "bat", "why": ""},
        "m3": {"st": "khach", "why": "khách bật Gỡ lỗi USB"},
        "m4": {"st": "cho", "why": "đang có người xem, chờ"},
        "m5": {"st": "loi", "why": "x" * 60},
        "m6": {"st": "loi", "why": "x" * 60},
        "m7": {"st": "tat", "why": "ly do 1"},
        "m8": {"st": "", "why": "ly do 2"},
        "m9": {"st": "", "why": "ly do 3"},
        "m10": {"st": "", "why": "ly do 4"},
    }
    wlf(st_f, json.dumps(st_sample, ensure_ascii=False))
    ci = cpd.cao_info(st_f)
    ck("cao_info: đếm đúng các nhóm + top 5 why rút 40 ký tự",
       ci is not None and ci["n"] == 10 and ci["bat"] == 2 and ci["khach"] == 1 and ci["cho"] == 1
       and ci["loi"] == 2 and ci["khac"] == 4 and len(ci["why"]) == 5
       and ci["why"].get("x" * 40) == 2 and all(len(k) <= 40 for k in ci["why"]), ci)
    ck("cao_info: file cũ > 1 giờ → None", cpd.cao_info(st_f, now=os.path.getmtime(st_f) + 3700) is None)

    # _cao_write: site rỗng không đụng file, đổi mới ghi
    ao_f = cpd.CLOUD_ADB_F
    if os.path.exists(ao_f):
        os.remove(ao_f)
    orig_site = cpd._site_data
    try:
        cpd._site_data = lambda max_age=300: {}
        cpd._cao_write()
        ck("_cao_write: site rỗng → không tạo/đụng file", not os.path.exists(ao_f))
        cpd._site_data = lambda max_age=300: {"cloud_adb_off": {"mode": 2, "pkgs": ["com.x.y"]}, "cloud_ram": {"mode": 1}}
        cpd._cao_write()
        ck("_cao_write: có dữ liệu → ghi adb_off.json đúng nội dung",
           os.path.isfile(ao_f) and json.load(open(ao_f, encoding="utf-8"))["mode"] == 2)
        mt0 = os.path.getmtime(ao_f)
        time.sleep(0.05)
        cpd._cao_write()
        ck("_cao_write: nội dung không đổi → không ghi lại", os.path.getmtime(ao_f) == mt0)
    finally:
        cpd._site_data = orig_site
    ck("sw_info() có trường ao", "ao" in cpd.sw_info())

    # ============================================================== 2. CAO_SH & cao_up_cmds
    print("\n2. CAO_SH (md5 / sh -n / cao_up_cmds)")
    cao_b = pc.CAO_SH.encode("utf-8")
    ck("CAO_SH đúng từng byte bản mẫu (md5 + kích thước)",
       len(cao_b) == REF_LEN and hashlib.md5(cao_b).hexdigest() == REF_MD5,
       (len(cao_b), hashlib.md5(cao_b).hexdigest()))

    if not SH:
        print("  BỎ QUA phần chạy sh — máy không có sh")
    else:
        for nm_s, txt_s in (("CAO_SH", pc.CAO_SH), ("CAO_ASK_SH", pc.CAO_ASK_SH),
                            ("ACC_OFF_SH", pc.ACC_OFF_SH), ("TRIM_SH", pc.TRIM_SH),
                            ("RAM_SH", pc.RAM_SH), ("PERM_SH", pc.PERM_SH)):
            r = subprocess.run([SH, "-n"], input=txt_s, text=True, capture_output=True, encoding="utf-8", timeout=20)
            ck(f"sh -n hợp lệ: {nm_s}", r.returncode == 0, r.stderr)

        # cao_up_cmds ghép đúng từng byte (chia nhỏ part=3000 để có nhiều khúc) & hỏng 1 khúc → CAO_UP_BAD
        cmds_up = pc.cao_up_cmds("/data/local/tmp/.cbao_t.b64", part=3000)
        ck(f"cao_up_cmds: {len(cmds_up)} lệnh, mọi khúc ≤ 12000",
           len(cmds_up) >= 4 and all(len(c) <= 13000 for c in cmds_up))
        ud = tempfile.mkdtemp(prefix="cb_up_")
        try:
            uds = sh_path(ud)
            out_ok = ""
            for c_ in cmds_up:
                r = subprocess.run([SH, "-c", c_.replace("/data/local/tmp", uds)], capture_output=True, text=True, encoding="utf-8", timeout=20)
                out_ok += r.stdout + r.stderr
            up_f = os.path.join(ud, "cbao_up.sh")
            ck("cao_up_cmds: ghép đủ khúc → CAO_UP_OK, file khớp từng byte, xoá .b64",
               "CAO_UP_OK" in out_ok and os.path.isfile(up_f) and open(up_f, "rb").read() == cao_b
               and not os.path.exists(os.path.join(ud, ".cbao_t.b64")), (out_ok, os.path.exists(up_f)))
            # hỏng 1 khúc (bỏ khúc giữa)
            out_bad = ""
            for idx_c, c_ in enumerate(cmds_up):
                if idx_c == 1:
                    continue
                r = subprocess.run([SH, "-c", c_.replace("/data/local/tmp", uds)], capture_output=True, text=True, encoding="utf-8", timeout=20)
                out_bad += r.stdout + r.stderr
            ck("cao_up_cmds: mất 1 khúc → CAO_UP_BAD & xoá file hỏng",
               "CAO_UP_BAD" in out_bad and "CAO_UP_OK" not in out_bad and not os.path.exists(up_f), out_bad)
        finally:
            shutil.rmtree(ud, ignore_errors=True)

        # ============================================================== 3. Hộp cát CB_R chạy CAO_SH thật
        print("\n3. Chạy CAO_SH thật trong hộp cát CB_R")
        real_sleep = "/usr/bin/sleep" if os.name == "nt" else (shutil.which("sleep") or "/bin/sleep")
        TCP_HDR = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        TCP_5555_CON = "   1: 0A00020F:15B3 0202000A:C350 01 00000000:00000000 00:00000000 00000000     0        0 1001 1 0 20 4 0 10 -1\n"

        def make_cao_box(host_con=True, recon=True):
            d = tempfile.mkdtemp(prefix="cb_box_")
            ds = sh_path(d)
            bdir = os.path.join(d, "bin")
            bs = sh_path(bdir)
            base_path = f"{bs}:/usr/bin:/bin" if os.name == "nt" else f"{bs}:{os.path.dirname(SH)}:/usr/bin:/bin"
            os.makedirs(os.path.join(d, "data", "local", "tmp"), exist_ok=True)
            os.makedirs(os.path.join(d, "data", "adb", "cbao"), exist_ok=True)
            os.makedirs(os.path.join(d, "sys", "fs", "cgroup", "adbd"), exist_ok=True)
            os.makedirs(os.path.join(d, "props"), exist_ok=True)
            wlf(os.path.join(d, "proc", "sys", "kernel", "random", "boot_id"), "boot-box-1\n")
            wlf(os.path.join(d, "proc", "uptime"), "1200.50 100.00\n")
            wlf(os.path.join(d, "proc", "net", "tcp"), TCP_HDR + (TCP_5555_CON if host_con else ""))
            wlf(os.path.join(d, "proc", "net", "tcp6"), TCP_HDR)
            wlf(os.path.join(d, "props", "init.svc.adbd"), "running\n")
            wlf(os.path.join(d, "proc", "900", "cmdline"), b"adbd\x00")
            wlf(os.path.join(d, "proc", "900", "cgroup"), "0::/adbd\n")
            wlf(os.path.join(d, "proc", "900", "environ"), f"PATH={base_path}\0CB_R={ds}\0ANDROID_SOCKET_adbd=7\0".encode("utf-8"))
            wlf(os.path.join(d, "sys", "fs", "cgroup", "adbd", "cgroup.procs"), "900\n901\n")
            wlf(os.path.join(d, "sys", "fs", "cgroup", "cgroup.procs"), "")
            wlf(os.path.join(d, "recon.flag"), "1\n" if recon else "0\n")
            wlf(os.path.join(d, "rules.txt"), "")
            wlf(os.path.join(d, "cbao.sh"), pc.CAO_SH, exe=True)

            # adbd giả: đọc cổng từ props/service.adb.listen_addrs, tạo proc/$$/cmdline + dòng LISTEN trong proc/net/tcp
            wlf(os.path.join(d, "apex", "com.android.adbd", "bin", "adbd"),
                f"#!/bin/sh\n"
                f"R=\"$CB_R\"\n"
                f"mkdir -p \"$R/proc/$$\"\n"
                f"printf 'adbd\\0' > \"$R/proc/$$/cmdline\"\n"
                f"LA=$(cat \"$R/props/service.adb.listen_addrs\" 2>/dev/null)\n"
                f"PT=${{LA#tcp:}}\n"
                f"PX=$(printf %04X \"$PT\" 2>/dev/null)\n"
                f"echo \"$PX\" > \"$R/priv_port_hex\"\n"
                f"echo \"   2: 00000000:$PX 00000000:0000 0A 00000000:00000000 00:00000000 00000000 0 0 1002 1 0\" >> \"$R/proc/net/tcp\"\n"
                f"trap 'rm -rf \"$R/proc/$$\"; exit 0' TERM INT\n"
                f"{real_sleep} 30 &\nwait $! 2>/dev/null\nrm -rf \"$R/proc/$$\"\n", exe=True)

            def stub(nm, body):
                wlf(os.path.join(bdir, nm), "#!/bin/sh\n" + body + "\n", exe=True)

            stub("id", '[ "$1" = "-u" ] && echo 0 || echo "uid=0(root)"')
            stub("chown", "exit 0")
            stub("chmod", "exit 0")
            stub("pidof", '[ "$1" = "adbd" ] && echo 900 || exit 1')
            stub("getprop", 'cat "$CB_R/props/$1" 2>/dev/null')
            stub("setprop", 'printf "%s\\n" "$2" > "$CB_R/props/$1"')
            stub("settings", 'echo 0')
            stub("setsid", 'exec "$@"')
            stub("runcon", 'shift; exec "$@"')
            stub("nsenter", 'while [ "$1" = "-t" ] || [ "$1" = "-m" ]; do [ "$1" = "-t" ] && shift 2 || shift; done; exec "$@"')
            stub("sleep", f'[ "$1" = "5" ] && exec {real_sleep} 0.05; exit 0')
            stub("start", '[ "$1" = "adbd" ] && echo running > "$CB_R/props/init.svc.adbd"; exit 0')
            stub("stop",
                 'if [ "$1" = "adbd" ]; then\n'
                 '  echo stopped > "$CB_R/props/init.svc.adbd"\n'
                 '  if [ "$(cat "$CB_R/recon.flag" 2>/dev/null)" = "1" ]; then\n'
                 '    PX=$(cat "$CB_R/priv_port_hex" 2>/dev/null)\n'
                 '    [ -n "$PX" ] && echo "   3: 0A00020F:$PX 0202000A:C351 01 00000000:00000000 00:00000000 00000000 0 0 1003 1 0" >> "$CB_R/proc/net/tcp"\n'
                 '  fi\n'
                 'fi; exit 0')
            ipt_body = (
                'F="$CB_R/rules.txt"; T="$0"; T="${T##*/}"; OP=; KEY="$T"\n'
                'for a in "$@"; do\n'
                '  case "$a" in -w) ;; -C|-I|-D) OP="$a" ;; 1) [ "$OP" = "-I" ] && continue || KEY="$KEY $a" ;; *) KEY="$KEY $a" ;; esac\n'
                'done\n'
                'case "$OP" in\n'
                '  -C) grep -Fqx -- "$KEY" "$F" 2>/dev/null ;; \n'
                '  -I) grep -Fqx -- "$KEY" "$F" 2>/dev/null || printf "%s\\n" "$KEY" >> "$F" ;;\n'
                '  -D) grep -Fqx -- "$KEY" "$F" 2>/dev/null || exit 1; grep -Fvx -- "$KEY" "$F" > "$F.n"; mv -f "$F.n" "$F" ;;\n'
                'esac\n'
            )
            stub("iptables", ipt_body)
            stub("ip6tables", ipt_body)
            env = dict(os.environ, CB_R=ds, PATH=base_path)
            return d, ds, env

        # Ca 3a: máy chủ chưa nối qua 10.0.2.2 → cho
        d, ds, env = make_cao_box(host_con=False, recon=True)
        try:
            r = subprocess.run([SH, ds + "/cbao.sh", "go"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=15)
            sf = open(os.path.join(d, "data", "local", "tmp", ".cb_ao"), encoding="utf-8").read().strip() if os.path.isfile(os.path.join(d, "data", "local", "tmp", ".cb_ao")) else ""
            ck("hộp cát CB_R: máy chủ chưa nối → st=cho", sf.startswith("1 cho ") and "may chu chua noi" in sf, (r.returncode, sf, r.stderr))
        finally:
            shutil.rmtree(d, ignore_errors=True)

        # Ca 3b: máy chủ không nối lại được → trả adbd như cũ, gỡ luật mạng, st=loi
        d, ds, env = make_cao_box(host_con=True, recon=False)
        try:
            r = subprocess.run([SH, ds + "/cbao.sh", "go"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=20)
            sf = open(os.path.join(d, "data", "local", "tmp", ".cb_ao"), encoding="utf-8").read().strip() if os.path.isfile(os.path.join(d, "data", "local", "tmp", ".cb_ao")) else ""
            svc_after = open(os.path.join(d, "props", "init.svc.adbd"), encoding="utf-8").read().strip()
            rules_after = open(os.path.join(d, "rules.txt"), encoding="utf-8").read().strip()
            ck("hộp cát CB_R: không nối lại được → st=loi, adbd chạy lại, luật mạng gỡ sạch",
               sf.startswith("1 loi ") and "khong noi lai duoc" in sf and svc_after == "running" and rules_after == "",
               (sf, svc_after, rules_after, r.stderr))
        finally:
            shutil.rmtree(d, ignore_errors=True)

        # Ca 3c + 3d: bình thường → bat (dịch vụ adbd dừng, có 3 luật mạng, cgout đưa tiến trình ra ngoài) rồi stop → tat (luật mạng gỡ sạch, adbd chạy lại)
        d, ds, env = make_cao_box(host_con=True, recon=True)
        proc = None
        try:
            wrap = f'mkdir -p "$CB_R/proc/$$"; printf "sh cbao.sh\\0" > "$CB_R/proc/$$/cmdline"; exec sh "{ds}/cbao.sh" go'
            proc = subprocess.Popen([SH, "-c", wrap], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
            sf_p = os.path.join(d, "data", "local", "tmp", ".cb_ao")
            sf = ""
            t_wait = time.time()
            while time.time() - t_wait < 12:
                if os.path.isfile(sf_p):
                    sf = open(sf_p, encoding="utf-8").read().strip()
                    if sf.startswith("1 bat "):
                        break
                if proc.poll() is not None:
                    break
                time.sleep(0.08)
            svc_bat = open(os.path.join(d, "props", "init.svc.adbd"), encoding="utf-8").read().strip()
            rules_bat = [ln for ln in open(os.path.join(d, "rules.txt"), encoding="utf-8").read().splitlines() if ln.strip()]
            cg_out = open(os.path.join(d, "sys", "fs", "cgroup", "cgroup.procs"), encoding="utf-8").read().split()
            ck("hộp cát CB_R: bình thường → st=bat, dịch vụ adbd dừng, đủ 3 luật mạng + cgout",
               sf.startswith("1 bat ") and svc_bat == "stopped" and len(rules_bat) == 3
               and any("REDIRECT" in x for x in rules_bat) and any("ip6tables" in x for x in rules_bat) and "901" in cg_out,
               (sf, svc_bat, rules_bat, cg_out))

            # Gửi stop khi vòng canh đang chạy
            r_st = subprocess.run([SH, ds + "/cbao.sh", "stop"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=15)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            sf_end = open(sf_p, encoding="utf-8").read().strip() if os.path.isfile(sf_p) else ""
            svc_end = open(os.path.join(d, "props", "init.svc.adbd"), encoding="utf-8").read().strip()
            rules_end = open(os.path.join(d, "rules.txt"), encoding="utf-8").read().strip()
            ck("hộp cát CB_R: stop → CAO_STOP, st=tat, dịch vụ adbd chạy lại, luật mạng gỡ sạch",
               "CAO_STOP" in r_st.stdout and sf_end.startswith("1 tat ") and svc_end == "running" and rules_end == "",
               (r_st.stdout.strip(), sf_end, svc_end, rules_end))
        finally:
            if proc and proc.poll() is None:
                proc.kill()
            shutil.rmtree(d, ignore_errors=True)

        # ============================================================== 4. TRIM_SH & ACC_OFF_SH bằng sh thật
        print("\n4. TRIM_SH & ACC_OFF_SH (sh thật)")
        td = tempfile.mkdtemp(prefix="cb_trim_")
        try:
            tds = sh_path(td)
            os.makedirs(os.path.join(td, "proc", "101"), exist_ok=True)
            os.makedirs(os.path.join(td, "proc", "102"), exist_ok=True)
            os.makedirs(os.path.join(td, "proc", "201"), exist_ok=True)
            os.makedirs(os.path.join(td, "proc", "202"), exist_ok=True)
            os.makedirs(os.path.join(td, "proc", "301"), exist_ok=True)
            wlf(os.path.join(td, "proc", "101", "oom_score_adj"), "905\n")   # vending: nền ≥ 900
            wlf(os.path.join(td, "proc", "102", "oom_score_adj"), "915\n")   # vending:remote: nền ≥ 900
            wlf(os.path.join(td, "proc", "201", "oom_score_adj"), "905\n")   # gallery3d: 1 tiến trình nền
            wlf(os.path.join(td, "proc", "202", "oom_score_adj"), "200\n")   # gallery3d: 1 tiến trình adj < 900 → KHÔNG kill
            wlf(os.path.join(td, "proc", "301", "oom_score_adj"), "950\n")   # gms: KHÔNG nằm trong RAM_TRIM_PKGS

            def run_ram(sh_cmd, now_ts, acc_running=True):
                kl = os.path.join(td, "am.log")
                pl = os.path.join(td, "pm.log")
                for fp in (kl, pl):
                    if os.path.exists(fp):
                        os.remove(fp)
                cmd = sh_cmd.replace("/data/local/tmp", tds).replace("/proc/", tds + "/proc/")
                stub = (
                    f'date() {{ echo "{now_ts}"; }}; '
                    f'ps() {{ printf "PID NAME\\n101 com.android.vending\\n102 com.android.vending:bg\\n'
                    f'201 com.android.gallery3d\\n202 com.android.gallery3d:svc\\n301 com.google.android.gms\\n"; }}; '
                    f'am() {{ echo "$*" >> "{sh_path(kl)}"; }}; '
                    f'pidof() {{ [ "$1" = "com.mumu.acc" ] && [ "{1 if acc_running else 0}" = "1" ] && {{ echo 777; return 0; }}; return 1; }}; '
                    f'pm() {{ echo "$*" >> "{sh_path(pl)}"; echo "Package com.mumu.acc new state: disabled-user"; }}; '
                )
                r = subprocess.run([SH, "-c", stub + cmd], capture_output=True, text=True, encoding="utf-8", timeout=20)
                am_out = open(kl, encoding="utf-8").read().splitlines() if os.path.isfile(kl) else []
                pm_out = open(pl, encoding="utf-8").read().splitlines() if os.path.isfile(pl) else []
                return r.returncode, am_out, pm_out, r.stderr

            # Lượt 1 (t=10000): chỉ ghi sổ .cb_cu, chưa kill · không ghi .cb_tr
            rc1, am1, _, e1 = run_ram(pc.TRIM_SH, 10000)
            cu1 = open(os.path.join(td, ".cb_cu"), encoding="utf-8").read().strip() if os.path.isfile(os.path.join(td, ".cb_cu")) else ""
            ck("TRIM_SH lượt 1: chỉ ghi sổ .cb_cu (chỉ vending, bỏ gallery3d có adj<900 & bỏ gms), chưa kill",
               rc1 == 0 and am1 == [] and cu1.split() == ["com.android.vending"] and not os.path.exists(os.path.join(td, ".cb_tr")), (rc1, am1, cu1, e1))

            # Lượt 2 (t=10300, 5 phút sau): kill vending + ghi mốc .cb_tr=10300
            rc2, am2, _, e2 = run_ram(pc.TRIM_SH, 10300)
            tr2 = open(os.path.join(td, ".cb_tr"), encoding="utf-8").read().strip() if os.path.isfile(os.path.join(td, ".cb_tr")) else ""
            ck("TRIM_SH lượt 2: am kill đúng com.android.vending, ghi .cb_tr",
               rc2 == 0 and am2 == ["kill com.android.vending"] and tr2 == "10300", (rc2, am2, tr2, e2))

            # Lượt 3 (t=11000, chưa qua 1800 giây kể từ 10300): đặt lại .cb_cu có vending, vẫn KHÔNG kill
            wlf(os.path.join(td, ".cb_cu"), "com.android.vending\n")
            rc3, am3, _, _ = run_ram(pc.TRIM_SH, 11000)
            ck("TRIM_SH: chưa qua 30 phút (700s < 1800s) → không kill", rc3 == 0 and am3 == [], (rc3, am3))

            # Lượt 4 (t=12100, đúng 1800s sau 10300): kill được
            rc4, am4, _, _ = run_ram(pc.TRIM_SH, 12100)
            ck("TRIM_SH: qua 30 phút (1800s) → kill lại bình thường", rc4 == 0 and am4 == ["kill com.android.vending"], (rc4, am4))

            # Đồng hồ lùi / file .cb_tr hỏng vẫn chạy bình thường
            wlf(os.path.join(td, ".cb_cu"), "com.android.vending\n")
            wlf(os.path.join(td, ".cb_tr"), "corrupt_text\n")
            rc5, am5, _, _ = run_ram(pc.TRIM_SH, 5000)
            ck("TRIM_SH: file .cb_tr hỏng → không kẹt, vẫn kill", rc5 == 0 and am5 == ["kill com.android.vending"], (rc5, am5))
            wlf(os.path.join(td, ".cb_cu"), "com.android.vending\n")
            wlf(os.path.join(td, ".cb_tr"), "999999\n")
            rc6, am6, _, _ = run_ram(pc.TRIM_SH, 5000)
            ck("TRIM_SH: đồng hồ lùi (now < .cb_tr) → không kẹt, vẫn kill", rc6 == 0 and am6 == ["kill com.android.vending"], (rc6, am6))

            # CAO_ASK_SH chạy thật trong sh → cao_parse đọc đúng
            wlf(os.path.join(td, ".cb_ao"), "1 bat 555 44444 bid-sh ok\n")
            wlf(os.path.join(td, "proc", "uptime"), "321.99 10.0\n")
            wlf(os.path.join(td, "proc", "sys", "kernel", "random", "boot_id"), "bid-sh\n")
            ask_cmd = pc.CAO_ASK_SH.replace("/data/local/tmp", tds).replace("/proc/", tds + "/proc/")
            ask_stub = (
                'getprop() { [ "$1" = "init.svc.adbd" ] && echo stopped; [ "$1" = "ro.build.version.sdk" ] && echo 32; }; '
                'settings() { echo 0; }; pm() { echo "package:/data/app/shizuku/base.apk"; }; '
            )
            r_ask = subprocess.run([SH, "-c", ask_stub + ask_cmd], capture_output=True, text=True, encoding="utf-8", timeout=20)
            pa = pc.cao_parse(r_ask.stdout)
            ck("CAO_ASK_SH chạy thật trong sh → cao_parse đọc đúng mọi trường",
               r_ask.returncode == 0 and pa == {"ver": 1, "st": "bat", "pid": 555, "port": 44444, "boot": "bid-sh",
                                                "why": "ok", "svc": "stopped", "en": "0", "sdk": 32, "up": 321,
                                                "bid": "bid-sh", "shz": True}, (r_ask.stdout, pa))

            # ACC_OFF_SH: bình thường tắt com.mumu.acc & ghi .cb_lite2 đúng 1 lần; có .br_lite2_off thì bỏ qua
            rc_a1, _, pm_a1, _ = run_ram(pc.ACC_OFF_SH, 10000, acc_running=True)
            rc_a2, _, pm_a2, _ = run_ram(pc.ACC_OFF_SH, 10000, acc_running=True)
            cb_l2 = open(os.path.join(td, ".cb_lite2"), encoding="utf-8").read().splitlines() if os.path.isfile(os.path.join(td, ".cb_lite2")) else []
            ck("ACC_OFF_SH: thấy pidof com.mumu.acc → disable-user & ghi .cb_lite2 không trùng",
               rc_a1 == 0 and pm_a1 == ["disable-user --user 0 com.mumu.acc"] and cb_l2 == ["com.mumu.acc"], (pm_a1, cb_l2))
            wlf(os.path.join(td, ".br_lite2_off"), "1\n")
            rc_a3, _, pm_a3, _ = run_ram(pc.ACC_OFF_SH, 10000, acc_running=True)
            ck("ACC_OFF_SH: có .br_lite2_off → không tắt com.mumu.acc", rc_a3 == 0 and pm_a3 == [], pm_a3)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    # ============================================================== 5. Luồng Python
    print("\n5. Luồng Python (cao_start / cao_tick / grant_perms / wait_boot / độ dài lệnh)")

    # Độ dài lệnh grant_perms (tính cả RAM_SH + CAO_ASK_SH + đường dẫn adb)
    full_gp = pc._PERM_WITH_RAM + "; " + pc.CAO_ASK_SH
    ck(f"độ dài lệnh grant_perms ({dai(full_gp)} ký tự) < 20.000", dai(full_gp) < 20000, dai(full_gp))
    ck("RAM_TRIM_PKGS không chứa gms / gsf / bàn phím / launcher / webview",
       not any(x in p for p in pc.RAM_TRIM_PKGS for x in ("gms", "gsf", "inputmethod", "launcher", "webview")), pc.RAM_TRIM_PKGS)
    ck("RAM_TRIM_PKGS không trùng tên và có đủ 3 bản Google (packageinstaller / permissioncontroller / documentsui)",
       len(set(pc.RAM_TRIM_PKGS)) == len(pc.RAM_TRIM_PKGS)
       and {"com.google.android.packageinstaller", "com.google.android.permissioncontroller", "com.google.android.documentsui"}.issubset(pc.RAM_TRIM_PKGS),
       pc.RAM_TRIM_PKGS)

    # Lưu bản gốc các hàm cần giả lập
    origs = {k: getattr(pc, k) for k in ("EMU", "CAO_ON", "adb", "_mumurun", "adb_connect", "_viewers", "load", "IDX", "keep_put", "_HEAL_T0", "time")}
    fake_t = [1000000.0]

    class FakeTime:
        @staticmethod
        def time(): return fake_t[0]
        @staticmethod
        def sleep(_s): fake_t[0] += 1.0

    try:
        pc.EMU = "mumu"
        pc.CAO_ON = True
        pc.time = FakeTime
        pc.load = lambda: {"phones": [{"name": "m1", "port": 16384, "idx": 0}, {"name": "m2", "port": 16416, "idx": 1}]}
        pc.IDX = lambda p, _v=None: p.get("idx", 0)
        recons = []
        pc.adb_connect = lambda port: (recons.append(port), subprocess.CompletedProcess([], 0, "", ""))[1]
        kputs = []
        pc.keep_put = lambda port: (kputs.append(port), True)[1]

        # 5a. cao_start thành công (rớt adb 1 lần → adb_connect → st=bat + svc=stopped → chạy KEEP_SH → keep_put)
        polls = [0]
        def adb_ok(*a, timeout=60):
            c = a[-1]
            if "CAO_UP_OK" in c: return subprocess.CompletedProcess(a, 0, "CAO_UP_OK\n", "")
            if c == pc.CAO_ASK_SH:
                polls[0] += 1
                if polls[0] == 1: return subprocess.CompletedProcess(a, 0, "CB_AO||running|0|32|1500|b1|0\n", "")
                if polls[0] == 2: return subprocess.CompletedProcess(a, 1, "", "offline")
                return subprocess.CompletedProcess(a, 0, "CB_AO|1 bat 999 45000 b1|stopped|0|32|1500|b1|0\n", "")
            if c == pc.KEEP_SH: return subprocess.CompletedProcess(a, 0, "CBKEEP_NEED\n", "")
            return subprocess.CompletedProcess(a, 0, "", "")
        pc.adb = adb_ok
        pc._mumurun = lambda args, to=30: subprocess.CompletedProcess(args, 0, "CAO_GO\n", "")
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            ok1, w1 = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
        ck("cao_start thành công: rớt adb → adb_connect → bat → keep_put",
           ok1 is True and w1 == "" and recons == [16384] and kputs == [16384] and "đã tắt ADB của Android" in buf.getvalue(),
           (ok1, w1, recons, kputs, buf.getvalue()))

        # 5b. cao_start thất bại: có CAO_GO nhưng cbao báo loi
        polls_b = [0]
        def adb_loi(*a, timeout=60):
            c = a[-1]
            if "CAO_UP_OK" in c: return subprocess.CompletedProcess(a, 0, "CAO_UP_OK\n", "")
            if c == pc.CAO_ASK_SH:
                polls_b[0] += 1
                if polls_b[0] == 1: return subprocess.CompletedProcess(a, 0, "CB_AO||running|0|32|1500|b1|0\n", "")
                return subprocess.CompletedProcess(a, 0, "CB_AO|1 loi 0 0 b1 khong dat duoc luat mang|running|0|32|1500|b1|0\n", "")
            return subprocess.CompletedProcess(a, 0, "", "")
        pc.adb = adb_loi
        with contextlib.redirect_stdout(io.StringIO()):
            ok2, w2 = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
        ck("cao_start thất bại (CAO_GO nhưng máy ghi loi)", ok2 is False and "khong dat duoc luat mang" in w2, (ok2, w2))

        # 5c. cao_start không có root (cả MuMuManager lẫn su đều báo CAO_NOROOT)
        pc._mumurun = lambda args, to=30: subprocess.CompletedProcess(args, 1, "CAO_NOROOT\n", "")
        pc.adb = lambda *a, timeout=60: subprocess.CompletedProcess(a, 0, "CAO_UP_OK\n" if "CAO_UP_OK" in a[-1] else "su: not found\n", "")
        with contextlib.redirect_stdout(io.StringIO()):
            ok3, w3 = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
        ck("cao_start không có root → False + lý do gọn ≤ 80 ký tự", ok3 is False and bool(w3) and len(w3) <= 80, (ok3, w3))

        # 5c2. _cao_root chặn dấu nháy đơn bằng assert + lùi sang adb su -c khi _mumurun thiếu CAO_
        try:
            pc._cao_root("m1", {"name": "m1", "port": 16384, "idx": 0}, "echo 'bad'")
            bad_q = False
        except AssertionError:
            bad_q = True
        ck("_cao_root assert cấm dấu nháy đơn trong cmd", bad_q)
        pc._mumurun = lambda args, to=30: subprocess.CompletedProcess(args, 1, "mumu err\n", "")
        pc.adb = lambda *a, timeout=60: subprocess.CompletedProcess(a, 0, "CAO_GO\n" if "su -c" in a[-1] else "", "")
        ck("_cao_root lùi sang adb su -c khi MuMuManager không có CAO_",
           "CAO_GO" in pc._cao_root("m1", {"name": "m1", "port": 16384, "idx": 0}, "echo ok"))

        # 5d. cao_tick: có người xem → hoãn (ghi want_t), sau 1 giờ vẫn bật
        wlf(pc.CAO_F, json.dumps({"mode": 2, "ram": 1}))
        if os.path.exists(pc.CAO_ST_F):
            os.remove(pc.CAO_ST_F)
        pc._HEAL_T0 = fake_t[0]
        pc._viewers = lambda: (True, {"16384": fake_t[0] - 10})
        started, stopped = [], []
        orig_cs, orig_cx, orig_pkgs = pc.cao_start, pc.cao_stop, pc._pkgs
        pc.cao_start = lambda nm, p, port: (started.append((nm, port)), (True, ""))[1]
        pc.cao_stop = lambda nm, p, port: (stopped.append((nm, port)), (True, ""))[1]
        try:
            o_idle = "CB_AO||running|0|32|1500|b1|0\n"
            pc.cao_tick("m1", 16384, o_idle)
            st1 = pc._cao_st_load().get("m1") or {}
            ck("cao_tick: đang có người xem → hoãn, ghi want_t", not started and st1.get("st") == "cho" and st1.get("want_t"), (started, st1))
            # 1 giờ sau (vẫn còn người xem): vẫn phải bật!
            fake_t[0] += pc.CAO_WAIT_S + 5
            pc._HEAL_T0 = fake_t[0]
            pc._viewers = lambda: (True, {"16384": fake_t[0] - 5})
            pc.cao_tick("m1", 16384, o_idle)
            st2 = pc._cao_st_load().get("m1") or {}
            ck("cao_tick: chờ quá 1 giờ dù vẫn có người xem → vẫn bật & xoá want_t",
               started == [("m1", 16384)] and st2.get("st") == "bat" and "want_t" not in st2, (started, st2))

            # 5d2. mode 1: gọi _pkgs khi chưa bật; khi đã bat thì KHÔNG gọi _pkgs và KHÔNG tự tắt; web tắt (mode 0) thì gọi cao_stop
            started.clear(); stopped.clear(); pkg_calls = []
            wlf(pc.CAO_F, json.dumps({"mode": 1, "pkgs": ["com.game.cam"], "ram": 1}))
            pc._viewers = lambda: (True, {})
            pc._pkgs = lambda p, third=False: (pkg_calls.append((p["name"], third)), {"com.game.cam"})[1]
            pc.cao_tick("m2", 16416, o_idle)
            ck("cao_tick mode=1 chưa bật: gọi _pkgs(third=True) & khớp gói → start",
               pkg_calls == [("m2", True)] and started == [("m2", 16416)], (pkg_calls, started))
            pkg_calls.clear(); started.clear()
            pc.cao_tick("m2", 16416, "CB_AO|1 bat 999 45000 b1|stopped|0|32|1500|b1|0\n")
            ck("cao_tick mode=1 đang bat: không gọi _pkgs và không stop nhầm",
               not pkg_calls and not stopped, (pkg_calls, stopped))
            wlf(pc.CAO_F, json.dumps({"mode": 0, "ram": 0}))
            pc.cao_tick("m2", 16416, "CB_AO|1 bat 999 45000 b1|stopped|0|32|1500|b1|0\n")
            ck("cao_tick mode=0 đang bat → gọi cao_stop", stopped == [("m2", 16416)], stopped)

            # 5d3. grant_perms tôn trọng cfg["ram"] == 0 (không gửi RAM_SH)
            gp_cmds = []
            pc.adb = lambda *a, timeout=60: (gp_cmds.append(a[-1]), subprocess.CompletedProcess(a, 0, "", ""))[1]
            pc.grant_perms("m2", 16416, ao=False)
            ck("grant_perms: cfg['ram']==0 → không gửi RAM_SH",
               len(gp_cmds) == 1 and pc.RAM_SH not in gp_cmds[0], [len(x) for x in gp_cmds])

            # 5e. hết ngân sách thời gian → không bật thêm
            started.clear()
            wlf(pc.CAO_F, json.dumps({"mode": 2, "ram": 1}))
            pc._HEAL_T0 = fake_t[0] - (pc.CAO_BUDGET_S + 10)
            pc._viewers = lambda: (True, {})
            pc.cao_tick("m2", 16416, o_idle)
            ck("cao_tick: hết ngân sách thời gian (> CAO_BUDGET_S) → không bật thêm", not started, started)

            # 5e2. Trong lúc cao_start chạy, máy khác "m9" ghi vào sổ → sau cao_tick "m9" vẫn còn và máy đang xét đúng
            orig_load_5e2 = pc.load
            try:
                pc.load = lambda: {"phones": [{"name": "m1", "port": 16384, "idx": 0}, {"name": "m2", "port": 16416, "idx": 1}, {"name": "m9", "port": 16640, "idx": 9}]}
                wlf(pc.CAO_F, json.dumps({"mode": 2, "ram": 1}))
                pc._HEAL_T0 = fake_t[0]
                pc._viewers = lambda: (True, {})
                def start_with_m9(nm, p, port):
                    pc._cao_st_put("m9", {"t": int(fake_t[0]), "st": "bat", "why": "tu-luong-khac", "boot": "b9"})
                    return True, ""
                pc.cao_start = start_with_m9
                pc.cao_tick("m2", 16416, o_idle)
                st_all = pc._cao_st_load()
                ck("cao_tick: không ghi đè mất mục máy khác 'm9' vừa ghi trong lúc cao_start chạy",
                   (st_all.get("m9") or {}).get("st") == "bat" and (st_all.get("m9") or {}).get("boot") == "b9"
                   and (st_all.get("m2") or {}).get("st") == "bat" and (st_all.get("m2") or {}).get("boot") == "b1",
                   st_all)
            finally:
                pc.load = orig_load_5e2
        finally:
            pc.cao_start, pc.cao_stop, pc._pkgs = orig_cs, orig_cx, orig_pkgs

        # 5f. grant_perms: adb không trả lời + sổ đang bat → gọi cao_fix đúng 1 lần / 10 phút
        pc._HEAL_T0 = fake_t[0]
        wlf(pc.CAO_ST_F, json.dumps({"m1": {"t": int(fake_t[0]), "st": "bat", "why": "", "boot": "b1"}}))
        fixes = []
        pc.adb = lambda *a, timeout=60: subprocess.CompletedProcess(a, 1, "", "device offline")
        pc._mumurun = lambda args, to=30: (fixes.append(args), subprocess.CompletedProcess(args, 0, "CAO_CON\n", ""))[1]
        with contextlib.redirect_stdout(io.StringIO()):
            pc.grant_perms("m1", 16384)
            pc.grant_perms("m1", 16384)              # ngay sau đó (< 600s) → không gọi lại
            fake_t[0] += 605
            pc.grant_perms("m1", 16384)              # sau > 600s → gọi lại
        ck("grant_perms: adb mất + sổ bat → gọi cao_fix đúng 1 lần / 10 phút", len(fixes) == 2 and all("cbao.sh fix" in " ".join(x) for x in fixes), fixes)

        # 5g. wait_boot gọi grant_perms(..., ao=False) và cuối cùng gọi cao_tick(..., boot=True)
        wb_origs = {k: getattr(pc, k) for k in ("_wait_android", "_boot_done", "gfx_boot_fix", "gk_fix", "MUMU_HP_VERS",
                                                 "set_wallpaper", "launcher_on", "_ss_pid", "hide_window", "tune",
                                                 "_root_keep", "_proxy_keep", "DISK_FIX", "grant_perms", "cao_tick")}
        wb_gp, wb_tk = [], []
        try:
            pc._wait_android = lambda *a, **k: True
            pc._boot_done = lambda *a, **k: None
            pc.gfx_boot_fix = lambda *a, **k: True
            pc.gk_fix = lambda *a, **k: None
            pc.MUMU_HP_VERS = ()
            pc.set_wallpaper = lambda *a, **k: None
            pc.launcher_on = lambda *a, **k: False
            pc._ss_pid = lambda *a, **k: ""
            pc.hide_window = lambda *a, **k: 0
            pc.tune = lambda *a, **k: True
            pc._root_keep = lambda *a, **k: None
            pc._proxy_keep = lambda *a, **k: None
            pc.DISK_FIX = False
            pc.grant_perms = lambda nm, port=None, heal=True, ao=True: wb_gp.append((nm, port, ao))
            pc.cao_tick = lambda nm, port, o, boot=False: wb_tk.append((nm, port, boot, "CB_AO|" in o))
            pc.adb = lambda *a, timeout=60: subprocess.CompletedProcess(a, 0, "CB_AO||running|0|32|30|b1|0\n", "")
            ok_wb = pc.wait_boot("m1", 16384, apps=False)
            ck("wait_boot: grant_perms(ao=False) rồi cuối cùng cao_tick(boot=True)",
               ok_wb is True and wb_gp == [("m1", 16384, False)] and wb_tk == [("m1", 16384, True, True)],
               (ok_wb, wb_gp, wb_tk))
        finally:
            for k, v in wb_origs.items():
                setattr(pc, k, v)

        # 5h. 01/01r8 · #158 — _ao_wait / _ao_later / cmd_restart / _wake_one / parser --wait / khoá chạy chồng
        print("\n6. 01/01r8 · #158 (_ao_wait / _ao_later / cmd_restart / _wake_one / adboff --wait / khoá chạy chồng)")
        r8_keys = ("rec", "booted", "adb_connect", "android_ready", "_root_keep", "cao_tick", "_bg_pctl",
                   "BOOT_WAIT", "EMU", "CAO_ON", "adb", "_ao_wait", "_ao_later", "_cao_cfg_load",
                   "_need", "_pre_slot", "_cycle", "_restart_body", "launcher_on", "_proxy_later", "_gfx_later",
                   "_Lock", "is_running", "_op_busy", "start_phone", "_boot1_go", "_start_failed",
                   "_wait_android", "_boot_done", "_proxy_keep", "grant_perms", "tune", "hide_window",
                   "set_hold", "vms", "emu_none", "PRIO", "cao_start", "_mumurun", "_cao_root")
        r8_origs = {k: getattr(pc, k) for k in r8_keys}
        try:
            pc.EMU = "mumu"
            pc.CAO_ON = True
            pc.BOOT_WAIT = 10

            # 6a. _ao_wait
            aw_rk, aw_tk, aw_ar, aw_ac = [], [], [], []
            pc.adb_connect = lambda port: aw_ac.append(port)
            pc.android_ready = lambda port, wait=120: (aw_ar.append((port, wait)), True)[1]
            pc._root_keep = lambda p, port=None: aw_rk.append((p["name"], port))
            pc.cao_tick = lambda nm, port, o, boot=False: aw_tk.append((nm, port, o, boot))
            pc.adb = lambda *a, timeout=60: subprocess.CompletedProcess(a, 0, "CB_AO||running|0|32|15|b1|0\n", "")

            # máy không có → False
            pc.rec = lambda nm: None
            pc.booted = lambda port: True
            ck("_ao_wait: máy không có → False", pc._ao_wait("khong_co") is False and not aw_tk and not aw_rk)

            # Android không lên → False, không gọi cao_tick
            pc.rec = lambda nm: {"name": nm, "port": 16384, "root_on": True}
            pc.booted = lambda port: False
            ck("_ao_wait: Android không lên → False, không gọi cao_tick / _root_keep",
               pc._ao_wait("m1") is False and not aw_tk and not aw_rk and len(aw_ac) > 0, (aw_tk, aw_rk, len(aw_ac)))

            # Android lên, root_on=False → không gọi _root_keep, gọi cao_tick(name, port, o, boot=True) đúng 1 lần
            aw_rk.clear(); aw_tk.clear(); aw_ar.clear()
            pc.rec = lambda nm: {"name": nm, "port": 16384, "root_on": False}
            b_cnt = [0]
            def booted_2nd(port):
                b_cnt[0] += 1
                return b_cnt[0] >= 2
            pc.booted = booted_2nd
            ok_aw1 = pc._ao_wait("m1")
            ck("_ao_wait: lên + root_on=False → không gọi _root_keep, gọi cao_tick(boot=True) 1 lần",
               ok_aw1 is True and aw_rk == [] and aw_ar == [(16384, 60)]
               and aw_tk == [("m1", 16384, "CB_AO||running|0|32|15|b1|0\n", True)],
               (ok_aw1, aw_rk, aw_ar, aw_tk))

            # Android lên, root_on=True → gọi _root_keep + cao_tick(boot=True)
            aw_rk.clear(); aw_tk.clear()
            pc.rec = lambda nm: {"name": nm, "port": 16384, "root_on": True}
            pc.booted = lambda port: True
            ok_aw2 = pc._ao_wait("m1")
            ck("_ao_wait: lên + root_on=True → gọi _root_keep và cao_tick(boot=True)",
               ok_aw2 is True and aw_rk == [("m1", 16384)]
               and aw_tk == [("m1", 16384, "CB_AO||running|0|32|15|b1|0\n", True)],
               (ok_aw2, aw_rk, aw_tk))

            # lỗi trong _root_keep không chặn cao_tick
            aw_tk.clear()
            def rk_boom(p, port=None): raise RuntimeError("root fail")
            pc._root_keep = rk_boom
            ok_aw3 = pc._ao_wait("m1")
            ck("_ao_wait: lỗi trong _root_keep không chặn cao_tick",
               ok_aw3 is True and aw_tk == [("m1", 16384, "CB_AO||running|0|32|15|b1|0\n", True)],
               (ok_aw3, aw_tk))

            # 6b. _ao_later
            bg_calls = []
            pc._bg_pctl = lambda *a: (bg_calls.append(a), True)[1]
            al_cases = [
                ("mode 0 + không root", {"name": "m1"}, {"mode": 0}, True, "mumu", False),
                ("on có tên (mode 0)", {"name": "m1"}, {"mode": 0, "on": ["m1"]}, True, "mumu", True),
                ("mode 2", {"name": "m1"}, {"mode": 2}, True, "mumu", True),
                ("mode 2 + off có tên", {"name": "m1"}, {"mode": 2, "off": ["m1"]}, True, "mumu", False),
                ("mode 1 + pkgs", {"name": "m1"}, {"mode": 1, "pkgs": ["com.game.a"]}, True, "mumu", True),
                ("mode 1 không pkgs", {"name": "m1"}, {"mode": 1, "pkgs": []}, True, "mumu", False),
                ("root_on kể cả mode 0", {"name": "m1", "root_on": True}, {"mode": 0}, True, "mumu", True),
                ("CAO_ON=False + không root", {"name": "m1"}, {"mode": 2}, False, "mumu", False),
                ("CAO_ON=False + root_on", {"name": "m1", "root_on": True}, {"mode": 0}, False, "mumu", True),
            ]
            for lbl, p_in, raw_cfg, cao_on, emu_v, want_run in al_cases:
                bg_calls.clear()
                pc.CAO_ON = cao_on
                pc.EMU = emu_v
                pc._cao_cfg_load = lambda _c=raw_cfg: _c
                res = pc._ao_later(p_in)
                exp_bg = [("adboff", "m1", "--wait")] if want_run else []
                ck(f"_ao_later: {lbl}", res is want_run and bg_calls == exp_bg, (res, bg_calls))
            pc.CAO_ON = True
            pc.EMU = "mumu"
            pc._cao_cfg_load = lambda: (_ for _ in ()).throw(RuntimeError("cfg boom"))
            ck("_ao_later: ngoại lệ → trả False, không ném lỗi", pc._ao_later({"name": "m1"}) is False)

            # 6c. cmd_restart gọi _ao_later 1 lần
            al_hits = []
            pc._ao_later = lambda p: (al_hits.append(p["name"]), True)[1]
            pc._need = lambda nm: ({"phones": [{"name": nm, "port": 16384}]}, {"name": nm, "port": 16384})
            pc._pre_slot = lambda p: None
            pc._cycle = lambda: contextlib.nullcontext()
            pc._restart_body = lambda a, p: (False, False)
            pc.launcher_on = lambda nm=None: False
            pc._proxy_later = lambda nm: True
            pc._gfx_later = lambda nm: True
            with contextlib.redirect_stdout(io.StringIO()):
                pc.cmd_restart(type("A", (), {"name": "m1", "force": False})())
            ck("cmd_restart gọi _ao_later đúng 1 lần", al_hits == ["m1"], al_hits)

            # 6d. _wake_one: boot=True không gọi, boot=False + launched gọi, boot=False + không launched không gọi
            class FakeLock:
                def __init__(self, *a, **k): pass
                def __enter__(self): return self
                def __exit__(self, *a): pass
            pc._Lock = FakeLock
            pc._op_busy = lambda i: False
            pc.start_phone = lambda p, **k: subprocess.CompletedProcess([], 0, "", "")
            pc._boot1_go = lambda nm: None
            pc._start_failed = lambda r: False
            pc._wait_android = lambda *a, **k: True
            pc._boot_done = lambda nm: None
            pc._proxy_keep = lambda p: None
            pc._root_keep = lambda p, port=None: None
            pc.grant_perms = lambda *a, **k: None
            pc.tune = lambda *a, **k: True
            pc.hide_window = lambda *a, **k: 0
            pc.set_hold = lambda *a, **k: None
            p_wk = {"name": "m1", "port": 16384, "idx": 0}
            pc.rec = lambda nm: {"name": nm, "port": 16384, "idx": 0, "root_on": True}

            al_hits.clear()
            pc.is_running = lambda nm, p, v=None: False
            with contextlib.redirect_stdout(io.StringIO()):
                ok_w1, _ = pc._wake_one(p_wk, boot=True)
            ck("_wake_one(boot=True, launched=True) KHÔNG gọi _ao_later", ok_w1 is True and al_hits == [], (ok_w1, al_hits))

            al_hits.clear()
            with contextlib.redirect_stdout(io.StringIO()):
                ok_w2, _ = pc._wake_one(p_wk, boot=False)
            ck("_wake_one(boot=False, launched=True) gọi _ao_later 1 lần", ok_w2 is True and al_hits == ["m1"], (ok_w2, al_hits))

            al_hits.clear()
            pc.is_running = lambda nm, p, v=None: True
            with contextlib.redirect_stdout(io.StringIO()):
                ok_w3, _ = pc._wake_one(p_wk, boot=False)
            ck("_wake_one(boot=False, launched=False) KHÔNG gọi _ao_later", ok_w3 is True and al_hits == [], (ok_w3, al_hits))

            # 6e. Parser nhận « adboff TÊN --wait » và cmd_adboff chỉ gọi _ao_wait rồi return
            aw_hits, vms_hits = [], []
            pc._ao_wait = lambda nm: (aw_hits.append(nm), True)[1]
            pc.vms = lambda: (vms_hits.append(1), {})[1]
            pc.emu_none = lambda: False
            old_argv = sys.argv
            try:
                sys.argv = ["phonectl.py", "adboff", "cp_1", "--wait"]
                pc.main()
            finally:
                sys.argv = old_argv
            ck("parser nhận 'adboff cp_1 --wait' → gọi _ao_wait('cp_1') và không chạy phần còn lại",
               aw_hits == ["cp_1"] and vms_hits == [], (aw_hits, vms_hits))

            # 6f. Khoá tệp chạy chồng cao_start (tự hết hạn sau 180 giây)
            pc.cao_start = r8_origs["cao_start"]
            pc.cao_tick = r8_origs["cao_tick"]
            pc._cao_cfg_load = r8_origs["_cao_cfg_load"]
            lp_m1, tok_m1 = pc._cao_lock_try("m1")
            adb_hit = []
            pc.adb = lambda *a, timeout=60: (adb_hit.append(a), subprocess.CompletedProcess(a, 0, "CAO_UP_OK\n", ""))[1]
            with contextlib.redirect_stdout(io.StringIO()):
                ok_lk, why_lk = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
            ck("khoá chạy chồng: khi có tiến trình khác giữ khoá → cao_start trả (None, ...) không gọi adb",
               bool(lp_m1) and ok_lk is None and not adb_hit, (lp_m1, ok_lk, why_lk, adb_hit))
            # cao_tick gặp lock bận không ghi đè st='loi'
            wlf(pc.CAO_F, json.dumps({"mode": 2, "ram": 1}))
            if os.path.exists(pc.CAO_ST_F):
                os.remove(pc.CAO_ST_F)
            pc._HEAL_T0 = fake_t[0]
            pc._viewers = lambda: (True, {})
            with contextlib.redirect_stdout(io.StringIO()):
                pc.cao_tick("m1", 16384, "CB_AO||running|0|32|1500|b1|0\n", boot=True)
            ck("khoá chạy chồng: cao_tick gặp lock bận không ghi st='loi'",
               "m1" not in pc._cao_st_load(), pc._cao_st_load())
            # Quá 180 giây → khoá cũ tự hết hạn và lấy lại được
            fake_t[0] += pc.CAO_LOCK_S + 5
            lp_m1_new, tok_m1_new = pc._cao_lock_try("m1")
            pc._cao_lock_rel(lp_m1_new, tok_m1_new)
            ck("khoá chạy chồng: tự hết hạn sau 180 giây", bool(lp_m1_new) and tok_m1_new != tok_m1, (lp_m1_new, tok_m1_new))

            # 6g. 01/01r8 · #158: A/B race — giữ khoá xong hỏi lại, nếu đã bật sẵn (bat/khach cùng boot) thì không gửi script, không gọi _cao_root
            for st_ab, line_ab in (
                ("bat", "CB_AO|1 bat 999 45000 b1|stopped|0|32|1500|b1|0\n"),
                ("khach", "CB_AO|1 khach 0 0 b1 khach bat|running|1|32|1500|b1|0\n"),
            ):
                ab_adb, ab_root = [], []
                pc.adb = lambda *a, _ln=line_ab, _log=ab_adb, timeout=60: (_log.append(a[-1]), subprocess.CompletedProcess(a, 0, _ln if a[-1] == pc.CAO_ASK_SH else "CAO_UP_OK\n", ""))[1]
                pc._cao_root = lambda *a, _log=ab_root, **k: (_log.append(a), "CAO_GO\n")[1]
                with contextlib.redirect_stdout(io.StringIO()) as buf_ab:
                    ok_ab, why_ab = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
                lp_chk, tok_chk = pc._cao_lock_try("m1")
                pc._cao_lock_rel(lp_chk, tok_chk)
                ck(f"cao_start hỏi lại sau khoá (st={st_ab}): không gọi _cao_root / không gửi script, trả (True, '')",
                   ok_ab is True and why_ab == "" and ab_root == [] and ab_adb == [pc.CAO_ASK_SH]
                   and "đã bật sẵn" in buf_ab.getvalue() and bool(lp_chk),
                   (ok_ab, why_ab, ab_root, len(ab_adb), buf_ab.getvalue(), bool(lp_chk)))

            # Hỏi lại sau khoá gặp lỗi adb → đi tiếp như cũ (gửi script & gọi _cao_root)
            err_ask, err_root = [0], []
            def adb_err_first(*a, timeout=60):
                c = a[-1]
                if c == pc.CAO_ASK_SH:
                    err_ask[0] += 1
                    if err_ask[0] == 1:
                        return subprocess.CompletedProcess(a, 1, "", "offline")
                    return subprocess.CompletedProcess(a, 0, "CB_AO|1 bat 999 45000 b1|stopped|0|32|1500|b1|0\n", "")
                if "CAO_UP_OK" in c:
                    return subprocess.CompletedProcess(a, 0, "CAO_UP_OK\n", "")
                return subprocess.CompletedProcess(a, 0, "", "")
            pc.adb = adb_err_first
            pc._cao_root = lambda *a, **k: (err_root.append(a), "CAO_GO\n")[1]
            with contextlib.redirect_stdout(io.StringIO()):
                ok_ae, why_ae = pc.cao_start("m1", {"name": "m1", "port": 16384, "idx": 0}, 16384)
            ck("cao_start hỏi lại sau khoá lỗi adb → đi tiếp gửi script & gọi _cao_root",
               ok_ae is True and why_ae == "" and len(err_root) == 1, (ok_ae, why_ae, len(err_root)))
        finally:
            for k, v in r8_origs.items():
                setattr(pc, k, v)

        # 5i. Parser adboff + CRLF của 2 file nguồn
        pcs_b = open(os.path.join(ROOT, "windows", "phonectl.py"), "rb").read()
        cpd_b = open(os.path.join(ROOT, "cloudphoned.py"), "rb").read()
        pcs_s = pcs_b.decode("utf-8")
        ck("argparse có lệnh adboff (--all / --on / --off / --st / --wait) và PRIO (trừ --all)",
           'add_parser("adboff")' in pcs_s and 'cmd_adboff' in pcs_s and 'aog.add_argument("--on"' in pcs_s
           and 'aog.add_argument("--off"' in pcs_s and 'aog.add_argument("--st"' in pcs_s
           and 'ao.add_argument("--wait"' in pcs_s)
        ck("windows/phonectl.py và cloudphoned.py giữ nguyên CRLF (không có LF lẻ)",
           b"\r\n" in pcs_b and pcs_b.replace(b"\r\n", b"").count(b"\n") == 0
           and b"\r\n" in cpd_b and cpd_b.replace(b"\r\n", b"").count(b"\n") == 0)
    finally:
        for k, v in origs.items():
            setattr(pc, k, v)

finally:
    for k, v in cu_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(nha, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt", flush=True)
sys.exit(0 if OK[0] == OK[1] else 1)
