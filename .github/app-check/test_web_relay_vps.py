# -*- coding: utf-8 -*-
"""11/12d — #87 · Admin: quản lý 🛰 VPS trung chuyển (hết hạn · băng thông · lỗi).
   Kiểm tĩnh blueroblox-site/index.html + blueroblox-site/api/vps-expiry-cron.js,
   và trích hàm thuần rvCfg / rvCalc / rvAlerts chạy bằng node qua mọi ca biên.
   Chạy:  python .github/app-check/test_web_relay_vps.py [thư mục gốc repo]"""
import json, os, re, shutil, subprocess, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")
CRON_PATH = os.path.join(ROOT, "blueroblox-site", "api", "vps-expiry-cron.js")
idx = open(IDX_PATH, encoding="utf-8").read().replace("\r\n", "\n")
cron = open(CRON_PATH, encoding="utf-8").read().replace("\r\n", "\n")

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name)
    else: print("  ✗", name, "→", str(extra)[:500])

print("1. web — mục con 🛰 VPS trung chuyển & form cấu hình")
ck("nút tab relay nằm ngay sau nút servers",
   'data-sub="servers" aria-selected="false">🖥️ Máy chủ</button><button type="button" role="tab" data-sub="relay" aria-selected="false">🛰 VPS trung chuyển</button>' in idx)
m_pane = re.search(r'<div class="subpane" data-sub="servers" hidden>.*?</div>\s*<div class="subpane" data-sub="relay" hidden>(.*?)<div class="subpane" data-sub="price" hidden>', idx, re.S)
pane = m_pane.group(1) if m_pane else ""
ck("subpane relay đặt ngay sau subpane servers", bool(pane))

ids = ["rv-box", "rv-chip", "rv-reload", "rv-bw", "rv-exp-st", "rv-nodes", "rv-alerts", "rv-copy",
       "rv-copybox", "rv-copytxt", "rv-guide", "rv-guide-link", "rv-form",
       "rv-exp", "rv-prov", "rv-url", "rv-quota", "rv-bwurl", "rv-save", "rv-smsg"]
miss = [i for i in ids if f'id="{i}"' not in pane]
ck("đủ các id tiền tố rv-* trong khung relay", not miss, miss)
dup = [i for i in ids if idx.count(f'id="{i}"') != 1]
ck("mỗi id rv-* chỉ xuất hiện đúng 1 lần trên toàn trang", not dup, dup)
ck('có SUB_HOOK["cloud:relay"] = () => rvOpen()', 'SUB_HOOK["cloud:relay"] = () => rvOpen();' in idx)

m_form = re.search(r'<div class="f" id="rv-form">(.*?)</div>\s*</div>\s*</div>', pane, re.S)
form_html = m_form.group(1) if m_form else ""
ck("form không có ô ghi chú tự do (không textarea, không ô note)",
   bool(form_html) and "<textarea" not in form_html.lower() and "note" not in form_html.lower(), form_html[:300])
ck("có cảnh báo dưới form không ghi mật khẩu / mã",
   "⚠ Mục này ai cũng đọc được — KHÔNG ghi mật khẩu / mã ở đây." in pane)
ck("lưu cấu hình qua saveSettings({ relay_vps: ... })",
   'saveSettings({ relay_vps: next }, $("rv-save"), "Đã lưu thông tin VPS trung chuyển.")' in idx)
ck("băng thông dùng nRow(..., 95, ..., 80) + chép clipboard + toast kỹ thuật",
   'nRow("Băng thông"' in idx and ", 95, " in idx and ", 80)" in idx
   and "navigator.clipboard" in idx and "Đã chép — dán vào tin nhắn gửi kỹ thuật" in idx)
ck("hướng dẫn ngắn có đủ (a), (b), (c) và link mở tab mới rel=noopener",
   "(a)" in pane and "(b)" in pane and "(c)" in pane and 'target="_blank" rel="noopener"' in idx)
