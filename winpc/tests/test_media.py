# -*- coding: utf-8 -*-
"""23.12a (#15) · Kiểm thử đồng bộ ảnh nền thương hiệu (media_sync) + áp nền 1 lần cho máy PC / VPS ảo hoá MỚI (pcagent.py).
   Dùng FakeSys — không đụng hệ thống thật, không cần mạng.
   Chạy:  python winpc/tests/test_media.py"""
import hashlib
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.dirname(HERE)
for p in (HERE, os.path.join(WINPC, "lib"), os.path.join(WINPC, "agent")):
    if p not in sys.path:
        sys.path.insert(0, p)

import cbcore as C  # noqa: E402
import pcagent  # noqa: E402
from cbsys import GPT_DATA, GPT_ESP  # noqa: E402
from fakesys import FakeSys  # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


JPG_NEW = b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"A" * 200
JPG_OLD = b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"O" * 100
SHA_NEW = hashlib.sha256(JPG_NEW).hexdigest()
SHA_OLD = hashlib.sha256(JPG_OLD).hexdigest()
BASE_URL = pcagent.UPDATE_BASE + "main/winpc"


class DummyHost:
    def hostname(self): return "PC-MEDIA"
    def os_ver(self): return "10.0.19045.3803"
    def os_name(self): return "Windows 10 Pro"
    def cpu(self): return ("Xeon", 8)
    def ram_gb(self): return 16.0
    def gpus(self): return []
    def lan_ip(self): return "10.0.0.2"
    def uptime(self): return 100
    def smbios(self): return {"vendor": "Test", "product": "VM", "serial": "S1"}
    def drivers(self): return None


class FakeNet:
    def __init__(self, files=None, rpc_fn=None):
        self.files = dict(files or {})
        self.rpc_fn = rpc_fn
        self.gets = []
        self.last_err = ""

    def get(self, url, limit=None):
        self.gets.append((url, limit))
        if url not in self.files:
            raise OSError("network fail: " + url)
        val = self.files[url]
        if isinstance(val, Exception):
            raise val
        return val

    def rpc(self, name, body):
        return self.rpc_fn(name, body) if self.rpc_fn else {"ok": True}


class MediaSys(FakeSys):
    def __init__(self, with_rec=True, has_explorer=True, fail_sch=False):
        super().__init__("uefi")
        self.has_explorer = has_explorer
        self.fail_sch = fail_sch
        self.mtimes = {}
        d = self.disk(0, 100, ssd=True, style="gpt", serial="DISK-HW1")
        d.add(260, GPT_ESP, "FAT32")
        files = {
            "windows\\system32\\config\\system": b"x",
            "cloudbluepc\\cb.json": json.dumps({"update_base": pcagent.UPDATE_BASE}),
            "cloudbluepc\\os\\wallpaper.jpg": JPG_OLD,
        }
        d.add(60000, GPT_DATA, "NTFS", "Windows", "C", files=files)
        if with_rec:
            d.add(20000, GPT_DATA, "NTFS", "CloudBlueRec", "R", files={
                "cb\\recovery.tag": "ok",
                "cb\\cb.json": "{}",
                "cb\\os\\wallpaper.jpg": JPG_OLD,
            })

    def mtime(self, p):
        return self.mtimes.get(p.lower())

    def run(self, argv, timeout=3600, show=False, input=None, change=True):
        self.cmds.append(list(argv))
        exe = os.path.basename(argv[0].replace("\\", "/")).lower().replace(".exe", "")
        if exe == "tasklist":
            return (0, "explorer.exe  1234 Console  1  50,000 K\r\n") if self.has_explorer else (0, "INFO: No tasks are running")
        if exe == "schtasks":
            if self.fail_sch and "/create" in argv:
                return 1, "Access denied"
            if "/query" in argv:
                return 0, "Status: Ready\r\n"
            return 0, "SUCCESS"
        return super().run(argv, timeout=timeout, show=show, input=input, change=change)


