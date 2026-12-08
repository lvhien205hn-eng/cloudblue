# -*- coding: utf-8 -*-
"""08/12f — ROM GỐC TỰ NHẬP KHO + NÚT « 🛠 TỰ LÀM HẾT » (chủ 08/12 21:21 / 21:23):
  1. realphone: rom_code · rom_page_url · _rom_part · tar_md5_ok · rom_zip_candidates (đúng mã, ≥ 200 MB, tải xong) ·
     rom_import_zip (đúng máy → vào kho; sai máy / sai MD5 / thiếu AP → kho giữ nguyên; khoá chống chạy chồng)
  2. device_checklist: việc « Thiếu ROM gốc » có url trang tải + cách làm mới (tải về Downloads là xong)
  3. cai-may-that.pyw 08/12d: auto_next_step chọn đúng việc kế tiếp · có nút Tự làm hết / Mở trang tải / Nhập ROM / Mở kho
  4. cloudphoned: _rom_autoimport nhập zip đúng máy, nhớ zip lỗi · _real_publish_check gọi khi thiếu ROM · web có nút 🌐 Mở trang tải
Chạy: python3 .github/win-check/test_0812_romauto.py — không mạng / adb."""
import ast, hashlib, importlib.util, io, os, subprocess, sys, tempfile, time, zipfile
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:500])


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8-sig") as f:
        return f.read()


import realphone as rp  # noqa: E402

print("1. realphone — ROM gốc")
ck("rom_code SM-G930K → G930K", rp.rom_code("SM-G930K") == "G930K" and rp.rom_code("g930k") == "G930K")
ck("rom_page_url", rp.rom_page_url("G930K") == "https://samfw.com/firmware/SM-G930K" and rp.rom_page_url("") == "")
ck("_rom_part nhận BL / AP / CP / CSC / HOME_CSC", [rp._rom_part(x) for x in (
    "BL_G930KKKU2ESD1.tar.md5", "AP_G930KKKU2ESD1_CL1.tar.md5", "CP_x.tar", "CSC_KTC.tar.md5", "HOME_CSC_KTC.tar.md5", "readme.txt")]
   == ["BL", "AP", "CP", "CSC", "HOME_CSC", ""])


def tarmd5(name, payload=b"x" * 5000, bad=False):
    h = hashlib.md5(payload).hexdigest()
    if bad:
        h = "0" * 32
    return payload + f"{h}  {name}\n".encode()


tmp = tempfile.mkdtemp(prefix="cbrom_")
p_ok = os.path.join(tmp, "AP_ok.tar.md5"); open(p_ok, "wb").write(tarmd5("AP_ok.tar"))
p_bad = os.path.join(tmp, "AP_bad.tar.md5"); open(p_bad, "wb").write(tarmd5("AP_bad.tar", bad=True))
ck("tar_md5_ok: md5 đúng → True · sai → False · .tar thường → True",
   rp.tar_md5_ok(p_ok) is True and rp.tar_md5_ok(p_bad) is False and rp.tar_md5_ok(os.path.join(tmp, "x.tar")) is True)


def mkzip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for n, data in files.items():
            z.writestr(n, data)


dl = os.path.join(tmp, "Downloads"); os.makedirs(dl)
repo = os.path.join(tmp, "kho-rom")
good = os.path.join(dl, "SAMFW.COM_SM-G930K_KTC_G930KKKU2ESD1_fac.zip")
mkzip(good, {"G930K/BL_G930KKKU2ESD1.tar.md5": tarmd5("BL_G930KKKU2ESD1.tar"),
             "G930K/AP_G930KKKU2ESD1_CL1.tar.md5": tarmd5("AP_G930KKKU2ESD1_CL1.tar", b"a" * 9000),
             "G930K/CP_G930KKKU2ESD1.tar.md5": tarmd5("CP_G930KKKU2ESD1.tar"),
             "G930K/HOME_CSC_KTC_G930K.tar.md5": tarmd5("HOME_CSC_KTC_G930K.tar"),
             "G930K/readme.txt": b"hi"})
old = time.time() - 600
os.utime(good, (old, old))
with mock.patch.object(rp, "ROM_MIN_ZIP", 1):
    c1 = rp.rom_zip_candidates([dl, os.path.join(tmp, "khong-co")], "SM-G930K")
    open(good + ".crdownload", "w").close()
    c2 = rp.rom_zip_candidates([dl], "SM-G930K")
    os.remove(good + ".crdownload")
    c3 = rp.rom_zip_candidates([dl], "SM-G930K", now=old + 10)
    c4 = rp.rom_zip_candidates([dl], "SM-G960F")
