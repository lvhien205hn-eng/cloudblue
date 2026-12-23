# -*- coding: utf-8 -*-
"""Kiểm tĩnh + đơn vị cho công cụ 🎲 Đổi thiết bị trên app Android (ControlActivity.java) và app PC (bluepc.py).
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

print("1. App Android (ControlActivity.java)")
items = method(CA, "private Object[][] toolItems()")
pcp, php = (items.split("} : new Object[][]{", 1) + [""])[:2]
ck("toolItems nhánh điện thoại có mục device sau gps, nhánh PC KHÔNG có",
   '{"device", "🎲", Ui.L("Đổi thiết bị", "Change device"), MA, (Runnable) this::deviceTool, null}' in php
   and '"device"' not in pcp
   and php.find('"gps"') < php.find('"device"'))

sh = method(CA, "private boolean toolShown(String k)")
ck("toolShown ẩn device với máy thật (real), máy PC (pc), và bản CH Play (Api.PLAY)",
   '"device".equals(k)' in sh and "real" in sh and "pc" in sh and "Api.PLAY" in sh
   and re.search(r'"device"\.equals\(k\)\s*&&\s*\([^)]*real[^)]*pc[^)]*Api\.PLAY[^)]*\)', sh) is not None, sh)

dt = method(CA, "private void deviceTool()")
dr = method(CA, "private void deviceRun(JSONObject body)")
ds = method(CA, "private void deviceSheet(JSONObject j)")
ck("deviceTool gọi GET pid + \"/device\" và chặn máy thật / máy PC / CH Play",
   'Api.cpAt(base, "GET", pid + "/device", null)' in dt and "if (pc || Api.PLAY) return;" in dt and "if (real)" in dt)
ck("deviceRun gọi POST pid + \"/device\" và theo dõi bằng waitJob",
   'Api.cpAt(base, "POST", pid + "/device", body)' in dr and "waitJob(base, job, pd)" in dr)
ck("deviceSheet có đủ câu xác nhận, kiểm Luhn, nút ngẫu nhiên / chọn mẫu / nâng cao / Về mặc định / can=false",
   all(s in ds for s in (CONFIRM_SNIP, CONFIRM_SNIP2, CONFIRM_SNIP3, '"random"', '"reset"', '"new"', '"can"', '"why"', '"fields"', '"changed"', "★ = đổi đủ cả tên mã thiết bị", "deviceLuhnOk")))
ck("Java không gọi đường API thiết bị nào khác tên /device",
   not any(bp in (dt + dr + ds) for bp in BAD_PATHS))

print("2. App PC (pc-client/bluepc.py)")
_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
sys.path.insert(0, PC)
import bluepc as B

TL = B.vt_tools()
dev_rows = [t for t in TL if t[0] == "device"]
ck("vt_tools() có đúng 1 mục device chỉ dành cho ĐT đám mây (VT_K_CP = ('cp',)), mở thẻ more",
   len(dev_rows) == 1 and dev_rows[0][1] == "🎲" and dev_rows[0][2] == "Đổi thiết bị" and dev_rows[0][3] == "Change device"
   and dev_rows[0][5] == ("cp",) and dev_rows[0][6] == ("t", "more"), dev_rows)

m_more = BP[BP.index("def _page_more(self):"):BP.index("def open_url(self):")]
ck("_page_more tạo mục 'Đổi thiết bị (thông tin máy mà app / game nhìn thấy)' SAU nhánh if self.real: return",
   'self.section("Đổi thiết bị (thông tin máy mà app / game nhìn thấy)", parent=pg)' in m_more
   and m_more.index("if self.real:") < m_more.index("return") < m_more.index("Đổi thiết bị (thông tin máy mà app / game nhìn thấy)"))

m_dev = BP[BP.index("def _dv_luhn_ok(s):"):BP.index("def _page_store(self):")]
ck("bluepc.py gọi đúng self.cp.json(\"GET\", \"device\") và self.cp.json(\"POST\", \"device\") + _bgjob",
   'self.cp.json("GET", "device"' in m_dev and 'self.cp.json("POST", "device"' in m_dev and "self._bgjob(" in m_dev)
ck("bluepc.py có đủ câu xác nhận, kiểm Luhn, random / id / reset / new / can=false / fields / changed / ★",
   all(s in m_dev for s in (CONFIRM_SNIP, CONFIRM_SNIP2, CONFIRM_SNIP3, '"random": True', '"reset": True', '"new"', '"can"', '"why"', '"fields"', '"changed"', "★ = đổi đủ cả tên mã thiết bị")))
ck("bluepc.py không gọi đường API thiết bị nào khác tên device",
   not any(bp in m_dev for bp in BAD_PATHS))
ck("kiểm Luhn trên PC: chấp nhận 356938035643809, chặn 356938035643800 và chuỗi sai độ dài",
   B.ToolsDlg._dv_luhn_ok("356938035643809") and not B.ToolsDlg._dv_luhn_ok("356938035643800") and not B.ToolsDlg._dv_luhn_ok("12345"))

print(f"\napp-check device: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
