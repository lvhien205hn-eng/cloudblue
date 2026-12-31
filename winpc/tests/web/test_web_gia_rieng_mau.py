# -*- coding: utf-8 -*-
"""31/12 · #144 — Cảnh báo bẫy giá chung & điền sẵn giá riêng từng mẫu trong Admin Máy thật (BlueReal).
   Chạy: python winpc/tests/web/test_web_gia_rieng_mau.py [blueroblox-site/index.html]"""
import copy, json, os, sys
from playwright.sync_api import sync_playwright

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import test_web_real_day_price as T

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "blueroblox-site", "index.html")
SHOTS = os.environ.get("SHOTS") or ""

TIERS_REAL = [
    {"days": 15, "pct": 2}, {"days": 20, "pct": 3}, {"days": 30, "pct": 5}, {"days": 60, "pct": 5},
    {"days": 80, "pct": 6}, {"days": 90, "pct": 7}, {"days": 120, "pct": 10}, {"days": 160, "pct": 13},
]
CFG_REAL = {
    "on": True, "split_days": 10, "price_short": 8600, "price_long": 6500, "model_prices": {},
    "rules": [{"days": 1, "model": "", "price": 20000}],
    "tiers": TIERS_REAL,
    "chips": [1, 7, 10, 15, 30, 60, 90],
    "custom": True,
}
MODELS_INIT = [
    {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960",
     "price_day": 6500, "note": "Samsung Galaxy S9", "stock": 1, "total": 1, "active": True, "sort": 1, "devices": 1},
    {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040",
     "price_day": 0, "note": "Samsung Galaxy S10", "stock": 2, "total": 2, "active": False, "sort": 2, "devices": 2},
]


def setup_hooks(sa, models):
    sa.js("""(ms) => {
      window.__RL.adm.models = JSON.parse(JSON.stringify(ms));
      window.__RL.saves = [];
      window.__FAKE_HOOK.admin_real_model_save = (a) => {
        const p = (a && a.p) || {};
        window.__RL.saves.push(JSON.parse(JSON.stringify(p)));
        let m = window.__RL.adm.models.find(x => x.id === p.id);
        if (!m) {
          m = {
            id: p.id, name: p.name || p.id, android: p.android || "12",
            ram: +p.ram || 8, cpu: +p.cpu || 8, res: "1440x3040",
            price_day: +p.price_day || 0, note: "", stock: 0, total: 0,
            active: !!p.active, sort: window.__RL.adm.models.length + 1, devices: 0
          };
          window.__RL.adm.models.push(m);
        } else {
          if ("name" in p) m.name = p.name;
          if ("android" in p) m.android = p.android;
          if ("ram" in p) m.ram = +p.ram;
          if ("cpu" in p) m.cpu = +p.cpu;
          if ("price_day" in p) m.price_day = +p.price_day;
          if ("active" in p) m.active = !!p.active;
        }
        return JSON.parse(JSON.stringify(m));
      };
    }""", models)


def settings_upd_count(sa):
    return sa.js("() => window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update').length")


def toggle_active(sa, mid, checked):
    sa.page.locator(f'[data-rlmod="{mid}"] [data-k="active"]').evaluate(
        "(el, on) => { el.checked = on; el.dispatchEvent(new Event('change', { bubbles: true })); }",
        checked,
    )


def save_shot(sa, name, trap_page=False):
    if not SHOTS:
        return
    os.makedirs(SHOTS, exist_ok=True)
    sa.js("() => { const t = document.querySelector('#toast, .toast'); if (t) t.style.display = 'none'; }")
    if trap_page:
        sa.js('() => { const el = document.querySelector(\'[data-dptrap="s10"]\'); if (el) el.scrollIntoView({ block: "center", inline: "center" }); }')
        sa.page.wait_for_timeout(150)
        sa.page.screenshot(path=os.path.join(SHOTS, name))
        return
    tbl = sa.page.locator('.tbl:has([data-rlmod="s10"])').first
    tbl.scroll_into_view_if_needed()
    sa.page.wait_for_timeout(150)
    tbl.screenshot(path=os.path.join(SHOTS, name))


