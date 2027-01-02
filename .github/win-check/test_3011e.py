# -*- coding: utf-8 -*-
"""30/11e · 🪪 TRÙNG TÊN MÁY CHỦ + KHÔNG VÀO MÁY THEO SỐ CỔNG.
   Chuyện thật 30/11: máy chủ B (tên đúng "winB") mất dòng trong cloudphone.conf → bảng CloudBlue điền NODE_ID / tên miền mặc định của máy chủ A
   ("winA") → 2 máy cùng báo cáo là winA. Khách của A trúng địa chỉ của B thì B thấy "đúng tên máy chủ" rồi vào THEO SỐ CỔNG ghi trên web —
   cổng đó trên B là máy của khách khác. Khách của B thì "không tìm thấy máy".
   1. bluestream: chỉ vào máy có tên trong danh sách máy của chính máy chủ đó · cổng theo danh sách · máy đỗ thôi ghi địa chỉ lên web
   2. cloudphoned: 2 máy cùng tên → máy không giữ máy khách cũ của tên đó tự đỗ + tự chạy lệnh sửa; máy thật chạy tiếp + báo web
   3. sua-tat-ca: tìm đúng tên theo máy khách đang nằm ở đây → sửa cloudphone.conf (BOM, dòng trùng) + ghi lại máy chủ cho máy tạo nhầm tên
   4. dấu bản 30/11e khớp giữa sua-tat-ca và các file · bảng CloudBlue thôi tự điền win1 · thẻ máy chủ trên web có dòng cảnh báo
   (cpapi: xem test_cpapi_real.py phần 4.)   Chạy: python3 .github/win-check/test_3011e.py"""
import ast, contextlib, importlib.util, io, json, os, re, sys, tempfile, time as _tm, types, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()


CPD, BSS, SUA, CPA, PAN, WEB = rd("cloudphoned.py"), rd("windows", "bluestream.py"), rd("windows", "sua-tat-ca.py"), rd("cpapi.py"), rd("windows", "panel.py"), rd("blueroblox-site", "index.html")
CPM, BSM = ast.parse(CPD), ast.parse(BSS)


def pick(mod, names, g, src="x.py"):
    for node in mod.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign)) and (getattr(node, "name", None) in names or
                (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), src, "exec"), g)
    return g


# Tên máy / tên miền dưới đây đều là đồ giả (dải tài liệu).
A_OLD = ["cp_a%09d" % i for i in range(1, 13)]                 # 12 máy đang thuê cũ nhất của winA — nằm trên máy chủ A (cổng kiểu 5555 + 2n)
B_OWN = ["cp_b%09d" % i for i in range(1, 6)]                  # 5 máy của winB — nằm trên máy chủ B
B_NEW = ["cp_n%09d" % i for i in range(1, 4)]                  # 3 máy khách mua lúc B mang nhầm tên winA — web ghi winA, máy nằm trên B

print("1. bluestream · chỉ vào máy nằm trên CHÍNH máy chủ này")
td = tempfile.mkdtemp(prefix="bs3011e-"); PJ = os.path.join(td, "phones.json"); PARK = os.path.join(td, "node-park.json")
ROWS, LOGS, KICK = {}, [], []


class _HE(Exception):
    code = 400


def _sb(method, path, body=None, token=None, extra=None, timeout=15):
    if "/cloud_phones?id=eq." in path:
        r = ROWS.get(path.split("id=eq.", 1)[1].split("&", 1)[0]); return [dict(r)] if r else []
    return []


B = {"re": re, "time": _tm, "json": json, "os": os, "sys": sys, "PHONES_JSON": PJ, "NODE_PARK_F": PARK, "NODE_ID": "winA", "PRIMARY": False, "SELFTEST": False,
     "WIN": False, "PHONECTL": os.path.join(td, "phonectl.py"), "B": td, "_REALCOL": {"off": 0.0}, "log": lambda *a: LOGS.append(" ".join(str(x) for x in a)),
     "whoami": lambda t: {"uid": "u1", "admin": False} if t == "t1" else {"uid": "adm", "admin": True} if t == "ta" else None, "sb": _sb,
     "shared_with": lambda pid, uid: False, "locked": lambda p: False, "maint": lambda: {}, "_sess_alive": lambda sid: None,
     "urllib": types.SimpleNamespace(error=types.SimpleNamespace(HTTPError=_HE), parse=urllib.parse),
     "subprocess": types.SimpleNamespace(Popen=lambda *a, **k: KICK.append(a), DEVNULL=-3)}
