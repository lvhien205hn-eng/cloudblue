# -*- coding: utf-8 -*-
"""14/12n · #171–#178 · Kiểm tra toàn diện:
  1. #171/#172 Admin điều khiển trực tiếp BẤT KỲ máy thật nào qua ?rd=<uuid> (bluestream/cpapi rd_<uuid> CHỈ cho admin, không đụng CloudPhone)
  2. #172/#174 Sửa gốc lỗi bấm Root không chạy: realtools.real_req_add/take_ex(force=True), cloudphoned._real_take_reqs chạy ngay real_do_root(force=True) trên mọi trạng thái & máy có khách, tự bật Recovery Magisk, luôn ghi tiến độ/lỗi vào note (không lọc &status=eq.new), realphone.root_supported_hw hỗ trợ Box P30 đổi model
  3. #173/#178 Box P30 LAN: reallan timeout 0.85s + quét 2 lượt ARP + dò mọi card eth0/eth1/usb0/ncm0/enx* + không restart adbd khi service.adb.tcp.port==5555 + diagnose_box_p30 + cpapi admin/real-lan
  4. #176 Giao diện Admin chia 4 hạng mục (Máy chủ — Máy khách thuê — Lịch sử — Tiền thu & Chi phí điện + tính lãi ròng) cho cả VPS GPU (Máy PC), VPS ảo hoá, và Máy thật (Playwright + ảnh chụp)
  5. sua-tat-ca.py VER == '14/12n' · cb-gen >= 2026121416 · mọi FILES mark & MUST khớp 100%.
"""
import ast, importlib.util, io, json, os, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


print("=== 14/12n · #171–#178 Admin điều khiển máy thật · Ép Root Magisk · Box P30 LAN · Chia 4 mục VPS/VM/Máy thật ===")
rl = load_mod("reallan_1412n", "windows", "reallan.py")
rp = load_mod("realphone_1412n", "windows", "realphone.py")
rt = load_mod("realtools_1412n", "windows", "realtools.py")
sua = load_mod("sua_1412n", "realphone", "sua-may-that.py")

for rel in ("windows/reallan.py", "windows/realphone.py", "windows/realtools.py", "realphone/real_stream.py", "realphone/real_panel.py", "realphone/sua-may-that.py", "realphone/real_daemon.py", "realphone/real_api.py"):
    ast.parse(rd(*rel.split("/")), rel)
ck("1. AST hợp lệ cho 8 file Python", True)

# 2. #173/#178 Box P30 LAN
ck("2a. reallan timeout >= 0.8s & REALLAN_VER == '14/12n'",
   rl.DEFAULT_CONNECT_TIMEOUT >= 0.8 and rl.REALLAN_VER in ("14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12r14", "27/12r1"), (rl.DEFAULT_CONNECT_TIMEOUT, rl.REALLAN_VER))

p_ncm = rl.parse_phone_net(
    "@@eth=\n@@eth1=\n@@usb=\n@@rndis=\n@@ncm=12: ncm0    inet 192.168.1.144/24 brd 192.168.1.255 scope global ncm0\n"
    "@@anyeth=\n@@wlan=\n@@ethlink=12: ncm0: <UP,LOWER_UP>;\n@@wifi_on=0\n"
    "@@route=8.8.8.8 via 192.168.1.1 dev ncm0 src 192.168.1.144\n"
    "@@tcpport=5555\n@@usbstate=configured\n@@board=exynos9820\n@@bl=G973FXXSGHWC1\n"
)
ck("2b. parse_phone_net nhận dạng cả ncm0/enx*, adb_tcp_port=5555, usb_state, hw_board, hw_bootloader",
   p_ncm["net_via"] == "lan" and p_ncm["eth0"] == "192.168.1.144" and p_ncm["eth_if"] == "ncm0"
   and p_ncm["adb_tcp_port"] == 5555 and p_ncm["hw_board"] == "exynos9820" and p_ncm["hw_bootloader"] == "G973FXXSGHWC1", p_ncm)

# Kiểm tra enable_phone_lan_adb KHÔNG restart adbd khi service.adb.tcp.port đã là 5555
tcp_calls = []
def _fake_adb_already(args, timeout=15):
    tcp_calls.append(list(args))
    if "shell" in args:
        cmd = args[-1]
        if "@@tcp=" in cmd:
            return 0, "@@tcp=5555\n"
        if "su -c id" in cmd:
            return 1, ""
    return 0, ""

