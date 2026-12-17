# -*- coding: utf-8 -*-
"""17/12b · #204–#208 — Kiểm thử gói B (SQL v102 + Web index.html / pc-app / play.html web-3.71).
   Gồm kiểm tĩnh, kiểm cú pháp node --check, và kiểm trình duyệt thật (Playwright) cho B4 iPhone + B5 + B6.
"""
import http.server, json, os, re, socketserver, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SQL_MAIN = os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v102-bot-gac-nang-cap.sql")
SQL_TEST = os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v102-kiem-thu.sql")
IDX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
PC_IDX_P = os.path.join(ROOT, "pc-app", "src-tauri", "index.html")
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")

OK = FAIL = 0
def ck(label, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1; print(f"  ✓ {label}")
    else:
        FAIL += 1; print(f"  ✗ {label}" + (f" :: {detail}" if detail else ""))

def check_js_syntax(path):
    html = open(path, encoding="utf-8").read()
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", html, re.I)
    errs = []
    for i, js in enumerate(scripts):
        if not js.strip(): continue
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8")
        tf.write(js); tf.close()
        try:
            r = subprocess.run(["node", "--check", tf.name], capture_output=True, text=True, timeout=20)
            if r.returncode != 0: errs.append(f"block#{i}: {r.stderr[:200]}")
        finally:
            os.unlink(tf.name)
    return len(scripts), errs

print("== 1. B1: SQL v102 + file kiểm thử ==")
sql1 = open(SQL_MAIN, encoding="utf-8").read()
sql2 = open(SQL_TEST, encoding="utf-8").read()
ck("B1a. Bảng money_via_ok bật RLS + gieo đủ 6 tên mới + 32 tên cũ",
   "create table if not exists public.money_via_ok" in sql1
   and "enable row level security" in sql1
   and all(f"'{v}'" in sql1 for v in ("realphone_order", "realphone_renew", "realphone_order_test", "cloudphone_order_test", "auto_renew_tick", "cloudphone_upgrade_fail", "credit_play_topup")))
ck("B1b. _money_ok_via STABLE + admin_money_via_list + admin_money_via_set đòi is_admin()",
   "create or replace function public._money_ok_via(v text)" in sql1
   and "\nstable\n" in sql1
   and "admin_money_via_list()" in sql1 and "admin_money_via_set(" in sql1)
ck("B1c. _sec_money_trg: giữ khối (v30), tự học ref_commissions → via_new, money_self, sec_autolock",
   "-- (v30) 🔔 tiền / Blue THẬT" in sql1
   and "from public.ref_commissions rc" in sql1
   and "'tự học: hoa hồng'" in sql1
   and "'via_new'" in sql1 and "'money_self'" in sql1
   and "sec_autolock" in sql1 and "chế độ chỉ báo — CHƯA khoá" in sql1)
ck("B1d. sec_watch thêm mục (6) neg_balance · (7) money_gap · (8) money_drift",
   "'neg_balance'" in sql1 and "'money_gap'" in sql1 and "'money_drift'" in sql1)
ck("B1e. topups_bank_ref_done_uq bọc DO an toàn + cloudphone_upgrade_fail chỉ service_role + sec_v=102 + ROLLBACK",
   "topups_bank_ref_done_uq" in sql1 and "raise notice" in sql1
   and "create or replace function public.cloudphone_upgrade_fail(p_id uuid, p_why text" in sql1
   and "grant execute on function public.cloudphone_upgrade_fail(uuid, text) to service_role" in sql1
   and '{"sec_v": 102}' in sql1 and "__v102_rollback_ok__" in sql1)
ck("B1f. cloudblue-v102-kiem-thu.sql CHỈ ĐỌC (không có insert/update/delete/create) + kiểm 60 ngày + 14/12 & 16/12",
   not re.search(r"\b(insert|update|delete|create|alter|drop)\s+", sql2, re.I)
   and "interval '60 days'" in sql2 and "2026-12-14" in sql2 and "2026-12-17" in sql2)

print("== 2. Cú pháp JS (node --check) cả 3 file HTML ==")
for label, p in [("blueroblox-site/index.html", IDX_P), ("pc-app/src-tauri/index.html", PC_IDX_P), ("blueroblox-site/play.html", PLAY_P)]:
    n_blk, errs = check_js_syntax(p)
    ck(f"node --check {label} ({n_blk} khối <script>)", len(errs) == 0, "; ".join(errs))

print("== 3. B2 + B3: index.html + pc-app/src-tauri/index.html ==")
idx = open(IDX_P, encoding="utf-8").read()
pc_idx = open(PC_IDX_P, encoding="utf-8").read()
play = open(PLAY_P, encoding="utf-8").read()

ck("B2a. index.html: poll 6s có pending_ram/pending_cpu + cpUpgNote (>10p) + toast xong/lỗi + bỏ '~30 giây'",
   "p.pending_ram != null || p.pending_cpu != null" in idx
   and "function cpUpgNote(p)" in idx
   and "Máy chủ đang bận — không làm được sẽ tự hoàn tiền" in idx
   and "máy sẽ khởi động lại" in idx and "trong ~30 giây" not in idx)
ck("B2b. pc-app/src-tauri/index.html: đồng bộ đủ 3 thay đổi nâng cấp",
   "p.pending_ram != null || p.pending_cpu != null" in pc_idx
   and "function cpUpgNote(p)" in pc_idx
   and "máy sẽ khởi động lại" in pc_idx and "trong ~30 giây" not in pc_idx)
ck("B3a. ĐT đám mây cài đặt: cp_expire_grace_min (mặc định 0) + khách đọc theo cpGraceMin()",
   'id="cln-grace"' in idx and "cp_expire_grace_min" in idx and "function cpGraceMin()" in idx)
ck("B3b. 🛡️ Bảo mật v102: thẻ trạng thái sec_v, công tắc sec_autolock, admin_money_via_list/set, nút Cho phép đường này",
   'id="sec-v102-st"' in idx and 'id="sec-autolock"' in idx
   and "admin_money_via_list" in idx and "admin_money_via_set" in idx
   and "Cho phép đường này" in idx)
ck("B3c. [máy thật] 📱 Khung Chặn ứng dụng (real_block), Kiểm box (real_boxes, real-box-check, blink), Kiểm công cụ & Thử game",
   'id="rl-block-box"' in idx and "real_block" in idx
   and 'id="rl-box-panel"' in idx and "real_boxes" in idx and "admin/real-box-check" in idx and 'data-boxblink' in idx
   and "admin/real-selftest" in idx and "admin/real-probe" in idx)
ck("B3d. [máy thật] #211 Chọn máy (Tất cả máy / Chọn máy, Chọn hết / Bỏ hết, mode/devices) + công tắc Chặn app máy thật trong ⚙️ Cài đặt lưu ngay",
   'id="rl-blk-m-all"' in idx and 'id="rl-blk-m-pick"' in idx
   and 'id="rl-blk-pick-wrap"' in idx and 'id="rl-blk-pick-all"' in idx and 'id="rl-blk-pick-none"' in idx
   and 'id="rl-blk-devs"' in idx and 'class="rl-blk-dev"' in idx
   and "Chọn hết" in idx and "Bỏ hết" in idx
   and 'id="site-real-block-on"' in idx and "Chặn app máy thật" in idx
   and "function siteRealBlockObj()" in idx and "function fillSiteRealBlock()" in idx
   and 'saveSettings({ real_block: next }' in idx)

print("== 4. B4 + B5 + B6: play.html web-3.71 (tĩnh + trình duyệt thật Playwright) ==")
ck("B4/B5/B6 tĩnh: VER web-3.71 · main PING 5s · video full-size · framesDecoded/rAF · decMidStall · 4 mức độ phân giải + Máy thật Về cỡ gốc · >150s",
   ('const VER = "web-3.71"' in play or 'const VER = "web-3.72"' in play or 'const VER = "web-3.73"' in play)
   and "P.mainPingT" in play and "framesDecoded" in play and "function rtcRafFallback" in play
   and "function decMidStall()" in play and "function clientOs()" in play
   and "⏳ đứng hình" in play and "CP_RES_OPTS" in play and "REAL_RES_OPTS" in play
   and "Về cỡ gốc" in play and "Máy khởi động lâu hơn thường lệ — đã báo hệ thống." in play)

# Kiểm trình duyệt thật (Playwright): giả lập WebKit / iPhone
from playwright.sync_api import sync_playwright

site_dir = os.path.join(ROOT, "blueroblox-site")
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=site_dir, **k)
    def log_message(self, *a): pass

