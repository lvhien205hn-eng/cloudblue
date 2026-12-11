# -*- coding: utf-8 -*-
"""11/12e — #90 · XẾP CHỖ THEO TỪNG MÁY CHỦ (SQL v95: cloudphone_status trả thêm "rooms" = [[RAM trống, nhân trống], …]).
   Khách hỏi "sao lúc tạo nhanh lúc tạo mãi ko xong": đơn 16GB qua được bước kiểm TỔNG chỗ trống nhưng không máy chủ nào nhận
   → treo 10 phút → "chưa nhận đơn — đã hoàn tiền". Web / app Android / app PC giờ đếm số máy xếp được ở TỪNG máy chủ.
   Chạy:  python .github/app-check/test_cp_rooms.py [thư mục gốc repo]"""
import json, os, re, shutil, subprocess, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read().replace("\r\n", "\n")
AJ = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
MA = open(os.path.join(AJ, "MainActivity.java"), encoding="utf-8").read()
SW = open(os.path.join(AJ, "SwitchAndroid.java"), encoding="utf-8").read()
CF = open(os.path.join(AJ, "CpFit.java"), encoding="utf-8").read()

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:600])

# Phòng mẫu (số thật lúc 11/12 13:50, Android 12): máy chủ trống nhất về RAM chỉ còn 5,9 nhân
R12 = [[18.9, 5.9], [14.5, 18.9], [9.5, 1.9], [7.5, 21.9], [3.5, 12.9], [1.5, 10.9]]
CASES = [  # (rooms | None, free_ram, free_cpu, ram, cpu, qty) → số máy xếp được (None = so tổng), xếp được?
    (R12, 40.3, 79, 16, 10, 1, 0, False),       # đơn của khách 11/12: TỔNG đủ (40GB · 79 nhân) mà không máy chủ nào nhận
    (R12, 40.3, 79, 16, 16, 1, 0, False),
    (R12, 40.3, 79, 8, 6, 1, 1, True),          # gói test 8GB · 6 nhân → máy chủ 14,5/18,9
    (R12, 40.3, 79, 12, 8, 1, 1, True),
    (R12, 40.3, 79, 4, 4, 5, 8, True),          # 1 + 3 + 0 + 1 + 0 + 0 = … (4/4: 1·3·0·1·0·0 → xem dưới)
    (R12, 40.3, 79, 4, 4, 9, 8, False),
    ([], 40.3, 79, 2, 2, 1, 0, False),          # rooms rỗng = mọi máy chủ đầy
    ([[16.0, 10.0]], 99, 99, 16, 10, 1, 1, True),   # vừa khít (SQL đã trừ dư) → nhận
    ([[15.9, 99]], 99, 99, 16, 4, 1, 0, False),
    (None, 40.3, 79, 16, 10, 1, None, True),    # SQL cũ chưa có rooms → so tổng như trước
    (None, 10, 79, 16, 10, 1, None, False),
]
# tính lại số mong đợi cho ca 4/4 (để bảng ở trên không phải tự cộng tay)
def slots_py(rs, r, c):
    return sum(max(0, min(int((x[0] + 1e-6) // max(r, 0.01)), int((x[1] + 1e-6) // max(c, 0.01)))) for x in rs)
CASES = [(rs, fr, fc, r, c, q, (slots_py(rs, r, c) if rs is not None else None), ((slots_py(rs, r, c) >= q) if rs is not None else not (fr < r * q or fc < c * q)))
         if (r, c) == (4, 4) else (rs, fr, fc, r, c, q, n, ok) for rs, fr, fc, r, c, q, n, ok in CASES]

print("1. web — cpSlots / cpFits / cpRoomTxt chạy bằng node")
m = re.search(r"function cpSlots\(a, ram, cpu\) \{.*?\nfunction cpRoomTxt\(a, ram, cpu\) \{.*?\n\}\n", WEB, re.S)
ck("trích được cpSlots / cpFits / cpRoomTxt", bool(m))
node = shutil.which("node")
if m and node:
    js = "const L = (vi, en) => vi;\n" + m.group(0) + "\nconst C = " + json.dumps(CASES) + ";\n" + r"""
const out = C.map(([rs, fr, fc, r, c, q]) => { const a = { free_ram: fr, free_cpu: fc }; if (rs) a.rooms = rs; return [cpSlots(a, r, c), cpFits(a, r, c, q)]; });
const t1 = cpRoomTxt({ rooms: [[18.9, 5.9], [14.5, 18.9]] }, 16, 10), t2 = cpRoomTxt({ rooms: [] }, 16, 10), t3 = cpRoomTxt({ free_ram: 7.9, free_cpu: 3 }, 8, 4);
console.log(JSON.stringify({ out, t1, t2, t3 }));"""
    td = tempfile.mkdtemp(); f = os.path.join(td, "t.js"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run([node, f], capture_output=True, text=True, encoding="utf-8")
    shutil.rmtree(td, ignore_errors=True)
    try: res = json.loads(r.stdout)
    except Exception: res = None; ck("node chạy được", False, r.stderr)
    if res:
        bad = [(i, CASES[i][3:6], res["out"][i], CASES[i][6:]) for i in range(len(CASES))
               if res["out"][i][0] != CASES[i][6] or res["out"][i][1] != CASES[i][7]]
        ck(f"{len(CASES)} ca: đơn 16GB·10 nhân của khách bị báo hết chỗ dù TỔNG đủ · gói test 8/6 qua · SQL cũ so tổng", not bad, bad)
        ck("chữ báo: máy chủ trống nhất (14GB · 18 nhân cho 16/10) · rooms rỗng · SQL cũ",
           "máy chủ trống nhất còn 14GB RAM · 18 nhân" in res["t1"] and "đã đầy" in res["t2"] and "Chỉ còn trống 7GB RAM · 3 nhân" in res["t3"], res)
elif not node:
    print("  (bỏ qua phần node: máy không có node)")

print("2. web — mọi chỗ kiểm chỗ trống của khách dùng cpFits")
ck("cpAndWhy · gói (cpTierAnds) · đổi Android · cpAnyRoom đều gọi cpFits",
   'return cpFits(a, Math.min(cpSel.ram, l.ram), Math.min(cpSel.cpu, l.cpu), q) ? "" : "full";' in WEB
   and 'cpFits(a, +t.ram, +t.cpu, q) ? "" : "full"' in WEB
   and 'const c = cfg(v); return cpFits(a, c.ram, c.cpu, 1) ? "" : "full";' in WEB
   and "cpFits(a, p.min_ram, p.min_cpu, 1)" in WEB)
ck("cpBlocked: đếm số máy xếp được trước khi cho thanh toán (SQL cũ → so tổng như trước)",
   "const nSl = cpSlots(as, cpSel.ram, cpSel.cpu);" in WEB and "if (nSl == null && (cpSel.ram * cpSel.qty > +as.free_ram" in WEB)
ck("2 chỗ ghi chú 'Hết chỗ' dùng cpRoomTxt", WEB.count("cpRoomTxt(a, Math.min(cpSel.ram, cpAndLim(v).ram), Math.min(cpSel.cpu, cpAndLim(v).cpu))") == 2)
left = [x for x in re.findall(r".{60}\+a\.free_ram <.{40}", WEB)]
ck("không còn chỗ khách nào so thẳng +a.free_ram < … (chỉ còn bảng admin / SQL cũ)", not left, left)

print("3. app PC — and_slots / and_why / check")
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
_tmp = tempfile.mkdtemp(); os.environ["APPDATA"] = _tmp; os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN
def st_of(rs, fr, fc):
    a = {"online": True, "free_ram": fr, "free_cpu": fc}
    if rs is not None: a["rooms"] = rs
    return {"android": {"12": a}}
bad = []
for rs, fr, fc, r, c, q, n, ok in CASES:
    st = st_of(rs, fr, fc)
    got_n = B.and_slots(st, "12", r, c)
    if got_n != n: bad.append(("slots", r, c, got_n, n))
    w = B.and_why(st, "12", r, c)
    want_w = "" if (n >= 1 if n is not None else not (fr < r or fc < c)) else "full"
    if w != want_w: bad.append(("why", r, c, w, want_w))
ck("and_slots / and_why khớp đủ các ca như web", not bad, bad)
ck("and_best_room chọn máy chủ gần vừa nhất (14,5 / 18,9 cho 16GB · 10 nhân) · không rooms → None",
   B.and_best_room(st_of(R12, 1, 1), "12", 16, 10) == (14.5, 18.9) and B.and_best_room(st_of(None, 1, 1), "12", 16, 10) is None)
ck("máy chủ bảo trì vẫn 'off' (không bị rooms che)", B.and_why({"android": {"12": {"online": False, "rooms": [[99, 99]]}}}, "12", 4, 4) == "off")
PC = open(os.path.join(ROOT, "pc-client", "bluepc.py"), encoding="utf-8").read()
ck("OrderDlg.check đếm theo and_slots trước, SQL cũ mới so tổng",
   'n = and_slots(st, s["android"], s["ram"], s["cpu"])' in PC and 'if n is None and (s["ram"] * qty > r[1] or s["cpu"] * qty > r[2]):' in PC)
en = [("Máy chủ Android 12 chỉ còn chỗ cho 2 máy 8GB · 6 nhân — chọn ít máy hơn, cấu hình nhỏ hơn hoặc bản Android khác.",
       "Android 12 servers only have room for 2 phone(s) of 8GB · 6 cores — choose fewer phones, a smaller setup or another Android version."),
      ("Chưa máy chủ Android 12 nào còn đủ chỗ cho máy 16GB · 10 nhân — máy chủ trống nhất còn 14GB RAM · 18 nhân — chọn cấu hình nhỏ hơn hoặc bản Android khác.",
       "No Android 12 server has room for a 16GB · 10-core phone — the emptiest server has 14GB RAM · 18 cores free — choose a smaller setup or another Android version."),
      ("Chưa máy chủ Android 15 nào còn đủ chỗ cho máy 16GB · 16 nhân — chọn cấu hình nhỏ hơn hoặc bản Android khác.",
       "No Android 15 server has room for a 16GB · 16-core phone — choose a smaller setup or another Android version.")]
bad_tr = [(vi, EN.tr(vi)) for vi, exp in en if EN.tr(vi) != exp]
ck("bluepc_en dịch đủ 3 câu báo mới", not bad_tr, bad_tr)

print("4. app Android — CpFit (kiểm tĩnh; biên dịch thật ở CI app-check)")
ck("CpFit.java: slots đọc optJSONArray(\"rooms\") · -1 khi chưa có · floor((x + 1e-6) / r0) · fits so tổng khi chưa có rooms",
   'optJSONArray("rooms")' in CF and "return -1;" in CF and "Math.floor((fr + 1e-6) / r0)" in CF
   and 'a.optDouble("free_ram", 0) < ram * k' in CF and "static boolean fits(JSONObject a, double ram, double cpu, int q)" in CF)
ck("MainActivity.andWhy + check() và SwitchAndroid.why dùng CpFit",
   MA.count('return CpFit.fits(a, ram, cpu, 1) ? "" : "full";') == 1
   and "if (!CpFit.fits(a, sRam, sCpu, q)) return CpFit.why(a, sAnd, sRam, sCpu, q);" in MA
   and SW.count('return CpFit.fits(a, ram, cpu, 1) ? "" : "full";') == 1)
ck("Android không còn so thẳng free_ram < ram ở andWhy / SwitchAndroid.why",
   'a.optDouble("free_ram", 0) < ram ||' not in MA and 'a.optDouble("free_ram", 0) < ram ||' not in SW)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
