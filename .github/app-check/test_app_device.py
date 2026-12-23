# -*- coding: utf-8 -*-
"""Kiểm tĩnh + đơn vị cho công cụ 🎲 Đổi thông tin máy + 🔍 Kiểm tra thông tin máy trên app Android (ControlActivity.java, Srv.java) và app PC (bluepc.py).
   Chạy:  python .github/app-check/test_app_device.py [thư mục gốc repo]"""
import os, re, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
PC = os.path.join(ROOT, "pc-client")

rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
CA = rd(JAVA, "ControlActivity.java")
SRV = rd(JAVA, "Srv.java")
BP = rd(PC, "bluepc.py")

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])


def method(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    d, k, n = 0, j, len(src)
    while k < n:
        ch = src[k]
        if ch == "/" and src.startswith("//", k):
            k = src.find("\n", k)
            if k < 0:
                break
            continue
        if ch == "/" and src.startswith("/*", k):
            k = src.find("*/", k + 2)
            if k < 0:
                break
            k += 2
            continue
        if ch in "\"'":
            q = ch
            k += 1
            while k < n and src[k] != q:
                k += 2 if src[k] == "\\" else 1
        elif ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if d == 0:
                return src[i:k + 1]
        k += 1
    return ""


CONFIRM_SNIP = "Máy sẽ tắt rồi bật lại 1–3 phút, app đang mở bị đóng."
CONFIRM_SNIP2 = "App / game sẽ coi đây là máy mới nên có thể bắt đăng nhập lại."
CONFIRM_SNIP3 = "Dữ liệu và app trong máy không mất."
BAD_PATHS = ("/device_info", "/change_device", "/spoof", "/hwid", "device_info", "change_device")

print("1. App Android (ControlActivity.java & Srv.java)")
items = method(CA, "private Object[][] toolItems()")
pcp, php = (items.split("} : new Object[][]{", 1) + [""])[:2]
ck("toolItems nhánh điện thoại có mục device tên 'Đổi thông tin máy' / 'Change device info' sau gps, nhánh PC KHÔNG có",
   '{"device", "🎲", Ui.L("Đổi thông tin máy", "Change device info"), MA, (Runnable) this::deviceTool, null}' in php
   and '"device"' not in pcp
   and php.find('"gps"') < php.find('"device"'))

sh = method(CA, "private boolean toolShown(String k)")
ck("toolShown ẩn device với máy thật (real), máy PC (pc), và bản CH Play (Api.PLAY)",
   '"device".equals(k)' in sh and "real" in sh and "pc" in sh and "Api.PLAY" in sh
   and re.search(r'"device"\.equals\(k\)\s*&&\s*\([^)]*real[^)]*pc[^)]*Api\.PLAY[^)]*\)', sh) is not None, sh)

dt = method(CA, "private void deviceTool()")
dr = method(CA, "private void deviceRun(JSONObject body, JSONObject before)")
ds = method(CA, "private void deviceSheet(JSONObject j, JSONObject before, boolean done)")
dfmt = method(CA, "private static String deviceFmtVal(String key, String raw)")
ck("deviceTool gọi GET pid + \"/device\", chữ mới 'Đang đọc thông tin máy…' và chặn máy thật / máy PC / CH Play",
   'Api.cpAt(base, "GET", pid + "/device", null)' in dt and "Đang đọc thông tin máy…" in dt
   and "if (pc || Api.PLAY) return;" in dt and "if (real)" in dt)
ck("deviceRun gọi POST pid + \"/device\", waitJob, forceConnect, xong thì gọi lại GET rồi mở deviceSheet(fresh, before, true)",
   'Api.cpAt(base, "POST", pid + "/device", body)' in dr and "waitJob(base, job, pd)" in dr
   and "Đang tắt máy để đổi thông tin máy…" in dr
   and "forceConnect()" in dr
   and 'Api.cpAt(base, "GET", pid + "/device", null)' in dr
   and "deviceSheet(fresh, before, true)" in dr)
ck("deviceSheet có đủ câu xác nhận, kiểm Luhn, nút ngẫu nhiên / chọn mẫu / nâng cao / Về mặc định / can=false / ★ tên mã máy",
   all(s in ds for s in (CONFIRM_SNIP, CONFIRM_SNIP2, CONFIRM_SNIP3, '"random"', '"reset"', '"new"', '"can"', '"why"', '"fields"', '"changed"', "★ = đổi đủ cả tên mã máy", "deviceLuhnOk", "Đổi thông tin máy", "Change device info")))
ck("deviceSheet có mục 🔍 Kiểm tra thông tin máy đủ 7 dòng đúng thứ tự, chép 1 chạm, Sao chép tất cả, Kiểm tra lại, nhãn MỚI + giá trị cũ",
   all(s in ds for s in (
       "🔍 Kiểm tra thông tin máy", "🔍 Check device info",
       "ClipboardManager", 'Ui.L("Đã chép", "Copied")',
       'Ui.L("Sao chép tất cả", "Copy all")', 'Ui.L("Kiểm tra lại", "Check again")',
       "✅ Đã đổi xong — kiểm tra thông tin máy bên dưới.", "✅ Done — check the device info below.",
       'Ui.L("MỚI", "NEW")', 'Ui.L("trước: ", "was: ")',
       "Android ID / MAC đang là số gốc của máy",
   ))
   and all(s in dfmt for s in ('"number"', "chưa đặt", "not set", "mặc định của máy", "device default"))
   and [ds.find(f'{{"{k}"') for k in ("brand", "model", "miit", "imei", "number", "android_id", "mac")]
       == sorted([ds.find(f'{{"{k}"') for k in ("brand", "model", "miit", "imei", "number", "android_id", "mac")])
   and ds.find('{"brand"') >= 0)
ck("ControlActivity công cụ device không còn sót chữ 'Đổi thiết bị' hay 'thông tin thiết bị'",
   "Đổi thiết bị" not in (php + dt + dr + ds) and "thông tin thiết bị" not in (dt + dr + ds) and "mã thiết bị" not in ds)
ck("Java không gọi đường API thiết bị nào khác tên /device",
   not any(bp in (dt + dr + ds) for bp in BAD_PATHS))
ck("Srv.java có đủ câu MỚI và GIỮ câu CŨ (S1–S15), luật riêng đứng trước luật chung",
   all(s in SRV for s in (
       "Đang tắt máy để đổi thông tin máy…", "Đang tắt máy để đổi thiết bị…",
       "Đang ghi thông tin máy mới…", "Đang ghi thông tin thiết bị mới…",
       "Chỉ chủ máy mới xem / đổi được thông tin của máy này",
       "Máy chủ chưa cập nhật bản có Đổi thông tin máy",
       "Chưa đọc được thông tin máy — thử lại sau ít phút",
       "Máy vừa đổi thông tin xong — đợi (\\\\d+) giây nữa rồi thử lại",
       "Máy chưa đổi được thông tin lúc này",
       "Chưa đổi được thông tin máy: máy chủ không trả lời",
       "Chưa đổi được thông tin máy: (.+)\\\\. Máy đã được bật lại như cũ",
       "Đã đổi sang thông tin máy mới\\\\. Máy đã bật lại — mở lại app / game để nhận thông tin mới",
       "Đã đổi sang (.+)\\\\. Máy đã bật lại — mở lại app / game để nhận thông tin mới",
       "Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy",
       "Giả lập trên máy chủ này là bản cũ, chưa có mục đổi thông tin máy",
       "Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy",
   ))
   and SRV.find("Đã đổi sang thông tin máy mới\\\\.") < SRV.find("Đã đổi sang (.+)\\\\. Máy đã bật lại — mở lại app / game")
   and SRV.find("Đã đổi sang (?:(?:Android ID|IMEI|MAC|số điện thoại)(?: / )?)+ mới\\\\. Máy đã bật lại — mở lại app / game") < SRV.find("Đã đổi sang (.+)\\\\. Máy đã bật lại — mở lại app / game")
   and SRV.find("Chưa đổi được thông tin máy: máy chủ không trả lời") < SRV.find("Chưa đổi được thông tin máy: (.+)\\\\."))

print("2. App PC (pc-client/bluepc.py)")
_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
sys.path.insert(0, PC)
import bluepc as B

TL = B.vt_tools()
dev_rows = [t for t in TL if t[0] == "device"]
ck("vt_tools() có đúng 1 mục device tên 'Đổi thông tin máy' / 'Change device info' chỉ dành cho ĐT đám mây, mở thẻ more",
   len(dev_rows) == 1 and dev_rows[0][1] == "🎲" and dev_rows[0][2] == "Đổi thông tin máy" and dev_rows[0][3] == "Change device info"
   and dev_rows[0][5] == ("cp",) and dev_rows[0][6] == ("t", "more"), dev_rows)

m_more = BP[BP.index("def _page_more(self):"):BP.index("def open_url(self):")]
ck("_page_more tạo mục 'Đổi thông tin máy (...)' SAU nhánh if self.real: return",
   'self.section("Đổi thông tin máy (xem và đổi thông tin máy mà app / game nhìn thấy)", parent=pg)' in m_more
   and m_more.index("if self.real:") < m_more.index("return") < m_more.index("Đổi thông tin máy")
   and "Đổi thiết bị" not in m_more and "thông tin thiết bị" not in m_more)

m_dev = BP[BP.index("def _dv_luhn_ok(s):"):BP.index("def _page_store(self):")]
ck("bluepc.py gọi đúng self.cp.json(\"GET\", \"device\") và self.cp.json(\"POST\", \"device\") + _bgjob",
   'self.cp.json("GET", "device"' in m_dev and 'self.cp.json("POST", "device"' in m_dev and "self._bgjob(" in m_dev)
ck("bluepc.py có đủ câu xác nhận, kiểm Luhn, random / id / reset / new / can=false / fields / changed / ★ tên mã máy",
   all(s in m_dev for s in (CONFIRM_SNIP, CONFIRM_SNIP2, CONFIRM_SNIP3, '"random": True', '"reset": True', '"new"', '"can"', '"why"', '"fields"', '"changed"', "★ = đổi đủ cả tên mã máy", "Đổi thông tin máy"))
   and "Đổi thiết bị" not in m_dev and "thông tin thiết bị" not in m_dev and "mã thiết bị" not in m_dev)
ck("bluepc.py có mục 🔍 Kiểm tra thông tin máy đủ 7 dòng, Sao chép tất cả, Kiểm tra lại, và chế độ đã đổi xong có MỚI + trước:",
   all(s in m_dev for s in (
       "🔍 Kiểm tra thông tin máy",
       '("brand", "Hãng")', '("model", "Tên máy")', '("miit", "Mã model")',
       '("imei", "IMEI")', '("number", "Số điện thoại")', '("android_id", "Android ID")', '("mac", "MAC Wi-Fi")',
       "Sao chép tất cả", "Kiểm tra lại", "clipboard_append",
       "✅ Đã đổi xong — kiểm tra thông tin máy bên dưới.", '"MỚI"', '"trước: "',
       "self.dv_before", "self.dv_done", "keep_cmp=True",
       "Android ID / MAC đang là số gốc của máy",
   )))
ck("bluepc.py không gọi đường API thiết bị nào khác tên device",
   not any(bp in m_dev for bp in BAD_PATHS))
ck("kiểm Luhn trên PC: chấp nhận 356938035643809, chặn 356938035643800 và chuỗi sai độ dài",
   B.ToolsDlg._dv_luhn_ok("356938035643809") and not B.ToolsDlg._dv_luhn_ok("356938035643800") and not B.ToolsDlg._dv_luhn_ok("12345"))
ck("kiểm định dạng giá trị rỗng trên PC (_dv_fmt)",
   B.ToolsDlg._dv_fmt("number", "") == "chưa đặt"
   and B.ToolsDlg._dv_fmt("imei", "") == "mặc định của máy"
   and B.ToolsDlg._dv_fmt("android_id", "") == "mặc định của máy"
   and B.ToolsDlg._dv_fmt("mac", "") == "mặc định của máy"
   and B.ToolsDlg._dv_fmt("brand", "") == "—"
   and B.ToolsDlg._dv_fmt("model", "Pixel 9 Pro") == "Pixel 9 Pro")

print(f"\napp-check device: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
