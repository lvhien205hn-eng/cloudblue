# -*- coding: utf-8 -*-
"""15/12h + 15/12r3 · #195/#196/#197 — Kiểm thử hệ thống CHẶN Mạng xã hội · Trung tâm mua sắm · Game cờ bạc:
  1. cbblock.py: chặn đủ 3 nhóm (MXH, mua sắm/TMĐT, cờ bạc/cá cược) theo gói, tên miền, URL (kể cả link CH Play), tên file & nội dung XAPK/APK
  2. Bảo vệ tuyệt đối game hợp lệ & hệ thống (Roblox, Garena, VNG, MiHoYo, Supercell, CH Play, Chrome, Termux, CloudBlue, Magisk) — 0 chặn nhầm
  3. enforce_device(): chạy sạch trên cả máy ĐÃ root (gỡ app mọi user/clone + xoá APK Download + /system/etc/hosts bind-mount + chcon SELinux + gỡ khi tắt)
     lẫn máy CHƯA root (vẫn gỡ app + xoá APK cấm không lỗi)
  4. Tích hợp đầy đủ vào cả Cloud Phone (cpapi, cloudphoned, phonectl, sua-tat-ca — giữ tách biệt 100% khỏi máy thật)
     và Cloud Thật (real_api, real_daemon, realphone cbguard, sua-may-that) + giao diện Web Admin (index.html)
"""
import importlib.util
import json
import os
import re
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import cbblock as cb
import realphone as rp

FAIL = 0
def ck(name, cond, detail=""):
    global FAIL
    if cond:
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


print("== 1. Kiểm tra danh sách chặn 3 nhóm & bảo vệ tuyệt đối game hợp lệ ==")
social_pkgs = [
    "com.facebook.katana", "com.facebook.orca", "com.facebook.lite",
    "com.instagram.android", "com.instagram.barcelona",
    "com.zhiliaoapp.musically", "com.ss.android.ugc.trill", "com.ss.android.ugc.aweme",
    "com.twitter.android", "com.zing.zalo", "org.telegram.messenger", "com.whatsapp",
    "com.snapchat.android", "com.reddit.frontpage", "com.pinterest", "com.linkedin.android",
]
ck("1a. Chặn toàn bộ gói Mạng xã hội (FB/Messenger/IG/Threads/TikTok/X/Zalo/Telegram/WhatsApp...)",
   all(cb.check_package(p)[0] and cb.check_package(p)[1] == "social" for p in social_pkgs),
   [(p, cb.check_package(p)) for p in social_pkgs if not cb.check_package(p)[0]])

shop_pkgs = [
    "com.shopee.vn", "com.shopee.lite", "com.shopeepay.vn", "com.lazada.android",
    "vn.tiki.app.tikiandroid", "com.sendo", "com.einnovation.temu", "com.zzkko",
    "com.alibaba.aliexpresshd", "com.taobao.taobao", "com.amazon.mShop.android.shopping",
    "com.mwg.tgdd", "vn.chotot.activity", "com.tiktok.shop.seller",
]
ck("1b. Chặn toàn bộ gói Trung tâm mua sắm / TMĐT (Shopee/Lazada/Tiki/Sendo/Temu/Shein/AliExpress...)",
   all(cb.check_package(p)[0] and cb.check_package(p)[1] == "shop" for p in shop_pkgs),
   [(p, cb.check_package(p)) for p in shop_pkgs if not cb.check_package(p)[0]])

gambling_pkgs = [
    "com.sunwin.game", "com.go88.club", "vn.hitclub.pro", "com.789club.vip",
    "com.taixiu.md5", "com.nohu.doithuong", "com.xocdia.online", "com.kubet.mobile",
    "com.jun88.app", "com.gamebai.doi", "com.bet365.bet365", "com.bancah5.vip",
]
ck("1c. Chặn toàn bộ gói Game cờ bạc / cá cược / đổi thưởng",
   all(cb.check_package(p)[0] and cb.check_package(p)[1] == "gambling" for p in gambling_pkgs),
   [(p, cb.check_package(p)) for p in gambling_pkgs if not cb.check_package(p)[0]])

safe_pkgs = [
    "android", "com.android.vending", "com.android.chrome", "com.google.android.gms",
    "com.google.android.youtube", "vn.cloudblue.launcher", "com.topjohnwu.magisk",
    "com.termux", "bin.mt.plus", "ru.zdevs.zarchiver",
    "com.roblox.client", "com.garena.game.kgvn", "com.dts.freefireth",
    "com.vng.pubgmobile", "com.tencent.ig", "com.miHoYo.GenshinImpact",
    "com.supercell.clashofclans", "com.king.candycrushsaga", "com.playrix.gardenscapes",
    "com.mojang.minecraftpe", "com.mobile.legends", "com.riotgames.league.wildrift",
]
ck("1d. 0 chặn nhầm hệ thống, CH Play, Chrome, CloudBlue, Magisk & các game hợp lệ",
   all(not cb.check_package(p)[0] for p in safe_pkgs),
   [(p, cb.check_package(p)) for p in safe_pkgs if cb.check_package(p)[0]])

