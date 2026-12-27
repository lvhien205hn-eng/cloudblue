# -*- coding: utf-8 -*-
"""Kiểm thử #82 phần 2 (WEB) — trạng thái UPnP (metrics.px.upnp) trong pxBlock + nhãn #pxa-port:
   - 4 trường hợp a–d (mở cổng OK / CGNAT / 2 lớp NAT / chưa mở + hướng dẫn sửa tay): đúng chữ + đúng màu + summary ✓/✗.
   - Máy chủ cũ không có upnp → không hiện gì thêm (không có « 🌍 »).
   - Escape XSS trong dev / err / ext / to và chống lỗi khi t không hợp lệ.
   - Song ngữ tiếng Anh (br_lang=en) + nhãn #pxa-port (cả VI và EN).
   - Chỉ dùng IP tài liệu (203.0.113.x, 100.64.x, 192.168.77.x); không gọi ra ngoài.
   python winpc/tests/web/test_web_px_upnp.py [blueroblox-site/index.html]"""
import copy
import os
import sys
import time
import types
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
_VM = os.path.join(HERE, "test_web_vm.py")
_src = open(_VM, encoding="utf-8").read()
T = types.ModuleType("test_web_vm_lib")
T.__file__ = _VM
exec(compile(_src[:_src.index("\ndef main():")], _VM, "exec"), T.__dict__)

HTML = sys.argv[1] if len(sys.argv) > 1 else T.HTML
OK = FAIL = 0


