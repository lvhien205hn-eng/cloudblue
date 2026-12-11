# -*- coding: utf-8 -*-
"""11/12b — 🧪 Gói test ĐT đám mây (chủ shop 11/12 11:27): admin tự nhập số ngày · giá · cấu hình, bật mới hiện, tắt là ẩn.
   Kiểm tĩnh blueroblox-site/index.html (+ SQL v94 nếu đưa đường dẫn thứ 2).
   Chạy:  python .github/app-check/test_web_goi_test.py [thư mục gốc repo] [đường dẫn cloudblue-v94-cp-goi-test.sql]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
idx = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name)
    else: print("  ✗", name, "→", str(extra)[:400])

def fn(name):
    m = re.search(r"\n(?:async )?function " + re.escape(name) + r"\(.*?\n\}", idx, re.S)
    return m.group(0) if m else ""

# --- admin ---
ck("admin › 📱 ĐT đám mây có mục con 🧪 Gói test", 'data-sub="test" aria-selected="false">🧪 Gói test</button>' in idx)
pane = re.search(r'<div class="subpane" data-sub="test" hidden>(.*?)<div class="subpane" data-sub="tools" hidden>', idx, re.S)
pane = pane.group(1) if pane else ""
ids = ["cpk-on", "cpk-name", "cpk-days", "cpk-price", "cpk-ram", "cpk-cpu", "cpk-android", "cpk-per", "cpk-note", "cpk-note-en", "cpk-save", "cpk-reset", "cpk-pv", "cpk-state"]
miss = [i for i in ids if f'id="{i}"' not in pane]
ck("khung admin có đủ ô: bật/tắt · tên · số ngày · giá · RAM · CPU · Android · số lần / tài khoản · ghi chú · lưu", not miss, miss)
ck("mỗi id ô admin chỉ xuất hiện 1 lần", all(idx.count(f'id="{i}"') == 1 for i in ids))
ck("lưu vào settings.data.cp_test (saveSettings)", "saveSettings({ cp_test: c }" in idx)
ck("mở mục con thì nạp lại cấu hình", 'SUB_HOOK["cloud:test"]' in idx)
ck("chưa chạy SQL v94 → admin được báo", "cloudblue-v94-cp-goi-test.sql" in idx)

# --- khách: bật mới hiện ---
live = fn("cpTestLive")
ck("khách chỉ thấy khi on = true VÀ đã chạy SQL v94 (cp_test_v ≥ 94)", "cpTestReady()" in live and "c.on === true" in live and ">= 94" in fn("cpTestReady"))
badge = fn("cpTestBadge")
ck("nút trên thẻ ẩn khi tắt", 'if (!force && !cpTestLive()) return "";' in badge)
ck("cả 3 kiểu thẻ ĐT đám mây đều có nút gói test", idx.count("${cpTestBadge(") == 3, idx.count("${cpTestBadge("))
box = fn("cpTestBox")
ck("hộp gói test trong bảng thuê máy ẩn khi tắt", "if (!cpTestLive()) { box.hidden = true;" in box)
ck("bảng thuê máy có hộp #cp-test", '<div class="cpfree cpk" id="cp-test" hidden></div>' in idx)
ck("mở bảng thuê máy vẽ hộp gói test", "cpTestBox(wantTest === true)" in fn("openCpOrder"))

# --- giá & đơn ---
ck("giá trong bảng = giá admin nhập (không CTV)", "if (cpSel.test) return cpTestPrice();" in fn("cpPrice") and "cv(" not in fn("cpTestPrice"))
upd = fn("cpOrderUpd")
ck("gói test ẩn mã giảm giá + Blue + giảm số lượng", "pb.hidden = !!cpSel.free || !!cpSel.test" in upd and 'blueRow("cp-bluebox", "cpn", 0, true); { const qel = $("cp-qd"); if (qel) qel.hidden = true; }' in upd)
ck("thanh toán gói test gọi RPC riêng cloudphone_order_test (SQL tự tính giá)", "if (cpSel.test) return cpBuyTest();" in fn("cpBuy") and 'sb.rpc("cloudphone_order_test"' in fn("cpBuyTest"))
ck("không gửi giá / RAM / số ngày lên RPC (SQL lấy theo cấu hình admin)", not re.search(r'cloudphone_order_test", \{[^}]*p_(price|ram|cpu|days)', idx))
ck("số ngày gói test không bị chặn theo min/max ngày thường", "!cpSel.free && !cpSel.test && !(cpSel.days >= p.min_days" in fn("cpCheck"))
ck("bấm 1 gói thường khi đang chọn gói test → thoát gói test", "cpSel.test) cpTestOff();" in idx)
ck("đang chọn gói test thì thẻ gói thường không sáng 'Đã chọn'", "const on = !cpSel.test && cpTierIs(t)" in idx)
ck("cpNeedPick bỏ qua khi đang chọn gói test", "!cpSel.free && !cpSel.test && !cpSel.picked" in idx)
hide = fn("cpTestHide")
ck("ẩn / trả lại ô RAM · CPU · số ngày · số máy + tự gia hạn đúng như trước", all(k in hide for k in ('"cp-ram"', '"cp-cpu"', '"cp-days"', '"cp-qty"', '"cp-ar-box"', "cpkHid")))
ck("mở lại bảng thuê máy luôn trả ô về như cũ", "try { cpTestHide(false); } catch (e) {}" in fn("openCpOrder"))
ck("báo lỗi TEST_OFF / TEST_USED / TEST_BAD (Việt + Anh)", idx.count("TEST_OFF:") == 2 and idx.count("TEST_USED:") == 2 and idx.count("TEST_BAD:") == 2)
ck("nhật ký tiền có nhãn 'Thuê gói test'", 'cloudphone_order_test: "Thuê gói test"' in idx)
ck("nút 🧪 trên thẻ chặn bảng thuê thường (bắt sự kiện pha capture)", re.search(r'closest\("\[data-cptest\]"\).*?openCpOrder\(false, true\);\n\}, true\);', idx, re.S) is not None)

# --- SQL v94 (nếu có) ---
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    sql = open(sys.argv[2], encoding="utf-8").read()
    body = sql.split("create or replace function public.cloudphone_order_test", 1)[-1]
    ck("SQL: cột cloud_phones.test_pkg", "add column if not exists test_pkg boolean not null default false" in sql)
    ck("SQL: tắt → TEST_OFF (trừ admin)", "raise exception 'TEST_OFF'" in body and "<> 'true' and not is_admin()" in body)
    ck("SQL: giá lấy từ settings, không có tham số giá", "p_price" not in body and "v_price := case when" in body)
    ck("SQL: chặn số lần mỗi tài khoản (TEST_USED) + làm mới theo since", "raise exception 'TEST_USED'" in body and "created_at >= coalesce(v_since" in body)
    ck("SQL: gói 0đ không cho mua vô hạn", "if v_price = 0 and v_per = 0 then v_per := 1;" in body)
    ck("SQL: khoá tài khoản khi mua (for update) + kiểm số dư", "where id = auth.uid() for update" in body and "raise exception 'INSUFFICIENT_BALANCE'" in body)
    ck("SQL: kiểm giới hạn máy mỗi tài khoản + chỗ trống + bảo trì", all(k in body for k in ("'MAX_PER_USER'", "'OUT_OF_CAPACITY'", "'MAINTENANCE'", "'SERVER_OFFLINE'")))
    ck("SQL: chỉ authenticated gọi được", "grant execute on function public.cloudphone_order_test(text, text, integer, text) to authenticated" in sql and "from anon" in sql)
    ck("SQL: dòng cuối đặt cp_test_v = 94", '"cp_test_v": 94' in sql)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