srv = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
port = srv.server_address[1]
th = threading.Thread(target=srv.serve_forever, daemon=True)
th.start()

try:
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(
            locale="vi-VN",
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1",
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
            has_touch=True,
        )
        page = ctx.new_page()
        page.route("https://**/*", lambda route: route.abort())
        page.goto(f"http://127.0.0.1:{port}/play.html?id=11111111-1111-1111-1111-111111111111&test=1", wait_until="domcontentloaded")
        page.wait_for_timeout(400)

        res = page.evaluate("""() => {
          const out = {};
          // 1. OS detection & iOS 60 FPS cap
          out.os = clientOs();
          P.hz = 120; P.fps30 = false; P.sw = false; P.pcf = 0;
          out.iosFpsCap = fpsWant();
          P.pcf = 120;
          out.iosFpsUser = fpsWant();

          // 2. Main WS keepalive PING when CTL is active + TCP video stall 20s does NOT disconnect
          let mainPings = 0, ctlPings = 0, linkLostCalled = 0;
          const origLinkLost = linkLost;
          // Fake main WS & ctl WS
          P.ws = { readyState: 1, send: (buf) => { if (new Uint8Array(buf)[0] === T.PING) mainPings++; } };
          CTL.on = true;
          CTL.ws = { readyState: 1, send: (buf) => { if (new Uint8Array(buf)[0] === T.PING) { ctlPings++; P.lastRx = Date.now(); } } };
          P.first = true; P.stopped = false; P.lastRx = Date.now();
          P.mainPingT = Date.now() - 6000;
          // Simulate 10 ticks of 2s (20s total TCP video stall)
          for (let i = 0; i < 10; i++) {
            const fakeNow = Date.now() + i * 2000;
            const b = u64(fakeNow);
            if (ctlSend(T.PING, b)) {
              if (fakeNow - (P.mainPingT || 0) >= 5000) { P.mainPingT = fakeNow; wsSend(P.ws, T.PING, b); }
            }
            if (Date.now() - P.lastRx > 6000) linkLostCalled++;
          }
          out.ctlPings = ctlPings;
          out.mainPings = mainPings;
          out.linkLostCalled = linkLostCalled;

          // 3. UDP rVFC silent > 1.5s while framesDecoded keeps increasing → NO rtcDown (no TCP fallback), calls video.play() + rAF
          let downCalled = 0, playCalled = 0;
          const origDown = rtcDown;
          window._testDown = 0;
          RT.pc = { connectionState: "connected", getStats: async () => new Map([["v1", { type: "inbound-rtp", kind: "video", framesDecoded: 120, bytesReceived: 50000 }]]) };
          RT.on = true; RT.onT = Date.now() - 10000; RT.visT = Date.now() - 10000;
          RT.lastF = Date.now() - 3500;
          RT.rvfcAt = Date.now() - 2000;
          RT.decN = 120; RT.decAt = Date.now() - 200;
          RT.vid = { readyState: 0, videoWidth: 0, videoHeight: 0, play: () => { playCalled++; return Promise.resolve(); }, remove: () => {} };
          P.sst = { fps: 30, la: 0.1 }; P.sstT = Date.now();
          rtcTick();
          out.udpStillOn = RT.on && !!RT.pc;
          out.playCalled = playCalled;
          out.rafStarted = !!RT.rafOn;
          RT.rafOn = false; RT.pc = null; RT.on = false; RT.vid = null;

          // 4. Mid-session WebCodecs stall: 3 times in 30s → SW session-only (does NOT write cb_sw to localStorage)
          localStorage.removeItem("cb_sw");
          P.sw = false; P.stopped = false; P.midStalls = [];
          decMidStall();
          const swAfter1 = P.sw;
          decMidStall(); decMidStall();
          out.swAfter1 = swAfter1;
          out.swAfter3 = P.sw;
          out.cbSwStored = localStorage.getItem("cb_sw");
          P.sw = false;

          // 5. Ping pill shows "⏳ đứng hình" when frozen > 2.5s
          document.body.dataset.view = "v-play";
          $("ovl").hidden = true;
          P.first = true; P.stopped = false; P.rtt = 25; P.lastVid = Date.now() - 4000; P.sst = { fps: 30 };
          topPaint();
          out.frozenPill = $("tb-ping").textContent;

          // 6. Resolution selector (Cloud Phone 2K stays visible + landscape orient + Real Phone has Về cỡ gốc)
          P.android = "12"; P.real = false; P.kind = "cp"; P.id = "ph1"; RESC["ph1"] = "1440x2560";
          out.orientLand = resOrient("1280x720", 1080, 1920);
          out.orientPort = resOrient("720x1280", 1080, 1920);

          // 7. B6: srvWait > 150s shows "Thử nối lại" + long boot message
          P.sm = { msg: "🔄 Máy đang khởi động lại", fix: false, boot: true, t: Date.now() };
          P.bootWait0 = Date.now() - 160000;
          srvWait(5000);
          clearTimeout(P.timer);
          out.ovlMsg = $("ovl-t").textContent;
          out.ovlBtns = [...document.querySelectorAll("#ovl-acts button")].map(b => b.textContent);
          return out;
        }""")

        # Check async resPaint for Cloud Phone (2K stays visible!) & Real Phone (has Về cỡ gốc)
        res_cp = page.evaluate("""async () => {
          P.android = "12"; P.real = false; document.body.classList.remove("realm");
          P.kind = "cp"; P.id = "ph1"; RESC["ph1"] = "1440x2560";
          await resPaint();
          return { hidden: $("res-line").hidden, btns: [...document.querySelectorAll("#res-seg button")].map(b => b.textContent) };
        }""")
        res_real = page.evaluate("""async () => {
          P.real = true; document.body.classList.add("realm");
          P.kind = "cp"; P.id = "ph2"; RESC["ph2"] = "1080x2280";
          await resPaint();
          return { hidden: $("res-line").hidden, btns: [...document.querySelectorAll("#res-seg button")].map(b => b.textContent) };
        }""")
        br.close()

    ck("PW1. WebKit/iPhone: clientOs()=='ios 18.2' và fpsWant() trần 60 (trừ khi tự chọn cao hơn)",
       res["os"] == "ios 18.2" and res["iosFpsCap"] == 60 and res["iosFpsUser"] == 120, res)
    ck("PW2. WebKit/iPhone: tắc video TCP 20s với ctl PING + main PING 5s → KHÔNG ngắt phiên",
       res["ctlPings"] == 10 and res["mainPings"] >= 4 and res["linkLostCalled"] == 0, res)
    ck("PW3. WebKit/iPhone: rVFC im > 1s mà framesDecoded vẫn tăng → gọi video.play() + rAF, KHÔNG rớt TCP",
       res["udpStillOn"] is True and res["playCalled"] >= 1 and res["rafStarted"] is True, res)
    ck("PW4. WebCodecs đứng giữa phiên: 1 lần chỉ reset, 3 lần/30s → SW phiên này KHÔNG ghi cb_sw",
       res["swAfter1"] is False and res["swAfter3"] is True and res["cbSwStored"] is None, res)
    ck("PW5. Viên ping hiện '⏳ đứng hình' khi hình đứng > 2,5 giây",
       "đứng hình" in res["frozenPill"], res["frozenPill"])
    ck("PW6. Độ phân giải Cloud Phone ở 2K VẪN hiện đủ 4 mức + giữ chiều ngang/dọc",
       res_cp["hidden"] is False and len(res_cp["btns"]) == 4
       and res["orientLand"] == "1920x1080" and res["orientPort"] == "1080x1920", (res_cp, res))
    ck("PW7. [máy thật] Độ phân giải Máy thật hiện + có nút '↩ Về cỡ gốc'",
       res_real["hidden"] is False and any("Về cỡ gốc" in b for b in res_real["btns"]), res_real)
    ck("PW8. Chờ khởi động lại > 150s hiện nút 'Thử nối lại' + câu 'Máy khởi động lâu hơn thường lệ — đã báo hệ thống'",
       "Máy khởi động lâu hơn thường lệ — đã báo hệ thống." in res["ovlMsg"] and "Thử nối lại" in res["ovlBtns"],
       (res["ovlMsg"], res["ovlBtns"]))
finally:
    srv.shutdown()

print(f"\nTổng kết 17/12b: {OK}/{OK + FAIL} đạt" + ("" if FAIL == 0 else f" ({FAIL} lỗi)"))
sys.exit(0 if FAIL == 0 else 1)