def mk_agent(fs, net):
    logs = []
    ag = pcagent.Agent(fs, DummyHost(), net, r"C:\CloudBluePC", log=logs.append)
    return ag, logs


print("1. media_sync: mã khớp bỏ qua · tải + kiểm sha256 / cỡ / chữ ký ảnh / tên · ghi cả phân vùng cứu hộ · không ném lỗi")
fs = MediaSys(with_rec=True)
net = FakeNet({BASE_URL + "/os/wallpaper.jpg": JPG_NEW})
ag, logs = mk_agent(fs, net)

# Đúng mã sẵn có -> không tải
res0 = ag.media_sync(BASE_URL, {"os/wallpaper.jpg": SHA_OLD})
ck("đúng mã sẵn có → không tải lại", res0 == [] and net.gets == [], (res0, net.gets))

# Khác mã -> tải, lưu .bak, ghi đè C:\CloudBluePC và phân vùng cứu hộ R:\cb\
res1 = ag.media_sync(BASE_URL, {"os/wallpaper.jpg": SHA_NEW})
ck("khác mã → tải (limit 6 MB), lưu .bak, ghi đè và chép sang phân vùng cứu hộ",
   res1 == ["os/wallpaper.jpg"]
   and net.gets == [(BASE_URL + "/os/wallpaper.jpg", 6 << 20)]
   and fs.read_bytes(r"C:\CloudBluePC\os\wallpaper.jpg") == JPG_NEW
   and fs.read_bytes(r"C:\CloudBluePC\os\wallpaper.jpg.bak") == JPG_OLD
   and fs.read_bytes(r"R:\cb\os\wallpaper.jpg") == JPG_NEW, (res1, net.gets))

# Sai mã / quá cỡ / không phải ảnh / tên lạ -> KHÔNG ghi đè
fs2 = MediaSys(with_rec=False)
bad_bytes = b"NOT-AN-IMAGE-DATA"
big_bytes = b"\xff\xd8\xff" + b"Z" * (6 << 20)
net2 = FakeNet({
    BASE_URL + "/os/wallpaper.jpg": bad_bytes,
    BASE_URL + "/os/wallpaper.png": big_bytes,
})
ag2, _ = mk_agent(fs2, net2)
r_bad_sha = ag2.media_sync(BASE_URL, {"os/wallpaper.jpg": SHA_NEW})
r_bad_hdr = ag2.media_sync(BASE_URL, {"os/wallpaper.jpg": hashlib.sha256(bad_bytes).hexdigest()})
r_too_big = ag2.media_sync(BASE_URL, {"os/wallpaper.png": hashlib.sha256(big_bytes).hexdigest()})
r_bad_name = ag2.media_sync(BASE_URL, {"os/x.exe": SHA_NEW, "../wallpaper.jpg": SHA_NEW})
ck("sai mã / không phải ảnh / quá 6 MB / tên lạ (os/x.exe, ../) → không ghi",
   r_bad_sha == [] and r_bad_hdr == [] and r_too_big == [] and r_bad_name == []
   and fs2.read_bytes(r"C:\CloudBluePC\os\wallpaper.jpg") == JPG_OLD
   and not fs2.exists(r"C:\CloudBluePC\os\wallpaper.png")
   and not fs2.exists(r"C:\CloudBluePC\os\x.exe"),
   (r_bad_sha, r_bad_hdr, r_too_big, r_bad_name))

# Lỗi mạng -> không ném lỗi, đặt media_retry_at sau 2 giờ
fs3 = MediaSys(with_rec=False)
ag3, logs3 = mk_agent(fs3, FakeNet({BASE_URL + "/os/wallpaper.jpg": OSError("timeout")}))
r_err = ag3.media_sync(BASE_URL, {"os/wallpaper.jpg": SHA_NEW})
ck("lỗi mạng → không ném lỗi, đặt hẹn thử lại sau 2 giờ",
   r_err == [] and ag3.media_retry_at == fs3.now() + 2 * 3600 and any("ảnh nền" in m for m in logs3), (r_err, ag3.media_retry_at, logs3))


