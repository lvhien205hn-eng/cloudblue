# -*- coding: utf-8 -*-
"""07.12a · Thử ⚖️ CÂN CPU của agent máy PC (pcagent.cf_plan / cf_round / Agent.cf_tick / chrome_info) trên Windows GIẢ — chạy được ở mọi máy:
     python winpc/tests/test_cpufair.py
   Thêm --that trên máy Windows thật có ≥ 2 nhóm CPU: đo thật (chỉ thử, KHÔNG dời gì) bằng CfWin."""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("lib", "agent"): sys.path.insert(0, os.path.join(HERE, "..", d))
import pcagent as A                                   # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", extra)


class FakeW:
    """Windows giả: 2 nhóm × 36 luồng. procs = {pid: (tên, phiên, lúc tạo, luồng đang dùng, nhóm)}; mỗi tiến trình 4 luồng."""
    def __init__(self, procs, gpct, ng=2, deny=()):
        self.p, self.gpct, self.ng, self.deny = dict(procs), list(gpct), ng, set(deny)
        self.tg = {}; self.cpu = {}; self.moves = []; self.calls = 0
        for pid, (_, _, _, _, g) in self.p.items():
            for i in range(4): self.tg[pid * 10 + i] = g
            self.cpu[pid] = 0

    def ngroups(self): return self.ng

    def cpu_groups(self):
        self.calls += 1; out = {}
        for g in range(self.ng):
            for i in range(36):
                tot = self.calls * 1000; out[(g, i)] = (int(tot * self.gpct[g] / 100.0), tot)
        return out

    def procs(self): return {pid: v[0] for pid, v in self.p.items()}
    def session(self, pid): return self.p[pid][1] if pid in self.p else None

    def threads(self, pids):
        return {pid: [t for t in self.tg if t // 10 == pid] for pid in pids if pid in self.p}

    def ptimes(self, pids):
        out = {}
        for pid in pids:
            if pid not in self.p: continue
            self.cpu[pid] += int(self.p[pid][3] * A.CF_SAMPLE_S * 1e7)
            out[pid] = (self.p[pid][2], self.cpu[pid])
        return out

    def tgroups(self, tids): return {t: self.tg[t] for t in tids if t in self.tg}

    def move(self, tids, g):
        ok = den = 0
        for t in tids:
            if t // 10 in self.deny: den += 1; continue
            self.tg[t] = g; ok += 1
        self.moves.append((sorted({t // 10 for t in tids}), g))
        return ok, den, 0


class Clock:
    def __init__(self, t): self.t = t
    def __call__(self): return self.t
    def sleep(self, s): self.t += s


def run(w, path, on=True, dry=False, t=1796600000.0, mypid=999):
    c = Clock(t)
    return A.cf_round(w, path, on=on, dry=dry, now=c, sleep=c.sleep, mypid=mypid)


print("1. cf_plan — chọn tiến trình dời (cùng công thức máy chủ cloud phone)")
G = lambda a, b: [{"n": 36, "pct": a}, {"n": 36, "pct": b}]
m, i = A.cf_plan(G(25, 2), {"a": {"g": 0, "use": 5}}, {}, 1e9)
ck("rảnh (nhóm nóng < 35%) → không dời, why=ranh", m == [] and i["why"] == "ranh", (m, i))
m, i = A.cf_plan(G(40, 30), {"a": {"g": 0, "use": 3}}, {}, 1e9)
ck("lệch < 15 điểm → không dời, why=deu", m == [] and i["why"] == "deu", (m, i))
m, i = A.cf_plan(G(70, 10), {"a": {"g": 0, "use": 4}, "b": {"g": 0, "use": 11}, "c": {"g": 0, "use": 30}, "d": {"g": 1, "use": 3}}, {}, 1e9)
ck("lệch 70/10 → dời tiến trình vừa khít phần lệch (cần 10,8 luồng → b 11 luồng), không dời tiến trình quá to (c) hay ở nhóm nguội (d)",
   [x[0] for x in m] == ["b"] and m[0][1:3] == (0, 1), (m, i))
m, i = A.cf_plan(G(70, 10), {"b": {"g": 0, "use": 11}}, {"b": {"t": 1e9 - 60}}, 1e9)
ck("tiến trình vừa dời (< 15 phút) → nghỉ, why=khongcomay", m == [] and i["why"] == "khongcomay", (m, i))
m, i = A.cf_plan(G(70, 10), {"b": {"g": 0, "use": 11}}, {"b": {"deny": 1e9 + 60}}, 1e9)
ck("tiến trình chặn đổi luồng (chưa hết 6 giờ) → không thử", m == [], (m, i))
m, i = A.cf_plan(G(90, 10), {k: {"g": 0, "use": 4} for k in "abcde"}, {}, 1e9)
ck("tối đa CF_MAX = 2 tiến trình / lượt", len(m) == 2, m)
m, i = A.cf_plan([{"n": 72, "pct": 90}], {"a": {"g": 0, "use": 4}}, {}, 1e9)
ck("1 nhóm CPU → why=1nhom", m == [] and i["why"] == "1nhom")

print("2. cf_round — Windows giả (2 × 36 luồng)")
tmp = tempfile.mkdtemp(prefix="cbcf-")
path = os.path.join(tmp, "logs", "cpufair.json")
procs = {101: ("Ld9BoxHeadless.exe", 1, 5001, 11.0, 0), 102: ("Ld9BoxHeadless.exe", 1, 5002, 4.0, 0), 103: ("chrome.exe", 1, 5003, 0.01, 0),
         104: ("svchost.exe", 0, 5004, 9.0, 0), 105: ("dwm.exe", 1, 5005, 6.0, 0), 999: ("python.exe", 1, 5006, 8.0, 0),
         106: ("game.exe", 1, 5007, 3.0, 1)}
w = FakeW(procs, [70, 10])
res, acts = run(w, path)
st = json.load(open(path, encoding="utf-8"))
ck("lệch 70/10 → dời Ld9BoxHeadless pid 101 (11 luồng) sang CPU 2; KHÔNG đụng dịch vụ (phiên 0), dwm.exe, chính agent (pid của agent)",
   w.moves == [([101], 1)] and all(w.tg[1010 + i] == 1 for i in range(4)), w.moves)
ck("info.cpu_fair cùng dạng máy chủ: g · n · vm · use · mv24 · last · cfg · pin · pc", res and res["g"] == [70.0, 10.0] and res["n"] == [36, 36]
   and res["mv24"] == 1 and res["last"][0]["n"] == "Ld9BoxHeadless.exe" and res["last"][0]["to"] == 1 and res["pin"] == 1 and res["cfg"] == [35.0, 15.0, 2, 900]
   and res.get("pc") == 1, res)
ck("nhật ký: '… dời sang CPU 2 …'", any("dời sang CPU 2" in a for a in acts), acts)
k101 = "101:5001"
ck("sổ cpufair.json: ghim 1 + nhà 0 + giờ dời + pid + lúc tạo; tiến trình đứng yên (chrome 0,01 luồng) không vào sổ",
   st["procs"][k101]["pin"] == 1 and st["procs"][k101]["home"] == 0 and st["procs"][k101]["c"] == 5001 and "103:5003" not in st["procs"] and len(st["log"]) == 1,
   st["procs"])
# luồng mới sinh ở nhóm cũ → lượt sau dời nốt
w.tg[1015] = 0
w.gpct = [40, 40]
res2, _ = run(w, path, t=1796600060.0)
ck("lượt sau: luồng mới sinh của tiến trình đã ghim → dời nốt về CPU 2; 2 CPU đều → không dời thêm (why=deu)",
   w.tg[1015] == 1 and res2["why"] == "deu" and res2["mv24"] == 1, (w.tg[1015], res2))
# tiến trình kết thúc, PID được dùng lại → không nhầm
w.p[101] = ("other.exe", 1, 6001, 0.0, 0)
for i in range(4): w.tg[1010 + i] = 0
res3, _ = run(w, path, t=1796600120.0)
st3 = json.load(open(path, encoding="utf-8"))
ck("PID dùng lại (lúc tạo khác) → bỏ ghim cũ, không dời luồng của tiến trình mới", k101 not in st3["procs"] and all(w.tg[1010 + i] == 0 for i in range(4)), st3["procs"])

print("3. tắt / chặn / 1 nhóm / thử")
tmp2 = tempfile.mkdtemp(prefix="cbcf-"); p2 = os.path.join(tmp2, "cpufair.json")
w2 = FakeW({201: ("MuMuVMMHeadless.exe", 1, 7001, 11.0, 0)}, [70, 10])
run(w2, p2)
ck("dời thật: pid 201 sang CPU 2", w2.moves == [([201], 1)])
off, acts_off = run(w2, p2, on=False, t=1796600060.0)
ck("admin TẮT → trả tiến trình đã dời về nhóm cũ (CPU 1) 1 lần, info.cpu_fair = {off: true}",
   off.get("off") is True and off["reset"] == 1 and w2.moves[-1] == ([201], 0) and all(w2.tg[2010 + i] == 0 for i in range(4)), (off, w2.moves))
ck("sổ sau khi tắt: rỗng", json.load(open(p2, encoding="utf-8"))["procs"] == {})
w3 = FakeW({301: ("game.exe", 1, 8001, 11.0, 0)}, [70, 10], deny={301}); p3 = os.path.join(tmp2, "c3.json")
r3, a3 = run(w3, p3)
ck("app chặn đổi luồng → deny 6 giờ, báo web deny=1", r3["deny"] == 1 and r3["mv24"] == 0 and any("chặn" in a for a in a3), (r3, a3))
w4 = FakeW({401: ("game.exe", 1, 9001, 11.0, 0)}, [70], ng=1)
r4, _ = run(w4, os.path.join(tmp2, "c4.json"))
ck("máy 1 nhóm CPU (VPS ảo hoá, máy ≤ 64 luồng) → None (không báo web), không dời", r4 is None and w4.moves == [])
w5 = FakeW({501: ("game.exe", 1, 9101, 11.0, 0)}, [70, 10]); p5 = os.path.join(tmp2, "c5.json")
r5, a5 = run(w5, p5, dry=True)
ck("--dry: chỉ in '(thử) … sẽ dời', không dời, không ghi sổ", w5.moves == [] and not os.path.exists(p5) and any("(thử)" in a for a in a5), a5)

w6 = FakeW({601: ("RobloxPlayerBeta.exe", 1, 9201, 11.0, 0), 602: ("RobloxPlayerBeta.exe", 1, 9202, 11.0, 1)}, [70, 10]); p6 = os.path.join(tmp2, "c6.json")
run(w6, p6)
w6.gpct = [10, 70]
r6, _ = run(w6, p6, t=1796600063.0)
ck("07.12c: vừa dời 1 Roblox → 63 giây sau lệch ngược KHÔNG dời Roblox khác về (cả máy chờ 10 phút, why=cho)", w6.moves == [([601], 1)] and r6["why"] == "cho", (w6.moves, r6))
r6b, _ = run(w6, p6, t=1796600000.0 + A.CF_GAP_S + 5)
ck("hết 10 phút → được dời tiếp", len(w6.moves) == 2 and r6b["mv24"] == 2, (w6.moves, r6b))

print("4. Agent.cf_tick — công tắc + máy chủ cloud phone")


class Ag(A.Agent):
    def __init__(self, base, cfg=None, man=None):
        self.base, self.cfg, self.last_manifest = base, cfg or {}, man
        self.cf_res = None; self.cf_at = 0.0; self.cf_off = False; self.cf_srv = None; self.logs = []
        self.chrome_status = ""; self.chrome_ver = ""; self.chrome_err = ""; self.chrome_tries = 0

    def log(self, m): self.logs.append(m)


b6 = tempfile.mkdtemp(prefix="cbcf-ag-")
ag = Ag(b6)
w6 = FakeW({601: ("Ld9BoxHeadless.exe", 1, 9201, 11.0, 0)}, [70, 10])
A_time = A.time.time
ck("cf_want: mặc định BẬT · cb.json cpu_fair=false → TẮT · bản kê cpu_fair=false → TẮT",
   Ag(b6).cf_want() and not Ag(b6, {"cpu_fair": False}).cf_want() and not Ag(b6, man={"ver": "x", "cpu_fair": False}).cf_want()
   and Ag(b6, man={"ver": "x"}).cf_want())
r6 = ag.cf_tick(w6, srv_paths=())
ck("cf_tick: dời + ghi nhật ký '[cân CPU] …' + info.cpu_fair (cf_info)", w6.moves and any(x.startswith("[cân CPU]") for x in ag.logs) and ag.cf_info() == r6, ag.logs)
ag.last_manifest = {"ver": "x", "cpu_fair": False}
r7 = ag.cf_tick(w6, srv_paths=()); n7 = len(w6.moves)
r8 = ag.cf_tick(w6, srv_paths=())
ck("admin tắt → trả về 1 lần, các lượt sau không gọi gì nữa; web thấy 'off'", r7.get("off") and len(w6.moves) == n7 and r8 is r7 and ag.cf_info().get("off"), (r7, r8))
srvf = os.path.join(b6, "phonectl.py"); open(srvf, "w").close()
ag2 = Ag(b6); w9 = FakeW({701: ("MuMuVMMHeadless.exe", 1, 9301, 11.0, 0)}, [70, 10])
ck("máy chủ cloud phone (có phonectl.py) → không cân (cloudphoned lo), không báo web", ag2.cf_tick(w9, srv_paths=(srvf,)) is None and w9.moves == [] and ag2.cf_info() is None)

print("5. chrome_info (VPS ảo hoá báo web tình trạng Chrome)")
c = Ag(b6)
ck("chưa xét / không phải VPS ảo hoá → None", c.chrome_info() is None and (setattr(c, "chrome_status", "not_vm") or c.chrome_info() is None))
c.chrome_status, c.chrome_ver, c.chrome_tries = "present", "131.0.6778.86", 0
ck("đã có Chrome → {s: present, v: 131.0.6778.86}", c.chrome_info() == {"s": "present", "v": "131.0.6778.86"}, c.chrome_info())
c.chrome_status, c.chrome_ver, c.chrome_tries, c.chrome_err = "fail", "", 2, "URLError: <urlopen error [SSL] … >ạ"
ck("lỗi → {s: fail, n: 2, e: lỗi (chỉ chữ ASCII)}", c.chrome_info()["s"] == "fail" and c.chrome_info()["n"] == 2 and c.chrome_info()["e"].isascii(), c.chrome_info())
src = open(A.__file__, encoding="utf-8").read()
ck("chrome_heal: cài lỗi → thử lại theo bậc 600/1800/3600/7200s ngay trong lần chạy (chrome_retry_at), tới đủ CHROME_MAX_TRIES=5",
   "self.chrome_retry_at = self.s.now() + retry_delay_s(tries)" in src and "self.s.now() >= self.chrome_retry_at" in src
   and A.RETRY_STEPS_S == (600, 1800, 3600, 7200) and A.CHROME_MAX_TRIES == 5)
ck("info(): gửi chrome + cpu_fair · cmd_run: chạy luồng cân CPU trên Windows", 'i["chrome"] = c' in src and 'i["cpu_fair"] = f' in src
   and "if WIN: cf_start(ag, log)" in src)

if "--that" in sys.argv:
    print("6. đo THẬT trên máy này (CfWin, chỉ thử — không dời gì)")
    w = A.CfWin(); ng = w.ngroups()
    print("   số nhóm CPU:", ng, "· luồng mỗi nhóm:", [int(w.k.GetActiveProcessorCount(g)) for g in range(ng)])
    p = os.path.join(tempfile.mkdtemp(prefix="cbcf-that-"), "cpufair.json")
    r, acts = A.cf_round(w, p, dry=True)
    print("   kết quả:", json.dumps(r, ensure_ascii=False)); [print("   ", a) for a in acts]
    ck("CfWin đọc được % từng nhóm + tiến trình của khách (phiên ≥ 1)", ng < 2 or (r and len(r["g"]) == ng and sum(r["vm"]) >= 1), r)

print("\nKẾT QUẢ: %d đạt · %d lỗi" % (OK, FAIL))
sys.exit(1 if FAIL else 0)
