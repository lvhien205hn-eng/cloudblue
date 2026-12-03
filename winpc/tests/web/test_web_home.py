# -*- coding: utf-8 -*-
"""web-3.17 (03/12) · 🏠 công tắc "Giao diện CloudBlue trong máy khách" trong hộp 🛠 Quản lý máy chủ: lưu settings.data.launcher_on
   (true / "admin" / "remove" / false), giữ nguyên các cài đặt khác, cộng số các máy chủ báo. Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_home.py [blueroblox-site/index.html]"""
import copy, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_relay as T

HTML = sys.argv[1] if len(sys.argv) > 1 else T.HTML
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def main():
    html = open(HTML, encoding="utf-8").read()
    nodes = copy.deepcopy(T.NODES)
    sw = {"ver": "03/12b", "upd": True, "ok": True, "win": True}
    nodes[0]["metrics"]["sw"] = dict(sw, home={"mode": "admin", "at": 1, "n": 2, "ok": 2, "sh_ok": 2, "sh_bad": 0})
    nodes[1]["metrics"]["sw"] = dict(sw, ver="03/12a")                                   # máy chủ chưa lên bản mới: chưa có sw.home
    nodes[2]["metrics"]["sw"] = dict(sw, home={"mode": "admin", "at": 1, "n": 3, "ok": 2, "sh_ok": 2, "sh_bad": 1})
    nodes[3]["metrics"]["sw"] = dict(sw, home={"mode": "admin"})
    T.DB["cloud_nodes"] = nodes
    T.DB["settings"] = [{"id": 1, "data": {"shopName": "CloudBlue", "node_update": {"auto": True, "soak_min": 30}}}]
    with sync_playwright() as pw:
        br, page, errors = T.open_admin(pw, html, False)
        page.evaluate("""() => document.querySelector('#cpa-nodes .node[data-node="win55"] [data-nmanage]').click()"""); page.wait_for_timeout(900)
        data = lambda: page.evaluate("() => { const c = window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update').pop(); return (c && c.val && c.val.data) || {}; }")
        st = lambda: page.inner_text("#nmg-home-st")
        ck("hộp Quản lý có công tắc 🏠, mặc định Tắt, 5 lựa chọn (web-3.18: thêm Chỉ máy mới)", page.is_visible("#nmg-home") and page.input_value("#nmg-home") == ""
           and page.evaluate("() => [...document.querySelectorAll('#nmg-home option')].map(o => o.value)") == ["", "admin", "new", "boot", "on", "remove"])
        ck("đang Tắt: chỉ nhắc máy chủ nào chưa lên bản 03/12b", "1 máy chủ chưa lên bản 03/12b" in st() and "Lượt canh" not in st(), st())
        page.select_option("#nmg-home", "admin"); page.wait_for_timeout(700)
        d = data()
        ck("chọn Thử trước → lưu launcher_on = \"admin\", GIỮ NGUYÊN các cài đặt khác", d.get("launcher_on") == "admin" and d.get("shopName") == "CloudBlue" and d.get("node_update") == {"auto": True, "soak_min": 30}, d)
        ck("… cộng số các máy chủ báo: 4/5 máy đã có giao diện mới, 1 máy chưa tách được ổ chung", "4/5 máy" in st() and "1 máy chưa tách được ổ chung" in st(), st())
        page.select_option("#nmg-home", "on"); page.wait_for_timeout(700)
        ck("chọn Bật cho mọi máy → launcher_on = true (kiểu bool — máy chủ chỉ nhận đúng true)", data().get("launcher_on") is True, data())
        import re as _re
        page.select_option("#nmg-home", "new"); page.wait_for_timeout(700)
        d1 = data()
        ck("web-3.18 chọn Chỉ máy mới → launcher_on = \"new\" + launcher_since = giờ ISO lúc chọn; dòng trạng thái nói rõ máy cũ không đổi",
           d1.get("launcher_on") == "new" and _re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", d1.get("launcher_since") or "") and "Máy cũ của khách không đổi" in st(), (d1, st()))
        page.wait_for_timeout(1100); page.evaluate("() => nmgSaveHome()"); page.wait_for_timeout(700)
        ck("… lưu lại khi đang ở chế độ này → GIỮ mốc cũ (máy mua sau mốc đầu vẫn được tính là máy mới)", data().get("launcher_since") == d1.get("launcher_since"), (data(), d1))
        page.select_option("#nmg-home", "boot"); page.wait_for_timeout(700)
        d2 = data()
        ck("web-3.21 chọn Máy mới + máy khởi động lại → launcher_on = \"boot\", GIỮ mốc đang có (đổi từ Chỉ máy mới sang không dời mốc); nói rõ máy cũ đang chạy giữ nguyên",
           d2.get("launcher_on") == "boot" and d2.get("launcher_since") == d1.get("launcher_since") and "giữ nguyên tới khi khởi động lại" in st(), (d2, st()))
        page.select_option("#nmg-home", "remove"); page.wait_for_timeout(700)
        ck("chọn Gỡ → launcher_on = \"remove\", nhắc gỡ xong chuyển về Tắt", data().get("launcher_on") == "remove" and "chuyển về Tắt" in st(), (data(), st()))
        page.select_option("#nmg-home", ""); page.wait_for_timeout(700)
        ck("chọn Tắt → launcher_on = false", data().get("launcher_on") is False, data())
        page.evaluate("() => { SITE.launcher_on = 'bậy'; nmgRender(); }")
        ck("giá trị lạ trong cài đặt → coi như Tắt, không lỗi trang", page.input_value("#nmg-home") == "" and not errors, errors)
        tn = lambda o: page.evaluate("o => nodeTune(o)", o)
        ck("web 3.22 thẻ máy chủ › dòng Chức năng: đủ → '✓ đủ — 26 công tắc đều bật'; vừa bật lại → kể tên; giữ tắt / ngưỡng 0 → kể riêng",
           "Chức năng" in tn({"feat": {"n": 26, "on": [], "keep": [], "zero": []}}) and "✓ đủ — 26 công tắc đều bật" in tn({"feat": {"n": 26, "on": []}})
           and "vừa bật lại: GPU_FAIR · MOVE" in tn({"feat": {"n": 26, "on": ["GPU_FAIR", "MOVE"]}})
           and "admin giữ tắt: MOVE" in tn({"feat": {"n": 26, "on": [], "keep": ["MOVE"], "zero": ["SICK_MIN"]}}) and "ngưỡng = 0: SICK_MIN" in tn({"feat": {"n": 26, "keep": ["MOVE"], "zero": ["SICK_MIN"]}}))
        ck("… máy chủ bản cũ (chưa báo feat) → không hiện dòng nào thêm, không lỗi trang", "Chức năng" not in tn({}) and "Chức năng" not in tn({"feat": "bậy"}) and not errors, errors)
        br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