r_already = rl.enable_phone_lan_adb("SER_USB_1", port=5555, run_fn=_fake_adb_already)
ck("2c. enable_phone_lan_adb bỏ qua adb tcpip (không ngắt adbd) khi cổng 5555 đã mở sẵn",
   r_already["ok"] and r_already.get("already_open") is True and not any("tcpip" in c for c in tcp_calls), (r_already, tcp_calls))

# 3. #172/#174 Root support cho Box P30 đổi model + real_req_add/take_ex(force=True)
ck("3a. root_supported_hw nhận main Samsung S10/S9 trong Box P30 đã đổi model (Armor-8 / Armor-Pad-3-Pro), vẫn từ chối bản Mỹ U1",
   rp.root_supported_hw("Armor-Pad-3-Pro", board="exynos9820", bootloader="G973FXXSGHWC1")
   and rp.root_supported_hw("Armor-8", model_id="s10")
   and not rp.root_supported_hw("SM-G973U1", bootloader="G973U1UES9IWA1")
   and rp.root_supported("SM-G973F")
   and not rp.root_supported("Armor-8"), "root_supported_hw mismatch")

with tempfile.TemporaryDirectory() as td:
    rf = os.path.join(td, "real-req.json")
    ok1 = rt.real_req_add(rf, "af6224493925ae", "root", force=True)
    ok2 = rt.real_req_add(rf, "af6224493925ae", "lan", force=False)
    ex = rt.real_req_take_ex(rf)
    ck("3b. real_req_add/take_ex giữ cờ force=True & hỗ trợ lệnh 'lan' đồng thời tương thích real_req_take_all",
       ok1 and ok2 and ex == {"af6224493925ae": {"acts": ["root", "lan"], "force": True}}, ex)

# 4. Kiểm tra mã nguồn bluestream, cpapi, cloudphoned, play.html
bs_src = rd("realphone", "real_stream.py")
cp_src = rd("realphone/real_api.py")
cpd_src = rd("realphone/real_daemon.py")
play_src = rd("blueroblox-site", "play.html")

ck("4a. bluestream.authorize & cpapi.phone_of hỗ trợ rd_<uuid> CHỈ cho admin (không đụng luồng CloudPhone)",
   're.fullmatch(r"rd[_:]([0-9a-fA-F-]{36})", pid)' in bs_src
   and 'if not me.get("admin"):' in bs_src
   and 'def _wake_real_admin_bg(' in bs_src
   and 're.fullmatch(r"rd[_:]([0-9a-fA-F-]{36})", str(pid or ""))' in cp_src
   and 'if act == "real-lan" and self.command == "POST":' in cp_src)

ck("4b. cloudphoned._real_take_reqs & real_do_root(force=True) ép chạy theo quyền Admin, không lọc &status=eq.new khi force=True",
   'def real_do_root(d, sr, force=False):' in cpd_src
   and 'note_cond = "" if force else "&status=eq.new"' in cpd_src
   and 'real_do_root(d, sr, force=True)' in cpd_src
   and 'if not is_force and d.get("phone_id") and not _real_admin_rent(d):' in cpd_src)

ck("4c. play.html web-3.66+ hỗ trợ ?rd=<uuid> (Admin điều khiển trực tiếp máy thật)",
   ('VER = "web-3.66"' in play_src or 'VER = "web-3.67"' in play_src or ('VER = "web-3.68"' in play_src or 'VER = "web-3.69"' in play_src or 'VER = "web-3.70"' in play_src or 'VER = "web-3.71"' in play_src or 'VER = "web-3.72"' in play_src or 'VER = "web-3.73"' in play_src or 'VER = "web-3.74"' in play_src or 'VER = "web-3.75"' in play_src or 'VER = "web-3.76"' in play_src or 'VER = "web-3.77"' in play_src or 'VER = "web-3.78"' in play_src or 'VER = "web-3.79"' in play_src)) and 'const RDM =' in play_src and 'P.kind === "rd"' in play_src and 'openPhone(RDM, "rd")' in play_src)

# 5. sua-tat-ca.py 14/12n
sua_src = rd("realphone", "sua-may-that.py")
miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, *gp.split("/")), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("5. sua-tat-ca.py VER == '14/12n' · cb-gen >= 2026121416 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e") and sua.gen_of(sua_src.encode()) >= 2026121416 and len(miss) == 0, miss)

