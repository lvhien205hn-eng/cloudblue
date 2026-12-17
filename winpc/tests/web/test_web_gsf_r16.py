# -*- coding: utf-8 -*-
"""17/12r16 — Kiểm tra tĩnh khung Admin › 📱 Máy thật › 🛡 CH Play & Bảo mật trong blueroblox-site/index.html:
  - Cột Mã GSF có nút data-gsfgo + link https://www.google.com/android/uncertified/ + noopener.
  - Nút 🔄 Làm mới CH Play không còn disable cho máy đang thuê, có confirm + gửi force: true.
  - Nút rl-gsf-mark-all gọi RPC admin_real_gsf_mark cho các mã chưa tick.
  - Cột Tự làm mới đọc .gfix và đủ 4 trạng thái + colspan="7".
Chạy: python -m pytest winpc/tests/web/test_web_gsf_r16.py -q
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
HTML = open(INDEX_P, encoding="utf-8").read()


def _slice_rl_gsf_draw():
    m = re.search(r"function rlGsfDraw\(\)\s*\{.*?\n  \}\n  async function rlGsfLoad", HTML, re.S)
    assert m is not None, "Không tìm thấy hàm rlGsfDraw() trong blueroblox-site/index.html"
    return m.group(0)


def test_gsfgo_button_and_uncertified_link():
    draw = _slice_rl_gsf_draw()
    assert 'data-gsfgo="${esc(gsf)}"' in draw
    assert "🌐 Đăng ký" in draw
    assert 'window.open("https://www.google.com/android/uncertified/", "_blank", "noopener")' in draw
    assert "rlCopyText(btn.dataset.gsfgo)" in draw
    assert "Đã chép mã — dán vào ô Android ID" in draw


def test_gsfclean_enabled_for_rented_with_confirm_and_force():
    draw = _slice_rl_gsf_draw()
    # Không còn gắn disabled cho máy đang thuê trên nút data-gsfclean
    m_btn = re.search(r"const cleanBtn\s*=.*?;", draw, re.S)
    assert m_btn is not None
    assert "disabled" not in m_btn.group(0), f"cleanBtn không được disabled: {m_btn.group(0)}"
    assert 'data-gsfrent="${isRented ? "1" : "0"}"' in m_btn.group(0)
    assert 'confirm("Máy đang có khách thuê — chỉ xoá dữ liệu CH Play (KHÔNG mất tài khoản Google, app hay file của khách). Vẫn làm mới?")' in draw
    assert 'act: "gsfclean", force: true' in draw


def test_mark_all_button_and_rpc_handler():
    assert 'id="rl-gsf-mark-all"' in HTML
    assert "✅ Đánh dấu tất cả đã đăng ký" in HTML
    m_wire = re.search(r'if \(\$i\("rl-gsf-mark-all"\)\).*?\n    \}\);', HTML, re.S)
    assert m_wire is not None, "Không thấy sự kiện nút rl-gsf-mark-all"
    blk = m_wire.group(0)
    assert "confirm(" in blk
    assert 'sb.rpc("admin_real_gsf_mark", { p_gsf: gsf, p_reg: true })' in blk
    assert "rlGsfDraw()" in blk


def test_auto_refresh_column_reads_gfix():
    assert '<th>Tự làm mới</th>' in HTML
    draw = _slice_rl_gsf_draw()
    assert "inf.gfix" in draw
    assert 'data-th="Tự làm mới"' in draw
    assert "⏳ chờ lượt 1" in draw
    assert "✅ xong 3/3" in draw
    assert "🔄 " in draw and "/3" in draw
    assert 'colspan="7"' in draw