bad_urls = [
    ("https://www.facebook.com/login", "social"),
    ("https://m.tiktok.com/@abc", "social"),
    ("https://instagram.com/explore", "social"),
    ("https://shopee.vn/flash_sale", "shop"),
    ("https://www.lazada.vn/products/abc", "shop"),
    ("https://tiki.vn/", "shop"),
    ("https://sunwin.vip/tai-game", "gambling"),
    ("https://go88.club/", "gambling"),
    ("https://kubet.com/", "gambling"),
    ("https://play.google.com/store/apps/details?id=com.facebook.katana", "social"),
    ("https://play.google.com/store/apps/details?id=com.shopee.vn", "shop"),
    ("https://dl.example.com/files/Sunwin_v2.apk", "gambling"),
]
ck("1e. check_url() chặn đúng web MXH, mua sắm, cờ bạc, link CH Play & link tải APK cấm",
   all(cb.check_url(u)[0] and cb.check_url(u)[1] == c for u, c in bad_urls),
   [(u, cb.check_url(u)) for u, c in bad_urls if cb.check_url(u)[:2] != (True, c)])

safe_urls = [
    "https://play.google.com/store/apps/details?id=com.roblox.client",
    "https://www.roblox.com/home",
    "https://cloudblue.vn/",
    "https://www.google.com/search?q=roblox",
]
ck("1f. check_url() cho phép Google, Roblox, CH Play tải game hợp lệ & CloudBlue",
   all(not cb.check_url(u)[0] for u in safe_urls),
   [(u, cb.check_url(u)) for u in safe_urls if cb.check_url(u)[0]])


print("\n== 2. Soi gói XAPK/APK đổi tên & tuỳ chỉnh chính sách Admin ==")
with tempfile.TemporaryDirectory() as td:
    bad_xapk = os.path.join(td, "normal_game_123.xapk")
    with zipfile.ZipFile(bad_xapk, "w") as z:
        z.writestr("manifest.json", json.dumps({"package_name": "com.shopee.vn", "name": "Shopee"}))
    blk, cat, rsn, pk = cb.inspect_apk_file(bad_xapk, "normal_game_123.xapk")
    ck("2a. inspect_apk_file() bắt gọn XAPK đổi tên chứa com.shopee.vn", blk and cat == "shop" and pk == "com.shopee.vn", (blk, cat, pk))

    good_xapk = os.path.join(td, "roblox_latest.xapk")
    with zipfile.ZipFile(good_xapk, "w") as z:
        z.writestr("manifest.json", json.dumps({"package_name": "com.roblox.client", "name": "Roblox"}))
    blk2, _c2, _r2, pk2 = cb.inspect_apk_file(good_xapk, "roblox_latest.xapk")
    ck("2b. inspect_apk_file() cho phép XAPK Roblox", (not blk2) and pk2 == "com.roblox.client", (blk2, pk2))

pol_off = cb.normalize_policy({"on": False})
ck("2c. Tắt chính sách (on=False) → không chặn", not cb.check_package("com.facebook.katana", pol_off)[0])
pol_custom = cb.normalize_policy({"social": False, "extra_pkgs": ["com.bad.scam"], "allow_pkgs": ["com.shopee.vn"]})
ck("2d. Tắt riêng social + thêm extra_pkgs + ngoại lệ allow_pkgs hoạt động chính xác",
   (not cb.check_package("com.facebook.katana", pol_custom)[0])
   and cb.check_package("com.bad.scam", pol_custom)[0]
   and (not cb.check_package("com.shopee.vn", pol_custom)[0]))

htxt, hhash, hcnt = cb.build_hosts_text()
ck("2e. build_hosts_text() sinh file hosts hợp lệ giữ localhost & chặn FB/TikTok/IG/Shopee/Lazada/Sunwin",
   hcnt >= 500
   and "127.0.0.1 localhost" in htxt
   and "0.0.0.0 facebook.com" in htxt
   and "0.0.0.0 tiktok.com" in htxt
   and "0.0.0.0 instagram.com" in htxt
   and "0.0.0.0 shopee.vn" in htxt
   and "0.0.0.0 lazada.vn" in htxt
   and "0.0.0.0 sunwin.com" in htxt
   and "roblox.com" not in htxt
   and "play.google.com" not in htxt, f"hcnt={hcnt}")