pick(BSM, ("Deny", "phones_local", "phones_json", "node_parked", "foreign_note", "_foreign", "authorize"), B, "bluestream.py")


def auth(pid, tok="t1"):
    try: return B["authorize"]({"phone": pid, "token": tok})
    except B["Deny"] as e: return (e.code, e.msg)


P_A, P_B, P_N = "aaaaaaaa-0000-4000-8000-0000000000a1", "aaaaaaaa-0000-4000-8000-0000000000b1", "aaaaaaaa-0000-4000-8000-0000000000c1"
base = {"user_id": "u1", "name": "Máy", "status": "active", "locked": False, "android": "12", "fps": 30}
# máy chủ B đang mang nhầm tên winA: danh sách máy của B có máy của winB + máy mới tạo
json.dump({"phones": [{"name": B_OWN[0], "port": 16576}, {"name": B_NEW[0], "port": 16448}]}, open(PJ, "w"))
ROWS[P_A] = dict(base, id=P_A, container=A_OLD[0], port=5567, node="winA")      # khách của máy chủ A (máy nằm trên A, cổng 5567)
ROWS[P_N] = dict(base, id=P_N, container=B_NEW[0], port=16400, node="winA")     # máy tạo trên B dưới tên winA, web ghi cổng cũ
ROWS[P_B] = dict(base, id=P_B, container=B_OWN[0], port=16576, node="winB")     # khách của winB
r = auth(P_A)
ck("khách của máy chủ A trúng máy chủ B (cùng tên winA): máy KHÔNG nằm ở B → từ chối 'Máy nằm ở máy chủ khác' (trước đây: vào cổng 5567 = máy khách khác)",
   r == ("OFFLINE", "Máy nằm ở máy chủ khác — hãy mở lại."), r)
ck("  … admin mở cũng không được vào theo số cổng", auth(P_A, "ta") == ("OFFLINE", "Máy nằm ở máy chủ khác — hãy mở lại."))
ck("  … ghi nhật ký 1 dòng nói rõ (không lặp mỗi lần khách thử lại)", len([l for l in LOGS if A_OLD[0] in l and "KHÔNG nằm trên máy chủ này" in l]) == 1 and
   (auth(P_A), len([l for l in LOGS if A_OLD[0] in l]))[1] == 1, LOGS)
r = auth(P_N)
ck("máy nằm ở đây: vào được, cổng lấy theo danh sách của máy chủ (16448) chứ không theo web (16400)", isinstance(r[1], dict) and r[1]["port"] == 16448, r)
ck("máy của tên máy chủ khác (winB) → như cũ: 'Máy nằm ở máy chủ khác'", auth(P_B)[0] == "OFFLINE" and "máy chủ khác" in auth(P_B)[1])
open(PJ, "w").write("{đang ghi dở")
r = auth(P_N)
ck("danh sách máy đang ghi dở / hỏng → chưa biết máy có ở đây không: từ chối tạm ('chưa sẵn sàng' — app tự thử lại), KHÔNG vào theo cổng web",
   r == ("OFFLINE", "Máy chưa sẵn sàng, thử lại sau ít giây.") and B["phones_local"]() is None, r)
os.remove(PJ)
ck("máy chủ chưa có danh sách máy (chưa có máy nào) → mọi máy đều 'ở máy chủ khác'", B["phones_local"]() == {} and auth(P_N)[1] == "Máy nằm ở máy chủ khác — hãy mở lại.")
ck("mã máy sai / chưa đăng nhập → như cũ", auth("x")[0] == "BAD" and auth(P_A, "sai")[0] == "AUTH")
ck("node_parked(): chưa có file → không đỗ", B["node_parked"]() is False)
json.dump({"park": True, "node": "winA", "t": int(_tm.time())}, open(PARK, "w"))
ck("node_parked(): cloudphoned vừa báo máy này không phải chủ tên winA → đỗ", B["node_parked"]() is True)
json.dump({"park": True, "node": "winA", "t": int(_tm.time()) - 1000}, open(PARK, "w"))
ck("  … báo đã cũ quá 15 phút (cloudphoned thôi báo) → hết đỗ", B["node_parked"]() is False)
json.dump({"park": True, "node": "winB", "t": int(_tm.time())}, open(PARK, "w"))
ck("  … file của tên máy chủ khác (đã sửa NODE_ID) → không đỗ", B["node_parked"]() is False)
ck("publish_loop: máy đỗ KHÔNG ghi địa chỉ của mình đè lên dòng máy chủ thật trên web",
   re.search(r"if node_parked\(\):[^\n]*\n[^\n]*\n\s+last = None; warned = True; time\.sleep\(60\); continue\n\s+sb\(\"PATCH\", f\"/rest/v1/cloud_nodes\?id=eq\.", BSS))
