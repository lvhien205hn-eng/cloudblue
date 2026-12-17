# -*- coding: utf-8 -*-
"""17/12r10 · #229(b) — Tách subtab 💲 Giá bán & cho thuê (price) cho tab admin Máy thật:
  T1. RL_SUBS có "price" ở vị trí thứ 2 (ngay sau "all").
  T2. Thanh #rla-subtabs có nút data-rlsub="price" ("Giá bán") ngay sau Tổng quan; nút cfg chứa "Chặn app".
  T3. Tách #rl-sec-cfg (giá bán / bán thử / giá theo ngày / mẫu máy) và #rl-sec-perf (rla-perf + rla-root).
  T4. rlSubApply: rl-sec-cfg ↔ "price", rl-sec-perf / rl-block-box / rl-compat-box ↔ "cfg".
  T5. Tổng quan (rlOverviewHtml) có thẻ id="rl-price-sum" trước #rl-selfcheck-box + nút data-rljump="price"; Hướng dẫn (rlGuideHtml) có mục Đổi giá.
  T6. Mọi khối <script> inline trong blueroblox-site/index.html qua `node --check` (bỏ qua nếu không có node).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()


# ---------------------------------------------------------------- T1
def test_t1_rl_subs_price_second():
    m = re.search(r"const\s+RL_SUBS\s*=\s*(\[[^\]]+\])\s*;", INDEX_SRC)
    assert m, "Không tìm thấy khai báo const RL_SUBS = [...]"
    subs = json.loads(m.group(1))
    assert len(subs) >= 2 and subs[0] == "all" and subs[1] == "price", (
        f'RL_SUBS phải có "price" ở vị trí thứ 2 (sau "all"), got {subs!r}'
    )
    assert "cfg" in subs, f'RL_SUBS vẫn phải giữ "cfg", got {subs!r}'


# ---------------------------------------------------------------- T2
def test_t2_subtab_buttons():
    m = re.search(r'id="rla-subtabs"[\s\S]{0,2500}?</div>', INDEX_SRC)
    assert m, "Không tìm thấy thanh #rla-subtabs"
    bar = m.group(0)

    btn_price = re.search(r'<button[^>]*data-rlsub="price"[^>]*>([\s\S]*?)</button>', bar)
    assert btn_price, 'Thiếu nút data-rlsub="price" trong #rla-subtabs'
    assert "Giá bán" in btn_price.group(1), f"Nút price phải chứa 'Giá bán': {btn_price.group(1)!r}"

    btn_all = re.search(r'<button[^>]*data-rlsub="all"[^>]*>[\s\S]*?</button>', bar)
    assert btn_all, 'Thiếu nút data-rlsub="all" trong #rla-subtabs'
    # Nút price phải đứng ngay sau nút all (không có nút data-rlsub khác chen giữa)
    between = bar[btn_all.end():btn_price.start()]
    assert "data-rlsub=" not in between, "Nút price phải đặt ngay sau nút Tổng quan (all)"

    btn_cfg = re.search(r'<button[^>]*data-rlsub="cfg"[^>]*>([\s\S]*?)</button>', bar)
    assert btn_cfg, 'Thiếu nút data-rlsub="cfg" trong #rla-subtabs'
    assert "Chặn app" in btn_cfg.group(1), f"Nút cfg phải chứa 'Chặn app': {btn_cfg.group(1)!r}"


# ---------------------------------------------------------------- T3
def test_t3_split_cfg_and_perf():
    m_cfg = re.search(
        r'<div class="gpubox" id="rl-sec-cfg"[^>]*>([\s\S]+?)<div class="gpubox" id="rl-sec-perf"[^>]*>',
        INDEX_SRC,
    )
    assert m_cfg, "Không tìm thấy #rl-sec-cfg ngay trước #rl-sec-perf"
    cfg_html = m_cfg.group(1)
    for needle in ('id="rla-dp-box"', 'id="rla-t-box"', "data-rlmod", "Giá bán"):
        assert needle in cfg_html, f"#rl-sec-cfg thiếu: {needle}"
    assert 'id="rla-perf"' not in cfg_html, "#rl-sec-cfg không được còn giữ id=rla-perf"
    assert 'id="rla-root"' not in cfg_html, "#rl-sec-cfg không được còn giữ id=rla-root"

    m_perf = re.search(
        r'<div class="gpubox" id="rl-sec-perf"[^>]*>([\s\S]+?)<div class="rl-split" id="rl-split">',
        INDEX_SRC,
    )
    assert m_perf, "Không tìm thấy khối #rl-sec-perf"
    perf_html = m_perf.group(1)
    for needle in ('id="rla-perf"', 'id="rla-perf-save"', 'id="rla-root"', 'id="rla-root-save"'):
        assert needle in perf_html, f"#rl-sec-perf thiếu: {needle}"


# ---------------------------------------------------------------- T4
def test_t4_rl_sub_apply():
    m = re.search(r"function\s+rlSubApply\s*\(sub\)\s*\{[\s\S]+?\n  \}", INDEX_SRC)
    assert m, "Không tìm thấy function rlSubApply(sub)"
    fn = m.group(0)
    assert re.search(r'showSec\(\s*"rl-sec-cfg"\s*,\s*RL_SUB\s*===\s*"price"\s*\)', fn), (
        'rlSubApply phải map rl-sec-cfg ↔ "price"'
    )
    assert re.search(r'showSec\(\s*"rl-sec-perf"\s*,\s*RL_SUB\s*===\s*"cfg"\s*\)', fn), (
        'rlSubApply phải map rl-sec-perf ↔ "cfg"'
    )
    assert re.search(r'showSec\(\s*"rl-block-box"\s*,\s*RL_SUB\s*===\s*"cfg"\s*\)', fn), (
        'rlSubApply phải giữ rl-block-box ở "cfg"'
    )
    assert re.search(r'showSec\(\s*"rl-compat-box"\s*,\s*RL_SUB\s*===\s*"cfg"\s*\)', fn), (
        'rlSubApply phải giữ rl-compat-box ở "cfg"'
    )


# ---------------------------------------------------------------- T5
def test_t5_overview_price_sum_and_guide():
    m_ov = re.search(r"function\s+rlOverviewHtml\s*\([^)]*\)\s*\{[\s\S]+?\n  \}", INDEX_SRC)
    assert m_ov, "Không tìm thấy function rlOverviewHtml"
    ov = m_ov.group(0)
    assert 'id="rl-price-sum"' in ov, 'rlOverviewHtml thiếu id="rl-price-sum"'
    assert 'data-rljump="price"' in ov, 'rlOverviewHtml thiếu data-rljump="price"'
    for needle in ("dpAdmCfg", "dpRulesForModel", "rtCfg", "chưa mở bán", "30 ngày"):
        assert needle in ov, f"rlOverviewHtml thiếu: {needle}"
    # Thẻ #rl-price-sum phải nằm trước #rl-selfcheck-box trong template trả về
    ret_idx = ov.find('id="rl-sec-overview"')
    assert ret_idx != -1, 'rlOverviewHtml thiếu id="rl-sec-overview"'
    ret_part = ov[ret_idx:]
    i_price = ret_part.find("priceSumHtml") if "priceSumHtml" in ret_part else ret_part.find('id="rl-price-sum"')
    i_self = ret_part.find('id="rl-selfcheck-box"')
    assert i_price != -1 and i_self != -1 and i_price < i_self, (
        "#rl-price-sum phải đặt trước #rl-selfcheck-box trong Tổng quan"
    )

    # Handler data-rljump phải gắn trong admDraw sau khi render HTML
    assert 'document.querySelectorAll("#rla [data-rljump]")' in INDEX_SRC, (
        "Thiếu handler gắn click cho #rla [data-rljump]"
    )

    # Hướng dẫn có mục Đổi giá và không còn gọi nhầm tên cũ
    m_gd = re.search(r"function\s+rlGuideHtml\s*\(\)\s*\{[\s\S]+?\n  \}", INDEX_SRC)
    assert m_gd, "Không tìm thấy function rlGuideHtml"
    gd = m_gd.group(0)
    assert "Đổi giá" in gd and "Giá bán" in gd, "rlGuideHtml thiếu mục 💲 Đổi giá → 💲 Giá bán & cho thuê"
    assert "Chặn app" in gd, "rlGuideHtml thiếu tên mục ⛔ Chặn app & hiệu năng"
    assert "Cài đặt bán &amp; chặn app" not in gd and "Cài đặt bán & chặn app" not in gd, (
        "rlGuideHtml vẫn còn tên subtab cũ 'Cài đặt bán & chặn app'"
    )


# ---------------------------------------------------------------- T6
def test_t6_index_inline_scripts_node_check():
    node = shutil.which("node")
    if not node:
        print("    (bỏ qua node --check: máy không cài node)")
        return
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", INDEX_SRC, re.I)
    assert scripts, "Không tìm thấy khối <script> inline trong blueroblox-site/index.html"
    errs = []
    for idx, js in enumerate(scripts):
        if not js.strip():
            continue
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8")
        try:
            tf.write(js)
            tf.close()
            r = subprocess.run([node, "--check", tf.name], capture_output=True, text=True, timeout=30)
            if r.returncode != 0:
                errs.append(f"block#{idx}: {(r.stderr or r.stdout).strip()[:300]}")
        finally:
            try:
                os.unlink(tf.name)
            except OSError:
                pass
    assert not errs, f"Lỗi cú pháp JS trong index.html: {errs}"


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
    print(f"\nTổng kết 17/12r10: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
