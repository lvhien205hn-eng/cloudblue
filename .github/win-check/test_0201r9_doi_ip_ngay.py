# -*- coding: utf-8 -*-
"""02/01r9 · #185 — Kiểm thử đồng bộ ghim/bản (cbproxy · cbvpn · cbvpnctl · sua-tat-ca · sua-may-that) và gỡ Doze khi đang xem máy thật (real_daemon).
Chạy ngoại tuyến (Windows & Linux, không cần mạng, không cần máy thật):
    python -X utf8 .github/win-check/test_0201r9_doi_ip_ngay.py
"""
import hashlib
import importlib.util
import os
import re
import shutil
import sys
import tempfile
import textwrap

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _d in (os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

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


def rd_text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def file_hash(relpath, algo):
    p = os.path.join(ROOT, relpath)
    if not os.path.isfile(p):
        return "MISSING"
    h = hashlib.new(algo)
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def cb_gen_of(relpath):
    with open(os.path.join(ROOT, relpath), "rb") as f:
        m = re.search(rb"cb-gen:\s*(\d{8,12})", f.read())
    return int(m.group(1)) if m else 0


def build_loop_runner(daemon_src):
    start_marker = "_viewed = _real_viewed(sr)"
    end_marker = "# #245: tối đa 1 lần / 6 giờ"
    i0 = daemon_src.index(start_marker)
    i1 = daemon_src.index(end_marker, i0)
    # Lấy trọn từ đầu dòng chứa start_marker tới ngay trước đầu dòng chứa end_marker
    line_start = daemon_src.rfind("\n", 0, i0) + 1
    line_end = daemon_src.rfind("\n", 0, i1) + 1
    snippet = textwrap.dedent(daemon_src[line_start:line_end])
    wrapped = "def _run_once():\n    for _ in (0,):\n" + textwrap.indent(snippet, "        ") + "\n"
    code = compile(wrapped, "real_daemon_undoze_loop", "exec")

    def run_once(ns):
        exec(code, ns)
        ns["_run_once"]()

    return run_once


def main():
    home = tempfile.mkdtemp(prefix="cb_0201r9_test_")
    try:
        os.environ["HOME"] = home
        os.environ["USERPROFILE"] = home
        os.environ["CB_HOME"] = home
        os.makedirs(os.path.join(home, "redroid"), exist_ok=True)
        os.makedirs(os.path.join(home, "logs"), exist_ok=True)
        with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write(
                "SUPABASE_URL=http://127.0.0.1:9\n"
                "SUPABASE_SERVICE_KEY=k\n"
                "PUBLIC_BASE=https://phone.test\n"
                "NODE_ID=win-r9\n"
            )

        pc = load_mod("phonectl_0201r9", "windows/phonectl.py")
        rt = load_mod("realtools_0201r9", "windows/realtools.py")
        vctl = load_mod("cbvpnctl_0201r9", "windows/cbvpnctl.py")
        pcvpn = load_mod("pcvpn_0201r9", "winpc/agent/pcvpn.py")
        sua_cp = load_mod("sua_tat_ca_0201r9", "windows/sua-tat-ca.py")
        sua_mt = load_mod("sua_may_that_0201r9", "realphone/sua-may-that.py")
        dm = load_mod("real_daemon_0201r9", "realphone/real_daemon.py")

        # ------------------------------------------------------------------
        # A. Ghim (md5, sha256, CBPX_VER, VPN_VER)
        # ------------------------------------------------------------------
        print("== A) Ghim hàm băm và phiên bản nhị phân ==", flush=True)

        md5_x86 = file_hash("windows/cbproxy-x86_64", "md5")
        ck(
            "A1. md5 thật windows/cbproxy-x86_64 khớp ghim ở phonectl.py và realtools.py",
            md5_x86 == pc.CBPX_FILE[1] == rt.CBPX_FILE_X86_64[1],
            (md5_x86, pc.CBPX_FILE, rt.CBPX_FILE_X86_64),
        )

        md5_arm = file_hash("windows/cbproxy-arm64", "md5")
        ck(
            "A2. md5 thật windows/cbproxy-arm64 khớp ghim ở phonectl.py và realtools.py",
            md5_arm == pc.CBPX_FILE_ARM64[1] == rt.CBPX_FILE_ARM64[1],
            (md5_arm, pc.CBPX_FILE_ARM64, rt.CBPX_FILE_ARM64),
        )

        m_px = re.search(r'\bVER\s*=\s*"([^"]+)"', rd_text("cbproxy", "main.go"))
        px_go_ver = m_px.group(1) if m_px else ""
        ck(
            "A3. CBPX_VER ở phonectl.py và realtools.py đều bằng hằng VER trong cbproxy/main.go",
            bool(px_go_ver) and pc.CBPX_VER == rt.CBPX_VER == px_go_ver,
            (pc.CBPX_VER, rt.CBPX_VER, px_go_ver),
        )

        sha_vpn = file_hash("windows/cbvpn.exe", "sha256")
        ck(
            "A4. sha256 thật windows/cbvpn.exe khớp ghim ở cbvpnctl.py và pcvpn.py",
            sha_vpn == vctl.CBVPN_FILE[1] == pcvpn.FILES.get("cbvpn.exe"),
            (sha_vpn, vctl.CBVPN_FILE, pcvpn.FILES.get("cbvpn.exe")),
        )

        sha_vpn2012 = file_hash("windows/cbvpn-2012.exe", "sha256")
        ck(
            "A5. sha256 thật windows/cbvpn-2012.exe khớp ghim ở pcvpn.py",
            sha_vpn2012 == pcvpn.FILES.get("cbvpn-2012.exe"),
            (sha_vpn2012, pcvpn.FILES.get("cbvpn-2012.exe")),
        )

        m_vpn = re.search(r'\bconst\s+VER\s*=\s*"([^"]+)"', rd_text("cbvpn", "main.go"))
        vpn_go_ver = m_vpn.group(1) if m_vpn else ""
        ck(
            "A6. VPN_VER ở cbvpnctl.py và pcvpn.py đều bằng const VER trong cbvpn/main.go",
            bool(vpn_go_ver) and vctl.VPN_VER == pcvpn.VPN_VER == vpn_go_ver,
            (vctl.VPN_VER, pcvpn.VPN_VER, vpn_go_ver),
        )

        # ------------------------------------------------------------------
        # B. Bản (VER, FILES cbvpnctl.py, cb-gen)
        # ------------------------------------------------------------------
        print("== B) Đồng bộ bản phát hành và số đời cb-gen ==", flush=True)

        ck(
            "B1. sua-tat-ca.py và sua-may-that.py cùng VER",
            bool(sua_cp.VER) and sua_cp.VER == sua_mt.VER,
            (sua_cp.VER, sua_mt.VER),
        )

        want_mark = f'VPN_CTL = "{vctl.VPN_CTL}"'
        cp_vctl = [row for row in sua_cp.FILES if len(row) >= 3 and row[1] == "cbvpnctl.py"]
        mt_vctl = [row for row in sua_mt.FILES if len(row) >= 3 and row[1] == "cbvpnctl.py"]
        ck(
            "B2. Dòng FILES của cbvpnctl.py ở cả sua-tat-ca.py và sua-may-that.py khớp VPN_CTL",
            bool(cp_vctl)
            and bool(mt_vctl)
            and want_mark in cp_vctl[0][2]
            and want_mark in mt_vctl[0][2],
            (want_mark, cp_vctl, mt_vctl),
        )

        gen_files = [
            "windows/phonectl.py",
            "windows/realtools.py",
            "windows/cbvpnctl.py",
            "windows/sua-tat-ca.py",
            "realphone/sua-may-that.py",
            "realphone/real_daemon.py",
        ]
        gens = {rel: cb_gen_of(rel) for rel in gen_files}
        ck(
            "B3. Số đời cb-gen của 6 tệp cốt lõi đều ≥ 2027010209",
            all(g >= 2027010209 for g in gens.values()),
            gens,
        )

        # ------------------------------------------------------------------
        # C. real_daemon._real_undoze(sr)
        # ------------------------------------------------------------------
        print("== C) real_daemon._real_undoze(sr) ==", flush=True)

        adb_calls = []
        orig_adb = dm.real_adb
        try:
            def fake_adb(sr, *args, timeout=20):
                adb_calls.append((sr, args, timeout))
                return (0, "", "")

            dm.real_adb = fake_adb
            sr_test = "SER_UNDOZE_01"
            ret = dm._real_undoze(sr_test)
        finally:
            dm.real_adb = orig_adb

        cmds = [" ".join(str(a) for a in args) for _, args, _ in adb_calls]
        joined = "\n".join(cmds)
        ck(
            "C1. _real_undoze gọi đúng serial, có cmd deviceidle unforce & dumpsys deviceidle disable, không có force-idle",
            ret is True
            and len(adb_calls) >= 1
            and all(c[0] == sr_test for c in adb_calls)
            and "cmd deviceidle unforce" in joined
            and "dumpsys deviceidle disable" in joined
            and "force-idle" not in joined,
            (ret, adb_calls),
        )

        # ------------------------------------------------------------------
        # D. Vòng chính trong real_daemon.py (tách đoạn mã thật)
        # ------------------------------------------------------------------
        print("== D) Vòng chính undoze / sleep trong real_daemon.py ==", flush=True)

        run_once = build_loop_runner(rd_text("realphone", "real_daemon.py"))

        def make_sim(sr="SER_LOOP_01", st="ready", dev=None, viewed=False, job_ok=True):
            state = {"viewed": viewed, "job_ok": job_ok, "jobs": []}
            rl = {"slept": set()}

            def fake_job(s, kind, fn):
                state["jobs"].append((s, kind))
                return bool(state["job_ok"])

            ns = {
                "sr": sr,
                "st": st,
                "d": dict(dev) if dev is not None else {},
                "_rl": rl,
                "_real_viewed": lambda s: bool(state["viewed"]),
                "_real_ext_busy": lambda s: "",
                "real_job": fake_job,
                "_real_sleep": lambda s: True,
                "_real_undoze": lambda s: True,
            }
            return state, ns

        # D1: máy trống + đang xem → đúng 1 việc "undoze" ở lượt đầu, lượt 2 không lặp lại, không có "sleep"
        s1, ns1 = make_sim(st="ready", dev={}, viewed=True, job_ok=True)
        run_once(ns1)
        jobs_t1 = list(s1["jobs"])
        run_once(ns1)
        jobs_t2 = list(s1["jobs"])
        ck(
            "D1. Máy trống + đang xem → đúng 1 việc undoze ở lượt đầu, lượt 2 không lặp, không có sleep",
            jobs_t1 == [("SER_LOOP_01", "undoze")]
            and jobs_t2 == [("SER_LOOP_01", "undoze")]
            and all(k != "sleep" for _, k in jobs_t2),
            (jobs_t1, jobs_t2),
        )

        # D2: máy đang thuê (d có phone_id) + đang xem → không có việc nào
        s2, ns2 = make_sim(st="rented", dev={"phone_id": "p-123"}, viewed=True, job_ok=True)
        run_once(ns2)
        ck(
            "D2. Máy đang thuê (d có phone_id) + đang xem → không chạy việc nào",
            s2["jobs"] == [],
            s2["jobs"],
        )

        # D3: máy trống, hết người xem → "sleep"; rồi có người xem lại → "undoze" lần nữa
        s3, ns3 = make_sim(st="ready", dev={}, viewed=True, job_ok=True)
        run_once(ns3)  # undoze lần 1
        s3["jobs"].clear()
        s3["viewed"] = False
        run_once(ns3)  # hết người xem → sleep
        jobs_after_unview = list(s3["jobs"])
        s3["jobs"].clear()
        s3["viewed"] = True
        run_once(ns3)  # có người xem lại → undoze lần nữa
        jobs_after_review = list(s3["jobs"])
        ck(
            "D3. Máy trống hết người xem → sleep; rồi có người xem lại → undoze lần nữa",
            jobs_after_unview == [("SER_LOOP_01", "sleep")]
            and jobs_after_review == [("SER_LOOP_01", "undoze")],
            (jobs_after_unview, jobs_after_review),
        )

        # D4: real_job trả False (máy đang bận) → lượt sau thử lại "undoze"
        s4, ns4 = make_sim(st="ready", dev={}, viewed=True, job_ok=False)
        run_once(ns4)  # bận → real_job trả False → không đánh dấu đã undoze
        s4["job_ok"] = True
        run_once(ns4)  # lượt sau thử lại undoze và thành công
        run_once(ns4)  # lượt 3 đã đánh dấu nên không lặp
        ck(
            "D4. real_job trả False (máy đang bận) → lượt sau thử lại undoze rồi mới dừng",
            s4["jobs"] == [("SER_LOOP_01", "undoze"), ("SER_LOOP_01", "undoze")],
            s4["jobs"],
        )

    finally:
        shutil.rmtree(home, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
