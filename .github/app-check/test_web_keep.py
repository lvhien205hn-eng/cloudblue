# -*- coding: utf-8 -*-
"""Kiểm tĩnh tính năng giữ kết nối máy vừa rời 5 phút + nhớ hướng ngang/dọc trên web (blueroblox-site/play.html).
   Chạy:  python .github/app-check/test_web_keep.py [thư mục gốc repo]"""
import os, re, shutil, subprocess, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])

html = open(PLAY_PATH, encoding="utf-8").read()

# Tách thẻ <script> chính (thẻ lớn nhất, chứa const VER = ...)
scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", html, re.S)
main_js = next((s for s in scripts if "const VER =" in s), "")

def extract_fn(src, sig):
    i = src.find(sig)
    if i < 0: return ""
    j = src.find("{", i)
    if j < 0: return ""
    depth = 0
    in_s = ""
    esc = False
    k = j
    n = len(src)
    while k < n:
        ch = src[k]
        if in_s:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == in_s: in_s = ""
        else:
            if ch in ("'", '"', "`"): in_s = ch
            elif ch == "/" and k + 1 < n and src[k + 1] == "/":
                nl = src.find("\n", k)
                k = n if nl < 0 else nl
                continue
            elif ch == "/" and k + 1 < n and src[k + 1] == "*":
                ed = src.find("*/", k + 2)
                k = n if ed < 0 else ed + 2
                continue
            elif ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return src[i:k + 1]
        k += 1
    return ""

print("1. Phiên bản và cú pháp <script> chính")
ck("tìm thấy thẻ <script> chính của play.html", len(main_js) > 50000)
_m = re.search(r'const VER = "web-(\d+)\.(\d+)";', main_js)
ck('VER ≥ "web-3.22"', bool(_m) and (int(_m.group(1)), int(_m.group(2))) >= (3, 22), _m and _m.group(0))

