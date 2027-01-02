#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🛡 CloudBlue guard — chống tải nhầm BẢN CŨ của file máy chủ lên nhánh main.

30/11 và 02/12: file sửa trên bản cũ bị tải đè cả file lên GitHub → mất lớp chặn "khách vào nhầm máy của khách khác" (30/11e).
Mỗi lần main đổi, lệnh này kiểm từng file máy chủ:
  · còn đủ các LỚP BẢO VỆ PHẢI CÓ (MUST) không;
  · "số đời" (dòng  cb-gen: <số>) không được NHỎ HƠN bản trước đó;
  · không có file tải nhầm thư mục (STRAY).
Sai → (với --restore) lấy lại bản tốt gần nhất của ĐÚNG file đó trong lịch sử / xoá file nhầm thư mục, ghi lời giải thích vào /tmp/guard-msg.txt
để workflow commit.

Muốn sửa các file này: tải bản MỚI NHẤT từ GitHub về rồi sửa trên đó — giữ dòng cb-gen và các hàm trong MUST.
Bỏ hẳn 1 lớp bảo vệ (có chủ ý): sửa MUST ở đây trong CÙNG lần đẩy.

  python3 .github/guard/check.py            chỉ kiểm (lỗi → mã thoát 1)
  python3 .github/guard/check.py --restore  kiểm + tự lấy lại bản tốt (lấy lại được hết → mã thoát 0)
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN0 = 2026120301                                   # đời đầu tiên có số đời — mọi file dưới đây phải ≥
MUST = {
    # === CLOUD PHONE (tách biệt hoàn toàn khỏi Máy Thật — 15/12g · #192) ===
    "cpapi.py": ("def vpnds_get(", "def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(", "def vpn_feature_on("),
    "cloudphoned.py": ("def node_guard(", "def gen_of(", "def sua_gen_local(", "def _bg_home(", "def gpu_temp5(", "def crash_parse(", "def _q_mine(", "def _is_real_node_row(", "def _cf_loop(", "def _bg_quyen(", "def _idle_use(", "def _bg_wp_all("),
    "windows/bluestream.py": ("sess.last_rx = time.time()", "def rtc_ev(", "def rtc_mob(", "def rtc_capk(", "if time.time() - self.last_rx <= 15:", "def phones_local(", "def node_parked(", "def gfx_probe(", "def sec_plan(", "def sec_daemon_up(", "def decl_fps(", "class ScrcpyAudio", "def silence_plan(", "class RtcHub", "def ensure_cbrtc(", "def rtc_sdp_add_vps(", "def set_rate(", "def cmd_jar(", "def cmd_strike(", "def cbv_b_strike(", "def real_hz(", "def rtc_pd(", "def _rtc_fast(", "def ime_parse(", "def paste_how(", "def q_pick(", "def _pace_wait(", "def _sess_alive(", "def hr_us(", "class PtsMap", "class TsGrid", "def _rtc_fall_mem(", "DIMS_UP_LAG_S = ", "def cmd_jar_ok(", "def _ask_key(", "RTC_RS_CUT = ", "def over_next(", "self._over_tick(n, key, bool(fm))", "class NemuSource", "def nemu_lib(", "def nemu_acquire(", "def _rtc_step(", "def _seam_start("),
    "windows/panel.py": ("def ask_identity(", "def handoff_admin("),
    "windows/phonectl.py": ("def gfx_boot_fix(", "def keep_put(", "CB_TUNE_NEED", "def gfx_renderer(", "def _wp_by_app(", "def set_launcher(", "def share_lock(", "def cpufair_plan(", "def dup_due(", "def _ngu_off(", "def home_bg(", "def wp_sync(", "def _deep_rm(", "def stale_due(", "def lite2_plan(", "KEEP_UP_SH = (", "crash_hold() {", "own_stop() {", "def cao_tick(", "CAO_SH = r", "def cmd_vpn("),
    "windows/pcrelay.py": ("self.adm_told", "def _recheck("),
    "windows/vnrelay.py": ('VNRELAY_VER = "', "def udp_port("),
    "windows/vpsrelay.py": ("def bootstrap(", "def chk_params(", "def clean("),
    "windows/maythat.py": ("def check_all(", "def plan_of(", "def list_devs("),
    "windows/cbvpnctl.py": ("CBVPN_FILE = (", "def san_sang(", "def _giai_nen_an_toan(", "def _tai_file(", "def kiem_vpnds(", "def chia_se_tu_dong("),
    "windows/sua-tat-ca.py": ("def node_fix(", "def relay_step(", "MUST = {", "def gen_of(", "cloudblue-sua-tat-ca", "def handoff_real_server(", "def cleanup_stray_real_files(", "def procs_unknown(", "def dedupe_cloudphoned("),
    # === CLOUD THẬT / MÁY THẬT (thư mục realphone/ + windows/real*.py — độc lập 100%) ===
    "realphone/real_api.py": ("def vpnds_get(", "def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(", "def _macro_wake_real(", "def _macro_input(", "def real_keep_apps_one(", "cloudblue-sua-may-that"),
    "realphone/real_block.py": ("def normalize_cfg(", "def check_package(", "def scan_and_remove(", "def keep_and_reenable_apps("),
    "realphone/real_daemon.py": ("def node_guard(", "def gen_of(", "def sua_gen_local(", "def real_do_pif(", "def real_files_apk(", "def _is_real_node_row(", "def real_keep_idle_ok(", "cloudblue-sua-may-that"),
    "realphone/real_stream.py": ("sess.last_rx = time.time()", "def rtc_ev(", "def rtc_mob(", "def rtc_capk(", "if time.time() - self.last_rx <= 15:", "def phones_local(", "def node_parked(", "REAL_RECENTS_HEAL_SH", "def recents(", "def real_touch_screen(", "def resolve_real_lan_target(", "def hr_us(", "class PtsMap", "class TsGrid", "def _rtc_fall_mem(", "DIMS_UP_LAG_S = ", "RTC_RS_CUT = "),
    "realphone/real_panel.py": ("def ask_identity(", "def handoff_admin(", "def real_integrity_az(", "def real_lan_az(", "--post-update"),
    "realphone/sua-may-that.py": ("def node_fix(", "def relay_step(", "MUST = {", "def gen_of(", "cloudblue-sua-may-that", "def procs_unknown(", "def dedupe_cloudphoned("),
    "windows/reallan.py": ("def list_unified(", "def scan_and_connect(", "def resolve_target(", "def enable_phone_lan_adb(", "def probe_phone_net(", "def ensure_phone_lan(", "def diagnose_box_p30(", "def disconnect_lan_targets("),
    "windows/realphone.py": ("def guard_script(", "def lock_home(", "def verify_report(", "keep_lan_adb", "RECENTS_HOMES", "def setup_integrity(", "def _remove_accounts_ui(", "def parse_account_auth_pkgs(", "def pif_prop_fetch(", "def hide_magisk_manager(", "def ensure_apk_installer(", "APK_INSTALLER_KEEP", "def root_supported_hw(", "def parse_cmdline_hw(", "def zygisk_assistant_fetch(", "def magisk_apk_fetch(", "def game_stability_cmds(", "def game_anticheat_hardening_cmds(", "def parse_deep_diag(", "def tricky_store_fetch(", "def valid_keybox_xml(", "def plan_disable(", "def install_keep(", "crash_hold() {", "own_stop() {"),
    "windows/realtools.py": ("def real_rootcfg_get(", "def real_px_apply(", "def real_busy_set(", "def real_req_take_all(", "def real_req_take_ex(", "def real_integrity_apply(", "def real_az_all(", "def real_root_force_now(", "def real_deep_diag(", "def real_probe_run("),
    "windows/remake.py": ("def is_real_phone_row(",),
    "windows/bang-may-that.pyw": ("def adb_devices(", "def _build_lan_tab(", "def act_update_software(", "def act_integrity_all(", "--post-update"),
    "windows/cai-may-that.pyw": ("def adb_devices(", "def _resolve_adb_serial(", "def probe_device("),
}
# File tải NHẦM THƯ MỤC (kéo cả thư mục giải nén vào GitHub, gõ sai tên thư mục…): nằm ở đây thì web / app / máy chủ KHÔNG dùng tới — người tải
# tưởng đã cập nhật mà không có gì đổi (02/12: trang quản trị "vẫn báo 1000 khách"). Guard xoá và ghi rõ thư mục đúng trong lời commit.
STRAY = ((r"^CloudBlue-[^/]*/", "thư mục giải nén — tải từng file vào đúng thư mục của nó"),
         (r"^blueroblox-sit(?!e/)[^/]*/", "sai tên thư mục — trang web nằm ở blueroblox-site/"),
         (r"^blueroblox-site/(blueroblox-site|CloudBlue-[^/]*)/", "lồng thư mục — file web nằm ngay trong blueroblox-site/"),
         (r"^blueroblox-site/android-app/", "app Android nằm ở android-app/ (gốc kho mã), không nằm trong trang web"),
         (r"^blueroblox-site/pc-client/", "app PC nằm ở pc-client/ (gốc kho mã), không nằm trong trang web"),
         (r"^blueroblox-site/(windows|winpc)/", "file máy chủ nằm ở windows/ hoặc winpc/ (gốc kho mã), không nằm trong trang web"),
         (r"^app/src/main/java/shop/blueroblox/", "app Android nằm ở android-app/app/src/…"),
         # 04/12: gói tải về có kèm công cụ chạy trên máy tính + giấy hướng dẫn của gói — để trong blueroblox-site/ là bị đăng công khai lên web
         (r"^(blueroblox-site/)?tool-quet-[^/]*/", "công cụ chạy trên máy tính Windows — giữ trên máy, không tải lên GitHub (thư mục web là công khai)"),
         (r"^blueroblox-site/README-TONG[^/]*\.txt$", "giấy hướng dẫn của gói tải về — chỉ đọc trên máy, không cần tải lên"))
