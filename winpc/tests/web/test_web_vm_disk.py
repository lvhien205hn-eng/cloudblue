# -*- coding: utf-8 -*-
"""Kiểm thử #81 phần 1 (WEB) — thẻ máy chủ trong Quản trị › VPS ảo hoá:
   - Có metrics.disk (dkOk): « Ổ đã hứa cho khách … / tối đa … GB » + dòng 💾 Ổ thật đã ghi / 85 % / còn R GB.
   - Ngưỡng màu R=50 (thường) · R=20 (var(--gold-hi)) · R=5 (var(--bad)) · P=85 (đỏ + ĐANG HẾT HÀNG vì ổ) · P=93 (đỏ + dòng ⚠️ Ổ thin sắp đầy).
   - Có metrics.dk2: cơ cấu ổ (mục = 0 ẩn trừ VPS, mo > 0 tô var(--gold-hi), khac > 0 hiện máy ảo khác).
   - Có metrics.trim.at: « 🧹 Dọn ổ (TRIM) gần nhất: … · ok/n máy · trả lại gb GB » (at = giây unix).
   - Máy cũ không có disk / dk2 / trim: giữ nguyên « Ổ đã bán … / capD » + cảnh báo dkLow; không lỗi JS / XSS.
   - Song ngữ tiếng Anh (br_lang=en).
   Playwright + Supabase giả (dùng lại Site / vm_data / admin_open của test_web_vm.py); không gọi ra ngoài.
   python winpc/tests/web/test_web_vm_disk.py [blueroblox-site/index.html]"""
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


def make_host(hid, name, disk_gb=400, used_disk=120, status="ready", metrics=None):
    base = copy.deepcopy(T.adm_state()["hosts"][0])
    base["id"] = hid
    base["name"] = name
    base["status"] = status
    base["info"]["disk_gb"] = disk_gb
    base["used"]["disk_gb"] = used_disk
    base["metrics"] = {"cpu": 15, "ram_used_mb": 32768, "running": 8, "tpl": ["tpl-win10ltsc"], "ver": "27/12a"}
    if metrics:
        base["metrics"].update(metrics)
    return base


def open_hosts(br, html, hosts, lang="vi"):
    adm = T.adm_state()
    adm["hosts"] = hosts
    s = T.Site(br, html, True, T.vm_data(adm=adm), path="/admin", vp=(1600, 1000))
    if lang == "en":
        s.js("() => { try { localStorage.setItem('br_lang', 'en'); } catch (e) {} LANG = 'en'; }")
    T.admin_open(s)
    return s