def find_chrome():
    cands = [
        os.environ.get("CHROME_PATH") or "",
        os.environ.get("CHROME") or "",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def make_px_host(hid, name, upnp=None, pub4="203.0.113.50", host_ip="192.168.77.10", port=8899):
    base = copy.deepcopy(T.adm_state()["hosts"][0])
    base["id"] = hid
    base["name"] = name
    base["pub_ip"] = pub4
    base["info"]["lan_ip"] = host_ip
    base["info"]["ver"] = "27/12b"
    px = {
        "ok": True,
        "host": host_ip,
        "port": port,
        "v6": "2001:db8:5:77::/64",
        "pub4": pub4,
        "ppp": {"acct": False, "want": 0, "up": 0},
        "s": [["s001", "pass1234", "a1", "", 0, ""]],
    }
    if upnp is not None:
        px["upnp"] = upnp
    base["metrics"] = {
        "cpu": 10,
        "ram_used_mb": 16384,
        "running": 2,
        "tpl": ["tpl-win10ltsc"],
        "ver": "27/12b",
        "px": px,
    }
    return base


def open_hosts(br, html, hosts, lang="vi"):
    adm = T.adm_state()
    adm["hosts"] = hosts
    s = T.Site(br, html, True, T.vm_data(adm=adm), path="/admin", vp=(1600, 1000))
    if lang == "en":
        s.js("() => { try { localStorage.setItem('br_lang', 'en'); } catch (e) {} LANG = 'en'; }")
    T.admin_open(s)
    return s


def inspect_px(s, hid):
    return s.js("""id => {
      const card = document.querySelector('[data-vmhost="' + id + '"]');
      if (!card) return null;
      const det = card.querySelector('details.vma-px');
      if (!det) return null;
      det.open = true;
      const sum = det.querySelector('summary');
      const sumSpans = [...sum.querySelectorAll('span')].map(sp => ({
        text: sp.innerText.replace(/\\s+/g, ' ').trim(),
        style: sp.getAttribute('style') || '',
        color: getComputedStyle(sp).color
      }));
      const firstHint = det.querySelector(':scope > .hint');
      const probe = v => {
        const d = document.createElement('span');
        d.style.color = v;
        document.body.appendChild(d);
        const c = getComputedStyle(d).color;
        d.remove();
        return c;
      };
      return {
        fullText: det.innerText.replace(/\\s+/g, ' ').trim(),
        sumText: sum.innerText.replace(/\\s+/g, ' ').trim(),
        sumSpans,
        firstHintText: firstHint ? firstHint.innerText.replace(/\\s+/g, ' ').trim() : '',
        firstHintHtml: firstHint ? firstHint.innerHTML : '',
        firstHintStyle: firstHint ? (firstHint.getAttribute('style') || '') : '',
        firstHintColor: firstHint ? getComputedStyle(firstHint).color : '',
        hasImg: !!det.querySelector('img'),
        okRgb: probe('var(--ok)'),
        goldRgb: probe('var(--gold-hi)'),
        badRgb: probe('var(--bad)'),
        xss: !!window.__xss
      };
    }""", hid)


def main():
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()
    launch_kw = {"args": ["--no-sandbox"]}
    if chrome:
        launch_kw["executable_path"] = chrome

    print("1. Kiểm tĩnh index.html")
    ck("index.html có đủ thông điệp UPnP 4 trường hợp + nhãn #pxa-port mới",
       all(k in html for k in [
           "Khách ngoài Internet nối được",
           "CGNAT — modem nhận IP",
           "Modem này đứng sau 1 bộ định tuyến khác",
           "Khách ngoài Internet CHƯA nối được",
           "NAT / Port Forwarding",
           "Cổng ngoài (modem chuyển về máy chủ cổng 8899 — máy chủ cbhost 27/12b tự mở bằng UPnP nếu modem cho)",
       ]))

    with sync_playwright() as pw:
        br = pw.chromium.launch(**launch_kw)
        now_s = int(time.time())

        print("2. 4 trường hợp a–d (tiếng Việt): đúng chữ + đúng màu + summary ✓/✗")
        h_a = make_px_host(
            "77777777-7777-4777-8777-777777777701", "pve-upnp-ok",
            upnp={"ok": True, "ext": "203.0.113.50", "port": 8899, "to": "192.168.77.10:8899",
                  "dev": "FPT-IGD-Test", "cgn": False, "nat2": False, "lease": 3600, "t": now_s - 300, "err": ""},
        )
        h_b = make_px_host(
            "77777777-7777-4777-8777-777777777702", "pve-upnp-cgn",
            upnp={"ok": False, "ext": "100.64.12.34", "port": 8899, "to": "192.168.77.10:8899",
                  "dev": "FPT-IGD-Test", "cgn": True, "nat2": False, "lease": 0, "t": now_s - 120, "err": "cgnat"},
        )
        h_c = make_px_host(
            "77777777-7777-4777-8777-777777777703", "pve-upnp-nat2",
            pub4="203.0.113.99",
            upnp={"ok": True, "ext": "192.168.77.1", "port": 18899, "to": "192.168.77.10:8899",
                  "dev": "Router-Layer2", "cgn": False, "nat2": True, "lease": 3600, "t": now_s - 60, "err": ""},
        )
        h_d = make_px_host(
            "77777777-7777-4777-8777-777777777704", "pve-upnp-fail",
            host_ip="192.168.77.20", port=8899,
            upnp={"ok": False, "ext": "", "port": 18899, "to": "", "dev": "",
                  "cgn": False, "nat2": False, "lease": 0, "t": now_s - 60, "err": "không tìm thấy modem UPnP"},
        )
        h_d_def = make_px_host(
            "77777777-7777-4777-8777-777777777705", "pve-upnp-fail-def",
            host_ip="192.168.77.21", port=8899,
            upnp={"ok": False, "ext": "", "port": 0, "to": "", "dev": "",
                  "cgn": False, "nat2": False, "lease": 0, "t": 0, "err": "UPnP bị tắt"},
        )
        s = open_hosts(br, html, [h_a, h_b, h_c, h_d, h_d_def])

        ca = inspect_px(s, h_a["id"])
        sa = next((x for x in ca["sumSpans"] if "🌍" in x["text"]), None)
        ck("a) UPnP OK: summary xanh '🌍 Internet: ✓ mở' + hint xanh đủ modem/cổng/đích/IP ngoài/thời gian",
           sa is not None and "🌍 Internet: ✓ mở" in sa["text"] and "var(--ok)" in sa["style"] and sa["color"] == ca["okRgb"]
           and "var(--ok)" in ca["firstHintStyle"] and ca["firstHintColor"] == ca["okRgb"]
           and "🌍 Khách ngoài Internet nối được: modem FPT-IGD-Test đã tự mở cổng 8899 → 192.168.77.10:8899 (UPnP, tự làm mới 20 phút / lần) · IP ngoài 203.0.113.50" in ca["firstHintText"]
           and any(f"{m} phút trước" in ca["firstHintText"] for m in (4, 5, 6)),
           (sa, ca["firstHintText"], ca["firstHintStyle"]))

        cb = inspect_px(s, h_b["id"])
        sb = next((x for x in cb["sumSpans"] if "🌍" in x["text"]), None)
        ck("b) CGNAT: summary vàng '🌍 ✗ chưa mở' + hint đỏ CGNAT + IP 100.64.12.34 + hướng dẫn gọi FPT",
           sb is not None and "🌍 ✗ chưa mở" in sb["text"] and "var(--gold-hi)" in sb["style"] and sb["color"] == cb["goldRgb"]
           and "var(--bad)" in cb["firstHintStyle"] and cb["firstHintColor"] == cb["badRgb"]
           and "🌍 Nhà mạng đang dùng IP chung nhiều nhà (CGNAT — modem nhận IP 100.64.12.34)" in cb["firstHintText"]
           and "mở cổng trên modem cũng KHÔNG vào được từ Internet" in cb["firstHintText"]
           and "Gọi tổng đài FPT xin « IP công khai »" in cb["firstHintText"],
           (sb, cb["firstHintText"], cb["firstHintStyle"]))

        cc = inspect_px(s, h_c["id"])
        sc = next((x for x in cc["sumSpans"] if "🌍" in x["text"]), None)
        ck("c) 2 lớp NAT (nat2): summary vàng '🌍 ✗ chưa mở' + hint vàng IP modem 192.168.77.1 khác IP công khai 203.0.113.99 + TCP 18899",
           sc is not None and "🌍 ✗ chưa mở" in sc["text"] and "var(--gold-hi)" in sc["style"] and sc["color"] == cc["goldRgb"]
           and "var(--gold-hi)" in cc["firstHintStyle"] and cc["firstHintColor"] == cc["goldRgb"]
           and "🌍 Modem này đứng sau 1 bộ định tuyến khác (IP ngoài modem 192.168.77.1 khác IP công khai 203.0.113.99) → phải chuyển cổng TCP 18899 ở bộ định tuyến ngoài cùng về modem này." in cc["firstHintText"],
           (sc, cc["firstHintText"], cc["firstHintStyle"]))

        cd = inspect_px(s, h_d["id"])
        sd = next((x for x in cd["sumSpans"] if "🌍" in x["text"]), None)
        ck("d) Chưa mở (!ok): summary vàng '🌍 ✗ chưa mở' + hint vàng lỗi + hướng dẫn NAT/Port Forwarding (cổng ngoài 18899 → 192.168.77.20 · cổng trong 8899)",
           sd is not None and "🌍 ✗ chưa mở" in sd["text"] and "var(--gold-hi)" in sd["style"] and sd["color"] == cd["goldRgb"]
           and "var(--gold-hi)" in cd["firstHintStyle"] and cd["firstHintColor"] == cd["goldRgb"]
           and "🌍 Khách ngoài Internet CHƯA nối được: không tìm thấy modem UPnP" in cd["firstHintText"]
           and "<br>" in cd["firstHintHtml"]
           and "NAT / Port Forwarding (Chuyển tiếp cổng)" in cd["firstHintText"]
           and "TCP · cổng ngoài 18899 → IP trong 192.168.77.20 · cổng trong 8899" in cd["firstHintText"]
           and "Hoặc bật UPnP trong modem" in cd["firstHintText"],
           (sd, cd["firstHintText"], cd["firstHintStyle"]))

        cd2 = inspect_px(s, h_d_def["id"])
        ck("d2) Chưa mở khi upnp.port = 0 → cổng ngoài rơi về p.port (8899)",
           "TCP · cổng ngoài 8899 → IP trong 192.168.77.21 · cổng trong 8899" in cd2["firstHintText"],
           cd2["firstHintText"])

        ck("không lỗi JS (mục 2)", not s.errors, s.errors)
        s.close()

        print("3. Máy chủ cũ không có upnp + chống XSS trong dev / err / ext / to + t lỗi")
        h_old = make_px_host("88888888-8888-4888-8888-888888888801", "pve-old", upnp=None)
        h_xss_a = make_px_host(
            "88888888-8888-4888-8888-888888888802", "pve-xss-a",
            upnp={"ok": True, "ext": "<img src=x onerror=window.__xss=1>203.0.113.55", "port": 8899,
                  "to": "<b>192.168.77.10:8899</b>", "dev": "<img src=x onerror=window.__xss=2>",
                  "cgn": False, "nat2": False, "lease": 3600, "t": 1e30, "err": ""},
        )
        h_xss_d = make_px_host(
            "88888888-8888-4888-8888-888888888803", "pve-xss-d",
            upnp={"ok": False, "ext": "", "port": 0, "to": "", "dev": "",
                  "cgn": False, "nat2": False, "lease": 0, "t": -5, "err": "<img src=x onerror=window.__xss=3>"},
        )
        s = open_hosts(br, html, [h_old, h_xss_a, h_xss_d])

        co = inspect_px(s, h_old["id"])
        ck("máy chủ cũ không có upnp → không có chữ '🌍', giữ nguyên gợi ý ban đầu",
           "🌍" not in co["fullText"] and "🌍" not in co["sumText"] and "Dán 1 dòng vào" in co["firstHintText"],
           (co["sumText"], co["firstHintText"]))

        cxa = inspect_px(s, h_xss_a["id"])
        cxd = inspect_px(s, h_xss_d["id"])
        ck("XSS trong dev / ext / to (trường hợp a) + t=1e30: bị escape, không có thẻ <img>, không chạy mã, không lỗi JS",
           not cxa["xss"] and not cxa["hasImg"]
           and "<img src=x onerror=window.__xss=2>" in cxa["firstHintText"]
           and "<img src=x onerror=window.__xss=1>203.0.113.55" in cxa["firstHintText"]
           and "<b>192.168.77.10:8899</b>" in cxa["firstHintText"],
           (cxa["xss"], cxa["hasImg"], cxa["firstHintText"]))
        ck("XSS trong err (trường hợp d): bị escape, không có thẻ <img>, không chạy mã",
           not cxd["xss"] and not cxd["hasImg"]
           and "<img src=x onerror=window.__xss=3>" in cxd["firstHintText"],
           (cxd["xss"], cxd["hasImg"], cxd["firstHintText"]))
        ck("không lỗi JS (mục 3)", not s.errors, s.errors)
        s.close()

        print("4. Song ngữ tiếng Anh (LANG = 'en') — đủ 4 trường hợp a–d")
        s = open_hosts(br, html, [h_a, h_b, h_c, h_d], lang="en")
        ea = inspect_px(s, h_a["id"])
        eb = inspect_px(s, h_b["id"])
        ec = inspect_px(s, h_c["id"])
        ed = inspect_px(s, h_d["id"])
        ck("tiếng Anh a): summary '🌍 Internet: ✓ open' + 'Reachable from the Internet: modem FPT-IGD-Test auto-opened port 8899 → 192.168.77.10:8899'",
           "🌍 Internet: ✓ open" in ea["sumText"]
           and "Reachable from the Internet: modem FPT-IGD-Test auto-opened port 8899 → 192.168.77.10:8899" in ea["firstHintText"]
           and "external IP 203.0.113.50" in ea["firstHintText"],
           (ea["sumText"], ea["firstHintText"]))
        ck("tiếng Anh b): summary '🌍 ✗ closed' + CGNAT 100.64.12.34",
           "🌍 ✗ closed" in eb["sumText"]
           and "CGNAT — modem got IP 100.64.12.34" in eb["firstHintText"]
           and "NOT be reachable from the Internet" in eb["firstHintText"],
           (eb["sumText"], eb["firstHintText"]))
        ck("tiếng Anh c): summary '🌍 ✗ closed' + behind another router 192.168.77.1 / 203.0.113.99 / TCP port 18899",
           "🌍 ✗ closed" in ec["sumText"]
           and "behind another router" in ec["firstHintText"]
           and "192.168.77.1" in ec["firstHintText"]
           and "203.0.113.99" in ec["firstHintText"]
           and "TCP port 18899" in ec["firstHintText"],
           (ec["sumText"], ec["firstHintText"]))
        ck("tiếng Anh d): summary '🌍 ✗ closed' + Not reachable from the Internet yet + One-time fix",
           "🌍 ✗ closed" in ed["sumText"]
           and "Not reachable from the Internet yet: không tìm thấy modem UPnP" in ed["firstHintText"]
           and "One-time fix:" in ed["firstHintText"]
           and "external port 18899 → internal IP 192.168.77.20 · internal port 8899" in ed["firstHintText"],
           (ed["sumText"], ed["firstHintText"]))
        ck("không lỗi JS (mục 4)", not s.errors, s.errors)
        s.close()

        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
