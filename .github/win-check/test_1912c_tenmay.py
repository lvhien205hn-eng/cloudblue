# 19/12r4 · #388: tên máy S9 không trùng · bảng máy chủ nói rõ máy chỉ cài / chưa lên web
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rd = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
bad = []
def ck(n, ok):
    print(("✓ " if ok else "✗ ") + n)
    if not ok: bad.append(n)
d, b = rd("realphone/real_daemon.py"), rd("windows/bang-may-that.pyw")
def fn(src, name, ns):
    i = src.index(f"def {name}("); j = re.search(r"\n(?=\S)", src[i:]).start() + i
    exec(src[i:j], ns); return ns[name]
n1, n2 = {"re": re}, {"re": re, "ST_VN": {"ready": "✅ Sẵn sàng"}}
srs = ["1cd10fd830017ece", "219cc0ef2a017ece", "1cfd38e901047ece"]
for nm, src, ns in (("cloudphoned", d, n1), ("bảng", b, n2)):
    f = fn(src, "real_short", ns)
    ck(f"{nm}: 3 bo S9 ra 3 tên khác nhau", len({f(x) for x in srs}) == 3)
    ck(f"{nm}: máy khác giữ 5 ký tự cuối như cũ", f("R58M24VYL5W") == "VYL5W" and f("855fd2c1edb640") == "db640" and f("") == "")
ck("tự thêm kho dùng tên mới", '" · " + real_short(sr)' in d and 'sr[-5:]' not in d.split("def real_auto_tick(")[1])
k, kh, bl = fn(b, "kho_text", n2), fn(b, "khe_text", n2), fn(b, "bench_list", n2)
on = {"state": "device", "via": "usb", "model": "SM_G965F"}
ck("máy đang cắm, bàn cài → nói rõ chỉ cài", "chưa lên web" in k({}, on, False) and "tự thêm" in k({}, on, True))
ck("đã trong kho → trạng thái kho", k({"status": "ready"}, on, False) == "✅ Sẵn sàng" and k({}, {}, False) == "—")
ck("khe chỉ đoán qua USB → không ghi số", kh({"slot": 1, "src": "ip"}, on) == "—" and kh({"slot": 3, "src": "usb", "slot_state": "ok"}, on) == "Box #3"
   and kh({"slot": 2, "src": "ip", "slot_state": "ok"}, {"via": "lan"}) == "Box #2")
devs = {srs[0]: on, srs[1]: dict(on, state="unauthorized"), srs[2]: on, "10.0.0.2:5555": on, "zz": dict(on, model="Pixel")}
ck("danh sách đưa lên web: chỉ máy nối tốt, chưa trong kho", bl(devs, [{"serial": srs[2]}]) == [(srs[0], "s9", "Galaxy S9 · 1cd10f")])
print("Tổng kết 19/12r4:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI"); sys.exit(1 if bad else 0)