# 6. Playwright UI test: #171 #172 #176 (VPS GPU, VPS ảo hoá, Máy thật + chi phí điện + ▶ Điều khiển + 🔓 Cài Root Magisk)
idx_src = rd("blueroblox-site", "index.html")
ck("6a. index.html có đủ 4 mục (Máy chủ / Máy khách thuê / Lịch sử / Tiền thu & Điện) cho VPS GPU, VPS ảo hoá, Máy thật + CB_ELEC",
   'id="pcs-adm-slot"' in idx_src and 'id="pcs-hist-tbl"' in idx_src and 'id="pca-elec"' in idx_src
   and 'id="vma-hist"' in idx_src and 'id="vma-elec"' in idx_src
   and 'id="rla-subtabs"' in idx_src and 'id="rl-hist-body"' in idx_src and 'id="rla-elec"' in idx_src
   and 'window.CB_ELEC =' in idx_src and 'href="/play.html?rd=' in idx_src and '🔓 Cài Root Magisk' in idx_src)

try:
    from playwright.sync_api import sync_playwright
    _HAS_PW = True
except ImportError:
    _HAS_PW = False

if _HAS_PW:
    import shutil
    FAKE = os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js")
    CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", shutil.which("google-chrome"), shutil.which("chromium")) if p and os.path.isfile(p)), None)
    SHOT_DIR = os.environ.get("SHOTS") or os.path.join(tempfile.gettempdir(), "shots-1412n")
    os.makedirs(SHOT_DIR, exist_ok=True)

    ADM_REAL = {
        "name": "BlueReal", "on": True, "max_days": 90,
        "models": [{"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 6000, "active": True, "sort": 1, "stock": 1, "devices": 2}],
        "devices": [
            {"id": "11111111-1111-4111-8111-111111111111", "model_id": "s10", "label": "Galaxy S10 #18", "node": "win93", "serial": "s18", "status": "rented", "phone_id": "p18", "online": True,
             "last_seen": "2026-12-14T14:00:00Z", "battery": 95, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "lan", "eth0": "192.168.1.118", "via": "lan", "adb_tcp_port": 5555, "rented_by": "customer", "at": "2026-12-14T14:00:00Z"}),
             "phone": {"id": "p18", "name": "Galaxy S10", "status": "active", "expires_at": "2026-12-21T12:00:00Z", "user": "khach_thue"}},
            {"id": "22222222-2222-4222-8222-222222222222", "model_id": "s10", "label": "Galaxy S10 #07", "node": "win93", "serial": "s07", "status": "ready", "phone_id": None, "online": True,
             "last_seen": "2026-12-14T14:00:00Z", "battery": 99, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "none", "via": "usb", "adb_tcp_port": 5555, "at": "2026-12-14T14:00:00Z"}), "phone": None},
        ],
        "seen": []
    }
    PC_RENTALS = {
        "product": "prod-vpsgpu", "reinstall_max": 3, "os": [{"id": "22h2", "name": "Windows 10 Pro 22H2"}],
        "free": [{"id": "pc-free-1", "name": "PC-99", "online": True}],
        "rentals": [
            {"id": 1, "state": "active", "days": 7, "total": 342000, "os_name": "Windows 10 Pro 22H2", "created_at": "2026-12-14T10:00:00Z", "until": "2026-12-21T10:00:00Z", "left": 3, "used": 0,
             "user": {"username": "caubebanbanhmi", "email": "can@gmail.com"}, "pc": {"id": "pc-230", "name": "230", "code": "230", "online": True, "os": "22h2"}},
            {"id": 2, "state": "ended", "days": 7, "total": 350000, "os_name": "Windows 10 Pro 1511", "created_at": "2026-12-06T08:00:00Z", "ended_at": "2026-12-13T18:00:00Z", "left": 0, "used": 1, "end_why": "expired",
             "user": {"username": "banbanhmi", "email": "ban@gmail.com"}, "pc": {"id": "pc-230", "name": "230", "code": "230", "online": True, "os": "22h2"}},
            {"id": 3, "state": "cancelled", "days": 3, "total": 190000, "os_name": "Windows 10 Pro 22H2", "created_at": "2026-12-12T08:00:00Z", "ended_at": "2026-12-12T08:35:00Z", "left": 0, "used": 0,
             "user": {"username": "longvo", "email": "long@gmail.com"}, "pc": None},
        ]
    }
    VM_ADM = {
        "settings": {"sell": True, "cpu_over": 3, "ram_reserve_mb": 4096, "disk_over": 1.5},
        "hosts": [{"id": "pve1", "name": "PVE-01", "status": "ready", "online": True, "slots": 20, "last_seen": "2026-12-14T14:00:00Z",
                   "info": {"cpu": "Xeon E5-2680v4", "threads": 56, "ram_mb": 131072, "disk_gb": 2000, "ver": "09/12a"}, "metrics": {"cpu": 22, "ram_used_mb": 32000, "running": 2, "tpl": ["tpl-w10"]}, "used": {"n": 2, "cores": 8, "ram_mb": 16384, "disk_gb": 100}}],
        "vps": [
            {"id": 101, "status": "running", "want": "running", "online": True, "user": "khach_vm1", "plan": "4vCPU-8G", "cores": 4, "ram_mb": 8192, "disk_gb": 50, "image": "Win10", "host": "pve1", "slot": 1, "left": 2, "created_at": "2026-12-10T00:00:00Z", "until": "2026-12-25T00:00:00Z", "pc": "vm-pc-1"},
            {"id": 99, "status": "deleted", "want": "stopped", "online": False, "user": "khach_cu", "plan": "2vCPU-4G", "cores": 2, "ram_mb": 4096, "disk_gb": 40, "image": "Win10", "host": "pve1", "slot": 2, "left": 0, "created_at": "2026-11-20T00:00:00Z", "until": "2026-12-01T00:00:00Z", "end_why": "expired"},
        ],
        "plans": [], "images": []
    }
    HOOK_JS = """(() => {
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        admin_real_state: () => (%s),
        admin_real_revenue: () => ({ today: 180000, today_orders: 3, month: 3600000, month_orders: 45, prev: 2400000, total: 9500000, paid_orders: 120, new_amt: 2600000, new_cnt: 30, renew_amt: 1000000, renew_cnt: 15, by_model: [], by_device: [], recent: [] }),
        pc_admin_rentals: () => (%s),
        admin_pc_revenue: () => ({ months: [{ month: "2026-12", amount_total: 4200000, cash_total: 4800000, rows: [{ pc: "pc-230", name: "230", amount: 1200000, cash: 1400000 }] }] }),
        vm_admin_state: () => (%s),
        vm_admin_revenue: () => ({ months: [{ month: "2026-12", amount_total: 5100000, cash_total: 5500000, closed: false, rows: [{ host: "pve1", name: "PVE-01", amount: 5100000, cash: 5500000 }] }] }),
        realphone_catalog: () => ({ name: "BlueReal", on: true, max_days: 90, models: [] }),
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: {} }),
      });
    })();""" % (json.dumps(ADM_REAL), json.dumps(PC_RENTALS), json.dumps(VM_ADM))

    fake_js = open(FAKE, encoding="utf-8").read()
    errs = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": CHROME} if CHROME else {}), args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1440, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); localStorage.removeItem('adm_sub_real'); localStorage.removeItem('adm_sub_pc'); localStorage.removeItem('adm_sub_vm'); } catch (e) {}"
                            % (json.dumps({
                                "admin": True,
                                "db": {
                                    "product_list": [], "products": [],
                                    "pc_machines": [{"id": "pc-230", "name": "230", "code": "230", "approved": True, "status": "rented", "os": "22h2", "last_seen": "2026-12-14T14:00:00Z", "info": {"cpu": "Xeon", "cores": 24, "ram_gb": 64}}],
                                    "pc_settings": [{"id": 1, "poll_s": 30, "auto_approve": True}],
                                    "pc_orders": [],
                                    "cloud_phones": [{"id": "hist-1", "name": "Galaxy S10", "node": "win93", "real_device": "22222222-2222-4222-8222-222222222222", "real_model": "s10", "real_test": False, "status": "cancelled", "days": 7, "paid": 42000, "created_at": "2026-12-07T10:00:00Z", "updated_at": "2026-12-14T10:00:00Z", "error": "Hết hạn"}],
                                    "cloud_nodes": [{"id": "win93", "name": "Server 18-- phone that", "stream": {"api": "https://phone93.cloudblue.vn"}}],
                                    "profiles": []
                                }
                            }), HOOK_JS))
        page = ctx.new_page()
        def _route(route):
            u = route.request.url
            if u.split("#")[0].split("?")[0] in ("https://cloudblue.test/admin", "https://cloudblue.test/"):
                return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=idx_src)
            if "supabase-js" in u:
                return route.fulfill(status=200, content_type="application/javascript", body=fake_js)
            return route.fulfill(status=204, body="")
        page.route("**/*", _route)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto("https://cloudblue.test/admin", wait_until="load")
        page.wait_for_timeout(1500)

        # Test 1: VPS GPU (pane-pc) 4 subtabs
        page.evaluate("() => setTab('pc')")
        page.wait_for_timeout(1000)
        page.click('#pane-pc .subtabs button[data-sub="rented"]')
        page.wait_for_timeout(300)
        pc_rent_rows = page.locator('#pcs-adm-tbl tr[data-r]').count()
        page.screenshot(path=os.path.join(SHOT_DIR, "01-vpsgpu-khach-thue.png"))
        page.click('#pane-pc .subtabs button[data-sub="history"]')
        page.wait_for_timeout(300)
        pc_hist_rows = page.locator('#pcs-hist-tbl tr').count()
        page.screenshot(path=os.path.join(SHOT_DIR, "02-vpsgpu-lich-su.png"))
        page.click('#pane-pc .subtabs button[data-sub="finance"]')
        page.wait_for_timeout(300)
        pc_elec_net = page.locator('#cbe-pc-net').text_content() or ""
        page.screenshot(path=os.path.join(SHOT_DIR, "03-vpsgpu-tien-thu-dien.png"))
        ck("6b. VPS GPU tách sạch Máy khách thuê (1 đang thuê) · Lịch sử (2 đã kết thúc/huỷ) · Tiền thu & Điện có Lãi ròng",
           pc_rent_rows == 1 and pc_hist_rows == 2 and ("đ" in pc_elec_net), (pc_rent_rows, pc_hist_rows, pc_elec_net))

        # Test 2: VPS ảo hoá (pane-vm) 4 subtabs
        page.evaluate("() => setTab('vm')")
        page.wait_for_timeout(1000)
        page.click('#pane-vm .subtabs button[data-sub="history"]')
        page.wait_for_timeout(300)
        vm_hist_cnt = page.locator('#vma-hist .vma-vps').count()
        page.click('#pane-vm .subtabs button[data-sub="finance"]')
        page.wait_for_timeout(300)
        vm_elec_net = page.locator('#cbe-vm-net').text_content() or ""
        page.screenshot(path=os.path.join(SHOT_DIR, "04-vps-ao-hoa-tien-thu-dien.png"))
        ck("6c. VPS ảo hoá có tab Lịch sử (1 VPS đã xoá) · Tiền thu & Chi phí điện có Lãi ròng",
           vm_hist_cnt == 1 and ("đ" in vm_elec_net), (vm_hist_cnt, vm_elec_net))

        # Test 3: Máy thật (pane-real) — ▶ Điều khiển trên CẢ kho máy & khách thuê + 🔓 Cài Root Magisk ngay cả trên máy có khách thuê + 4 mục
        page.evaluate("() => setTab('real')")
        page.wait_for_timeout(1000)
        real_check = page.evaluate("""() => {
          const freeCtrl = document.querySelector('#rl-tbl-free a[href*="/play.html?rd=22222222"]');
          const rentCtrl = document.querySelector('#rl-tbl-rent a[href*="/play.html?rd=11111111"]');
          const rentRoot = document.querySelector('#rl-tbl-rent tr.rlchk button[data-rlact="root"]');
          const hasLanBtn = !!document.getElementById('rlk-lan');
          const tabs = [...document.querySelectorAll('#rla-subtabs button[data-rlsub]')].map(b => b.dataset.rlsub);
          return { freeCtrl: !!freeCtrl, rentCtrl: !!rentCtrl, rentRoot: !!rentRoot, hasLanBtn, tabs };
        }""")
        page.screenshot(path=os.path.join(SHOT_DIR, "05-may-that-tong-quan.png"))
        page.click('#rla-subtabs button[data-rlsub="history"]')
        page.wait_for_timeout(500)
        rl_hist_txt = page.locator('#rl-hist-body').text_content() or ""
        page.screenshot(path=os.path.join(SHOT_DIR, "06-may-that-lich-su.png"))
        page.click('#rla-subtabs button[data-rlsub="finance"]')
        page.wait_for_timeout(300)
        rl_elec_net = page.locator('#cbe-real-net').text_content() or ""
        page.screenshot(path=os.path.join(SHOT_DIR, "07-may-that-tien-thu-dien.png"))
        ck("6d. Máy thật có nút ▶ Điều khiển ở cả Kho & Khách, 🔓 Cài Root Magisk trên CẢ máy khách thuê, nút 🌐 Box P30 LAN, 5 tab + Lịch sử + Điện",
           real_check["freeCtrl"] and real_check["rentCtrl"] and real_check["rentRoot"] and real_check["hasLanBtn"]
           and "history" in real_check["tabs"] and "finance" in real_check["tabs"]
           and "42.000" in rl_hist_txt and ("đ" in rl_elec_net), (real_check, rl_hist_txt[:120], rl_elec_net))
        ck("6e. Không có lỗi JS trên toàn bộ trang Admin", len(errs) == 0, errs)
        ctx.close()
        br.close()

total = OK + FAIL
print(f"\nKết quả test_1412n_all: {OK}/{total} đạt ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