GEN_RX = re.compile(rb"cb-gen:\s*(\d{8,12})")
HISTORY = 80                                        # tìm bản tốt trong chừng này lần đổi gần nhất của file


def gen_of(data):
    m = GEN_RX.search(data or b"")
    return int(m.group(1)) if m else 0


def lack_of(path, data):
    return [m for m in MUST[path] if m.encode("utf-8") not in (data or b"")]


def git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True)
    return r.stdout if r.returncode == 0 else None


def verdict(path, data, prev_gen):
    """→ '' (tốt) hoặc lý do (chuỗi)."""
    if data is None: return "file bị xoá"
    lack = lack_of(path, data)
    if lack: return "thiếu lớp bảo vệ: " + ", ".join(lack)
    g = gen_of(data)
    if g < max(prev_gen, GEN0): return f"số đời {g} nhỏ hơn bản trước ({max(prev_gen, GEN0)}) — bản cũ bị tải đè lên"
    return ""


def history(path):
    """Các bản trước của file (mới → cũ, bỏ bản đang đứng): [(mã commit, nội dung)]."""
    out = git("log", f"-n{HISTORY + 1}", "--format=%H", "--", path) or b""
    hs = out.decode().split()[1:]
    return [(h, d) for h, d in ((h, git("show", f"{h}:{path}")) for h in hs) if d is not None]


