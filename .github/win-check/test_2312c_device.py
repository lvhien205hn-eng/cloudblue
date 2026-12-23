# -*- coding: utf-8 -*-
"""23/12c · #7 — 🎲 ĐỔI THIẾT BỊ cho ĐT đám mây ảo (MuMu): windows/phonectl.py devget / devset + cpapi GET / POST /cpapi/<pid>/device.
Thử bằng đồ giả (không cần Windows / MuMu): MuMuManager giả CÓ ĐÚNG « bẫy » đã đo trên MuMu 6.8.20 (mã máy tính theo giá trị của lệnh TRƯỚC),
Supabase giả, chạy máy chủ cpapi thật ở cổng ngẫu nhiên.
  1. Hàm thuần: số kiểm IMEI · luật kiểm dữ liệu · giá trị "new" · dev_plan (ngẫu nhiên / theo id / tự nhập / về mặc định / mục máy chủ không có).
  2. devget: 1 dòng DEV_JSON, đủ 72 mẫu KHÔNG có cột mã máy · giả lập khác / MuMu cũ → can false · không có lệnh simulation → bỏ Android ID / MAC.
  3. devset: tắt → ghi → bật đúng thứ tự · mã máy đúng (đi qua bẫy) · dev0 (số gốc) chỉ cất 1 lần · về mặc định · MuMu từ chối → ghi lại số cũ,
     máy VẪN được bật lại · lỗi giữa chừng vẫn bật lại · máy đang giữ / đang chuyển / đang bận → từ chối, không tắt máy · ô đổi tên → không ghi nhầm.
  4. cpapi: máy thật bị từ chối · người được chia sẻ 403 · dữ liệu sai 400 · đang bận 409 · vừa đổi 429 · chữ tiến độ + kết quả đúng hợp đồng.
  5. Mã nguồn: PCTL_SUB giữ nguyên · gia hạn (cmd_renew / renew_boot) không bị đụng · số đời tăng · "device" không nằm trong REAL_ACTS.
Chạy: python3 .github/win-check/test_2312c_device.py"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}", flush=True)
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {str(detail)[:900]}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


PC_PATH = os.path.join(ROOT, "windows", "phonectl.py")
PC_SRC = rd("windows", "phonectl.py")
CP_SRC = rd("cpapi.py")

_tmp_home = tempfile.mkdtemp(prefix="cb_2312c_home_")
_tmp_cp = tempfile.mkdtemp(prefix="cb_2312c_cp_")
_env0 = {k: os.environ.get(k) for k in ("BLUE_HOME", "HOME", "CB_HOME", "USERPROFILE")}
os.environ["BLUE_HOME"] = _tmp_home
_real_run, _real_popen = subprocess.run, subprocess.Popen


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- MuMuManager giả
CODES = {("Samsung", "Galaxy S25 Ultra"): "pa3q", ("Samsung", "Galaxy A15 5G"): "a15x", ("Samsung", "Galaxy S24 Ultra"): "e3q",
         ("Asus", "ROG Phone 9"): "AI2501", ("Huawei", "Mate X5"): "ALT-AL10"}


class FakeMuMu:
    """Giả MuMuManager.exe: setting -a / -k -val · simulation · info. Bẫy thật: MỖI lệnh ghi tính mã máy theo giá trị TRƯỚC lệnh đó."""

    def __init__(self, root):
        self.root = root
        self.vms = {}
        self.calls = []
        self.sim = True
        self.reject = set()
        self.boom = None

    def add(self, i, name, running=True, **kv):
        st = {"phone_brand": "Samsung", "phone_model": "Galaxy A15 5G", "phone_miit": "SM-A156E", "phone_imei": "868597051733687",
              "phone_number": "", "performance_mode": "custom", "max_frame_rate": "60"}
        st.update(kv)
        self.vms[i] = {"name": name, "running": running, "set": st, "code": CODES.get((st.get("phone_brand"), st.get("phone_model")), "RESERVED")}
        os.makedirs(os.path.join(self.root, "vms", f"MuMuPlayerGlobal-12.0-{i}", "configs"), exist_ok=True)

    def simfile(self, i):
        return os.path.join(self.root, "vms", f"MuMuPlayerGlobal-12.0-{i}", "configs", "simulation.json")

    def simget(self, i):
        try:
            with open(self.simfile(i), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None

    def run(self, args, timeout=60):
        a = [str(x) for x in args]
        self.calls.append(a)
        R = lambda out, code=0: subprocess.CompletedProcess(a, code, out, "")
        c = a[0]
        if c == "info":
            return R(json.dumps({str(i): {"index": str(i), "name": v["name"], "is_process_started": v["running"], "is_android_started": v["running"],
                                          "adb_port": 16384 + 32 * i, "pid": 4000 + i if v["running"] else -1} for i, v in self.vms.items()}))
        if c == "simulation":
            if "--help" in a:
                return R("OVERVIEW: Change simulated properties in players.\nUSAGE: simulation [--vmindex <vmindex>] [--simu_key <simu_key>] [--simu_value <simu_value>]"
                         if self.sim else "OVERVIEW: A utility for control mumu player.\nUSAGE: <subcommand>", 0 if self.sim else 127)
            if not self.sim:
                return R('{"errcode": -1, "errmsg": "unknown command"}', 1)
            i = int(a[a.index("-v") + 1]); k = a[a.index("-sk") + 1]; v = a[a.index("-sv") + 1]
            if self.vms[i]["running"]:
                return R('{"errcode": -5, "errmsg": "player is running"}', 1)
            d = self.simget(i) or {}
            d[k] = "" if v == "__null__" else v
            with open(self.simfile(i), "w", encoding="utf-8") as f:
                json.dump(d, f)
            return R("{}")
        if c == "setting":
            long_form = "--vmindex" in a
            i = int(a[a.index("--vmindex" if long_form else "-v") + 1])
            vm = self.vms.get(i)
            if vm is None:
                return R('{"errcode": -3, "errmsg": "no such player"}', 1)
            if "-a" in a or "--all" in a:
                return R(json.dumps(vm["set"]))
            kf, vf = ("--key", "--value") if long_form else ("-k", "-val")
            pairs = [(a[n + 1], a[a.index(vf, n) + 1]) for n, x in enumerate(a) if x == kf]
            if self.boom and any(k == self.boom for k, _ in pairs):
                raise OSError("MuMuManager sập giữa chừng")
            if vm["running"]:
                return R('{"errcode": -5, "errmsg": "player is running"}', 1)
            st = vm["set"]
            vm["code"] = CODES.get((st.get("phone_brand"), st.get("phone_model")), "RESERVED")      # ← bẫy: theo giá trị TRƯỚC lệnh này
            for k, v in pairs:
                if k in self.reject or k not in st:
                    return R('{"errcode": -22, "errmsg": "invalid key or value"}', 1)
                st[k] = v
            return R(json.dumps(dict(pairs)))
        return R("{}")


class _T:
    """time của phonectl trong bài thử: sleep không chờ thật, còn lại như thật."""
    def __getattr__(self, k): return getattr(time, k)

    @staticmethod
    def sleep(s): pass


EV = []


def make_pc(tag, emu="mumu"):
    pc = load_mod("phonectl_2312c_" + tag, PC_PATH)
    fm = FakeMuMu(os.path.join(_tmp_home, "mumu_" + tag))
    pc.EMU = emu
    pc.MUMU = fm.root
    pc.MUMU_CLI = "MuMuManager-gia"
    pc.time = _T()
    pc._mumurun = fm.run
    pc._mumu_locked = lambda fn, wait=240, long_op=False: fn()

    def memuc(*a, timeout=300):
        a = [str(x) for x in a]
        if a[0] == "listvms":
            return pc._ok("\n".join(f"{i},{v['name']},0,{1 if v['running'] else 0},{4000 + i}" for i, v in sorted(fm.vms.items())))
        if a[0] == "stop":
            i = int(a[a.index("-i") + 1]); EV.append(("stop", i))
            if not getattr(fm, "hung", False): fm.vms[i]["running"] = False
            return pc._ok("stop ok")
        return pc._ok()

    def start_phone(p, guard=None, par=None):
        i = next(i for i, v in fm.vms.items() if v["name"] == p["name"]); EV.append(("start", i))
        if getattr(fm, "nostart", False): return subprocess.CompletedProcess([], 1, "", "start vm failed")
        fm.vms[i]["running"] = True
        return pc._ok("start ok")

    pc.memuc = memuc
    pc.start_phone = start_phone
    pc.adb = lambda *a, **k: pc._ok()
    pc.wait_boot = lambda name, port, apps=True: (EV.append(("boot", name, apps)), True)[1]
    pc._pre_slot = lambda p, prio=None, maxwait=None: (EV.append(("slot", p["name"])), True)[1]
    pc._boot_done = lambda key: None
    pc._restart_mark = lambda name: EV.append(("mark", name))
    pc._mv_moving_idx = lambda iv: None
    pc._op_busy = lambda iv: False
    pc.force_stop = lambda p, graceful=True: (EV.append(("force", p["name"])), (False, "không tắt được"))[1]
    return pc, fm


def write_state(pc, phones):
    os.makedirs(os.path.dirname(pc.STATE), exist_ok=True)
    with open(pc.STATE, "w", encoding="utf-8") as f:
        json.dump({"phones": phones}, f, ensure_ascii=False)


def phone(pc, name):
    with open(pc.STATE, encoding="utf-8") as f:
        return next(p for p in json.load(f)["phones"] if p["name"] == name)


def run_cmd(fn, **kw):
    buf = io.StringIO(); code = 0
    with contextlib.redirect_stdout(buf):
        try:
            fn(types.SimpleNamespace(**kw))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
    return code, buf.getvalue()


def devset(pc, name, body, check=False):
    EV.clear()
    return run_cmd(pc.cmd_devset, name=name, json=body if isinstance(body, str) else json.dumps(body), stdin=False, check=check)


def last_line(out, *pref):
    return next((l for l in reversed(out.splitlines()) if l.startswith(pref)), "")


try:
    pc, fm = make_pc("a")
    # ============================================================== 1. hàm thuần
    print("1. Hàm thuần: số kiểm IMEI · luật kiểm · giá trị mới · dev_plan")
    ck("dev_luhn: 86859705173368 → 7 (IMEI thật của máy thử)", pc.dev_luhn("86859705173368") == "7", pc.dev_luhn("86859705173368"))
    ck("dev_luhn: 49015420323751 → 8 (ví dụ chuẩn)", pc.dev_luhn("49015420323751") == "8", pc.dev_luhn("49015420323751"))
    GOOD = [("brand", "Samsung"), ("brand", "OnePlus"), ("model", "Galaxy S24+ (Snapdragon)"), ("model", "ROG Phone 6 5G"), ("miit", "SM-S9380"),
            ("miit", "ASUS_AI2401_D"), ("imei", "868597051733687"), ("number", ""), ("number", "+84901234567"), ("number", "0901234567"),
            ("android_id", "1a3aaa1030b3a1f0"), ("mac", "08:9c:aa:5a:9f:b9")]
    BAD = [("brand", ""), ("brand", "-k"), ("brand", "Sam\"sung"), ("brand", "A" * 25), ("brand", "Sam;rm"), ("brand", "Sâm"), ("model", " Galaxy"),
           ("model", "x" * 41), ("model", "a`b"), ("model", "a$b"), ("miit", "SM S+"), ("miit", "-val"), ("imei", "868597051733688"),
           ("imei", "86859705173368"), ("imei", "86859705173368a"), ("number", "12345"), ("number", "+84 90"), ("number", "abc"),
           ("android_id", "0000000000000000"), ("android_id", "1A3AAA1030B3A1F0"), ("android_id", "1a3aaa1030b3a1f"), ("mac", "09:9c:aa:5a:9f:b9"),
           ("mac", "08-9c-aa-5a-9f-b9"), ("mac", "00:00:00:00:00:00"), ("mac", "08:9c:aa:5a:9f"), ("khong_co", "x")]
    ck("dev_valid nhận đủ giá trị đúng", all(pc.dev_valid(k, v) for k, v in GOOD), [x for x in GOOD if not pc.dev_valid(*x)])
    ck("dev_valid chặn giá trị sai (dấu nháy, bắt đầu bằng dấu, quá dài, sai số kiểm, MAC nhóm…)", not any(pc.dev_valid(k, v) for k, v in BAD),
       [x for x in BAD if pc.dev_valid(*x)])
    rnd = random.Random(2312)
    news = {k: [pc.dev_new(k, rnd) for _ in range(400)] for k in ("imei", "android_id", "mac")}
    ck("dev_new: 400 IMEI đều hợp lệ, đầu 35 / 86, không trùng hàng loạt", all(pc.dev_valid("imei", v) and v[:2] in ("35", "86") for v in news["imei"])
       and len(set(news["imei"])) > 390, news["imei"][:3])
    ck("dev_new: Android ID 16 hex thường", all(pc.dev_valid("android_id", v) for v in news["android_id"]) and len(set(news["android_id"])) == 400)
    ck("dev_new: MAC hợp lệ, byte đầu có 2 bit thấp = 0", all(pc.dev_valid("mac", v) and int(v[:2], 16) & 3 == 0 for v in news["mac"]), news["mac"][:3])
    ck("bảng mẫu: 72 mẫu, 32 mẫu đủ mã máy, id không trùng, mọi dòng qua luật kiểm",
       len(pc.DEV_MODELS) == 72 and sum(1 for m in pc.DEV_MODELS if m[4]) == 32 and len({m[0] for m in pc.DEV_MODELS}) == 72
       and all(pc.dev_valid("brand", m[1]) and pc.dev_valid("model", m[2]) and pc.dev_valid("miit", m[3]) and re.fullmatch(r"[a-z0-9-]{1,64}", m[0])
               for m in pc.DEV_MODELS), len(pc.DEV_MODELS))
    CUR = {"brand": "Samsung", "model": "Galaxy A15 5G", "miit": "SM-A156E", "imei": "868597051733687", "number": "", "android_id": "", "mac": ""}
    ALLF = ["model", "imei", "number", "android_id", "mac"]
    mer = lambda w_: dict(CUR, **w_)                         # dev_plan chỉ trả mục THẬT SỰ đổi → ghép với số đang có để xem máy sẽ thành gì
    tri = lambda w_: (mer(w_)["brand"], mer(w_)["model"], mer(w_)["miit"])
    kind, w = pc.dev_plan({"random": True}, CUR, None, ALLF, random.Random(1))
    full = {(m[1], m[2], m[3]) for m in pc.DEV_MODELS if m[4]}
    ck("ngẫu nhiên: mẫu trong nhóm đủ mã máy, KHÁC mẫu đang dùng, kèm IMEI + Android ID + MAC mới",
       kind == "set" and tri(w) in full and tri(w) != ("Samsung", "Galaxy A15 5G", "SM-A156E")
       and pc.dev_valid("imei", w["imei"]) and pc.dev_valid("android_id", w["android_id"]) and pc.dev_valid("mac", w["mac"]) and "number" not in w, w)
    picks = {tri(pc.dev_plan({"random": True}, CUR, None, ALLF, random.Random(n))[1]) for n in range(60)}
    ck("ngẫu nhiên 60 lần: ra nhiều mẫu khác nhau, không lần nào trùng mẫu đang dùng", len(picks) >= 12 and ("Samsung", "Galaxy A15 5G", "SM-A156E") not in picks
       and picks <= full, len(picks))
    _, w = pc.dev_plan({"random": True, "brand": "honor"}, CUR, None, ALLF, random.Random(3))
    ck("ngẫu nhiên theo hãng không có mẫu đủ mã (Honor) → vẫn chọn trong hãng đó", w.get("brand") == "Honor", w)
    _, w = pc.dev_plan({"random": True, "brand": "Asus"}, CUR, None, ALLF, random.Random(3))
    ck("ngẫu nhiên theo hãng Asus → mẫu Asus đủ mã máy", w.get("brand") == "Asus" and tri(w) in full, w)

    def plan_err(body, cur=CUR, d0=None, fields=ALLF):
        try:
            pc.dev_plan(body, cur, d0, fields, random.Random(5)); return ""
        except ValueError as e:
            return str(e)
    ck("ngẫu nhiên hãng lạ → báo không có hãng", "Không có hãng này" in plan_err({"random": True, "brand": "Nokia3310"}))
    kind, w = pc.dev_plan({"id": "samsung-galaxy-s25-ultra"}, CUR, None, ALLF)
    ck("theo id → đúng tên / mã model (hãng đang đúng sẵn thì không ghi lại), KHÔNG tự đổi IMEI", w == {"model": "Galaxy S25 Ultra", "miit": "SM-S9380"}, w)
    ck("id lạ → báo không có mẫu", "Không có mẫu máy này" in plan_err({"id": "khong-co"}))
    ck("chọn đúng mẫu đang dùng → báo chưa có gì thay đổi", "chưa có mục nào thay đổi" in plan_err({"id": "samsung-galaxy-a15-5g"}))
    _, w = pc.dev_plan({"model": "  Pixel   9 Pro "}, CUR, None, ALLF)
    ck("tự nhập 1 mục (tên máy) → chỉ ghi mục đó, gọn dấu cách", w == {"model": "Pixel 9 Pro"}, w)
    ck("tự nhập sai → câu báo đúng mục", plan_err({"brand": "-k"}) == pc.DEV_BAD["brand"] and plan_err({"miit": "a;b"}) == pc.DEV_BAD["miit"]
       and plan_err({"imei": "123"}) == pc.DEV_BAD["imei"] and plan_err({"mac": "zz"}) == pc.DEV_BAD["mac"]
       and plan_err({"android_id": "xyz"}) == pc.DEV_BAD["android_id"] and plan_err({"number": "12"}) == pc.DEV_BAD["number"])
    _, w = pc.dev_plan({"imei": "new", "android_id": "NEW", "mac": "new", "number": "090 123-4567"}, CUR, None, ALLF, random.Random(9))
    ck('"new" → giá trị mới hợp lệ; số ĐT bỏ dấu cách / gạch', pc.dev_valid("imei", w["imei"]) and pc.dev_valid("android_id", w["android_id"])
       and pc.dev_valid("mac", w["mac"]) and w["number"] == "0901234567", w)
    _, w = pc.dev_plan({"android_id": "", "mac": ""}, dict(CUR, android_id="1a3aaa1030b3a1f0", mac="08:9c:aa:5a:9f:b9"), None, ALLF)
    ck('Android ID / MAC "" → bỏ số riêng (về số gốc)', w == {"android_id": "", "mac": ""}, w)
    ck("IMEI rỗng → không nhận", plan_err({"imei": ""}) == pc.DEV_BAD["imei"])
    _, w = pc.dev_plan({"random": True, "android_id": "new", "mac": "new"}, CUR, None, ["model", "imei", "number"], random.Random(2))
    ck("máy chủ không có Android ID / MAC (MuMu cũ) → bỏ 2 mục đó, không báo lỗi", "android_id" not in w and "mac" not in w and "imei" in w, w)
    ck("máy chủ không đổi được mẫu máy → báo rõ", "chưa đổi được mẫu máy" in plan_err({"id": "samsung-galaxy-s25-ultra"}, fields=["imei"]))
    ck("về mặc định khi chưa đổi lần nào → báo", "chưa đổi lần nào" in plan_err({"reset": True}))
    D0 = dict(CUR, vm=1)
    kind, w = pc.dev_plan({"reset": True}, {"brand": "Asus", "model": "ROG Phone 9", "miit": "ASUSAI2501B", "imei": "350000000000006", "number": "0901234567",
                                             "android_id": "1a3aaa1030b3a1f0", "mac": ""}, D0, ALLF)
    ck("về mặc định → ghi lại đúng số gốc + bỏ Android ID (MAC đang gốc sẵn thì không ghi)",
       kind == "reset" and w == {"brand": "Samsung", "model": "Galaxy A15 5G", "miit": "SM-A156E", "imei": "868597051733687", "number": "", "android_id": ""}, w)
    ck("thân không phải đối tượng → báo", plan_err([1]) == "Yêu cầu không hợp lệ.")

    # ============================================================== 2. devget
    print("\n2. devget — chỉ đọc")
    fm.add(0, "tpl_a15", running=False)
    fm.add(3, "cp_dev1")
    fm.add(4, "cp_khac", phone_imei="350000000000006")
    write_state(pc, [{"name": "cp_dev1", "idx": 3, "port": 16384 + 96, "ram": 4, "cpu": 4}, {"name": "cp_khac", "idx": 4, "port": 16384 + 128, "ram": 4, "cpu": 4}])
    fm.calls.clear(); EV.clear()
    code, out = run_cmd(pc.cmd_devget, name="cp_dev1")
    ln = last_line(out, "DEV_JSON ")
    j = json.loads(ln[9:]) if ln else {}
    ck("mã thoát 0 + 1 dòng DEV_JSON chỉ gồm ký tự ASCII", code == 0 and ln and all(ord(ch) < 128 for ch in ln), (code, out[-300:]))
    ck("can true + thông tin đang dùng", j.get("ok") is True and j.get("can") is True and j.get("cur") == CUR, j.get("cur"))
    ck("72 mẫu, đúng 5 cột id/brand/model/miit/full — KHÔNG lộ cột mã máy", len(j.get("models") or []) == 72
       and all(set(m) == {"id", "brand", "model", "miit", "full"} for m in j["models"]) and sum(1 for m in j["models"] if m["full"]) == 32, (j.get("models") or [None])[0])
    ck("fields đủ 5 mục · changed false", j.get("fields") == ALLF and j.get("changed") is False, (j.get("fields"), j.get("changed")))
    ck("không ghi gì, không tắt / bật máy", not EV and not any(a[0] == "setting" and "-k" in a for a in fm.calls) and not any(a[0] == "simulation" and "-sv" in a for a in fm.calls), (EV, fm.calls))
    fm.sim = False
    code, out = run_cmd(pc.cmd_devget, name="cp_dev1"); j = json.loads(last_line(out, "DEV_JSON ")[9:])
    ck("MuMu không có lệnh simulation → fields bỏ Android ID / MAC, vẫn can true", j.get("can") is True and j.get("fields") == ["model", "imei", "number"], j.get("fields"))
    fm.sim = True
    keep = dict(fm.vms[3]["set"])
    for k in ("phone_brand", "phone_model", "phone_miit", "phone_imei", "phone_number"): fm.vms[3]["set"].pop(k)
    code, out = run_cmd(pc.cmd_devget, name="cp_dev1"); j = json.loads(last_line(out, "DEV_JSON ")[9:])
    ck("MuMu bản cũ (không có khoá phone_*) → can false + lý do tiếng Việt", j.get("can") is False and "bản cũ" in j.get("why", "") and "models" not in j, j)
    fm.vms[3]["set"] = keep
    pc.EMU = "ld"
    j = pc._dev_state({"name": "cp_dev1", "idx": 3, "port": 5561})
    ck("máy chủ giả lập khác MuMu → can false", j.get("can") is False and "giả lập khác" in j.get("why", ""), j)
    code, out = devset(pc, "cp_dev1", {"random": True})
    ck("  devset trên giả lập khác → DEV_REFUSE, không tắt máy", code == 7 and last_line(out, "DEV_REFUSE") and not EV, (code, out, EV))
    pc.EMU = "mumu"
    code, out = run_cmd(pc.cmd_devget, name="cp_khong_co")
    ck("máy không có → mã 1, không có DEV_JSON", code == 1 and "DEV_JSON" not in out, (code, out))

    # ============================================================== 3. devset
    print("\n3. devset — tắt → ghi → bật")
    fm.calls.clear()
    code, out = devset(pc, "cp_dev1", {"id": "samsung-galaxy-s25-ultra", "imei": "new", "android_id": "new", "mac": "08:9c:aa:5a:9f:b8", "number": "0901234567"})
    okl = last_line(out, "DEV_OK ")
    inf = json.loads(okl[7:]) if okl else {}
    vm = fm.vms[3]
    ck("mã thoát 0 + DEV_OK có hãng / tên / mã model + danh sách mục đã đổi", code == 0 and inf.get("brand") == "Samsung" and inf.get("model") == "Galaxy S25 Ultra"
       and inf.get("miit") == "SM-S9380" and inf.get("boot") is True and set(inf.get("keys") or []) == {"model", "miit", "imei", "number", "android_id", "mac"}, (code, out[-400:]))
    names = [e[0] for e in EV]
    ck("thứ tự: xin lượt → tắt → bật → chờ Android (apps=False)", names == ["slot", "mark", "stop", "start", "boot"] and EV[-1] == ("boot", "cp_dev1", False), EV)
    steps = [l for l in out.splitlines() if l.startswith("DEV_STEP ")]
    ck("in tiến độ DEV_STEP stop → write → start", steps == ["DEV_STEP stop", "DEV_STEP write", "DEV_STEP start"], steps)
    ck("MuMu đã nhận: tên máy + mã model + số ĐT + IMEI mới hợp lệ", vm["set"]["phone_model"] == "Galaxy S25 Ultra" and vm["set"]["phone_miit"] == "SM-S9380"
       and vm["set"]["phone_number"] == "0901234567" and pc.dev_valid("imei", vm["set"]["phone_imei"]) and vm["set"]["phone_imei"] != "868597051733687", vm["set"])
    ck("MÃ MÁY đúng pa3q dù MuMu tính chậm 1 nhịp (đã ghi lại 1 khoá)", vm["code"] == "pa3q", vm["code"])
    sim = fm.simget(3) or {}
    ck("simulation: Android ID mới + MAC khách nhập — KHÔNG đụng khoá imei của simulation", pc.dev_valid("android_id", sim.get("android_id", "")) and sim.get("mac_address") == "08:9c:aa:5a:9f:b8"
       and "imei" not in sim and not any(a[0] == "simulation" and "-sk" in a and a[a.index("-sk") + 1] == "imei" for a in fm.calls), sim)
    ck("mọi lệnh ghi đều lúc máy ĐANG TẮT và đúng ô số 3", all(a[a.index("-v") + 1] == "3" for a in fm.calls if a[0] in ("setting", "simulation") and "-v" in a and ("-k" in a or "-sv" in a)))
    ck("máy khác (cp_khac) không bị đổi gì", fm.vms[4]["set"]["phone_imei"] == "350000000000006" and fm.vms[4]["set"]["phone_model"] == "Galaxy A15 5G" and fm.simget(4) is None)
    q = phone(pc, "cp_dev1")
    d0 = q.get("dev0") or {}
    ck("phones.json: dev0 = số GỐC (trước lần đổi đầu) + mốc tạo máy ảo", {k: d0.get(k) for k in CUR if k not in ("android_id", "mac")} == {k: v for k, v in CUR.items() if k not in ("android_id", "mac")}
       and isinstance(d0.get("vm"), int), d0)
    ck("phones.json: dev = số đang dùng", (q.get("dev") or {}).get("model") == "Galaxy S25 Ultra" and (q.get("dev") or {}).get("mac") == "08:9c:aa:5a:9f:b8", q.get("dev"))
    ck("máy đang chạy lại", vm["running"] is True)
    code, out = run_cmd(pc.cmd_devget, name="cp_dev1"); j = json.loads(last_line(out, "DEV_JSON ")[9:])
    ck("devget sau khi đổi: changed true + cur là số mới", j.get("changed") is True and j["cur"]["model"] == "Galaxy S25 Ultra" and j["cur"]["mac"] == "08:9c:aa:5a:9f:b8"
       and j["cur"]["android_id"] == sim.get("android_id"), j.get("cur"))

    print("\n3b. Chỉ đổi 1 mục (tên máy) — bẫy mã máy")
    fm.calls.clear()
    code, out = devset(pc, "cp_dev1", {"brand": "Samsung", "model": "Galaxy S24 Ultra", "miit": "SM-S9280"})
    ck("đổi sang S24 Ultra → mã máy e3q (không còn pa3q của lần trước)", code == 0 and vm["code"] == "e3q" and vm["set"]["phone_miit"] == "SM-S9280", (code, vm["code"], out[-300:]))
    wr = [a[a.index("-k") + 1] for a in fm.calls if a[0] == "setting" and "-k" in a]
    ck("mỗi lệnh ghi 1 khoá, có lệnh ghi lại 1 khoá ở cuối", all(sum(1 for x in a if x == "-k") == 1 for a in fm.calls if a[0] == "setting" and "-k" in a)
       and wr[:2] == ["phone_model", "phone_miit"] and len(wr) == 3 and wr[2] in ("phone_brand", "phone_model", "phone_miit"), wr)
    ck("dev0 KHÔNG bị ghi đè ở lần đổi thứ 2 (vẫn là số gốc)", (phone(pc, "cp_dev1").get("dev0") or {}).get("model") == "Galaxy A15 5G", phone(pc, "cp_dev1").get("dev0"))
    code, out = devset(pc, "cp_dev1", {"imei": "350000000000006"})
    ck("chỉ đổi IMEI → DEV_OK keys = [imei], mã máy giữ e3q", code == 0 and json.loads(last_line(out, "DEV_OK ")[7:]).get("keys") == ["imei"] and vm["code"] == "e3q"
       and vm["set"]["phone_imei"] == "350000000000006", (code, out[-300:]))
    code, out = devset(pc, "cp_dev1", {"imei": "350000000000006"})
    ck("gửi lại đúng số đang dùng → DEV_REFUSE « chưa có mục nào thay đổi », không tắt máy", code == 7 and "chưa có mục nào thay đổi" in out and not EV, (code, out, EV))
    code, out = devset(pc, "cp_dev1", {"random": True}, check=True)
    ck("--check: chỉ in DEV_PLAN, không tắt máy", code == 0 and last_line(out, "DEV_PLAN ") and not EV, (code, out, EV))

    print("\n3c. Về mặc định")
    fm.calls.clear()
    code, out = devset(pc, "cp_dev1", {"reset": True})
    ck("DEV_RESET_OK + mã thoát 0", code == 0 and last_line(out, "DEV_RESET_OK "), (code, out[-300:]))
    ck("MuMu về đúng số gốc (hãng / tên / mã model / IMEI / số ĐT) + mã máy a15x", {k: vm["set"][k] for k in ("phone_brand", "phone_model", "phone_miit", "phone_imei", "phone_number")}
       == {"phone_brand": "Samsung", "phone_model": "Galaxy A15 5G", "phone_miit": "SM-A156E", "phone_imei": "868597051733687", "phone_number": ""} and vm["code"] == "a15x", (vm["set"], vm["code"]))
    ck("Android ID + MAC riêng đã bỏ (lệnh simulation … __null__)", (fm.simget(3) or {}).get("android_id") == "" and (fm.simget(3) or {}).get("mac_address") == ""
       and sum(1 for a in fm.calls if a[0] == "simulation" and "__null__" in a) == 2, fm.simget(3))
    q = phone(pc, "cp_dev1")
    ck("phones.json: bỏ dev0 + dev → devget changed false", "dev0" not in q and "dev" not in q, q)
    code, out = devset(pc, "cp_dev1", {"reset": True})
    ck("về mặc định lần nữa (đã gốc) → DEV_REFUSE, không tắt máy", code == 7 and "chưa đổi lần nào" in out and not EV, (code, out))

    print("\n3d. Lỗi giữa chừng — máy VẪN phải được bật lại, số cũ giữ nguyên")
    fm.reject = {"phone_miit"}
    before = dict(vm["set"])
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9", "android_id": "new"})
    fl = last_line(out, "DEV_FAIL ")
    ck("MuMu từ chối 1 khoá → DEV_FAIL nêu đúng mục, mã thoát 6", code == 6 and "mã model" in fl and "DEV_OK" not in out, (code, out[-300:]))
    ck("đã ghi lại số cũ: cài đặt máy y như trước", vm["set"] == before and (fm.simget(3) or {}).get("android_id", "") == "", (vm["set"], fm.simget(3)))
    ck("máy được BẬT LẠI + chờ Android", [e[0] for e in EV][-2:] == ["start", "boot"] and vm["running"] is True, EV)
    ck("dev0 không bị để lại (máy vẫn là số gốc → changed false)", "dev0" not in phone(pc, "cp_dev1"), phone(pc, "cp_dev1"))
    fm.reject = set()
    fm.boom = "phone_model"
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9"})
    ck("MuMuManager sập giữa lúc ghi → DEV_FAIL, máy VẪN được bật lại", code == 6 and last_line(out, "DEV_FAIL ") and ("start", 3) in EV and vm["running"] is True, (code, out[-300:], EV))
    fm.boom = None
    fm.hung = True
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9"})
    ck("máy treo không tắt được → không ghi gì, DEV_FAIL, vẫn gọi bật lại", code == 6 and "chưa tắt được" in last_line(out, "DEV_FAIL ") and ("force", "cp_dev1") in EV
       and ("start", 3) in EV and vm["set"]["phone_model"] == "Galaxy A15 5G", (code, out[-300:], EV))
    fm.hung = False
    fm.nostart = True
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9"})
    ck("ghi xong mà giả lập chưa bật lại được → DEV_OK (đã đổi) nhưng báo up=false, không chờ Android", code == 0 and json.loads(last_line(out, "DEV_OK ")[7:]).get("up") is False
       and [e[0] for e in EV].count("start") == 2 and "boot" not in [e[0] for e in EV], (code, out[-300:], EV))
    fm.nostart = False; vm["running"] = True
    code, out = devset(pc, "cp_dev1", {"reset": True})
    ck("  (trả về số gốc cho các bước sau)", code == 0 and vm["set"]["phone_model"] == "Galaxy A15 5G", (code, out[-200:]))

    print("\n3e. Từ chối — chưa đụng gì vào máy")
    st = json.load(open(pc.STATE, encoding="utf-8")); next(p for p in st["phones"] if p["name"] == "cp_dev1")["hold"] = True
    json.dump(st, open(pc.STATE, "w", encoding="utf-8"))
    code, out = devset(pc, "cp_dev1", {"random": True})
    ck("máy đang tạm dừng (hold) → DEV_REFUSE, không tắt / bật (không gỡ hold của máy hết hạn)", code == 7 and "tạm dừng" in out and not EV and phone(pc, "cp_dev1").get("hold") is True, (code, out, EV))
    st = json.load(open(pc.STATE, encoding="utf-8")); next(p for p in st["phones"] if p["name"] == "cp_dev1").pop("hold")
    json.dump(st, open(pc.STATE, "w", encoding="utf-8"))
    pc._mv_moving_idx = lambda iv: "cp_dev1"
    code, out = devset(pc, "cp_dev1", {"random": True})
    ck("máy đang chuyển sang máy chủ khác → DEV_REFUSE", code == 7 and "chuyển sang máy chủ khác" in out and not EV, (code, out))
    pc._mv_moving_idx = lambda iv: None
    pc._op_busy = lambda iv: True
    code, out = devset(pc, "cp_dev1", {"random": True})
    ck("lệnh khác đang khởi động lại máy → DEV_REFUSE", code == 7 and "đang khởi động lại" in out and not EV, (code, out))
    pc._op_busy = lambda iv: False
    code, out = devset(pc, "cp_dev1", "{khong phai json")
    ck("thân không phải JSON → DEV_REFUSE", code == 7 and "Yêu cầu không hợp lệ" in out and not EV, (code, out))
    code, out = devset(pc, "cp_dev1", {"brand": "Sam\"; shutdown"})
    ck("chữ có dấu nháy / chấm phẩy → DEV_REFUSE, không chạy lệnh MuMu ghi nào", code == 7 and not EV, (code, out))

    print("\n3f. Ô số máy vừa đổi tên → KHÔNG ghi nhầm máy khác")
    real_list = pc._mumu_list
    pc._mumu_list = lambda: {i: {"name": ("cp_nguoi_khac" if i == 3 else v["name"]), "running": v["running"], "pid": -1} for i, v in fm.vms.items()}
    fm.calls.clear()
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9"})
    ck("tên ở ô đó không còn khớp → không lệnh ghi nào, DEV_FAIL, máy bật lại", code == 6 and not any(a[0] == "setting" and "-k" in a for a in fm.calls)
       and ("start", 3) in EV and vm["set"]["phone_model"] == "Galaxy A15 5G", (code, out[-300:], fm.calls))
    pc._mumu_list = real_list

    print("\n3g. Máy ảo được tạo lại (đổi Android) → số gốc cũ hết hiệu lực")
    code, out = devset(pc, "cp_dev1", {"id": "huawei-mate-x5"})
    born = pc._vm_born
    import datetime
    pc._vm_born = lambda i: datetime.datetime.fromtimestamp(time.time() + 86400).astimezone()
    code, out = run_cmd(pc.cmd_devget, name="cp_dev1"); j = json.loads(last_line(out, "DEV_JSON ")[9:])
    ck("thư mục máy ảo có ngày tạo khác → changed false (không còn nút Về mặc định theo số của máy cũ)", j.get("changed") is False, j.get("changed"))
    code, out = devset(pc, "cp_dev1", {"reset": True})
    ck("  về mặc định lúc đó → từ chối (không ghi số của máy ảo cũ lên máy mới)", code == 7 and "chưa đổi lần nào" in out, (code, out))
    code, out = devset(pc, "cp_dev1", {"id": "asus-rog-phone-9"})
    ck("  lần đổi kế → dev0 mới = số của máy ảo hiện tại (Mate X5)", code == 0 and (phone(pc, "cp_dev1").get("dev0") or {}).get("model") == "Mate X5", phone(pc, "cp_dev1").get("dev0"))
    pc._vm_born = born

    # ============================================================== 4. cpapi
    print("\n4. cpapi — GET / POST /cpapi/<pid>/device")
    open(os.path.join(_tmp_cp, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
    os.environ["HOME"] = _tmp_cp; os.environ["CB_HOME"] = _tmp_cp; os.environ["USERPROFILE"] = _tmp_cp      # Windows: expanduser("~") đọc USERPROFILE
    os.makedirs(os.path.join(_tmp_cp, "logs"), exist_ok=True); os.makedirs(os.path.join(_tmp_cp, "redroid"), exist_ok=True)
    json.dump({"phones": [{"name": "cp_abc", "port": 16384}]}, open(os.path.join(_tmp_cp, "redroid", "phones.json"), "w"))
    cp = load_mod("cpapi_2312c", os.path.join(ROOT, "cpapi.py"))
    OWNER, ADMIN, SHARED = "33333333-3333-4333-8333-333333333333", "55555555-5555-4555-8555-555555555555", "66666666-6666-4666-8666-666666666666"
    CLOUD, REAL, DEVID = "aaaaaaaa-0000-4000-8000-000000000003", "aaaaaaaa-0000-4000-8000-000000000001", "dddddddd-0000-4000-8000-000000000001"
    PHONES = {
        CLOUD: {"id": CLOUD, "user_id": OWNER, "name": "Máy 4GB", "ram": 4, "cpu": 4, "res": "720x1280", "status": "active", "node": "win-a",
                "container": "cp_abc", "port": 16384, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": None},
        REAL: {"id": REAL, "user_id": OWNER, "name": "Galaxy S10", "ram": 8, "cpu": 8, "res": "1440x3040", "status": "active", "node": "win-a",
               "container": "real_dddddddd", "port": None, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": DEVID, "real_model": "s10"},
    }

    def fake_sb_get(path, token=None):
        if path.startswith("/rest/v1/settings?id=eq.1"): return [{"data": {}}]
        if path.startswith("/rest/v1/cloud_phones?id=eq."):
            x = PHONES.get(path.split("id=eq.", 1)[1].split("&", 1)[0]); return [dict(x)] if x else []
        if path.startswith("/rest/v1/cloud_phones?"): return [dict(x) for x in PHONES.values() if x.get("status") == "active"]
        if path.startswith("/rest/v1/real_devices?id=eq."): return [{"serial": "R58M12ABCDE", "node": "win-a"}]
        return []

    TOK = {"t-owner": {"uid": OWNER, "admin": False}, "t-admin": {"uid": ADMIN, "admin": True}, "t-shared": {"uid": SHARED, "admin": False}}
    cp.whoami = lambda t: TOK.get(t)
    cp.sb_get = fake_sb_get
    cp.sb_patch = lambda path, body: None
    cp.share_users = lambda pid: {SHARED}
    cp.maint = lambda: {}
    cp.log = lambda *a: None
    cp.wait_ready = lambda cont, port: True
    RUNS, POPENS = [], []
    GETOUT = {"v": b'DEV_JSON {"ok":true,"can":true,"cur":{"brand":"Samsung","model":"Galaxy A15 5G","miit":"SM-A156E","imei":"868597051733687","number":"","android_id":"","mac":""},'
                   b'"models":[{"id":"samsung-galaxy-s25-ultra","brand":"Samsung","model":"Galaxy S25 Ultra","miit":"SM-S9380","full":true}],'
                   b'"fields":["model","imei","number","android_id","mac"],"changed":false}\n', "rc": 0, "err": b""}

    class _R:
        def __init__(self, out=b"", code=0, err=b""): self.stdout, self.stderr, self.returncode = out, err, code

    def fake_run(cmd, *a, **k):
        cmd = [str(x) for x in cmd]; RUNS.append(cmd); s = " ".join(cmd)
        if "phonectl.py" in s and "devget" in cmd: return _R(GETOUT["v"], GETOUT["rc"], GETOUT["err"])
        if "get-state" in s: return _R(b"device\n")
        if "sys.boot_completed" in s: return _R(b"1\n")
        return _R(b"ok\n")

    class FakePopen:
        """Giả `phonectl devset … --stdin`: in từng dòng, chờ cờ giữa các bước để bài thử xem được chữ tiến độ."""
        script = []

        def __init__(self, cmd, **k):
            self.cmd = [str(x) for x in cmd]; self.sent = b""; self.gates = [threading.Event() for _ in FakePopen.script]; self.killed = False
            ps = self
            self.stdin = types.SimpleNamespace(write=lambda b: setattr(ps, "sent", ps.sent + b), close=lambda: None)
            self.stdout = self._lines()
            POPENS.append(self)

        def _lines(self):
            for n, ln in enumerate(list(FakePopen.script)):
                self.gates[n].wait(10)
                yield (ln + "\n").encode("utf-8")

        def go(self, n=None):
            for g in (self.gates if n is None else self.gates[:n]): g.set()

        def wait(self, timeout=None): return 0

        def kill(self): self.killed = True

    def _close(): pass
    cp.subprocess.run = fake_run
    cp.subprocess.Popen = FakePopen
    srv = cp.Server(("127.0.0.1", 0), cp.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = f"http://127.0.0.1:{srv.server_address[1]}/cpapi/"

    def call(path, tok="t-owner", body=None, method=None):
        req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raw = e.read()
            try: return e.code, json.loads(raw or b"{}")
            except ValueError: return e.code, {}

    def job_wait(jid, want_state=None, want_msg=None, t=8.0, tok="t-owner"):
        t0 = time.time(); j = {}
        while time.time() - t0 < t:
            _, j = call("job?id=" + jid, tok=tok, method="GET")
            if (want_state and j.get("state") == want_state) or (want_msg and j.get("msg") == want_msg): return j
            time.sleep(0.05)
        return j

    c, j = call(CLOUD + "/device", method="GET")
    ck("GET (chủ máy): 200 + đúng hình dạng hợp đồng", c == 200 and j.get("ok") is True and j.get("can") is True and j["cur"]["miit"] == "SM-A156E"
       and j["fields"] == ALLF and j["changed"] is False and "code" not in j["models"][0], (c, j))
    ck("  gọi đúng `phonectl.py devget cp_abc`", any(r[-2:] == ["devget", "cp_abc"] and r[1].endswith("phonectl.py") for r in RUNS), RUNS)
    n0 = len(RUNS); call(CLOUD + "/device", method="GET")
    ck("  mở lại trong 30 giây → dùng bản nhớ, không hỏi giả lập lần nữa", len([r for r in RUNS[n0:] if "devget" in r]) == 0, RUNS[n0:])
    c, j = call(CLOUD + "/device", tok="t-shared", method="GET")
    ck("người được chia sẻ → 403 (cả xem lẫn đổi)", c == 403 and call(CLOUD + "/device", tok="t-shared", body={"random": True})[0] == 403, (c, j))
    c, j = call(REAL + "/device", method="GET")
    c2, j2 = call(REAL + "/device", body={"random": True})
    ck("máy THẬT → 400 « chỉ ĐT đám mây mới có » (GET và POST), không chạy lệnh nào", c == 400 and c2 == 400 and j.get("real") is True and "chỉ ĐT đám mây" in j.get("error", "")
       and not POPENS, (c, j, c2, j2))
    ck('"device" KHÔNG nằm trong REAL_ACTS', "device" not in cp.REAL_ACTS)
    cp._devcache.clear(); GETOUT.update(v=b"", rc=2, err=b"phonectl.py: error: argument c: invalid choice: 'devget' (choose from ...)")
    c, j = call(CLOUD + "/device", method="GET")
    ck("phonectl bản cũ → 200 can false « chưa cập nhật »", c == 200 and j.get("can") is False and "chưa cập nhật" in j.get("why", ""), (c, j))
    GETOUT.update(v=b"loi gi do\n", rc=1, err=b"")
    c, j = call(CLOUD + "/device", method="GET")
    ck("giả lập không trả lời → 200 can false « thử lại sau », không nhớ kết quả hỏng", c == 200 and j.get("can") is False and "thử lại sau" in j.get("why", "") and CLOUD not in cp._devcache, (c, j))

    BADS = [({}, "Chưa chọn mục nào"), ({"random": "yes"}, "không hợp lệ"), ({"id": 5}, "không hợp lệ"), ({"id": "Sam Sung!"}, "Không có mẫu máy"),
            ({"brand": "-k"}, "Hãng"), ({"model": "a`b"}, "Tên máy"), ({"miit": "a;b"}, "Mã model"), ({"imei": "868597051733688"}, "IMEI"),
            ({"imei": ""}, "IMEI"), ({"number": "12"}, "Số điện thoại"), ({"android_id": "xyz"}, "Android ID"), ({"mac": "09:9c:aa:5a:9f:b9"}, "MAC"),
            ({"random": True, "brand": "a\"b"}, "Hãng"), ([1, 2], "không hợp lệ")]
    res = [(b, call(CLOUD + "/device", body=b)) for b, _ in BADS]
    ck("POST dữ liệu sai → 400 + câu báo đúng mục (14 kiểu), không chạy lệnh nào", all(c == 400 and w in j.get("error", "") for (b, w), (_, (c, j)) in zip(BADS, res)) and not POPENS,
       [(b, r) for (b, w), (_, r) in zip(BADS, res) if not (r[0] == 400 and w in r[1].get("error", ""))])
    SAME = [("brand", "Samsung"), ("brand", "-k"), ("model", "Galaxy S24+ (Snapdragon)"), ("model", "a`b"), ("miit", "SM-S9380"), ("miit", "-val"),
            ("imei", "868597051733687"), ("imei", "868597051733688"), ("number", ""), ("number", "12345"), ("android_id", "1a3aaa1030b3a1f0"),
            ("android_id", "0000000000000000"), ("mac", "08:9c:aa:5a:9f:b9"), ("mac", "09:9c:aa:5a:9f:b9"), ("mac", "00:00:00:00:00:00")] + GOOD + BAD
    ck("luật kiểm của cpapi (dev_ok) khớp TỪNG dòng với phonectl (dev_valid)", all(cp.dev_ok(k, v) == pc.dev_valid(k, v) for k, v in SAME),
       [(k, v) for k, v in SAME if cp.dev_ok(k, v) != pc.dev_valid(k, v)])
    ck("câu báo lỗi 2 bên giống nhau", cp._DEV_BAD == pc.DEV_BAD and cp._DEV_RE == pc.DEV_RE)

    FakePopen.script = ["DEV_STEP stop", "   ✓ ghi chú giữa chừng", "DEV_STEP write", "DEV_STEP start",
                        'DEV_OK {"brand": "Samsung", "model": "Galaxy S25 Ultra", "miit": "SM-S9380", "keys": ["imei", "miit", "model"], "up": true, "boot": true}']
    c, j = call(CLOUD + "/device", body={"id": "samsung-galaxy-s25-ultra", "imei": "new", "la": "bo qua"})
    jid = j.get("job", "")
    ck("POST hợp lệ → 200 + mã việc", c == 200 and re.fullmatch(r"[0-9a-f]{16}", jid or ""), (c, j))
    pp = POPENS[-1] if POPENS else None
    ck("  chạy `phonectl.py devset cp_abc --stdin`, thân đi qua stdin (không nằm trên dòng lệnh), bỏ khoá lạ", pp is not None and pp.cmd[-3:] == ["devset", "cp_abc", "--stdin"]
       and json.loads(pp.sent or b"{}") == {"id": "samsung-galaxy-s25-ultra", "imei": "new"} and "samsung" not in " ".join(pp.cmd), pp and (pp.cmd, pp.sent))
    c2, j2 = call(CLOUD + "/device", body={"random": True})
    ck("đang đổi mà bấm lần nữa → 409, không chạy lệnh thứ 2", c2 == 409 and len(POPENS) == 1, (c2, j2, len(POPENS)))
    c3, j3 = call(CLOUD + "/info", method="GET")
    ck("  /info báo busy trong lúc đổi", c3 == 200 and j3.get("busy") is True, j3)
    m0 = job_wait(jid, want_msg="Đang tắt máy để đổi thông tin máy…", t=3)
    pp.go(1); m1 = job_wait(jid, want_msg="Đang tắt máy để đổi thông tin máy…", t=3)
    pp.go(3); m2 = job_wait(jid, want_msg="Đang ghi thông tin máy mới…", t=3)
    pp.go(4); m3 = job_wait(jid, want_msg="Đang bật lại máy…", t=3)
    ck("chữ tiến độ đúng hợp đồng: tắt máy → ghi → bật lại", m0.get("state") == "running" and m1.get("msg") == "Đang tắt máy để đổi thông tin máy…"
       and m2.get("msg") == "Đang ghi thông tin máy mới…" and m3.get("msg") == "Đang bật lại máy…", (m0, m1, m2, m3))
    pp.go(); m4 = job_wait(jid, want_state="done")
    ck("kết quả: « Đã đổi sang Samsung Galaxy S25 Ultra (SM-S9380). Máy đã bật lại — mở lại app / game để nhận thông tin mới. »",
       m4.get("state") == "done" and m4.get("msg") == "Đã đổi sang Samsung Galaxy S25 Ultra (SM-S9380). Máy đã bật lại — mở lại app / game để nhận thông tin mới.", m4)
    time.sleep(0.2)
    c, j = call(CLOUD + "/device", body={"random": True})
    ck("vừa đổi xong (< 120 giây) → 429 kèm số giây chờ; hết bận (/info busy false)", c == 429 and re.search(r"đợi \d+ giây", j.get("error", "")) and call(CLOUD + "/info", method="GET")[1].get("busy") is False, (c, j))
    FakePopen.script = ['DEV_OK {"brand": "Samsung", "model": "Galaxy S25 Ultra", "miit": "SM-S9380", "keys": ["android_id", "imei"], "up": true, "boot": true}']
    c, j = call(CLOUD + "/device", tok="t-admin", body={"imei": "new", "android_id": "new"})
    POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="done", tok="t-admin")
    ck("admin không bị chặn 120 giây · chỉ đổi IMEI / Android ID → « Đã đổi sang Android ID / IMEI mới. … »",
       c == 200 and m.get("msg") == "Đã đổi sang Android ID / IMEI mới. Máy đã bật lại — mở lại app / game để nhận thông tin mới.", (c, m))
    ck("  việc của admin: chủ máy không xem được (việc chỉ thuộc người bấm)", call("job?id=" + j.get("job", ""), method="GET")[1].get("state") is None)
    cp._dev_t.clear()
    FakePopen.script = ["DEV_STEP stop", "DEV_STEP write", "DEV_STEP start", 'DEV_RESET_OK {"brand": "Samsung", "model": "Galaxy A15 5G", "miit": "SM-A156E", "keys": ["model"], "up": true, "boot": true}']
    c, j = call(CLOUD + "/device", body={"reset": True}); POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="done")
    ck("về mặc định → « Đã trả máy về thông tin gốc. Máy đã bật lại. »", m.get("state") == "done" and m.get("msg") == "Đã trả máy về thông tin gốc. Máy đã bật lại.", m)
    cp._dev_t.clear()
    FakePopen.script = ["DEV_STEP stop", "DEV_STEP write", "DEV_STEP start", "DEV_FAIL giả lập không nhận mã model"]
    c, j = call(CLOUD + "/device", body={"random": True}); POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="error")
    ck("lỗi → « Chưa đổi được thông tin máy: <lý do>. Máy đã được bật lại như cũ. » + hết bận + KHÔNG tính 120 giây chờ",
       m.get("state") == "error" and m.get("msg") == "Chưa đổi được thông tin máy: giả lập không nhận mã model. Máy đã được bật lại như cũ."
       and call(CLOUD + "/info", method="GET")[1].get("busy") is False and CLOUD not in cp._dev_t, m)
    FakePopen.script = ["DEV_REFUSE Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy."]
    c, j = call(CLOUD + "/device", body={"random": True}); POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="error")
    ck("phonectl từ chối → đưa nguyên câu cho khách", m.get("msg") == "Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy.", m)
    FakePopen.script = ["usage: phonectl.py [-h] {create,...}", "phonectl.py: error: argument c: invalid choice: 'devset' (choose from 'create')"]
    c, j = call(CLOUD + "/device", body={"random": True}); POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="error")
    ck("phonectl bản cũ (không có devset) → « chưa cập nhật »", "chưa cập nhật" in m.get("msg", ""), m)
    FakePopen.script = ["DEV_STEP stop"]
    c, j = call(CLOUD + "/device", body={"random": True}); POPENS[-1].go(); m = job_wait(j.get("job", ""), want_state="error")
    ck("lệnh chết giữa chừng không có dòng kết quả → báo lỗi rõ, hết bận", m.get("state") == "error" and "không trả lời" in m.get("msg", "")
       and call(CLOUD + "/info", method="GET")[1].get("busy") is False, m)
    c, j = call(CLOUD + "/device", method="PUT")
    ck("phương thức khác GET / POST → không chạy gì", c in (404, 405, 501) and "job" not in j, (c, j))
    srv.shutdown()

    # ============================================================== 5. mã nguồn
    print("\n5. Mã nguồn")
    ck('PCTL_SUB = "10/12j" giữ nguyên (sua-tat-ca nhận file theo chuỗi này)', PC_SRC.count('PCTL_SUB = "10/12j"') == 1)
    ck("CPAPI_VER 10/12j giữ nguyên", 'CPAPI_VER = "10/12j"' in CP_SRC and "cpapi bản 10/12j" in CP_SRC)
    m1 = re.search(r"cb-gen:\s*(\d+)", PC_SRC); m2 = re.search(r"cb-gen:\s*(\d+)", CP_SRC)
    ck("số đời tăng: phonectl ≥ 2026122302 · cpapi ≥ 2026122301", m1 and int(m1.group(1)) >= 2026122302 and m2 and int(m2.group(1)) >= 2026122301, (m1 and m1.group(1), m2 and m2.group(1)))
    i = PC_SRC.index("def cmd_renew(a):"); k = PC_SRC.index("\ndef ", PC_SRC.index("def renew_boot(", i) + 5)
    h = hashlib.sha256(PC_SRC[i:k].replace("\r\n", "\n").encode("utf-8")).hexdigest()
    ck("gia hạn (cmd_renew + renew_boot) KHÔNG bị đụng — đúng mã bản 23/12b", h == "91f2bae46f46db81d92a6ae02d2c334be7cfc9f71341dab8cb16544e7026a992", h)
    a = PC_SRC.index("def cmd_devset(a):"); b_ = PC_SRC.index("\ndef cmd_wallpaper(", a)
    body = "\n".join(ln.split("#", 1)[0] for ln in PC_SRC[a:b_].splitlines())
    ck("devset: bật lại máy nằm trong finally (kiểu gì cũng bật)", re.search(r"finally:[^\n]*\n(?:[^\n]*\n){0,4}?[^\n]*start_phone\(p\)", body) is not None)
    ck("devset: ghi trong khoá giả lập + kiểm lại đúng tên máy ở ô đó trước khi ghi", "_mumu_locked(go)" in body and 'str(v.get("name", "")) != nm' in body)
    ck('devset không dùng khoá "imei" của lệnh simulation (đè lên phone_imei)', '("imei", "imei")' not in PC_SRC and PC_SRC.count('DEV_SIM = (("android_id", "android_id"), ("mac", "mac_address"))') == 1)
    ck("lệnh MuMu chạy bằng danh sách tham số (không qua shell)", "shell=True" not in PC_SRC[PC_SRC.index("# ---------------------------------------------------------------- 23/12c"):b_])
    ck("argparse: devget + devset (--stdin / --json / --check) + cmd_devset được ưu tiên lượt bật", 's.add_parser("devget")' in PC_SRC and 's.add_parser("devset")' in PC_SRC
       and '"--stdin"' in PC_SRC and "cmd_rootcfg, cmd_devset)" in PC_SRC)
    g = rd(".github", "guard", "check.py"); sua = rd("windows", "sua-tat-ca.py")
    ck("không thêm chuỗi bắt buộc mới vào guard / sua-tat-ca (2 bảng MUST phải khớp nhau)", "devset" not in g and "devget" not in g and "devset" not in sua)
    # ============================================================== 6. tên thiết bị (23/12e)
    print("\n6. 23/12e — « tên thiết bị » trong Cài đặt (Giới thiệu về điện thoại) đi theo mã model mới")
    pn, fmn = make_pc("n")
    fmn.add(5, "cp_ten")
    write_state(pn, [{"name": "cp_ten", "idx": 5, "port": 16384 + 160, "ram": 4, "cpu": 4}])
    NAME = {"v": "SM-A156E", "rc": 0}; ADBC = []

    def adb_fake(*a, **k):
        a = [str(x) for x in a]; ADBC.append(a)
        if a[-3:] == ["get", "global", "device_name"]: return subprocess.CompletedProcess(a, NAME["rc"], NAME["v"] + "\n", "")
        if "put" in a and "device_name" in a: NAME["v"] = a[-1].strip("'")
        return pn._ok()
    pn.adb = adb_fake
    puts = lambda: [c for c in ADBC if "put" in c and "device_name" in c]
    gets = lambda: [c for c in ADBC if c[-3:] == ["get", "global", "device_name"]]

    ADBC.clear(); code, out = devset(pn, "cp_ten", {"id": "samsung-galaxy-s25-ultra"})
    ck("đổi mẫu máy xong → tên thiết bị (đang là mã model cũ do giả lập đặt) được đặt theo mã model mới", code == 0 and last_line(out, "DEV_OK") != ""
       and NAME["v"] == "SM-S9380" and len(puts()) == 1, (code, NAME, puts()))
    ck("lệnh đặt tên: đúng máy (-s 127.0.0.1:cổng), giá trị nằm trong nháy đơn", puts() and puts()[0][:3] == ["-s", "127.0.0.1:%d" % (16384 + 160), "shell"]
       and puts()[0][-1] == "'SM-S9380'", puts())
    ck("đặt tên SAU khi máy bật xong (đã có sự kiện boot)", ("boot", "cp_ten", False) in EV, EV)

    NAME["v"] = "May cua Hien"; ADBC.clear(); code, out = devset(pn, "cp_ten", {"id": "samsung-galaxy-s24-ultra"})
    ck("khách đã tự đặt tên khác → để nguyên, không ghi đè", code == 0 and NAME["v"] == "May cua Hien" and len(gets()) == 1 and not puts(), (code, NAME, puts()))

    NAME["v"] = "SM-S9280"; ADBC.clear(); code, out = devset(pn, "cp_ten", {"imei": "new"})
    ck("chỉ đổi IMEI (không đổi mẫu máy) → không đụng tên thiết bị", code == 0 and not gets() and not puts() and NAME["v"] == "SM-S9280", (code, ADBC))

    ADBC.clear(); code, out = devset(pn, "cp_ten", {"brand": "Samsung", "model": "Galaxy X (thu)", "miit": "SM-X (1)"})
    ck("mã model có dấu cách / ngoặc → vẫn đặt đúng (nháy đơn, không bị shell hiểu thành lệnh)", code == 0 and NAME["v"] == "SM-X (1)" and puts() and puts()[0][-1] == "'SM-X (1)'", (code, NAME, puts()))

    NAME["rc"] = 1; ADBC.clear(); code, out = devset(pn, "cp_ten", {"id": "samsung-galaxy-s23-ultra"})
    ck("adb không đọc được tên → bỏ qua, việc đổi thiết bị vẫn báo xong", code == 0 and last_line(out, "DEV_OK") != "" and not puts(), (code, out[-200:]))
    NAME["rc"] = 0

    NAME["v"] = "SM-S9180"; pn.wait_boot = lambda name, port, apps=True: False
    ADBC.clear(); code, out = devset(pn, "cp_ten", {"id": "samsung-galaxy-s22-ultra"})
    ck("máy chưa bật xong trong hạn chờ → không gọi adb đặt tên (không treo lệnh)", code == 0 and not gets() and not puts(), (code, ADBC))
    pn.wait_boot = lambda name, port, apps=True: True

    NAME["v"] = "SM-S9080"; ADBC.clear(); code, out = devset(pn, "cp_ten", {"reset": True})
    ck("trả về gốc → tên thiết bị về lại mã model gốc", code == 0 and last_line(out, "DEV_RESET_OK") != "" and NAME["v"] == "SM-A156E", (code, NAME, out[-200:]))

    ck("_dev_name_sync từ chối tên không qua luật kiểm (dấu nháy, ;, $)", not any(pn._dev_name_sync({"port": 1}, ["x"], bad) for bad in ("a'b", "a;reboot", "$(reboot)", "", "x" * 40)) and True)
    m3 = re.search(r"cb-gen:\s*(\d+)", PC_SRC)
    ck("số đời phonectl ≥ 2026122303", m3 and int(m3.group(1)) >= 2026122303, m3 and m3.group(1))
    a6 = PC_SRC.index("def cmd_devset(a):"); b6 = PC_SRC.index("\ndef cmd_wallpaper(", a6); body6 = PC_SRC[a6:b6]
    ck("devset: chỉ đặt tên khi máy đã bật xong (ok) và có đổi model / mã model; nằm SAU wait_boot",
       'if ok and any(k in want for k in ("model", "miit")):' in body6 and body6.index("wait_boot(") < body6.index("_dev_name_sync("))
    # ============================================================== 7. tên gọi cho khách (23/12f)
    print("\n7. 23/12f — #11: câu báo cho khách dùng chữ « đổi thông tin máy » (khách không hiểu « đổi thiết bị »)")
    OLD_CP = ["Đang tắt máy để đổi thiết bị…", "Đang ghi thông tin thiết bị mới…", "thông tin thiết bị của máy này", "bản có Đổi thiết bị",
              "Chưa đọc được thông tin thiết bị", "Máy vừa đổi thiết bị xong", '"Đổi thiết bị")', "Máy chưa đổi được thiết bị", "Chưa đổi được thiết bị",
              "'thiết bị mới'", "để nhận thiết bị mới"]
    left = [x for x in OLD_CP if x in CP_SRC]
    ck("cpapi: không còn câu cũ nào của công cụ này", not left, left)
    NEW_CP = {'"stop": "Đang tắt máy để đổi thông tin máy…"': 1, '"write": "Đang ghi thông tin máy mới…"': 1, '"start": "Đang bật lại máy…"': 1,
              '"Chỉ chủ máy mới xem / đổi được thông tin của máy này."': 1,
              '"Máy chủ chưa cập nhật bản có Đổi thông tin máy — báo hỗ trợ để cập nhật."': 2,
              '"Chưa đọc được thông tin máy — thử lại sau ít phút."': 1,
              'f"Máy vừa đổi thông tin xong — đợi {int(gap) + 1} giây nữa rồi thử lại."': 1,
              'new_job(me["uid"], "Đổi thông tin máy")': 1, '"Máy chưa đổi được thông tin lúc này."': 1,
              'f"Chưa đổi được thông tin máy: {why}."': 1,
              '"Chưa đổi được thông tin máy: máy chủ không trả lời — đợi 1–2 phút rồi mở lại công cụ để xem máy đã đổi chưa."': 1,
              "what or 'thông tin máy mới'": 1, '" Máy đã bật lại — mở lại app / game để nhận thông tin mới."': 1,
              '" Máy đang bật lại, đợi thêm 1–2 phút rồi mở lại app."': 1}
    bad = {k: CP_SRC.count(k) for k, n in NEW_CP.items() if CP_SRC.count(k) != n}
    ck("cpapi: đủ 14 câu theo bảng S1–S12 (đúng từng chữ, đúng số chỗ) — app / web dịch theo đúng các câu này", not bad, bad)
    OLD_PC = ["chưa đổi được thông tin thiết bị.", "chưa có mục đổi thiết bị", "rồi mới đổi thiết bị."]
    NEW_PC = ['"Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy."',
              '"Giả lập trên máy chủ này là bản cũ, chưa có mục đổi thông tin máy — báo hỗ trợ để cập nhật."',
              '"Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy."']
    ck("phonectl: 3 câu S13–S15 đã đổi, không còn câu cũ", not [x for x in OLD_PC if x in PC_SRC] and all(PC_SRC.count(x) == 1 for x in NEW_PC),
       ([x for x in OLD_PC if x in PC_SRC], [PC_SRC.count(x) for x in NEW_PC]))

    def khach_thay(src):
        """Dòng mã (bỏ phần chú thích sau dấu #, bỏ dòng ghi nhật ký print và dòng mở docstring) còn chữ « đổi thiết bị »."""
        out_ = []
        for no, ln in enumerate(src.splitlines(), 1):
            code = ln.split("#", 1)[0]
            if "print(" in code or code.lstrip().startswith('"""'): continue
            if "đổi thiết bị" in code.lower(): out_.append(no)
        return out_
    ck("không dòng mã nào của cpapi / phonectl còn đưa chữ « đổi thiết bị » cho khách", not khach_thay(CP_SRC) and not khach_thay(PC_SRC),
       (khach_thay(CP_SRC), khach_thay(PC_SRC)))
    m4_, m5_ = re.search(r"cb-gen:\s*(\d+)", PC_SRC), re.search(r"cb-gen:\s*(\d+)", CP_SRC)
    ck("số đời 23/12f: phonectl ≥ 2026122304 · cpapi ≥ 2026122304 (máy chủ mới chịu nhận bản này)",
       m4_ and int(m4_.group(1)) >= 2026122304 and m5_ and int(m5_.group(1)) >= 2026122304, (m4_ and m4_.group(1), m5_ and m5_.group(1)))
    ck("PCTL_SUB vẫn « 10/12j » · không thêm lệnh / đường API nào (chỉ đổi chữ)",
       'PCTL_SUB = "10/12j"' in PC_SRC and PC_SRC.count("def cmd_dev") == 2 and CP_SRC.count('if act == "device":') == 1,
       (PC_SRC.count("def cmd_dev"), CP_SRC.count('if act == "device":')))
finally:
    subprocess.run, subprocess.Popen = _real_run, _real_popen
    for k, v in _env0.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v
    shutil.rmtree(_tmp_home, ignore_errors=True)
    shutil.rmtree(_tmp_cp, ignore_errors=True)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
