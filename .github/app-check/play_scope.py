# -*- coding: utf-8 -*-
"""24/12 · Gói Q2 (#42) — Xác định lần đẩy có CHỈ thuộc bản CH Play (src/play) hay không.
   Dùng trong .github/workflows/android-app.yml để không phát hành lại APK web khi chỉ sửa mã CH Play."""
import sys

PLAY_PREFIX = "android-app/app/src/play/"
ANDROID_PREFIX = "android-app/"
WF_PATH = ".github/workflows/android-app.yml"


def play_only(files) -> bool:
    """Trả True nếu mọi tệp liên quan đến Android build đều nằm dưới src/play/ hoặc là chính workflow android-app.yml."""
    relevant = []
    for raw in files or ():
        p = str(raw).strip().replace("\\", "/")
        if not p:
            continue
        if p.startswith(ANDROID_PREFIX) or p == WF_PATH:
            relevant.append(p)
    if not relevant:
        return False
    return all(p.startswith(PLAY_PREFIX) or p == WF_PATH for p in relevant)


if __name__ == "__main__":
    try:
        lines = sys.stdin.read().splitlines()
        print("1" if play_only(lines) else "0")
    except Exception:
        print("0")
    sys.exit(0)