print("\n== 3. Mô phỏng enforce_device() trên máy ĐÃ root & CHƯA root ==")
class FakeAndroid:
    def __init__(self, rooted=True):
        self.rooted = rooted
        self.pkgs = {"com.roblox.client", "com.facebook.katana", "com.shopee.vn", "com.sunwin.game", "com.android.vending"}
        self.dls = {"Roblox.apk", "TikTok_v35.apk", "Go88_vip.apk"}
        self.hosts_head = "127.0.0.1 localhost"
        self.cmds = []
        self.guard_pushed = False
        self.unmounted = False

    def sh(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if "pm list packages -e" in cmd:
            return 0, "\n".join(f"package:{p}" for p in sorted(self.pkgs))
        if "am force-stop" in cmd:
            for p in list(self.pkgs):
                if f"am force-stop {p}" in cmd:
                    self.pkgs.discard(p)
            return 0, ""
        if "ls -1 /sdcard/Download" in cmd:
            return 0, "\n".join(sorted(self.dls))
        if "rm -f /sdcard/Download/" in cmd:
            for f in list(self.dls):
                if f in cmd:
                    self.dls.discard(f)
            return 0, ""
        if "head -n 1 /data/local/tmp/cb_block_pkgs" in cmd:
            return 0, ""
        if "cb_block_pkgs.tmp" in cmd:
            self.guard_pushed = True
            return 0, ""
        if "head -n 1 /system/etc/hosts" in cmd and "mount -o bind" not in cmd:
            return 0, self.hosts_head
        if cmd.startswith("id 2>/dev/null"):
            return 0, ("uid=0(root)\nuid=0(root)" if self.rooted else "uid=2000(shell)")
        if "mount -o bind /data/local/tmp/cb_hosts /system/etc/hosts" in cmd:
            if not self.rooted:
                return 1, "denied"
            self.hosts_head = f"# cb-block-hash:{hhash} ver:{cb.CBBLOCK_VER}"
            return 0, self.hosts_head
        if "umount /system/etc/hosts" in cmd:
            self.unmounted = True
            self.hosts_head = "127.0.0.1 localhost"
            return 0, ""
        return 0, ""

dev_r = FakeAndroid(rooted=True)
r1 = cb.enforce_device(dev_r.sh, push_guard_list=True)
ck("3a. Máy ĐÃ root: gỡ đúng 3 app cấm, giữ Roblox & CH Play, xoá 2 APK cấm, gắn /system/etc/hosts + cb_block_pkgs",
   set(r1["removed"]) == {"com.facebook.katana", "com.shopee.vn", "com.sunwin.game"}
   and dev_r.pkgs == {"com.roblox.client", "com.android.vending"}
   and set(r1["dl_removed"]) == {"TikTok_v35.apk", "Go88_vip.apk"}
   and dev_r.dls == {"Roblox.apk"}
   and r1["hosts_ok"] is True
   and dev_r.guard_pushed is True, (r1, dev_r.pkgs, dev_r.dls))

r2 = cb.enforce_device(dev_r.sh, push_guard_list=False)
ck("3b. Lượt thứ 2 khớp hash /system/etc/hosts → bỏ qua ghi lại (hosts_skipped=True)",
   r2["hosts_ok"] is True and r2["hosts_skipped"] is True and not r2["removed"], r2)

r3 = cb.enforce_device(dev_r.sh, {"on": False})
ck("3c. Tắt chính sách (on=False) → tự gỡ bind-mount /system/etc/hosts", dev_r.unmounted is True)

dev_nr = FakeAndroid(rooted=False)
r_nr = cb.enforce_device(dev_nr.sh, push_guard_list=True)
ck("3d. Máy CHƯA root (Box P30 chưa root): vẫn gỡ đủ 3 app cấm & 2 APK cấm mà không lỗi",
   set(r_nr["removed"]) == {"com.facebook.katana", "com.shopee.vn", "com.sunwin.game"}
   and dev_nr.pkgs == {"com.roblox.client", "com.android.vending"}
   and dev_nr.dls == {"Roblox.apk"}
   and r_nr["hosts_ok"] is False and r_nr["err"] == "", r_nr)


print("\n== 4. Kiểm tra tích hợp Cloud Phone, Cloud Thật & Web Admin ==")
cp_src = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
cpd_src = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
pc_src = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
sua_src = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
rd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
sm_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
idx_src = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()

ck("4a. Cloud Phone (cpapi/cloudphoned/phonectl/sua-tat-ca) tích hợp cbblock & giữ sạch tách biệt máy thật",
   "def _block_check_apk(" in cp_src
   and "def _bg_block(" in cpd_src
   and "def cmd_block(" in pc_src
   and '("windows/cbblock.py", "cbblock.py"' in sua_src
   and '("windows/realphone.py"' not in sua_src)

ck("4b. Cloud Thật (real_api/real_daemon/realphone/sua-may-that) tích hợp cbblock + cbguard enforce_block",
   "def _block_check_apk(" in ra_src
   and "def _real_block_sweep(" in rd_src
   and "enforce_block()" in rp.guard_script()
   and '("windows/cbblock.py", "cbblock.py"' in sm_src)

ck("4c. Web Admin index.html có bảng công tắc 🚫 Chặn MXH · Mua sắm · Game cờ bạc (settings.data.app_block)",
   'id="nmg-blk-on"' in idx_src
   and 'id="nmg-blk-social"' in idx_src
   and 'id="nmg-blk-shop"' in idx_src
   and 'id="nmg-blk-gambling"' in idx_src
   and "function nmgSaveBlock(" in idx_src
   and "app_block" in idx_src)

print(f"\nTổng kết 15/12h+15/12r3: {'ĐẠT HẾT' if FAIL == 0 else f'{FAIL} LỖI'}")
sys.exit(0 if FAIL == 0 else 1)
