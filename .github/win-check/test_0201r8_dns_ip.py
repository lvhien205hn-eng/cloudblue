# -*- coding: utf-8 -*-
"""02/01r8 · #186 — Kiểm thử DNS đi qua IP mới (cbproxy 02.01a) cho máy ảo (phonectl) và máy thật (realtools · real_daemon · realphone).
Chạy ngoại tuyến (Windows & Linux, không cần mạng): python -X utf8 .github/win-check/test_0201r8_dns_ip.py"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(ROOT, "windows") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "windows"))

OK = [0, 0]
BAD = []


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        BAD.append(name)
        print("  ✗", name, "→", str(extra)[:500], flush=True)


def load_mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    home = tempfile.mkdtemp(prefix="cb_dns186_test_")
    try:
        os.environ["HOME"] = home
        os.environ["USERPROFILE"] = home
        os.environ["CB_HOME"] = home
        os.makedirs(os.path.join(home, "redroid"), exist_ok=True)
        os.makedirs(os.path.join(home, "logs"), exist_ok=True)
        with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=k\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-dns\n")

        # ------------------------------------------------------------------
        # 1. windows/phonectl.py: _px_apply (dns), _px_state (dns, dns_ban), _proxy_keep
        # ------------------------------------------------------------------
        print("== 1) windows/phonectl.py ==", flush=True)
        pc = load_mod("phonectl_dns186", "windows/phonectl.py")
        pc.HOME = home
        pj = os.path.join(home, "redroid", "phones.json")
        pc.STATE = pj

        vpn_px = {"kind": "socks5", "host": "10.0.2.2", "port": 12099, "user": "cp_vpn", "pass": "pw1", "vpn": True}
        cust_px = {"kind": "socks5", "host": "198.51.100.10", "port": 1080, "user": "u1", "pass": "p1"}

        captured = []
        pc._px_local = lambda: __file__

        def fake_px_root(p, sc, files=(), timeout=120):
            for src, nm in files:
                if nm == "conf.json":
                    captured.append(json.load(open(src, encoding="utf-8")))
            return '{"ok":true,"state":{"mode":"proxy","ip":"203.0.113.10","ms":50}}\nPX_END\n'

        pc._px_root = fake_px_root
        ok_v, _, _ = pc._px_apply({"name": "cp_vpn", "port": 16384, "proxy": dict(vpn_px)}, quiet=True)
        ck("phonectl _px_apply máy VPN → conf['dns'] is True", ok_v and captured and captured[-1].get("dns") is True, captured[-1:])

        ok_c, _, _ = pc._px_apply({"name": "cp_cust", "port": 16416, "proxy": dict(cust_px)}, quiet=True)
        ck("phonectl _px_apply máy proxy riêng → conf không có khoá dns", ok_c and "dns" not in captured[-1], captured[-1:])

        # _px_state trả thêm dns và dns_ban
        pc.ashell = lambda name, cmd, port=None, timeout=20: types.SimpleNamespace(
            stdout='{"mode":"proxy","beat":1000,"ver":"02.01b","dns":true,"dns_ban":3}\nNOW=1005\n'
        )
        st_pc = pc._px_state({"name": "cp_vpn", "port": 16384})
        ck("phonectl _px_state trả thêm dns và dns_ban",
           isinstance(st_pc, dict) and st_pc.get("dns") is True and st_pc.get("dns_ban") == 3, st_pc)

        # _proxy_keep: VPN + bản cũ sống -> áp lại đúng 1 lần; proxy riêng + bản cũ sống -> không đụng; VPN + đúng bản -> không đụng
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({
                "phones": [
                    {"name": "cp_vpn", "port": 16384, "vpn": {"cc": "JP", "mk": "pw1"}, "proxy": dict(vpn_px)},
                    {"name": "cp_cust", "port": 16416, "proxy": dict(cust_px)},
                ]
            }, f)

        keep_applies = []
        pc._vpn_ensure_server = lambda p: None
        pc._px_apply = lambda p, quiet=False: (keep_applies.append(p["name"]), (True, "ok", {}))[1]

        state_map = {
            "cp_vpn": {"alive": True, "ver": "27.11a", "mode": "proxy"},
            "cp_cust": {"alive": True, "ver": "27.11a", "mode": "proxy"},
        }
        pc._px_state = lambda p: state_map.get(p["name"])

        pc._proxy_keep({"name": "cp_vpn", "port": 16384})
        ck("phonectl _proxy_keep: VPN + bản cũ đang sống → áp dụng lại đúng 1 lần",
           keep_applies == ["cp_vpn"], keep_applies)

        keep_applies.clear()
        pc._proxy_keep({"name": "cp_cust", "port": 16416})
        ck("phonectl _proxy_keep: proxy riêng + bản cũ đang sống → không đụng",
           keep_applies == [], keep_applies)

        state_map["cp_vpn"] = {"alive": True, "ver": pc.CBPX_VER, "mode": "proxy"}
        keep_applies.clear()
        pc._proxy_keep({"name": "cp_vpn", "port": 16384})
        ck("phonectl _proxy_keep: VPN + đúng bản → không đụng",
           keep_applies == [], keep_applies)

        # ------------------------------------------------------------------
        # 2. windows/realtools.py: real_px_apply, real_px_state, build_px_down_cmd
        # ------------------------------------------------------------------
        print("== 2) windows/realtools.py ==", flush=True)
        rt = load_mod("realtools_dns186", "windows/realtools.py")
        fake_bin = os.path.join(home, "cbproxy-arm64")
        with open(fake_bin, "wb") as f:
            f.write(b"fakebin")

        rt_confs = []

        def fake_push(src, dst, t=120):
            if dst.endswith("/conf.json"):
                rt_confs.append(json.load(open(src, encoding="utf-8")))

        def fake_sh_apply(cmd, t=20):
            if "su -c id" in cmd:
                return "uid=0(root)"
            if "cbproxy up" in cmd:
                return '{"ok":true,"state":{"mode":"proxy","ip":"198.51.100.20","ms":45}}\nPX_END'
            return "OK"

        ok_rv, _, _ = rt.real_px_apply(
            fake_sh_apply, fake_push,
            {"kind": "socks5", "host": "192.0.2.5", "port": 12099, "user": "SER1", "pass": "pw", "vpn": True},
            home, bin_path=fake_bin, bin_md5="0" * 32,
        )
        ck("realtools real_px_apply máy VPN → conf['dns'] is True",
           ok_rv and rt_confs and rt_confs[-1].get("dns") is True, rt_confs[-1:])

        ok_rc, _, _ = rt.real_px_apply(
            fake_sh_apply, fake_push,
            {"kind": "socks5", "host": "198.51.100.99", "port": 1080, "user": "u", "pass": "p"},
            home, bin_path=fake_bin, bin_md5="0" * 32,
        )
        ck("realtools real_px_apply máy proxy riêng → conf không có khoá dns",
           ok_rc and "dns" not in rt_confs[-1], rt_confs[-1:])

        st_rt = rt.real_px_state(lambda cmd, t=20: '{"mode":"proxy","beat":2000,"ver":"02.01b","dns":true,"dns_ban":7}\nNOW=2005\n')
        ck("realtools real_px_state trả thêm dns và dns_ban",
           isinstance(st_rt, dict) and st_rt.get("dns") is True and st_rt.get("dns_ban") == 7, st_rt)

        down_cmd = rt.build_px_down_cmd()
        ck("realtools build_px_down_cmd dọn CBPXD (nat) và CBPX6D (ip6tables)",
           "iptables -t nat -F CBPXD" in down_cmd
           and "iptables -t nat -X CBPXD" in down_cmd
           and "ip6tables -F CBPX6D" in down_cmd
           and "ip6tables -X CBPX6D" in down_cmd
           and down_cmd.index("CBPX ") < down_cmd.index("CBPXD")
           and down_cmd.index("CBPX6 ") < down_cmd.index("CBPX6D"),
           down_cmd)

        rp_src = open(os.path.join(ROOT, "windows", "realphone.py"), encoding="utf-8").read()
        ck("windows/realphone.py chỗ dọn máy có dọn CBPXD và CBPX6D",
           "iptables -t nat -F CBPXD" in rp_src
           and "iptables -t nat -X CBPXD" in rp_src
           and "ip6tables -F CBPX6D" in rp_src
           and "ip6tables -X CBPX6D" in rp_src)

        # ------------------------------------------------------------------
        # 3. realphone/real_daemon.py: real_vpn_watch_tick
        # ------------------------------------------------------------------
        print("== 3) realphone/real_daemon.py ==", flush=True)
        dm = load_mod("real_daemon_dns186", "realphone/real_daemon.py")
        dm.HOME = home
        dm.REAL_PROXY_F = os.path.join(home, "logs", "real-proxy.json")
        dm.REAL_VPN_F = os.path.join(home, "logs", "real-vpn.json")

        fake_vpn = types.SimpleNamespace(
            CBVPN_FILE=("cbvpn.exe", "1" * 64),
            CBTOR_FILE=("cbtor.zip", "2" * 64),
            da_phat_hanh=lambda: True,
            canh=lambda h, can, lan_ip=None: None,
            goi=lambda h, m, p, b=None, timeout=50: {"ok": True, "may": {"on": True}},
            px_cho=lambda ten, mk, host: {"kind": "socks5", "host": host, "port": 12099, "user": ten, "pass": mk, "vpn": True},
        )
        dm.cbvpnctl = fake_vpn

        SER_VPN = "SER_VPN_DNS"
        SER_PX = "SER_PX_DNS"
        import realtools as _real_rt
        _real_rt.real_vpn_set(dm.REAL_VPN_F, SER_VPN, {"cc": "JP", "xoay": "giu", "phut": 30, "ngat": False, "mk": "pw1", "proxy_khach": None})
        _real_rt.real_px_store_set(dm.REAL_PROXY_F, SER_VPN, {"kind": "socks5", "host": "192.0.2.5", "port": 12099, "user": SER_VPN, "pass": "pw1", "vpn": True})
        _real_rt.real_px_store_set(dm.REAL_PROXY_F, SER_PX, {"kind": "socks5", "host": "198.51.100.99", "port": 1080, "user": "cu", "pass": "cp"})

        dm_applied = []
        dm_stt = {
            SER_VPN: {"alive": True, "ver": "27.11a", "mode": "proxy"},
            SER_PX: {"alive": True, "ver": "27.11a", "mode": "proxy"},
        }
        orig_lan, orig_stt, orig_app = _real_rt.lan_ip_cho, _real_rt.real_px_state, _real_rt.real_px_apply
        try:
            _real_rt.lan_ip_cho = lambda sh: "192.0.2.5"
            _real_rt.real_px_state = lambda sh: dm_stt.get(sh("__sr__"))
            _real_rt.real_px_apply = lambda sh, push, px, h, cfg=None: (dm_applied.append((sh("__sr__"), px)), (True, "ok", {}))[1]
            dm.real_adb = lambda sr, *args, timeout=20: (0, sr if args == ("shell", "__sr__") else "", "")
            dm._rl["vpn_re_t"] = {}
            dm._rl["busy"] = {}

            seen = {SER_VPN: {"state": "device"}, SER_PX: {"state": "device"}}
            dm.real_vpn_watch_tick(seen=seen, now=1000.0)
            ck("real_vpn_watch_tick: máy thật VPN bản cũ đang sống → áp dụng lại 1 lần; proxy riêng không đụng",
               [s for s, _ in dm_applied] == [SER_VPN], dm_applied)

            # Trong vòng 180 giây không áp dụng lần 2
            dm_applied.clear()
            dm.real_vpn_watch_tick(seen=seen, now=1100.0)
            ck("real_vpn_watch_tick: trong vòng 180 giây không áp dụng lần 2",
               dm_applied == [], dm_applied)

            # Sau > 180 giây nhưng đã đúng bản CBPX_VER → không áp dụng lại
            dm_stt[SER_VPN] = {"alive": True, "ver": _real_rt.CBPX_VER, "mode": "proxy"}
            dm_applied.clear()
            dm.real_vpn_watch_tick(seen=seen, now=1300.0)
            ck("real_vpn_watch_tick: máy thật VPN đã đúng bản CBPX_VER → không áp dụng lại",
               dm_applied == [], dm_applied)
        finally:
            _real_rt.lan_ip_cho = orig_lan
            _real_rt.real_px_state = orig_stt
            _real_rt.real_px_apply = orig_app

        # ------------------------------------------------------------------
        # 4. Đồng bộ CBPX_VER & md5 giữa phonectl, realtools, cbproxy/main.go, windows/cbproxy-*
        # ------------------------------------------------------------------
        print("== 4) Đồng bộ phiên bản & md5 ==", flush=True)
        go_src = open(os.path.join(ROOT, "cbproxy", "main.go"), encoding="utf-8").read()
        m_go = re.search(r'\bVER\s*=\s*"([^"]+)"', go_src)
        go_ver = m_go.group(1) if m_go else ""
        ck("CBPX_VER ở phonectl, realtools và VER trong cbproxy/main.go giống nhau",
           bool(go_ver) and pc.CBPX_VER == rt.CBPX_VER == go_ver,
           (pc.CBPX_VER, rt.CBPX_VER, go_ver))

        ck("md5 ở phonectl và realtools giống nhau (x86_64 và arm64)",
           pc.CBPX_FILE == rt.CBPX_FILE_X86_64 and pc.CBPX_FILE_ARM64 == rt.CBPX_FILE_ARM64,
           (pc.CBPX_FILE, rt.CBPX_FILE_X86_64, pc.CBPX_FILE_ARM64, rt.CBPX_FILE_ARM64))

        win_dir = os.path.join(ROOT, "windows")
        x86_path = os.path.join(win_dir, pc.CBPX_FILE[0])
        arm_path = os.path.join(win_dir, pc.CBPX_FILE_ARM64[0])
        x86_actual = file_md5(x86_path) if os.path.isfile(x86_path) else "MISSING"
        arm_actual = file_md5(arm_path) if os.path.isfile(arm_path) else "MISSING"
        ck("md5 ghim khớp 2 file windows/cbproxy-x86_64 và windows/cbproxy-arm64",
           x86_actual == pc.CBPX_FILE[1] and arm_actual == pc.CBPX_FILE_ARM64[1],
           f"x86_64: ghim={pc.CBPX_FILE[1]} file={x86_actual}; arm64: ghim={pc.CBPX_FILE_ARM64[1]} file={arm_actual}")

    finally:
        shutil.rmtree(home, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
