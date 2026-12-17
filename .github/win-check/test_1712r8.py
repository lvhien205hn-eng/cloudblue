# -*- coding: utf-8 -*-
"""17/12r8 · #221/#224 — setup.ps1 (nút "Cài đặt / Cập nhật" của bảng) KHÔNG được cài bản Cloud Phone đè lên máy chủ MÁY THẬT.

Sự cố 17/12 (09:49 và 10:31): bấm Cài đặt/Cập nhật trên win93 (EMU=none) → setup.ps1 tải cloudphoned.py / cpapi.py ở gốc repo
+ windows/panel.py / windows/bluestream.py (bản Cloud Phone) đè lên real_daemon / real_api / real_panel / real_stream.
  T1. Có $REAL_SRV = $NO_EMU -and -not $IS_MAY_CHINH (máy chính MAY_CHINH giữ nguyên như cũ).
  T2. Máy chủ máy thật tải đủ 6 file realphone/ đúng tên trên máy chủ (giống FILES của sua-may-that.py).
  T3. Nhánh Cloud Phone giữ nguyên lệnh tải cloudphoned.py / cpapi.py ở gốc repo.
  T4. Máy chủ máy thật bỏ qua windows/panel.py + windows/bluestream.py (đã lấy bản realphone/).
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as f:
        return f.read()


SP = rd("windows/setup.ps1")
SUA = rd("realphone/sua-may-that.py")
ok = 0
bad = 0


def ck(name, cond):
    global ok, bad
    if cond:
        ok += 1
        print("  ✓", name)
    else:
        bad += 1
        print("  ✗", name)


print("17/12r8 · setup.ps1 trên máy chủ máy thật")
ck("T1 có $REAL_SRV = $NO_EMU -and -not $IS_MAY_CHINH", "$REAL_SRV = $NO_EMU -and -not $IS_MAY_CHINH" in SP)

want = {"real_daemon.py": "cloudphoned.py", "real_api.py": "cpapi.py", "real_stream.py": "bluestream.py",
        "real_panel.py": "panel.py", "real_block.py": "real_block.py", "sua-may-that.py": "sua-may-that.py"}
m = re.search(r"\$REAL_MAP = \[ordered\]@\{([^}]*)\}", SP)
got = dict(re.findall(r'"([^"]+)"\s*=\s*"([^"]+)"', m.group(1))) if m else {}
ck("T2 REAL_MAP đủ 6 file realphone/ → đúng tên trên máy chủ", got == want)
ck("T2 tải từ $RAW/realphone/ khi $REAL_SRV", 'if ($REAL_SRV) { foreach ($k in @($REAL_MAP.Keys)) { Get "$RAW/realphone/$k" "$B\\$($REAL_MAP[$k])" } }' in SP)
for src, dst in want.items():
    if src.startswith("real_") or src == "sua-may-that.py":
        if src != "sua-may-that.py":
            ck(f"T2 khớp sua-may-that FILES: realphone/{src} → {dst}", f'("realphone/{src}", "{dst}"' in SUA)
ck("T3 nhánh Cloud Phone vẫn tải cloudphoned.py / cpapi.py gốc repo",
   'else { foreach ($f in "cloudphoned.py", "cpapi.py") { Get "$RAW/$f" "$B\\$f" } }' in SP)
ck("T4 máy chủ máy thật bỏ qua file windows/ trùng tên bản realphone/",
   'if ($REAL_SRV -and ($REAL_MAP.Values -contains $f)) { continue }' in SP)
ck("T4 vẫn tải cai-may-that.pyw / bang-may-that.pyw / sua-tat-ca.py từ windows/",
   all(x in SP for x in ('"cai-may-that.pyw"', '"bang-may-that.pyw"', '"sua-tat-ca.py"')))

print(f"\nTổng kết 17/12r8 (setup.ps1 máy thật): {ok}/{ok + bad} đạt")
sys.exit(1 if bad else 0)