ck("bluestream: dấu bản 30/11e + dòng khởi động", 'BS_SUB = "06/12g"' in BSS and 'log("bản 30/11e: chỉ vào máy nằm trên CHÍNH máy chủ này' in BSS)
ck("authorize không còn nhánh 'không có trong danh sách thì dùng cổng trên web'", "ps = phones_json().get(p.get(\"container\")" not in BSS and "if not ps:" in BSS)

print("2. cloudphoned · 2 máy cùng NODE_ID: máy đến sau tự đỗ, máy thật chạy tiếp")
td2 = tempfile.mkdtemp(prefix="cpd3011e-"); PJ2 = os.path.join(td2, "phones.json"); PARK2 = os.path.join(td2, "logs", "node-park.json")
W = {"host": "MAY-A", "upd": 0, "rows": [{"container": n} for n in A_OLD], "fail": False}
NOTES, HEALS, OUT = [], [], []


def _sb2(method, path, body=None, extra=None):
    if W["fail"]: raise OSError("mất mạng")
    if path.startswith("cloud_nodes?id=eq."):
        W["upd"] += 1; return [{"updated_at": "t%d" % W["upd"], "host": W["host"]}]
    if path.startswith("cloud_phones?node=eq."): return list(W["rows"])
    return []


def mk(host, local):
    json.dump({"phones": [{"name": n, "port": 16384 + 32 * i} for i, n in enumerate(local)]}, open(PJ2, "w"))
    g = {"json": json, "os": os, "time": _tm, "sys": sys, "urllib": types.SimpleNamespace(parse=urllib.parse), "PHONES_JSON": PJ2, "NODE_PARK_F": PARK2, "NODE_ID": "winA",
         "MY_HOST": host, "NODE_GUARD": True, "WIN": True, "sb": _sb2, "notify": lambda t: NOTES.append(t), "print": lambda *a: OUT.append(" ".join(str(x) for x in a))}
    pick(CPM, ("_ng", "ng_local", "ng_senior", "ng_write", "node_guard"), g, "cloudphoned.py")
    g["ng_heal"] = lambda: HEALS.append(1)
    return g


g = mk("MAY-A", A_OLD); W["host"] = "MAY-A"
ck("1 máy 1 tên (dòng trên web do chính mình ghi) → không đỗ, không cảnh báo", [g["node_guard"]() for _ in range(8)] == [False] * 8 and g["_ng"]["clash"] is None and not NOTES)
W["host"] = "MAY-B"                                             # máy B bắt đầu ghi cùng tên
r = [g["node_guard"]() for _ in range(2)]
ck("máy khác ghi cùng tên 1–2 lượt (vừa đổi tên máy Windows / vừa cài lại) → chưa kết luận", r == [False, False] and g["_ng"]["clash"] is None and not NOTES)
r = g["node_guard"]()
ck("≥ 3 lượt: máy THẬT (giữ máy khách cũ nhất của tên này) vẫn chạy + báo web metrics.clash + nhắn admin 1 lần",
   r is False and g["_ng"]["park"] is False and (g["_ng"]["clash"] or {}).get("host") == "MAY-B" and len(NOTES) == 1 and "MAY-B" in NOTES[0] and not HEALS, (r, g["_ng"], NOTES))
[g["node_guard"]() for _ in range(5)]
ck("  … không nhắn lặp mỗi 30 giây", len(NOTES) == 1 and not os.path.isfile(PARK2))
W["host"] = "MAY-A"; [g["node_guard"]() for _ in range(6)]
ck("  … máy kia thôi ghi → hết cảnh báo", g["_ng"]["clash"] is None)

