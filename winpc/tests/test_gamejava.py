# -*- coding: utf-8 -*-
"""Thử tự cài CloudBlue Game Java cho VPS ảo hoá (cbgamejava.py + pcagent.py) KHÔNG cần mạng / msiexec thật.
   Chạy mọi máy (Windows + Linux):  python winpc/tests/test_gamejava.py"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, threading

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.dirname(HERE)
for p in (HERE, os.path.join(WINPC, "lib"), os.path.join(WINPC, "agent")):
    if p not in sys.path: sys.path.insert(0, p)

import cbcore as C                                    # noqa: E402
import cbgamejava as GJ                               # noqa: E402
import pcagent                                        # noqa: E402
from cbsys import GPT_DATA, GPT_ESP                   # noqa: E402
from fakesys import FakeSys                           # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:500])


def join_gj():
    for t in threading.enumerate():
        if t.name == "gamejava-heal": t.join(10)


class DummyHost:
    def __init__(self, ver="10.0.19045.3803"):
        self._ver = ver
    def hostname(self): return "VPS-TEST"
    def os_ver(self): return self._ver
    def os_name(self): return "Windows Server 2012 R2"
    def cpu(self): return ("Xeon", 4)
    def ram_gb(self): return 8.0
    def gpus(self): return []
    def lan_ip(self): return "10.0.0.5"
    def uptime(self): return 120
    def smbios(self): return {}
    def drivers(self): return None


def mk_win_fs(marker=None, extra_files=None):
    fs = FakeSys("uefi")
    d = fs.disk(0, 80, ssd=True, style="gpt")
    d.add(260, GPT_ESP, "FAT32")
    files = {"windows\\system32\\config\\system": b"x", "cloudbluepc\\cb.json": "{}"}
    if extra_files:
        files.update(extra_files)
    d.add(0, GPT_DATA, "NTFS", "Windows", "C", files=files)
    if marker:
        d.slots[1].vol.put("cloudbluepc\\" + marker, "ok")
    return fs


print("1. Hàm thuần (cbgamejava): find_javaw · gj_state · render_ps1 · ps1_bytes")

p_adopt = r"C:\Program Files\Eclipse Adoptium\jre-8.0.514.1-hotspot\bin\javaw.exe"
p_jhome = r"D:\CustomJava\bin\javaw.exe"
p_java64 = r"C:\Program Files\Java\jre1.8.0_431\bin\javaw.exe"
p_java32 = r"C:\Program Files (x86)\Java\jre1.8.0_431\bin\javaw.exe"


def mk_glob(mapping):
    return lambda pat: list(mapping.get(pat, []))


# 1a. find_javaw ưu tiên Eclipse Adoptium
ck("find_javaw: ưu tiên Adoptium jre-8* trước JAVA_HOME và Java\\jre*",
   GJ.find_javaw(
       exists=lambda p: p in (p_adopt, p_jhome, p_java64, p_java32),
       env={"JAVA_HOME": r"D:\CustomJava"},
       glob_fn=mk_glob({
           r"C:\Program Files\Eclipse Adoptium\jre-8*\bin\javaw.exe": [p_adopt],
           r"C:\Program Files\Java\jre*\bin\javaw.exe": [p_java64],
           r"C:\Program Files (x86)\Java\jre*\bin\javaw.exe": [p_java32],
       })) == p_adopt)

# 1b. find_javaw thứ tự 2: JAVA_HOME
ck("find_javaw: không có Adoptium → lấy %JAVA_HOME%\\bin\\javaw.exe",
   GJ.find_javaw(
       exists=lambda p: p in (p_jhome, p_java64, p_java32),
       env={"JAVA_HOME": r"D:\CustomJava\\"},
       glob_fn=mk_glob({
           r"C:\Program Files\Java\jre*\bin\javaw.exe": [p_java64],
           r"C:\Program Files (x86)\Java\jre*\bin\javaw.exe": [p_java32],
       })) == p_jhome)

# 1c. find_javaw thứ tự 3: Program Files\Java trước (x86)
ck("find_javaw: không có Adoptium / JAVA_HOME → Program Files\\Java trước rồi (x86); không có → None",
   GJ.find_javaw(
       exists=lambda p: p in (p_java64, p_java32),
       env={},
       glob_fn=mk_glob({
           r"C:\Program Files\Java\jre*\bin\javaw.exe": [p_java64],
           r"C:\Program Files (x86)\Java\jre*\bin\javaw.exe": [p_java32],
       })) == p_java64
   and GJ.find_javaw(
       exists=lambda p: p == p_java32,
       env={},
       glob_fn=mk_glob({
           r"C:\Program Files (x86)\Java\jre*\bin\javaw.exe": [p_java32],
       })) == p_java32
   and GJ.find_javaw(exists=lambda p: False, env={}, glob_fn=mk_glob({})) is None)

# 1d. gj_state đủ nhánh
ck("gj_state: đủ 4 nhánh (need / present / done / give_up sau 5 lần / JSON chuỗi / JSON hỏng)",
   GJ.gj_state(None, False) == "need"
   and GJ.gj_state(None, True) == "present"
   and GJ.gj_state({"ok": True, "ver": "1.0", "tries": 1}, True) == "done"
   and GJ.gj_state({"ok": True, "ver": "1.0", "tries": 1}, False) == "done"
   and GJ.gj_state('{"ok": true}', True) == "done"
   and GJ.gj_state({"ok": False, "tries": 1}, False) == "need"
   and GJ.gj_state({"ok": False, "tries": 4}, False) == "need"
   and GJ.gj_state({"ok": False, "tries": 5}, False) == "give_up"
   and GJ.gj_state({"ok": False, "tries": 6}, False) == "give_up"
   and GJ.gj_state({"ok": False, "tries": 5}, True) == "present"
   and GJ.gj_state("{hong", False) == "need")

# 1e. render_ps1
rendered = GJ.render_ps1()
leftover = re.findall(r"__[A-Z0-9_]+__", rendered)
ck("render_ps1: không còn chỗ giữ chỗ __..__ và chứa đủ URL / SHA / SIGNER / DIR / VER",
   not leftover
   and GJ.JRE_URL in rendered
   and GJ.JRE_SHA in rendered
   and GJ.JRE_SIGNER in rendered
   and GJ.ME_URL in rendered
   and GJ.ME_SHA in rendered
   and GJ.APP_DIR in rendered
   and GJ.LIB_DIR in rendered
   and GJ.GJ_VER in rendered,
   leftover)

# 1f. ps1_bytes BOM + CRLF
raw_ps1 = GJ.ps1_bytes()
ck("ps1_bytes: UTF-8 có BOM (EF BB BF) + toàn bộ xuống dòng là CRLF, giải mã lại khớp render_ps1",
   raw_ps1.startswith(b"\xef\xbb\xbf")
   and b"\r\n" in raw_ps1
   and re.search(rb"(?<!\r)\n", raw_ps1) is None
   and raw_ps1[3:].decode("utf-8").replace("\r\n", "\n") == rendered.replace("\r\n", "\n"))

# 1g. Kiểm luật PowerShell 4.0 (2012 R2)
ps4_bad = [tok for tok in ("::new(", "class ", "?.", "??", "using namespace") if tok in GJ.GUI_PS1]
ck("GUI_PS1: tuân thủ luật PowerShell 4.0 (không ::new(, class , ?., ??, using namespace)",
   not ps4_bad, ps4_bad)

# 1h. Kiểm không chứa emoji (ký tự > U+FFFF)
emojis = [ch for ch in GJ.GUI_PS1 if ord(ch) > 0xFFFF]
ck("GUI_PS1: không chứa emoji (tương thích font Windows Server 2012 R2)",
   not emojis, emojis[:5])


print("2. Chuỗi cài đặt (cbgamejava.install_win — hoàn toàn dùng mock trong RAM)")


class FakeVfs:
    def __init__(self, initial=None):
        self.files = {}
        self.dirs = set()
        self.writes = []
        self.removed = []
        for k, v in (initial or {}).items():
            self.files[k.lower()] = bytes(v)

    def exists(self, p):
        return str(p).lower() in self.files

    def read(self, p):
        k = str(p).lower()
        if k not in self.files:
            raise FileNotFoundError(p)
        return self.files[k]

    def write(self, p, data):
        raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self.files[str(p).lower()] = raw
        self.writes.append(str(p))

    def makedirs(self, p):
        self.dirs.add(str(p))

    def remove(self, p):
        k = str(p).lower()
        self.removed.append(str(p))
        self.files.pop(k, None)


# Tạo payload giả nhỏ (patch JRE_MIN_BYTES / JRE_SHA / ME_SIZE / ME_SHA tạm để chạy nhanh)
MSI_BODY = b"M" * 4096
MSI_SHA_FAKE = hashlib.sha256(MSI_BODY).hexdigest()
JAR_BODY = b"PK\x03\x04" + b"J" * 2044
JAR_SHA_FAKE = hashlib.sha256(JAR_BODY).hexdigest()

orig_vals = (GJ.JRE_MIN_BYTES, GJ.JRE_SHA, GJ.ME_SIZE, GJ.ME_SHA)
try:
    GJ.JRE_MIN_BYTES = 1024
    GJ.JRE_SHA = MSI_SHA_FAKE
    GJ.ME_SIZE = len(JAR_BODY)
    GJ.ME_SHA = JAR_SHA_FAKE

    def mk_env_glob():
        return {"SystemRoot": r"C:\Windows"}, mk_glob({r"C:\Program Files\Eclipse Adoptium\jre-8*\bin\javaw.exe": [p_adopt]})

    # 2a. Cài mới hoàn toàn (chưa có Java, msiexec trả 0) — 11.12a: sha256 cố định khớp → KHÔNG gọi verify_sig + ghi log bỏ qua
    vfs = FakeVfs(); dl_urls = []; cmds = []; logs = []; sig_calls = []
    env, gfn = mk_env_glob()

    def dl_full(u, d):
        dl_urls.append(u)
        vfs.write(d, MSI_BODY if u == GJ.JRE_URL else JAR_BODY)

    def run_full(argv, timeout):
        cmds.append((list(argv), timeout))
        if argv[0].lower().startswith("msiexec"):
            vfs.write(p_adopt, b"MZ")
            return 0, ""
        if "-Register" in argv:
            vfs.write(GJ.DESKTOP_LNK, b"LNK")
            return 0, ""
        return 1, "unknown"

    ok, ver, err = GJ.install_win(
        download=dl_full, verify_sig=lambda p: sig_calls.append(p) or (False, "KHONG_DUOC_GOI"), run=run_full,
        exists=vfs.exists, read_file=vfs.read, write_file=vfs.write, makedirs=vfs.makedirs,
        log=logs.append, env=env, glob_fn=gfn, remove=vfs.remove, temp_dir=r"C:\Temp")
    msi_cmd = cmds[0][0] if cmds else []
    reg_cmd = cmds[1][0] if len(cmds) > 1 else []
    ck("install_win: cài mới đủ bước (Java rc=0 + MicroEmulator + ps1 + -Register), sha khớp KHÔNG gọi verify_sig + ghi log bỏ qua, xoá MSI tạm",
       ok is True and ver == GJ.GJ_VER and err == "" and not sig_calls
       and any("Authenticode" in m and "sha256" in m for m in logs)
       and dl_urls == [GJ.JRE_URL, GJ.ME_URL]
       and "ADDLOCAL=FeatureMain,FeatureEnvironment,FeatureJavaHome" in msi_cmd
       and not any("FeatureJarFileRunWith" in x for x in msi_cmd)
       and cmds[0][1] == GJ.MSI_TIMEOUT_S
       and "-Register" in reg_cmd and cmds[1][1] == GJ.REG_TIMEOUT_S
       and not vfs.exists(r"C:\Temp\cb-temurin8.msi")
       and (GJ.LIB_DIR + r"\games") in vfs.dirs
       and vfs.read(GJ.PS1_PATH) == GJ.ps1_bytes(),
       (ok, ver, err, dl_urls, cmds, sig_calls, logs))

    # 2b. Đã có sẵn Java → bỏ qua tải / msiexec
    vfs2 = FakeVfs({p_adopt: b"MZ"}); dl2 = []; cmds2 = []

    def run_nojava(argv, timeout):
        cmds2.append(list(argv))
        if "-Register" in argv:
            vfs2.write(GJ.DESKTOP_LNK, b"LNK")
            return 0, ""
        return 0, ""

    ok2, ver2, err2 = GJ.install_win(
        download=lambda u, d: dl2.append(u) or vfs2.write(d, JAR_BODY),
        verify_sig=lambda p: (True, "OK"), run=run_nojava,
        exists=vfs2.exists, read_file=vfs2.read, write_file=vfs2.write, makedirs=vfs2.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs2.remove, temp_dir=r"C:\Temp")
    ck("install_win: đã có Java → không tải MSI, không chạy msiexec, vẫn cài jar + ps1 + -Register",
       ok2 is True and ver2 == GJ.GJ_VER and dl2 == [GJ.ME_URL] and len(cmds2) == 1 and "-Register" in cmds2[0],
       (ok2, ver2, err2, dl2, cmds2))

    # 2c. msiexec trả 3010 (reboot required) → vẫn ok
    vfs3 = FakeVfs()

    def run_3010(argv, timeout):
        if argv[0].lower().startswith("msiexec"):
            vfs3.write(p_adopt, b"MZ")
            return 3010, "reboot"
        vfs3.write(GJ.DESKTOP_LNK, b"LNK")
        return 0, ""

    ok3, ver3, err3 = GJ.install_win(
        download=lambda u, d: vfs3.write(d, MSI_BODY if u == GJ.JRE_URL else JAR_BODY),
        verify_sig=lambda p: (True, "OK"), run=run_3010,
        exists=vfs3.exists, read_file=vfs3.read, write_file=vfs3.write, makedirs=vfs3.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs3.remove, temp_dir=r"C:\Temp")
    ck("install_win: msiexec trả mã 3010 → thành công",
       ok3 is True and ver3 == GJ.GJ_VER and err3 == "", (ok3, ver3, err3))

    # 2d. msiexec trả 1603 → thất bại
    vfs4 = FakeVfs()
    ok4, ver4, err4 = GJ.install_win(
        download=lambda u, d: vfs4.write(d, MSI_BODY),
        verify_sig=lambda p: (True, "OK"),
        run=lambda argv, timeout: (1603, "fatal error"),
        exists=vfs4.exists, read_file=vfs4.read, write_file=vfs4.write, makedirs=vfs4.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs4.remove, temp_dir=r"C:\Temp")
    ck("install_win: msiexec trả 1603 → trả False, báo mã 1603, xoá MSI tạm",
       ok4 is False and ver4 == "" and "1603" in err4 and not vfs4.exists(r"C:\Temp\cb-temurin8.msi"),
       (ok4, ver4, err4))

    # 2e. File MSI quá nhỏ (<= JRE_MIN_BYTES) → từ chối
    vfs5 = FakeVfs(); ran5 = []
    ok5, ver5, err5 = GJ.install_win(
        download=lambda u, d: vfs5.write(d, b"tiny"),
        verify_sig=lambda p: ran5.append("sig") or (True, "OK"),
        run=lambda a, t: ran5.append("run") or (0, ""),
        exists=vfs5.exists, read_file=vfs5.read, write_file=vfs5.write, makedirs=vfs5.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs5.remove, temp_dir=r"C:\Temp")
    ck("install_win: MSI quá nhỏ → từ chối, không kiểm chữ ký / không chạy msiexec",
       ok5 is False and "nho" in err5 and not ran5, (ok5, err5, ran5))

    # 2f. sha MSI sai → từ chối
    vfs6 = FakeVfs(); ran6 = []
    ok6, ver6, err6 = GJ.install_win(
        download=lambda u, d: vfs6.write(d, b"Z" * 4096),
        verify_sig=lambda p: ran6.append("sig") or (True, "OK"),
        run=lambda a, t: ran6.append("run") or (0, ""),
        exists=vfs6.exists, read_file=vfs6.read, write_file=vfs6.write, makedirs=vfs6.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs6.remove, temp_dir=r"C:\Temp")
    ck("install_win: sha256 MSI sai → từ chối, không kiểm chữ ký / không chạy msiexec",
       ok6 is False and "sha256" in err6 and not ran6 and not vfs6.exists(r"C:\Temp\cb-temurin8.msi"),
       (ok6, err6, ran6))

    # 2g. 11.12a: sha256 MSI khớp → không gọi verify_sig (dù verify_sig trả False vẫn cài); _default_verify_sig timeout 180s báo TIMEOUT
    vfs7 = FakeVfs(); ran7 = []; sig7 = []
    def run7(argv, timeout):
        ran7.append(argv[0])
        if argv[0].lower().startswith("msiexec"):
            vfs7.write(p_adopt, b"MZ")
        elif "-Register" in argv:
            vfs7.write(GJ.DESKTOP_LNK, b"LNK")
        return 0, ""
    ok7, ver7, err7 = GJ.install_win(
        download=lambda u, d: vfs7.write(d, MSI_BODY if u == GJ.JRE_URL else JAR_BODY),
        verify_sig=lambda p: sig7.append(p) or (False, "BAD:NotSigned"),
        run=run7,
        exists=vfs7.exists, read_file=vfs7.read, write_file=vfs7.write, makedirs=vfs7.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs7.remove, temp_dir=r"C:\Temp")
    ck("11.12a install_win: sha256 MSI khớp → không gọi verify_sig, cài bình thường, xoá MSI tạm",
       ok7 is True and ver7 == GJ.GJ_VER and not sig7 and len(ran7) == 2 and not vfs7.exists(r"C:\Temp\cb-temurin8.msi"),
       (ok7, err7, sig7, ran7))

    _sub_run0 = GJ.subprocess.run
    _seen_to = []
    def _fake_gj_timeout(argv, **kw):
        _seen_to.append(kw.get("timeout"))
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"))
    try:
        GJ.subprocess.run = _fake_gj_timeout
        ok_gto, det_gto = GJ._default_verify_sig(r"C:\Temp\x.msi")
    finally:
        GJ.subprocess.run = _sub_run0
    ck("11.12a cbgamejava._default_verify_sig: timeout=SIG_TIMEOUT_S (180s) và TimeoutExpired → (False, 'TIMEOUT …')",
       GJ.SIG_TIMEOUT_S == 180 and _seen_to == [180] and ok_gto is False and det_gto.startswith("TIMEOUT"),
       (GJ.SIG_TIMEOUT_S, _seen_to, ok_gto, det_gto))

    # 2h. microemulator.jar sai sha256 → từ chối
    vfs8 = FakeVfs({p_adopt: b"MZ"}); ran8 = []
    ok8, ver8, err8 = GJ.install_win(
        download=lambda u, d: vfs8.write(d, b"X" * len(JAR_BODY)),
        verify_sig=lambda p: (True, "OK"),
        run=lambda a, t: ran8.append("run") or (0, ""),
        exists=vfs8.exists, read_file=vfs8.read, write_file=vfs8.write, makedirs=vfs8.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs8.remove, temp_dir=r"C:\Temp")
    ck("install_win: microemulator.jar sai sha256 → từ chối, không chạy -Register",
       ok8 is False and "sha256" in err8 and not ran8, (ok8, err8, ran8))

    # 2i. Tải ném lỗi → không văng exception
    vfs9 = FakeVfs()

    def dl_boom(u, d):
        raise RuntimeError("mat ket noi mang")

    ok9, ver9, err9 = GJ.install_win(
        download=dl_boom, verify_sig=lambda p: (True, "OK"), run=lambda a, t: (0, ""),
        exists=vfs9.exists, read_file=vfs9.read, write_file=vfs9.write, makedirs=vfs9.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs9.remove, temp_dir=r"C:\Temp")
    ck("install_win: download ném lỗi → không văng exception, trả (False, '', err)",
       ok9 is False and ver9 == "" and "RuntimeError" in err9 and "mat ket noi" in err9,
       (ok9, ver9, err9))

    # 2j. -Register xong nhưng thiếu shortcut Desktop → False
    vfs10 = FakeVfs({p_adopt: b"MZ"})
    ok10, ver10, err10 = GJ.install_win(
        download=lambda u, d: vfs10.write(d, JAR_BODY),
        verify_sig=lambda p: (True, "OK"),
        run=lambda a, t: (0, ""),
        exists=vfs10.exists, read_file=vfs10.read, write_file=vfs10.write, makedirs=vfs10.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs10.remove, temp_dir=r"C:\Temp")
    ck("install_win: thiếu shortcut Desktop sau -Register → trả False",
       ok10 is False and "shortcut" in err10, (ok10, err10))

    # 2k. Đã có sẵn jar đúng sha + ps1 khớp nội dung → không tải lại jar, không ghi đè ps1
    vfs11 = FakeVfs({p_adopt: b"MZ", GJ.JAR_PATH: JAR_BODY, GJ.PS1_PATH: GJ.ps1_bytes()})
    dl11 = []

    def run11(a, t):
        vfs11.write(GJ.DESKTOP_LNK, b"LNK")
        return 0, ""

    ok11, ver11, err11 = GJ.install_win(
        download=lambda u, d: dl11.append(u),
        verify_sig=lambda p: (True, "OK"), run=run11,
        exists=vfs11.exists, read_file=vfs11.read, write_file=vfs11.write, makedirs=vfs11.makedirs,
        log=lambda m: None, env=env, glob_fn=gfn, remove=vfs11.remove, temp_dir=r"C:\Temp")
    ck("install_win: jar đã đúng sha & ps1 đã giống → không tải lại, không ghi đè ps1",
       ok11 is True and not dl11 and GJ.PS1_PATH not in vfs11.writes,
       (ok11, err11, dl11, vfs11.writes))
finally:
    GJ.JRE_MIN_BYTES, GJ.JRE_SHA, GJ.ME_SIZE, GJ.ME_SHA = orig_vals


print("3. Luồng Agent (pcagent.Agent.gamejava_heal + gamejava_info)")

# 3a. Không phải VPS ảo hoá → not_vm
fs_pc = mk_win_fs(marker=None); pc_calls = []
ag_pc = pcagent.Agent(fs_pc, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
r_pc = ag_pc.gamejava_heal(installer=lambda: pc_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: False)
ck("gamejava_heal: không phải VPS ảo hoá → not_vm, không cài, gamejava_info là None",
   r_pc == "not_vm" and not pc_calls and ag_pc.gamejava_info() is None
   and "gamejava" not in ag_pc.info() and not fs_pc.exists("C:\\CloudBluePC\\logs\\gamejava.done"),
   (r_pc, pc_calls, ag_pc.gamejava_info()))

# 3b. GJ là None → skip
gj0 = pcagent.GJ
try:
    pcagent.GJ = None
    fs_sk = mk_win_fs(marker="vm\\maymau.done")
    ag_sk = pcagent.Agent(fs_sk, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_sk = ag_sk.gamejava_heal(installer=lambda: (True, "1.0", ""), exists_fn=lambda: False)
    ck("gamejava_heal: GJ là None → skip, gamejava_info là None",
       r_sk == "skip" and ag_sk.gamejava_info() is None, (r_sk, ag_sk.gamejava_info()))
finally:
    pcagent.GJ = gj0

# 3c. VPS ảo hoá → chạy installer giả ở luồng nền, ghi logs\gamejava.done + info['gamejava']
fs_vm = mk_win_fs(marker="vm\\maymau.done"); vm_calls = []; vm_logs = []
ag_vm = pcagent.Agent(fs_vm, DummyHost(), None, "C:\\CloudBluePC", vm_logs.append)
r_vm = ag_vm.gamejava_heal(installer=lambda: vm_calls.append(1) or (True, GJ.GJ_VER, ""), exists_fn=lambda: False)
join_gj()
d_vm = C.load_json(fs_vm, "C:\\CloudBluePC\\logs\\gamejava.done")
inf_vm = ag_vm.info()
ck("gamejava_heal: VPS ảo hoá → cài thành công, ghi gamejava.done + info['gamejava']",
   r_vm == "start" and len(vm_calls) == 1
   and d_vm and d_vm["ok"] is True and d_vm["ver"] == GJ.GJ_VER and d_vm["tries"] == 1 and d_vm.get("agent") == pcagent.AGENT_VER
   and inf_vm.get("gamejava") == {"s": "ok", "v": GJ.GJ_VER, "n": 1}
   and any("CloudBlue Game Java: đã cài xong" in m for m in vm_logs),
   (r_vm, d_vm, inf_vm.get("gamejava"), vm_logs))

# 3d. Đã đủ file từ trước → present, ghi done (had=True)
fs_pr = mk_win_fs(marker="vm\\maymau.ps1"); pr_calls = []
ag_pr = pcagent.Agent(fs_pr, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
r_pr = ag_pr.gamejava_heal(installer=lambda: pr_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: True)
d_pr = C.load_json(fs_pr, "C:\\CloudBluePC\\logs\\gamejava.done")
ck("gamejava_heal: đã có sẵn đủ file → present, ghi gamejava.done (had=True), không chạy installer",
   r_pr == "present" and not pr_calls and d_pr and d_pr.get("ok") is True and d_pr.get("had") is True,
   (r_pr, pr_calls, d_pr))

# 3e. 11.12a · Cài lỗi → thử lại theo bậc 600 / 1800 / 3600 / 7200s (tối đa 5 lần)
fs_rt = mk_win_fs(marker="vm\\maymau.done"); rt_calls = []
ag_rt = pcagent.Agent(fs_rt, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
r1 = ag_rt.gamejava_heal(installer=lambda: rt_calls.append(1) or (False, "", "loi mang"), exists_fn=lambda: False)
join_gj()
steps_ok = (r1 == "start" and rt_calls == [1])
for idx, step in enumerate((600, 1800, 3600, 7200), start=2):
    fs_rt.clock += step - 1
    re_ = ag_rt.gamejava_heal(installer=lambda: rt_calls.append(99) or (False, "", "som"), exists_fn=lambda: False)
    fs_rt.clock += 1
    want_ok = (idx == 5)
    rd_ = ag_rt.gamejava_heal(installer=(lambda ok_=want_ok, k=idx: rt_calls.append(k) or ((True, GJ.GJ_VER, "") if ok_ else (False, "", "loi mang"))),
                              exists_fn=lambda: False)
    join_gj()
    steps_ok = steps_ok and (re_ == "fail" and rd_ == "start" and len(rt_calls) == idx)
d_rt = C.load_json(fs_rt, "C:\\CloudBluePC\\logs\\gamejava.done")
ck("11.12a gamejava_heal: lỗi → thử lại theo bậc 600 / 1800 / 3600 / 7200s, lần 5 cài thành công",
   steps_ok and rt_calls == [1, 2, 3, 4, 5] and d_rt and d_rt["ok"] is True and d_rt["tries"] == 5 and ag_rt.gamejava_status == "ok",
   (steps_ok, rt_calls, d_rt, ag_rt.gamejava_status))

# 3f. Thất bại 5 lần → lần 6 give_up; bản agent cũ lỗi 3 lần → bản mới reset tries thử lại
fs_gu = mk_win_fs(marker="vm\\maymau.done"); gu_calls = []
for _ in range(5):
    ag_g = pcagent.Agent(fs_gu, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    rg = ag_g.gamejava_heal(installer=lambda: gu_calls.append(1) or (False, "", "loi tai"), exists_fn=lambda: False)
    join_gj()
    assert rg == "start", rg
ag_g6 = pcagent.Agent(fs_gu, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
rg6 = ag_g6.gamejava_heal(installer=lambda: gu_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: False)

fs_old = mk_win_fs(marker="vm\\maymau.done"); old_calls = []
C.save_json(fs_old, "C:\\CloudBluePC\\logs\\gamejava.done", {"ok": False, "ver": "", "tries": 3, "ts": 1, "err": "loi cu", "agent": "07.12i"})
ag_o1 = pcagent.Agent(fs_old, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
ro1 = ag_o1.gamejava_heal(installer=lambda: old_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: False)
join_gj()
ck("gamejava_heal: thất bại 5 lần → give_up; lỗi 3 lần ở bản agent cũ → bản mới reset tries và cài lại được",
   len(gu_calls) == 5 and rg6 == "give_up" and ag_g6.gamejava_info() == {"s": "give_up", "n": 5, "e": "loi tai"}
   and ro1 == "start" and len(old_calls) == 1 and ag_o1.gamejava_status == "ok",
   (len(gu_calls), rg6, ag_g6.gamejava_info(), ro1, old_calls))

# 3h. 11.12a · not_vm hẹn xét lại sau 300s → khi xuất hiện dấu VPS thì bắt đầu cài
fs_nv = mk_win_fs(marker=None); nv_calls = []
ag_nv = pcagent.Agent(fs_nv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
rn1 = ag_nv.gamejava_heal(installer=lambda: nv_calls.append(1) or (True, GJ.GJ_VER, ""), exists_fn=lambda: False)
fs_nv.write_text("C:\\CloudBluePC\\vm\\maymau.done", "ok")
fs_nv.clock += 299
rn2 = ag_nv.gamejava_heal(installer=lambda: nv_calls.append(2) or (True, GJ.GJ_VER, ""), exists_fn=lambda: False)
fs_nv.clock += 1
rn3 = ag_nv.gamejava_heal(installer=lambda: nv_calls.append(3) or (True, GJ.GJ_VER, ""), exists_fn=lambda: False)
join_gj()
ck("11.12a gamejava_heal: not_vm chưa đủ 300s chưa xét lại; đủ 300s thấy dấu VPS → bắt đầu cài",
   rn1 == "not_vm" and rn2 == "not_vm" and rn3 == "start" and nv_calls == [3] and ag_nv.gamejava_status == "ok",
   (rn1, rn2, rn3, nv_calls, ag_nv.gamejava_status))

# 3g. Đã done mà file .ps1 trên đĩa khác GJ.ps1_bytes() → ghi đè .ps1 (không tải gì), log 1 dòng
ps1_rel = "program files\\cloudblue game java\\cloudbluegamejava.ps1"
fs_up = mk_win_fs(marker="vm\\maymau.done", extra_files={ps1_rel: b"# old gui\r\n"})
C.save_json(fs_up, "C:\\CloudBluePC\\logs\\gamejava.done", {"ok": True, "ver": "1.0", "tries": 1, "ts": 1, "agent": "07.12i"})
up_calls = []; up_logs = []
ag_up = pcagent.Agent(fs_up, DummyHost(), None, "C:\\CloudBluePC", up_logs.append)
r_up = ag_up.gamejava_heal(installer=lambda: up_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: True)
# Gọi lần 2 (đã khớp nội dung) → không log thêm
ag_up2 = pcagent.Agent(fs_up, DummyHost(), None, "C:\\CloudBluePC", up_logs.append)
r_up2 = ag_up2.gamejava_heal(installer=lambda: up_calls.append(1) or (True, "1.0", ""), exists_fn=lambda: True)
ck("gamejava_heal: đã done mà .ps1 khác → ghi đè .ps1 không chạy installer, log đúng 1 dòng",
   r_up == "done" and r_up2 == "done" and not up_calls
   and fs_up.read_bytes(GJ.PS1_PATH) == GJ.ps1_bytes()
   and sum("cập nhật file giao diện" in m for m in up_logs) == 1,
   (r_up, r_up2, up_calls, up_logs))


print("3b. install_win không truyền temp_dir → tải vào thư mục tạm RIÊNG cbgj-*, xong thì xoá")
_seen = []
def _dl_seen(u, d):
    _seen.append(d)
    raise IOError("mat mang")
r_tmp = GJ.install_win(download=_dl_seen, verify_sig=lambda p: (True, "OK"), run=lambda a, t: (0, ""),
                       exists=lambda p: False, read_file=lambda p: b"", write_file=lambda p, b: None,
                       makedirs=lambda p: None, log=lambda m: None, env={}, glob_fn=lambda pat: [],
                       remove=lambda p: None)
_tdir = os.path.dirname(_seen[0]) if _seen else ""
ck("install_win: MSI nằm trong thư mục cbgj-* riêng (không phải %TEMP% dùng chung) và thư mục đã bị xoá",
   r_tmp[0] is False and _tdir and os.path.basename(_tdir).startswith("cbgj-") and not os.path.exists(_tdir),
   (r_tmp, _seen))
ck("GUI_PS1: -Register không cấp quyền icacls khi LIB_DIR / games là junction · -Uninstall tự xin quyền Quản trị",
   "ReparsePoint" in GJ.GUI_PS1 and "if ((-not $isLink)" in GJ.GUI_PS1
   and "Test-IsAdmin" in GJ.GUI_PS1 and '"-Uninstall") -Verb RunAs' in GJ.GUI_PS1)


print("4. Kiểm cú pháp PowerShell thật cho GUI_PS1 (bỏ qua nếu máy không có powershell.exe)")
ps_exe = shutil.which("powershell.exe") or (
    r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
    if os.path.isfile(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe") else ""
)
if ps_exe:
    parse_cmd = (
        "$code = [Console]::In.ReadToEnd(); "
        "$tok = $null; $err = $null; "
        "[void][System.Management.Automation.Language.Parser]::ParseInput($code, [ref]$tok, [ref]$err); "
        "if (@($err).Count -eq 0) { Write-Output 'PARSE_OK' } "
        "else { foreach ($e in $err) { Write-Output ('ERR L' + $e.Extent.StartLineNumber + ': ' + $e.Message) }; exit 2 }"
    )
    r_ps = subprocess.run([ps_exe, "-NoProfile", "-NonInteractive", "-Command", parse_cmd],
                          input=GJ.ps1_bytes()[3:], capture_output=True, timeout=60)
    out_ps = ((r_ps.stdout or b"") + (r_ps.stderr or b"")).decode("utf-8", "replace").strip()
    ck("GUI_PS1: PowerShell Parser::ParseInput đạt 0 lỗi cú pháp",
       r_ps.returncode == 0 and "PARSE_OK" in out_ps, out_ps)
else:
    print("  - bỏ qua kiểm PowerShell (không có powershell.exe trên máy này)")


print("5. Chạy THẬT các hàm thư viện game của GUI_PS1 trong thư mục tạm (08/12: thêm game đầu tiên báo"
      " 'You cannot call a method on a null-valued expression' — Read-Library trả danh sách rỗng bị PowerShell trải thành $null)")
if ps_exe:
    _w = tempfile.mkdtemp(prefix="gjlib-")
    try:
        _ps1 = os.path.join(_w, "t.ps1")
        with open(_ps1, "wb") as fh: fh.write(GJ.ps1_bytes())
        _src = os.path.join(_w, "src"); os.makedirs(_src)
        for _n, _b in (("Game A.jar", b"PK\x03\x04a"), ("game_b.jar", b"PK\x03\x04b"), ("c.jad", b"MIDlet-Jar-URL: c.jar\r\n"), ("c.jar", b"PK\x03\x04c")):
            with open(os.path.join(_src, _n), "wb") as fh: fh.write(_b)
        _lib = os.path.join(_w, "lib")
        _h = os.path.join(_w, "h.ps1")
        _q = lambda p: p.replace("'", "''")
        with open(_h, "w", encoding="utf-8-sig") as fh:
            fh.write("\n".join([
                "$ErrorActionPreference = 'Stop'",
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$null, [ref]$null)" % _q(_ps1),
                "foreach ($f in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) { . ([scriptblock]::Create($f.Extent.Text)) }",
                "$LIB_DIR = '%s'; $GAMES_DIR = Join-Path $LIB_DIR 'games'; $LIB_JSON = Join-Path $LIB_DIR 'library.json'" % _q(_lib),
                "New-Item -ItemType Directory -Path $LIB_DIR -Force | Out-Null",
                "$l = Read-Library; 'R0=' + ($l -is [System.Collections.ArrayList]) + ':' + @($l).Count",
                "$e = Import-GameFile '%s' $l; 'A1=' + $e.name + ':' + $l.Count" % _q(os.path.join(_src, "Game A.jar")),
                "$l = Read-Library; 'R1=' + ($l -is [System.Collections.ArrayList]) + ':' + @($l).Count",
                "$e = Import-GameFile '%s' $l; 'A2=' + $e.name + ':' + $l.Count" % _q(os.path.join(_src, "game_b.jar")),
                "$e = Import-GameFile '%s' $l; 'A3=' + $e.name + ':' + $l.Count + ':' + (Test-Path (Join-Path $GAMES_DIR 'c.jar'))" % _q(os.path.join(_src, "c.jad")),
                "$e = Import-GameFile '%s' $l -ReuseSameHash; 'D=' + $e.name + ':' + $l.Count" % _q(os.path.join(_src, "Game A.jar")),
                "$l = Read-Library; 'R3=' + ($l -is [System.Collections.ArrayList]) + ':' + @($l).Count",
            ]) + "\n")
        r_lib = subprocess.run([ps_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", _h],
                               capture_output=True, timeout=120)
        out_lib = ((r_lib.stdout or b"") + (r_lib.stderr or b"")).decode("utf-8", "replace")
        lines = [x.strip() for x in out_lib.splitlines() if "=" in x]
        ck("thư viện rỗng → Read-Library vẫn trả ArrayList (không $null)", "R0=True:0" in lines, out_lib[-400:])
        ck("thêm game đầu tiên vào thư viện rỗng không lỗi", "A1=Game A:1" in lines, out_lib[-400:])
        ck("thư viện 1 game → Read-Library vẫn trả ArrayList (không trải thành 1 đối tượng)", "R1=True:1" in lines, out_lib[-400:])
        ck("thêm game thứ 2 + file .jad kèm .jar cùng thư mục", "A2=game_b:2" in lines and "A3=c:3:True" in lines, out_lib[-400:])
        ck("thả lại game trùng (cùng mã) → dùng lại mục cũ, không thêm", "D=Game A:3" in lines and "R3=True:3" in lines, out_lib[-400:])
    finally:
        shutil.rmtree(_w, ignore_errors=True)
else:
    print("  - bỏ qua (không có powershell.exe trên máy này)")

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
