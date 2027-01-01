# -*- coding: utf-8 -*-
"""31/12r2 · #143 (chỉ máy thật) — Chữ dấu rời (Unicode tổ hợp) trên nút CH Play.
Google viết chữ trên nút CH Play bằng dấu rời (vd "Ca\\u0300i đă\\u0323t" thay vì "Cài đặt") nên so với hằng NFC trước đây không khớp.
Kiểm (không chạy adb / không mạng):
  1. byte thật từ máy thật ("Cài đặt" dấu rời) là nút duy nhất trên trang (text và content-desc) → play_say == "ok"
  2. mọi câu tiếng Việt trong _PLAY_DEVICE / _PLAY_COUNTRY / _PLAY_MISSING / _PLAY_HAVE_EQ / _PLAY_OK_EQ / _PLAY_OK_PRE / _PLAY_LOGIN_EQ:
     NFC == NFD == dạng trộn (chỉ tách dấu thanh, giữ liền ă â ê ô ơ ư đ) và khác ""
  3. 2 cụm mới trong _PLAY_DEVICE ("không hoạt động trên thiết bị", "won't work for your device")
  4. dấu cách cứng \\u00a0, nhiều khoảng trắng, ký tự rộng 0 (\\u200b/\\u200e/\\u200f/\\ufeff) → "ok"; _play_norm(None/"") → ""
  5. thứ tự ưu tiên khi trộn câu dấu rời; câu có chữ "cài đặt" ở ngữ cảnh khác không nhận bừa là "ok"
  6. g-petit ghi rõ Galaxy S10 trở lên (vi/en) + play_msg
  7. nguồn: cb-gen >= 2026123102, VER 31/12r2, MUST có _play_norm, không có \\r\\n
Chạy: python .github/win-check/test_3112r2_chu_dau_roi.py"""
import importlib.util, os, re, sys, unicodedata

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  OK:", name, flush=True)
    else:
        print("  HỎNG:", name, "→", str(extra)[:1000], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def xml_of(*nodes):
    """Dựng XML uiautomator giả: mỗi phần tử là chuỗi (text) hoặc tuple (text, content-desc)."""
    parts = ['<?xml version="1.0" encoding="UTF-8"?><hierarchy rotation="0">']
    for it in nodes:
        if isinstance(it, tuple):
            t, d = it
        else:
            t, d = it, ""
        parts.append(f'<node index="0" text="{t}" content-desc="{d}" class="android.widget.TextView" />')
    parts.append("</hierarchy>")
    return "".join(parts)


_VOWEL_MODS = frozenset(("\u0302", "\u0306", "\u031b"))         # â ê ô · ă · ơ ư
_TONE_MARKS = frozenset(("\u0300", "\u0301", "\u0303", "\u0309", "\u0323"))  # huyền sắc ngã hỏi nặng


def tach_dau_thanh(s):
    """Dạng trộn giống CH Play: chỉ tách dấu thanh rời ra, còn ă â ê ô ơ ư đ giữ liền."""
    nfd = unicodedata.normalize("NFD", s)
    out = []
    i, n = 0, len(nfd)
    while i < n:
        base = nfd[i]
        i += 1
        mods, tones, other = [], [], []
        while i < n and unicodedata.combining(nfd[i]):
            ch = nfd[i]
            if ch in _VOWEL_MODS:
                mods.append(ch)
            elif ch in _TONE_MARKS:
                tones.append(ch)
            else:
                other.append(ch)
            i += 1
        out.append(unicodedata.normalize("NFC", base + "".join(mods) + "".join(other)) + "".join(tones))
    return "".join(out)


RT = load("realtools_3112r2", "windows/realtools.py")

print("1. Byte thật từ CH Play trên máy thật (nút duy nhất trên trang)")
REAL_CAI_DAT = bytes.fromhex("4361cc806920c491c483cca374").decode("utf-8")
ck("dạng trộn tự dựng khớp byte thật của Google", tach_dau_thanh("Cài đặt") == REAL_CAI_DAT, repr(REAL_CAI_DAT))
ck("nút dấu rời duy nhất trong text (+ Candy Crush Saga / King / 86 MB) → ok",
   RT.play_say(xml_of("Candy Crush Saga", "King", "86 MB", REAL_CAI_DAT)) == "ok",
   RT.play_say(xml_of("Candy Crush Saga", "King", "86 MB", REAL_CAI_DAT)))
ck("nút dấu rời duy nhất trong content-desc (+ Candy Crush Saga / King / 86 MB) → ok",
   RT.play_say(xml_of("Candy Crush Saga", "King", "86 MB", ("", REAL_CAI_DAT))) == "ok",
   RT.play_say(xml_of("Candy Crush Saga", "King", "86 MB", ("", REAL_CAI_DAT))))

print("2. Mọi câu tiếng Việt trong các bảng hằng CH Play (NFC == NFD == trộn != '')")
BANG = (
    ("_PLAY_DEVICE", RT._PLAY_DEVICE, "device"),
    ("_PLAY_COUNTRY", RT._PLAY_COUNTRY, "country"),
    ("_PLAY_MISSING", RT._PLAY_MISSING, "missing"),
    ("_PLAY_HAVE_EQ", RT._PLAY_HAVE_EQ, "have"),
    ("_PLAY_OK_EQ", RT._PLAY_OK_EQ, "ok"),
    ("_PLAY_OK_PRE", RT._PLAY_OK_PRE, "ok"),
    ("_PLAY_LOGIN_EQ", RT._PLAY_LOGIN_EQ, "login"),
)
for ten, ds, mong in BANG:
    vi = [s for s in ds if any(ord(c) > 127 for c in s)]
    ck(f"{ten}: có ít nhất 1 câu tiếng Việt", len(vi) > 0, ds)
    for s in vi:
        nfc = unicodedata.normalize("NFC", s)
        nfd = unicodedata.normalize("NFD", s)
        tron = tach_dau_thanh(s)
        r_nfc = RT.play_say(xml_of(nfc))
        r_nfd = RT.play_say(xml_of(nfd))
        r_tron = RT.play_say(xml_of(tron))
        ck(f"{ten}: « {s} » → {mong} (NFC/NFD/trộn khớp và khác '')",
           r_nfc == r_nfd == r_tron == mong and r_nfc != "",
           (r_nfc, r_nfd, r_tron))

ck("_PLAY_DEVICE thêm 2 cụm mới (vi + en)",
   RT.play_say(xml_of("Ứng dụng này không hoạt động trên thiết bị của bạn.")) == "device"
   and RT.play_say(xml_of(tach_dau_thanh("Ứng dụng này không hoạt động trên thiết bị của bạn."))) == "device"
   and RT.play_say(xml_of("This app won't work for your device.")) == "device"
   and RT.play_say(xml_of("This app won&#8217;t work for your device.")) == "device")

print("3. Dấu cách cứng, khoảng trắng thừa, ký tự rộng 0 & _play_norm")
for mau in ("Cài\u00a0đặt", " Cài  đặt ", "Cài đặt\u200b", "Cài\u200e đặt\u200f", "\ufeff" + REAL_CAI_DAT):
    ck(f"{mau!r} → ok", RT.play_say(xml_of(mau)) == "ok", RT.play_say(xml_of(mau)))
ck("_play_norm(None) và _play_norm('') không lỗi, trả ''",
   RT._play_norm(None) == "" and RT._play_norm("") == "" and RT._play_norm("  \u200b\u00a0 ") == "")

print("4. Thứ tự ưu tiên khi trộn dấu rời & không nhận bừa")
ck("nút dấu rời Cài đặt + câu không tương thích với dấu rời → device",
   RT.play_say(xml_of(REAL_CAI_DAT, tach_dau_thanh("Ứng dụng này không tương thích với thiết bị của bạn."))) == "device")
ck("Gỡ cài đặt dấu rời + Chơi → have",
   RT.play_say(xml_of(tach_dau_thanh("Gỡ cài đặt"), "Chơi")) == "have")
ck("Quản lý cài đặt / Cài đặt chung một mình KHÔNG ra ok",
   RT.play_say(xml_of("Quản lý cài đặt")) == ""
   and RT.play_say(xml_of(tach_dau_thanh("Quản lý cài đặt"))) == ""
   and RT.play_say(xml_of("Cài đặt chung")) == ""
   and RT.play_say(xml_of(tach_dau_thanh("Cài đặt chung"))) == "")

print("5. g-petit (Galaxy S10 trở lên)")
APP_P = next(g for g in RT.KHO_GAMES if g["id"] == "g-petit")
ck("g-petit desc/alt và desc_en/alt_en đều có S10",
   "S10" in APP_P["desc"] and "S10" in APP_P["alt"]
   and "S10" in APP_P["desc_en"] and "S10" in APP_P["alt_en"], APP_P)
ok_vi, msg_vi = RT.play_msg(APP_P, "device", "SM-G965F", False)
ck("play_msg(g-petit, device, SM-G965F) bản vi đúng ý",
   ok_vi is False and "S10" in msg_vi and "SM-G965F" in msg_vi and "không phải lỗi máy" in msg_vi,
   (ok_vi, msg_vi))
ok_en, msg_en = RT.play_msg(APP_P, "device", "SM-G965F", True)
ck("play_msg(g-petit, device, SM-G965F) bản en đúng ý",
   ok_en is False and "S10" in msg_en and "SM-G965F" in msg_en and "not a fault of the phone" in msg_en,
   (ok_en, msg_en))

print("6. Nguồn, số đời, VER, MUST & xuống dòng LF")
S_RT = rd("windows/realtools.py")
S_MT = rd("realphone/sua-may-that.py")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("realtools.py và sua-may-that.py cb-gen >= 2026123102",
   gen(S_RT) >= 2026123102 and gen(S_MT) >= 2026123102,
   (gen(S_RT), gen(S_MT)))
ck('VER trong sua-may-that.py là 31/12r2/r3/r4 và còn nhật ký 31/12r2',
   bool(re.search(r'(?m)^VER = "(?:31/12r[234]|01/01r[123])"$', S_MT)) and "31/12r2 — " in S_MT)
ck("MUST của realtools.py có def _play_norm(",
   '"def _play_norm("' in S_MT)
def khong_crlf(p):
    with open(os.path.join(ROOT, p), "rb") as fh:
        return b"\r\n" not in fh.read()
ck("windows/realtools.py và realphone/sua-may-that.py không có \\r\\n",
   khong_crlf("windows/realtools.py") and khong_crlf("realphone/sua-may-that.py"))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