NOTES.clear(); OUT.clear(); W["host"] = "MAY-A"                 # giờ đứng ở máy B: dòng trên web luôn do máy A ghi
g = mk("MAY-B", B_OWN + B_NEW)
r = [g["node_guard"]() for _ in range(3)]
ck("máy ĐẾN SAU (không giữ máy khách cũ nào của tên này) → lượt thứ 3 tự ĐỖ", r == [False, False, True] and g["_ng"]["park"] is True, (r, g["_ng"]))
d = json.load(open(PARK2))
ck("  … ghi logs/node-park.json (bluestream đọc) · nhắn admin · tự chạy lệnh sửa", d.get("park") is True and d.get("node") == "winA" and d.get("other") == "MAY-A"
   and len(NOTES) == 1 and "MAY-B" in NOTES[0] and len(HEALS) == 1 and any("TRÙNG TÊN MÁY CHỦ" in o for o in OUT), (d, NOTES, HEALS))
r = [g["node_guard"]() for _ in range(6)]
ck("  … đỗ tiếp tới khi sửa xong (kể cả lượt không hỏi được web)", r == [True] * 6 and len(NOTES) == 1)
W["fail"] = True
ck("  … mất mạng: giữ nguyên trạng thái đỗ", g["node_guard"]() is True); W["fail"] = False
W["rows"] = [{"container": B_NEW[0]}] + [{"container": n} for n in A_OLD]
ck("máy khách cũ nhất của tên này lại nằm ở đây (admin đã chuyển máy / sửa xong) → hết đỗ, ghi park=false", g["node_guard"]() is False and g["_ng"]["park"] is False
   and json.load(open(PARK2)).get("park") is False)
W["rows"] = []
g = mk("MAY-B", B_OWN); r = [g["node_guard"]() for _ in range(6)]
ck("tên này chưa có máy đang thuê nào (không đủ căn cứ ai là chủ) → không tự đỗ", r == [False] * 6 and g["_ng"]["park"] is False)
W["rows"] = [{"container": n} for n in A_OLD]
open(PJ2, "w").write("{hỏng"); g2 = {}; pick(CPM, ("ng_local", "ng_senior"), dict(json=json, os=os, PHONES_JSON=PJ2, **{"__builtins__": __builtins__}) if False else g2, "cloudphoned.py")
g2.update(json=json, PHONES_JSON=PJ2)
ck("danh sách máy đọc lỗi → 'chưa đủ căn cứ' (không coi là không có máy)", g2["ng_local"]() is None and g2["ng_senior"](None, W["rows"]) is None
   and g2["ng_senior"]({A_OLD[3]}, W["rows"]) is True and g2["ng_senior"]({"cp_khac"}, W["rows"]) is False and g2["ng_senior"]({"cp_khac"}, []) is None)
ck("heartbeat: đỗ thì không ghi dòng máy chủ · máy thật gửi metrics.clash", "def heartbeat():\n    if node_guard(): return" in CPD
   and 'if _ng["clash"]: metrics["clash"] = dict(_ng["clash"])' in CPD)
ck("vòng chính + vòng huỷ đơn treo / máy thật / chuyển máy: máy đỗ không làm gì (vẫn tự cập nhật)",
   CPD.count('if _ng["park"]: time.sleep(30); continue') == 3 and 'if _ng["park"]:                             # 30/11e' in CPD
   and 'if WIN and FOLLOW_ON and n % 100 == 17: bg_job("follow", _bg_follow)' in CPD)
ck("cloudphoned: bản 30/11e · đọc cloudphone.conf có dấu BOM", 'CPD_VER = "10/12z"' in CPD and "cloudphoned bản 10/12z chạy" in CPD
   and 'open(CONF, encoding="utf-8-sig", errors="replace")' in CPD and 'open(CONF, encoding="utf-8-sig", errors="replace")' in CPA)

