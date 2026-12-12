# -*- coding: utf-8 -*-
"""12/12i · #124 (chủ shop 22:08: "thêm chế độ nét 2K đi vì bh toàn máy độ phân giải 2K") — app Android: mức NÉT 2K cho điện thoại.
   · Chất lượng có thêm "Nét 2K" → gửi {q:"hd", uhd:2} (máy chủ 12/12i: cạnh dài tới 2560 · máy thật tới 3200; 12/12h hiểu là Siêu nét)
     ở HELLO, gói đổi chất lượng và gói giới hạn (sendLimit) · máy PC gửi nguyên như cũ
   · chọn 2K mà máy cloud dưới 2K → hỏi Nâng máy lên 2K (res2k: cạnh ngắn 1440, cạnh dài ≤ 2560 — như web-3.55) → cpapi <máy>/display {res}
     (theo dõi việc qua job) → nhớ cỡ GỐC (res0_<máy>) · tự chuyển 2K · nối lại với HELLO rs=1 · Trả về cỡ gốc trong hộp Chất lượng
   · máy thật / máy PC / Android 9: không hỏi nâng
   Kiểm tĩnh. Chạy:  python .github/app-check/test_android_2k.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
SC, CA = rd(J, "StreamClient.java"), rd(J, "ControlActivity.java")
BS, PH = rd(ROOT, "windows", "bluestream.py"), rd(ROOT, "blueroblox-site", "play.html")
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


def body(src, sig):
    i = src.index(sig); j = src.index("{", i); d = 0
    for k in range(j, len(src)):
        d += src[k] == "{"; d -= src[k] == "}"
        if d == 0: return src[j:k + 1]
    return ""


print("StreamClient")
ck('putQ: "2k" của điện thoại → {q:"hd", uhd:2} · máy PC gửi nguyên', 'return "2k".equals(v) && !pc ? o.put("q", "hd").put("uhd", 2) : o.put("q", v);' in SC)
hello = SC[SC.index('JSONObject hello = new JSONObject()'):SC.index('writeMsg(s, C_HELLO')]
ck("HELLO dùng putQ (không còn put(\"q\", q) thẳng) + rs=1 khi vừa đổi độ phân giải", "putQ(hello, q);" in hello and '.put("q", q)' not in hello
   and 'if (rs && !preview) hello.put("rs", 1);' in hello, hello[:300])
ck("gói đổi chất lượng quality(nq) + gói giới hạn sendLimit dùng putQ", "send(C_QUALITY, putQ(new JSONObject(), nq)" in body(SC, "public void quality(String nq) {")
   and "send(C_QUALITY, putQ(new JSONObject(), q).put(\"fps\"" in body(SC, "private boolean sendLimit()"))
ck("máy PC quality(nq, fx) giữ {q, fpsx} như cũ", 'send(C_QUALITY, new JSONObject().put("q", nq).put("fpsx", fpsx)' in body(SC, "public void quality(String nq, int fx)"))
ck("setRs(boolean) cho ControlActivity bật cờ rs", "public void setRs(boolean v) { rs = v; }" in SC)

print("ControlActivity")
ck('QUAL có {"2k", "Nét 2K", "2K"} (sau Siêu nét)', '{"hd", "Siêu nét", "Ultra HD"},\n            {"2k", "Nét 2K", "2K"}};' in CA)
ck("mức nhớ (pref q) nhận 2k", '!"hd".equals(quality) && !"2k".equals(quality)) quality = "auto";' in CA)
pq = body(CA, "private void pickQuality()")
ck("hộp Chất lượng: 5 dòng mô tả (đủ cho 5 mức) · chọn 2K → offer2k()", pq.count("Ui.L(") >= 5 and 'if ("2k".equals(k)) offer2k();' in pq
   and "Nét 2K cho màn điện thoại 2K" in pq)
ck("hộp Chất lượng: dòng độ phân giải + ⬆ Nâng máy lên 2K + ↩ Trả về cỡ gốc (res0_<máy>)", "if (resCan())" in pq and "askRes2k(cur, up)" in pq
   and "askResBack(old)" in pq and 'pref.getString("res0_" + id, "")' in pq)
ck("resCan: không máy PC / máy thật / Android 9", 'return !pc && !real && id != null && !"9".equals(phone.optString("android"));' in CA)
ck("res2k = công thức web-3.55 (cạnh ngắn 1440, cạnh dài ≤ 2560, > 1,05 mới nâng, làm tròn bội 8)",
   "double k = Math.min(1440.0 / Math.min(w, hh), 2560.0 / Math.max(w, hh));" in CA and "if (!(k > 1.05)) return null;" in CA
   and "Math.round(w * k / 8) * 8" in CA and "Math.min(s / Math.min(w, h), s > 1080 ? 2560 / Math.max(w, h) : 9)" in PH)


def res2k(res):                               # y như Java / web
    m = re.match(r"^(\d{3,4})x(\d{3,4})$", res or "")
    if not m: return None
    w, h = int(m.group(1)), int(m.group(2))
    k = min(1440.0 / min(w, h), 2560.0 / max(w, h))
    if not (k > 1.05): return None
    jr = lambda v: int(v + 0.5)                 # Math.round của Java (số dương)
    return [jr(w * k / 8) * 8, jr(h * k / 8) * 8]


ck("res2k: 720x1280 / 1080x1920 / 540x960 → 1440x2560 · 1080x2400 / 720x1600 → 1152x2560 · 1280x720 → 2560x1440 · 2K / sai → null",
   [res2k(x) for x in ("720x1280", "1080x1920", "540x960", "1080x2400", "720x1600", "1280x720", "1440x2560", "1152x2560", "abc")]
   == [[1440, 2560], [1440, 2560], [1440, 2560], [1152, 2560], [1152, 2560], [2560, 1440], None, None, None])
sr = body(CA, "private void setRes(String to, boolean back)")
ck("setRes: cpapi <máy>/display {res} + theo dõi job (done / error)", 'Api.cpAt(base, "POST", pid + "/display", new JSONObject().put("res", to))' in sr
   and 'Api.cpAt(base, "GET", "job?id=" + job, null)' in sr and '"done".equals(st)' in sr and '"error".equals(st)' in sr)
ck("setRes xong: nhớ cỡ GỐC 1 lần · Trả về thì xoá · nâng → tự chuyển 2K · nối lại với rs=1", 'else if (pref.getString("res0_" + pid, "").isEmpty()) pref.edit().putString("res0_" + pid, cur).apply();' in sr
   and 'if (back) pref.edit().remove("res0_" + pid).apply();' in sr and 'quality = "2k"; pref.edit().putString("q", "2k").apply(); updQ();' in sr
   and "resRs = true;" in sr and "forceConnect();" in sr and sr.index("resRs = true;") < sr.index("forceConnect();"))
ck("connect(): client mới nhận cờ rs (1 lần)", "if (resRs) { client.setRs(true); resRs = false; }" in body(CA, "private void connect()"))
ck("đang đổi thì không bấm chồng (resBusy) · lỗi → báo khách", "if (id == null || resBusy) return;" in sr and "m -> { resBusy = false; Ui.toast(this, m); }" in sr)

print("Máy chủ / web khớp")
ck('bluestream q_pick: {q:"hd", uhd:2} → "2k" · PRESETS 2k', 'q = "2k" if u >= 2 else "uhd"' in BS and '"2k": (2560, 120, 12000)' in BS)
ck('web-3.55 cũng gửi {q:"hd", uhd:2}', 'q === "2k" ? { q: "hd", uhd: 2 }' in PH)

print(f"\n== {OK[0]}/{OK[1]} đạt ==")
sys.exit(0 if OK[0] == OK[1] else 1)
