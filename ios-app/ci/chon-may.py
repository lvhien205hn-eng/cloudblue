#!/usr/bin/env python3
# 02/01 · #166 — Chọn máy ảo iOS khả dụng theo danh sách biểu thức ưu tiên từ `xcrun simctl`.

import argparse
import json
import os
import re
import subprocess
import sys

FALLBACK_DEVICE_NAMES = [
    "iPhone 8",
    "iPhone SE (2nd generation)",
    "iPhone 13",
    "iPhone 11",
]

DEFAULT_MATRIX = [
    {
        "runner": "macos-26",
        "uu_tien": "iPhone 17 Pro Max|iPhone 16 Pro Max",
        "ten": "iphone-lon",
        "doi": "moi",
        "tai": "",
    },
    {
        "runner": "macos-26",
        "uu_tien": "iPad Pro 13|iPad Pro|iPad Air 13",
        "ten": "ipad",
        "doi": "moi",
        "tai": "",
    },
    {
        "runner": "macos-15",
        "uu_tien": r"iPhone SE \(3rd generation\)|iPhone 16e|iPhone 16",
        "ten": "iphone-nho",
        "doi": "cu",
        "tai": "",
    },
]


def parse_ios_version(text: str):
    """Tách phiên bản iOS từ khoá runtime (iOS-18-5) hoặc chuỗi phiên bản (16.4)."""
    m = re.search(r"iOS[- ](\d+)(?:[-.](\d+))?(?:[-.](\d+))?", text)
    if not m:
        m = re.fullmatch(r"\s*(\d+)(?:\.(\d+))?(?:\.(\d+))?\s*", text)
    if not m:
        return None
    parts = [int(x) for x in m.groups() if x is not None]
    while len(parts) < 3:
        parts.append(0)
    ver_str = ".".join(str(x) for x in parts[:2]) if parts[2] == 0 else ".".join(str(x) for x in parts)
    return tuple(parts), ver_str


def collect_devices(data: dict):
    out = []
    for runtime_key, devs in (data.get("devices") or {}).items():
        parsed = parse_ios_version(runtime_key)
        if not parsed:
            continue
        ver_tuple, ver_str = parsed
        for d in devs or []:
            if not d.get("isAvailable", True):
                continue
            udid = d.get("udid") or ""
            name = d.get("name") or ""
            if udid and name:
                out.append({
                    "udid": udid,
                    "name": name,
                    "ios": ver_str,
                    "ver_tuple": ver_tuple,
                    "runtime": runtime_key,
                    "state": d.get("state") or "",
                })
    return out


def collect_runtimes(data: dict):
    """Lọc danh sách đời iOS khả dụng >= 15.0 từ JSON `xcrun simctl list runtimes -j`."""
    out = []
    for rt in data.get("runtimes") or []:
        if not rt.get("isAvailable", False):
            continue
        ident = rt.get("identifier") or ""
        name = rt.get("name") or ""
        platform = (rt.get("platform") or "").strip().lower()
        is_ios = (
            platform == "ios"
            if platform
            else ("simruntime.ios-" in ident.lower() or name.lower().startswith("ios"))
        )
        if not is_ios:
            continue
        parsed = parse_ios_version(str(rt.get("version") or "")) or parse_ios_version(ident) or parse_ios_version(name)
        if not parsed:
            continue
        ver_tuple, ver_str = parsed
        if ver_tuple < (15, 0, 0):
            continue
        supported = {
            dt.get("identifier")
            for dt in (rt.get("supportedDeviceTypes") or [])
            if isinstance(dt, dict) and dt.get("identifier")
        }
        out.append({
            "identifier": ident,
            "name": name or f"iOS {ver_str}",
            "ios": ver_str,
            "ver_tuple": ver_tuple,
            "supported_device_types": supported,
        })
    out.sort(key=lambda r: (r["ver_tuple"], r["identifier"]))
    return out


def find_matching_runtime(runtimes: list, target_ios: str):
    """Tìm runtime khớp đời iOS yêu cầu (vd '15.5' khớp 15.5 hoặc 15.5.x)."""
    parsed = parse_ios_version(target_ios)
    if not parsed:
        return None
    want_tuple, _ = parsed
    exact = [r for r in runtimes if r["ver_tuple"] == want_tuple]
    if exact:
        return exact[-1]
    if want_tuple[2] == 0:
        same_minor = [r for r in runtimes if r["ver_tuple"][:2] == want_tuple[:2]]
        if same_minor:
            return same_minor[-1]
    return None


