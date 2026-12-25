# -*- coding: utf-8 -*-
"""Kiểm tra err_text() trong pc-client/bluepc.py khi máy chủ điện thoại tắt / đường hầm Cloudflare đứt.
   Chạy:  python test_pc_offline.py [thư mục pc-client]"""
import json, os, shutil, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp(prefix="cb_offline_")
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import bluepc as B

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS", name)
    else:
        FAIL += 1
        print("  FAIL", name, "→", str(extra)[:500])


def main():
    try:
        # 1. 530 với thân Cloudflare 1033 → có "tạm mất kết nối" và không có "530"
        m530 = B.err_text(530, b"error code: 1033")
        ck("530 + error code 1033 → có 'tạm mất kết nối' và không có '530'",
           "tạm mất kết nối" in m530 and "530" not in m530, m530)

        # 2. 522 và 502 với thân HTML → câu giống hệt 530
        html = b"<html><head><title>502 Bad Gateway</title></head><body><h1>Cloudflare</h1></body></html>"
        m522 = B.err_text(522, html)
        m502 = B.err_text(502, html)
        ck("522 và 502 với thân HTML → câu giống hệt 530",
           m522 == m530 and m502 == m530, (m522, m502))

        # 3. 530 nhưng máy chủ trả JSON có error → trả đúng câu máy chủ
        m_json = B.err_text(530, '{"error":"X đang bận"}'.encode("utf-8"))
        ck('530 + JSON {"error":"X đang bận"} → trả "X đang bận"',
           m_json == "X đang bận", m_json)

        # 4. 500 với thân rỗng → "Lỗi 500"
        m500 = B.err_text(500, b"")
        ck('500 + b"" → trả "Lỗi 500"', m500 == "Lỗi 500", m500)

        # 5. 404 với thân rỗng → "Lỗi 404"
        m404 = B.err_text(404, b"")
        ck('404 + b"" → trả "Lỗi 404"', m404 == "Lỗi 404", m404)

        # 6. Mã lỗi có trong B.ERRORS vẫn trả đúng câu của ERRORS
        m_err = B.err_text(530, b'{"error":"MAINTENANCE"}')
        ck('Mã trong B.ERRORS (MAINTENANCE) vẫn trả đúng B.ERRORS["MAINTENANCE"]',
           m_err == B.ERRORS["MAINTENANCE"], m_err)

        # 7. EN_UI = True → 530 trả câu tiếng Anh có "temporarily offline" (đặt lại False sau khi kiểm)
        try:
            B.EN_UI = True
            m530_en = B.err_text(530, b"error code: 1033")
        finally:
            B.EN_UI = False
        ck("EN_UI = True → 530 trả câu tiếng Anh có 'temporarily offline' (không có '530')",
           "temporarily offline" in m530_en and "530" not in m530_en and B.EN_UI is False, m530_en)
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)

    print(f"\n{PASS} PASS / {FAIL} FAIL")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