c5 = rp.rom_zip_candidates([dl], "SM-G930K")
ck("tìm thấy zip đúng mã máy (thư mục thiếu không lỗi)", c1 == [good], c1)
ck("còn .crdownload (đang tải) → chưa lấy", c2 == [])
ck("vừa đổi < 60 giây → chưa lấy", c3 == [])
ck("mã máy khác → không lấy", c4 == [])
ck("zip < 200 MB (mặc định) → không phải ROM", c5 == [])

logs = []
r = rp.rom_import_zip(good, "SM-G930K", repo, log=logs.append)
dst = os.path.join(repo, "SM-G930K")
ck("nhập zip đúng máy → 4 file vào kho-rom\\SM-G930K", r["ok"] and sorted(os.listdir(dst)) == sorted(
    ["BL_G930KKKU2ESD1.tar.md5", "AP_G930KKKU2ESD1_CL1.tar.md5", "CP_G930KKKU2ESD1.tar.md5", "HOME_CSC_KTC_G930K.tar.md5"]), (r, os.listdir(dst)))
ck("rom_present thấy ROM sau khi nhập", rp.rom_present([repo], "SM-G930K") is True)
ck("không bỏ file rác / thư mục tạm / khoá", not any(f.startswith(".") or f.endswith(".txt") for f in os.listdir(dst)))

wrong = os.path.join(dl, "SM-G930K_nham.zip")
mkzip(wrong, {"AP_G960FXXU9FUG2.tar.md5": tarmd5("AP_G960FXXU9FUG2.tar")})
r2 = rp.rom_import_zip(wrong, "SM-G930K", repo)
ck("zip ROM máy khác → từ chối, kho giữ nguyên", not r2["ok"] and "máy khác" in r2["why"] and "AP_G930KKKU2ESD1_CL1.tar.md5" in os.listdir(dst), r2)
badz = os.path.join(dl, "SM-G930K_hong.zip")
mkzip(badz, {"AP_G930KXXX.tar.md5": tarmd5("AP_G930KXXX.tar", bad=True)})
r3 = rp.rom_import_zip(badz, "SM-G930K", repo)
ck("sai MD5 → từ chối, kho giữ nguyên bộ cũ", not r3["ok"] and "MD5" in r3["why"] and "AP_G930KKKU2ESD1_CL1.tar.md5" in os.listdir(dst), r3)
noap = os.path.join(dl, "SM-G930K_noap.zip"); mkzip(noap, {"x.txt": b"1"})
ck("zip không có AP_ → từ chối", "AP_" in rp.rom_import_zip(noap, "SM-G930K", repo)["why"])
open(os.path.join(dst, ".dang-nhap"), "w").close()
ck("đang có tiến trình khác nhập → không chạy chồng", "tiến trình khác" in rp.rom_import_zip(good, "SM-G930K", repo)["why"])
os.remove(os.path.join(dst, ".dang-nhap"))
ck("zip hỏng → báo lỗi, không văng", not rp.rom_import_zip(p_ok, "SM-G930K", repo)["ok"])

print("\n2. device_checklist — thiếu ROM có link trang tải")
c = rp.device_checklist({"usb_state": "device", "model": "SM-G930K", "rooted": False, "in_kho": True, "has_baseline": True,
                         "home": rp.LAUNCHER_PKG + "/.H", "romtool_ok": True, "rom_ok": False, "rom_dir": "K", "battery": 80, "oem_unlock": "1"})
m = [x for x in c["miss"] if x["t"].startswith("Thiếu ROM gốc")]
ck("việc Thiếu ROM có url + cách làm « tải về Downloads, tự nhập »", m and m[0].get("url") == "https://samfw.com/firmware/SM-G930K"
   and "Downloads" in m[0]["how"] and "tự" in m[0]["how"], c)
ck("việc khác không có url thừa", all("url" not in x for x in c["miss"] if not x["t"].startswith("Thiếu ROM")))

