# -*- coding: utf-8 -*-
"""30/11b · 👥 CHIA SẺ / CHUYỂN NHƯỢNG VPS GPU + VPS ẢO HOÁ trên web (SQL v74) · 🔒 VPS GPU sắp hết hạn không cài lại được.
   Chrome thật (Playwright) + Supabase giả; dùng chung đồ dựng sẵn của test_web_vm.py.
   python3 winpc/tests/web/test_web_vshare.py [blueroblox-site/index.html]"""
import os, sys
_VMT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_web_vm.py")
_src = open(_VMT, encoding="utf-8").read(); _B = {"__name__": "test_web_vm_base", "__file__": _VMT}
exec(compile(_src[:_src.index("def main():")], _VMT, "exec"), _B)          # đồ dựng sẵn của test_web_vm.py (07/12a: tên khai báo rõ — lint.py)
Site, vm_data, ck, iso, HTML, GPC, VPC1, VPC2 = (_B[k] for k in ("Site", "vm_data", "ck", "iso", "HTML", "GPC", "VPC1", "VPC2"))
from playwright.sync_api import sync_playwright

SH1, SH2 = "11111111-aaaa-4bbb-8ccc-000000000001", "11111111-aaaa-4bbb-8ccc-000000000002"
XPC, XVM = "00000000-0000-4000-8000-0000000000e1", "00000000-0000-4000-8000-0000000000e2"
SETUP = """st => { window.__SH = st;
  const miss = n => ({ data: null, error: { code: 'PGRST202', message: 'Could not find the function public.' + n + ' in the schema cache' } });
  const c = v => JSON.parse(JSON.stringify(v));
  Object.assign(window.__FAKE_HOOK, {
    pc_share_state: () => window.__SH.miss ? miss('pc_share_state') : c(window.__SH.st),
    pc_share_list: a => c(window.__SH.list),
    pc_share_create: a => a.p_kind === 'transfer' ? { id: 't1', code: 'VTRANSFER', kind: 'transfer', expires_at: new Date(Date.now() + 864e5).toISOString(), type: 'pc' }
      : { id: 's9', code: 'VSHARE234', kind: 'share', expires_at: a.p_days ? new Date(Date.now() + a.p_days * 864e5).toISOString() : null, type: 'pc' },
    pc_share_stop: a => ({ revoked: 2 }), pc_share_revoke: a => ({ ok: true }),
    pc_share_claim: a => window.__SH.miss ? miss('pc_share_claim') : window.__SH.claim[a.p_code] || { ok: false, err: 'BAD_CODE' } });
  return vshLoad(true); }"""


class S2(Site):
    def on_dialog(self, d):                                 # hộp confirm có sẵn của trang: nhận và ghi lại
        self.asked = getattr(self, "asked", []) + [d.message]; d.accept()


def state(**kw):
    d = {"miss": False, "list": [{"id": "s1", "code": "VAAAA2222", "kind": "share", "user": "ban<b>1</b>", "expires_at": iso(3 * 86400)},
                                  {"id": "s2", "code": "VBBBB3333", "kind": "share", "user": None, "expires_at": None}],
         "claim": {"VGOODSHAR": {"ok": True, "kind": "share", "type": "vm", "pc": XVM, "name": "VPS-77", "expires_at": iso(86400)},
                   "VGOODTRAN": {"ok": True, "kind": "transfer", "type": "pc", "pc": XPC, "name": "May-09"}},
         "st": {"v": 74, "reinstall_lock_h": 24, "shared": [
             {"share": SH1, "pc": XPC, "type": "pc", "name": "May-<i>07</i>", "code": "", "os": "Windows 10 Pro 22H2", "owner": "chu<img src=x onerror=window.__xss=1>",
              "share_until": iso(2 * 86400), "until": iso(9 * 86400), "expired": False, "online": True},
             {"share": SH2, "pc": XVM, "type": "vm", "name": "VPS-31", "code": "", "os": "Windows Server 2012 R2", "owner": "chu2", "share_until": None, "until": iso(-60), "expired": True, "online": False}]}}
    d.update(kw); return d