def main():
    html = open(HTML, encoding="utf-8").read()
    exe = T.chrome_exe()
    cat_init = dict(T.CAT_BASE, day_price=copy.deepcopy(CFG_REAL), models=copy.deepcopy(MODELS_INIT))
    st_init = {
        "real_test_v": 99,
        "real_day_price_v": 107,
        "real_day_price": copy.deepcopy(CFG_REAL),
        "real_keep_other": "giu-nguyen-144",
    }

    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])
        sa = T.Site(br, html, admin=True, path="/admin", settings_data=st_init, cat=cat_init)
        setup_hooks(sa, MODELS_INIT)
        sa.js("() => setTab('real')")
        sa.page.wait_for_timeout(700)
        if sa.page.locator('[data-rlsub="price"]').count():
            sa.page.click('[data-rlsub="price"]')
            sa.page.wait_for_timeout(250)

        # 1. S10 giá 0 vs S9 giá 6500
        s10_txt = sa.txt('[data-rlmod="s10"]') or ""
        s9_txt = sa.txt('[data-rlmod="s9"]') or ""
        s10_trap = sa.js("() => !!document.querySelector('[data-rlmod=\"s10\"] [data-dptrap]')")
        s9_trap = sa.js("() => !!document.querySelector('[data-rlmod=\"s9\"] [data-dptrap]')")
        T.ck(
            "1. S10 giá 0 hiện 'chưa mở bán', không có '0đ' & không cảnh báo; S9 giữ dòng xanh 'Dưới 10n: 8.600đ · Từ 10n: 6.500đ' & không cảnh báo",
            ("chưa mở bán" in s10_txt) and ("0đ" not in s10_txt) and (not s10_trap)
            and ("Dưới 10n: 8.600đ · Từ 10n: 6.500đ" in s9_txt) and (not s9_trap),
            (s10_txt, s9_txt, s10_trap, s9_trap),
        )

        # 2. Gạt bán S10 khi giá 0
        toggle_active(sa, "s10", True)
        sa.page.wait_for_timeout(250)
        s10_chk2 = sa.js("() => document.querySelector('[data-rlmod=\"s10\"] [data-k=\"active\"]').checked")
        saves2 = sa.js("() => window.__RL.saves")
        T.ck(
            "2. Gạt bán S10 khi giá 0: công tắc về tắt, không gọi admin_real_model_save",
            (s10_chk2 is False) and len(saves2) == 0,
            (s10_chk2, saves2),
        )

        # 3. Gõ 12000 (chưa bấm Lưu) rồi gạt bán → hộp hỏi (Huỷ) → lưu giá 12000, S10 vẫn tắt, điền sẵn 15900/12000, mở khung giá riêng, chưa ghi settings
        st_u0 = settings_upd_count(sa)
        sa.page.fill('[data-rlmod="s10"] [data-k="price_day"]', "12000")
        toggle_active(sa, "s10", True)
        sa.page.wait_for_timeout(500)
        dlgs3 = [e for e in sa.errors if e.startswith("DIALOG: ")]
        dlg_msg3 = dlgs3[-1] if dlgs3 else ""
        st3 = sa.js("""() => ({
          active: document.querySelector('[data-rlmod="s10"] [data-k="active"]').checked,
          saves: window.__RL.saves,
          adm_s10: window.__RL.adm.models.find(x => x.id === 's10'),
          det_open: !!document.querySelector('#rla-dp-mp-det')?.open,
          mp_short: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="short"]')?.value,
          mp_long: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="long"]')?.value,
        })""")
        st_u3 = settings_upd_count(sa)
        T.ck(
            "3. Gõ 12000 rồi gạt bán (Huỷ): hỏi đúng 8.600 / 6.500 / 12.000, S10 vẫn tắt, lưu giá 12000, điền sẵn 15900 / 12000, mở khung giá riêng, chưa ghi settings",
            all(x in dlg_msg3 for x in ("8.600", "6.500", "12.000"))
            and st3["active"] is False
            and len(st3["saves"]) == 1 and st3["saves"][0] == {"id": "s10", "price_day": "12000"}
            and st3["adm_s10"]["price_day"] == 12000 and st3["adm_s10"]["active"] is False
            and st3["det_open"] is True
            and st3["mp_short"] == "15900" and st3["mp_long"] == "12000"
            and st_u3 == st_u0,
            (dlg_msg3, st3, st_u0, st_u3),
        )

        # 4. Bấm #rla-dp-save → lưu model_prices {s10:{short:15900,long:12000}} và giữ khoá khác
        sa.page.click("#rla-dp-save")
        sa.page.wait_for_timeout(500)
        st_saved4 = sa.js("() => window.__FAKE.db.settings[0].data")
        dp4 = st_saved4.get("real_day_price") or {}
        T.ck(
            "4. Bấm Lưu khung giá theo ngày: lưu đúng model_prices {s10:{short:15900,long:12000}} và giữ nguyên các khoá khác",
            dp4.get("model_prices") == {"s10": {"short": 15900, "long": 12000}}
            and dp4.get("on") is True
            and dp4.get("split_days") == 10
            and dp4.get("price_short") == 8600
            and dp4.get("price_long") == 6500
            and dp4.get("rules") == CFG_REAL["rules"]
            and dp4.get("tiers") == TIERS_REAL
            and dp4.get("chips") == CFG_REAL["chips"]
            and dp4.get("custom") is True
            and st_saved4.get("real_keep_other") == "giu-nguyen-144"
            and st_saved4.get("real_day_price_v") == 107,
            st_saved4,
        )

        # 5. Gạt bán lại → không hỏi nữa, active true, hết cảnh báo, chữ xanh mới
        dlg_n5 = len([e for e in sa.errors if e.startswith("DIALOG: ")])
        saves_n5 = sa.js("() => window.__RL.saves.length")
        toggle_active(sa, "s10", True)
        sa.page.wait_for_timeout(500)
        dlg_n5_after = len([e for e in sa.errors if e.startswith("DIALOG: ")])
        st5 = sa.js("""() => ({
          last_save: window.__RL.saves[window.__RL.saves.length - 1],
          saves_len: window.__RL.saves.length,
          trap: !!document.querySelector('[data-rlmod="s10"] [data-dptrap]'),
          txt: document.querySelector('[data-rlmod="s10"]')?.innerText.replace(/\\s+/g, ' ').trim() || '',
        })""")
        T.ck(
            "5. Gạt bán lại sau khi có giá riêng: không hỏi nữa, gọi active true, hết cảnh báo, hiện 'Dưới 10n: 15.900đ · Từ 10n: 12.000đ'",
            dlg_n5_after == dlg_n5
            and st5["saves_len"] == saves_n5 + 1
            and st5["last_save"].get("id") == "s10" and st5["last_save"].get("active") is True
            and (not st5["trap"])
            and ("Dưới 10n: 15.900đ · Từ 10n: 12.000đ" in st5["txt"]),
            (dlg_n5, dlg_n5_after, st5),
        )

        # 6. S10 giá 12000 đang bán nhưng model_prices {} → hiện [data-dptrap="s10"] có 'giá chung'; bấm [data-dpown="s10"] điền 15900/12000 & không ghi settings
        sa.js("""async () => {
          window.__FAKE.db.settings[0].data.real_day_price.model_prices = {};
          SITE.real_day_price.model_prices = {};
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        trap6_txt = sa.txt('[data-dptrap="s10"]') or ""
        save_shot(sa, "1-bang-mau-canh-bao-1366.png")
        st_u6_before = settings_upd_count(sa)
        sa.page.click('[data-dpown="s10"]')
        sa.page.wait_for_timeout(200)
        st6 = sa.js("""() => ({
          det_open: !!document.querySelector('#rla-dp-mp-det')?.open,
          mp_short: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="short"]')?.value,
          mp_long: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="long"]')?.value,
        })""")
        st_u6_after = settings_upd_count(sa)
        T.ck(
            "6. S10 giá 12000 đang bán nhưng model_prices {}: hiện cảnh báo 'giá chung', bấm Đặt giá riêng điền 15900 / 12000 & không ghi settings",
            ("giá chung" in trap6_txt)
            and st6["det_open"] is True
            and st6["mp_short"] == "15900" and st6["mp_long"] == "12000"
            and st_u6_after == st_u6_before,
            (trap6_txt, st6, st_u6_before, st_u6_after),
        )

        # 7. Chỉ có giá riêng từ mốc (long 12000, short trống) → cảnh báo 'rẻ hơn'
        sa.js("""async () => {
          const mp = { s10: { short: 0, long: 12000 } };
          window.__FAKE.db.settings[0].data.real_day_price.model_prices = mp;
          SITE.real_day_price.model_prices = mp;
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        trap7_txt = sa.txt('[data-dptrap="s10"]') or ""
        T.ck(
            "7. Chỉ có giá riêng từ mốc (long 12000, short trống): hiện cảnh báo 'rẻ hơn'",
            "rẻ hơn" in trap7_txt,
            trap7_txt,
        )

        # 8. confirm trả OK → bật bán theo giá chung, RPC có active true và price_day
        sa.js("""async () => {
          window.__FAKE.db.settings[0].data.real_day_price.model_prices = {};
          SITE.real_day_price.model_prices = {};
          const m = window.__RL.adm.models.find(x => x.id === 's10');
          m.active = false;
          m.price_day = 0;
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        saves_n8 = sa.js("() => window.__RL.saves.length")
        sa.js("() => { window.__origConfirm = window.confirm; window.__okConfirm = []; window.confirm = (m) => { window.__okConfirm.push(m); return true; }; }")
        sa.page.fill('[data-rlmod="s10"] [data-k="price_day"]', "12000")
        toggle_active(sa, "s10", True)
        sa.page.wait_for_timeout(500)
        st8 = sa.js("""() => {
          window.confirm = window.__origConfirm;
          return {
            asked: window.__okConfirm,
            saves_len: window.__RL.saves.length,
            last_save: window.__RL.saves[window.__RL.saves.length - 1],
            active: document.querySelector('[data-rlmod="s10"] [data-k="active"]')?.checked,
          };
        }""")
        T.ck(
            "8. confirm trả OK: bật bán theo giá chung, RPC có active true và price_day 12000",
            len(st8["asked"]) == 1
            and st8["saves_len"] == saves_n8 + 1
            and st8["last_save"] == {"id": "s10", "active": True, "price_day": "12000"}
            and st8["active"] is True,
            st8,
        )

        # 9. Tắt 'Tính giá theo số ngày' (on false): không có cảnh báo nào, câu đầu bảng là câu cũ
        sa.page.locator("#rla-dp-on").evaluate("el => { el.checked = false; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        sa.page.wait_for_timeout(500)
        st9 = sa.js("""() => {
          const traps = document.querySelectorAll('[data-dptrap]').length;
          const h3 = [...document.querySelectorAll('#rl-sec-cfg h3')].find(h => h.textContent.includes('Mẫu máy'));
          const intro = h3 && h3.nextElementSibling ? h3.nextElementSibling.innerText.replace(/\\s+/g, ' ').trim() : '';
          return { traps, intro };
        }""")
        T.ck(
            "9. Tắt 'Tính giá theo số ngày' (on false): không còn cảnh báo nào và câu đầu bảng là câu cũ",
            st9["traps"] == 0
            and ("Khách thuê N ngày = giá / ngày × N (gia hạn cũng vậy)." in st9["intro"])
            and ("Đang bật 📅 Giá theo số ngày" not in st9["intro"]),
            st9,
        )

        # 10. Thêm mẫu: trùng 'Galaxy S10' không gọi RPC; 'Galaxy S7' -> 's7'; 'Galaxy Note 10' -> 'galaxy-note-10'
        saves_n10 = sa.js("() => window.__RL.saves.length")
        sa.page.fill("#rla-nm", "Galaxy S10")
        sa.page.click("#rla-add")
        sa.page.wait_for_timeout(250)
        after_dup = sa.js("() => window.__RL.saves.length")

        sa.page.fill("#rla-nm", "Galaxy S7")
        sa.page.click("#rla-add")
        sa.page.wait_for_timeout(450)
        save_s7 = sa.js("() => window.__RL.saves[window.__RL.saves.length - 1]")

        sa.page.fill("#rla-nm", "Galaxy Note 10")
        sa.page.click("#rla-add")
        sa.page.wait_for_timeout(450)
        save_note = sa.js("() => window.__RL.saves[window.__RL.saves.length - 1]")
        T.ck(
            "10. Thêm mẫu: trùng 'Galaxy S10' không gọi RPC; 'Galaxy S7' nhận id 's7'; 'Galaxy Note 10' nhận id 'galaxy-note-10'",
            after_dup == saves_n10
            and save_s7.get("id") == "s7"
            and save_note.get("id") == "galaxy-note-10",
            (saves_n10, after_dup, save_s7, save_note),
        )

        # 11. Tính tiền không đổi: REALSHOP._dp.price
        cfg_mp = copy.deepcopy(CFG_REAL)
        cfg_mp["model_prices"] = {"s10": {"short": 15900, "long": 12000}}
        res11 = sa.js("""(cfg) => {
          const c = REALSHOP._dp.norm(cfg, 90);
          const s9 = { id: 's9', price_day: 6500 };
          const s10 = { id: 's10', price_day: 12000 };
          return {
            s9: [1, 7, 10, 30].map(d => REALSHOP._dp.price(s9, d, c).total),
            s10: [1, 7, 10, 30].map(d => REALSHOP._dp.price(s10, d, c).total),
          };
        }""", cfg_mp)
        T.ck(
            "11. Công thức tính tiền không đổi: s9 (20k/60.2k/65k/185.2k) & s10 giá riêng 15900/12000 (20k/111.3k/120k/342k)",
            res11 == {"s9": [20000, 60200, 65000, 185200], "s10": [20000, 111300, 120000, 342000]},
            res11,
        )

        # 12. Cỡ điện thoại 390px: khối cảnh báo không làm trang tràn ngang
        sa.js("""async () => {
          window.__FAKE.db.settings[0].data.real_day_price.on = true;
          window.__FAKE.db.settings[0].data.real_day_price.model_prices = {};
          SITE.real_day_price.on = true;
          SITE.real_day_price.model_prices = {};
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        sa.page.set_viewport_size({"width": 390, "height": 844})
        sa.page.wait_for_timeout(250)
        st12 = sa.js("""() => ({
          has_trap: !!document.querySelector('[data-dptrap="s10"]'),
          scrollW: document.documentElement.scrollWidth,
          innerW: window.innerWidth,
        })""")
        save_shot(sa, "2-bang-mau-canh-bao-390.png", trap_page=True)
        T.ck(
            "12. Cỡ điện thoại 390px: khối cảnh báo hiển thị và không làm trang tràn ngang (scrollWidth <= innerWidth)",
            st12["has_trap"] and st12["scrollW"] <= st12["innerW"],
            st12,
        )

        # Khôi phục viewport desktop cho các ca bổ sung
        sa.page.set_viewport_size({"width": 1366, "height": 960})
        sa.page.wait_for_timeout(150)

        # 13. Giá riêng {s10:{short:15900,long:12000}}, S10 price_day 14000 đang bán: hiện cảnh báo 'giá riêng' & '14.000', bấm nút điền 18600 / 14000, không ghi settings
        sa.js("""async () => {
          const mp = { s10: { short: 15900, long: 12000 } };
          window.__FAKE.db.settings[0].data.real_day_price.model_prices = mp;
          SITE.real_day_price.model_prices = mp;
          const m = window.__RL.adm.models.find(x => x.id === 's10');
          m.active = true;
          m.price_day = 14000;
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        trap13_txt = sa.txt('[data-dptrap="s10"]') or ""
        btn13_txt = sa.txt('[data-dpown="s10"]') or ""
        st_u13_before = settings_upd_count(sa)
        sa.page.click('[data-dpown="s10"]')
        sa.page.wait_for_timeout(200)
        st13 = sa.js("""() => ({
          det_open: !!document.querySelector('#rla-dp-mp-det')?.open,
          mp_short: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="short"]')?.value,
          mp_long: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="long"]')?.value,
        })""")
        st_u13_after = settings_upd_count(sa)
        T.ck(
            "13. Giá riêng 15900/12000 nhưng S10 price_day 14000 đang bán: hiện cảnh báo 'giá riêng' & '14.000', bấm Sửa giá riêng điền 18600 / 14000 & không ghi settings",
            ("giá riêng" in trap13_txt) and ("14.000" in trap13_txt) and ("Sửa giá riêng" in btn13_txt)
            and st13["det_open"] is True
            and st13["mp_short"] == "18600" and st13["mp_long"] == "14000"
            and st_u13_after == st_u13_before,
            (trap13_txt, btn13_txt, st13, st_u13_before, st_u13_after),
        )

        # 14. Giá riêng {short:15900,long:12000}, price_day 12000: không có cảnh báo
        sa.js("""async () => {
          const m = window.__RL.adm.models.find(x => x.id === 's10');
          m.price_day = 12000;
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        trap14 = sa.js('() => !!document.querySelector(\'[data-dptrap="s10"]\')')
        T.ck(
            "14. Giá riêng 15900/12000 và price_day 12000: không có cảnh báo",
            trap14 is False,
            trap14,
        )

        # 15. Đang có giá riêng, S10 tắt, price_day 14000, gạt bán và bấm Huỷ: câu hỏi có 'giá riêng', S10 vẫn tắt, 2 ô thành 18600 / 14000
        sa.js("""async () => {
          const m = window.__RL.adm.models.find(x => x.id === 's10');
          m.active = false;
          m.price_day = 14000;
          await REALSHOP.admLoad();
        }""")
        sa.page.wait_for_timeout(450)
        dlg_n15 = len([e for e in sa.errors if e.startswith("DIALOG: ")])
        toggle_active(sa, "s10", True)
        sa.page.wait_for_timeout(500)
        dlgs15 = [e for e in sa.errors if e.startswith("DIALOG: ")]
        dlg_msg15 = dlgs15[-1] if len(dlgs15) > dlg_n15 else ""
        st15 = sa.js("""() => ({
          active: document.querySelector('[data-rlmod="s10"] [data-k="active"]')?.checked,
          adm_active: window.__RL.adm.models.find(x => x.id === 's10')?.active,
          det_open: !!document.querySelector('#rla-dp-mp-det')?.open,
          mp_short: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="short"]')?.value,
          mp_long: document.querySelector('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="long"]')?.value,
        })""")
        T.ck(
            "15. Đang có giá riêng, S10 tắt, price_day 14000, gạt bán & bấm Huỷ: câu hỏi có 'giá riêng', S10 vẫn tắt, 2 ô thành 18600 / 14000",
            ("giá riêng" in dlg_msg15)
            and st15["active"] is False and st15["adm_active"] is False
            and st15["det_open"] is True
            and st15["mp_short"] == "18600" and st15["mp_long"] == "14000",
            (dlg_msg15, st15),
        )

        # 16. Thêm mẫu 'Galaxy Tab S7' -> id 'galaxy-tab-s7'; 'Samsung Galaxy S9+' -> không gọi RPC vì đã có s9
        saves_n16 = sa.js("() => window.__RL.saves.length")
        sa.page.fill("#rla-nm", "Galaxy Tab S7")
        sa.page.click("#rla-add")
        sa.page.wait_for_timeout(450)
        saves_after_tab = sa.js("() => window.__RL.saves.length")
        save_tab = sa.js("() => window.__RL.saves[window.__RL.saves.length - 1]")

        sa.page.fill("#rla-nm", "Samsung Galaxy S9+")
        sa.page.click("#rla-add")
        sa.page.wait_for_timeout(250)
        saves_after_s9p = sa.js("() => window.__RL.saves.length")
        T.ck(
            "16. Thêm mẫu: 'Galaxy Tab S7' nhận id 'galaxy-tab-s7'; 'Samsung Galaxy S9+' không gọi RPC vì đã có s9",
            saves_after_tab == saves_n16 + 1
            and save_tab.get("id") == "galaxy-tab-s7"
            and saves_after_s9p == saves_after_tab,
            (saves_n16, saves_after_tab, save_tab, saves_after_s9p),
        )

        # 17. Không có lỗi JS (bỏ các dòng 'DIALOG: ')
        js_errs = [e for e in sa.errors if not e.startswith("DIALOG: ")]
        T.ck("17. Không có lỗi JS trong suốt quá trình kiểm thử", not js_errs, js_errs)

        sa.ctx.close()
        br.close()

    print(f"\n=== KẾT QUẢ: {T.OK} đạt · {T.FAIL} lỗi ===")
    if SHOTS:
        print(f"Ảnh chụp tại: {SHOTS}")
    sys.exit(0 if T.FAIL == 0 else 1)


if __name__ == "__main__":
    main()