print("2. Phát hiện máy MỚI vs máy CŨ (logs\\wall.json theo hw)")
# Đăng ký lần đầu (chưa có identity.json) -> new: True
fs_e = MediaSys(with_rec=False)
net_e = FakeNet(rpc_fn=lambda name, body: {"ok": True, "id": "m-1", "token": "tok-1", "name": "PC-01", "approved": True})
ag_e, _ = mk_agent(fs_e, net_e)
ok_e = ag_e.enroll()
w_e = C.load_json(fs_e, r"C:\CloudBluePC\logs\wall.json")
ck("đăng ký lần đầu → logs\\wall.json ghi new=True theo hw", ok_e and w_e and w_e["new"] is True and w_e["hw"] == ag_e.ident["hw"], w_e)

# BAD_TOKEN đăng ký lại (identity.json đã có id, token rỗng) -> KHÔNG đánh dấu new=True
fs_bt = MediaSys(with_rec=False)
C.save_json(fs_bt, r"C:\CloudBluePC\identity.json", {"id": "m-old", "token": "", "hw": "hw-old", "name": "PC-OLD"})
C.save_json(fs_bt, r"C:\CloudBluePC\logs\wall.json", {"hw": "hw-old", "new": False, "sha": "", "ap": 0, "t": 1700000000})
ag_bt, _ = mk_agent(fs_bt, FakeNet(rpc_fn=lambda name, body: {"ok": True, "id": "m-old", "token": "tok-2", "name": "PC-OLD"}))
ag_bt.enroll()
w_bt = C.load_json(fs_bt, r"C:\CloudBluePC\logs\wall.json")
ck("BAD_TOKEN đăng ký lại → KHÔNG tính là máy mới (giữ new=False)", w_bt and w_bt["new"] is False, w_bt)

# wall.json của máy mẫu (hw khác) + identity.json mới ghi trong 6 giờ -> new=True
fs_cl = MediaSys(with_rec=False)
C.save_json(fs_cl, r"C:\CloudBluePC\identity.json", {"id": "m-clone", "token": "t", "hw": "hw-clone", "name": "VM-02"})
C.save_json(fs_cl, r"C:\CloudBluePC\logs\wall.json", {"hw": "hw-template", "new": False, "sha": "abc", "ap": 1700000000, "t": 1700000000})
fs_cl.mtimes[r"c:\cloudbluepc\identity.json"] = fs_cl.now() - 1200  # 20 phút trước
ag_cl, _ = mk_agent(fs_cl, FakeNet())
w_cl = ag_cl.wall_state()
ck("wall.json của máy mẫu (hw khác) + identity.json mới ghi (≤ 6 giờ) → new=True",
   w_cl["hw"] == "hw-clone" and w_cl["new"] is True, w_cl)

# Máy cũ (identity.json cũ hơn 6 giờ) -> new=False, KHÔNG BAO GIỜ gọi schtasks
fs_old = MediaSys(with_rec=False, has_explorer=True)
C.save_json(fs_old, r"C:\CloudBluePC\identity.json", {"id": "m-old2", "token": "t", "hw": "hw-old2", "name": "PC-OLD2"})
fs_old.mtimes[r"c:\cloudbluepc\identity.json"] = fs_old.now() - (7 * 3600)
ag_old, _ = mk_agent(fs_old, FakeNet({BASE_URL + "/os/wallpaper.jpg": JPG_NEW}))
ag_old.last_manifest = {"ver": "23.12a", "base": BASE_URL, "media": {"os/wallpaper.jpg": SHA_NEW}}
applied_old = ag_old.media_once()
sch_old = [c for c in fs_old.cmds if c and c[0].lower() == "schtasks"]
ck("máy cũ (identity cũ > 6 giờ) → vẫn đồng bộ tệp ảnh nhưng KHÔNG BAO GIỜ gọi schtasks",
   applied_old is False and not sch_old and fs_old.read_bytes(r"C:\CloudBluePC\os\wallpaper.jpg") == JPG_NEW, (applied_old, sch_old))


