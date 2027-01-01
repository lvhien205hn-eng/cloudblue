#!/usr/bin/env python3
# 02/01 · #166 — Chọn máy ảo iOS khả dụng theo danh sách biểu thức ưu tiên từ `xcrun simctl`.

import argparse
import json
import re
import subprocess
import sys

FALLBACK_DEVICE_NAMES = [
    "iPhone 8",
    "iPhone SE (2nd generation)",
    "iPhone 11",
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
        out.append({
            "identifier": ident,
            "name": name or f"iOS {ver_str}",
            "ios": ver_str,
            "ver_tuple": ver_tuple,
        })
    out.sort(key=lambda r: (r["ver_tuple"], r["identifier"]))
    return out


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


def candidate_devicetypes(dt_data: dict, priority_expr: str):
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
    ap = argparse.ArgumentParser(description="Chọn máy ảo iOS theo danh sách ưu tiên")
    ap.add_argument("priority", help="Biểu thức ưu tiên ngăn cách bởi | (vd: 'iPhone 17 Pro Max|iPhone 16 Pro Max')")
    ap.add_argument("--doi", choices=["moi", "cu"], default="moi", help="moi = ưu tiên đời mới nhất; cu = đời iOS cũ nhất (>= 15.0)")
    ap.add_argument("--input", help="Đọc JSON simctl devices từ tệp thay vì gọi xcrun (chế độ ngoại tuyến)")
    ap.add_argument("--runtimes", help="Đọc JSON simctl runtimes từ tệp (dùng khi thử ngoại tuyến)")
    ap.add_argument("--devicetypes", help="Đọc JSON simctl devicetypes từ tệp (dùng khi thử ngoại tuyến)")
    ap.add_argument("--github-env", help="Ghi SIM_UDID, SIM_NAME, SIM_IOS vào tệp GITHUB_ENV")
    args = ap.parse_args()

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
    if args.doi == "cu":
        if not runtimes:
            print("Không tìm thấy đời iOS khả dụng >= 15.0 nào.", file=sys.stderr)
            sys.exit(1)
        oldest = runtimes[0]
        oldest_devices = [
            d for d in devices
            if d["runtime"] == oldest["identifier"] or d["ver_tuple"] == oldest["ver_tuple"]
        ]
        chosen = match_priority(oldest_devices, args.priority)
        if not chosen:
            dt_data = load_json_or_simctl(args.devicetypes, ["list", "devicetypes", "-j"], offline=offline) or {}
            cands = candidate_devicetypes(dt_data, args.priority)
            if not cands:
                print(
                    f"Không tìm thấy deviceType phù hợp để tạo máy trên iOS {oldest['ios']} ({oldest['identifier']}).",
                    file=sys.stderr,
                )
                sys.exit(1)
            if offline:
                dt = cands[0]
                print(f"SE_TAO {dt['identifier']} {oldest['identifier']}", file=sys.stderr)
                chosen = {
                    "udid": "DRYRUN-UDID",
                    "name": f"CB {dt['name']}",
                    "ios": oldest["ios"],
                    "ver_tuple": oldest["ver_tuple"],
                    "state": "Shutdown",
                }
            else:
                for dt in cands:
                    sim_name = f"CB {dt['name']}"
                    proc = subprocess.run(
                        ["xcrun", "simctl", "create", sim_name, dt["identifier"], oldest["identifier"]],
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
                                "ios": oldest["ios"],
                                "ver_tuple": oldest["ver_tuple"],
                                "state": "Shutdown",
                            }
                            break
                    err_msg = (proc.stderr or proc.stdout or "").strip()
                    print(f"Bỏ qua {dt['name']} trên iOS {oldest['ios']}: {err_msg}", file=sys.stderr)
                if not chosen and oldest_devices:
                    chosen = pick_device(oldest_devices, args.priority)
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
