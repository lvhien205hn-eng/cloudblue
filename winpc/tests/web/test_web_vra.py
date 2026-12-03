# -*- coding: utf-8 -*-
"""web-3.23 (03/12k) · 🛰 ô "Thay VPS trung chuyển bằng VPS khác (nhập SSH)" trong hộp 🛠 Quản lý máy chủ.
   Chrome thật (Playwright) + Supabase giả + cpapi giả (admin/relay-add, job). Mật khẩu chỉ gửi 1 lần cho cpapi của máy chủ đang mở, ô mật khẩu bị xoá ngay.
   python3 winpc/tests/web/test_web_vra.py [blueroblox-site/index.html]"""
import copy, json, os, re, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_relay as T

HTML = sys.argv[1] if len(sys.argv) > 1 else T.HTML
OK = FAIL = 0
PW = "Mat-Khau#VPS 9z"


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def main():
    html = open(HTML, encoding="utf-8").read()
    T.DB["cloud_nodes"] = copy.deepcopy(T.NODES)
    reqs = []; jobs = {"mode": "ok", "n": 0}
    with sync_playwright() as pw:
        br, page, errors = T.open_admin(pw, html, False)

        def cpapi(r):
            q = r.request; u = q.url
            if "/cpapi/admin/relay-add" in u:
                reqs.append({"url": u, "method": q.method, "body": q.post_data or "", "auth": bool(q.headers.get("authorization"))})
                return r.fulfill(status=200, content_type="application/json", body=json.dumps({"job": "j9"}))
            if "/cpapi/job" in u:
                jobs["n"] += 1
                if jobs["mode"] == "bad": d = {"state": "error", "msg": "VPS từ chối mật khẩu (sai mật khẩu, hoặc VPS không cho root đăng nhập bằng mật khẩu).", "out": "CB_STEP 3/7 Nối SSH tới VPS"}
                elif jobs["n"] < 2: d = {"state": "running", "msg": "4/7 Cài phần trung chuyển lên VPS", "out": "CB_STEP 4/7 Cài phần trung chuyển lên VPS"}
                else: d = {"state": "done", "msg": "VPS mới r3.example.net đã sẵn sàng.", "out": "CB_STEP 7/7 Ghi cấu hình\nCB_DONE VPS mới r3.example.net đã sẵn sàng."}
                return r.fulfill(status=200, content_type="application/json", body=json.dumps(d))
            return r.fulfill(status=204, body="")
        page.route(re.compile(r".*/cpapi/.*"), cpapi)
        page.evaluate("""() => document.querySelector('#cpa-nodes .node[data-node="win55"] [data-nmanage]').click()"""); page.wait_for_timeout(1200)
        say = lambda: page.evaluate("() => { const e = document.getElementById('nmg-say') || document.querySelector('#nmgdlg [role=status]'); return e ? e.innerText : ''; }")
        btn = lambda: page.inner_text("#vra-go")
        ck("hộp Quản lý có mục ➕ Thay VPS trung chuyển (đóng sẵn), đủ ô IP / cổng 22 / root (khoá) / mật khẩu (ẩn chữ) / tên miền; không trùng id với phần khác của trang",
           page.evaluate("() => !!document.getElementById('vra') && !document.getElementById('vra').open") and page.input_value("#vra-port") == "22"
           and page.input_value("#vra-user") == "root" and page.get_attribute("#vra-user", "readonly") is not None and page.get_attribute("#vra-pass", "type") == "password"
           and page.evaluate("() => ['vra','vra-host','vra-port','vra-user','vra-pass','vra-domain','vra-go'].every(i => document.querySelectorAll('#' + i).length === 1)")
           and page.evaluate("() => document.querySelectorAll('[id=rla]').length") == 1)
        page.evaluate("() => { document.getElementById('vra').open = true; }"); page.wait_for_timeout(200)
        ck("mở mục ra thấy đủ ô + nút", page.is_visible("#vra-host") and page.is_visible("#vra-go"))
        page.click("#vra-go"); page.wait_for_timeout(300)
        ck("chưa nhập gì → nhắc nhập IP, KHÔNG gửi gì", reqs == [] and "Cài VPS" in btn())
        page.fill("#vra-host", "khong-phai-ip"); page.fill("#vra-pass", PW); page.click("#vra-go"); page.wait_for_timeout(300)
        ck("IP sai dạng → không gửi", reqs == [])
        page.fill("#vra-host", "203.0.113.10"); page.fill("#vra-pass", ""); page.click("#vra-go"); page.wait_for_timeout(300)
        ck("thiếu mật khẩu → không gửi", reqs == [])
        page.fill("#vra-pass", PW); page.fill("#vra-port", "2222"); page.click("#vra-go"); page.wait_for_timeout(300)
        ck("bấm lần 1 → CHƯA gửi, nút đổi thành lời xác nhận có IP của VPS (không dùng hộp thoại trình duyệt)", reqs == [] and "Bấm lần nữa" in btn() and "203.0.113.10" in btn(), btn())
        page.click("#vra-go"); page.wait_for_timeout(600)
        b = json.loads(reqs[0]["body"]) if reqs else {}
        ck("bấm lần 2 → gửi ĐÚNG 1 lần tới cpapi của máy chủ đang mở (POST admin/relay-add, kèm phiên đăng nhập): IP, cổng, root, mật khẩu, tên miền",
           len(reqs) == 1 and reqs[0]["method"] == "POST" and reqs[0]["auth"] and b == {"host": "203.0.113.10", "port": 2222, "user": "root", "pass": PW, "domain": ""}, reqs and {k: v for k, v in b.items() if k != "pass"})
        ck("… mật khẩu KHÔNG nằm trên địa chỉ gửi; ô mật khẩu bị xoá ngay sau khi gửi; nút khoá trong lúc cài", PW not in reqs[0]["url"] and page.input_value("#vra-pass") == "" and page.is_disabled("#vra-go"))
        page.wait_for_timeout(6500)
        txt = page.inner_text("#nmgdlg") if page.query_selector("#nmgdlg") else page.inner_text("body")
        ck("theo dõi việc tới khi xong → báo ✅ + lời của máy chủ; ô IP được xoá, nút dùng lại được; đọc lại trạng thái VPS (admin_relay_get)",
           "VPS mới r3.example.net đã sẵn sàng" in txt and page.input_value("#vra-host") == "" and not page.is_disabled("#vra-go") and "Cài VPS và chuyển sang dùng" in btn()
           and page.evaluate("() => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_relay_get').length") >= 2, txt[-400:])
        ck("mật khẩu không còn ở đâu trên trang sau khi xong", PW not in page.content())
        jobs["mode"] = "bad"; page.fill("#vra-host", "203.0.113.11"); page.fill("#vra-pass", PW); page.fill("#vra-domain", "VN2.Example.org")
        page.click("#vra-go"); page.wait_for_timeout(300); page.click("#vra-go"); page.wait_for_timeout(4200)
        txt = page.inner_text("#nmgdlg") if page.query_selector("#nmgdlg") else page.inner_text("body")
        b2 = json.loads(reqs[1]["body"]) if len(reqs) > 1 else {}
        ck("máy chủ báo lỗi (sai mật khẩu) → hiện ❌ đúng lời đó, nút dùng lại được, ô mật khẩu đã xoá; tên miền gửi dạng viết thường",
           len(reqs) == 2 and "VPS từ chối mật khẩu" in txt and not page.is_disabled("#vra-go") and page.input_value("#vra-pass") == "" and b2.get("domain") == "vn2.example.org", (len(reqs), txt[-300:]))
        jobs["mode"] = "ok"; jobs["n"] = 5; page.fill("#vra-pass", ""); page.click("#vra-back"); page.wait_for_timeout(300)
        ck("↩ Quay lại VPS trước: bấm lần 1 → chưa gửi, nút đổi thành lời xác nhận", len(reqs) == 2 and "Bấm lần nữa" in page.inner_text("#vra-back"), page.inner_text("#vra-back"))
        page.click("#vra-back"); page.wait_for_timeout(4200)
        txt = page.inner_text("#nmgdlg") if page.query_selector("#nmgdlg") else page.inner_text("body")
        ck("… bấm lần 2 → gửi đúng {back: true} (không IP, không mật khẩu) → báo ✅, 2 nút dùng lại được",
           len(reqs) == 3 and json.loads(reqs[2]["body"]) == {"back": True} and "đã sẵn sàng" in txt and not page.is_disabled("#vra-back") and not page.is_disabled("#vra-go")
           and "↩ Quay lại VPS trước" in page.inner_text("#vra-back"), (len(reqs), txt[-300:]))
        ck("không có lỗi JavaScript trên trang", not errors, errors[:3])
        br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__": main()