print("3. Áp nền cho máy mới (chưa đăng nhập → chờ · có explorer.exe → schtasks /create /run /delete · info()['wall'])")
fs_nu = MediaSys(with_rec=False, has_explorer=False)
C.save_json(fs_nu, r"C:\CloudBluePC\identity.json", {"id": "m-new", "token": "t", "hw": "hw-new", "name": "PC-NEW"})
C.save_json(fs_nu, r"C:\CloudBluePC\logs\wall.json", {"hw": "hw-new", "new": True, "sha": "", "ap": 0, "t": int(fs_nu.now())})
ag_nu, _ = mk_agent(fs_nu, FakeNet({BASE_URL + "/os/wallpaper.jpg": JPG_NEW}))
ag_nu.last_manifest = {"ver": "23.12a", "base": BASE_URL, "media": {"os/wallpaper.jpg": SHA_NEW}}

# Chưa có ai đăng nhập -> chưa áp, giữ new=True
r_no_user = ag_nu.media_once()
w_nu1 = C.load_json(fs_nu, r"C:\CloudBluePC\logs\wall.json")
sch_nu1 = [c for c in fs_nu.cmds if c and c[0].lower() == "schtasks"]
ck("chưa có người đăng nhập (không explorer.exe) → chưa áp, giữ new=True, không gọi schtasks",
   r_no_user is False and w_nu1["new"] is True and not sch_nu1, (r_no_user, w_nu1, sch_nu1))

# Có người đăng nhập sau 65 giây -> gọi schtasks /create -> /run -> /query -> /delete đúng thứ tự
fs_nu.clock += 65
fs_nu.has_explorer = True
xml_captured = []
orig_wb = fs_nu.write_bytes


def spy_wb(p, data):
    if p.lower().endswith("wall-task.xml"):
        xml_captured.append(data)
    return orig_wb(p, data)


fs_nu.write_bytes = spy_wb
r_ap = ag_nu.media_once()
sch_cmds = [c for c in fs_nu.cmds if c and c[0].lower() == "schtasks"]
ops = [c[1].lower() for c in sch_cmds]
w_nu2 = C.load_json(fs_nu, r"C:\CloudBluePC\logs\wall.json")
xml_txt = xml_captured[0].decode("utf-16") if xml_captured else ""
ck("có người đăng nhập → schtasks /create, /run, /query, /delete đúng thứ tự, XML cố định (S-1-5-32-545, LeastPrivilege, Hidden, PT5M), new=False",
   r_ap is True and ops[:2] == ["/create", "/run"] and ops[-1] == "/delete"
   and all(pcagent.WALL_TASK in c for c in sch_cmds)
   and "S-1-5-32-545" in xml_txt and "LeastPrivilege" in xml_txt and "<Hidden>true</Hidden>" in xml_txt and "PT5M" in xml_txt
   and "HKCU\\Software\\CloudBluePC" in xml_txt and "cb_provision.py" in xml_txt
   and w_nu2["new"] is False and w_nu2["ap"] > 0 and w_nu2["sha"] == SHA_NEW,
   (r_ap, ops, w_nu2, xml_txt[:300]))

inf = ag_nu.info()
ck("info()['wall'] đúng dạng {'v': 12 ký tự sha, 'new': 0, 'ap': > 0}",
   inf.get("wall") == {"v": SHA_NEW[:12], "new": 0, "ap": w_nu2["ap"]}, inf.get("wall"))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(0 if FAIL == 0 else 1)