ck("nối rvAlerts() vào renderAlerts() và rvCheck() vào checkNodeAlerts() + setInterval 5 phút + Telegram cooldown 6 giờ",
   "rvAlerts()" in idx[idx.find("function renderAlerts()"):idx.find("function renderAlerts()") + 900]
   and "rvCheck(" in idx[idx.find("async function checkNodeAlerts"):idx.find("async function checkNodeAlerts") + 500]
   and "isAdmin() && !document.hidden" in idx and '"rv_tg_" + key' in idx and "6 * 3600000" in idx)

print("2. web — chạy rvCfg / rvCalc / rvAlerts bằng node")
m_js = re.search(r'const RV_DEF_BW = "https://r1\.cloudblue\.vn/cb-bw\.json";.*?\nfunction rvAlerts\(state\) \{.*?\n\}', idx, re.S)
ck("trích được khối hàm thuần rvCfg / rvCalc / rvAlerts", bool(m_js))
node = shutil.which("node")
if m_js and node:
    test_js = r"""
let SITE = {}, NODES = [];
const esc = s => String(s ?? "").replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const nAge = n => (Date.now() - new Date(n.updated_at).getTime()) / 60000;
""" + m_js.group(0) + r"""
// Mốc thời gian cố định: 2026-12-11 12:35:00 +07:00 = 2026-12-11 05:35:00 UTC
const NOW = Date.UTC(2026, 11, 11, 5, 35, 0);
const T_OK = Math.floor((NOW - 3 * 60000) / 1000);
const T_40 = Math.floor((NOW - 40 * 60000) / 1000);
const T_41 = Math.floor((NOW - 41 * 60000) / 1000);
const UP_OK = new Date(NOW - 30000).toISOString();
const UP_OLD = new Date(NOW - 5 * 60000).toISOString();

const mkNode = (name, st, opts = {}) => ({
  name,
  enabled: opts.enabled !== undefined ? opts.enabled : true,
  updated_at: opts.down ? UP_OLD : UP_OK,
  metrics: st ? { relay: { st, msg: opts.msg || "", parked: opts.parked ? 1 : 0 } } : {}
});
const keysOf = al => al.map(x => x[0] + ":" + x[2]);

const baseCfg = rvCfg({ relay_vps: { exp: "2027-03-29", prov: "TestProv", url: "https://panel.example.com", quota_gb: 0, bw_url: "https://r1.cloudblue.vn/cb-bw.json" } });
const goodNodes = [mkNode("S1", "on"), mkNode("S2", "on"), mkNode("S3", "on")];
const goodJ = { t: T_OK, month: "2026-12", used_gb: 1500, quota_gb: 3500, pct: 42.9 };

const res = {};
// 1. Bình thường → 0 cảnh báo
res.normal = keysOf(rvAlerts({ j: goodJ, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));

// 2. pct 80 (y) / pct 95 (r)
res.pct80 = keysOf(rvAlerts({ j: { t: T_OK, month: "2026-12", used_gb: 2800, quota_gb: 3500 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));
res.pct95 = keysOf(rvAlerts({ j: { t: T_OK, month: "2026-12", used_gb: 3325, quota_gb: 3500 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));

// 3. Còn < 3 ngày (VD ngày 2/12 dùng 600/1000 GB = 60% < 80%, tốc độ ~400 GB/ngày → còn 1 ngày < 3 → y:bw)
const NOW_D2 = Date.UTC(2026, 11, 2, 5, 0, 0); // 1.5 ngày đã qua trong tháng 12
const cDays2 = rvCalc({ t: Math.floor((NOW_D2 - 60000) / 1000), month: "2026-12", used_gb: 600, quota_gb: 1000 }, baseCfg, NOW_D2);
res.days2_val = cDays2 && cDays2.days;
res.days2_pct = cDays2 && cDays2.pct;
res.days2_al = keysOf(rvAlerts({ j: { t: Math.floor((NOW_D2 - 60000) / 1000), month: "2026-12", used_gb: 600, quota_gb: 1000 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW_D2 }));

// 4. Số đo cũ 40 phút (ổn) vs 41 phút (r:stale)
res.age40 = keysOf(rvAlerts({ j: { t: T_40, month: "2026-12", used_gb: 1000, quota_gb: 3500 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));
res.age41 = keysOf(rvAlerts({ j: { t: T_41, month: "2026-12", used_gb: 1000, quota_gb: 3500 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));

// 5. Lỗi đọc / JSON sai (r:down)
res.err_fetch = keysOf(rvAlerts({ j: null, err: "HTTP 502", cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));
res.err_json = keysOf(rvAlerts({ j: { bad: 1 }, err: null, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));

// 6. Hạn còn 8 / 7 / 3 / 0 / -1 ngày + chưa nhập
const expCase = dStr => keysOf(rvAlerts({ j: goodJ, cfg: { ...baseCfg, exp: dStr }, nodes: goodNodes, nowMs: NOW }));
res.exp8 = expCase("2026-12-19");
res.exp7 = expCase("2026-12-18");
res.exp3 = expCase("2026-12-14");
res.exp0 = expCase("2026-12-11");
res.expM1 = expCase("2026-12-10");
res.expEmpty = expCase("");

// 7. Ghi đè quota_gb (tự tính lại pct, không lấy j.pct) + thiếu quota (pct = 0)
const ovCfg = rvCfg({ relay_vps: { exp: "2027-03-29", quota_gb: 5000 } });
const cOv = rvCalc({ t: T_OK, month: "2026-12", used_gb: 2500, quota_gb: 3500, pct: 71.4 }, ovCfg, NOW);
res.ov_quota = cOv && cOv.quota;
res.ov_pct = cOv && cOv.pct;
res.ov_left = cOv && cOv.left;
const cNoQ = rvCalc({ t: T_OK, month: "2026-12", used_gb: 2500, quota_gb: 0, pct: 99 }, baseCfg, NOW);
res.noq_pct = cNoQ && cNoQ.pct;
res.noq_al = keysOf(rvAlerts({ j: { t: T_OK, month: "2026-12", used_gb: 2500, quota_gb: 0, pct: 99 }, cfg: baseCfg, nodes: goodNodes, nowMs: NOW }));

// 8. Máy chủ: 1 err / 3 (y), 2 err / 3 (r), 2 err / 4 (r), 2 err / 5 (y), máy off không tính, máy tắt / mất kết nối không tính
const ndCase = ns => keysOf(rvAlerts({ j: goodJ, cfg: baseCfg, nodes: ns, nowMs: NOW }));
res.n_1of3 = ndCase([mkNode("S1", "on"), mkNode("S2", "on"), mkNode("S3", "err")]);
res.n_2of3 = ndCase([mkNode("S1", "on"), mkNode("S2", "err"), mkNode("S3", "err")]);
res.n_2of4 = ndCase([mkNode("S1", "on"), mkNode("S2", "on"), mkNode("S3", "err"), mkNode("S4", "err")]);
res.n_2of5 = ndCase([mkNode("S1", "on"), mkNode("S2", "on"), mkNode("S3", "on"), mkNode("S4", "err"), mkNode("S5", "err")]);
res.n_off_only = ndCase([mkNode("S1", "off"), mkNode("S2", "off")]);
res.n_off_ignored = ndCase([mkNode("S1", "on"), mkNode("S2", "err"), mkNode("S3", "err"), mkNode("S4", "off"), mkNode("S5", "off"), mkNode("S6", "off")]);
res.n_dis_down = ndCase([mkNode("S1", "on"), mkNode("S2", "err", { enabled: false }), mkNode("S3", "err", { down: true })]);

// 9. rvCfg kiểm tra hợp lệ https:// (chặn http:// và javascript:)
res.cfg_bad = rvCfg({ relay_vps: { url: "http://evil.example", bw_url: "javascript:alert(1)", prov: "A".repeat(60), quota_gb: -5, exp: "2026-02-31" } });

console.log(JSON.stringify(res));
"""
    d = tempfile.mkdtemp()
    fp = os.path.join(d, "t_rv.js")
    open(fp, "w", encoding="utf-8", newline="\n").write(test_js)
    r = subprocess.run([node, fp], capture_output=True, text=True, encoding="utf-8")
    shutil.rmtree(d, ignore_errors=True)
    res = json.loads(r.stdout) if r.returncode == 0 and r.stdout else r.stderr
    ck("ca bình thường → 0 cảnh báo", isinstance(res, dict) and res.get("normal") == [], res)
    ck("băng thông pct 80 → y:bw · pct 95 → r:bw",
       isinstance(res, dict) and res.get("pct80") == ["y:bw"] and res.get("pct95") == ["r:bw"], res)
    ck("còn < 3 ngày (dù pct < 80%) → y:bw",
       isinstance(res, dict) and res.get("days2_pct") == 60 and res.get("days2_val") is not None and res["days2_val"] < 3 and res.get("days2_al") == ["y:bw"], res)
    ck("số đo cũ 40 phút (ổn) · 41 phút → r:stale",
       isinstance(res, dict) and res.get("age40") == [] and res.get("age41") == ["r:stale"], res)
    ck("lỗi đọc bộ đếm / JSON sai → r:down",
       isinstance(res, dict) and res.get("err_fetch") == ["r:down"] and res.get("err_json") == ["r:down"], res)
    ck("hạn còn 8 (ổn) · 7 (y:exp) · 3 / 0 / -1 (r:exp) · trống (ổn)",
       isinstance(res, dict) and res.get("exp8") == [] and res.get("exp7") == ["y:exp"]
       and res.get("exp3") == ["r:exp"] and res.get("exp0") == ["r:exp"] and res.get("expM1") == ["r:exp"] and res.get("expEmpty") == [], res)
    ck("quota_gb ghi đè tính lại pct (bỏ qua j.pct) · thiếu quota → pct = 0",
       isinstance(res, dict) and res.get("ov_quota") == 5000 and res.get("ov_pct") == 50 and res.get("ov_left") == 2500
       and res.get("noq_pct") == 0 and res.get("noq_al") == [], res)
    ck("máy chủ: 1/3 err (y) · 2/3 err (r) · 2/4 err (r) · 2/5 err (y)",
       isinstance(res, dict) and res.get("n_1of3") == ["y:nodes"] and res.get("n_2of3") == ["r:nodes"]
       and res.get("n_2of4") == ["r:nodes"] and res.get("n_2of5") == ["y:nodes"], res)
    ck("máy st 'off' / tắt enabled / mất kết nối (> 3p) không tính vào lỗi relay",
       isinstance(res, dict) and res.get("n_off_only") == [] and res.get("n_off_ignored") == ["r:nodes"] and res.get("n_dis_down") == [], res)
    ck("rvCfg chặn http:// & javascript:, cắt prov ≤ 40, bỏ ngày sai",
       isinstance(res, dict) and isinstance(res.get("cfg_bad"), dict)
       and res["cfg_bad"]["url"] == "" and res["cfg_bad"]["bw_url"] == "https://r1.cloudblue.vn/cb-bw.json"
       and len(res["cfg_bad"]["prov"]) == 40 and res["cfg_bad"]["quota_gb"] == 0 and res["cfg_bad"]["exp"] == "", res)
else:
    ck("chạy node kiểm rvCalc / rvAlerts", False, "thiếu node hoặc không trích được hàm")

print("3. cron — blueroblox-site/api/vps-expiry-cron.js")
ck("cron giữ nguyên phần báo VPS khách (notified_warn & notified_exp)",
   "notified_warn" in cron and "notified_exp" in cron and "/rest/v1/vps_machines" in cron)
ck("cron có hàm relayCheck() chạy trong try/catch riêng và trả khoá relay",
   "async function relayCheck()" in cron
   and re.search(r"try\s*\{\s*relay\s*=\s*await\s+relayCheck\(\)", cron) is not None
   and re.search(r"json\(\{[^}]*\brelay\b", cron) is not None)
ck("cron đọc settings + cloud_nodes đúng truy vấn + AbortController 6s / tổng 8s + esc()",
   "/rest/v1/settings?id=eq.1&select=data" in cron
   and "/rest/v1/cloud_nodes?select=name,enabled,updated_at,relay:metrics->relay" in cron
   and "new AbortController()" in cron and "6000" in cron and "8000" in cron
   and "esc(" in cron and "VPS TRUNG CHUYỂN cần chú ý" in cron)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