def resolve_ios_tai(input_val: str = "", tai_file: str = ""):
    """Đọc đời iOS cần tải từ đầu vào; nếu rỗng thì đọc dòng đầu tiên của tệp ios-tai.txt nếu có."""
    val = (input_val or "").strip()
    if val:
        return val, "input"
    if tai_file and os.path.isfile(tai_file):
        with open(tai_file, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                return line, "file"
    return "", ""


def build_matrix(ios_tai: str):
    """Tạo danh sách dòng ma trận CI (3 máy mặc định hoặc 1 máy iphone-cu khi có ios_tai)."""
    ver = (ios_tai or "").strip()
    if not ver:
        return [dict(row) for row in DEFAULT_MATRIX]
    parsed = parse_ios_version(ver)
    # Đời < 16.0 (vd 15.5): ưu tiên mẫu iPhone chạy được iOS 15
    if parsed and parsed[0] < (16, 0, 0):
        uu_tien = r"iPhone 8|iPhone SE \(2nd generation\)|iPhone 13"
    else:
        uu_tien = r"iPhone SE \(3rd generation\)|iPhone 8|iPhone SE \(2nd generation\)|iPhone 13|iPhone SE"
    return [{
        "runner": "macos-15",
        "uu_tien": uu_tien,
        "ten": "iphone-cu",
        "doi": "cu",
        "tai": ver,
    }]


def runtimes_from_devices(devices_data: dict):
    """Suy ra danh sách đời iOS từ JSON devices khi chạy ngoại tuyến mà không truyền --runtimes."""
    seen = {}
    for runtime_key in (devices_data.get("devices") or {}).keys():
        parsed = parse_ios_version(runtime_key)
        if not parsed:
            continue
        ver_tuple, ver_str = parsed
        if ver_tuple < (15, 0, 0):
            continue
        if runtime_key not in seen:
            seen[runtime_key] = {
                "identifier": runtime_key,
                "name": f"iOS {ver_str}",
                "ios": ver_str,
                "ver_tuple": ver_tuple,
            }
    out = list(seen.values())
    out.sort(key=lambda r: (r["ver_tuple"], r["identifier"]))
    return out


def match_priority(devices: list, priority_expr: str):
    """Tìm máy khớp theo thứ tự biểu thức ưu tiên; trả None nếu không khớp mẫu nào."""
    patterns = [p.strip() for p in priority_expr.split("|") if p.strip()]
    for pat in patterns:
        rx = re.compile(pat, re.IGNORECASE)
        matches = [d for d in devices if rx.search(d["name"])]
        if matches:
            # Ưu tiên khớp chính xác tên, kế đến đời iOS mới nhất, kế đến tên ngắn gọn hơn
            matches.sort(
                key=lambda d: (
                    1 if rx.fullmatch(d["name"]) else 0,
                    d["ver_tuple"],
                    -len(d["name"]),
                ),
                reverse=True,
            )
            return matches[0]
    return None


def pick_device(devices: list, priority_expr: str):
    matched = match_priority(devices, priority_expr)
    if matched:
        return matched

    # Dự phòng nếu Apple đổi tên dòng máy: chọn iPad nếu biểu thức tìm iPad, ngược lại chọn iPhone mới nhất
    want_ipad = "ipad" in priority_expr.lower()
    fallback = [d for d in devices if ("ipad" in d["name"].lower()) == want_ipad]
    if not fallback:
        fallback = devices
    if not fallback:
        return None
    fallback.sort(key=lambda d: (d["ver_tuple"], d["name"]), reverse=True)
    return fallback[0]


def candidate_devicetypes(dt_data: dict, priority_expr: str, supported_ids=None):
    """Lập danh sách deviceType ưu tiên theo biểu thức, sau đó thêm các mẫu iPhone dự phòng."""
    dts = [
        {"identifier": d.get("identifier") or "", "name": d.get("name") or ""}
        for d in (dt_data.get("devicetypes") or [])
        if d.get("identifier") and d.get("name")
    ]
    ordered = []
    seen = set()

    def add_dt(dt):
        if dt["identifier"] not in seen:
            seen.add(dt["identifier"])
            ordered.append(dt)

    patterns = [p.strip() for p in priority_expr.split("|") if p.strip()]
    for pat in patterns:
        rx = re.compile(pat, re.IGNORECASE)
        matches = [d for d in dts if rx.search(d["name"])]
        matches.sort(key=lambda d: (1 if rx.fullmatch(d["name"]) else 0, -len(d["name"])), reverse=True)
        for m in matches:
            add_dt(m)

    for fname in FALLBACK_DEVICE_NAMES:
        for d in dts:
            if d["name"].lower() == fname.lower():
                add_dt(d)

    if supported_ids:
        compat = [d for d in ordered if d["identifier"] in supported_ids]
        if compat:
            return compat

    return ordered


def load_json_or_simctl(path: str, simctl_args: list, offline: bool):
    if path:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    if offline:
        return None
    raw = subprocess.check_output(["xcrun", "simctl", *simctl_args], text=True)
    return json.loads(raw)


def main():
    ap = argparse.ArgumentParser(description="Chọn máy ảo iOS theo danh sách ưu tiên hoặc dựng ma trận CI")
    ap.add_argument("priority", nargs="?", help="Biểu thức ưu tiên ngăn cách bởi | (vd: 'iPhone 17 Pro Max|iPhone 16 Pro Max')")
    ap.add_argument("--doi", choices=["moi", "cu"], default="moi", help="moi = ưu tiên đời mới nhất; cu = đời iOS cũ nhất (>= 15.0)")
    ap.add_argument("--ios", default="", help="Chọn đúng đời iOS yêu cầu (vd: 15.5, 16.4)")
    ap.add_argument("--input", help="Đọc JSON simctl devices từ tệp thay vì gọi xcrun (chế độ ngoại tuyến)")
    ap.add_argument("--runtimes", help="Đọc JSON simctl runtimes từ tệp (dùng khi thử ngoại tuyến)")
    ap.add_argument("--devicetypes", help="Đọc JSON simctl devicetypes từ tệp (dùng khi thử ngoại tuyến)")
    ap.add_argument("--github-env", help="Ghi SIM_UDID, SIM_NAME, SIM_IOS vào tệp GITHUB_ENV")
    ap.add_argument("--matrix", action="store_true", help="Xuất ma trận JSON cho GitHub Actions")
    ap.add_argument("--ios-tai", default="", help="Đầu vào ios_tai khi dùng --matrix")
    ap.add_argument("--tai-file", default="ios-app/ci/ios-tai.txt", help="Tệp chứa đời iOS cần tải khi ios_tai rỗng")
    ap.add_argument("--github-output", help="Ghi ios_tai, matrix, run_ipa, run_keep vào tệp GITHUB_OUTPUT")
    args = ap.parse_args()

    if args.matrix:
        ios_tai, src = resolve_ios_tai(args.ios_tai, args.tai_file)
        if ios_tai and not parse_ios_version(ios_tai):
            print(f"Đời iOS không hợp lệ trong ios_tai ({src}): {ios_tai!r}", file=sys.stderr)
            sys.exit(1)
        matrix = build_matrix(ios_tai)
        matrix_json = json.dumps(matrix, ensure_ascii=False, separators=(",", ":"))
        single_old = bool(ios_tai)
        run_ipa = "false" if single_old else "true"
        run_keep = "false" if single_old else "true"
        print(
            f"Ma trận CI: ios_tai={ios_tai or '(rỗng)'} (nguồn={src or 'mặc định'}), "
            f"{len(matrix)} dòng, run_ipa={run_ipa}, run_keep={run_keep}",
            file=sys.stderr,
        )
        print(matrix_json)
        if args.github_output:
            with open(args.github_output, "a", encoding="utf-8") as gf:
                gf.write(f"ios_tai={ios_tai}\n")
                gf.write(f"matrix={matrix_json}\n")
                gf.write(f"run_ipa={run_ipa}\n")
                gf.write(f"run_keep={run_keep}\n")
        return

    if not args.priority:
        ap.error("cần truyền biểu thức priority (hoặc dùng --matrix)")

    offline = bool(args.input)
    devices_data = load_json_or_simctl(args.input, ["list", "devices", "available", "-j"], offline=False)
    devices = collect_devices(devices_data)

    runtimes_data = load_json_or_simctl(args.runtimes, ["list", "runtimes", "-j"], offline=offline)
    runtimes = collect_runtimes(runtimes_data) if runtimes_data is not None else runtimes_from_devices(devices_data)

    # Luôn in danh sách các đời iOS đang có ra stderr để dễ soi trên CI
    if runtimes:
        rt_list = ", ".join(f"iOS {r['ios']} ({r['identifier']})" for r in runtimes)
        print(f"Các đời iOS đang có (>= 15.0): {rt_list}", file=sys.stderr)
    else:
        print("Các đời iOS đang có (>= 15.0): (trống)", file=sys.stderr)

    chosen = None
    target_ios = (args.ios or "").strip()
    if target_ios or args.doi == "cu":
        if not runtimes:
            print("Không tìm thấy đời iOS khả dụng >= 15.0 nào.", file=sys.stderr)
            sys.exit(1)
        if target_ios:
            target_rt = find_matching_runtime(runtimes, target_ios)
            if not target_rt:
                print(
                    f"Không tìm thấy runtime khớp iOS {target_ios} trong danh sách khả dụng.",
                    file=sys.stderr,
                )
                sys.exit(1)
        else:
            target_rt = runtimes[0]

        rt_devices = [
            d for d in devices
            if d["runtime"] == target_rt["identifier"] or d["ver_tuple"] == target_rt["ver_tuple"]
        ]
        chosen = match_priority(rt_devices, args.priority)
        if not chosen:
            dt_data = load_json_or_simctl(args.devicetypes, ["list", "devicetypes", "-j"], offline=offline) or {}
            cands = candidate_devicetypes(
                dt_data,
                args.priority,
                supported_ids=target_rt.get("supported_device_types"),
            )
            if not cands:
                print(
                    f"Không tìm thấy deviceType phù hợp để tạo máy trên iOS {target_rt['ios']} ({target_rt['identifier']}).",
                    file=sys.stderr,
                )
                sys.exit(1)
            if offline:
                dt = cands[0]
                print(f"SE_TAO {dt['identifier']} {target_rt['identifier']}", file=sys.stderr)
                chosen = {
                    "udid": "DRYRUN-UDID",
                    "name": f"CB {dt['name']}",
                    "ios": target_rt["ios"],
                    "ver_tuple": target_rt["ver_tuple"],
                    "state": "Shutdown",
                }
            else:
                for dt in cands:
                    sim_name = f"CB {dt['name']}"
                    proc = subprocess.run(
                        ["xcrun", "simctl", "create", sim_name, dt["identifier"], target_rt["identifier"]],
                        capture_output=True,
                        text=True,
                    )
                    if proc.returncode == 0:
                        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                        udid = lines[-1] if lines else ""
                        if udid:
                            chosen = {
                                "udid": udid,
                                "name": sim_name,
                                "ios": target_rt["ios"],
                                "ver_tuple": target_rt["ver_tuple"],
                                "state": "Shutdown",
                            }
                            break
                    err_msg = (proc.stderr or proc.stdout or "").strip()
                    print(f"Bỏ qua {dt['name']} trên iOS {target_rt['ios']}: {err_msg}", file=sys.stderr)
                if not chosen and rt_devices:
                    chosen = pick_device(rt_devices, args.priority)
    else:
        chosen = pick_device(devices, args.priority)

    if not chosen:
        print("Không tìm thấy hoặc không tạo được máy ảo iOS khả dụng nào.", file=sys.stderr)
        sys.exit(1)

    print(f"{chosen['udid']}\t{chosen['name']}\tiOS {chosen['ios']}")

    if args.github_env:
        with open(args.github_env, "a", encoding="utf-8") as ef:
            ef.write(f"SIM_UDID={chosen['udid']}\n")
            ef.write(f"SIM_NAME={chosen['name']}\n")
            ef.write(f"SIM_IOS={chosen['ios']}\n")


if __name__ == "__main__":
    main()
