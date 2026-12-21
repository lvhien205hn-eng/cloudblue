# -*- coding: utf-8 -*-
"""21/12r7 — Kiểm phần Web (index.html + play.html):
  1. Đủ 3 khoá settings.data: real_maint, real_maint_msg (≤ 200), real_maint_off_at (ISO, chỉ ghi khi BẬT → TẮT).
  2. Cả 2 công tắc « 🛠️ Bảo trì riêng Máy thật »:
     a) Tab Máy thật (#rla-maint, #rla-maint-msg) ngay cạnh #rla-on: gạt lưu ngay bằng saveSettings, lỗi thì trả về như cũ.
     b) Cài đặt → Bảo trì (#mt-real, #mt-realmsg) theo mẫu mt-pc.
     Ghi chú đủ tác động (khách không mua mới / không điều khiển, máy + dữ liệu giữ nguyên, vẫn gia hạn, admin bình thường, ĐT đám mây & VPS GPU không ảnh hưởng).
  3. Phía khách: thanh báo khu máy thật, khoá thuê mới + thuê thử, chặn trong go() TRƯỚC realphone_order / realphone_order_test,
     khoá Mở máy + công cụ (Root/Proxy) máy thật, vẫn cho gia hạn; tắt bảo trì giao diện trang chủ y nguyên.
  4. play.html: realMaintWhy theo mẫu pcMaintWhy, chỉ áp cho máy thật (máy đám mây không đổi), admin không bị chặn, trả {fatal:true, why}.
  5. Nút « 🧪 Kiểm tất cả » ở tab Máy thật: gọi admin/real-selftest, nrbNodeBase, giới hạn 4 máy / máy chủ, tiến độ x/y,
     bỏ qua máy đang thuê / mất kết nối, lỗi 1 máy không dừng lượt, chống chạy chồng, mọi chữ từ máy chủ qua esc().
  6. Kiểm cú pháp mọi khối <script> nội tuyến của index.html và play.html bằng node --check.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")

INDEX_SRC = open(INDEX_P, encoding="utf-8").read()
PLAY_SRC = open(PLAY_P, encoding="utf-8").read()
REAL_SRC = INDEX_SRC[INDEX_SRC.index("const RS = window.REALSHOP"):]

ok = bad = 0


def ck(name, cond, detail=""):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✓ {name}")
    else:
        bad += 1
        print(f"  ✗ {name}" + (f" ({detail})" if detail else ""))


def extract_block(src, start_pat, max_len=12000):
    m = re.search(start_pat, src)
    if not m:
        return ""
    return src[m.start():m.start() + max_len]


def extract_fn(src, header_pat):
    m = re.search(header_pat, src)
    if not m:
        return ""
    i = src.find("{", m.start())
    if i < 0:
        return ""
    depth = 0
    in_str = None
    esc = False
    for j in range(i, len(src)):
        ch = src[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    return ""


def check_html_scripts(path, src):
    node = shutil.which("node")
    if not node:
        return True, "không có node trên máy (bỏ qua)"
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", src, re.I)
    if not scripts:
        return False, "không tìm thấy khối <script> nào"
    with tempfile.TemporaryDirectory(prefix="cb_2112r7_") as td:
        for idx, code in enumerate(scripts, 1):
            fp = os.path.join(td, f"{os.path.basename(path)}_{idx}.js")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            r = subprocess.run([node, "--check", fp], capture_output=True, text=True)
            if r.returncode != 0:
                return False, f"script #{idx} lỗi cú pháp: {(r.stderr or r.stdout).strip()[:300]}"
    return True, f"{len(scripts)} khối script hợp lệ"


print("1. Khoá dùng chung settings.data")
ck("index.html có đủ 3 khoá real_maint / real_maint_msg / real_maint_off_at",
   all(k in INDEX_SRC for k in ("real_maint", "real_maint_msg", "real_maint_off_at")))
ck("play.html đọc real_maint và real_maint_msg",
   "real_maint" in PLAY_SRC and "real_maint_msg" in PLAY_SRC)
ck("real_maint_msg giới hạn tối đa 200 ký tự ở cả 2 ô và lúc cắt chuỗi",
   'id="rla-maint-msg" maxlength="200"' in INDEX_SRC
   and 'id="mt-realmsg" maxlength="200"' in INDEX_SRC
   and ".slice(0, 200)" in INDEX_SRC
   and ".slice(0, 200)" in PLAY_SRC)

print("\n2. Hai công tắc « 🛠️ Bảo trì riêng Máy thật »")
rla_html = extract_block(INDEX_SRC, r'id="rla-on"', 1600)
ck("Tab Máy thật có #rla-maint và #rla-maint-msg ngay cạnh #rla-on",
   'id="rla-maint"' in rla_html and 'id="rla-maint-msg"' in rla_html
   and "🛠️ Bảo trì riêng Máy thật" in rla_html)
ck("Tab Máy thật ghi rõ tác động dưới công tắc",
   all(w in rla_html for w in ("không mua mới", "không điều khiển", "giữ nguyên", "gia hạn", "Admin dùng bình thường", "ĐT đám mây", "VPS GPU")))

rla_js = extract_block(INDEX_SRC, r'\$i\("rla-maint"\)\)\s*\$i\("rla-maint"\)\.onchange', 1800)
ck("#rla-maint gạt lưu ngay bằng saveSettings",
   "saveSettings(patch" in rla_js and "real_maint: on" in rla_js and "real_maint_msg: mtxt" in rla_js)
ck("#rla-maint chỉ ghi real_maint_off_at (ISO) khi chuyển từ BẬT sang TẮT",
   "wasOn && !on" in rla_js and "real_maint_off_at = new Date().toISOString()" in rla_js)
ck("#rla-maint lưu lỗi thì trả công tắc về như cũ",
   'if (realMaintOn() !== on) { $i("rla-maint").checked = !on; return; }' in rla_js)

mt_block = extract_block(INDEX_SRC, r'Cài đặt → Bảo trì: thêm dòng "🛠️ Bảo trì riêng Máy thật"', 2600)
ck("Cài đặt → Bảo trì có #mt-real và #mt-realmsg theo mẫu mt-pc",
   'id="mt-real"' in mt_block and 'id="mt-realmsg"' in mt_block
   and "🛠️ Bảo trì riêng Máy thật" in mt_block
   and "window.fillMaint" in mt_block
   and 'save.addEventListener("click"' in mt_block and "}, true);" in mt_block
   and "MutationObserver" in mt_block)
ck("Cài đặt → Bảo trì ghi rõ tác động dưới công tắc",
   all(w in mt_block for w in ("không mua mới", "không điều khiển", "giữ nguyên", "gia hạn", "Admin dùng bình thường", "ĐT đám mây", "VPS GPU")))
ck("Cài đặt → Bảo trì chỉ ghi real_maint_off_at khi chuyển từ BẬT sang TẮT",
   "wasOn && !want" in mt_block and "SITE.real_maint_off_at = new Date().toISOString()" in mt_block)

print("\n3. Phía khách (index.html)")
ck("Có realMaint (chừa admin), realMaintMsg, realMaintBar (tắt → chuỗi rỗng)",
   "const realMaint = () => { try { return realMaintOn() && !isAdmin();" in INDEX_SRC
   and "const realMaintMsg = () =>" in INDEX_SRC
   and 'const realMaintBar = () => realMaint() ? `<div class="pcs-maint rl-maint-bar">${esc(realMaintMsg())}</div>` : "";' in INDEX_SRC)

row_fn = extract_fn(REAL_SRC, r"function rowHtml\(\)")
li_fn = extract_fn(REAL_SRC, r"function liHtml\(\)")
tbtn_fn = extract_fn(REAL_SRC, r"function testBtnHtml\(sm\)")
ck("rowHtml hiện realMaintBar() và khoá mua khi realMaint() bật, giữ nguyên khi tắt",
   "const mt = realMaint()" in row_fn and "${realMaintBar()}" in row_fn
   and 'mt ? "" : \' data-realbuy="1" style="cursor:pointer"\'' in row_fn)
ck("liHtml hiện realMaintBar() và khoá mua khi realMaint() bật, giữ nguyên khi tắt",
   "const mt = realMaint()" in li_fn and "${realMaintBar()}" in li_fn)
ck("testBtnHtml khoá nút thuê thử khi realMaint() bật",
   "const mt = realMaint()" in tbtn_fn and "!mt &&" in tbtn_fn)

buy_open_fn = extract_fn(REAL_SRC, r"async function buyOpen\(")
go_idx_maint = buy_open_fn.find("if (realMaint()) { $i(\"rl-err\").textContent = realMaintMsg()")
go_idx_test = buy_open_fn.find('sb.rpc("realphone_order_test"')
go_idx_ord = buy_open_fn.find('sb.rpc("realphone_order"')
ck("Hàm go() trong buyOpen chặn realMaint() TRƯỚC realphone_order_test và realphone_order",
   go_idx_maint != -1 and go_idx_test != -1 and go_idx_ord != -1
   and go_idx_maint < go_idx_test and go_idx_maint < go_idx_ord,
   f"maint={go_idx_maint}, test={go_idx_test}, ord={go_idx_ord}")

rc_fn = extract_fn(INDEX_SRC, r"function renderCloud\(\)")
m3_card_fn = extract_fn(INDEX_SRC, r"function m3MineCard\(p\)")
m3_ren_fn = extract_fn(INDEX_SRC, r"function m3MineRender\(\)")
op_app_fn = extract_fn(INDEX_SRC, r"function cpOpenApp\(id\)")
ck("renderCloud hiện thanh báo + khoá Mở máy & Root/Proxy cho máy thật, vẫn cho gia hạn",
   "const rlBlock = rl && rlMt;" in rc_fn
   and "const lk = run && !rlBlock" in rc_fn
   and "REALSHOP.maintBar()" in rc_fn
   and "canRenew = !p.shared && !p.is_free && !rlTrial && !locked" in rc_fn
   and "rlBlock" not in rc_fn[rc_fn.find("const canRenew"):rc_fn.find("const canRenew") + 160])
ck("m3MineCard & m3MineRender khoá Mở máy thật, vẫn giữ nút Gia hạn, tắt bảo trì xoá banner",
   "const rlBlock = !!(p.real_device && window.REALSHOP && REALSHOP.maint && REALSHOP.maint());" in m3_card_fn
   and "m3-mine-rlmt" in m3_ren_fn and "rlMtEl.remove()" in m3_ren_fn)
ck("cpOpenApp chặn mở máy thật khi đang bảo trì",
   "if (p.real_device && window.REALSHOP && REALSHOP.maint && REALSHOP.maint())" in op_app_fn)

print("\n4. Chặn trong play.html (chỉ máy thật, máy đám mây không đổi)")
rm_why = extract_fn(PLAY_SRC, r"async function realMaintWhy\(")
fep_fn = extract_fn(PLAY_SRC, r"async function fetchEp\(\)")
ck("play.html có realMaintWhy(ep) ngay theo mẫu pcMaintWhy",
   bool(rm_why)
   and 'if (P.kind === "pc" || P.kind === "rd" || TEST || !sb || !P.id) return null;' in rm_why
   and "real_device" in rm_why
   and "if (!isReal) return null;" in rm_why
   and "real_maint" in rm_why
   and "real_maint_msg" in rm_why
   and 'role === "admin") return null;' in rm_why)
ck("fetchEp gọi realMaintWhy và trả { fatal: true, why } (chỉ khi không phải pc/rd)",
   'if (P.kind !== "pc" && P.kind !== "rd") { const why = await realMaintWhy(); if (why) return { fatal: true, why }; }' in fep_fn)

print("\n5. Nút « 🧪 Kiểm tất cả » ở tab Máy thật (admin)")
st_render = extract_fn(INDEX_SRC, r"function rlSelftestRender\(\)")
st_all = extract_fn(INDEX_SRC, r"async function rlSelftestAll\(\)")
ck("Có nút #rl-selftest-all « 🧪 Kiểm tất cả » trong tab Máy thật",
   'id="rl-selftest-all"' in INDEX_SRC and "🧪 Kiểm tất cả" in INDEX_SRC
   and 'showSec("rl-selftest-box", RL_SUB === "all" || RL_SUB === "hosts")' in INDEX_SRC)
ck("Giới hạn tối đa 4 máy cùng lúc trên mỗi máy chủ (RLST_MAX_PER_NODE = 4, nhóm byNode)",
   "const RLST_MAX_PER_NODE = 4;" in INDEX_SRC
   and "byNode" in st_all
   and "runPool(list, RLST_MAX_PER_NODE)" in st_all)
ck("Gọi cpapiCall admin/real-selftest với method POST, json:{serial}, base từ nrbNodeBase",
   'cpapiCall("admin/real-selftest", { method: "POST", json: { serial: item.serial }, base: item.base })' in st_all
   and "nrbNodeBase(nd)" in st_all)
ck("Chống chạy chồng khi bấm 2 lần (RLST.busy)",
   "if (RLST.busy) return;" in st_all
   and "RLST.busy = true;" in st_all
   and "RLST.busy = false;" in st_all
   and "btn.disabled = !!RLST.busy;" in st_render)
ck("Máy đang thuê / mất kết nối ghi « bỏ qua » kèm lý do",
   'reason: "Đang cho thuê"' in st_all and 'reason: "Mất kết nối"' in st_all
   and "bỏ qua" in st_render)
ck("Lỗi 1 máy nằm trong try/catch riêng, không dừng cả lượt",
   "try {" in st_all and "catch (er)" in st_all and "RLST.done++;" in st_all)
ck("Hiện tiến độ x/y và bảng gọn (đạt n/m, mục hỏng tên + lý do), mọi chữ từ máy chủ qua esc()",
   "${RLST.done}/${RLST.total}" in st_render
   and "${N(r.passed)}/${N(r.total)}" in st_render
   and "esc(r.name)" in st_render
   and "esc(f.tool)" in st_render
   and "esc(f.msg)" in st_render
   and "esc(r.err" in st_render
   and "esc(r.reason)" in st_render)

print("\n6. Kiểm cú pháp JS mọi khối <script> (node --check)")
ok_idx, msg_idx = check_html_scripts(INDEX_P, INDEX_SRC)
ck(f"index.html: {msg_idx}", ok_idx)
ok_play, msg_play = check_html_scripts(PLAY_P, PLAY_SRC)
ck(f"play.html: {msg_play}", ok_play)

print("\n7. VIỆC #47: Nội dung khách thấy trong hộp thuê Máy thật")
ck("Có NOTE_VI_DEF (**30 phút**), NOTE_EN_DEF (**30 minutes**), real_note, real_note_en",
   'const NOTE_VI_DEF = ' in REAL_SRC and "**30 phút**" in REAL_SRC
   and 'const NOTE_EN_DEF = ' in REAL_SRC and "**30 minutes**" in REAL_SRC
   and "SITE.real_note" in REAL_SRC and "SITE.real_note_en" in REAL_SRC
   and "<b>30 phút</b>" not in REAL_SRC and "<b>30 minutes</b>" not in REAL_SRC)

note_fn = extract_fn(REAL_SRC, r"function rlNoteHtml\(")
esc_pos = note_fn.find("esc(")
bold_pos = note_fn.find(".replace(/\\*\\*")
br_pos = note_fn.find(".replace(/\\n")
ck("rlNoteHtml gọi esc() TRƯỚC khi đổi **chữ** thành <b> và xuống dòng thành <br>",
   bool(note_fn) and esc_pos != -1 and bold_pos != -1 and br_pos != -1
   and esc_pos < bold_pos < br_pos
   and "<b>$1</b>" in note_fn and '"<br>"' in note_fn
   and 'const note = () => rlNoteHtml(rlNoteRaw(' in REAL_SRC)

cfg_sec = extract_block(REAL_SRC, r'id="rl-sec-cfg"', 18000)
tbl_end = cfg_sec.find('id="rla-add">Thêm mẫu</button></td></tr></tbody></table></div>')
txt_box_pos = cfg_sec.find('id="rla-txt-box"')
txt_box = extract_block(REAL_SRC, r'id="rla-txt-box"', 4200)
ck("Khối #rla-txt-box nằm trong #rl-sec-cfg ngay sau bảng Mẫu máy và đủ thành phần",
   tbl_end != -1 and txt_box_pos != -1 and txt_box_pos > tbl_end
   and "📝 Nội dung khách thấy trong hộp thuê" in txt_box
   and 'data-rlnote="' in txt_box and 'maxlength="160"' in txt_box
   and 'esc(m.note || "")' in txt_box
   and 'id="rla-note-vi"' in txt_box and 'maxlength="600"' in txt_box and 'rows="4"' in txt_box
   and 'id="rla-note-en"' in txt_box
   and 'id="rla-note-pv"' in txt_box
   and 'id="rla-txt-save"' in txt_box and "💾 Lưu nội dung" in txt_box
   and 'id="rla-txt-def"' in txt_box and "↩ Trả về câu gốc" in txt_box
   and "Dòng cấu hình đổi ở web, app Android và app PC. Đoạn mô tả đổi ở web ngay." in txt_box)

txt_save_js = extract_block(REAL_SRC, r'\$i\("rla-txt-save"\)\)\s*\$i\("rla-txt-save"\)\.onclick', 2200)
txt_def_js = extract_block(REAL_SRC, r'\$i\("rla-txt-def"\)\)\s*\$i\("rla-txt-def"\)\.onclick', 400)
ck("Lưu #rla-txt-save chỉ gửi { id, note } cho mẫu đổi, dùng busy + saveSettings(..., null, ...), RS.catAt = 0, admLoad()",
   'busy($i("rla-txt-save"), async () =>' in txt_save_js
   and 'sb.rpc("admin_real_model_save", { p: { id, note } })' in txt_save_js
   and "if (error) return toast(rerr(error), 1);" in txt_save_js
   and 'saveSettings({ real_note, real_note_en }, null, "Đã lưu — khách thấy ngay.")' in txt_save_js
   and 'vi === NOTE_VI_DEF ? "" : vi' in txt_save_js
   and 'en === NOTE_EN_DEF ? "" : en' in txt_save_js
   and "RS.catAt = 0;" in txt_save_js and "admLoad();" in txt_save_js
   and "saveSettings(" not in txt_def_js and "NOTE_VI_DEF" in txt_def_js and "NOTE_EN_DEF" in txt_def_js)

node = shutil.which("node")
if node:
    esc_m = re.search(r"const esc = [^\n]+;", INDEX_SRC)
    note_blk_m = re.search(r"const NOTE_VI_DEF = [\s\S]*?const note = \(\) => [^\n]+;", REAL_SRC)
    if esc_m and note_blk_m:
        test_js = "\n".join([
            esc_m.group(0),
            "let SITE = {}, LANG = 'vi';",
            note_blk_m.group(0),
            "const outXss = rlNoteHtml('<img src=x onerror=alert(1)> **đậm**\\ndòng 2');",
            "if (/<img/i.test(outXss) || !outXss.includes('&lt;img') || !outXss.includes('<b>đậm</b>') || !outXss.includes('<br>')) {",
            "  console.error('XSS/BOLD FAIL:', outXss); process.exit(2);",
            "}",
            "SITE = { real_note: 'Bản **Việt** mới', real_note_en: '' };",
            "LANG = 'en'; const outEn = note();",
            "if (!outEn.includes('<b>30 minutes</b>') || outEn.includes('Việt')) {",
            "  console.error('EN FALLBACK FAIL:', outEn); process.exit(3);",
            "}",
            "LANG = 'vi'; const outVi = note();",
            "if (outVi !== 'Bản <b>Việt</b> mới') {",
            "  console.error('VI CUSTOM FAIL:', outVi); process.exit(4);",
            "}",
            "console.log(outXss);",
        ])
        r = subprocess.run([node, "-e", test_js], capture_output=True, text=True, encoding="utf-8")
        ck("Chạy thật rlNoteHtml + note() bằng node: chặn <img, giữ <b>đậm</b>, EN giữ câu gốc khi chỉ sửa VI",
           r.returncode == 0,
           (r.stderr or r.stdout).strip()[:200])
    else:
        ck("Chạy thật rlNoteHtml + note() bằng node", False, "không trích được esc hoặc khối NOTE_VI_DEF..note")
else:
    ck("Chạy thật rlNoteHtml + note() bằng node (không có node)", True)

print(f"\nKết quả: {ok}/{ok + bad} đạt")
sys.exit(1 if bad else 0)
