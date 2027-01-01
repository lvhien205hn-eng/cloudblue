#!/usr/bin/env python3
# 02/01 · #166 — Chọn máy ảo iOS khả dụng theo danh sách biểu thức ưu tiên từ `xcrun simctl list devices available -j`.

import argparse
import json
import re
import subprocess
import sys


def parse_ios_version(runtime_key: str):
    """Tách phiên bản iOS từ khoá runtime kiểu com.apple.CoreSimulator.SimRuntime.iOS-18-5."""
    m = re.search(r"iOS[- ](\d+)(?:[-.](\d+))?(?:[-.](\d+))?", runtime_key)
    if not m:
        return None
    parts = [int(x) for x in m.groups() if x is not None]
    while len(parts) < 3:
        parts.append(0)
    ver_str = ".".join(str(x) for x in parts[:2] if True) if parts[2] == 0 else ".".join(str(x) for x in parts)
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
                    "state": d.get("state") or "",
                })
    return out


def pick_device(devices: list, priority_expr: str):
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

    # Dự phòng nếu Apple đổi tên dòng máy: chọn iPad nếu biểu thức tìm iPad, ngược lại chọn iPhone mới nhất
    want_ipad = "ipad" in priority_expr.lower()
    fallback = [d for d in devices if ("ipad" in d["name"].lower()) == want_ipad]
    if not fallback:
        fallback = devices
    if not fallback:
        return None
    fallback.sort(key=lambda d: (d["ver_tuple"], d["name"]), reverse=True)
    return fallback[0]


def main():
    ap = argparse.ArgumentParser(description="Chọn máy ảo iOS theo danh sách ưu tiên")
    ap.add_argument("priority", help="Biểu thức ưu tiên ngăn cách bởi | (vd: 'iPhone 17 Pro Max|iPhone 16 Pro Max')")
    ap.add_argument("--input", help="Đọc JSON simctl từ tệp thay vì gọi xcrun (dùng khi thử)")
    ap.add_argument("--github-env", help="Ghi SIM_UDID, SIM_NAME, SIM_IOS vào tệp GITHUB_ENV")
    args = ap.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        raw = subprocess.check_output(
            ["xcrun", "simctl", "list", "devices", "available", "-j"],
            text=True,
        )
        data = json.loads(raw)

    devices = collect_devices(data)
    chosen = pick_device(devices, args.priority)
    if not chosen:
        print("Không tìm thấy máy ảo iOS khả dụng nào.", file=sys.stderr)
        sys.exit(1)

    print(f"{chosen['udid']}\t{chosen['name']}\tiOS {chosen['ios']}")

    if args.github_env:
        with open(args.github_env, "a", encoding="utf-8") as ef:
            ef.write(f"SIM_UDID={chosen['udid']}\n")
            ef.write(f"SIM_NAME={chosen['name']}\n")
            ef.write(f"SIM_IOS={chosen['ios']}\n")


if __name__ == "__main__":
    main()