def main():
    html = open(HTML, encoding="utf-8").read()
    prods = [{"id": "p-vm", "cat": "vm", "name": "VPS ảo hoá · VPS 1-1", "price": 100000, "plans": [{"days": 30, "price": 100000}], "features": [], "hot": False, "sort": 901, "manual": True, "stock": 100000}]
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
        s = S2(br, html, False, vm_data(), products=prods)
        n0 = len(s.calls("pc_share_state"))
        ck("trang tự hỏi pc_share_state khi tải danh sách VPS (chưa có SQL v74 trong bộ giả → chưa hiện nút / khối chia sẻ)", n0 >= 1
           and s.js("() => !document.querySelector('[data-vpshare]') && (!document.getElementById('vsh-mine') || document.getElementById('vsh-mine').hidden)"))
        s.js(SETUP, state()); s.page.wait_for_timeout(500)

        print("1. nút 👥 Chia sẻ trên thẻ máy của chủ máy")
        bt = s.js("() => [...document.querySelectorAll('[data-vpshare]')].map(b => [b.dataset.vpshare, b.dataset.vpname, !!b.closest('#pcs-mine')])")
        ck("VPS GPU đang thuê có nút Chia sẻ (tên riêng của khách, đã thoát ký tự)", [GPC, "Máy <b>chính</b>", True] in bt, bt)
        s.js("() => document.querySelector('#vm-mine [data-vmmgr=\"*\"]').click()"); s.page.wait_for_timeout(400)
        bv = s.js("() => [...document.querySelectorAll('.modal:not([hidden]) [data-vpshare]')].map(b => [b.dataset.vpshare, b.dataset.vpname])")
        ck("VPS ảo hoá: nút Chia sẻ nằm trong bảng Quản lý (cùng Cài lại / Nâng cấp / Xoá); VPS đang tạo (chưa có hạn) thì không có", [VPC1, "Treo game"] in bv and not any(b[0] == VPC2 for b in bv), bv)
        s.js("() => document.querySelectorAll('.modal:not([hidden])').forEach(m => { m.hidden = true; })")

        print("2. khối 'VPS được chia sẻ cho bạn'")
        t = s.txt("#vsh-mine") or ""; h = s.js("() => document.getElementById('vsh-list').innerHTML")
        ck("hiện 2 máy: loại · tên · hệ điều hành · tên chủ máy · hạn dùng chung / không thời hạn", s.vis("#vsh-mine") and "2 máy" in t and "VPS GPU" in t and "May-<i>07</i>" in t
           and "Windows 10 Pro 22H2 · của chu" in t and "Dùng chung đến" in t and "VPS-31" in t and "Không thời hạn" in t, t[:500])
        ck("tên máy / tên chủ máy được thoát ký tự (không chèn được thẻ HTML)", "<i>07</i>" not in h and "<img" not in h and s.js("() => window.__xss") is None)
        links = s.js("() => [...document.querySelectorAll('#vsh-list .m3m-card')].map(c => [(c.querySelector('a.btn') || {}).getAttribute ? c.querySelector('a.btn').getAttribute('href') : null, !!c.querySelector('button[disabled]')])")
        ck("máy còn hạn: nút ▶ Điều khiển mở play.html?pc=… · máy đã hết hạn thuê: nút bị khoá + ghi rõ", links == [["/play.html?pc=" + XPC, False], [None, True]] and "Máy đã hết hạn thuê" in t, links)

        print("3. hộp chia sẻ của VPS GPU")
        s.js("id => document.querySelector(`#pcs-mine [data-vpshare=\"${id}\"]`).click()", GPC); s.page.wait_for_timeout(400)
        d = s.txt("#cpsharedlg .dlg") or ""
        ck("mở đúng hộp: tên máy · lời giải thích riêng cho VPS (không cài lại được, tối đa 5 người)", s.vis("#cpsharedlg") and "Chia sẻ · Máy <b>chính</b>" in d and "cài lại" in d and "tối đa 5 người" in d, d[:300])
        ck("hỏi pc_share_list đúng máy; hiện mã đang hoạt động + tên người dùng chung (đã thoát ký tự) + ♾ vĩnh viễn", s.calls("pc_share_list")[-1] == {"p_pc": GPC}
           and "VAAAA2222" in d and "ban<b>1</b>" in d and "Vĩnh viễn" in d and "Chưa ai dùng" in d and "<b>1</b>" not in s.js("() => document.getElementById('sh-list').innerHTML"), d)
        s.page.click("#sh-make"); s.page.wait_for_timeout(300)
        ck("Tạo mã chia sẻ (mặc định 7 ngày) → pc_share_create(p_pc, share, 7) · hiện mã + chỗ nhập mã", s.calls("pc_share_create")[-1] == {"p_pc": GPC, "p_kind": "share", "p_days": 7}
           and "VSHARE234" in s.txt("#sh-new") and "Nhập mã" in s.txt("#sh-new"), s.txt("#sh-new"))
        s.page.click('#sh-mode [data-shm="p"]'); s.page.click("#sh-make"); s.page.wait_for_timeout(300)
        ck("chọn ♾ Vĩnh viễn → p_days = 0", s.calls("pc_share_create")[-1] == {"p_pc": GPC, "p_kind": "share", "p_days": 0} and "Mã vĩnh viễn" in s.txt("#sh-new"))
        s.page.click("#sh-transfer"); s.page.wait_for_timeout(300)
        ck("Tạo mã chuyển nhượng → hỏi lại rồi pc_share_create(transfer) · ghi mã có hiệu lực 24 giờ", s.calls("pc_share_create")[-1] == {"p_pc": GPC, "p_kind": "transfer", "p_days": None}
           and "VTRANSFER" in s.txt("#sh-tnew") and "24 giờ" in s.txt("#sh-tnew") and any("chuyển nhượng" in a for a in s.asked), s.txt("#sh-tnew"))
        s.js("() => document.querySelector('#sh-list [data-shrevoke=\"s1\"]').click()"); s.page.wait_for_timeout(300)
        ck("Thu hồi 1 người → pc_share_revoke(p_id)", s.calls("pc_share_revoke")[-1] == {"p_id": "s1"})
        s.page.click("#sh-stop"); s.page.wait_for_timeout(300)
        ck("TẮT CHIA SẺ → pc_share_stop(p_pc) · báo số lượt thu hồi", s.calls("pc_share_stop")[-1] == {"p_pc": GPC} and "thu hồi 2" in (s.txt("#toast") or ""), s.txt("#toast"))
        ck("không lẫn sang hàm của ĐT đám mây", not s.calls("cp_share_create") and not s.calls("cp_share_list") and not s.calls("cp_share_stop") and not s.calls("cp_share_revoke"))
        s.page.click("#sh-close")
        s.js("() => document.querySelector('#vm-mine [data-vmmgr=\"*\"]').click()"); s.page.wait_for_timeout(400)
        s.js("id => document.querySelector(`.modal:not([hidden]) [data-vpshare=\"${id}\"]`).click()", VPC1); s.page.wait_for_timeout(400)
        ck("VPS ảo hoá dùng cùng hộp: bảng Quản lý tự đóng, hộp chia sẻ mở, hỏi pc_share_list theo dòng máy của VPS", s.vis("#cpsharedlg") and s.calls("pc_share_list")[-1] == {"p_pc": VPC1}
           and "Chia sẻ · Treo game" in (s.txt("#sh-title") or "") and s.js("() => document.querySelectorAll('.modal:not([hidden])').length") == 1)
        s.page.click("#sh-close")
        ck("mở lại hộp chia sẻ ĐT đám mây → quay về hàm của ĐT đám mây", s.js("() => { cpShareOpen('khong-co'); return shKind; }") == "cp")

        print("4. người được chia sẻ: rời máy · nhập mã")
        n1 = len(s.calls("pc_share_state"))
        s.js("id => document.querySelector(`[data-vshleave=\"${id}\"]`).click()", SH1); s.page.wait_for_timeout(400)
        ck("Rời máy → hỏi lại rồi pc_share_revoke(p_id) + tải lại danh sách", s.calls("pc_share_revoke")[-1] == {"p_id": SH1} and len(s.calls("pc_share_state")) == n1 + 1 and "Đã rời máy" in (s.txt("#toast") or ""))
        c0 = len(s.calls("pc_share_claim"))
        s.page.fill("#vsh-code", "abc"); s.page.click("#vsh-go"); s.page.wait_for_timeout(200)
        ck("mã sai dạng → nhắc 'V + 8 ký tự', không gọi web", len(s.calls("pc_share_claim")) == c0 and "V + 8 ký tự" in (s.txt("#toast") or ""))
        s.page.fill("#vsh-code", " v-zzzz 9999 "); s.page.click("#vsh-go"); s.page.wait_for_timeout(300)
        ck("mã gõ thường / có dấu cách, gạch → chuẩn hoá rồi gửi; web trả {ok:false, BAD_CODE} → báo mã không đúng", s.calls("pc_share_claim")[-1] == {"p_code": "VZZZZ9999"}
           and "Mã không đúng" in (s.txt("#toast") or ""), s.txt("#toast"))
        n1 = len(s.calls("pc_share_state"))
        s.page.fill("#vsh-code", "VGOODSHAR"); s.page.click("#vsh-go"); s.page.wait_for_timeout(400)
        ck("mã chia sẻ đúng → báo 'Đã thêm … được chia sẻ', xoá ô, tải lại khối", "Đã thêm VPS \"VPS-77\" được chia sẻ" in (s.txt("#toast") or "") and s.page.input_value("#vsh-code") == ""
           and len(s.calls("pc_share_state")) == n1 + 1, s.txt("#toast"))
        g0, v0 = len(s.calls("pc_my_vps")), len(s.calls("vm_my"))
        s.page.fill("#vsh-code", "VGOODTRAN"); s.page.click("#vsh-go"); s.page.wait_for_timeout(700)
        ck("mã chuyển nhượng đúng → báo 'giờ là của bạn' + 2 danh sách VPS của bạn tải lại (máy mới hiện ngay)", "giờ là của bạn" in (s.txt("#toast") or "")
           and len(s.calls("pc_my_vps")) > g0 and len(s.calls("vm_my")) > v0, (s.txt("#toast"), len(s.calls("pc_my_vps")) - g0, len(s.calls("vm_my")) - v0))
        c0 = len(s.calls("pc_share_claim"))
        s.js("() => { document.getElementById('cp-code').value = 'vgoodshar'; document.getElementById('cp-claim').click(); }"); s.page.wait_for_timeout(400)
        ck("ô 'Nhập mã' của ĐT đám mây cũng nhận mã VPS (V + 8 ký tự) → pc_share_claim, không gọi mã tặng / mã ĐT đám mây",
           len(s.calls("pc_share_claim")) == c0 + 1 and s.calls("pc_share_claim")[-1] == {"p_code": "VGOODSHAR"} and not s.calls("cp_share_claim") and not s.calls("promo_redeem_gift"))

        print("5. 🔒 VPS GPU sắp hết hạn không cài lại / đổi hệ điều hành")
        s.js("id => document.querySelector(`#pcs-mine [data-pcsre=\"${id}\"]`).click()", GPC); s.page.wait_for_timeout(300)
        ck("còn 6 ngày → mở hộp cài lại bình thường", s.vis("#pcsdlg") and "Cài lại" in (s.txt("#pcsdlg") or ""))
        s.js("() => { document.getElementById('pcsdlg').hidden = true; window.__VM.gpu.items[1].until = new Date(Date.now() + 5 * 36e5).toISOString(); window.dispatchEvent(new Event('cb-vps-changed')); }")
        s.page.wait_for_timeout(600)
        s.js("id => document.querySelector(`#pcs-mine [data-pcsre=\"${id}\"]`).click()", GPC); s.page.wait_for_timeout(300)
        ck("còn 5 giờ → KHÔNG mở hộp, báo rõ 'còn dưới 24 giờ … gia hạn trước', không gọi pc_my_reinstall",
           not s.vis("#pcsdlg") and "dưới 24 giờ" in (s.txt("#toast") or "") and "Gia hạn trước" in (s.txt("#toast") or "") and not s.calls("pc_my_reinstall"), s.txt("#toast"))
        s.js("() => { window.__SH.st.reinstall_lock_h = 0; return vshLoad(true); }"); s.page.wait_for_timeout(300)
        s.js("id => document.querySelector(`#pcs-mine [data-pcsre=\"${id}\"]`).click()", GPC); s.page.wait_for_timeout(300)
        ck("admin đặt 0 giờ (không khoá) → mở hộp cài lại được", s.vis("#pcsdlg"))
        ck("không lỗi JavaScript", not s.errors, s.errors[:3])
        s.close()

        print("6. web chưa chạy SQL v74")
        s = S2(br, html, False, vm_data(), products=prods)
        s.js(SETUP, state(miss=True)); s.page.wait_for_timeout(500)
        ck("hàm chưa có → không nút Chia sẻ, không khối 'được chia sẻ', các nút cũ vẫn đủ, không lỗi", s.js("() => !document.querySelector('[data-vpshare]') && (!document.getElementById('vsh-mine') || document.getElementById('vsh-mine').hidden) && !!document.querySelector('#pcs-mine [data-pcsre]') && !!document.querySelector('#vm-mine [data-vmrenew]')")
           and not s.errors, s.errors[:3])
        s.js("() => { document.getElementById('cp-code').value = 'VGOODSHAR'; document.getElementById('cp-claim').click(); }"); s.page.wait_for_timeout(400)
        ck("nhập mã VPS khi web chưa có SQL v74 → báo tính năng chưa bật (không báo lỗi lạ)", "chia sẻ VPS chưa bật" in (s.txt("#toast") or ""), s.txt("#toast"))
        s.close(); br.close()
    print(f"\n{_B['OK']}/{_B['OK'] + _B['FAIL']} đạt")
    sys.exit(1 if _B["FAIL"] else 0)


if __name__ == "__main__":
    main()
