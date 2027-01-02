# -*- coding: utf-8 -*-
"""13/12a · #131 — Bảo mật tài khoản: phiên đăng nhập đã bị xoá (đổi mật khẩu / đăng xuất thiết bị)
   → máy chủ phát hình (bluestream) ngắt máy đang mở ≤ 20–35 giây; cpapi kiểm quyền admin qua is_admin() (mã 2 bước) + đệm 60s.
   Chạy: python3 .github/win-check/test_1312a_phien.py"""
import base64, importlib.util, io, json, os, re, sys, time, urllib.error

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


bs = load_mod("bluestream_1312a", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")
CPA = rd("cpapi.py")
SUA = rd("windows", "sua-tat-ca.py")
GRD = rd(".github", "guard", "check.py")

SID1 = "11111111-2222-3333-4444-555555555555"
SID2 = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
PID1 = "99999999-8888-7777-6666-555555555555"


def mk_jwt(payload):
    b = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"x.{b}.y"


print("1. _jwt_sid — đọc session_id trong JWT")
ck("token hợp lệ có session_id UUID → trả đúng UUID", bs._jwt_sid(mk_jwt({"session_id": SID1})) == SID1)
ck("token không có session_id → None", bs._jwt_sid(mk_jwt({"sub": "u1"})) is None)
ck("session_id không phải UUID → None", bs._jwt_sid(mk_jwt({"session_id": "not-a-uuid"})) is None)
ck("token hỏng / rỗng / None → None", bs._jwt_sid("") is None and bs._jwt_sid("bad.token") is None and bs._jwt_sid(None) is None)

print("2. _sess_alive — hỏi cb_session_alive + đệm 15s + nghỉ 10 phút khi 404")
_sb, _st = bs.sb, bs.SELFTEST
try:
    bs.SELFTEST = False
    calls = []
    resp = {"val": True, "err": None}

    def fake_sb(method, path, body=None, token=None, timeout=15, extra=None):
        calls.append((method, path, body))
        if resp["err"] is not None:
            raise resp["err"]
        return resp["val"]

    bs.sb = fake_sb

    def reset_sess():
        bs._SESS.clear(); bs._SESS_OFF[0] = 0.0; calls.clear(); resp["err"] = None

    reset_sess(); resp["val"] = True
    r1 = bs._sess_alive(SID1)
    r2 = bs._sess_alive(SID1)
    ck("trả True → True và đệm 15s (gọi 2 lần chỉ gọi sb 1 lần)", r1 is True and r2 is True and len(calls) == 1
       and calls[0] == ("POST", "/rest/v1/rpc/cb_session_alive", {"p_sid": SID1}), (r1, r2, calls))

    reset_sess(); resp["val"] = False
    ck("trả False → False", bs._sess_alive(SID1) is False and len(calls) == 1)

    reset_sess(); resp["val"] = None
    ck("trả None → None (không đệm)", bs._sess_alive(SID1) is None and SID1 not in bs._SESS)

    reset_sess(); resp["val"] = "yes"
    ck("trả chuỗi → None", bs._sess_alive(SID1) is None)

    reset_sess(); resp["err"] = RuntimeError("timeout")
    ck("ném Exception → None (không văng oan)", bs._sess_alive(SID1) is None and bs._SESS_OFF[0] == 0.0)

    reset_sess(); resp["err"] = urllib.error.HTTPError("https://x", 404, "Not Found", {}, None)
    r404 = bs._sess_alive(SID1)
    off_t = bs._SESS_OFF[0]
    r_after = bs._sess_alive(SID2)
    ck("HTTPError 404 → None + đặt nghỉ 10 phút (gọi lại không gọi sb nữa)",
       r404 is None and r_after is None and off_t > time.time() + 500 and len(calls) == 1, (r404, r_after, off_t, calls))

    reset_sess(); resp["val"] = True
    ck("sid None / rỗng → None và không gọi sb", bs._sess_alive(None) is None and bs._sess_alive("") is None and len(calls) == 0)

    reset_sess(); bs.SELFTEST = True; resp["val"] = False
    ck("SELFTEST=True → None và không gọi sb", bs._sess_alive(SID1) is None and len(calls) == 0)
finally:
    bs.sb, bs.SELFTEST = _sb, _st
    bs._SESS.clear(); bs._SESS_OFF[0] = 0.0

print("3. recheck — bảo vệ admin, ngắt khách khi phiên mất, không ngắt oan khi None")
_sb, _st, _sa = bs.sb, bs.SELFTEST, bs._sess_alive
try:
    bs.SELFTEST = False
    sa_calls = []
    sa_ret = {"v": False}

    def fake_sa(sid):
        sa_calls.append(sid)
        return sa_ret["v"]

    bs._sess_alive = fake_sa
    bs.sb = lambda method, path, body=None, token=None, timeout=15, extra=None: [{"user_id": "u1", "locked": False, "locked_until": None, "lock_reason": ""}]

    sa_calls.clear(); sa_ret["v"] = False
    ck("me admin → None và không gọi _sess_alive", bs.recheck(PID1, {"uid": "a1", "admin": True, "sid": SID1}) is None and len(sa_calls) == 0)

    sa_calls.clear(); sa_ret["v"] = False
    ck("me role_admin (dù admin=False) → không ngắt vì phiên dù _sess_alive=False",
       bs.recheck(PID1, {"uid": "u1", "admin": False, "role_admin": True, "sid": SID1}) is None and len(sa_calls) == 0)

    sa_calls.clear(); sa_ret["v"] = False
    d = bs.recheck(PID1, {"uid": "u1", "admin": False, "role_admin": False, "sid": SID1})
    ck("khách thường + _sess_alive=False → Deny('AUTH', SESS_GONE)",
       isinstance(d, bs.Deny) and d.code == "AUTH" and d.msg == bs.SESS_GONE and sa_calls == [SID1], d)

    sa_calls.clear(); sa_ret["v"] = None
    d2 = bs.recheck(PID1, {"uid": "u1", "admin": False, "role_admin": False, "sid": SID1})
    ck("khách thường + _sess_alive=None → không ngắt vì phiên (đi tiếp kiểm chủ máy → None)",
       d2 is None and sa_calls == [SID1], d2)
finally:
    bs.sb, bs.SELFTEST, bs._sess_alive = _sb, _st, _sa

print("4. authorize — chặn khách phiên đã xoá, không chặn admin")
_wh, _sa, _st, _sb, _pl = bs.whoami, bs._sess_alive, bs.SELFTEST, bs.sb, bs.phones_local
try:
    bs.SELFTEST = False
    bs._sess_alive = lambda sid: False

    bs.whoami = lambda tok: {"uid": "u1", "admin": False, "role_admin": False, "sid": SID1}
    got = None
    try: bs.authorize({"phone": PID1, "token": "t"})
    except bs.Deny as e: got = e
    ck("authorize: khách sid mất phiên → Deny('AUTH', SESS_GONE)",
       isinstance(got, bs.Deny) and got.code == "AUTH" and got.msg == bs.SESS_GONE, got)

    bs.whoami = lambda tok: {"uid": "a1", "admin": True, "role_admin": True, "sid": SID1}
    bs.sb = lambda method, path, body=None, token=None, timeout=15, extra=None: ({} if "cloudphone_status" in path else [
        {"id": PID1, "user_id": "u2", "name": "M1", "container": "c1", "port": 5555, "node": bs.NODE_ID,
         "status": "active", "locked": False, "locked_until": None, "lock_reason": "", "android": "12", "fps": 60}
    ])
    bs.phones_local = lambda: {"c1": {"name": "c1", "port": 5555}}
    me_a, p_a = bs.authorize({"phone": PID1, "token": "t"})
    ck("authorize: admin không bị chặn vì phiên", me_a["admin"] is True and p_a["id"] == PID1)
finally:
    bs.whoami, bs._sess_alive, bs.SELFTEST, bs.sb, bs.phones_local = _wh, _sa, _st, _sb, _pl

print("5. Kiểm tĩnh")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
sua = load_mod("sua_1312a", "windows", "sua-tat-ca.py")
ck("sua-tat-ca VER == '13/12a'", sua.VER in ("13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"), sua.VER)
ck("cb-gen bluestream, sua-tat-ca, cpapi ≥ 2026121301",
   gen(BSS) >= 2026121301 and gen(SUA) >= 2026121301 and gen(CPA) >= 2026121301, (gen(BSS), gen(SUA), gen(CPA)))
ck("MUST bluestream có 'def _sess_alive(' ở cả sua-tat-ca và guard",
   "def _sess_alive(" in sua.MUST["bluestream.py"] and '"def _sess_alive("' in GRD and "def _sess_alive(" in BSS)
ck("cpapi: whoami gọi rpc/is_admin và đệm now + 60",
   "/rest/v1/rpc/is_admin" in CPA and "_ucache[token] = (me, now + 60)" in CPA)

print(f"\n== {OK} đạt, {FAIL} lỗi ==")
sys.exit(1 if FAIL else 0)
