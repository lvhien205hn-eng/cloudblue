# -*- coding: utf-8 -*-
"""Thử agent CachyOS (linux/cbagent.py) NỐI CHUỖI với SQL thật (Postgres, như test_agent.py): máy Windows đổi sang CachyOS bằng lệnh cài lại
   → agent Linux đăng ký lại bằng vé của lệnh, báo kết quả lần cài, nhận lệnh cài lại về Windows (ghi job.json lên phân vùng cứu hộ giả + BootNext),
   hạn thuê, công tắc quyền Admin, tự cập nhật.  Chạy: python3 tests/test_linux_agent.py"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.join(HERE, "..")
for p in ("lib", "agent", "linux"): sys.path.insert(0, os.path.join(WINPC, p))
import cbcore as C                                    # noqa: E402
import cbagent                                        # noqa: E402
import pcagent                                        # noqa: E402

PSQL = ["psql", "-h", "127.0.0.1", "-p", "55432", "-U", "postgres", "-d", "pctest", "-X", "-At", "-v", "ON_ERROR_STOP=1"]
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:500])


def q(sql, role=None, uid=None, ip=None):
    pre = ["begin;"]
    if role: pre.append(f"set local role {role};")
    if uid: pre.append(f"set local request.jwt.claim.sub = '{uid}';")
    if ip: pre.append("set local request.headers = '%s';" % json.dumps({"cf-connecting-ip": ip}))
    r = subprocess.run(PSQL + ["-c", " ".join(pre) + " " + sql.rstrip(";") + "; commit;"], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr.strip() + "\nSQL: " + sql[:300])
    out = [x for x in r.stdout.strip().splitlines() if x not in ("BEGIN", "SET", "COMMIT")]
    return out[-1] if out else ""


def lit(v):
    if v is None: return "null"
    if isinstance(v, (dict, list)): return "$j$%s$j$::jsonb" % json.dumps(v, ensure_ascii=False)
    return "$s$%s$s$" % v


class SqlNet:
    last_err = ""

    def __init__(self, ip="1.54.69.205"):
        self.ip, self.calls, self.files = ip, [], {}

    def rpc(self, fn, body, timeout=20):
        self.calls.append((fn, body))
        args = ", ".join("%s := %s" % (k, lit(v)) for k, v in body.items())
        return json.loads(q("select %s(%s)" % (fn, args), role="anon", ip=self.ip))

    def get(self, url, timeout=60, limit=8 << 20):
        if url not in self.files: raise OSError("404 " + url)
        return self.files[url]


class FakeHost(cbagent.LinuxHost):
    """Máy CachyOS giả: ghi lại các việc (tắt / khởi động lại, hộp báo, tự đăng nhập), không đụng máy thật."""
    def __init__(self, user="pc"):
        super().__init__(user)
        self.powers, self.msgs, self.autologons, self.aborts, self.codes, self.check_ok = [], [], [], 0, [], True
    def hostname(self): return "CB-LNX01"
    def os_ver(self): return "rolling 7.1.6-1-cachyos"
    def os_name(self): return "CachyOS Linux"
    def cpu(self): return ("AMD Ryzen 5 5600X 6-Core Processor", 12)
    def ram_gb(self): return 31.2
    def gpus(self): return ["NVIDIA GeForce RTX 3060"]
    def lan_ip(self): return "192.168.1.88"
    def uptime(self): return 321
    def smbios(self): return {"uuid": "u1", "board_serial": "BS9", "sys_serial": "S9", "vendor": "ASUS", "product": "PRIME", "board": "ASUS PRIME B550M"}
    def power(self, reboot=True, delay=5, msg=""): self.powers.append(("reboot" if reboot else "shutdown", delay, msg))
    def abort_shutdown(self): self.aborts += 1
    def autologon(self, on): self.autologons.append(bool(on)); return True
    def set_clock(self, epoch): return False
    def show_code(self, code): self.codes.append(code); return True
    def notify(self, text, secs=60): self.msgs.append(text)
    def selfcheck(self, script): return (self.check_ok, "" if self.check_ok else "loi")


class FakeRec(cbagent.LinuxRec):
    """Phân vùng cứu hộ giả = 1 thư mục tạm (không mount thật)."""
    def __init__(self, root):
        super().__init__("1234567890ABCDEF"); self.root = root.rstrip("/") + "/"; self.mounts = []
    def mount(self, rw=False): self.mounts.append(rw); return self.root
    def umount(self): pass


EFI_CALLS = []
_sh = cbagent.sh
def fake_sh(argv, timeout=60, input=None):
    a = [str(x) for x in argv]
    if a[0] == "efibootmgr": EFI_CALLS.append(a); return 0, ""
    if a[:2] == ["id", "-nG"]: return 0, " ".join(GROUPS)
    if a[0] == "gpasswd":
        (GROUPS.append("wheel") if a[1] == "-a" else GROUPS.remove("wheel")) if (a[1] == "-a") != ("wheel" in GROUPS) else None
        return 0, ""
    if a[0] == "gst-inspect-1.0": GST["calls"].append(a); return (0 if GST["have"] else 1), ""           # 22.11f: công cụ quay màn hình (giả)
    if a[0] == "pacman":
        GST["calls"].append(a)
        if a[1] == "-Q": return (0, GST["pkgs"] + "\n") if GST["pkgs"] else (1, "error: package 'libpipewire' was not found")
        if a[1] == "-U":
            if any(f in a[-1] for f in GST["fail"]): return 1, "error: failed retrieving file '%s' from archive.archlinux.org : 404" % a[-1].rsplit("/", 1)[-1]
            GST["have"] = True; return 0, "loading packages...\ninstalling gst-plugin-pipewire..."
        if a[1] == "-Sy":                                                                                   # 23.11c: tải danh sách gói (giả)
            PAC["calls"].append(a)
            if PAC["fail"]: return 1, "error: failed retrieving file 'core.db' from geo.mirror.pkgbuild.com : Could not resolve host"
            for r in ("cachyos", "core", "extra", "multilib"):
                fp = os.path.join(cbagent.PACDB, r + ".db"); open(fp, "wb").close()
                if PAC["old"]: os.utime(fp, (time.time() - 8 * 86400,) * 2)                               # máy chủ gói chưa có bản mới
            return 0, ":: Synchronizing package databases..."
        return 1, "?"
    return _sh(argv, timeout, input)
GST = {"have": True, "pkgs": "libpipewire 1:1.6.8-1", "fail": set(), "calls": []}
PAC = {"fail": False, "old": False, "calls": []}
PACT = tempfile.mkdtemp()                                           # 23.11c: thư mục pacman giả — KHÔNG đụng pacman thật của máy chạy thử
cbagent.PACDB = os.path.join(PACT, "sync"); os.makedirs(cbagent.PACDB)
cbagent.PACDB_LOCK = os.path.join(PACT, "db.lck"); cbagent.ARCH_MIRRORLIST = os.path.join(PACT, "mirrorlist")
cbagent.GRUB_DEFAULT = os.path.join(PACT, "grub"); cbagent.SDBOOT_DIR = os.path.join(PACT, "entries")       # 23.11c: GRUB / systemd-boot giả
cbagent.GRUB_DIR = os.path.join(PACT, "boot-grub"); cbagent.CB_RELEASE = os.path.join(PACT, "cloudblue-release")
GROUPS = ["pc", "users", "video"]
cbagent.sh = fake_sh
EFIV = tempfile.mkdtemp(); cbagent.EFIVARS = EFIV                   # biến UEFI giả (thư mục tạm) — KHÔNG BAO GIỜ đụng NVRAM thật của máy chạy thử
GUID = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
def efiv(name):
    try: return open(os.path.join(EFIV, "%s-%s" % (name, GUID)), "rb").read()
    except OSError: return None
_efi_find = cbagent.efi_find
cbagent.efi_find = lambda desc: 0x0001 if desc == "Windows Boot Manager" else None
cbagent.root_hint = lambda: {"offset": 6548357120, "size": 40696266240}

# ---------------------------------------------------------------- CSDL + máy Windows có sẵn trên web
q("truncate pc_orders, pc_machines, pc_rl restart identity cascade")
q("update pc_settings set enroll_hash = null, auto_approve = true, agent = '{}'::jsonb, poll_s = 30")
q("do $$ begin if exists (select 1 from information_schema.columns where table_name = 'pc_settings' and column_name = 'cust_admin') "
  "then update pc_settings set cust_admin = false where id = 1; end if; end $$")
ADMIN = q("select id from profiles where role = 'admin' limit 1")
A = dict(role="authenticated", uid=ADMIN)
KEY = q("select pc_admin_new_key()", **A)
HW = hashlib.sha256(b"may-linux-1").hexdigest()
net = SqlNet()
w = net.rpc("pc_enroll", {"p_hw": HW, "p_info": {"host": "CB-LNX01", "os": "22h2", "os_ver": "10.0.19045.3803"}, "p_key": KEY})
PC = w["id"]
oid = json.loads(q(f"select row_to_json(pc_admin_order('{PC}', 'reinstall', '{{\"os\": \"cachyos\", \"wipe\": \"all\"}}'))", **A))["id"]
r = net.rpc("pc_poll", {"p_id": PC, "p_token": w["token"], "p_info": None, "p_done": None})         # agent Windows nhận lệnh (rồi khởi động lại vào WinPE)
TICKET = (r.get("order") or {}).get("args", {}).get("ticket")
print("1. Máy Windows nhận lệnh đổi sang CachyOS → WinPE + cb-install.sh cài xong → agent Linux chạy lần đầu")
ck("máy chủ giao lệnh reinstall os=cachyos kèm vé 1 lần", r.get("order", {}).get("cmd") == "reinstall" and r["order"]["args"]["os"] == "cachyos" and len(TICKET or "") >= 20, r)

tmp = tempfile.mkdtemp(); base = os.path.join(tmp, "opt"); recd = os.path.join(tmp, "rec")
os.makedirs(base); os.makedirs(os.path.join(recd, "cb", "linux")); os.makedirs(os.path.join(recd, "cb", "boot")); os.makedirs(os.path.join(recd, "cb", "images"))
rcfg = {"ver": "22.11c", "default": "22h2", "user": "PC", "password": "", "sb_url": "x", "sb_key": "x",
        "images": [{"id": "22h2", "file": "cb\\images\\22h2.wim", "index": 6}, {"id": "1511", "file": "cb\\images\\1511.wim", "index": 1},
                   {"id": "cachyos", "kind": "linux", "file": "cb\\linux\\cachyos.iso"}]}
def put(rel, data):
    p = os.path.join(recd, *rel.split("\\")); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb" if isinstance(data, bytes) else "w") as f: f.write(data)
put("cb\\cb.json", json.dumps(rcfg))
for rel in ("cb\\boot\\boot.wim", "cb\\boot\\boot.sdi", "cb\\images\\22h2.wim", "cb\\images\\1511.wim", "cb\\linux\\cachyos.iso", "cb\\linux\\grubx64.efi",
            "cb\\linux\\grub.cfg", "cb\\linux\\cb-install.sh", "cb\\linux\\cbagent.py",
            "cb\\linux\\cbremote.py", "cb\\linux\\cbcap.py"): put(rel, b"x")
put("cb\\job-result.json", json.dumps({"id": oid, "ok": True, "msg": "da cai CachyOS sau 9 phut (CB-LNX01, khach pc)", "os": "cachyos", "pe": "cb-install 22.11c", "secs": 540}))
with open(os.path.join(base, "cb.json"), "w") as f: json.dump(dict(rcfg, update_base=pcagent.UPDATE_BASE), f)
with open(os.path.join(base, "seed.json"), "w") as f: json.dump({"id": oid, "os": "cachyos", "ticket": TICKET, "hw": HW, "from": "job", "order": oid, "user": "pc"}, f)
logs = []
host, rec = FakeHost("pc"), FakeRec(recd)
ag = cbagent.LinuxAgent(cbagent.LinuxSys(), host, net, base, logs.append, rec=rec)
ag.tick(); ag.tick()
row = json.loads(q(f"select row_to_json(m) from pc_machines m where id = '{PC}'"))
ck("đăng ký lại bằng VÉ của lệnh → GIỮ đúng máy cũ trên web (cùng mã máy), vé bị xoá khỏi seed.json", ag.ident and ag.ident["id"] == PC
   and "ticket" not in json.load(open(os.path.join(base, "seed.json"))), (ag.ident, logs[-4:]))
ck("web thấy máy chạy CachyOS: os=cachyos, agent bản Linux, CPU / RAM / GPU / IP", row["os"] == "cachyos" and row["info"].get("agent") == cbagent.LINUX_VER
   and row["info"].get("linux") is True and row["info"].get("gpus") == ["NVIDIA GeForce RTX 3060"] and row["lan_ip"] == "192.168.1.88", row["info"])
ck("… phân vùng cứu hộ: đổi được sang 22h2, 1511, cachyos", row["info"].get("rec") == {"ok": True, "images": ["22h2", "1511", "cachyos"], "ver": "22.11c", "lx": 2}, row["info"].get("rec"))
o = json.loads(q(f"select row_to_json(o) from pc_orders o where id = {oid}"))
ck("báo KẾT QUẢ lần cài CachyOS về web: lệnh #%s → done kèm lời nhắn của cb-install.sh" % oid, o["state"] == "done" and "da cai CachyOS" in (o.get("result") or {}).get("msg", ""), o)
ck("… xoá cb/job-result.json trên phân vùng cứu hộ sau khi web đã nhận (không báo lặp)", not os.path.exists(os.path.join(recd, "cb", "job-result.json")))
ck("tình trạng ghi ra /opt/cloudblue/os/status.txt", os.path.isfile(os.path.join(base, "os", "status.txt")))
st = os.stat(os.path.join(base, "identity.json"))
ck("identity.json (mã bí mật của máy) chỉ root đọc được (0600)", (st.st_mode & 0o077) == 0, oct(st.st_mode))

print("2. Đổi lại sang Windows từ web (chỉ thay hệ điều hành)")
oid2 = json.loads(q(f"select row_to_json(pc_admin_order('{PC}', 'reinstall', '{{\"os\": \"22h2\", \"wipe\": \"system\"}}'))", **A))["id"]
EFI_CALLS.clear(); ag.tick()
j = json.load(open(os.path.join(recd, "cb", "job.json")))
ck("ghi cb/job.json lên phân vùng cứu hộ: bản 22h2, wipe=system, vị trí = phân vùng Linux đang chạy, vé mới, dấu phần cứng", j.get("id") == oid2 and j.get("os") == "22h2"
   and j.get("wipe") == "system" and j.get("win") == {"offset": 6548357120, "size": 40696266240} and len(j.get("ticket") or "") >= 20 and j.get("hw") == HW
   and j.get("state") == "queued" and j.get("attempts") == 0, j)
ck("BootNext = Windows Boot Manager (Boot0001) ghi thẳng qua efivarfs: thuộc tính NV+BS+RT + số mục → WinPE cứu hộ làm lệnh",
   efiv("BootNext") == b"\x07\x00\x00\x00\x01\x00" and not EFI_CALLS, (efiv("BootNext"), EFI_CALLS))
ck("hẹn khởi động lại sau 30 giây + báo khách", host.powers and host.powers[-1][:2] == ("reboot", 30) and "CAI WINDOWS 22H2" in host.powers[-1][2], host.powers)
ck("phân vùng cứu hộ được gắn CÓ GHI chỉ lúc cần", True in rec.mounts)
os.remove(os.path.join(recd, "cb", "job.json"))

print("2b. NVRAM: đọc mục khởi động qua efivarfs · không ghi được thì dùng efibootmgr · lệnh do chính máy này cài ra · BIOS bỏ qua BootNext")
opt = C.efi_load_option("Windows Boot Manager", 1, 2048, 532480, "{11111111-2222-3333-4444-555555555555}", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi")
ls = cbagent.LinuxSys()
ck("ghi / đọc lại biến UEFI qua efivarfs (Boot0003 + BootOrder)", ls.efi_set("Boot0003", opt) and ls.efi_set("BootOrder", b"\x05\x00\x03\x00")
   and ls.efi_get("Boot0003") == opt and efiv("Boot0003")[:4] == b"\x07\x00\x00\x00")
ck("tìm mục 'Windows Boot Manager' bằng cách đọc thẳng NVRAM (không cần efibootmgr)", _efi_find("Windows Boot Manager") == 3 and not EFI_CALLS, EFI_CALLS)
ck("xoá biến UEFI = xoá file trong efivarfs", ls.efi_set("Boot0003", b"") and efiv("Boot0003") is None)
EFI_CALLS.clear(); cbagent.EFIVARS = os.path.join(EFIV, "khong-co")
ok_bn = cbagent.boot_next(0x0001)
ck("efivarfs không ghi được → dùng efibootmgr -n 0001", ok_bn == (True, "") and ["efibootmgr", "-q", "-n", "0001"] in EFI_CALLS, (ok_bn, EFI_CALLS))
cbagent.EFIVARS = EFIV
h2 = FakeHost("pc"); ag2 = cbagent.LinuxAgent(cbagent.LinuxSys(), h2, net, base, logs.append, rec=rec)
ag2.handle({"cmd": "reinstall", "id": oid, "args": {"os": "cachyos", "wipe": "all"}})
ck("máy chủ giao lại đúng lệnh đã cài ra CachyOS này → báo XONG, KHÔNG cài lại", ag2.pending_done and ag2.pending_done["id"] == oid and ag2.pending_done["ok"]
   and not os.path.exists(os.path.join(recd, "cb", "job.json")) and not h2.powers, (ag2.pending_done, h2.powers))
XID = 990001
for n in (1, 2):
    ag2.pending_done = None; ag2.handle({"cmd": "reinstall", "id": XID, "args": {"os": "1511", "wipe": "all", "ticket": "v" * 24}})
    jn = json.load(open(os.path.join(recd, "cb", "job.json")))
    ck("lần %d: ghi lệnh (số lần thử = %d) + khởi động lại" % (n, n), jn.get("id") == XID and jn.get("tries") == n and ag2.pending_done is None and len(h2.powers) == n, (jn, h2.powers))
ag2.handle({"cmd": "reinstall", "id": XID, "args": {"os": "1511", "wipe": "all"}})
ck("BIOS bỏ qua BootNext 2 lần (máy vẫn về CachyOS) → gỡ lệnh + BootNext, báo LỖI rõ ràng, không khởi động lại nữa",
   ag2.pending_done and ag2.pending_done["ok"] is False and "2 lần" in ag2.pending_done["result"]["msg"] and len(h2.powers) == 2
   and not os.path.exists(os.path.join(recd, "cb", "job.json")) and efiv("BootNext") is None, (ag2.pending_done, h2.powers))
ag2.pending_done = None

print("3. Lệnh sai / thiếu file → báo lỗi về web, KHÔNG khởi động lại")
ag3 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logs.append, rec=rec)
q(f"update pc_orders set state = 'done' where id = {oid2}")
oid3 = json.loads(q(f"select row_to_json(pc_admin_order('{PC}', 'reinstall', '{{\"os\": \"win7\"}}'))", **A))["id"]
ag3.tick(); ag3.tick()
o3 = json.loads(q(f"select row_to_json(o) from pc_orders o where id = {oid3}"))
ck("bản không có trong bộ cài (win7) → lệnh failed kèm lý do, không ghi job.json, không tắt máy", o3["state"] == "failed" and "win7" in o3["result"]["msg"]
   and not os.path.exists(os.path.join(recd, "cb", "job.json")) and not ag3.h.powers, o3)
os.remove(os.path.join(recd, "cb", "linux", "grubx64.efi"))
oid4 = json.loads(q(f"select row_to_json(pc_admin_order('{PC}', 'reinstall', '{{\"os\": \"cachyos\"}}'))", **A))["id"]
ag3.tick(); ag3.tick()
o4 = json.loads(q(f"select row_to_json(o) from pc_orders o where id = {oid4}"))
ck("cài lại CachyOS mà phân vùng cứu hộ thiếu GRUB → failed 'thieu file'", o4["state"] == "failed" and "grubx64.efi" in o4["result"]["msg"], o4)
put("cb\\linux\\grubx64.efi", b"x")

print("4. Hạn thuê: hết hạn → báo khách rồi TẮT máy (như máy Windows)")
q(f"select pc_admin_rent('{PC}', '{{\"until\": \"{__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()}\"}}')", **A)
h4 = FakeHost("pc"); ag4 = cbagent.LinuxAgent(cbagent.LinuxSys(), h4, net, base, logs.append, rec=rec)
ag4.tick()
for _ in range(3): ag4.rent_call = (ag4.rent_call or ag4.s.now()) - 61; ag4.tick()
ck("hết hạn: hộp báo cho khách + tắt máy", any("HET HAN THUE" in m for m in h4.msgs) and any(p[0] == "shutdown" for p in h4.powers), (h4.msgs, h4.powers))
q(f"select pc_admin_rent('{PC}', '{{\"until\": null}}')", **A)

print("5. Công tắc 'Cho khách quyền Admin' → khách vào / ra nhóm wheel (sudo)")
if q("select count(*) from information_schema.columns where table_name = 'pc_settings' and column_name = 'cust_admin'") == "1":
    ag5 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logs.append, rec=rec)
    q("select pc_admin_set_flags('{\"cust_admin\": true}'::jsonb)", **A); ag5.tick()
    ck("shop BẬT → thêm khách vào nhóm wheel (sudo)", "wheel" in GROUPS and json.load(open(os.path.join(base, "cb.json"))).get("user_admin") is True, GROUPS)
    q("select pc_admin_set_flags('{\"cust_admin\": false}'::jsonb)", **A); ag5.tick()
    ck("shop TẮT → bỏ khách khỏi nhóm wheel", "wheel" not in GROUPS, GROUPS)
else:
    print("  (bỏ qua: CSDL thử chưa có cust_admin)")

print("6. Tự cập nhật theo bản kê admin công bố (mục linux + agent/lib)")
BASEN = pcagent.UPDATE_BASE + "main/winpc"
NEW = {"linux/cbagent.py": b"# cbagent moi\nLINUX_VER = '22.12a'\n", "agent/pcagent.py": b"# pcagent moi\n", "lib/cbcore.py": b"# core moi\n",
       "agent/pcremote.py": b"# pcremote moi\n", "linux/cbremote.py": b"# cbremote moi\n"}
for rel, d in (("agent/pcagent.py", b"# pcagent cu\n"), ("lib/cbcore.py", b"# core cu\n"), ("lib/cbrec.py", b"# rec\n"), ("lib/cbsys.py", b"# sys\n"), ("linux/cbagent.py", b"# cbagent cu\n")):
    os.makedirs(os.path.join(base, os.path.dirname(rel)), exist_ok=True); open(os.path.join(base, rel), "wb").write(d)
sha = lambda b: hashlib.sha256(b).hexdigest()
man = {"ver": "22.12a", "base": BASEN, "files": {"agent/pcagent.py": sha(NEW["agent/pcagent.py"]), "lib/cbcore.py": sha(NEW["lib/cbcore.py"]),
       "agent/pcremote.py": sha(NEW["agent/pcremote.py"]), "os/cb_provision.py": sha(b"prov")},
       "linux": {"linux/cbagent.py": sha(NEW["linux/cbagent.py"]), "linux/cbremote.py": sha(NEW["linux/cbremote.py"]), "linux/cb-install.sh": sha(b"sh")}}
net.files = {BASEN + "/" + k: v for k, v in NEW.items()}
q("select pc_admin_settings('%s')" % json.dumps({"agent": man}), **A)
h6 = FakeHost("pc"); ag6 = cbagent.LinuxAgent(cbagent.LinuxSys(), h6, net, base, logs.append, rec=rec)
ag6.tick()
ck("tải + kiểm sha256 + chạy thử → thay cbagent.py, cbremote.py, pcagent.py, pcremote.py, cbcore.py (KHÔNG tải phần riêng Windows os/…), đòi chạy lại", ag6.restart
   and all(open(os.path.join(base, *rel.split("/")), "rb").read() == NEW[rel] for rel in NEW) and not os.path.exists(os.path.join(base, "os", "cb_provision.py")),
   [x for x in logs[-5:]])
ck("… bản mới cũng chép lên phân vùng cứu hộ (lần cài lại CachyOS sau dùng)", open(os.path.join(recd, "cb", "linux", "cbagent.py"), "rb").read() == NEW["linux/cbagent.py"])
h7 = FakeHost("pc"); ag7 = cbagent.LinuxAgent(cbagent.LinuxSys(), h7, net, base, logs.append, rec=rec); ag7.tick()
ck("chạy lại: đã đúng bản → không tải lại", not ag7.restart)
NEW2 = dict(NEW, **{"linux/cbagent.py": b"# ban 3\n"}); man2 = dict(man, ver="22.12b", linux={"linux/cbagent.py": sha(NEW2["linux/cbagent.py"])})
net.files[BASEN + "/linux/cbagent.py"] = NEW2["linux/cbagent.py"]
q("select pc_admin_settings('%s')" % json.dumps({"agent": man2}), **A)
h8 = FakeHost("pc"); h8.check_ok = False; ag8 = cbagent.LinuxAgent(cbagent.LinuxSys(), h8, net, base, logs.append, rec=rec); ag8.tick()
ck("bản mới chạy thử KHÔNG đạt → giữ bản cũ", not ag8.restart and open(os.path.join(base, "linux", "cbagent.py"), "rb").read() == NEW["linux/cbagent.py"])
q("select pc_admin_settings('{\"agent\": {}}')", **A)

print("6b. Thiếu gst-plugin-pipewire (cài lúc chưa có mạng / bản 22.11e) → agent tự cài ĐÚNG phiên bản PipeWire đang có")
ck("phiên bản cần tải theo libpipewire: 1:1.6.8-1 → -1, -2, -3", cbagent.gst_candidates("1:1.6.8-1") == ["1:1.6.8-1", "1:1.6.8-2", "1:1.6.8-3"])
ck("bản dựng lại của CachyOS (1:1.6.8-1.1) → thử đúng bản đó trước rồi bản Arch", cbagent.gst_candidates("1:1.6.8-1.1") == ["1:1.6.8-1.1", "1:1.6.8-1", "1:1.6.8-2", "1:1.6.8-3"])
ck("chuỗi lạ (dấu cách, ;, /, ..) → không tải gì", all(cbagent.gst_candidates(x) == [] for x in ("", None, "1:1.6.8-1; rm -rf /", "../../x-1", "1.6.8", "a b-1")))
GST.update(have=False, calls=[])
ok_, why = cbagent.gst_install()
u = [c for c in GST["calls"] if c[:2] == ["pacman", "-U"]]
ck("tải gói đúng bản từ kho lưu trữ Arch, pacman -U --needed -dd (không kéo PipeWire mới), xong có pipewiresrc", ok_ and why == "1:1.6.8-1" and len(u) == 1
   and u[0] == ["pacman", "-U", "--noconfirm", "--needed", "-dd", "https://archive.archlinux.org/packages/g/gst-plugin-pipewire/gst-plugin-pipewire-1:1.6.8-1-x86_64.pkg.tar.zst"], (ok_, why, u))
GST.update(have=False, calls=[], fail={"-1:1.6.8-1-x86_64"})
ok_, why = cbagent.gst_install()
ck("bản -1 không có trên kho → thử -2", ok_ and why == "1:1.6.8-2" and len([c for c in GST["calls"] if c[:2] == ["pacman", "-U"]]) == 2, (ok_, why))
GST.update(have=False, calls=[], fail=set(), pkgs="")
ok_, why = cbagent.gst_install()
ck("máy không có libpipewire → thôi, không tải gì", not ok_ and "PipeWire" in why and not [c for c in GST["calls"] if c[:2] == ["pacman", "-U"]], (ok_, why))
GST.update(have=False, calls=[], pkgs="libpipewire 1:1.6.8-1", fail={"x86_64"})
ok_, why = cbagent.gst_install()
ck("kho không tới được → báo lỗi (thử 3 bản rồi thôi)", not ok_ and "404" in why and len([c for c in GST["calls"] if c[:2] == ["pacman", "-U"]]) == 3, (ok_, why))
import threading as _th
def gst_join():
    for t in _th.enumerate():
        if t.name == "gst-heal": t.join(10)
logs9 = []
ag9 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logs9.append, rec=rec)
GST.update(have=False, calls=[], fail=set())
r1 = ag9.gst_heal(); r2 = ag9.gst_heal(); gst_join()
ck("agent: thiếu → cài ở luồng nền (không chặn hỏi máy chủ); đang cài thì không mở thêm", r1 == "start" and r2 in ("busy", "ok") and ag9.gst_state == "ok"
   and len([c for c in GST["calls"] if c[:2] == ["pacman", "-U"]]) == 1, (r1, r2, ag9.gst_state))
ck("… ghi nhật ký 'đã cài gst-plugin-pipewire'", any("đã cài gst-plugin-pipewire 1:1.6.8-1" in m for m in logs9), logs9[-3:])
n0 = len(GST["calls"])
ck("đã đủ → không dò / không cài nữa", ag9.gst_heal() == "ok" and len(GST["calls"]) == n0)
ag10 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logs9.append, rec=rec)
GST.update(have=False, calls=[], fail={"x86_64"})
ag10.gst_heal(); gst_join()
ck("cài lỗi → 'fail', trong 6 giờ không thử lại", ag10.gst_state == "fail" and ag10.gst_heal() == "wait", ag10.gst_state)
ag10.gst_try -= cbagent.GST_RETRY_S + 1; GST.update(fail=set())
ag10.gst_heal(); gst_join()
ck("quá 6 giờ → thử lại, cài được", ag10.gst_state == "ok", ag10.gst_state)
GST.update(have=True, calls=[])
ag11 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logs9.append, rec=rec)
ck("máy có sẵn pipewiresrc → 'ok' ngay, không gọi pacman", ag11.gst_heal() == "ok" and not [c for c in GST["calls"] if c[0] == "pacman"], GST["calls"])

print("6d. 23.11c: máy cài từ ISO thiếu danh sách gói pacman (khách 'pacman -S xz 7zip' báo target not found) → agent tự tải")
def pac_join():
    for t in _th.enumerate():
        if t.name == "pac-heal": t.join(10)
pac_join()                                                          # các agent ở phần trên (tick) đã tự tải danh sách giả → làm lại từ đầu
shutil.rmtree(cbagent.PACDB); os.makedirs(cbagent.PACDB); PAC.update(fail=False, old=False, calls=[])
ck("chưa có danh sách nào → tuổi None, 0 kho", cbagent.pacdb_age() is None and cbagent.pacdb_count() == 0)
with open(cbagent.ARCH_MIRRORLIST, "w") as f: f.write("## Arch Linux repository mirrorlist\n#Server = https://a.example/$repo/os/$arch\n")
ck("mirrorlist Arch toàn dòng tắt → thêm máy chủ chính thức (1 lần)", cbagent.pac_mirror_fix() is True and cbagent.pac_mirror_fix() is False
   and open(cbagent.ARCH_MIRRORLIST).read().count("Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch") == 1)
with open(cbagent.ARCH_MIRRORLIST, "w") as f: f.write("Server = https://mirror.example/archlinux/$repo/os/$arch\n")
ck("mirrorlist có máy chủ → không đụng", cbagent.pac_mirror_fix() is False and "geo.mirror" not in open(cbagent.ARCH_MIRRORLIST).read())
ck("không có mirrorlist → không tạo", cbagent.pac_mirror_fix(os.path.join(PACT, "khong-co")) is False and not os.path.exists(os.path.join(PACT, "khong-co")))
open(cbagent.PACDB_LOCK, "w").close()
ok_, why = cbagent.pacdb_sync()
ck("khách đang chạy pacman (db.lck) → không chạy, không xoá khoá", not ok_ and "db.lck" in why and not PAC["calls"] and os.path.exists(cbagent.PACDB_LOCK), (ok_, why))
os.remove(cbagent.PACDB_LOCK)
logsP = []
agP = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logsP.append, rec=rec)
r1 = agP.pac_heal(); r2 = agP.pac_heal(); pac_join()
ck("thiếu → tải ở luồng nền đúng lệnh 'pacman -Sy --noconfirm' (không -u: không nâng cấp gói); đang tải thì không mở thêm",
   r1 == "start" and r2 in ("busy", "ok") and agP.pac_state == "ok" and PAC["calls"] == [["pacman", "-Sy", "--noconfirm"]], (r1, r2, agP.pac_state, PAC["calls"]))
ck("… có 4 kho, ghi nhật ký 'đã tải danh sách gói'", cbagent.pacdb_count() == 4 and any("đã tải danh sách gói (4 kho)" in m for m in logsP), logsP[-2:])
ck("danh sách mới → 'ok', không tải nữa", agP.pac_heal() == "ok" and len(PAC["calls"]) == 1)
for n in os.listdir(cbagent.PACDB): os.utime(os.path.join(cbagent.PACDB, n), (time.time() - 8 * 86400,) * 2)
PAC.update(old=True)
agP.pac_try -= cbagent.PACDB_RETRY_S + 1; agP.pac_ok_at -= cbagent.PACDB_MAX_AGE_S + 1          # 8 ngày sau
r3 = agP.pac_heal(); pac_join()
ck("cũ hơn 7 ngày → tải lại", r3 == "start" and len(PAC["calls"]) == 2 and agP.pac_state == "ok", (r3, PAC["calls"]))
agP.pac_try -= cbagent.PACDB_RETRY_S + 1
ck("máy chủ gói chưa có bản mới (tải xong vẫn cũ) → 7 ngày sau mới tải lại, không tải mỗi giờ", agP.pac_heal() == "ok" and len(PAC["calls"]) == 2)
shutil.rmtree(cbagent.PACDB); os.makedirs(cbagent.PACDB); PAC.update(fail=True, old=False, calls=[])
agQ = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logsP.append, rec=rec)
agQ.pac_heal(); pac_join()
ck("chưa có mạng → 'fail', trong 1 giờ không thử lại", agQ.pac_state == "fail" and agQ.pac_heal() == "wait" and len(PAC["calls"]) == 1
   and any("chưa tải được danh sách gói" in m and "60 phút sau thử lại" in m for m in logsP), (agQ.pac_state, logsP[-1:]))
agQ.pac_try -= cbagent.PACDB_RETRY_S + 1; PAC.update(fail=False)
agQ.pac_heal(); pac_join()
ck("quá 1 giờ, có mạng → tải được", agQ.pac_state == "ok" and cbagent.pacdb_count() == 4, agQ.pac_state)
_tk = pcagent.Agent.tick; seen = []
pcagent.Agent.tick = lambda self: 7
agQ.pac_heal = lambda: seen.append("pac")
try: rt = agQ.tick(); agQ.rebooting = True; agQ.tick()
finally: pcagent.Agent.tick = _tk
ck("mỗi nhịp agent xét danh sách gói (trừ lúc đang khởi động lại / cài lại)", rt == 7 and seen == ["pac"], (rt, seen))

print("6e. 23.11c: phần mềm khách đổi tham số nhân kiểu GRUB (AccountOps: mitigations=off zswap.enabled=0) → chép sang systemd-boot")
G0 = "GRUB_DEFAULT=0\nGRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX_DEFAULT='nowatchdog nvme_load=YES zswap.enabled=0 splash loglevel=3'\nGRUB_CMDLINE_LINUX=\"\"\n# GRUB_CMDLINE_LINUX_DEFAULT=\"cu\"\n"
G1 = G0.replace("'nowatchdog nvme_load=YES zswap.enabled=0 splash loglevel=3'", '"nowatchdog nvme_load=YES zswap.enabled=0 splash loglevel=3 mitigations=off"')
with open(cbagent.GRUB_DEFAULT, "w") as f: f.write(G0)
ck("đọc tham số trong /etc/default/grub (nháy đơn / kép, bỏ dòng chú thích, KHÔNG chạy file)",
   cbagent.grub_cmdline_tokens() == ["nowatchdog", "nvme_load=YES", "zswap.enabled=0", "splash", "loglevel=3"], cbagent.grub_cmdline_tokens())
ck("không có file grub → None", cbagent.grub_cmdline_tokens(os.path.join(PACT, "khong-co")) is None)
B = ["root=UUID=abc", "rootflags=subvol=/@", "rw", "quiet", "nowatchdog", "loglevel=4"]
ck("gộp: giữ root= / rootflags= / rw của CloudBlue, trùng tên lấy bản grub, bỏ root= / rw trong file grub",
   cbagent.cmdline_merge(B, ["nowatchdog", "loglevel=3", "mitigations=off", "root=/dev/sda1", "rw", "mitigations=off"])
   == ["root=UUID=abc", "rootflags=subvol=/@", "rw", "quiet", "nowatchdog", "loglevel=3", "mitigations=off"])
os.makedirs(cbagent.SDBOOT_DIR)
E = "title   CachyOS\nlinux   /vmlinuz-linux-cachyos\ninitrd  /initramfs-linux-cachyos.img\noptions root=UUID=abc rootflags=subvol=/@ rw quiet nowatchdog\n"
for n in ("linux-cachyos.conf", "linux-cachyos-fallback.conf"):
    with open(os.path.join(cbagent.SDBOOT_DIR, n), "w") as f: f.write(E.replace("initramfs-linux-cachyos", "initramfs-linux-cachyos-fallback" if "fallback" in n else "initramfs-linux-cachyos"))
open(cbagent.CB_RELEASE, "w").close(); now = time.time()
os.utime(cbagent.GRUB_DEFAULT, (now - 3600, now - 3600)); os.utime(cbagent.CB_RELEASE, (now - 600, now - 600))
STP = os.path.join(PACT, "cmdline.json")
opts = lambda n="linux-cachyos.conf": re.search(r"(?m)^options (.*)$", open(os.path.join(cbagent.SDBOOT_DIR, n)).read()).group(1)
r = cbagent.sdboot_sync(STP)
ck("file grub chưa đổi từ lúc cài → không đụng mục khởi động, chỉ ghi phần gốc", r is None and opts() == "root=UUID=abc rootflags=subvol=/@ rw quiet nowatchdog"
   and json.load(open(STP))["base"]["linux-cachyos.conf"][0] == "root=UUID=abc", (r, opts()))
with open(cbagent.GRUB_DEFAULT, "w") as f: f.write(G1)
r = cbagent.sdboot_sync(STP)
ck("bộ cài khách sửa file grub (thêm mitigations=off) → chép sang CẢ 2 mục (thường + fallback), giữ root= / dòng linux / initrd",
   r and "2 mục" in r and opts() == "root=UUID=abc rootflags=subvol=/@ rw quiet nowatchdog nvme_load=YES zswap.enabled=0 splash loglevel=3 mitigations=off"
   and opts("linux-cachyos-fallback.conf") == opts() and "initrd  /initramfs-linux-cachyos-fallback.img" in open(os.path.join(cbagent.SDBOOT_DIR, "linux-cachyos-fallback.conf")).read(), (r, opts()))
ck("chưa đổi gì thêm → không ghi lại", cbagent.sdboot_sync(STP) is None)
with open(cbagent.GRUB_DEFAULT, "w") as f: f.write(G0)
os.utime(cbagent.GRUB_DEFAULT, (now + 5, now + 5))
r = cbagent.sdboot_sync(STP)
ck("khách bỏ tham số (sửa lại file grub) → mục khởi động bỏ theo", r and "mitigations=off" not in opts() and opts().startswith("root=UUID=abc rootflags=subvol=/@ rw quiet"), (r, opts()))
os.remove(STP)
with open(cbagent.GRUB_DEFAULT, "w") as f: f.write(G1)
for n in os.listdir(cbagent.SDBOOT_DIR):
    with open(os.path.join(cbagent.SDBOOT_DIR, n), "w") as f: f.write(E)
r = cbagent.sdboot_sync(STP)
ck("máy đang chạy (agent cũ) đã lỡ sửa file grub SAU lúc cài (như CB-139) → lần đầu agent mới chạy là chép luôn", r and "mitigations=off" in opts(), (r, opts()))
ck("máy không khởi động bằng systemd-boot (không có /boot/loader/entries) → không làm gì",
   cbagent.sdboot_sync(STP, entries=os.path.join(PACT, "khong-co")) is None)
_which = cbagent.shutil.which; cbagent.shutil.which = lambda n: "/usr/bin/" + n
try: g1 = cbagent.grub_dir_fix(); g2 = cbagent.grub_dir_fix()
finally: cbagent.shutil.which = _which
ck("có gói grub mà thiếu /boot/grub → tạo (grub-mkconfig của phần mềm khách chạy xong), có rồi thì thôi", g1 is True and g2 is False and os.path.isdir(cbagent.GRUB_DIR), (g1, g2))
logsG = []
agG = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, base, logsG.append, rec=rec)
with open(cbagent.GRUB_DEFAULT, "w") as f: f.write(G1.replace("mitigations=off", "mitigations=off threadirqs"))
os.utime(cbagent.GRUB_DEFAULT, (now + 9, now + 9))
agG.boot_heal()
ck("agent (mỗi nhịp) chép tham số mới + ghi nhật ký", "threadirqs" in opts() and any("đã chép tham số nhân" in m for m in logsG), logsG[-2:])

print("6c. 22.11g: lỗi mở màn hình gần nhất (cbremote ghi logs/remote.err) → info.rmt.e (xem được trên web / SQL, không cần ngồi ở máy)")
os.makedirs(os.path.join(base, "logs"), exist_ok=True)
with open(os.path.join(base, "logs", "remote.err"), "w") as f: f.write("%d KWin: thieu zkde_screencast; cong XDG: Start: KDE chua tra loi sau 10 giay\n" % (time.time() - 180))
_i = ag11.info()
ck("có lỗi mới (3 phút trước) → rmt.e = '3p: …'", _i["rmt"].get("e", "").startswith("3p: KWin: thieu zkde_screencast; cong XDG: Start"), _i["rmt"])
with open(os.path.join(base, "logs", "remote.err"), "w") as f: f.write("%d loi cu\n" % (time.time() - 2 * 86400))
ck("lỗi cũ hơn 1 ngày → không báo", "e" not in ag11.info()["rmt"], ag11.info()["rmt"])
os.remove(os.path.join(base, "logs", "remote.err"))
ck("không có tệp lỗi → không báo, không lỗi", "e" not in ag11.info()["rmt"])

print("6f. 05.12a · Tự cài Google Chrome trên VPS ảo hoá Linux (chỉ khi có VM_MARK; không đụng CachyOS; khách gỡ không cài lại; lỗi 3 lần thôi)")
def _chr_join():
    for t in _th.enumerate():
        if t.name == "chrome-heal": t.join(10)

_vm_mark0 = cbagent.VM_MARK
_chr_dir = tempfile.mkdtemp()
try:
    # Không phải VPS (CachyOS, không có VM_MARK) → không làm gì
    cbagent.VM_MARK = os.path.join(_chr_dir, "khong-co-vm-mark")
    b_nv = os.path.join(_chr_dir, "nv"); os.makedirs(b_nv)
    chr_calls = []
    ag_nv = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("pc"), net, b_nv, lambda m: None, rec=rec)
    r_nv = ag_nv.chrome_heal(installer=lambda: chr_calls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
    ck("không phải VPS (không có VM_MARK) → không làm gì, không ghi logs/chrome.done",
       r_nv == "not_vm" and not chr_calls and not os.path.exists(os.path.join(b_nv, "logs", "chrome.done")), (r_nv, chr_calls))

    # Có VM_MARK (VPS ảo hoá Linux)
    cbagent.VM_MARK = os.path.join(_chr_dir, "cloudblue-vm")
    open(cbagent.VM_MARK, "w").write("2026-12-05\n")

    # Đã có Chrome → không cài, ghi chrome.done; khách gỡ sau đó → không cài lại
    b_hv = os.path.join(_chr_dir, "hv"); os.makedirs(b_hv)
    ag_hv = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_hv, lambda m: None, rec=rec)
    r_hv = ag_hv.chrome_heal(installer=lambda: chr_calls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: True)
    ag_hv2 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_hv, lambda m: None, rec=rec)
    r_hv2 = ag_hv2.chrome_heal(installer=lambda: chr_calls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
    ck("VPS Linux đã có Chrome → không cài, ghi logs/chrome.done; khách gỡ sau đó → không cài lại",
       r_hv == "present" and r_hv2 == "done" and not chr_calls and json.load(open(os.path.join(b_hv, "logs", "chrome.done")))["ok"] is True, (r_hv, r_hv2, chr_calls))

    # Chưa có Chrome → cài nền 1 lần, ghi logs/chrome.done; lần sau khách gỡ → không cài lại
    b_ok = os.path.join(_chr_dir, "ok"); os.makedirs(b_ok)
    ag_ok = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_ok, lambda m: None, rec=rec)
    r_ok = ag_ok.chrome_heal(installer=lambda: chr_calls.append("inst") or (True, "131.0.6778.85"), exists_fn=lambda: False)
    _chr_join()
    d_ok = json.load(open(os.path.join(b_ok, "logs", "chrome.done")))
    ag_ok2 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_ok, lambda m: None, rec=rec)
    r_ok2 = ag_ok2.chrome_heal(installer=lambda: chr_calls.append("inst") or (True, "131.0.6778.85"), exists_fn=lambda: False)
    ck("VPS Linux chưa có Chrome → cài nền 1 lần, ghi logs/chrome.done (ok, ver, tries, ts); khách gỡ → không cài lại",
       r_ok == "start" and chr_calls == ["inst"] and d_ok.get("ok") is True and d_ok.get("ver") == "131.0.6778.85"
       and d_ok.get("tries") == 1 and r_ok2 == "done", (r_ok, d_ok, r_ok2, chr_calls))

    # Thất bại 3 lần qua 3 lần khởi động → lần 4 thôi
    b_fl = os.path.join(_chr_dir, "fl"); os.makedirs(b_fl)
    fl_calls = []
    for _ in range(3):
        ag_fl = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_fl, lambda m: None, rec=rec)
        r_fl = ag_fl.chrome_heal(installer=lambda: fl_calls.append(1) or (False, "apt loi"), exists_fn=lambda: False)
        _chr_join()
        assert r_fl == "start"
    d_fl = json.load(open(os.path.join(b_fl, "logs", "chrome.done")))
    ag_fl4 = cbagent.LinuxAgent(cbagent.LinuxSys(), FakeHost("vps"), net, b_fl, lambda m: None, rec=rec)
    r_fl4 = ag_fl4.chrome_heal(installer=lambda: fl_calls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
    ck("VPS Linux cài lỗi 3 lần → ghi tries=3; lần 4 thôi không thử nữa",
       len(fl_calls) == 3 and d_fl.get("ok") is False and d_fl.get("tries") == 3 and r_fl4 == "give_up", (len(fl_calls), d_fl, r_fl4))
finally:
    cbagent.VM_MARK = _vm_mark0
    shutil.rmtree(_chr_dir, ignore_errors=True)

print("7. Phần chạy được trên máy này (không cần máy CachyOS)")
ck("đường dẫn kiểu Windows của lõi agent → Linux", cbagent.P("logs\\emu.json") == "logs/emu.json")
ck("selfcheck", cbagent.main(["selfcheck"]) == 0)
ck("tên khách trên Linux từ tài khoản Windows 'PC' → 'pc'", C.linux_user("PC") == "pc")

shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(EFIV, ignore_errors=True); shutil.rmtree(PACT, ignore_errors=True)
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
