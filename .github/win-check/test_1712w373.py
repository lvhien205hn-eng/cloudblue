# -*- coding: utf-8 -*-
"""web-3.73 · 17/12 · #229 — iPhone tự tràn màn hình (bleed) cả khi máy cloud DỌC + Công cụ → Toàn màn hình trên iPhone bật/tắt tràn màn hình:
  T1. VER web-3.73 (giữ nguyên chú thích web-3.72 · 17/12e · #198).
  T2. Khai báo IOS_PHONE = () => IS_IOS && PHONE ngay sau try gán PHONE.
  T3. bleedWant(): if (IOS_PHONE()) return true; nằm sau if (!PHONE) return false; và if (BLEED.mode === "on") return true;, giữ if (BLEED.mode === "off" || BLEED.tmp) return false; ở trước.
  T4. bleedSync(): giữ BLEED.tmp trên iPhone dọc (!IOS_PHONE()).
  T5. fsBtn(): nhánh IOS_PHONE() đứng trước if (FS_OK), vẫn giữ nhánh IS_IOS cho iPad; m-full luôn hiện trên iPhone (IOS_PHONE() ? false : ...).
  T6. bleedCfgPaint(): có giải thích hành vi iPhone (vi + en).
  T7. Tất cả khối <script> nội tuyến (không có src) trong play.html qua được node --check (bỏ qua nếu máy không cài node).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")
PLAY_SRC = open(PLAY_P, encoding="utf-8").read()


def _fn_body(name):
    m = re.search(rf"function {re.escape(name)}\([^)]*\)\s*\{{", PLAY_SRC)
    assert m, f"Không tìm thấy function {name}()"
    i = m.end() - 1
    depth = 0
    for j in range(i, len(PLAY_SRC)):
        ch = PLAY_SRC[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return PLAY_SRC[m.start():j + 1]
    raise AssertionError(f"Không đóng ngoặc function {name}()")


def test_t1_ver():
    assert ('const VER = "web-3.73";' in PLAY_SRC or 'const VER = "web-3.74";' in PLAY_SRC or 'const VER = "web-3.75";' in PLAY_SRC or 'const VER = "web-3.76";' in PLAY_SRC or 'const VER = "web-3.77";' in PLAY_SRC or 'const VER = "web-3.78";' in PLAY_SRC or 'const VER = "web-3.79";' in PLAY_SRC), "play.html phải có const VER = \"web-3.73\";"
    assert "web-3.73 · 17/12 · #229" in PLAY_SRC, "thiếu chú thích web-3.73 · 17/12 · #229"
    assert "web-3.72 · 17/12e · #198" in PLAY_SRC, "phải giữ nguyên chú thích cũ web-3.72 · 17/12e · #198"


def test_t2_ios_phone():
    m = re.search(
        r"try\s*\{\s*PHONE\s*=[^\n]+\}\s*catch\s*\{\s*\}\s*\r?\n\s*const IOS_PHONE\s*=\s*\(\)\s*=>\s*IS_IOS\s*&&\s*PHONE;",
        PLAY_SRC,
    )
    assert m, "thiếu const IOS_PHONE = () => IS_IOS && PHONE; ngay sau try gán PHONE"


def test_t3_bleed_want():
    body = _fn_body("bleedWant")
    i_off = body.find('if (BLEED.mode === "off" || BLEED.tmp) return false;')
    i_on = body.find('if (BLEED.mode === "on") return true;')
    i_phone = body.find("if (!PHONE) return false;")
    i_ios = body.find("if (IOS_PHONE()) return true;")
    assert i_off != -1, "bleedWant thiếu if (BLEED.mode === \"off\" || BLEED.tmp) return false;"
    assert i_on != -1, "bleedWant thiếu if (BLEED.mode === \"on\") return true;"
    assert i_phone != -1, "bleedWant thiếu if (!PHONE) return false;"
    assert i_ios != -1, "bleedWant thiếu if (IOS_PHONE()) return true;"
    assert i_off < i_on < i_phone < i_ios, (
        f"thứ tự nhánh trong bleedWant sai: off={i_off}, on={i_on}, phone={i_phone}, ios={i_ios}"
    )


def test_t4_bleed_sync():
    body = _fn_body("bleedSync")
    assert 'if (!land && BLEED.mode === "auto" && !IOS_PHONE()) BLEED.tmp = false;' in body, (
        "bleedSync phải có !IOS_PHONE() khi xoá BLEED.tmp lúc máy dọc"
    )


def test_t5_fsbtn_and_mfull():
    assert '$("m-full").hidden = IOS_PHONE() ? false : (FS_PWA || (!FS_OK && !IS_IOS));' in PLAY_SRC, (
        "#m-full phải luôn hiện trên iPhone (IOS_PHONE() ? false : ...)"
    )
    body = _fn_body("fsBtn")
    i_ios_phone = body.find("if (IOS_PHONE())")
    i_fs_ok = body.find("if (FS_OK)")
    i_ipad = body.find("if (IS_IOS)")
    assert i_ios_phone != -1, "fsBtn thiếu nhánh if (IOS_PHONE())"
    assert i_fs_ok != -1, "fsBtn thiếu nhánh if (FS_OK)"
    assert i_ios_phone < i_fs_ok, f"nhánh IOS_PHONE phải đứng trước if (FS_OK): {i_ios_phone} vs {i_fs_ok}"
    assert i_ipad != -1 and i_fs_ok < i_ipad, "fsBtn phải giữ nhánh if (IS_IOS) sau if (FS_OK) cho iPad"
    assert 'lsSet("cb_bleed", BLEED.mode)' in body and "bleedCfgPaint()" in body and "fitApp()" in body, (
        "nhánh IOS_PHONE trong fsBtn phải lưu cb_bleed và gọi bleedCfgPaint() + fitApp()"
    )


def test_t6_bleed_cfg_desc():
    body = _fn_body("bleedCfgPaint")
    assert "iPhone: Tự động = luôn tràn" in body, "bleedCfgPaint thiếu mô tả tiếng Việt cho iPhone"
    assert "iPhone: Auto = always edge-to-edge" in body, "bleedCfgPaint thiếu mô tả tiếng Anh cho iPhone"


def test_t7_node_check_scripts():
    node = shutil.which("node")
    if not node:
        print("  (bỏ qua node --check: máy không cài node)")
        return
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", PLAY_SRC, re.I)
    assert len(blocks) >= 2, f"tìm thấy quá ít khối <script> nội tuyến: {len(blocks)}"
    bad = []
    with tempfile.TemporaryDirectory(prefix="cbw373-js-") as td:
        for idx, code in enumerate(blocks):
            if not code.strip():
                continue
            fp = os.path.join(td, f"blk_{idx}.js")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(code)
            r = subprocess.run([node, "--check", fp], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            if r.returncode != 0:
                bad.append(f"block#{idx}: {(r.stderr or r.stdout).strip()[:400]}")
    assert not bad, f"node --check lỗi: {bad}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = fail = 0
    for fn in tests:
        try:
            fn()
            ok += 1
            print(f"  ✓ {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"  ✗ {fn.__name__} :: {e!r}")
    print(f"\nTổng kết web-3.73 (#229): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