def strays():
    """→ [(đường dẫn, lời nhắc thư mục đúng)] các file đang nằm nhầm thư mục."""
    out = []
    for p in (git("ls-files", "-z") or b"").decode("utf-8", "replace").split("\0"):
        for rx, hint in STRAY:
            if p and re.search(rx, p): out.append((p, hint)); break
    return out


def main(argv):
    restore = "--restore" in argv
    bad, fixed, notes = [], [], []
    st = strays()
    if st:
        tops = {}
        for p, hint in st: tops.setdefault(re.search(next(rx for rx, h in STRAY if re.search(rx, p)), p).group(0), [hint, 0])[1] += 1
        for top, (hint, n) in sorted(tops.items()):
            print(f"  ✗ {top} ({n} file): tải nhầm thư mục — {hint}")
            if restore and git("rm", "-r", "-q", "--", top.rstrip("/")) is not None:
                fixed.append(top); notes.append(f"- {top} ({n} file): tải NHẦM THƯ MỤC nên không có tác dụng → đã xoá. Đúng: {hint}")
            else: bad.append(top)
    for path in sorted(MUST):
        fp = os.path.join(ROOT, path)
        try: data = open(fp, "rb").read()
        except OSError: data = None
        hist = history(path)
        prev_gen = max([gen_of(d) for _h, d in hist if not lack_of(path, d)] or [0])
        why = verdict(path, data, prev_gen)
        if not why: print(f"  ✓ {path} (số đời {gen_of(data)})"); continue
        print(f"  ✗ {path}: {why}")
        good = [(h, d) for h, d in hist if not lack_of(path, d) and gen_of(d) >= max(prev_gen, GEN0)]
        if restore and good:
            h, d = good[0]
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "wb") as f: f.write(d)
            fixed.append(path); notes.append(f"- {path}: {why} → lấy lại bản ở commit {h[:7]}")
            print(f"    → đã lấy lại bản tốt gần nhất (commit {h[:7]}, số đời {gen_of(d)})")
        else:
            bad.append(path); notes.append(f"- {path}: {why} → KHÔNG tìm được bản tốt để lấy lại")
    if fixed:
        with open("/tmp/guard-msg.txt", "w", encoding="utf-8") as f:
            f.write(f"🛡 Tự khôi phục / dọn {len(fixed)} mục vừa tải sai lên main (bản cũ, thiếu lớp bảo vệ hoặc nhầm thư mục)\n\n" + "\n".join(notes) + "\n\n"
                    "File vừa tải lên được sửa trên một BẢN CŨ nên làm mất lớp bảo vệ đang chạy trên các máy chủ (chặn khách vào nhầm máy của khách khác,\n"
                    "không cài bản cũ…). Muốn thêm / sửa tính năng trong các file này: tải bản MỚI NHẤT của chính file đó từ GitHub về rồi sửa trên đó,\n"
                    "giữ dòng cb-gen và các hàm bảo vệ. Chi tiết: .github/guard/check.py\n")
    if bad:
        print(f"\n✗ {len(bad)} mục sai" + (" mà không tự sửa được" if restore else " (chạy --restore để tự sửa)") + ": " + ", ".join(bad)); return 1
    print("\n" + (f"🛡 đã sửa {len(fixed)} mục: " + ", ".join(fixed) if fixed else "✓ đủ lớp bảo vệ, không có bản cũ, không có file nhầm thư mục"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