node = shutil.which("node")
if node:
    fd, tmp_js = tempfile.mkstemp(suffix=".js", prefix="play_main_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(main_js)
        r = subprocess.run([node, "--check", tmp_js], capture_output=True, text=True)
        ck("node --check <script> chính hợp lệ cú pháp JS", r.returncode == 0, r.stderr or r.stdout)
    finally:
        try: os.remove(tmp_js)
        except OSError: pass

print("2. Hướng ngang/dọc ô lưới + lưu cb_wor_<id> từ phiên điều khiển")
wor_fn = extract_fn(main_js, "function worSave(")
on_msg = extract_fn(main_js, "function onMsg(")
draw_fn = extract_fn(main_js, "function draw(")
sw_paint = extract_fn(main_js, "function swPaint(")
ck("có hàm worSave(id, w, h) với vùng trễ 1.1 và lưu cb_wor_<id>",
   bool(wor_fn) and "w > h * 1.1" in wor_fn and "h > w * 1.1" in wor_fn
   and '"cb_wor_" + id' in wor_fn and 'P.kind === "pc"' in wor_fn, wor_fn)
ck("onMsg gọi worSave khi nhận WELCOME và SIZE",
   "T.WELCOME" in on_msg and "T.SIZE" in on_msg and on_msg.count("worSave(") >= 2, on_msg)
ck("draw / swPaint gọi worSave khi cỡ khung đổi",
   "worSave(" in draw_fn and "worSave(" in sw_paint)
ck("giữ nguyên lưới .wtile.land (span 2) và listener trang cha cập nhật hướng",
   ".wtile.land{grid-column:span 2}" in html and ".wbox.pc,.wbox.land{aspect-ratio:16/9}" in html
   and 'lsGet("cb_wor_" + p.id) === "l"' in main_js and 'd.k === "st"' in main_js)

print("3. Hồ đỗ nền PARK — giới hạn 5 phút / tối đa 3 máy / dọn 15 giây")
park_can = extract_fn(main_js, "function parkCan(")
park_cur = extract_fn(main_js, "function parkCurrent(")
park_drop = extract_fn(main_js, "function parkDrop(")
park_sweep = extract_fn(main_js, "function parkSweep(")
park_msg = extract_fn(main_js, "function parkOnMsg(")
park_adopt = extract_fn(main_js, "function parkAdopt(")
park_close = extract_fn(main_js, "function parkCloseAll(")
park_or = extract_fn(main_js, "function parkOrStop(")

ck("khai báo PARK Map, TTL 5 phút, tối đa 3 máy, chu kỳ quét 15 giây",
   "const PARK = new Map()" in main_js and "PARK_TTL = 5 * 60 * 1000" in main_js
   and "PARK_MAX = 3" in main_js and "PARK_SWEEP_MS = 15000" in main_js)
ck("keepOn đọc localStorage cb_keep (mặc định bật) và loại trừ TILE / PREVIEW",
   'lsGet("cb_keep") !== "0"' in main_js and "!TILE" in main_js)
ck("parkCan chỉ cho đỗ Cloud Phone sống (không PC, không stopped/kicked/fatal/fixing, ws OPEN)",
   all(x in park_can for x in ('keepOn()', 'P.kind !== "pc"', "!P.stopped", "!P.kicked", "!P.fatal", "!P.fixing", "P.ws.readyState === 1")),
   park_can)
ck("parkCurrent tách P.ws = null trước detach() (không gửi BYE lên socket đỗ nền)",
   "P.ws = null;" in park_cur and "detach();" in park_cur
   and park_cur.find("P.ws = null;") < park_cur.find("detach();")
   and "send(T.BYE)" not in park_cur, park_cur)
ck("parkCurrent gửi QUALITY nhẹ (fps: 10, kbps: 300), PING 2s, ACK, và đẩy máy cũ nhất bằng BYE khi > PARK_MAX",
   "T.QUALITY" in park_cur and "fps: 10" in park_cur and "kbps: 300" in park_cur
   and "T.PING" in park_cur and "2000" in park_cur and "T.ACK" in park_cur
   and "PARK.size > PARK_MAX" in park_cur and "parkDrop(oldId, true)" in park_cur, park_cur)
ck("parkSweep dọn kết nối quá PARK_TTL (gửi BYE) và kết nối đã đứt",
   "now - e.t >= PARK_TTL" in park_sweep and "parkDrop(id, true, e)" in park_sweep
   and "e.ws.readyState !== 1" in park_sweep, park_sweep)

print("4. AN TOÀN: kết nối đỗ nền TUYỆT ĐỐI không tự nối lại và không hiện thông báo")
ck("parkOnMsg bỏ giải mã video, theo dõi SIZE + pts để ACK, gặp T.ERROR thì xoá im lặng",
   "T.VIDEO" in park_msg and "T.ACK" in park_msg and "T.SIZE" in park_msg and "worSave(" in park_msg
   and "T.ERROR" in park_msg and "parkDrop(e.id, false, e)" in park_msg
   and "onVideo" not in park_msg and "swVideo" not in park_msg and "VideoDecoder" not in park_msg, park_msg)
park_silent_code = "\n".join([park_msg, park_drop, park_sweep, park_close])
for forbidden in ("connect(", "reconnectSoon", "linkLost", "onErr(", "overlay(", "toast(", "alert("):
    ck(f"nhánh đỗ nền KHÔNG gọi {forbidden}", forbidden not in park_silent_code)
ck("ws.onclose / ws.onerror của socket đỗ nền chỉ gọi parkDrop (không linkLost / reconnect)",
   "ws.onclose = () => parkDrop(id, false, e);" in park_cur
   and "ws.onerror = () => parkDrop(id, false, e);" in park_cur
   and "linkLost" not in park_cur and "reconnectSoon" not in park_cur)

print("5. Nhận lại máy (parkAdopt) + điểm rời máy (swGo, toList) + đóng tab (pagehide)")
sw_go = extract_fn(main_js, "function swGo(")
conn_fn = extract_fn(main_js, "async function connect(")
show_login = extract_fn(main_js, "function showLogin(")
ck("swGo và toList gọi parkOrStop() thay vì đóng thẳng",
   "parkOrStop();" in sw_go and "const toList = () => { parkOrStop();" in main_js and "parkCurrent()" in park_or and "stopPlay()" in park_or)
ck("connect() thử parkAdopt(P.id) trước khi hiện màn chờ",
   "if (parkAdopt(P.id)) return;" in conn_fn
   and conn_fn.find("parkAdopt(P.id)") < conn_fn.find('overlay("wait"'), conn_fn[:900])
ck("parkAdopt kiểm tra TTL, khôi phục trường P, gắn lại onmessage/onclose/onerror, bỏ veil, gửi QUALITY thường + KEYFRAME",
   all(x in park_adopt for x in (
       "now - e.t >= PARK_TTL", "parkClearTimers(e)", "P.ep = e.ep", "P.epT = e.epT",
       "P.name = e.name", "P.android = e.android", "P.vw = e.vw", "P.vh = e.vh",
       "P.path = e.path", "P.srv = e.srv", "P.real = !!e.real",
       "ws.onmessage = ev => { if (P.ws === ws) onMsg(ev.data); };",
       "ws.onclose = () => { if (P.ws === ws) linkLost(",
       "overlay(null)", "swrSnapGet(id)", "startTimers()", "T.QUALITY", "askKey()"
   )), park_adopt)
ck("pagehide và showLogin đóng toàn bộ kết nối đỗ nền (parkCloseAll → BYE)",
   ('addEventListener("pagehide", () => { if (!P.stopped) send(T.BYE); parkCloseAll(); });' in main_js
    or 'addEventListener("pagehide", () => { if (!P.stopped) { irFlush(true); send(T.BYE); } parkCloseAll(); });' in main_js)   # 06/12b: nhả ngón / phím đang giữ trước BYE
   and "parkCloseAll();" in show_login and "parkDrop(id, true)" in park_close)
ck("retryNow và fixReboot bỏ kết nối đỗ nền cũ của máy hiện tại",
   "parkDrop(P.id, true);" in main_js[main_js.find("const retryNow"):main_js.find("function srvWait")])

print("6. Công tắc cài đặt cb_keep trong menu ⋯")
ck("có hộp #m-keep-box và công tắc #m-keep-on đặt ngay sau #m-swr-box",
   'id="m-keep-box"' in html and 'id="m-keep-on"' in html
   and html.find('id="m-swr-box"') < html.find('id="m-keep-box"')
   and html.find('id="m-keep-box"') - html.find('id="m-swr-box"') < 1200)
ck("tắt công tắc #m-keep-on lưu cb_keep = 0 và đóng ngay kết nối đỗ nền",
   'lsSet("cb_keep", on ? "1" : "0")' in main_js and "if (!on) parkCloseAll();" in main_js)
ck("langPaint gọi keepLangPaint để đổi Việt/Anh công tắc",
   "keepLangPaint()" in html and 'if (typeof keepLangPaint === "function") keepLangPaint();' in html)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