print("\n3. cai-may-that.pyw 08/12d — Tự làm hết")
src = rd("windows/cai-may-that.pyw")
tree = ast.parse(src)
g = {"os": os, "time": time}
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in ("auto_next_step", "rom_dl_dirs"):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "cmt", "exec"), g)
ans = g["auto_next_step"]
M = lambda *ts: {"miss": [{"t": t, "how": "h"} for t in ts], "ok": []}
ck("USB chưa cho phép → làm tay trên điện thoại", ans({}, M("Máy chưa cho phép Gỡ lỗi USB (unauthorized)"))[0] == "manual")
ck("chưa vào kho → add", ans({}, M("Chưa có trong kho"))[0] == "add")
ck("chưa chuẩn bị → prep", ans({}, M("Chưa chuẩn bị máy (chưa cài CloudBlue Home / chưa tắt app thừa)"))[0] == "prep")
ck("màn chính sai → home", ans({}, M("Màn chính chưa phải CloudBlue (x)"))[0] == "home")
ck("thiếu ROM → rom", ans({}, M("Thiếu ROM gốc SM-G930K trong kho ROM"))[0] == "rom")
ck("pin thấp → wait", ans({}, M("Pin 40% — chưa đủ để flash"))[0] == "wait")
ck("đủ điều kiện root → root", ans({}, M("Chưa root — đủ điều kiện, hệ thống đang / sẽ tự root"))[0] == "root")
ck("khách thuê / OEM / bản Mỹ → làm tay", all(ans({}, M(t))[0] == "manual" for t in (
    "Đang có khách thuê → chưa root", "Chưa bật « Mở khoá OEM » (OEM unlock)", "Bản Mỹ / Canada (SM-G960U) khoá bootloader")))
ck("hết việc, kho chưa ready → verify · đã ready → done",
   ans({"db": {"status": "new"}}, M())[0] == "verify" and ans({"db": {"status": "ready"}}, M())[0] == "done")
ck("không đọc được kho → làm tay", ans({}, M("Chưa có trong kho"), db_ok=False)[0] == "manual")
ck("rom_dl_dirs: mặc định Downloads + Desktop · đọc ROM_DL_DIRS",
   [os.path.basename(x) for x in g["rom_dl_dirs"]({})] == ["Downloads", "Desktop"] and g["rom_dl_dirs"]({"ROM_DL_DIRS": "D:\\a;E:\\b"}) == ["D:\\a", "E:\\b"])
ck("có nút Tự làm hết / Mở trang tải ROM / Nhập ROM đã tải / Mở kho ROM + bản 08/12d",
   all(x in src for x in ("🛠 Tự làm hết việc còn thiếu", "🌐 Mở trang tải ROM", "📥 Nhập ROM đã tải", "📂 Mở kho ROM", 'VER = "08/12d"')))
ck("root vẫn qua act_root (hỏi xác nhận xoá máy, ROM Tool chạy ngầm)", 'elif act == "root":' in src and "def act_root" in src and "askyesno" in src)

print("\n4. cloudphoned + web")
cpd_src = rd("cloudphoned.py")
ck("cloudphoned: ROM_DL_DIRS + _rom_autoimport gọi khi thiếu ROM", "def _rom_autoimport" in cpd_src
   and "if rom_ok is False and _rom_autoimport(model, sr):" in cpd_src)
tree = ast.parse(cpd_src)
fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_rom_autoimport"][0]
calls = []
ns = {"os": os, "realphone": rp, "ROM_REPO": repo, "ROMTOOL_DIR": "", "ROM_DL_DIRS": [dl], "_ROM_IMP": {"bad": {}},
      "NODE_ID": "win99", "notify": lambda t: calls.append(t), "print": lambda *a, **k: None}
exec(compile(ast.Module(body=[fn], type_ignores=[]), "cpd", "exec"), ns)
import shutil
shutil.rmtree(dst)
for z in (wrong, badz, noap):
    os.utime(z, (old, old))
with mock.patch.object(rp, "ROM_MIN_ZIP", 1):
    ok1 = ns["_rom_autoimport"]("SM-G930K", "ce07")
ck("_rom_autoimport: nhập zip đúng máy (bỏ qua zip lỗi) → True + báo admin", ok1 is True and rp.rom_present([repo], "SM-G930K") and any("đã tự nhập" in t for t in calls), calls)
ck("zip lỗi được nhớ (không thử lại mãi)", len(ns["_ROM_IMP"]["bad"]) >= 1)
web = rd("blueroblox-site/index.html")
ck("web: việc có url → nút 🌐 Mở trang tải (chỉ https)", "🌐 Mở trang tải" in web and "m.url && /^https:\\/\\//.test(m.url)" in web)

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)
