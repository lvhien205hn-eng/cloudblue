# -*- coding: utf-8 -*-
"""web-3.24 (03/12l) · 📦 Admin › 📱 Máy thật — BOX PHONE / NHIỀU MÁY: nút "Kiểm + chuẩn bị mọi máy đang cắm" (cpapi admin/real-check của đúng máy chủ)
   và "➕ Thêm tất cả vào kho" (tự chọn mẫu theo bản Android từng máy). Chrome thật (Playwright) + Supabase giả + cpapi giả.
   python3 winpc/tests/web/test_web_rlk.py [blueroblox-site/index.html]"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_bluereal as R

HTML = sys.argv[1] if len(sys.argv) > 1 else R.HTML
OK = FAIL = 0
SEEN = [{"node": "box1", "serial": s, "model": "BOX", "battery": 80, "state": st, "last_seen": R.iso(-5)} for s, st in
        (("R58M10CCC", "device"), ("R58M10DDD", "unauthorized"), ("BOX0001", "device"), ("BOX0002", "device"), ("BOX0003", "device"), ("BOX0004", "device"))]
DATA = {"R58M10CCC": {"a": "12", "ok": True, "n": 0, "m": "SM-G973F", "ram": 8, "cpu": 8}, "BOX0001": {"a": "10", "ok": True, "n": 0, "m": "BOX-A10", "ram": 4, "cpu": 8},
        "BOX0002": {"a": "15", "ok": True, "n": 0, "m": "BOX-A15", "ram": 6, "cpu": 8}, "BOX0003": {"a": "12", "ok": False, "n": 1, "m": "BOX-A12", "ram": 8, "cpu": 8},
        "R58M10DDD": {"a": None, "ok": False, "n": 1, "m": "", "ram": None, "cpu": None}}
NODES = [{"id": "box1", "name": "Server box 1", "metrics": {"base": "https://box1.cloudblue.vn", "sw": {"win": True, "ver": "03/12l"}}},
         {"id": "win9", "name": "Server 9", "metrics": {"base": "https://phone9.cloudblue.vn", "sw": {"win": True}}}]


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def main():
    html = open(HTML, encoding="utf-8").read(); reqs = []; st = {"n": 0}
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        s = R.Site(br, html, admin=True, path="/admin")

        def cpapi(r):
            q = r.request; u = q.url
            if "/cpapi/admin/real-check" in u:
                reqs.append({"url": u, "method": q.method, "body": json.loads(q.post_data or "{}"), "auth": bool(q.headers.get("authorization"))}); st["n"] = 0
                return r.fulfill(status=200, content_type="application/json", body='{"job":"j1"}')
            if "/cpapi/job" in u:
                st["n"] += 1
                d = ({"state": "running", "msg": "3/5 đã kiểm BOX0002", "done": 3, "total": 5} if st["n"] < 2 else
                     {"state": "done", "msg": "5 máy đang cắm: 3 sẵn sàng · 1 cần làm tay trên máy · 1 chưa nối được — Android 10: 1 máy · Android 12: 2 máy · Android 15: 1 máy",
                      "out": "📱 MÁY THẬT ĐANG CẮM VÀO MÁY CHỦ NÀY\n ✗ BOX0003 …\n ✓ BOX0001 …\nTÓM TẮT: 5 máy", "data": DATA})
                return r.fulfill(status=200, content_type="application/json", body=json.dumps(d))
            return r.fulfill(status=204, body="")
        s.page.route(re.compile(r".*/cpapi/.*"), cpapi)
        s.js("(a) => { window.__FAKE.db.cloud_nodes = a[0]; window.__RL.adm.seen = a[1]; }", [NODES, SEEN])
        s.js("() => document.querySelector('#adm-tabs button[data-tab=\"real\"]').click()"); s.page.wait_for_timeout(1200)

        print("1. thanh công cụ")
        opts = s.js("() => [...document.querySelectorAll('#rlk-node option')].map(o => o.value + '|' + o.textContent)")
        ck("mục 'Máy đang cắm (6)' có: chọn máy chủ (máy chủ đang cắm máy thật đứng đầu, kèm số máy) · 🛠 Kiểm + chuẩn bị · 🔎 Chỉ kiểm · ➕ Thêm tất cả vào kho (5 máy đã nối)",
           opts and opts[0] == "box1|Server box 1 · 6 máy" and any(o.startswith("win9|") for o in opts) and s.page.is_visible("#rlk-fix") and s.page.is_visible("#rlk-chk")
           and "(5)" in s.page.inner_text("#rlk-all") and "(6)" in (s.txt("#rla") or ""), opts)
        s.page.click("#rlk-all"); s.page.wait_for_timeout(300)
        ck("chưa kiểm mà bấm Thêm tất cả ở chế độ 'tự chọn mẫu' → không thêm gì, nói rõ phải kiểm trước", s.js("() => window.__RL.dsave.length") == 0)

        print("2. kiểm máy đang cắm")
        s.page.click("#rlk-chk"); s.page.wait_for_timeout(700)
        ck("🔎 Chỉ kiểm → POST admin/real-check tới ĐÚNG máy chủ đã chọn, thân {fix: false}, kèm phiên đăng nhập; nút khoá trong lúc chạy",
           len(reqs) == 1 and reqs[0]["url"].startswith("https://box1.cloudblue.vn/cpapi/admin/real-check") and reqs[0]["method"] == "POST" and reqs[0]["body"] == {"fix": False}
           and reqs[0]["auth"] and s.page.is_disabled("#rlk-fix") and s.page.is_disabled("#rlk-all"), reqs)
        s.page.wait_for_timeout(5200)
        pane = s.txt("#rla") or ""
        ck("xong: dòng trạng thái ✅ + tóm tắt của máy chủ (đếm theo Android 10 / 12 / 15) · khung kết quả hiện bản in · nút dùng lại được",
           "✅ 5 máy đang cắm: 3 sẵn sàng" in s.page.inner_text("#rlk-st") and "Android 15: 1 máy" in s.page.inner_text("#rlk-st") and s.page.is_visible("#rlk-out")
           and "TÓM TẮT: 5 máy" in s.page.inner_text("#rlk-out") and not s.page.is_disabled("#rlk-fix"), s.page.inner_text("#rlk-st"))
        row = lambda sr: s.txt('[data-rlseen="box1|%s"]' % sr) or ""
        ck("từng dòng máy đang cắm hiện bản Android + RAM + sẵn sàng / còn việc phải làm (giữ nguyên sau khi trang vẽ lại)",
           "Android 12" in row("R58M10CCC") and "8 GB" in row("R58M10CCC") and "✓ sẵn sàng" in row("R58M10CCC") and "Android 15" in row("BOX0002")
           and "✗ còn 1 việc" in row("BOX0003") and "Android" not in row("BOX0004"), (row("R58M10CCC"), row("BOX0003")))
        s.page.click("#rlk-fix"); s.page.wait_for_timeout(5600)
        ck("🛠 Kiểm + chuẩn bị → thân {fix: true}", len(reqs) == 2 and reqs[1]["body"] == {"fix": True})

        print("3. thêm TẤT CẢ vào kho")
        s.page.click("#rlk-all"); s.page.wait_for_timeout(300)
        ck("bấm lần 1 → chưa thêm, nút đổi thành 'Bấm lần nữa để thêm 2 máy vào kho' + nói rõ máy bị bỏ qua và vì sao (không dùng hộp thoại trình duyệt)",
           s.js("() => window.__RL.dsave.length") == 0 and "Bấm lần nữa để thêm 2 máy" in s.page.inner_text("#rlk-all")
           and all(x in s.page.inner_text("#rlk-st") for x in ("1 máy còn việc phải làm tay", "1 máy chưa kiểm", "1 máy Android 15 chưa có mẫu")), s.page.inner_text("#rlk-st"))
        s.page.click("#rlk-all"); s.page.wait_for_timeout(900)
        sv = s.js("() => window.__RL.dsave")
        ck("bấm lần 2 → thêm đúng 2 máy: máy Android 12 → mẫu Galaxy S10 (Android 12), máy Android 10 → mẫu Galaxy S9 (Android 10); đúng máy chủ + số máy, trạng thái Sẵn sàng",
           [(x["serial"], x["model_id"], x["node"], x["status"]) for x in sv] == [("R58M10CCC", "s10", "box1", "ready"), ("BOX0001", "s9", "box1", "ready")], sv)
        ck("tên tự đặt = tên mẫu + số thứ tự kế tiếp (không trùng số máy đã có trong kho)",
           sv and re.fullmatch(r"Galaxy S10 #\d{2}", sv[0]["label"]) and int(sv[0]["label"][-2:]) >= 3 and re.fullmatch(r"Galaxy S9 #\d{2}", sv[1]["label"]), [x["label"] for x in sv])
        ck("xong: báo đã thêm 2 máy + nhắc máy bị bỏ qua; máy chưa cho phép / máy còn việc không bị thêm", "✅ Đã thêm 2 máy vào kho" in s.page.inner_text("#rlk-st")
           and not any(x["serial"] in ("R58M10DDD", "BOX0003", "BOX0002", "BOX0004") for x in sv), s.page.inner_text("#rlk-st"))
        s.js("() => { window.__RL.dsave.length = 0; }")
        s.page.select_option("#rlk-model", "s10"); s.page.wait_for_timeout(200)
        s.page.click("#rlk-all"); s.page.wait_for_timeout(300); s.page.click("#rlk-all"); s.page.wait_for_timeout(1200)
        sv2 = s.js("() => window.__RL.dsave")
        ck("chọn 1 mẫu cụ thể → mọi máy đã nối (kể cả máy chưa kiểm) vào mẫu đó, trừ máy còn việc phải làm; số thứ tự tăng dần không trùng",
           [x["serial"] for x in sv2] == ["R58M10CCC", "BOX0001", "BOX0002", "BOX0004"] and all(x["model_id"] == "s10" for x in sv2) and len({x["label"] for x in sv2}) == 4, sv2)
        ck("không lỗi trang, không hộp thoại trình duyệt", not s.errors, s.errors[:3])
        s.ctx.close(); br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__": main()