def inspect_card(s, hid):
    return s.js("""id => {
      const card = document.querySelector('[data-vmhost="' + id + '"]');
      if (!card) return null;
      const lines = [...card.querySelectorAll('.vma-kv')].map(kv => {
        const sp = kv.querySelector('span');
        return {
          text: kv.innerText.replace(/\\s+/g, ' ').trim(),
          spanStyle: sp ? (sp.getAttribute('style') || '') : '',
          spanColor: sp ? getComputedStyle(sp).color : '',
          html: kv.innerHTML
        };
      });
      const moEl = [...card.querySelectorAll('.vma-kv span span')].find(x => /ổ mồ côi|orphan disks/i.test(x.textContent || ''));
      const rootStyle = getComputedStyle(document.documentElement);
      const probe = v => {
        const d = document.createElement('span');
        d.style.color = v;
        document.body.appendChild(d);
        const c = getComputedStyle(d).color;
        d.remove();
        return c;
      };
      return {
        text: card.innerText.replace(/\\s+/g, ' ').trim(),
        lines,
        moStyle: moEl ? (moEl.getAttribute('style') || '') : '',
        moColor: moEl ? getComputedStyle(moEl).color : '',
        goldRgb: probe('var(--gold-hi)'),
        badRgb: probe('var(--bad)'),
        mutedRgb: probe('var(--muted)'),
        rootGold: rootStyle.getPropertyValue('--gold-hi').trim(),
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
    ck("index.html có đủ nhãn mới (Ổ đã hứa cho khách, Ổ thật đã ghi, ĐANG HẾT HÀNG vì ổ, Ổ thin sắp đầy, Dọn ổ (TRIM) gần nhất)",
       all(k in html for k in [
           "Ổ đã hứa cho khách",
           "Ổ thật đã ghi",
           "ĐANG HẾT HÀNG vì ổ",
           "Ổ thin sắp đầy",
           "Dọn ổ (TRIM) gần nhất",
           "nhân bản liên kết",
           "ổ mồ côi",
           "siêu dữ liệu ổ thin",
           "ổ ISO còn trống",
       ]))

    with sync_playwright() as pw:
        br = pw.chromium.launch(**launch_kw)

        print("2. Máy mới (disk + dk2 + trim): hiện đủ 4 dòng đúng số + ẩn mục = 0 (trừ VPS)")
        now_s = int(time.time())
        h_full = make_host(
            "33333333-3333-4333-8333-333333333301", "pve-new", disk_gb=349, used_disk=680,
            metrics={
                "disk": {"t": 348.8, "u": 278.0},
                "dk2": {"tpl": 28.5, "cu": 12.0, "vps": 210.4, "mau": 9.5, "khac": 4.2, "mo": 3.5, "nv": 20, "nl": 6, "mp": 14.2, "isf": 42.8},
                "trim": {"at": now_s - 300, "n": 20, "ok": 18, "gb": 11.4},
            },
        )
        h_zero = make_host(
            "33333333-3333-4333-8333-333333333302", "pve-zero", disk_gb=500, used_disk=200,
            metrics={
                "disk": {"t": 500, "u": 120},
                "dk2": {"tpl": 0, "cu": 0, "vps": 95.5, "mau": 0, "khac": 0, "mo": 0, "nv": 5, "nl": 0, "mp": 0, "isf": 0},
            },
        )
        s = open_hosts(br, html, [h_full, h_zero])
        c1 = inspect_card(s, h_full["id"])
        c2 = inspect_card(s, h_zero["id"])
        dk_line = next((x for x in c1["lines"] if "💾" in x["text"]), None)
        dk2_line = next((x for x in c1["lines"] if "Máy mẫu 28.5 GB" in x["text"]), None)
        trim_line = next((x for x in c1["lines"] if "🧹" in x["text"]), None)
        ck("dòng 1: 'Ổ đã hứa cho khách 680 / tối đa 1046 GB' (không hiện 'Ổ đã bán')",
           "Ổ đã hứa cho khách 680 / tối đa 1046 GB" in c1["text"] and "Ổ đã bán" not in c1["text"], c1["text"])
        ck("dòng 2: '💾 Ổ thật đã ghi 278 / 349 GB (80 %) · web ngừng bán VPS mới khi chạm 85 % (296 GB) → còn 18 GB' màu vàng (R=18)",
           dk_line is not None
           and "Ổ thật đã ghi 278 / 349 GB (80 %) · web ngừng bán VPS mới khi chạm 85 % (296 GB) → còn 18 GB" in dk_line["text"]
           and "var(--gold-hi)" in dk_line["spanStyle"]
           and dk_line["spanColor"] == c1["goldRgb"]
           and "ĐANG HẾT HÀNG vì ổ" not in dk_line["text"], dk_line)
        ck("dòng 3 (dk2): đủ Máy mẫu · dự phòng/cũ · VPS (máy, nhân bản liên kết) · đang dựng mẫu · máy ảo khác · ổ mồ côi (vàng) · siêu dữ liệu · ổ ISO còn trống",
           dk2_line is not None
           and "Máy mẫu 28.5 GB (dự phòng/cũ 12 GB)" in dk2_line["text"]
           and "VPS 210.4 GB (20 máy, 6 nhân bản liên kết)" in dk2_line["text"]
           and "đang dựng mẫu 9.5 GB" in dk2_line["text"]
           and "máy ảo khác 4.2 GB" in dk2_line["text"]
           and "ổ mồ côi 3.5 GB" in dk2_line["text"]
           and "siêu dữ liệu ổ thin 14.2 %" in dk2_line["text"]
           and "ổ ISO còn trống 42.8 GB" in dk2_line["text"]
           and "var(--gold-hi)" in c1["moStyle"] and c1["moColor"] == c1["goldRgb"], (dk2_line, c1["moStyle"], c1["moColor"]))
        ck("dòng 4 (trim): '🧹 Dọn ổ (TRIM) gần nhất: 5 phút trước · 18/20 máy · trả lại 11.4 GB'",
           trim_line is not None
           and "Dọn ổ (TRIM) gần nhất:" in trim_line["text"]
           and any(f"{m} phút trước" in trim_line["text"] for m in (4, 5, 6))
           and "18/20 máy · trả lại 11.4 GB" in trim_line["text"], trim_line)
        c2_dk2 = next((x for x in c2["lines"] if "VPS 95.5 GB" in x["text"]), None)
        ck("dk2 mục = 0 bị ẩn (trừ VPS): chỉ hiện 'VPS 95.5 GB (5 máy)', không hiện Máy mẫu/mồ côi/ISO/TRIM",
           c2_dk2 is not None
           and c2_dk2["text"] == "VPS 95.5 GB (5 máy)"
           and "🧹" not in c2["text"], (c2_dk2, c2["text"]))
        ck("không lỗi JS (mục 2)", not s.errors, s.errors)
        s.close()

        print("3. Ngưỡng màu: R=50 (thường) · R=20 (vàng) · R=5 (đỏ) · P=85 (đỏ + HẾT HÀNG) · P=93 (đỏ + ⚠️ Ổ thin sắp đầy)")
        # T=400 → L=floor(400*0.85)=340
        h_r50 = make_host("44444444-4444-4444-8444-444444444401", "h-r50", 400, 300, metrics={"disk": {"t": 400, "u": 290}})   # P=73, R=50
        h_r20 = make_host("44444444-4444-4444-8444-444444444402", "h-r20", 400, 300, metrics={"disk": {"t": 400, "u": 320}})   # P=80, R=20
        h_r05 = make_host("44444444-4444-4444-8444-444444444403", "h-r05", 400, 300, metrics={"disk": {"t": 400, "u": 335}})   # P=84, R=5
        h_p85 = make_host("44444444-4444-4444-8444-444444444404", "h-p85", 400, 300, metrics={"disk": {"t": 400, "u": 340}})   # P=85, R=0
        h_p93 = make_host("44444444-4444-4444-8444-444444444405", "h-p93", 400, 300, metrics={"disk": {"t": 400, "u": 372}})   # P=93, R=0
        s = open_hosts(br, html, [h_r50, h_r20, h_r05, h_p85, h_p93])
        for label, h, expect_r, expect_p, expect_col, expect_oos, expect_crit in [
            ("R=50 → màu bình thường", h_r50, 50, 73, "", False, False),
            ("R=20 → màu var(--gold-hi)", h_r20, 20, 80, "var(--gold-hi)", False, False),
            ("R=5  → màu var(--bad), chưa HẾT HÀNG (P=84 < 85)", h_r05, 5, 84, "var(--bad)", False, False),
            ("P=85 → màu var(--bad) + '— ĐANG HẾT HÀNG vì ổ', chưa cảnh báo 92%", h_p85, 0, 85, "var(--bad)", True, False),
            ("P=93 → màu var(--bad) + '— ĐANG HẾT HÀNG vì ổ' + dòng đỏ '⚠️ Ổ thin sắp đầy'", h_p93, 0, 93, "var(--bad)", True, True),
        ]:
            c = inspect_card(s, h["id"])
            ln = next((x for x in c["lines"] if "💾" in x["text"]), None)
            crit = next((x for x in c["lines"] if "Ổ thin sắp đầy" in x["text"]), None)
            col_ok = (ln["spanStyle"] == "" and ln["spanColor"] == c["mutedRgb"]) if not expect_col else (
                expect_col in ln["spanStyle"] and ln["spanColor"] == (c["goldRgb"] if "gold" in expect_col else c["badRgb"])
            )
            oos_ok = ("— ĐANG HẾT HÀNG vì ổ" in ln["text"]) == expect_oos
            crit_ok = (
                crit is not None
                and "⚠️ Ổ thin sắp đầy — VPS có thể treo khi ổ đầy 100 %: xoá VPS hết hạn / máy mẫu dự phòng (tên …-cu)" in crit["text"]
                and "var(--bad)" in crit["spanStyle"]
                and crit["spanColor"] == c["badRgb"]
            ) if expect_crit else (crit is None)
            ck(label,
               ln is not None
               and f"({expect_p} %)" in ln["text"]
               and f"→ còn {expect_r} GB" in ln["text"]
               and col_ok and oos_ok and crit_ok,
               {"line": ln, "crit": crit, "gold": c["goldRgb"], "bad": c["badRgb"], "muted": c["mutedRgb"]})
        ck("không lỗi JS (mục 3)", not s.errors, s.errors)
        s.close()

        print("4. Máy cũ không có disk / dk2 / trim (giữ Ổ đã bán + dkLow) + chống XSS / dữ liệu lỗi")
        h_old = make_host("55555555-5555-4555-8555-555555555501", "pve-old", disk_gb=1800, used_disk=60)
        h_old_low = make_host("55555555-5555-4555-8555-555555555502", "pve-old-low", disk_gb=1800, used_disk=2690)
        h_bad = make_host(
            "55555555-5555-4555-8555-555555555503", "pve-xss", disk_gb=500, used_disk=40,
            metrics={
                "disk": {"t": 500, "u": "<img src=x onerror=window.__xss=1>"},
                "dk2": {"tpl": "<script>window.__xss=1</script>", "vps": 10, "nv": 1},
                "trim": {"at": 1e30, "ok": "<b>1</b>", "n": 2, "gb": "bad"},
            },
        )
        s = open_hosts(br, html, [h_old, h_old_low, h_bad])
        co1 = inspect_card(s, h_old["id"])
        co2 = inspect_card(s, h_old_low["id"])
        co3 = inspect_card(s, h_bad["id"])
        ck("máy cũ bình thường: giữ nguyên 'Ổ đã bán 60 / 2700 GB', không có dòng mới",
           "Ổ đã bán 60 / 2700 GB" in co1["text"]
           and "Ổ đã hứa cho khách" not in co1["text"]
           and "💾 Ổ thật đã ghi" not in co1["text"]
           and "🧹" not in co1["text"]
           and "khách thấy HẾT HÀNG" not in co1["text"], co1["text"])
        ck("máy cũ chạm capD (dkLow): giữ nguyên 'Ổ đã bán 2690 / 2700 GB' + cảnh báo dkLow",
           "Ổ đã bán 2690 / 2700 GB" in co2["text"]
           and "khách thấy HẾT HÀNG" in co2["text"]
           and "Ổ ×" in co2["text"]
           and "💾 Ổ thật đã ghi" not in co2["text"], co2["text"])
        ck("dữ liệu lỗi / XSS trong disk, dk2, trim: không lỗi JS, không chạy mã độc",
           not co3["xss"] and not s.errors and "Ổ đã bán 40 / 750 GB" in co3["text"], (co3["xss"], s.errors, co3["text"]))
        s.close()

        print("5. Song ngữ tiếng Anh (LANG = 'en')")
        h_en = make_host(
            "66666666-6666-4666-8666-666666666601", "pve-en", disk_gb=400, used_disk=680,
            metrics={
                "disk": {"t": 400, "u": 372},
                "dk2": {"tpl": 20, "cu": 5, "vps": 200, "mau": 8, "khac": 3, "mo": 2, "nv": 12, "nl": 4, "mp": 10.5, "isf": 30},
                "trim": {"at": now_s - 120, "n": 12, "ok": 11, "gb": 6.5},
            },
        )
        s = open_hosts(br, html, [h_en], lang="en")
        ce = inspect_card(s, h_en["id"])
        ck("tiếng Anh: đủ Disk promised, Real disk used, SOLD OUT due to disk, Thin storage nearly full, Templates/linked clones/orphan disks/TRIM",
           all(k in ce["text"] for k in [
               "Disk promised 680 / max 1200 GB",
               "Real disk used 372 / 400 GB (93 %)",
               "new VPS sales pause at 85 % (340 GB)",
               "0 GB left — SOLD OUT due to disk",
               "Thin storage nearly full",
               "Templates 20 GB (backup/old 5 GB)",
               "VPS 200 GB (12 VMs, 4 linked clones)",
               "building templates 8 GB",
               "other VMs 3 GB",
               "orphan disks 2 GB",
               "thin metadata 10.5 %",
               "ISO storage free 30 GB",
               "Last disk cleanup (TRIM):",
               "11/12 VMs · reclaimed 6.5 GB",
           ]) and not s.errors, (ce["text"], s.errors))
        s.close()

        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
