# -*- coding: utf-8 -*-
"""Kiểm thẻ « Tài khoản mới » trong trang quản trị (blueroblox-site/index.html › 🛡️ Bảo mật › 🤖 Bot gác).
Chạy:  python .github/app-check/test_web_admin_dangky.py [thư mục gốc repo]
Đặt CHUP=1 để chụp 2 ảnh vào E:/tmp/cb169/anh/admin-dangky-1.png và -2.png."""
import json, os, re, subprocess, sys, tempfile
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")
HTML = open(IDX_PATH, encoding="utf-8").read()

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:400], flush=True)


def extract_sec_su_html(doc):
    m = re.search(
        r'(<div class="gpubox" id="sec-su-box"[^>]*>.*?</div>)\s*<div class="gpubox" id="sec-v102-box"',
        doc,
        re.S,
    )
    return m.group(1) if m else ""


def extract_sec_su_js(doc):
    m = re.search(
        r"(let SEC_SU = null;.*?)(?=\nasync function secViaLoad\()",
        doc,
        re.S,
    )
    return m.group(1) if m else ""


def check_static():
    # 1. Placement in #pane-sec .subpane[data-sub="alerts"] right before #sec-v102-box
    alerts_m = re.search(
        r'<div class="subpane" data-sub="alerts">(.*?)<div class="subpane" data-sub="scan"',
        HTML,
        re.S,
    )
    alerts_html = alerts_m.group(1) if alerts_m else ""
    box_html = extract_sec_su_html(alerts_html)
    ck("khối #sec-su-box nằm trong #pane-sec .subpane[data-sub=\"alerts\"] ngay trước #sec-v102-box", bool(box_html))

    # 2. secAlertsLoad calls secSuLoad
    fn_m = re.search(r"\nasync function secAlertsLoad\(\) \{.*?\n\}", HTML, re.S)
    fn_body = fn_m.group(0) if fn_m else ""
    ck("secAlertsLoad() gọi secSuLoad()", "secSuLoad();" in fn_body, fn_body)

    # 3. Code placed right after secV102Refresh
    v102_m = re.search(r"async function secV102Refresh\(\).*?\n\}\n(let SEC_SU = null;)", HTML, re.S)
    ck("mã secSu* đặt ngay sau secV102Refresh()", bool(v102_m))

    # 4. Every inline <script> in index.html passes node --check
    scripts = []
    for m in re.finditer(r"<script([^>]*)>(.*?)</script>", HTML, re.S | re.I):
        attrs, body = m.group(1), m.group(2)
        if re.search(r"\bsrc\s*=", attrs, re.I) or not body.strip():
            continue
        scripts.append(body)
    bad_scripts = []
    with tempfile.TemporaryDirectory() as td:
        for i, body in enumerate(scripts):
            p = os.path.join(td, f"s{i}.js")
            open(p, "w", encoding="utf-8", newline="\n").write(body)
            r = subprocess.run(["node", "--check", p], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                bad_scripts.append((i, (r.stderr or r.stdout).strip()[:300]))
    ck(f"mọi thẻ <script> nội tuyến ({len(scripts)} thẻ) qua node --check", not bad_scripts, bad_scripts)

    js_snip = extract_sec_su_js(HTML)
    ck("trích được đoạn JS secSu*", bool(js_snip) and "function secSuLoad" in js_snip)
    return box_html, js_snip


def build_harness_html(box_html, js_snip):
    styles = "\n".join(re.findall(r"<style[^>]*>.*?</style>", HTML, re.S | re.I))
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Test Admin Signup Watch</title>
{styles}
<style>
body {{ margin: 0; padding: 12px; background: var(--bg, #0d1322); color: var(--ink, #eef4ff); }}
#wrap {{ max-width: 920px; margin: 0 auto; }}
</style>
</head>
<body>
<div id="wrap">
{box_html}
</div>
<div id="toast" class="toast" hidden></div>
<script>
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }}[c]));
const nf = n => (+n || 0).toLocaleString("vi-VN");
const errMsg = e => String((e && (e.message || e.error_description)) || e || "Lỗi");
window.__ADMIN = true;
const isAdmin = () => !!window.__ADMIN;
window.__TOASTS = [];
function toast(t, err) {{
  window.__TOASTS.push({{ text: String(t), err: !!err }});
  const e = $("toast");
  if (e) {{ e.textContent = t; e.className = "toast" + (err ? " err" : ""); e.hidden = false; }}
}}
async function busy(btn, fn) {{
  if (btn) btn.disabled = true;
  try {{ return await fn(); }}
  finally {{ if (btn) btn.disabled = false; }}
}}
window.__CONFIRMS = [];
window.__CONFIRM_RES = true;
window.confirm = msg => {{
  window.__CONFIRMS.push(String(msg));
  return !!window.__CONFIRM_RES;
}};
window.__RPCS = [];
window.__RPC_MOCK = async (fn, params) => ({{ data: null, error: null }});
const sb = {{
  rpc: async (fn, params) => {{
    window.__RPCS.push({{ fn, params: params === undefined ? null : JSON.parse(JSON.stringify(params)) }});
    return await window.__RPC_MOCK(fn, params);
  }}
}};
{js_snip}
</script>
</body>
</html>
"""


def run_browser_tests(box_html, js_snip):
    harness = build_harness_html(box_html, js_snip)
    chup = os.environ.get("CHUP") == "1"
    shot_dir = "E:/tmp/cb169/anh"
    if chup:
        os.makedirs(shot_dir, exist_ok=True)

    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(viewport={"width": 960, "height": 640}, locale="vi-VN")
        page = ctx.new_page()
        page_errors = []
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.set_content(harness, wait_until="load")

        # --- Case 1: Normal data with stats and reasons ---
        sample = {
            "cfg": {"bat": True, "tam_dung": False},
            "ngay": {
                "gg:ok": 13,
                "mk:ok": 10,
                "mk:QUA_NHIEU": 2,
                "gg:TEN_CAM": 3,
                "mk:TEN_CAM": 1,
                "mk:MAIL_RAC": 1,
                "mk:MAIL_SAI": 1,
            },
            "gio": 3,
            "google": 11,
            "mail_rac": 12730,
        }
        page.evaluate(
            """(d) => {
              window.__STATE = JSON.parse(JSON.stringify(d));
              window.__RPCS = [];
              window.__TOASTS = [];
              window.__CONFIRMS = [];
              window.__RPC_MOCK = async (fn, params) => {
                if (fn === "admin_signup_watch") return { data: JSON.parse(JSON.stringify(window.__STATE)), error: null };
                if (fn === "admin_signup_guard_set") {
                  const p = (params && params.p) || {};
                  if (typeof p.tam_dung === "boolean") window.__STATE.cfg.tam_dung = p.tam_dung;
                  if (typeof p.bat === "boolean") window.__STATE.cfg.bat = p.bat;
                  return { data: JSON.parse(JSON.stringify(window.__STATE)), error: null };
                }
                return { data: null, error: { message: "unknown rpc " + fn } };
              };
              return secSuLoad();
            }""",
            sample,
        )

        st_txt = page.locator("#sec-su-st").inner_text().strip()
        st_ok = page.locator("#sec-su-st .pill.ok").count() == 1
        so_txt = page.locator("#sec-su-so").inner_text().strip()
        ly_txt = page.locator("#sec-su-ly").inner_text().strip()
        ly_vis = page.locator("#sec-su-ly").is_visible()
        tog_txt = page.locator("#sec-su-tog").inner_text().strip()
        tog_cls = page.locator("#sec-su-tog").get_attribute("class") or ""
        off_vis = page.locator("#sec-su-off").is_visible()

        ck("trạng thái bình thường: pill ok « Đang nhận »", st_ok and st_txt == "Đang nhận", (st_ok, st_txt))
        ck("nút chính khi đang nhận: « Tạm dừng nhận tài khoản mới » (btn ghost sm)",
           tog_txt == "Tạm dừng nhận tài khoản mới" and "ghost" in tog_cls and "sm" in tog_cls, (tog_txt, tog_cls))
        ck("dòng số liệu đúng: « 23 tài khoản · Google 13 · mật khẩu 10 · chặn 8 »",
           so_txt == "23 tài khoản · Google 13 · mật khẩu 10 · chặn 8", so_txt)
        ck("dòng lý do chặn đúng chữ và gộp gg+mk",
           ly_vis
           and ly_txt.startswith("Lý do chặn:")
           and "quá nhiều lần từ 1 mạng 2" in ly_txt
           and "tên giống shop 4" in ly_txt
           and "mail dùng một lần 1" in ly_txt
           and "gõ sai mail 1" in ly_txt,
           ly_txt)
        ck("cfg.bat=true → ẩn cảnh báo tắt", not off_vis)

        if chup:
            page.locator("#sec-su-box").screenshot(path=os.path.join(shot_dir, "admin-dangky-1.png"))

        # --- Case 2: Cancel confirm on pause → does NOT call guard_set ---
        page.evaluate("() => { window.__RPCS = []; window.__CONFIRMS = []; window.__CONFIRM_RES = false; }")
        page.locator("#sec-su-tog").click()
        rpcs_cancel = page.evaluate("() => window.__RPCS")
        confirms_cancel = page.evaluate("() => window.__CONFIRMS")
        ck("bấm Huỷ ở confirm → không gọi admin_signup_guard_set",
           len(confirms_cancel) == 1 and "Tạm dừng nhận tài khoản mới?" in confirms_cancel[0] and len(rpcs_cancel) == 0,
           (confirms_cancel, rpcs_cancel))

        # --- Case 3: Accept confirm on pause → calls guard_set {tam_dung:true}, UI & toast update ---
        page.evaluate("() => { window.__RPCS = []; window.__CONFIRMS = []; window.__TOASTS = []; window.__CONFIRM_RES = true; }")
        page.locator("#sec-su-tog").click()
        page.wait_for_function("() => document.querySelector('#sec-su-tog').textContent.trim() === 'Mở lại'")
        rpcs_pause = page.evaluate("() => window.__RPCS")
        toasts_pause = page.evaluate("() => window.__TOASTS")
        st_bad = page.locator("#sec-su-st .pill.bad").count() == 1
        st_txt2 = page.locator("#sec-su-st").inner_text().strip()
        tog_cls2 = page.locator("#sec-su-tog").get_attribute("class") or ""
        ck("bấm Tạm dừng + OK → gọi guard_set {p:{tam_dung:true}}, đổi pill bad « Đang tạm dừng » + nút « Mở lại » (btn sm) + toast",
           len(rpcs_pause) == 1
           and rpcs_pause[0]["fn"] == "admin_signup_guard_set"
           and rpcs_pause[0]["params"] == {"p": {"tam_dung": True}}
           and st_bad
           and st_txt2 == "Đang tạm dừng"
           and "btn" in tog_cls2 and "sm" in tog_cls2 and "ghost" not in tog_cls2
           and any(t["text"] == "Đã tạm dừng nhận tài khoản mới." and not t["err"] for t in toasts_pause),
           (rpcs_pause, st_txt2, tog_cls2, toasts_pause))

        if chup:
            page.locator("#sec-su-box").screenshot(path=os.path.join(shot_dir, "admin-dangky-2.png"))

        # --- Case 4: Click Mở lại → no confirm, calls guard_set {tam_dung:false}, UI & toast update ---
        page.evaluate("() => { window.__RPCS = []; window.__CONFIRMS = []; window.__TOASTS = []; }")
        page.locator("#sec-su-tog").click()
        page.wait_for_function("() => document.querySelector('#sec-su-tog').textContent.trim() === 'Tạm dừng nhận tài khoản mới'")
        rpcs_open = page.evaluate("() => window.__RPCS")
        confirms_open = page.evaluate("() => window.__CONFIRMS")
        toasts_open = page.evaluate("() => window.__TOASTS")
        ck("bấm Mở lại → không hỏi confirm, gọi guard_set {p:{tam_dung:false}}, đổi về Đang nhận + toast « Đã mở lại. »",
           len(confirms_open) == 0
           and len(rpcs_open) == 1
           and rpcs_open[0]["fn"] == "admin_signup_guard_set"
           and rpcs_open[0]["params"] == {"p": {"tam_dung": False}}
           and page.locator("#sec-su-st .pill.ok").count() == 1
           and any(t["text"] == "Đã mở lại." and not t["err"] for t in toasts_open),
           (confirms_open, rpcs_open, toasts_open))

        # --- Case 5: Remaining reason codes + unknown XSS code escaped ---
        xss_data = {
            "cfg": {"bat": True, "tam_dung": False},
            "ngay": {
                "gg:ok": 1,
                "mk:MAIL_TRUNG": 2,
                "mk:DANG_CHAN": 3,
                "gg:TAM_DUNG": 4,
                "mk:<img src=x onerror=1>": 5,
            },
        }
        page.evaluate(
            """(d) => {
              window.__XSS = false;
              secSuRender(d);
            }""",
            xss_data,
        )
        ly_xss_txt = page.locator("#sec-su-ly").inner_text().strip()
        ly_img_cnt = page.locator("#sec-su-ly img").count()
        ck("đủ bảng chữ MAIL_TRUNG / DANG_CHAN / TAM_DUNG và esc mã lạ « <img src=x onerror=1> »",
           ly_img_cnt == 0
           and "mail đã có tài khoản 2" in ly_xss_txt
           and "cả shop đang bị đăng ký dồn dập 3" in ly_xss_txt
           and "shop đang tạm dừng 4" in ly_xss_txt
           and "<img src=x onerror=1> 5" in ly_xss_txt,
           (ly_img_cnt, ly_xss_txt))

        # --- Case 6: No blocked signups → reason line hidden ---
        page.evaluate("() => secSuRender({ cfg: { bat: true, tam_dung: false }, ngay: { 'gg:ok': 4, 'mk:ok': 2 } })")
        ck("không có lượt bị chặn → ẩn dòng lý do #sec-su-ly",
           not page.locator("#sec-su-ly").is_visible()
           and page.locator("#sec-su-so").inner_text().strip() == "6 tài khoản · Google 4 · mật khẩu 2 · chặn 0")

        # --- Case 7: cfg.bat === false → shows warning pill + Bật lại button ---
        page.evaluate(
            """() => {
              window.__STATE = { cfg: { bat: false, tam_dung: false }, ngay: { 'gg:ok': 1 } };
              window.__RPCS = [];
              return secSuLoad();
            }"""
        )
        off_vis2 = page.locator("#sec-su-off").is_visible()
        bat_vis2 = page.locator("#sec-su-bat").is_visible()
        ck("cfg.bat=false → hiện pill bad « Bộ chặn đăng ký ảo đang tắt » + nút « Bật lại »",
           off_vis2 and bat_vis2
           and page.locator("#sec-su-off").inner_text().strip() == "Bộ chặn đăng ký ảo đang tắt"
           and page.locator("#sec-su-bat").inner_text().strip() == "Bật lại",
           (off_vis2, bat_vis2))

        page.evaluate("() => { window.__RPCS = []; }")
        page.locator("#sec-su-bat").click()
        page.wait_for_function("() => document.querySelector('#sec-su-bat').hidden === true")
        rpcs_bat = page.evaluate("() => window.__RPCS")
        ck("bấm Bật lại → gọi guard_set {p:{bat:true}} và ẩn cảnh báo",
           len(rpcs_bat) == 1
           and rpcs_bat[0]["fn"] == "admin_signup_guard_set"
           and rpcs_bat[0]["params"] == {"p": {"bat": True}}
           and not page.locator("#sec-su-off").is_visible(),
           rpcs_bat)

        # --- Case 8: Missing RPC error → hide entire card ---
        for msg in ("Could not find the function public.admin_signup_watch", "function admin_signup_watch() does not exist"):
            page.evaluate(
                """(m) => {
                  window.__RPC_MOCK = async () => ({ data: null, error: { message: m } });
                  return secSuLoad();
                }""",
                msg,
            )
            ck(f"lỗi chưa có hàm ({msg[:28]}…) → ẩn cả thẻ #sec-su-box", not page.locator("#sec-su-box").is_visible())

        # --- Case 9: Other RPC error → show errMsg(error) on line 2 ---
        page.evaluate(
            """() => {
              window.__RPC_MOCK = async () => ({ data: null, error: { message: "Mất kết nối máy chủ" } });
              return secSuLoad();
            }"""
        )
        ck("lỗi khác → thẻ vẫn hiện và dòng 2 hiện errMsg(error)",
           page.locator("#sec-su-box").is_visible()
           and page.locator("#sec-su-so").inner_text().strip() == "Mất kết nối máy chủ"
           and not page.locator("#sec-su-ly").is_visible(),
           page.locator("#sec-su-so").inner_text().strip())

        # --- Case 10: Narrow viewport 360px → no horizontal overflow ---
        page.set_viewport_size({"width": 360, "height": 640})
        page.evaluate(
            """(d) => {
              d.cfg.bat = false;
              secSuRender(d);
            }""",
            sample,
        )
        ov = page.evaluate(
            """() => {
              const box = document.getElementById('sec-su-box');
              const r = box.getBoundingClientRect();
              return {
                docScroll: document.documentElement.scrollWidth,
                docClient: document.documentElement.clientWidth,
                boxRight: Math.ceil(r.right),
                boxScroll: box.scrollWidth,
                boxClient: box.clientWidth
              };
            }"""
        )
        ck("màn hẹp 360 px: không tràn ngang",
           ov["docScroll"] <= 360 and ov["boxRight"] <= 360 and ov["boxScroll"] <= ov["boxClient"] + 1,
           ov)

        ck("không có lỗi JS runtime (pageerror)", not page_errors, page_errors)
        br.close()


def main():
    box_html, js_snip = check_static()
    if box_html and js_snip:
        run_browser_tests(box_html, js_snip)
    print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng", flush=True)
    sys.exit(0 if OK[0] == OK[1] else 1)


if __name__ == "__main__":
    main()
