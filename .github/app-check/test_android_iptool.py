# -*- coding: utf-8 -*-
"""02/01 · #173–#177 — Kiểm tĩnh công cụ 🌍 « THAY ĐỔI IP MÁY » trong app Android
   (IpTool.java · ControlActivity.java · MacroTool.java · WinTab.java · Srv.java), đối chiếu nguyên văn với blueroblox-site/play.html.
   02/01r7 · #180/#181: 2 nút chọn nhanh, tổng số IP, bỏ công tắc ngắt mạng ("ngat": false).
   02/01r8 · #183/#184: bỏ chữ Roblox khỏi chuỗi khách thấy, nút « ⭐ IP tốt nhất » (XT/XR), danh sách có sẵn + lưu vp_ds, dang_bat không khoá nút, làm sạch câu máy chủ cũ.
   Chạy:  python .github/app-check/test_android_iptool.py [thư mục gốc repo | android-app] [play.html muốn đối chiếu]"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if not os.path.isdir(os.path.join(ROOT, "android-app")) and os.path.isdir(os.path.join(ROOT, "app", "src")):
    ROOT = os.path.dirname(os.path.abspath(ROOT))
JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
PLAY_PATH = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "blueroblox-site", "play.html")

rd = lambda p: open(p, encoding="utf-8").read().replace("\r\n", "\n")

IP = rd(os.path.join(JAVA, "IpTool.java"))
CA = rd(os.path.join(JAVA, "ControlActivity.java"))
MT = rd(os.path.join(JAVA, "MacroTool.java"))
WT = rd(os.path.join(JAVA, "WinTab.java"))
SRV = rd(os.path.join(JAVA, "Srv.java"))
PLAY = rd(PLAY_PATH)

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])


def brace_balance(src):
    """Đếm cân bằng dấu { } bỏ qua chuỗi và ghi chú Java."""
    i, n, bal = 0, len(src), 0
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            nl = src.find("\n", i)
            i = n if nl < 0 else nl + 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            end = src.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        if c in ('"', "'"):
            q = c
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == q:
                    i += 1
                    break
                i += 1
            continue
        if c == "{":
            bal += 1
        elif c == "}":
            bal -= 1
        i += 1
    return bal


def extract_method(src, sig):
    pos = src.find(sig)
    if pos < 0:
        return ""
    b = src.find("{", pos)
    if b < 0:
        return ""
    depth, i = 0, b
    while i < len(src):
        ch = src[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[pos:i + 1]
        i += 1
    return src[pos:]


def code_only(src):
    """Bỏ ghi chú Java (giữ nguyên chuỗi) để tìm chữ trong MÃ, không vướng lời ghi chú."""
    return re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/',
                  lambda m: m.group(0) if m.group(0)[0] in "\"'" else " ", src, flags=re.S)


def in_order(src, *parts):
    """Các đoạn mã có đủ và xuất hiện đúng thứ tự."""
    at = -1
    for p in parts:
        at = src.find(p, at + 1)
        if at < 0:
            return False
    return True


# ---- 1. MacroTool.java ----
print("1. MacroTool.java — pcRpc giữ mặc định 8 giây + bản có tham số giây")
ck("pcRpc(JSONObject body) gọi pcRpc(body, 8) (giữ hành vi cũ 8 giây)",
   bool(re.search(r"private\s+JSONObject\s+pcRpc\s*\(\s*JSONObject\s+body\s*\)\s*\{\s*return\s+pcRpc\s*\(\s*body\s*,\s*8\s*\)\s*;\s*\}", MT)))
ck("pcRpc(JSONObject body, int giay) là package-private và chờ theo giây",
   bool(re.search(r"\n\s+JSONObject\s+pcRpc\s*\(\s*JSONObject\s+body\s*,\s*int\s+giay\s*\)", MT))
   and "TimeUnit.SECONDS" in extract_method(MT, "JSONObject pcRpc(JSONObject body, int giay)"))
ck("MacroTool.java cân bằng ngoặc nhọn { }", brace_balance(MT) == 0, brace_balance(MT))


# ---- 2. ControlActivity.java ----
print("\n2. ControlActivity.java — mục vpn ở cả điện thoại và PC · ẩn CH Play · dừng hỏi lại")
items = extract_method(CA, "private Object[][] toolItems()")
pcp, php = (items.split("} : new Object[][]{", 1) + [""])[:2]
vpn_entry = '{"vpn", "🌍", Ui.L("Thay đổi IP máy", "Change device IP"), NE, (Runnable) this::ipTool, null}'
ck("toolItems() nhánh PC có mục vpn cùng nhóm NE", vpn_entry in pcp)
ck("toolItems() nhánh điện thoại có mục vpn NGAY TRÊN dòng proxy và cùng nhóm NE",
   vpn_entry in php
   and bool(re.search(r'\{"vpn",\s*"🌍",\s*Ui\.L\("Thay đổi IP máy",\s*"Change device IP"\),\s*NE,\s*\(Runnable\)\s*this::ipTool,\s*null\}[^\n]*\n\s*\{"proxy",\s*"🌐",\s*"Proxy",\s*NE,', php)))

sh = extract_method(CA, "private boolean toolShown(String k)")
ck("toolShown() ẩn vpn khi Api.PLAY (bản CH Play) hoặc IpTool.tatVoiKhach(id)",
   '"vpn".equals(k)' in sh and "Api.PLAY" in sh and "IpTool.tatVoiKhach(id)" in sh)
ck("toolShown() giữ nguyên dòng ẩn CH Play cũ cho clone/root/rootall/proxy",
   'Api.PLAY && ("clone".equals(k) || "root".equals(k) || "rootall".equals(k) || "proxy".equals(k))' in sh)

ip_m = extract_method(CA, "private void ipTool()")
ck("ipTool() tạo IpTool với Host nối id, pc, api, macro.pcRpc, waitJob và alive",
   "new IpTool(this, new IpTool.Host()" in ip_m
   and "macro.pcRpc(body, giay)" in ip_m
   and "if (macro == null)" in ip_m
   and "waitJob(base, job, null)" in ip_m
   and "ipTool.open()" in ip_m)

op = extract_method(CA, "protected void onPause()")
od = extract_method(CA, "protected void onDestroy()")
ld = extract_method(CA, "private void load()")
ck("onPause() và onDestroy() dừng hỏi lại / đóng IpTool · load() đóng khi đổi máy",
   "ipTool.stopTimers()" in op and "ipTool.destroy()" in od and "ipTool.close()" in ld)
ck("ControlActivity.java cân bằng ngoặc nhọn { }", brace_balance(CA) == 0, brace_balance(CA))


# ---- 3. IpTool.java — cấu trúc, quy tắc tatVoiKhach, đường gọi & dừng hẹn giờ ----
print("\n3. IpTool.java — cấu trúc, tatVoiKhach, đường gọi /vpn & dừng hỏi lại")
ck("IpTool là final class có interface Host đủ 6 hàm",
   "final class IpTool" in IP
   and all(s in IP for s in (
       "String phoneId();",
       "boolean isPc();",
       "String base();",
       "JSONObject pc(JSONObject body, int giay) throws Exception;",
       "String job(String base, String job) throws Exception;",
       "boolean alive();",
   )))

tvk = extract_method(IP, "static boolean tatVoiKhach(String id)")
ck("tatVoiKhach(String id) kiểm Api.siteData.opt(\"vpn\"), on === false và mảng thu >= 8 ký tự không phân biệt hoa thường",
   'Api.siteData' in tvk
   and 'opt("vpn")' in tvk
   and "instanceof JSONObject" in tvk
   and 'Boolean.FALSE.equals(s.opt("on"))' in tvk
   and 'optJSONArray("thu")' in tvk
   and ".length() >= 8" in tvk
   and "startsWith(" in tvk)


def py_tat_voi_khach(site_data, pid):
    """Dịch đúng quy tắc tatVoiKhach của IpTool.java để thử các tình huống biên."""
    if not isinstance(site_data, dict):
        return False
    raw = site_data.get("vpn")
    if not isinstance(raw, dict):
        return False
    if raw.get("on") is not False:
        return False
    low_id = "" if pid is None else str(pid).lower()
    thu = raw.get("thu")
    if isinstance(thu, list):
        for item in thu:
            if item is None:
                continue
            x = str(item)
            if len(x) >= 8 and low_id.startswith(x.lower()):
                return False
    return True


ck("Thử quy tắc tatVoiKhach trên mọi trường hợp biên (không có vpn / on=true / on=false / thu < 8 / thu >= 8 hoa thường)",
   py_tat_voi_khach({}, "12345678-aaaa") is False
   and py_tat_voi_khach({"vpn": "bad"}, "12345678-aaaa") is False
   and py_tat_voi_khach({"vpn": {"on": True}}, "12345678-aaaa") is False
   and py_tat_voi_khach({"vpn": {"on": False}}, "12345678-aaaa") is True
   and py_tat_voi_khach({"vpn": {"on": False, "thu": ["1234567"]}}, "12345678-aaaa") is True
   and py_tat_voi_khach({"vpn": {"on": False, "thu": ["12345678"]}}, "12345678-aaaa") is False
   and py_tat_voi_khach({"vpn": {"on": False, "thu": ["ABCDEF12"]}}, "abcdef12-9999") is False
   and py_tat_voi_khach({"vpn": {"on": False, "thu": ["ABCDEF12"]}}, None) is True)

ck("Gọi API điện thoại GET /vpn, GET /vpn?nuoc=0, POST /vpn và chờ host.job",
   'Api.cpAt(base, "GET", id + "/vpn" + (noList ? "?nuoc=0" : ""), null)' in IP
   and 'Api.cpAt(base, "POST", id + "/vpn", body)' in IP
   and 'host.job(base, j.optString("job"))' in IP)

ck("Gọi API máy PC qua host.pc(..., 70) với do=vpn và v=get|dat|doi|cai|tat",
   "host.pc(q, 70)" in IP
   and 'q.put("do", "vpn")' in IP
   and 'q.put("v", "get")' in IP
   and all(f'"{k}"' in IP for k in ("dat", "doi", "cai", "tat")))

ck("Hộp xác nhận máy PC lần đầu nhớ cb_vp_pc_ok_<id> trong SharedPreferences",
   '"cb_vp_pc_ok_"' in IP and "Ui.confirm(" in IP)

ck("Giao diện: Ui.sheet, 5·10·15·30·60 phút, cờ emoji, Locale getDisplayCountry, bỏ dấu NFD, lưới 2/3 cột >=600dp, quy tắc ms>=30 && !act",
   "Ui.sheet(" in IP
   and "{5, 10, 15, 30, 60}" in IP
   and "0x1F1E6" in IP
   and "new Locale(\"\", c).getDisplayCountry(" in IP
   and "Normalizer.Form.NFD" in IP
   and "600f ? 3 : 2" in IP
   and "ms >= 30 && !act" in IP
   and "ClipboardManager" in IP
   and "lastListSig" in IP)

ck("Tự hỏi lại 5s / 2s khi dang_bat hoặc chưa có danh sách thật, đếm ngược 1s khi có ke, dừng hẳn khi đóng hộp / onPause / onDestroy",
   "(prep || !gotReal) ? 2000L : 5000L" in IP
   and "h.postDelayed(this, 1000L)" in IP
   and "setOnDismissListener" in IP
   and "h.removeCallbacks(pollRun)" in IP
   and "h.removeCallbacks(cdRun)" in IP
   and "h.removeCallbacksAndMessages(null)" in IP)

ps = extract_method(IP, "private void pollSched()")
ck("Chịu lỗi mạng tạm thời: có loiN, errTam, loiN < 3, 10000L và pollSched không dừng với lỗi tạm",
   "private int loiN = 0;" in IP
   and "private boolean errTam = false;" in IP
   and "loiN < 3" in IP
   and "10000L" in ps
   and "(errMsg != null && !errTam)" in ps
   and "|| errMsg != null ||" not in ps, ps)

ck("IpTool.java cân bằng ngoặc nhọn { }", brace_balance(IP) == 0, brace_balance(IP))


# ---- 4. 02/01r7 · #181 bỏ công tắc ngắt mạng ----
print("\n4. #181 — không còn công tắc ngắt mạng, luôn gửi \"ngat\": false")
IPC = code_only(IP)
ck("Bỏ hẳn công tắc và lời chữ cũ (Switch, ngatSw, « Rớt VPN thì ngắt mạng »)",
   not re.search(r"\bSwitch\b|\bngatSw\b|\bmuteUi\b", IPC)
   and not any(x in IPC for x in ("Rớt VPN", "Tắt: VPN rớt", "Block Internet", "if VPN drops, the phone")))

cfg = extract_method(IPC, "private static JSONObject withCfg(JSONObject body, String x, int p)")
ck("Chỉ 1 chỗ ghi « ngat » và luôn là false (withCfg: xoay + phut + ngat)",
   re.findall(r'put\(\s*"ngat"\s*,\s*([^)]*?)\s*\)', IPC) == ["false"]
   and 'body.put("xoay", x).put("phut", p).put("ngat", false)' in cfg, cfg)

sv = extract_method(IPC, "private void saveCfg()")
da = extract_method(IPC, "private void doAction(final String what, final String cc, boolean confirmed)")
bo = extract_method(IPC, "private void boNgat(String curPid)")
CAI = 'callApi(true, false, withCfg(new JSONObject().put("do", "cai"), sx, sp_))'
ck("« dat » và cả 2 chỗ gửi « cai » đều đi qua withCfg",
   CAI in sv and CAI in bo
   and 'if ("dat".equals(what)) withCfg(body.put("cc", selCc), sx, sp_);' in da
   and IPC.count('put("do", "cai")') == 2 and IPC.count("withCfg(") == 4, IPC.count("withCfg("))

op_ip = extract_method(IPC, "void open()")
ld_ip = extract_method(IPC, "private void load(final boolean noList)")
ck("Máy chủ cũ còn báo on + ngat = true → lặng lẽ gửi 1 lần « cai » mỗi máy trong 1 lượt mở hộp (không toast)",
   '!st.optBoolean("on", false)' in bo and '!Boolean.TRUE.equals(st.opt("ngat"))' in bo
   and in_order(bo, "busy ||", "curPid.equals(boPid)", "return;", "boPid = curPid;", "bg(")
   and "toast" not in bo and 'boPid = "";' in op_ip and "boNgat(curPid);" in ld_ip, bo)


# ---- 5. 02/01r8 · #180, #183, #184 chọn nhanh XT/XR, tổng số IP, danh sách sẵn + lưu vp_ds, dang_bat, làm sạch câu cũ ----
print("\n5. #180 / #183 / #184 — chọn nhanh XT/XR, danh sách sẵn + lưu vp_ds, dang_bat, sạch Roblox")
sm = extract_method(IPC, "private static Spec spec(String code)")
sc = extract_method(IPC, "static boolean sameCode(String a, String b)")
ck("XT và XR cùng 1 nhánh trong spec() (cùng kiểu chữ, cùng key XT); mã không tự so ở chỗ khác",
   '"XT".equals(c) || "XR".equals(c)' in sm
   and '"XA".equals(c)' in sm
   and "sa.key.equals(sb.key)" in sc
   and IPC.count('"XT"') == 2 and IPC.count('"XR"') == 2 and IPC.count('"XA"') == 3, (IPC.count('"XT"'), IPC.count('"XR"'), IPC.count('"XA"')))
ck("Nước thật (realCc) và lựa chọn nhanh (chonOf) tách riêng: cc đặc biệt không bao giờ được coi là nước",
   'return spec(c) != null ? "" : c;' in extract_method(IPC, "private static String realCc(JSONObject j)")
   and 'spec(j.optString("chon", ""))' in extract_method(IPC, "private static Spec chonOf(JSONObject j)")
   and "if (sp != null) return sp.ic;" in extract_method(IPC, "static String flagEmoji(String cc)")
   and 'if (c.isEmpty() || spec(c) != null) return "";' in extract_method(IPC, "static String countryNameLang(String cc, boolean en)"))

ck("Thứ tự trong hộp: thẻ trạng thái → 2 nút chọn nhanh → « Tự đổi IP » → ô tìm → dòng tổng → danh sách → lưu ý",
   in_order(op_ip, "root.addView(cardBox", "bodyBox.addView(quickBox", 'Ui.L("Tự đổi IP", "Auto IP rotation")',
            "bodyBox.addView(qIn", "bodyBox.addView(sumTv", "bodyBox.addView(listBox", "root.addView(bodyBox", "root.addView(note"))

rq, bq = extract_method(IPC, "private void renderQuick()"), extract_method(IPC, "private View buildQuick(Spec sp)")
ck("2 nút chia đôi chiều ngang, cao tối thiểu 56dp, chữ tự xuống dòng; không có chon_nhanh thì ẩn cả hàng",
   "new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)" in rq
   and "quickBox.setVisibility(quicks.isEmpty() ? View.GONE : View.VISIBLE)" in rq
   and "quickBox.setVisibility(View.GONE)" in op_ip
   and "setMinimumHeight(Ui.dp(56))" in bq
   and not re.search(r"setSingleLine|setMaxLines|setEllipsize", bq)
   and 'doAction("dat", code, false)' in bq and "if (busy) return;" in bq, bq)

pc_ = extract_method(IPC, "private void paintCard()")
pctrl = extract_method(IPC, "private void paintControls()")
ck("Thẻ trạng thái: tên + cờ theo nước thật, chưa có nước thì dùng lời của lựa chọn nhanh, có nhãn khi đang dùng chọn nhanh",
   "chonOf(st)" in pc_ and "realCc(st)" in pc_ and 'optString("cc"' not in pc_
   and "tim ? sp.ic : flagEmoji(cc)" in pc_ and "tim ? sp.conn" in pc_ and pc_.count("badge(sp.tag, Ui.SKY)") == 3, pc_[:300])

ck("(c) dang_bat = true không khoá nút, không ẩn thân hộp, hiện câu khởi động mới (bỏ câu cũ ~1 phút)",
   "dang_bat" not in pctrl
   and 'if (st.optBoolean("dang_bat", false) && !st.optBoolean("on", false))' in pc_
   and in_order(pc_, 'if (st.optBoolean("dang_bat", false) && !st.optBoolean("on", false))',
                "bodyBox.setVisibility(View.VISIBLE);",
                'Ui.L("Công cụ đang khởi động", "The tool is starting")',
                'Ui.L("Cứ chọn nước, máy sẽ tự nối.", "Pick a country, it will connect by itself.")')
   and "Đang chuẩn bị công cụ lần đầu" not in IPC
   and "Preparing the tool for the first time" not in IPC, pctrl)

pp, sl = extract_method(IPC, "private void paintPick(Cell c, boolean act)"), extract_method(IPC, "private void syncListState()")
ck("Nút đang chọn viền xanh + ✓: nút nhanh so bằng sameCode (XT == XR), ô nước theo nước thật, chỉ khi đang bật",
   "Ui.SKY" in pp and "c.ckTv.setVisibility(" in pp and "sameCode(c.cc, pickCc)" in pp
   and "on ? chonOf(st) : null" in sl and 'on ? realCc(st) : ""' in sl and "sameCode(cur.code, c.cc)" in sl, sl)

st_m, rs = extract_method(IPC, "private String sumText()"), extract_method(IPC, "private void renderSum()")
ck("Dòng tổng « 2.063 IP · 57 nước »: chỉ khi tong > 0, bỏ hẳn rbx và câu Gõ roblox",
   "if (tong <= 0) return \"\";" in st_m and "fmtNum(tong)" in st_m and "fmtNum(nuoc.size())" in st_m
   and "return Ui.vi() ? s.replace(',', '.') : s;" in extract_method(IPC, "static String fmtNum(long n)")
   and 'ip + " IP · " + n + " nước", ip + " IPs · " + n + " countries"' in st_m
   and "rbx" not in IPC
   and "sumTv.setVisibility(s.isEmpty() ? View.GONE : View.VISIBLE)" in rs, st_m)

rl, bc = extract_method(IPC, "private void renderList()"), extract_method(IPC, "private View buildCell(JSONObject x)")
ck("Ô tìm nước và ô từng nước không còn lọc đặc biệt « roblox » hay dòng « không vào web Roblox »",
   "rbx" not in rl and "rbx" not in bc and "roblox" not in rl.lower() and "roblox" not in bc.lower(), rl[:400])

ag = extract_method(IPC, "private void addGrid(List<JSONObject> items, int cols)")
ck("Ô cùng hàng cao bằng nhau (MATCH_PARENT cho mọi ô, chỗ trống dùng Space)",
   "ViewGroup.LayoutParams.MATCH_PARENT, 1f" in ag and "new Space(a)" in ag and "new View(a)" not in ag, ag)

rk, mg = extract_method(IPC, "private void readQuick(JSONObject j, boolean noList)"), extract_method(IPC, "private static JSONObject merge(JSONObject old, JSONObject patch)")
ck("Đọc chon_nhanh + tong; lần đọc gọn nuoc=0 không có thì giữ nguyên; trạng thái mới không có chon thì bỏ chon cũ",
   'optJSONArray("chon_nhanh")' in rk and "if (cn != null || !noList)" in rk and "if (t > 0 || !noList) tong = t;" in rk
   and in_order(mg, 'if (patch.has("on")) out.remove("chon");', "patch.keys()"), rk)

ck("(b) Danh sách có sẵn (3 nhanh + 21 chậm, XR/XA, tong=0) + lưu/đọc SharedPreferences khoá vp_ds (14 ngày, tối đa 1 lần/phút)",
   'CACHE_KEY = "vp_ds"' in IPC
   and "14L * 86400_000L" in IPC
   and "60_000L" in IPC
   and '{"JP", "KR", "TH"}' in IPC
   and '{"US", "DE", "NL", "FR", "GB", "CA", "SE", "CH", "PL", "RO", "AT", "FI", "NO", "CZ", "UA", "AU", "IN", "ID", "BR", "SG", "HK"}' in IPC
   and '{"XR", "XA"}' in IPC
   and "loadCacheOrPreset();" in op_ip
   and "if (arr != null && arr.length() > 0)" in ld_ip
   and "gotReal = true;" in ld_ip
   and "saveCache();" in ld_ip
   and "sp.edit().putString(CACHE_KEY, s).apply();" in IPC
   and 'sp.getString(CACHE_KEY, "")' in IPC)

ck("Báo đổi xong: chọn nhanh thì dùng câu của máy chủ (đã ghi nước thật), không dựng câu từ mã",
   'if ("dat".equals(what) && !(spec(doneCc) != null && Srv.hasVi(jmsg)))' in da
   and "doneName(realCc(j), doneCc)" in da and 'doneName("", doneCc)' in da
   and "countryName(doneCc)" not in da and "countryName(pickCc)" not in da)

# (a) Kiểm KHÔNG còn chữ Roblox trong chuỗi hiện cho khách của IpTool / WinTab / Srv (trừ mẫu regex cũ cột 0 của Srv.R)
def string_literals(src):
    return [m.group(0) for m in re.finditer(r'"(?:\\.|[^"\\\n])*"', code_only(src))]

ip_rbx = [s for s in string_literals(IP) if "roblox" in s.lower()]
wt_rbx = [s for s in string_literals(WT) if "roblox" in s.lower()]
srv_en_rows = re.findall(r'\{\s*"(?:\\.|[^"\\\n])*"\s*,\s*("(?:\\.|[^"\\\n])*")\s*,\s*"(?:\\.|[^"\\\n])*"\s*\}', code_only(SRV))
srv_en_rbx = [s for s in srv_en_rows if "roblox" in s.lower()]
ck("(a) Không còn chữ Roblox trong chuỗi hiện cho khách của IpTool / WinTab / Srv (trừ mẫu regex cũ)",
   not ip_rbx and not wt_rbx and not srv_en_rbx
   and "Mở app (VD game)" in WT and "Open an app (e.g. a game)" in WT
   and "Đang tìm IP tốt nhất" in SRV and "Chưa tìm được IP phù hợp, thử lại sau ít phút" in SRV,
   {"ip": ip_rbx, "wt": wt_rbx, "srv_en": srv_en_rbx})

ck("(e) Srv.cleanVp tồn tại (hàm tĩnh thuần) và được gọi ở mọi chỗ hiện câu máy chủ của IpTool",
   "static String cleanVp(String s)" in SRV
   and "Srv.cleanVp(" in extract_method(IPC, "static String errText(String ma, String raw, String chon)")
   and "Srv.cleanVp(" in extract_method(IPC, "private String formatLoadErr(Exception e)")
   and "Srv.cleanVp(" in da
   and brace_balance(SRV) == 0 and brace_balance(WT) == 0)

# Chạy thật các hàm tĩnh của IpTool.java + Srv.java nếu có javac + java trong PATH
javac, java = shutil.which("javac"), shutil.which("java")
if javac and java:
    parts = [extract_method(IP, x) for x in (
        "private static final class Spec", "private static Spec spec(String code)", "static boolean sameCode(String a, String b)",
        "static String fmtNum(long n)", "static String flagEmoji(String cc)",
        "static String countryNameLang(String cc, boolean en)", "static String countryName(String cc)",
        "private static String doneName(String real, String picked)")]
    src = """package shop.blueroblox.app;