print("3. sua-tat-ca · bước 0: tìm đúng tên máy chủ theo máy khách đang nằm ở đây → sửa cloudphone.conf")
os.environ["CB_HOME"] = home = tempfile.mkdtemp(prefix="sua3011e-")
spec = importlib.util.spec_from_file_location("sua_e", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(sua)
NOW = 1_800_000_000.0
iso = lambda t: _tm.strftime("%Y-%m-%dT%H:%M:%S", _tm.gmtime(t)) + ".123456+00:00"
ck("nf_ts: giờ của web → giây (có / không phần lẻ, đuôi Z)", abs(sua.nf_ts(iso(NOW)) - NOW) < 1 and abs(sua.nf_ts("2027-01-15T08:00:00Z") - 1800000000) < 1 and sua.nf_ts("sai") is None,
   (sua.nf_ts(iso(NOW)), sua.nf_ts("2027-01-15T08:00:00Z")))
DOM_A, DOM_B = "https://a.example.net", "https://b.example.net"
local_b = {n: 16576 + 32 * i for i, n in enumerate(B_OWN)}; local_b.update({n: 16384 + 32 * i for i, n in enumerate(B_NEW)})
lrows = [{"container": n, "node": "winB", "status": "active", "port": local_b[n], "stream_url": DOM_B.replace("https", "wss") + "/?udid=x"} for n in B_OWN] \
      + [{"container": n, "node": "winA", "status": "active", "port": local_b[n], "stream_url": DOM_A.replace("https", "wss") + "/?action=proxy-adb&udid=127.0.0.1%3A" + str(local_b[n])} for n in B_NEW]
lrows[-1]["port"] = 5571                                         # máy bị cả 2 máy chủ tạo: web đang ghi cổng của bản nằm ở máy A → không ghi lại
old = [{"container": n} for n in A_OLD]
nodes = [{"id": "winA", "updated_at": iso(NOW - 5), "host": "MAY-A", "stream": {"api": DOM_A}},
         {"id": "winB", "updated_at": iso(NOW - 15 * 3600), "host": "MAY-B", "stream": {"api": DOM_B, "ws": "wss://s.b.example.net/"}}]
p = sua.nf_plan("winA", "may-b", local_b, lrows, old, nodes, NOW, DOM_A)
ck("máy B mang nhầm tên winA: 5 máy ở đây thuộc winB, dòng winB do chính máy này báo lần cuối, đã im 15 giờ → SỬA thành winB",
   p["act"] == "fix" and p["to"] == "winB" and p["set"].get("NODE_ID") == "winB" and p["set"].get("PRIMARY") == "0", p)
ck("  … trả lại tên miền riêng của máy này (theo dòng máy chủ winB trên web) + đường dự phòng nếu đang thiếu", p["set"].get("PUBLIC_BASE") == DOM_B and p["set"].get("STREAM_WS?") == "wss://s.b.example.net/", p["set"])
ck("  … ghi lại máy chủ cho 2 máy tạo ở đây dưới tên nhầm (đúng cổng) — máy web ghi cổng khác thì không đụng", p["move"] == sorted(B_NEW[:2]), p["move"])
ck("  … lý do nói rõ, có tên máy kia", "KHÔNG nằm trên máy này" in p["why"] and "winB" in p["why"] and p["other"] == "MAY-A", p["why"])
local_a = {n: 5555 + 2 * i for i, n in enumerate(A_OLD)}
ck("máy A (giữ máy khách cũ của winA) → không sửa gì", sua.nf_plan("winA", "MAY-A", local_a, [], old, nodes, NOW)["act"] == "ok")
n2 = [dict(nodes[0], host="MAY-B"), nodes[1]]
r = sua.nf_plan("winA", "MAY-A", local_a, [], old, n2, NOW)
ck("  … thấy máy khác cũng báo tên này → chỉ CẢNH BÁO (máy thật không tự đổi tên)", r["act"] == "warn" and "MAY-B" in r["why"] and not r["set"], r)
ck("tên chưa có máy đang thuê nào → không sửa", sua.nf_plan("winZ", "MAY-B", local_b, lrows, [], nodes, NOW)["act"] == "ok")
n3 = [nodes[0], dict(nodes[1], host="MAY-C")]
r = sua.nf_plan("winA", "MAY-B", local_b, lrows, old, n3, NOW)
ck("dòng winB trên web do MÁY KHÁC báo → không tự sửa (chỉ báo)", r["act"] == "warn" and r["to"] == "winB" and not r["set"], r)
n4 = [nodes[0], dict(nodes[1], updated_at=iso(NOW - 60))]
r = sua.nf_plan("winA", "MAY-B", local_b, lrows, old, n4, NOW)
ck("winB vẫn đang có máy báo cáo (< 5 phút) → không tự sửa (tránh thành 2 máy cùng tên winB)", r["act"] == "warn" and not r["set"], r)
r = sua.nf_plan("winA", "MAY-B", {n: 1 for n in B_NEW}, lrows[5:], old, nodes, NOW)
ck("không máy nào ở đây thuộc máy chủ khác → không đoán tên, báo sửa tay", r["act"] == "warn" and not r["to"], r)
tie = lrows[:2] + [dict(lrows[2], node="winC"), dict(lrows[3], node="winC")]
r = sua.nf_plan("winA", "MAY-B", local_b, tie, old, nodes, NOW)
ck("máy ở đây chia đều cho 2 tên khác → không đoán", r["act"] == "warn" and not r["set"], r)
dead = [dict(x, status="cancelled") for x in lrows[:5]] + lrows[5:]
ck("máy đã huỷ không tính là căn cứ", sua.nf_plan("winA", "MAY-B", local_b, dead, old, nodes, NOW)["act"] == "warn")
n5 = [nodes[0], dict(nodes[1], stream=None)]
r = sua.nf_plan("winA", "MAY-B", local_b, lrows, old, n5, NOW, DOM_A)
ck("dòng máy chủ không ghi tên miền → lấy theo địa chỉ của chính các máy khách thuộc winB", r["act"] == "fix" and r["set"].get("PUBLIC_BASE") == DOM_B, r["set"])
r = sua.nf_plan("winA", "MAY-B", local_b, lrows, old, nodes, NOW, DOM_B + "/")
ck("tên miền đang đúng → không ghi lại PUBLIC_BASE", r["act"] == "fix" and "PUBLIC_BASE" not in r["set"], r["set"])

CONF = os.path.join(home, "cloudphone.conf")
RAW = ("﻿NODE_ID=winB\r\nSUPABASE_URL=https://web.example\r\nSUPABASE_SERVICE_KEY=khoa-bi-mat\r\n# ghi chú giữ nguyên\r\nPUBLIC_BASE=" + DOM_A +
       "\r\nSTREAM_PORT=8189\r\nNODE_ID=winA\r\nRELAY_WSS=wss://r.example.net/n82/\r\n").encode("utf-8")
open(CONF, "wb").write(RAW)
bak = sua.conf_write({"NODE_ID": "winB", "PRIMARY": "0", "PUBLIC_BASE": DOM_B, "STREAM_WS?": "wss://s.b.example.net/", "STREAM_PORT?": "9999"}, CONF)
out = open(CONF, "rb").read()
txt = out.decode("utf-8")
ck("conf_write: bỏ dấu BOM, 2 dòng NODE_ID còn 1, giữ CRLF + ghi chú + khoá + dòng khác", not out.startswith(b"\xef\xbb\xbf") and txt.count("NODE_ID=") == 1
   and txt.startswith("NODE_ID=winB\r\n") and "# ghi chú giữ nguyên\r\n" in txt and "SUPABASE_SERVICE_KEY=khoa-bi-mat\r\n" in txt and "RELAY_WSS=wss://r.example.net/n82/\r\n" in txt, txt)
ck("  … PUBLIC_BASE đổi tại chỗ · PRIMARY / STREAM_WS thêm cuối · khoá '?' đang có thì giữ nguyên", f"PUBLIC_BASE={DOM_B}\r\n" in txt and DOM_A not in txt
   and txt.endswith("PRIMARY=0\r\nSTREAM_WS=wss://s.b.example.net/\r\n") and "STREAM_PORT=8189\r\n" in txt and "9999" not in txt, txt)
ck("  … bản cũ giữ nguyên từng byte cạnh file (cloudphone.conf.truoc-doiten-…)", os.path.basename(bak).startswith("cloudphone.conf.truoc-doiten-") and open(bak, "rb").read() == RAW)
ck("  … mọi chương trình đọc ra cùng 1 tên", sua.conf().get("NODE_ID") == "winB")

# chạy cả bước với web giả
open(CONF, "wb").write(RAW.replace(b"\xef\xbb\xbfNODE_ID=winB\r\n", b""))             # máy B: chỉ còn NODE_ID=winA (bảng điền nhầm)
os.makedirs(os.path.join(home, "redroid"), exist_ok=True); os.makedirs(os.path.join(home, "logs"), exist_ok=True)
json.dump({"phones": [{"name": n, "port": pt} for n, pt in local_b.items()] + [{"name": "tpl_a12", "port": 16900}]}, open(os.path.join(home, "redroid", "phones.json"), "w"))
json.dump({"park": True, "node": "winA", "t": 1}, open(os.path.join(home, "logs", "node-park.json"), "w"))
CALLS = []


def fake_req(c, method, q, body=None, prefer=None):
    CALLS.append((method, q, body))
    if method == "PATCH": return 204, None, NOW
    if q.startswith("cloud_phones?node=eq.winA"): return 200, old, NOW
    if q.startswith("cloud_phones?select=container,node,status,port,stream_url&container=in.("):
        want = urllib.parse.unquote(q.split("in.(", 1)[1].rstrip(")")).split(",")
        return 200, [x for x in lrows if x["container"] in want], NOW
    if q.startswith("cloud_nodes?"): return 200, nodes, NOW
    return 200, [], NOW


sua.sb_req = fake_req; os.environ["COMPUTERNAME"] = "MAY-B"
buf = io.StringIO(); sua.ONLY_CHECK = True
with contextlib.redirect_stdout(buf): r = sua.node_fix(sua.conf())
ck("--chi-kiem: chỉ báo sẽ sửa gì, không ghi file, không ghi web", r is False and sua.conf().get("NODE_ID") == "winA" and not [c for c in CALLS if c[0] == "PATCH"]
   and "sẽ sửa cloudphone.conf" in buf.getvalue() and "winB" in sua.NF["line"], buf.getvalue())
CALLS.clear(); buf = io.StringIO(); sua.ONLY_CHECK = False; sua.NF.update(line="", fixed=False)
with contextlib.redirect_stdout(buf): r = sua.node_fix(sua.conf())
o = buf.getvalue(); c2 = sua.conf()
ck("chạy thật: sửa cloudphone.conf về winB + PRIMARY=0 + tên miền riêng → trả True (lệnh sẽ bật lại cả 3 dịch vụ)",
   r is True and c2.get("NODE_ID") == "winB" and c2.get("PRIMARY") == "0" and c2.get("PUBLIC_BASE") == DOM_B and c2.get("SUPABASE_SERVICE_KEY") == "khoa-bi-mat"
   and c2.get("RELAY_WSS") == "wss://r.example.net/n82/", (r, {k: v for k, v in c2.items() if "KEY" not in k}, o))
pt = [c for c in CALLS if c[0] == "PATCH"]
ck("  … 2 máy tạo ở đây dưới tên nhầm được ghi lại: node=winB + địa chỉ đổi sang tên miền của máy này (chỉ đúng dòng node=winA của máy đó)",
   len(pt) == 2 and all(c[2]["node"] == "winB" and c[2]["stream_url"].startswith(DOM_B.replace("https", "wss") + "/?action=proxy-adb") and "&node=eq.winA" in c[1]
                        and "container=eq." in c[1] for c in pt) and {urllib.parse.unquote(c[1].split("container=eq.", 1)[1].split("&", 1)[0]) for c in pt} == set(B_NEW[:2]), pt)
ck("  … nhật ký KHÔNG in khoá / tên miền; xoá dấu đỗ; dòng tóm tắt", "khoa-bi-mat" not in o and "example.net" not in o and not os.path.isfile(os.path.join(home, "logs", "node-park.json"))
   and sua.NF["fixed"] is True and sua.NF["line"].startswith("✓ ĐÃ SỬA TÊN MÁY CHỦ: winA → winB"), o)
CALLS.clear(); buf = io.StringIO(); sua.NF.update(line="", fixed=False)
old_b = [{"container": n} for n in B_OWN]
sua.sb_req = lambda c, m, q, body=None, prefer=None: (CALLS.append((m, q)), (200, old_b, NOW) if q.startswith("cloud_phones?node=eq.winB") else (200, [dict(nodes[1], updated_at=iso(NOW))], NOW))[1]
with contextlib.redirect_stdout(buf): r = sua.node_fix(sua.conf())
ck("chạy lại sau khi sửa: tên đúng → không đổi gì, không ghi web", r is False and "✓ winB" in buf.getvalue() and not [c for c in CALLS if c[0] == "PATCH"] and not sua.NF["line"], buf.getvalue())
sua.sb_req = lambda *a, **k: (0, None, None)
with contextlib.redirect_stdout(io.StringIO()): r = sua.node_fix(sua.conf())
ck("không hỏi được web → bỏ qua bước, không đụng gì", r is False and sua.conf().get("NODE_ID") == "winB")
ck("main(): bước tên máy chủ chạy sau khi tải file, TRƯỚC khi bật lại dịch vụ; sửa xong thì bật lại cả cloudphoned / bluestream / cpapi + đọc lại cấu hình",
   re.search(r"changed, p = update_files\(\)\n(?:[^\n]*\n){2}\s+probs \+= p\n\s+try:[^\n]*\n\s+if node_fix\(c\):\n\s+c = conf\(\); node = [^\n]+\n\s+changed = list\(changed\) \+ \[x for x in \(\"cloudphoned\", \"bluestream\", \"cpapi\"\)", SUA)
   and SUA.index("if node_fix(c):") < SUA.index("p = restart_services(changed,"))

print("4. dấu bản khớp · bảng CloudBlue · thẻ máy chủ trên web")
src = {gp: rd(*gp.split("/")) for gp, _l, _m, _s in sua.FILES}
miss = [(gp, mark) for gp, local, mark, svc in sua.FILES if mark not in src.get(gp, "")]
ck("sua-tat-ca 30/11e: MỌI dấu bản trong FILES đều có trong file trên GitHub (không còn dấu cũ làm lượt cập nhật báo 'GitHub chưa có bản mới')", sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and not miss, miss)
ck("  … đủ file: cloudphoned 30/11e · bluestream 30/11e · vnrelay 30/11a · pcrelay · panel 30/11e · phonectl 28/11h · cpapi 30/11e",
   all(x in [(gp, mark) for gp, local, mark, svc in sua.FILES] for x in [
       ("cloudphoned.py", "cloudphoned bản 10/12z"), ("windows/bluestream.py", 'BS_SUB = "06/12g"'),
       ("windows/vnrelay.py", 'VNRELAY_VER = "06/12e"'), ("windows/pcrelay.py", 'PCRELAY_VER = "03/12n"'),
       ("windows/panel.py", 'PANEL_SUB = "30/11e"'), ("windows/phonectl.py", 'PCTL_SUB = "10/12j"'), ("cpapi.py", "cpapi bản 10/12j"),
       ("windows/vpsrelay.py", 'VPSRELAY_VER = "03/12l"'), ("windows/maythat.py", 'MAYTHAT_VER = "03/12l"')]), sua.FILES)
ck("  … dòng khởi động chờ sau khi bật lại có thật trong từng dịch vụ", sua.MARK_RUN["cloudphoned"] in CPD and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and sua.MARK_RUN["cpapi"] + " chạy ở" in CPA and 'CPAPI_VER = "10/12j"' in CPA)
ck("  … còn nguyên phần 30/11a / 30/11b (VPS trung chuyển, trần RAM theo RAM thật)", "def relay_step(c):" in SUA and sua.NEW_WITH.get("vnrelay.py") == "cloudphoned.py"
   and "TotalPhysicalMemory / 1GB" in SUA)
ck("bảng CloudBlue: KHÔNG còn tự điền NODE_ID=win1 / tên miền máy chủ 1 khi thiếu dòng — hỏi tên, không nhận tên đang có máy khác dùng",
   '("NODE_ID", "win1")' not in PAN and '("PUBLIC_BASE", "https://phone.cloudblue.vn")' not in PAN and "def ask_identity(self):" in PAN and "node_taken(n)" in PAN
   and 'PANEL_SUB = "30/11e"' in PAN and PAN.count('encoding="utf-8-sig", errors="replace"') >= 2)
ck("cpapi: phone_of / port_owners / cài APK hàng loạt đều qua local_row (máy phải nằm ở đây)", CPA.count("local_row(") >= 5 and "if not local_row(p):" in CPA
   and "on_node(r) and local_row(r) and str(r.get(\"port\")) == str(int(port))" in CPA and 'if r.get("port") and on_node(r) and local_row(r)]' in CPA)
ck("web admin: thẻ máy chủ có dòng 🪪 TRÙNG TÊN MÁY CHỦ (theo metrics.clash hoặc tên máy Windows của cùng 1 dòng đổi qua lại)",
   "function nodeClash(n, m, off)" in WEB and "${nodeClash(n, m, off)}${nodePauseRow(n)}" in WEB and "🪪 TRÙNG TÊN MÁY CHỦ" in WEB)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