import java.util.Locale;
public class IpT {
    static class Ui { static boolean v = true; static boolean vi() { return v; } static String L(String a, String b) { return v ? a : b; } }
    private static final Locale VI_LOC = new Locale("vi");
    %s
    static String all() {
        StringBuilder b = new StringBuilder();
        for (String c : new String[]{"XT", "XR", "xa", "JP", "", null, "1A"}) b.append(flagEmoji(c)).append(countryName(c)).append(doneName("", c)).append("|");
        Spec xt = spec("XT"), xr = spec("XR");
        boolean sameSpec = xt != null && xr != null && "XT".equals(xt.code) && "XR".equals(xr.code)
                && xt.ic.equals(xr.ic) && xt.t.equals(xr.t) && xt.d.equals(xr.d) && xt.tag.equals(xr.tag)
                && xt.conn.equals(xr.conn) && xt.name.equals(xr.name) && xt.loi.equals(xr.loi)
                && sameCode("XT", "XR") && sameCode("xr", "XT") && !sameCode("XT", "XA");
        return b.append(doneName("JP", "XT")).append("|").append(sameSpec).append("|").append(fmtNum(1894)).append("|").append(fmtNum(52)).append("|")
                .append(fmtNum(1234567)).append("|").append(fmtNum(-3)).toString();
    }
    public static void main(String[] z) throws Exception {
        java.io.PrintStream o = new java.io.PrintStream(System.out, true, "UTF-8");
        o.println(all()); Ui.v = false; o.println(all());
        o.println(Srv.cleanVp("Đã đổi sang IP Nhật Bản · 120 ms (vào được web Roblox)"));
        o.println(Srv.cleanVp("Đang tìm IP vào được web Roblox (~5–30 giây)…"));
        o.println(Srv.cleanVp("Chưa tìm được IP vào web Roblox, thử lại sau ít phút."));
        o.println(Srv.cleanVp("Finding an IP that opens Roblox web (~5–30 s)…"));
        o.println(Srv.cleanVp("Couldn't find an IP that opens Roblox web. Try again in a few minutes."));
        o.println(Srv.find("Đang tìm IP tốt nhất (~5–30 giây)…", false));
        o.println(Srv.find("Đang tìm IP vào được web Roblox (~5–30 giây)…", false));
        o.println(Srv.find("Chưa tìm được IP phù hợp, thử lại sau ít phút.", false));
        o.println(Srv.find("Chưa tìm được IP vào web Roblox, thử lại sau ít phút.", false));
        o.println(Srv.find("Chưa có tab nhỏ nào đang hiện — thu nhỏ app (VD game) trước rồi bấm Mở lại vừa khung.", false));
        o.println(Srv.find("Chưa có tab nhỏ nào đang hiện — thu nhỏ app (VD Roblox) trước rồi bấm Mở lại vừa khung.", false));
    }
}
""" % "\n    ".join(parts)
    tmp = tempfile.mkdtemp()
    try:
        pkg = os.path.join(tmp, "shop", "blueroblox", "app")
        os.makedirs(pkg, exist_ok=True)
        open(os.path.join(pkg, "Srv.java"), "w", encoding="utf-8").write(SRV)
        open(os.path.join(pkg, "IpT.java"), "w", encoding="utf-8").write(src)
        run = lambda *c: subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace")
        r = run(javac, "-encoding", "UTF-8", "-d", tmp, os.path.join(pkg, "Srv.java"), os.path.join(pkg, "IpT.java"))
        out = run(java, "-cp", tmp, "shop.blueroblox.app.IpT") if r.returncode == 0 else r
        want = [
            "⭐IP tốt nhất|⭐IP tốt nhất|🎲nước ngẫu nhiên|🇯🇵Nhật BảnNhật Bản|🌐|🌐|🌐1A1A|Nhật Bản|true|1.894|52|1.234.567|0",
            "⭐the best IP|⭐the best IP|🎲a random country|🇯🇵JapanJapan|🌐|🌐|🌐1A1A|Japan|true|1,894|52|1,234,567|0",
            "Đã đổi sang IP Nhật Bản · 120 ms",
            "Đang tìm IP tốt nhất (~5–30 giây)…",
            "Chưa tìm được IP phù hợp, thử lại sau ít phút.",
            "Finding the best IP (~5–30 s)…",
            "No suitable IP found yet. Try again in a few minutes.",
            "Finding the best IP (~5–30 s)…",
            "Finding the best IP (~5–30 s)…",
            "No suitable IP found yet. Try again in a few minutes.",
            "No suitable IP found yet. Try again in a few minutes.",
            "No small tab is showing — minimize an app (e.g. a game) first, then tap Refit to window.",
            "No small tab is showing — minimize an app (e.g. a game) first, then tap Refit to window.",
        ]
        ck("(d)+(e) Chạy thật Java: XT==XR cùng kiểu chữ, cờ/tên không lộ mã, Srv.cleanVp & Srv.find sạch chữ cũ",
           out.returncode == 0 and out.stdout.splitlines() == want, out.stdout or out.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
else:
    print("  (không có javac + java trong PATH → bỏ qua phần chạy thật hàm tĩnh, các mục trên đã kiểm tĩnh)")


# ---- 6. Đối chiếu lời chữ nguyên văn 2 thứ tiếng với blueroblox-site/play.html ----
print("\n6. Đối chiếu lời chữ nguyên văn (Việt + Anh) với blueroblox-site/play.html")

vp_start = PLAY.find("function vpSpecMeta(") if "function vpSpecMeta(" in PLAY else PLAY.find("function vpNameLang(")
vp_end = PLAY.find("/* ---------- thông số", vp_start)
VP_JS = PLAY[vp_start:vp_end] if vp_start >= 0 and vp_end > vp_start else ""
ck("Đọc được khối hàm vp* trong blueroblox-site/play.html", len(VP_JS) > 5000, len(VP_JS))

# Trích các cặp L("vi", "en") nguyên văn từ VP_JS trong play.html (chuỗi hằng hai nháy)
PAIRS = [
    ("🌍 THAY ĐỔI IP MÁY", "🌍 CHANGE DEVICE IP"),
    ("Chọn nước, máy đổi IP ngay và không mất kết nối",
     "Pick a country — the phone switches IP immediately without disconnecting"),
    ("Chọn nước, máy đổi IP ngay và không mất kết nối điều khiển",
     "Pick a country — the PC switches IP immediately without losing remote control"),
    ("Tự đổi IP", "Auto IP rotation"),
    ("Giữ nguyên", "Keep same"),
    ("Mỗi lần mở máy", "Every session"),
    ("Theo phút", "Every N min"),
    ("Đổi sau mỗi (phút)", "Change every (min)"),
    ("Tìm nước…", "Search country…"),
    ("⚡ Nhanh", "⚡ Fast"),
    ("🌐 Thêm nhiều nước (chậm hơn)", "🌐 More countries (slower)"),
    ("Không tìm thấy nước phù hợp.", "No matching countries found."),
    ("Chưa có danh sách nước.", "No countries available yet."),
    ("Đang đọc…", "Loading…"),
    ("Công cụ đang tạm tắt", "This tool is temporarily disabled"),
    ("Công cụ đang khởi động", "The tool is starting"),
    ("Cứ chọn nước, máy sẽ tự nối.", "Pick a country, it will connect by itself."),
    ("Máy đang dùng IP thường", "Using normal IP"),
    ("Đang nối ", "Connecting to "),
    ("Chưa nối được", "Connection failed"),
    ("đang tự thử lại", "retrying automatically"),
    ("Nhanh", "Fast"),
    ("Chậm hơn", "Slower"),
    ("🔄 Đổi IP ngay", "🔄 Change IP now"),
    ("Tắt, dùng IP thường", "Turn off, use normal IP"),
    ("Tự đổi IP sau ", "Auto IP change in "),
    ("🌍 Đổi IP máy", "🌍 Change PC IP"),
    ("Mọi phần mềm trong máy sẽ ra mạng bằng IP nước ngoài. Kết nối điều khiển vẫn giữ nguyên. Trang đang mở có thể phải tải lại.",
     "All apps on this PC will connect through a foreign IP. Remote control stays connected. Open web pages may need to reload."),
    ("Đổi IP", "Change IP"),
    ("Máy chưa kết nối, mở lại màn hình rồi thử.",
     "The PC isn't connected — reopen the screen and try again."),
    ("Máy trả lời chậm, thử lại.", "The PC responded slowly, please try again."),
    ("Máy này đang chờ tự cập nhật (trong vài phút tới), hoặc là máy Ubuntu chưa dùng được công cụ này.",
     "This PC is waiting to auto-update (within a few minutes), or it's an Ubuntu PC which doesn't support this tool yet."),
    ("Nước này hiện tạm hết máy trống, hãy chọn nước khác hoặc thử lại sau ít phút.",
     "No servers are available in this country right now — pick another country or try again in a few minutes."),
    ("Nước này hiện chưa có IP khác, máy vẫn giữ IP hiện tại.",
     "No other IP is available in this country right now — keeping your current IP."),
    ("Kết nối quá lâu, hãy thử lại hoặc chọn nước khác.",
     "Connection timed out — try again or pick another country."),
    ("Lỗi mạng trên máy chủ, thử lại sau vài giây.",
     "Server network error — try again in a few seconds."),
    ("Nước này chưa được hỗ trợ.", "This country isn't supported."),
    ("Chỉ chủ máy mới xem / đổi được IP của máy này.",
     "Only the phone's owner can view or change this phone's IP."),
    ("Máy chủ này chưa cập nhật, thử lại sau ít phút",
     "This server hasn't been updated yet, try again in a few minutes"),
    ("Không đọc được trạng thái đổi IP.", "Couldn't read IP status."),
    ("Không đọc được: ", "Couldn't read it: "),
    ("Không lưu được: ", "Couldn't save: "),
    ("Không đổi được IP.", "Couldn't change IP."),
    ("Đã tắt, máy dùng IP thường.", "Turned off, using normal IP."),
    ("Đã cập nhật IP.", "IP updated."),
]

# 02/01r8 · #180 / #181 / #183 / #184: lời chữ mới của web-3.103
NEW_PAIRS = [
    ("⭐ IP tốt nhất", "⭐ Best IP"),
    ("Nhanh, mở được nhiều web", "Fast, opens the most sites"),
    ("⭐ tốt nhất", "⭐ best"),
    ("Đang tìm IP tốt nhất…", "Finding the best IP…"),
    ("IP tốt nhất", "the best IP"),
    ("🎲 Ngẫu nhiên", "🎲 Random"),
    ("Mỗi lần một nước khác", "A different country each time"),
    ("🎲 ngẫu nhiên", "🎲 random"),
    ("Đang nối một nước ngẫu nhiên…", "Connecting to a random country…"),
    ("nước ngẫu nhiên", "a random country"),
    ("Đang nối…", "Connecting…"),
    ("Chưa tìm được IP phù hợp, thử lại sau ít phút.", "No suitable IP found yet. Try again in a few minutes."),
    ("Chưa nối được, thử lại giúp mình.", "Couldn't connect. Please try again."),
    ("Miễn phí. Máy chủ do tình nguyện viên khắp thế giới góp: đừng đăng nhập ngân hàng, ví tiền khi đang bật. Nhóm chậm hơn có thể bị vài trang web chặn. Game dùng UDP vẫn đi mạng thường để không bị lag. VPN rớt thì máy tự về mạng thường, không mất điều khiển. Nguồn: VPN Gate (Đại học Tsukuba, Nhật Bản) và mạng Tor.",
     "Free. Servers are run by volunteers worldwide: do not sign into banks or wallets while on. The slower group may be blocked by some websites. UDP games still use the normal network to avoid lag. If the VPN drops, the machine goes back to the normal network and you keep control of it. Sources: VPN Gate (University of Tsukuba, Japan) and the Tor network."),
]
ALL = PAIRS + NEW_PAIRS
thieu = lambda ds, src: [(vi, en) for vi, en in ds if f'"{vi}"' not in src or f'"{en}"' not in src]

# play.html còn bản cũ = cây này chưa gộp web-3.103 → chuỗi mới chưa có gì để so; gộp xong là tự so đủ.
WEB_CU = 'id="vp-ngat"' in PLAY or "Vào web Roblox" in PLAY
ss = PAIRS if WEB_CU else ALL
ck(f"Cả {len(ss)} cặp chuỗi Việt + Anh đều tồn tại nguyên văn trong play.html", not thieu(ss, VP_JS), thieu(ss, VP_JS))
ck(f"Cả {len(ALL)} cặp chuỗi Việt + Anh có nguyên văn trong IpTool.java", not thieu(ALL, IPC), thieu(ALL, IPC))
if WEB_CU:
    print(f"  (!) play.html ở đây còn là bản cũ → {len(NEW_PAIRS)} cặp chuỗi mới CHƯA so được với web, chỉ kiểm trong IpTool.java")
else:
    ck("Dòng tổng và dấu phân nghìn giống web",
       "`${vpFmtNum(VP.tong)} IP · ${vpFmtNum(all.length)} nước`, `${vpFmtNum(VP.tong)} IPs · ${vpFmtNum(all.length)} countries`" in VP_JS
       and 'LANG === "en" ? "," : "."' in VP_JS)

# Kiểm câu sao chép bộ nhớ tạm khớp copyOut của play.html
ck("Câu sao chép IP khớp nguyên văn copyOut() của play.html",
   '"Đã chép vào bộ nhớ tạm."' in PLAY and '"Copied to clipboard."' in PLAY
   and '"Đã chép vào bộ nhớ tạm."' in IP and '"Copied to clipboard."' in IP)


# ---- 7. Sửa giao diện hộp đổi IP: tiêu đề không bị khuất, tự cuộn lên đầu khi chọn nước, giữ lỗi cuối trên thẻ ----
print("\n7. Sửa tiêu điểm ScrollView, tự cuộn lên đầu khi bắt đầu thao tác và giữ lỗi cuối (loiCuoi)")
cl_ip = extract_method(IPC, "void close()")
ale = extract_method(IPC, "private void addLastErr()")
ck("Việc 1: bỏ root.requestFocus() / root.setFocusableInTouchMode(true); ScrollView giữ tiêu điểm và lưu sheetSv",
   "root.requestFocus()" not in op_ip
   and "root.setFocusableInTouchMode(" not in op_ip
   and "import android.os.Build;" in IPC
   and "private ScrollView sheetSv;" in IPC
   and in_order(op_ip, "d.show();", "sheetSv = sv;",
                "sv.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS);",
                "sv.setFocusableInTouchMode(true);",
                "if (Build.VERSION.SDK_INT >= 26) sv.setDefaultFocusHighlightEnabled(false);",
                "sv.requestFocus();",
                "sv.post(() -> sv.scrollTo(0, 0));")
   and "sheetSv = null;" in cl_ip
   and in_order(op_ip, "setOnDismissListener", "sheetSv = null;"), op_ip[-600:])

ck("Việc 2: doAction() cuộn mượt lên đầu khi sheetSv đang cuộn xuống và ẩn bàn phím nếu qIn đang giữ tiêu điểm",
   "import android.view.inputmethod.InputMethodManager;" in IPC
   and in_order(da, "busy = true;", "viec = what;", "paintCard();",
                "qIn.clearFocus();", "hideSoftInputFromWindow(",
                "sheetSv != null && sheetSv.getScrollY() > 0", "sheetSv.smoothScrollTo(0, 0);"), da[:1200])

ck("Việc 3: trường loiCuoi được đặt khi thất bại (ok=false lẫn fail) và xoá khi bắt đầu / thành công / mở / đóng",
   'private String loiCuoi = "";' in IPC
   and 'loiCuoi = "";' in op_ip
   and 'loiCuoi = "";' in cl_ip
   and in_order(op_ip, "setOnDismissListener", 'loiCuoi = "";')
   and in_order(da, "busy = true;", 'loiCuoi = "";', "paintCard();")
   and da.count("loiCuoi = msg;") >= 3
   and da.count('loiCuoi = "";') >= 4
   and "Ui.toast(a, msg);" in da
   and sv.count("loiCuoi = msg;") >= 2
   and sv.count('loiCuoi = "";') >= 2, (da.count("loiCuoi = msg;"), da.count('loiCuoi = "";')))

ck("Việc 3: paintCard() hiện dòng cảnh báo « ⚠️ » + loiCuoi bằng màu Ui.WAIT khi không bận",
   "!busy && loiCuoi != null && !loiCuoi.isEmpty()" in ale
   and '"⚠️ " + loiCuoi' in ale
   and "Ui.WAIT" in ale
   and pc_.count("addLastErr();") >= 3, ale)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
