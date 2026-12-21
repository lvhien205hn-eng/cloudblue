# -*- coding: utf-8 -*-
# cb-gen: 2026122107 — SỐ ĐỜI của file (chỉ tăng).
"""
17/12r1 · C1 · realphone/real_block.py — Chặn ứng dụng trên MÁY THẬT (CHỈ máy thật, KHÔNG dùng cho Cloud Phone).

Tái sử dụng danh sách & trình soi AXML từ nhánh cbblock (chỉ phần máy thật), đọc cấu hình
`settings.data.real_block`:
  {
    "on": true,
    "mode": "all",
    "devices": [],
    "cats": {"shop": true, "social": true, "gamble": true},
    "extra": [],
    "allow": [],
    "dns": ""
  }
Chưa đặt trong settings.data → mặc định BẬT cả 3 nhóm (shop, social, gamble), áp cho tất cả máy (`mode="all"`).
KHÔNG BAO GIỜ gỡ app — chỉ tạm khoá (`pm suspend --user 0`, dự phòng `pm disable-user --user 0`) và ghi sổ `logs/real-block-state.json` để tự mở lại khi tắt / bỏ chọn / thêm vào allow.
Tuyệt đối không đụng KEEP_VISIBLE / NEVER_TOUCH / CloudBlue Home / CH Play / Chrome / bộ cài APK.
"""

import io
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import zipfile

REAL_BLOCK_VER = "17/12r4"
REAL_KEEP_FIX_VER = "17.12r2"

# ---------------------------------------------------------------------------
# 1. Danh sách bảo vệ tuyệt đối (KHÔNG BAO GIỜ chặn / gỡ)
# ---------------------------------------------------------------------------

CORE_PROTECTED_PKGS = frozenset({
    "android",
    "com.android.systemui",
    "com.android.settings",
    "com.android.chrome",
    "com.android.vending",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.gsf.login",
    "com.google.android.webview",
    "com.android.webview",
    "com.google.android.apps.nbu.files",
    "com.aefyr.sai",
    "com.topjohnwu.magisk",
    "vn.cloudblue.launcher",
    "vn.cloudblue.realguard",
    "vn.cloudblue.gsfid",
    "com.blueroblox.helper",
    "com.sec.android.app.launcher",
    "com.android.launcher3",
    "com.google.android.apps.nexuslauncher",
    "com.android.packageinstaller",
    "com.google.android.packageinstaller",
    "com.samsung.android.packageinstaller",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.android.documentsui",
    "com.google.android.documentsui",
    "com.sec.android.app.myfiles",
    "com.android.externalstorage",
    "com.android.providers.downloads",
    "com.android.providers.downloads.ui",
    "com.android.intentresolver",
    "com.android.photopicker",
    "com.android.phone",
    "com.android.telecom",
    "com.android.server.telecom",
    "com.android.shell",
    "com.samsung.android.honeyboard",
    "com.android.inputmethod.latin",
    "com.sec.android.inputmethod",
    "com.roblox.client",
    "com.roblox.client.vnggames",
})

CORE_PROTECTED_PREFIXES = (
    "vn.cloudblue.",
    "shop.blueroblox.",
    "com.blueroblox.",
    "com.google.android.gms.",
    "com.google.android.gsf.",
    "com.google.android.trichromelibrary",
    "com.google.mainline.",
    "com.android.providers.",
    "com.samsung.android.providers.",
)


def _realphone_protected(pkg: str) -> bool:
    """Bảo vệ mọi gói thuộc KEEP_VISIBLE / NEVER_TOUCH của windows/realphone.py."""
    try:
        import realphone as _rp
        if _rp.is_never_touch(pkg) or pkg in getattr(_rp, "KEEP_VISIBLE", ()):
            return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------------------
# 2. Danh sách 3 nhóm chặn: shop · social · gamble
# ---------------------------------------------------------------------------

SHOP_PKGS = frozenset({
    # Shopee (VN + ĐNA + Quốc tế + Pay + Food + Seller)
    "com.shopee.vn",
    "com.shopee.sg",
    "com.shopee.my",
    "com.shopee.th",
    "com.shopee.id",
    "com.shopee.ph",
    "com.shopee.tw",
    "com.shopee.br",
    "com.shopee.mx",
    "com.shopee.co",
    "com.shopee.cl",
    "com.shopee.lite",
    "com.shopee.vn.lite",
    "com.shopee.id.lite",
    "com.shopee.ph.lite",
    "com.shopee.foody",
    "com.shopee.foody.vn",
    "com.shopeepay.vn",
    "com.shopeepay.id",
    "com.shopeepay.my",
    "com.shopeepay.th",
    "com.shopeepay.sg",
    "com.shopee.sz",
    "com.shopee.seller",
    "com.beeasy.shopee",
    # Lazada (mọi biến thể + Seller + Lite)
    "com.lazada.android",
    "com.lazada.android.lite",
    "com.lazada.seller",
    "com.lazada.logistics",
    "com.lazada.vn",
    "com.lazada.sg",
    "com.lazada.my",
    "com.lazada.th",
    "com.lazada.id",
    "com.lazada.ph",
    # Tiki, Sendo, Chợ Tốt, Thế Giới Di Động / Điện Máy Xanh / Bách Hoá Xanh
    "vn.tiki.app.tikiandroid",
    "vn.tiki.seller",
    "com.sendo",
    "vn.sendo.buyer",
    "vn.sendo.seller",
    "com.chotot.vn",
    "com.mwg.tgdd",
    "com.mwg.dmx",
    "com.mwg.bhx",
    "vn.com.bachhoaxanh",
    "com.fptshop.app",
    "vn.cellphones.app",
    "com.hasaki.vn",
    # TikTok Shop
    "com.tiktok.shop.seller",
    "com.tiktok.shop.seller.us",
    "com.ss.android.ugc.tiktok.shop",
    # Quốc tế: Temu, Shein, AliExpress, Alibaba, Taobao, Tmall, 1688, Pinduoduo, Amazon, eBay, Tokopedia, Bukalapak, Flipkart
    "com.einnovation.temu",
    "com.zzkko",
    "com.shein.app",
    "com.alibaba.aliexpresshd",
    "com.alibaba.aliexpress.itao",
    "com.alibaba.intl.android.apps.poseidon",
    "com.alibaba.wireless",
    "com.taobao.taobao",
    "com.taobao.litetao",
    "com.taobao.idlefish",
    "com.tmall.wireless",
    "com.xunmeng.pinduoduo",
    "com.jingdong.app.mall",
    "com.amazon.mShop.android.shopping",
    "com.amazon.windowshop",
    "com.amazon.sellermobile.android",
    "com.ebay.mobile",
    "com.contextlogic.wish",
    "com.tokopedia.tkpd",
    "com.bukalapak.android",
    "com.flipkart.android",
    "com.mercariapp.mercari",
    "com.coupang.mobile",
})

SHOP_PREFIXES = (
    "com.shopee.",
    "com.shopeepay.",
    "com.lazada.",
    "vn.tiki.",
    "vn.sendo.",
    "com.sendo.",
    "com.einnovation.temu",
    "com.zzkko",
    "com.shein.",
    "com.alibaba.aliexpress",
    "com.alibaba.wireless",
    "com.taobao.",
    "com.tmall.",
    "com.xunmeng.pinduoduo",
    "com.amazon.mshop",
    "com.ebay.",
    "com.tiktok.shop",
)

SOCIAL_PKGS = frozenset({
    # Facebook, Facebook Lite, Messenger, Business
    "com.facebook.katana",
    "com.facebook.lite",
    "com.facebook.orca",
    "com.facebook.mlite",
    "com.facebook.pages.app",
    "com.facebook.adsmanager",
    "com.facebook.work",
    "com.facebook.workchat",
    "com.facebook.creatorstudio",
    # Instagram & Threads
    "com.instagram.android",
    "com.instagram.lite",
    "com.instagram.barcelona",
    # TikTok (mọi bản: quốc tế, ĐNA, TQ Douyin, Lite, Now, Studio)
    "com.zhiliaoapp.musically",
    "com.zhiliaoapp.musically.go",
    "com.ss.android.ugc.trill",
    "com.ss.android.ugc.trill.go",
    "com.ss.android.ugc.aweme",
    "com.ss.android.ugc.aweme.lite",
    "com.ss.android.ugc.tik",
    "com.ss.android.ugc.tiktok.lite",
    "com.ss.android.ugc.now",
    "com.ss.android.ugc.studioapp",
    "com.tiktok.android",
    "com.tiktok.lite.go",
    # X / Twitter, Zalo, Telegram, WeChat, Line, Viber, WhatsApp, Snapchat, Reddit, Pinterest, Kwai, Bigo
    "com.twitter.android",
    "com.twitter.android.lite",
    "com.zing.zalo",
    "org.telegram.messenger",
    "org.telegram.messenger.web",
    "org.thunderdog.challegram",
    "com.tencent.mm",
    "jp.naver.line.android",
    "com.viber.voip",
    "com.whatsapp",
    "com.whatsapp.w4b",
    "com.snapchat.android",
    "com.reddit.frontpage",
    "com.pinterest",
    "com.kwai.video",
    "com.smile.gifmaker",
    "sg.bigo.live",
    "com.vkontakte.android",
    "com.sina.weibo",
    "com.xingin.xhs",
    "com.linkedin.android",
    "com.tumblr",
    "tv.twitch.android.app",
})

SOCIAL_PREFIXES = (
    "com.facebook.katana",
    "com.facebook.lite",
    "com.facebook.orca",
    "com.facebook.mlite",
    "com.facebook.pages",
    "com.facebook.adsmanager",
    "com.facebook.work",
    "com.facebook.creator",
    "com.instagram.",
    "com.zhiliaoapp.musically",
    "com.ss.android.ugc.trill",
    "com.ss.android.ugc.aweme",
    "com.ss.android.ugc.tik",
    "com.tiktok.",
    "com.twitter.",
    "com.zing.zalo",
    "org.telegram.",
)

GAMBLE_PKGS = frozenset({
    "com.bet365.android",
    "com.bet365.livecasino",
    "com.xbet.client",
    "org.xbet.client1",
    "org.xbet.client",
    "com.melbet.client",
    "com.mostbet.app",
    "com.parimatch.android",
    "com.stake.app",
    "com.w88.android",
    "com.fb88.app",
    "com.fun88.android",
    "com.m88.android",
    "com.kubet.app",
    "com.ku777.app",
    "com.go88.club",
    "com.sunwin.app",
    "com.sunwin.club",
    "com.hitclub.app",
    "com.rikvip.club",
    "com.b52.club",
    "com.iwin.club",
    "com.yo88.club",
    "com.gemwin.club",
    "com.manclub.app",
    "com.789club.app",
    "com.zowin.club",
    "com.twin68.app",
    "com.cf68.app",
    "com.kingfun.app",
    "com.nhatvip.app",
    "com.vip79.app",
    "com.socvip.app",
    "com.taixiu.online",
    "com.nohu.club",
    "com.xocdia.online",
    "com.baccarat.casino",
    "com.pokerstars.eu",
    "com.ggpoker.android",
    "com.zynga.livepoker",
    "com.productmadness.hovmobile",
    "com.huuuge.casino.slots",
    "com.playtika.slotomania",
    "com.playtika.caesarscasino",
    "com.gsn.android.casino",
    "com.bigfishgames.bigfishcasino",
    "com.superluckycasino.slots",
    "com.banca.online",
    "com.banca.doithuong",
})

_GAMBLE_KW_RE = re.compile(
    r"(?:^|[._\-\s])("
    r"casino|gambl(?:e|ing)?|slot(?:s|machine)?|jackpot|roulette|baccarat|blackjack|"
    r"poker|holdem|sportsbook|bookmaker|betting|parlay|loto|xoso|lode|vietlott|"
    r"taixiu|tai[\-_]?xiu|xocdia|xoc[\-_]?dia|nohu|no[\-_]?hu|banca|ban[\-_]?ca|"
    r"doithuong|doi[\-_]?thuong|baicao|tienlen|phom|maubinh|samloc|lieng|bau[\-_]?cua|baucua|"
    r"daga|da[\-_]?ga|cacuoc|ca[\-_]?cuoc|nhacai|nha[\-_]?cai|sicbo|dragontiger"
    r")(?:$|[._\-\s\d])",
    re.I,
)

_GAMBLE_BRAND_RE = re.compile(
    r"(?:^|[._\-\s])("
    r"kubet|ku777|ku11|ku88|thabet|go88|sunwin|hitclub|rikvip|b52club|iwin|yo88|gemwin|"
    r"manclub|789club|789bet|zowin|fa88|f8bet|hi88|shbet|jun88|new88|mb66|okvip|ae888|"
    r"sv388|w88|fb88|fun88|m88|bk8|188bet|12bet|dafabet|sbobet|bong88|viva88|suncity|"
    r"bet365|1xbet|melbet|mostbet|parimatch|bcgame|stake|roobet|betway|888casino|"
    r"vn88|qh88|mu88|ee88|sodo66|red88|five88|sin88|debet|zbet|oxbet|one88|may88|uk88|"
    r"twin68|cf68|iwin68|nhatvip|vip79|sonclub|x8club|top88|loc79|kingfun|socvip|nohu90|nohu52"
    r")(?:$|[._\-\s\d])",
    re.I,
)

_SHOP_KW_RE = re.compile(
    r"(?:^|[._\-\s])(shopee|shopeepay|shopeefood|lazada|tiki|sendo|temu|shein|"
    r"aliexpress|alibaba|taobao|tmall|pinduoduo|chotot|thegioididong|dienmayxanh|bachhoaxanh)(?:$|[._\-\s\d])",
    re.I,
)

_SOCIAL_KW_RE = re.compile(
    r"(?:^|[._\-\s])(facebook|fb[\-_]?lite|messenger|instagram|threads|tiktok|douyin|"
    r"musically|twitter|zalo|telegram|wechat|snapchat|reddit|kwai|bigo)(?:$|[._\-\s\d])",
    re.I,
)

# #241/#242: Nhóm công cụ ADB / Shizuku / AI agent trên máy thật
ADBTOOLS_PKGS = frozenset({
    "moe.shizuku.privileged.api",
    "com.draco.ladb",
    "in.sunilpaulmathew.ashell",
    "me.piebridge.brevent",
    "com.droidrun.portal",
})

ADBTOOLS_DIALOG_MSG = "CloudBlue chặn công cụ ADB/Shizuku trên máy thật để bảo vệ máy."

A11Y_MODES = ("block_all", "block_tools", "off")

DEFAULT_REAL_SEC = {
    "on": True,
    "adb_wifi": True,
    "tools": True,
    "a11y": "block_all",
    "a11y_allow": [],
}

CAT_LABEL = {
    "shop": "Mua sắm",
    "social": "Mạng xã hội",
    "gamble": "Cờ bạc",
    "custom": "Danh sách chặn riêng",
    "adbtools": "Công cụ ADB/Shizuku",
}

DEFAULT_REAL_BLOCK = {
    "on": True,
    "mode": "all",
    "devices": [],
    "cats": {"shop": True, "social": True, "gamble": True},
    "extra": [],
    "allow": [],
    "dns": "",
    "sec": dict(DEFAULT_REAL_SEC),
}

_DNS_HOST_RE = re.compile(
    r"^(?=.{3,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)
_PKG_SAFE_RE = re.compile(r"^[A-Za-z0-9_.-]{3,128}$")
_SERIAL_SAFE_RE = re.compile(r"^[A-Za-z0-9._:-]{2,64}$")
_STATE_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# 3. Chuẩn hoá cấu hình settings.data.real_block
# ---------------------------------------------------------------------------

def _clean_pkg_list(val) -> list:
    if isinstance(val, (list, tuple, set)):
        raw = [str(x).strip().lower() for x in val]
    elif isinstance(val, str):
        raw = [x.strip().lower() for x in re.split(r"[\s,;]+", val)]
    else:
        return []
    out, seen = [], set()
    for x in raw:
        if x and len(x) <= 128 and x not in seen:
            seen.add(x)
            out.append(x)
    return out[:500]


def _clean_device_list(val) -> list:
    """Chuẩn hoá danh sách serial máy thật được chọn (#211)."""
    if isinstance(val, (list, tuple, set)):
        raw = [str(x).strip() for x in val]
    elif isinstance(val, str):
        raw = [x.strip() for x in re.split(r"[\s,;]+", val)]
    else:
        return []
    out, seen = [], set()
    for x in raw:
        if x and _SERIAL_SAFE_RE.fullmatch(x) and x not in seen:
            seen.add(x)
            out.append(x)
    return out[:500]


def validate_dns_host(dns) -> str:
    """Kiểm tra tên miền Private DNS (DoT) hợp lệ; rỗng hoặc sai dạng → ''."""
    s = str(dns or "").strip().lower().strip(".")
    if not s:
        return ""
    if any(c in s for c in " \t\r\n;|&$`<>'\"\\/()"):
        return ""
    return s if _DNS_HOST_RE.fullmatch(s) else ""


def normalize_sec(raw=None) -> dict:
    """#241/#242: Chuẩn hoá settings.data.real_block.sec. Thiếu khoá dùng mặc định an toàn."""
    sec = {
        "on": True,
        "adb_wifi": True,
        "tools": True,
        "a11y": "block_all",
        "a11y_allow": [],
    }
    if raw is False:
        sec["on"] = False
        return sec
    if not isinstance(raw, dict):
        return sec
    if "on" in raw:
        sec["on"] = bool(raw["on"])
    if "adb_wifi" in raw:
        sec["adb_wifi"] = bool(raw["adb_wifi"])
    if "tools" in raw:
        sec["tools"] = bool(raw["tools"])
    if "a11y" in raw:
        mode = str(raw.get("a11y") or "").strip().lower()
        sec["a11y"] = mode if mode in A11Y_MODES else "block_all"
    if "a11y_allow" in raw:
        sec["a11y_allow"] = _clean_pkg_list(raw.get("a11y_allow"))
    return sec


def normalize_cfg(raw=None) -> dict:
    """Chuẩn hoá settings.data.real_block. Thiếu / None → BẬT MẶC ĐỊNH cả 3 nhóm, mode='all', kèm sec mặc định."""
    cfg = {
        "on": True,
        "mode": "all",
        "devices": [],
        "cats": {"shop": True, "social": True, "gamble": True},
        "extra": [],
        "allow": [],
        "dns": "",
        "sec": normalize_sec(None),
    }
    if raw is False:
        cfg["on"] = False
        return cfg
    if not isinstance(raw, dict):
        return cfg
    if "on" in raw:
        cfg["on"] = bool(raw["on"])
    if "mode" in raw:
        m = str(raw.get("mode") or "").strip().lower()
        cfg["mode"] = "pick" if m == "pick" else "all"
    if "devices" in raw:
        cfg["devices"] = _clean_device_list(raw.get("devices"))
    cats_in = raw.get("cats") if isinstance(raw.get("cats"), dict) else {}
    for k in ("shop", "social", "gamble"):
        if k in cats_in:
            cfg["cats"][k] = bool(cats_in[k])
        elif k in raw:
            cfg["cats"][k] = bool(raw[k])
    if "gamble" not in cats_in and "gamble" not in raw:
        if "gambling" in cats_in:
            cfg["cats"]["gamble"] = bool(cats_in["gambling"])
        elif "gambling" in raw:
            cfg["cats"]["gamble"] = bool(raw["gambling"])
    if "extra" in raw:
        cfg["extra"] = _clean_pkg_list(raw.get("extra"))
    elif "extra_pkgs" in raw:
        cfg["extra"] = _clean_pkg_list(raw.get("extra_pkgs"))
    if "allow" in raw:
        cfg["allow"] = _clean_pkg_list(raw.get("allow"))
    elif "allow_pkgs" in raw:
        cfg["allow"] = _clean_pkg_list(raw.get("allow_pkgs"))
    if "dns" in raw:
        cfg["dns"] = validate_dns_host(raw.get("dns"))
    if "sec" in raw:
        cfg["sec"] = normalize_sec(raw.get("sec"))
    return cfg


def applies_to_device(cfg, serial: str = "") -> bool:
    """Kiểm tra cấu hình chặn có áp dụng cho máy `serial` hay không (#211 mode='all'|'pick')."""
    p = normalize_cfg(cfg)
    if not p["on"]:
        return False
    if p["mode"] != "pick":
        return True
    sr = str(serial or "").strip()
    return bool(sr) and sr in p["devices"]


def block_msg(cat: str) -> str:
    if cat == "adbtools":
        return ADBTOOLS_DIALOG_MSG
    return f"Ứng dụng này bị chặn trên Máy thật (nhóm: {CAT_LABEL.get(cat, cat)})."


# ---------------------------------------------------------------------------
# 4. Kiểm tra package / tên file / URL / file APK
# ---------------------------------------------------------------------------

def _is_protected(pkg_l: str, allow_set: set) -> bool:
    if not pkg_l:
        return True
    if pkg_l in allow_set:
        return True
    for al in allow_set:
        if al.endswith(".") and pkg_l.startswith(al):
            return True
    if pkg_l in CORE_PROTECTED_PKGS:
        return True
    for pre in CORE_PROTECTED_PREFIXES:
        if pkg_l.startswith(pre):
            return True
    if _realphone_protected(pkg_l):
        return True
    return False


def _extract_baseline_set(baseline_pkgs) -> set:
    """Trích tập tên gói (chữ thường) từ baseline của máy (dict snapshot / list / set)."""
    if not baseline_pkgs:
        return set()
    if isinstance(baseline_pkgs, dict):
        items = []
        if "baseline" in baseline_pkgs and isinstance(baseline_pkgs["baseline"], dict):
            baseline_pkgs = baseline_pkgs["baseline"]
        for k in ("user_pkgs", "third"):
            v = baseline_pkgs.get(k)
            if isinstance(v, (list, tuple, set)):
                items.extend(v)
        return {str(x).strip().lower() for x in items if str(x).strip()}
    if isinstance(baseline_pkgs, (list, tuple, set, frozenset)):
        return {str(x).strip().lower() for x in baseline_pkgs if str(x).strip()}
    return set()


def load_baseline_pkgs(baseline_path: str, serial: str) -> set:
    """Đọc tập gói baseline của serial từ `logs/real-baseline.json`."""
    if not baseline_path or not serial:
        return set()
    try:
        with open(baseline_path, encoding="utf-8") as fh:
            data = json.load(fh)
        rec = data.get(str(serial)) if isinstance(data, dict) else None
        if isinstance(rec, dict):
            return _extract_baseline_set(rec.get("baseline") or rec)
    except (OSError, ValueError, TypeError):
        pass
    return set()


def check_package(pkg: str, cfg=None, baseline_pkgs=None, is_baseline: bool = False) -> tuple:
    """Kiểm tra tên gói Android → (blocked: bool, cat: str, msg: str).

    App thuộc baseline của máy (cài sẵn lúc prep / chủ shop cài) chỉ bị chặn khi khớp
    CHÍNH XÁC danh sách gói hoặc tiền tố (hoặc `extra` / `adbtools`), KHÔNG chặn theo từ khoá regex.
    Nhóm bảo mật `adbtools` áp ngay cả khi `cats` cũ tắt (`allow` của admin vẫn thắng).
    """
    p = normalize_cfg(cfg)
    pk = (pkg or "").strip().lower()
    if not pk:
        return False, "", ""
    allow = set(p["allow"])
    if _is_protected(pk, allow):
        return False, "", ""
    # 0. #241/#242: Nhóm bảo mật adbtools — áp cả khi cats cũ không bật (allow vẫn thắng ở trên)
    sec = p.get("sec") or DEFAULT_REAL_SEC
    if sec.get("on", True) and sec.get("tools", True) and pk in ADBTOOLS_PKGS:
        return True, "adbtools", ADBTOOLS_DIALOG_MSG
    if not p["on"]:
        return False, "", ""
    # 1. Danh sách chặn thêm của admin
    for ep in p["extra"]:
        if pk == ep or (ep.endswith(".") and pk.startswith(ep)) or pk.startswith(ep + "."):
            return True, "custom", block_msg("custom")
    cats = p["cats"]
    # 2. Khớp chính xác
    if cats["shop"] and pk in SHOP_PKGS:
        return True, "shop", block_msg("shop")
    if cats["social"] and pk in SOCIAL_PKGS:
        return True, "social", block_msg("social")
    if cats["gamble"] and pk in GAMBLE_PKGS:
        return True, "gamble", block_msg("gamble")
    # 3. Khớp tiền tố
    if cats["shop"] and any(pk.startswith(pre) for pre in SHOP_PREFIXES):
        return True, "shop", block_msg("shop")
    if cats["social"] and any(pk.startswith(pre) for pre in SOCIAL_PREFIXES):
        return True, "social", block_msg("social")
    # 4. Khớp từ khoá regex — BỎ QUA với app có trong baseline của máy
    in_baseline = bool(is_baseline) or (pk in _extract_baseline_set(baseline_pkgs))
    if in_baseline:
        return False, "", ""
    if cats["shop"] and _SHOP_KW_RE.search(pk):
        return True, "shop", block_msg("shop")
    if cats["social"] and _SOCIAL_KW_RE.search(pk):
        return True, "social", block_msg("social")
    if cats["gamble"] and (_GAMBLE_KW_RE.search(pk) or _GAMBLE_BRAND_RE.search(pk)):
        return True, "gamble", block_msg("gamble")
    return False, "", ""


def check_filename(filename: str, cfg=None) -> tuple:
    """Kiểm tra tên file APK/XAPK/APKS/APKM trước khi cài."""
    p = normalize_cfg(cfg)
    if not p["on"]:
        return False, "", ""
    fn = os.path.basename(filename or "").strip()
    if not fn:
        return False, "", ""
    stem = re.sub(r"\.(apk|xapk|apks|apkm)$", "", fn, flags=re.I)
    if re.fullmatch(r"[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+", stem):
        blk, cat, msg = check_package(stem, p)
        if blk:
            return True, cat, msg
    sl = stem.lower()
    for al in p["allow"]:
        if al and (al == sl or al in sl):
            return False, "", ""
    cats = p["cats"]
    if cats["shop"] and _SHOP_KW_RE.search(stem):
        return True, "shop", block_msg("shop")
    if cats["social"] and _SOCIAL_KW_RE.search(stem):
        return True, "social", block_msg("social")
    if cats["gamble"] and (_GAMBLE_KW_RE.search(stem) or _GAMBLE_BRAND_RE.search(stem)):
        return True, "gamble", block_msg("gamble")
    return False, "", ""


def check_url(url: str, cfg=None) -> tuple:
    """Kiểm tra URL tải APK / link Play Store trước khi tải."""
    p = normalize_cfg(cfg)
    if not p["on"]:
        return False, "", ""
    u = (url or "").strip()
    if not u:
        return False, "", ""
    try:
        pr = urllib.parse.urlparse(u)
    except Exception:
        return False, "", ""
    qs = urllib.parse.parse_qs(pr.query or "")
    for key in ("id", "pkg", "package", "app"):
        for val in qs.get(key, ()):
            blk, cat, msg = check_package(val, p)
            if blk:
                return True, cat, msg
    for seg in (pr.path or "").split("/"):
        if "." in seg and re.fullmatch(r"[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+", seg):
            blk, cat, msg = check_package(seg, p)
            if blk:
                return True, cat, msg
        if seg.lower().endswith((".apk", ".xapk", ".apks", ".apkm")):
            blk, cat, msg = check_filename(seg, p)
            if blk:
                return True, cat, msg
    return False, "", ""


def _parse_axml_package(data: bytes) -> str:
    """Đọc thuộc tính package từ AndroidManifest.xml nhị phân (AXML)."""
    try:
        strs, off = [], 8
        nlen = len(data)
        while off + 8 <= nlen:
            typ, hsz, sz = struct.unpack_from("<HHI", data, off)
            if sz < 8 or off + sz > nlen:
                break
            if typ == 0x0001:
                cnt, _, flags, sstart = struct.unpack_from("<IIII", data, off + 8)
                utf8 = flags & 0x100
                for i in range(cnt):
                    p_ = off + struct.unpack_from("<I", data, off + hsz + i * 4)[0] + sstart
                    if p_ >= nlen:
                        strs.append("")
                        continue
                    if utf8:
                        n = data[p_]
                        p_ += 2 if n & 0x80 else 1
                        n = data[p_]
                        q = p_ + (2 if n & 0x80 else 1)
                        if n & 0x80:
                            n = ((n & 0x7F) << 8) | data[p_ + 1]
                        strs.append(data[q:q + n].decode("utf-8", "replace"))
                    else:
                        n = struct.unpack_from("<H", data, p_)[0]
                        strs.append(data[p_ + 2:p_ + 2 + n * 2].decode("utf-16le", "replace"))
            elif typ == 0x0102:
                name = struct.unpack_from("<I", data, off + 20)[0]
                if 0 <= name < len(strs) and strs[name] == "manifest":
                    astart, asize, acnt = struct.unpack_from("<HHH", data, off + 24)
                    for i in range(acnt):
                        a = off + 16 + astart + i * asize
                        if a + 20 > nlen:
                            break
                        an, raw = struct.unpack_from("<II", data, a + 4)
                        if an < len(strs) and strs[an] == "package":
                            if raw < len(strs):
                                return strs[raw]
                            dtype, val = data[a + 15], struct.unpack_from("<I", data, a + 16)[0]
                            return strs[val] if dtype == 0x03 and val < len(strs) else ""
                    return ""
            off += sz
    except Exception:
        return ""
    return ""


def extract_apk_packages(path: str) -> list:
    """Trích danh sách package name từ .apk / .xapk / .apks / .apkm."""
    pkgs, seen = [], set()

    def _add(pk):
        pk = (pk or "").strip()
        if pk and pk not in seen:
            seen.add(pk)
            pkgs.append(pk)

    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "AndroidManifest.xml" in names:
                _add(_parse_axml_package(z.read("AndroidManifest.xml")))
            if "manifest.json" in names:
                try:
                    mj = json.loads(z.read("manifest.json").decode("utf-8", "replace"))
                    if isinstance(mj, dict):
                        _add(mj.get("package_name") or mj.get("package") or "")
                except Exception:
                    pass
            inner = [n for n in names if n.lower().endswith(".apk")]
            inner.sort(key=lambda n: (0 if os.path.basename(n).lower() in ("base.apk", "base-master.apk") else 1, len(n)))
            for nm in inner[:4]:
                try:
                    with zipfile.ZipFile(io.BytesIO(z.read(nm))) as iz:
                        if "AndroidManifest.xml" in iz.namelist():
                            _add(_parse_axml_package(iz.read("AndroidManifest.xml")))
                except Exception:
                    continue
    except Exception:
        pass
    return pkgs


def inspect_apk_file(path: str, filename: str = "", cfg=None) -> tuple:
    """Soi gói APK/XAPK/APKS/APKM trước khi cài → (blocked, cat, msg, pkg)."""
    p = normalize_cfg(cfg)
    if not p["on"]:
        return False, "", "", ""
    pkgs = extract_apk_packages(path) if path and os.path.isfile(path) else []
    for pk in pkgs:
        blk, cat, msg = check_package(pk, p)
        if blk:
            return True, cat, msg, pk
    allow = set(p["allow"])
    if pkgs and all(_is_protected(pk.lower(), allow) for pk in pkgs):
        return False, "", "", pkgs[0]
    fn = filename or (os.path.basename(path) if path else "")
    blk, cat, msg = check_filename(fn, p)
    if blk:
        return True, cat, msg, (pkgs[0] if pkgs else "")
    return False, "", "", (pkgs[0] if pkgs else "")


# ---------------------------------------------------------------------------
# 5. Lớp 2: Quét & chặn (suspend / disable-user) trên máy thật + sổ trạng thái + mở chặn + Private DNS
# ---------------------------------------------------------------------------

def _parse_pkg_lines(out: str) -> list:
    res = []
    for ln in (out or "").splitlines():
        s = ln.strip()
        if s.startswith("package:"):
            pk = s[8:].strip()
            if pk:
                res.append(pk)
    return res


def _append_jsonl(log_path: str, entries: list):
    if not log_path or not entries:
        return
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            for e in entries:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load_block_state(state_path: str) -> dict:
    """Đọc sổ chặn `logs/real-block-state.json`: `{serial: {pkg: {pkg, cat, action, at}}}`."""
    if not state_path:
        return {}
    with _STATE_LOCK:
        try:
            with open(state_path, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict):
                return {str(sr): dict(v) for sr, v in d.items() if isinstance(v, dict)}
        except (OSError, ValueError, TypeError):
            pass
    return {}


def save_block_state(state_path: str, state: dict):
    """Ghi nguyên tử sổ `logs/real-block-state.json`."""
    if not state_path:
        return
    clean = {str(sr): dict(v) for sr, v in (state or {}).items() if isinstance(v, dict) and v}
    with _STATE_LOCK:
        try:
            d = os.path.dirname(state_path)
            if d:
                os.makedirs(d, exist_ok=True)
            tmp = state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(clean, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, state_path)
        except OSError:
            pass


def has_state_entries(state_path: str, serial: str) -> bool:
    """True nếu `serial` đang có ít nhất 1 gói bị chặn ghi trong sổ `logs/real-block-state.json`."""
    if not state_path or not serial:
        return False
    st = load_block_state(state_path)
    return bool(st.get(str(serial)))


def needs_unblock(cfg, serial: str, state_path: str, baseline_pkgs=None) -> bool:
    """True nếu `serial` có gói trong sổ cần tự mở chặn (on=false, bị bỏ chọn ở mode=pick, hoặc gói vào allow/hết bị chặn)."""
    if not state_path or not serial:
        return False
    st = load_block_state(state_path)
    rec = st.get(str(serial)) or {}
    if not rec:
        return False
    p = normalize_cfg(cfg)
    if not applies_to_device(p, serial):
        return True
    base_set = _extract_baseline_set(baseline_pkgs)
    for pk in rec:
        blk, _cat, _msg = check_package(pk, p, baseline_pkgs=base_set)
        if not blk:
            return True
    return False


def _suspend_ok(code: int, out: str) -> bool:
    if code != 0:
        return False
    ol = (out or "").lower()
    for bad in (
        "unknown command",
        "usage:",
        "exception",
        "permission denial",
        "securityexception",
        "not allowed",
        "failed",
        "error",
        "cannot",
        "invalid",
    ):
        if bad in ol:
            return False
    return True


def _run_sh(sh, cmd: str, timeout: int = 25) -> tuple:
    r = sh(cmd, timeout)
    if isinstance(r, tuple):
        return int(r[0]), str(r[1] or "")
    return 0, str(r or "")


def _unblock_one(sh, pk: str, entry: dict) -> str:
    """Mở chặn đúng 1 gói theo cách đã chặn trong sổ (`pm unsuspend` hoặc `pm enable`)."""
    how = str((entry or {}).get("action") or (entry or {}).get("method") or "suspend").strip().lower()
    if how == "disable":
        _run_sh(sh, f"pm enable --user 0 {pk} 2>&1 || pm enable {pk} 2>&1", 20)
        return "enable"
    _run_sh(sh, f"pm unsuspend --user 0 {pk} 2>&1", 20)
    return "unsuspend"


def unblock_serial(sh, serial: str, state_path: str = "", pkgs=None, clear_dns: bool = True) -> dict:
    """Mở chặn đúng các gói đang có trong sổ của `serial` (`pm unsuspend` / `pm enable`), xoá Private DNS nếu yêu cầu, rồi xoá khỏi sổ."""
    sr = str(serial or "").strip()
    res = {"serial": sr, "unblocked": [], "dns_cleared": False}
    state = load_block_state(state_path) if state_path else {}
    rec = dict(state.get(sr) or {}) if sr else {}
    target_pkgs = list(rec.keys()) if pkgs is None else [p for p in pkgs if p in rec]
    now_ts = int(time.time())
    for pk in target_pkgs:
        if not _PKG_SAFE_RE.fullmatch(pk):
            rec.pop(pk, None)
            continue
        entry = rec.get(pk) or {}
        u_act = _unblock_one(sh, pk, entry)
        res["unblocked"].append({"pkg": pk, "cat": str(entry.get("cat") or ""), "action": u_act, "at": now_ts})
        rec.pop(pk, None)
    if state_path and sr and target_pkgs:
        if rec:
            state[sr] = rec
        else:
            state.pop(sr, None)
        save_block_state(state_path, state)
    if clear_dns:
        clear_private_dns(sh)
        res["dns_cleared"] = True
    return res


def scan_and_remove(
    sh,
    cfg=None,
    log_path: str = "",
    serial: str = "",
    label: str = "",
    state_path: str = "",
    baseline_pkgs=None,
) -> dict:
    """Quét app đang bật trên máy thật và CHẶN bằng `pm suspend --user 0` (dự phòng `pm disable-user --user 0` khi máy không có suspend).

    TUYỆT ĐỐI KHÔNG BAO GIỜ gỡ app. Ghi mỗi lần chặn vào sổ `logs/real-block-state.json` theo serial.
    Khi `on=false`, hoặc máy không nằm trong danh sách chọn (`mode="pick"`), hoặc gói được đưa vào `allow`:
    tự mở chặn đúng các gói trong sổ (`pm unsuspend` / `pm enable`), xoá Private DNS khi tắt / bỏ chọn, rồi xoá mục đó khỏi sổ.

    `sh(cmd, timeout=25)` trả `(code, out)` hoặc `str` (hỗ trợ cả 2 chữ ký).
    """
    p = normalize_cfg(cfg)
    sr = str(serial or "").strip()
    applied = applies_to_device(p, sr)
    res = {
        "on": bool(p["on"]),
        "applied": applied,
        "checked": 0,
        "removed": [],
        "blocked": [],
        "unblocked": [],
        "dns_cleared": False,
        "err": "",
    }

    state = load_block_state(state_path) if state_path else {}
    rec = dict(state.get(sr) or {}) if sr else {}
    state_dirty = False
    now_ts = int(time.time())

    # 1. Tắt hẳn (`on=false`) hoặc máy không nằm trong danh sách chọn (`mode=pick`) → mở chặn đúng sổ + xoá DNS
    if not applied:
        if rec:
            for pk in list(rec.keys()):
                entry = rec.pop(pk, {})
                if _PKG_SAFE_RE.fullmatch(pk):
                    u_act = _unblock_one(sh, pk, entry)
                    res["unblocked"].append({"pkg": pk, "cat": str(entry.get("cat") or ""), "action": u_act, "at": now_ts})
            state.pop(sr, None)
            save_block_state(state_path, state)
            clear_private_dns(sh)
            res["dns_cleared"] = True
        return res

    base_set = _extract_baseline_set(baseline_pkgs)

    # 2. Gói trong sổ nay đã vào `allow` (hoặc nhóm bị tắt / bỏ khỏi extra) → mở chặn đúng gói đó & xoá khỏi sổ
    if rec:
        for pk in list(rec.keys()):
            blk_now, _c, _m = check_package(pk, p, baseline_pkgs=base_set)
            if not blk_now:
                entry = rec.pop(pk, {})
                state_dirty = True
                if _PKG_SAFE_RE.fullmatch(pk):
                    u_act = _unblock_one(sh, pk, entry)
                    res["unblocked"].append({"pkg": pk, "cat": str(entry.get("cat") or ""), "action": u_act, "at": now_ts})

    c_e, o_e = _run_sh(sh, "pm list packages -e 2>/dev/null || pm list packages 2>/dev/null", 20)
    if c_e != 0 and not o_e:
        if state_dirty and state_path and sr:
            if rec:
                state[sr] = rec
            else:
                state.pop(sr, None)
            save_block_state(state_path, state)
        res["err"] = "pm-fail"
        return res
    enabled = _parse_pkg_lines(o_e)
    res["checked"] = len(enabled)
    if not enabled:
        if state_dirty and state_path and sr:
            if rec:
                state[sr] = rec
            else:
                state.pop(sr, None)
            save_block_state(state_path, state)
        return res

    _, o_s = _run_sh(sh, "pm list packages -s 2>/dev/null", 15)
    sys_pkgs = {x.lower() for x in _parse_pkg_lines(o_s)}
    all_base = base_set | sys_pkgs

    hits = []
    for pk in enabled:
        if pk in rec:
            continue  # đã tạm khoá và ghi trong sổ rồi — tránh quét/ghi trùng (pm list -e vẫn liệt kê gói đang suspend)
        blk, cat, _msg = check_package(pk, p, baseline_pkgs=all_base)
        if blk and _PKG_SAFE_RE.fullmatch(pk):
            hits.append((pk, cat))

    log_entries = []
    for pk, cat in hits:
        if cat == "adbtools":
            _run_sh(sh, f"am force-stop {pk} >/dev/null 2>&1", 15)
            action = _suspend_pkg(sh, pk, dialog_msg=ADBTOOLS_DIALOG_MSG)
            _run_sh(sh, f"appops set {pk} PROJECT_MEDIA ignore >/dev/null 2>&1", 10)
        else:
            c_sp, o_sp = _run_sh(sh, f"am force-stop {pk} >/dev/null 2>&1; pm suspend --user 0 {pk} 2>&1", 20)
            if _suspend_ok(c_sp, o_sp):
                action = "suspend"
            else:
                _run_sh(sh, f"am force-stop {pk} >/dev/null 2>&1; pm disable-user --user 0 {pk} 2>&1", 20)
                action = "disable"
        item = {"pkg": pk, "cat": cat, "action": action, "at": now_ts}
        res["removed"].append(item)
        res["blocked"].append(item)
        if sr:
            rec[pk] = dict(item)
            state_dirty = True
        log_entries.append({"ts": now_ts, "serial": sr, "label": label, **item})

    if state_dirty and state_path and sr:
        if rec:
            state[sr] = rec
        else:
            state.pop(sr, None)
        save_block_state(state_path, state)

    _append_jsonl(log_path, log_entries)
    return res


def apply_private_dns(sh, dns: str) -> dict:
    """Đặt Private DNS (DoT) khi `dns` khác rỗng; rỗng → khôi phục mặc định (off)."""
    def _run(cmd, timeout=15):
        r = sh(cmd, timeout)
        if isinstance(r, tuple):
            return int(r[0]), str(r[1] or "")
        return 0, str(r or "")

    host = validate_dns_host(dns)
    if not host:
        return clear_private_dns(sh)
    c, o = _run(
        f"settings put global private_dns_mode hostname; "
        f"settings put global private_dns_specifier {host}; echo DNS_OK",
        15,
    )
    return {"ok": c == 0 and "DNS_OK" in o, "mode": "hostname", "dns": host}


def clear_private_dns(sh) -> dict:
    """Trả Private DNS về mặc định (tắt) khi trả máy / dọn máy."""
    def _run(cmd, timeout=15):
        r = sh(cmd, timeout)
        if isinstance(r, tuple):
            return int(r[0]), str(r[1] or "")
        return 0, str(r or "")

    c, o = _run(
        "settings put global private_dns_mode off; "
        "settings delete global private_dns_specifier >/dev/null 2>&1; echo DNS_OFF",
        15,
    )
    return {"ok": c == 0 and "DNS_OFF" in o, "mode": "off", "dns": ""}


_BASE_LOCK = threading.Lock()


def update_blocked_history(prev_list, new_items, limit: int = 5) -> list:
    """Gộp tối đa `limit` mục gần nhất cho real_devices.info.blocked."""
    out = [x for x in (prev_list or []) if isinstance(x, dict) and x.get("pkg")]
    for it in (new_items or []):
        if isinstance(it, dict) and it.get("pkg"):
            out.append({
                "pkg": str(it["pkg"])[:80],
                "cat": str(it.get("cat") or ""),
                "at": int(it.get("at") or time.time()),
            })
    return out[-max(1, int(limit)):]


# ---------------------------------------------------------------------------
# 6. 17/12r2 · #210: Giữ app cài sẵn của shop vào baseline & bật lại game bị tắt oan
# ---------------------------------------------------------------------------

def merge_baseline_user_pkgs(baseline_obj, new_pkgs) -> tuple:
    """17/12r2 · #210: Gộp danh sách gói bên thứ ba vào `baseline.user_pkgs` (giữ nguyên các trường khác).
    Trả về `(baseline_dict_mới, danh_sách_gói_mới_thêm)`."""
    base = dict(baseline_obj) if isinstance(baseline_obj, dict) else {}
    cur_raw = base.get("user_pkgs")
    if not isinstance(cur_raw, list):
        cur_raw = list(base.get("third") or ())
    cur_set = {str(x).strip() for x in cur_raw if str(x).strip()}
    incoming = {
        str(x).strip()
        for x in (new_pkgs or ())
        if str(x).strip() and _PKG_SAFE_RE.fullmatch(str(x).strip())
    }
    added = sorted(incoming - cur_set)
    base["user_pkgs"] = sorted(cur_set | incoming)
    return base, added


def read_baseline_record(baseline_path: str, serial: str) -> dict:
    """Đọc 1 bản ghi của `serial` từ `logs/real-baseline.json`."""
    if not baseline_path or not serial:
        return {}
    with _BASE_LOCK:
        try:
            with open(baseline_path, encoding="utf-8") as fh:
                data = json.load(fh)
            rec = data.get(str(serial)) if isinstance(data, dict) else None
            return dict(rec) if isinstance(rec, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}


def update_baseline_file(baseline_path: str, serial: str, **kw) -> dict:
    """Ghi nguyên tử cập nhật bản ghi của `serial` vào `logs/real-baseline.json`."""
    if not baseline_path or not serial:
        return {}
    sr = str(serial).strip()
    with _BASE_LOCK:
        try:
            with open(baseline_path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError, TypeError):
            data = {}
        cur = dict(data.get(sr)) if isinstance(data.get(sr), dict) else {}
        cur.update(kw)
        data[sr] = cur
        try:
            d = os.path.dirname(baseline_path)
            if d:
                os.makedirs(d, exist_ok=True)
            tmp = baseline_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, baseline_path)
        except OSError:
            pass
        return cur


def keep_and_reenable_apps(
    sh,
    serial: str = "",
    baseline_obj=None,
    state_path: str = "",
    cfg=None,
    enable_disabled: bool = True,
) -> dict:
    """17/12r2 · #210: Gộp app bên thứ ba (`pm list packages -3`) vào `baseline.user_pkgs` và
    (khi `enable_disabled=True`) `pm enable --user 0` mọi gói bên thứ ba đang bị tắt (`-d` ∩ `-3`)
    mà KHÔNG nằm trong sổ chặn `logs/real-block-state.json` và KHÔNG thuộc nhóm chặn đang bật (`cfg`).

    Trả về `{ok, serial, third_pkgs, baseline, added, kept, enabled, skipped_blocked, failed}`.
    """
    sr = str(serial or "").strip()
    c3, o3 = _run_sh(sh, "pm list packages -3 2>/dev/null", 20)
    if c3 != 0 and not o3.strip():
        return {
            "ok": False,
            "error": "pm-fail",
            "serial": sr,
            "third_pkgs": [],
            "baseline": dict(baseline_obj) if isinstance(baseline_obj, dict) else {},
            "added": [],
            "kept": [],
            "enabled": [],
            "skipped_blocked": [],
            "failed": [],
        }

    third_pkgs = sorted({p for p in _parse_pkg_lines(o3) if _PKG_SAFE_RE.fullmatch(p)})
    enabled_list = []
    skipped_blocked = []
    failed_list = []

    if enable_disabled and third_pkgs:
        cd, od = _run_sh(sh, "pm list packages -d 2>/dev/null", 20)
        if cd != 0 and not od.strip():
            return {
                "ok": False,
                "error": "pm-d-fail",
                "serial": sr,
                "third_pkgs": third_pkgs,
                "baseline": dict(baseline_obj) if isinstance(baseline_obj, dict) else {},
                "added": [],
                "kept": [],
                "enabled": [],
                "skipped_blocked": [],
                "failed": [],
            }
        dis_pkgs = set(_parse_pkg_lines(od))
        preload = set()                                                    # 20/12r1: app nhà máy cài kèm (Excel, OneDrive…) là đồ công cụ cố ý ẩn → không bật lại
        try:
            import realphone as _rp
            o3f = _run_sh(sh, "pm list packages -3 -f 2>/dev/null", 20)[1]
            preload = set(_rp.parse_preload_pkgs(o3f))
            # 21/12r7: app nhà máy bị CH Play cập nhật sang base.apk (firstInstallTime năm 2008/2009) cũng là đồ cố ý ẩn → không bật lại
            if hasattr(_rp, "parse_base_apk_pkgs") and hasattr(_rp, "detect_factory_base_pkgs"):
                dis_base = sorted((set(_rp.parse_base_apk_pkgs(o3f)) & dis_pkgs & set(third_pkgs)) - preload)
                if dis_base:
                    preload |= _rp.detect_factory_base_pkgs(lambda c, t=20: _run_sh(sh, c, t), dis_base, serial=sr)
        except Exception:
            pass
        dis_third = sorted(p for p in third_pkgs if p in dis_pkgs and p not in preload)
        state = load_block_state(state_path) if state_path else {}
        st_rec = state.get(sr) if sr else {}
        st_lower = {str(k).strip().lower() for k in (st_rec or {}).keys()}
        p_cfg = normalize_cfg(cfg)
        cfg_applies = applies_to_device(p_cfg, sr)
        cur_base_set = _extract_baseline_set(baseline_obj)

        for pk in dis_third:
            pk_l = pk.lower()
            if pk_l in st_lower:
                skipped_blocked.append({"pkg": pk, "reason": "block_state"})
                continue
            if cfg_applies:
                blk, cat, _msg = check_package(pk, p_cfg, baseline_pkgs=cur_base_set)
                if blk:
                    skipped_blocked.append({"pkg": pk, "reason": f"block_cat:{cat}"})
                    continue
            ce, oe = _run_sh(sh, f"pm enable --user 0 {pk} 2>&1 || pm enable {pk} 2>&1", 20)
            ol = (oe or "").lower()
            if (
                ce == 0
                and "exception" not in ol
                and "failure" not in ol
                and "unknown package" not in ol
                and "cannot" not in ol
                and "permission denial" not in ol
            ):
                enabled_list.append(pk)
            else:
                failed_list.append({"pkg": pk, "err": (oe or "").strip()[:120]})

    new_base, added = merge_baseline_user_pkgs(baseline_obj, third_pkgs)
    return {
        "ok": True,
        "serial": sr,
        "third_pkgs": third_pkgs,
        "baseline": new_base,
        "added": added,
        "kept": list(new_base.get("user_pkgs") or []),
        "enabled": enabled_list,
        "skipped_blocked": skipped_blocked,
        "failed": failed_list,
    }


# ---------------------------------------------------------------------------
# 7. 17/12r4 · #214: Chặn tức thì (parse_top_pkg, guard_decide, diff_new_pkgs, block_pkg_now)
# ---------------------------------------------------------------------------

BLOCK_DIALOG_MSG = "Ứng dụng này bị shop chặn trên máy thuê"
_TOP_PKG_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+)/[^\s\}\)]+")


def parse_top_pkg(dumpsys_text: str) -> str:
    """17/12r4 · #214: Trích tên gói app đang mở trên cùng từ output `dumpsys activity activities`
    (hỗ trợ Android 10 / 12 / 14: `topResumedActivity`, `mResumedActivity`, `ResumedActivity`,
    kèm dự phòng `mCurrentFocus` / `mFocusedApp`). Không thấy → ''."""
    txt = str(dumpsys_text or "")
    if not txt.strip():
        return ""
    lines = txt.splitlines()
    for pat in (
        "topResumedActivity",
        "mResumedActivity",
        "ResumedActivity",
        "mCurrentFocus",
        "mFocusedApp",
    ):
        for ln in lines:
            if pat not in ln:
                continue
            m = _TOP_PKG_RE.search(ln)
            if m:
                pk = m.group(1).strip()
                if _PKG_SAFE_RE.fullmatch(pk):
                    return pk
    # Dự phòng: dòng đơn đã lọc sẵn dạng ActivityRecord{... u0 pkg/act ...}
    m = _TOP_PKG_RE.search(txt)
    if m:
        pk = m.group(1).strip()
        if _PKG_SAFE_RE.fullmatch(pk):
            return pk
    return ""


def diff_new_pkgs(prev_pkgs, cur_pkgs) -> list:
    """17/12r4 · #214: Phát hiện gói mới cài giữa 2 lần `pm list packages -3` (chấp nhận chuỗi output hoặc tập hợp)."""
    def _to_set(v):
        if isinstance(v, str):
            return {p for p in _parse_pkg_lines(v) if _PKG_SAFE_RE.fullmatch(p)}
        if isinstance(v, (list, tuple, set, frozenset)):
            return {str(p).strip() for p in v if str(p).strip() and _PKG_SAFE_RE.fullmatch(str(p).strip())}
        return set()

    s_prev = _to_set(prev_pkgs)
    s_cur = _to_set(cur_pkgs)
    return sorted(s_cur - s_prev)


def guard_decide(pkg: str, cfg, baseline=None, state_rec=None, serial: str = "") -> tuple:
    """17/12r4 · #214: Quyết định chặn tức thì 1 gói đang mở hoặc vừa cài → `(block: bool, cat: str, why: str)`.

    - Tôn trọng `cfg.on`, `cfg.mode` (`pick` không có máy này → không chặn), `allow`,
      `_is_protected` (launcher CloudBlue, CH Play, GMS, Chrome, bộ cài APK...), `_realphone_protected`,
      và `baseline`.
    - Dùng `check_package(pkg, cfg, baseline_pkgs=baseline)`.
    """
    p = normalize_cfg(cfg)
    if not p["on"]:
        return False, "", "off"
    sr = str(serial or "").strip()
    if not sr and isinstance(state_rec, dict):
        sr = str(state_rec.get("_serial") or "").strip()
    if not applies_to_device(p, sr):
        return False, "", "not_applied"
    pk = str(pkg or "").strip().lower()
    if not pk or not _PKG_SAFE_RE.fullmatch(pk):
        return False, "", "empty"
    if _is_protected(pk, set(p["allow"])):
        return False, "", "protected"
    blk, cat, msg = check_package(pk, p, baseline_pkgs=baseline)
    if not blk:
        return False, "", "allowed"
    in_state = False
    if isinstance(state_rec, dict):
        in_state = pk in {str(k).strip().lower() for k in state_rec.keys() if not str(k).startswith("_")}
    why = f"reblock: {msg}" if in_state else (msg or block_msg(cat))
    return True, cat, why


def _suspend_pkg(sh, pk: str, dialog_msg: str = BLOCK_DIALOG_MSG) -> str:
    """Thử `pm suspend --user 0 --dialogMessage "..." <pkg>`; Android không nhận tham số thì bỏ `--dialogMessage`;
    vẫn lỗi thì dự phòng `pm disable-user --user 0 <pkg>`. Trả `'suspend'` hoặc `'disable'`."""
    msg_safe = str(dialog_msg or "").replace('"', "'").replace("`", "").replace("$", "")
    if msg_safe:
        c_d, o_d = _run_sh(sh, f'pm suspend --user 0 --dialogMessage "{msg_safe}" {pk} 2>&1', 15)
        if _suspend_ok(c_d, o_d):
            return "suspend"
    c_sp, o_sp = _run_sh(sh, f"pm suspend --user 0 {pk} 2>&1", 15)
    if _suspend_ok(c_sp, o_sp):
        return "suspend"
    _run_sh(sh, f"pm disable-user --user 0 {pk} 2>&1", 15)
    return "disable"


def block_pkg_now(
    sh,
    pkg: str,
    cat: str,
    serial: str = "",
    label: str = "",
    state_path: str = "",
    log_path: str = "",
    go_home: bool = True,
    dialog_msg: str = BLOCK_DIALOG_MSG,
) -> dict:
    """17/12r4 · #214: Chặn tức thì 1 gói cấm:
      1. `am force-stop <pkg>` (+ `input keyevent 3` nếu `go_home=True`)
      2. `pm suspend --user 0` (thử `--dialogMessage`, không nhận thì bỏ tham số; lỗi nữa → `disable-user`)
      3. Ghi sổ `logs/real-block-state.json` giống `scan_and_remove` + ghi nhật ký `logs/real-block.jsonl`.
    """
    pk = str(pkg or "").strip()
    if not _PKG_SAFE_RE.fullmatch(pk):
        return {}
    sr = str(serial or "").strip()
    now_ts = int(time.time())
    kick_cmd = f"am force-stop {pk} >/dev/null 2>&1" + ("; input keyevent 3 >/dev/null 2>&1" if go_home else "")
    _run_sh(sh, kick_cmd, 15)
    dmsg = ADBTOOLS_DIALOG_MSG if cat == "adbtools" else dialog_msg
    action = _suspend_pkg(sh, pk, dialog_msg=dmsg)
    if cat == "adbtools":
        _run_sh(sh, f"appops set {pk} PROJECT_MEDIA ignore >/dev/null 2>&1", 10)
    item = {"pkg": pk, "cat": str(cat or ""), "action": action, "at": now_ts}
    if state_path and sr:
        state = load_block_state(state_path)
        rec = dict(state.get(sr) or {})
        rec[pk] = dict(item)
        state[sr] = rec
        save_block_state(state_path, state)
    if log_path:
        _append_jsonl(log_path, [{"ts": now_ts, "serial": sr, "label": str(label or ""), "instant": True, **item}])
    return item


# ---------------------------------------------------------------------------
# 8. #241 / #242: Bảo mật Máy thật — tắt Gỡ lỗi không dây, chặn công cụ ADB/Shizuku,
#    tắt dịch vụ Trợ năng lạ, chống trùng sự kiện 1 giờ, ghi logs/real-sec.jsonl & info.sec
# ---------------------------------------------------------------------------

SEC_DEDUP_S = 3600
_SEC_LOCK = threading.Lock()
_SEC_DEDUP = {}
_SVC_SAFE_RE = re.compile(r"^[A-Za-z0-9_.$/:-]{3,240}$")

SEC_MSG_ADB_WIFI = "CloudBlue đã tắt Gỡ lỗi không dây — máy thật không cho dùng ADB/AI agent điều khiển máy."


def sec_a11y_notify_msg(pkgs) -> str:
    names = ", ".join(str(x) for x in (pkgs or ()) if x)[:160]
    return f"CloudBlue đã tắt quyền Trợ năng của {names} — máy thật không cho app lạ điều khiển máy."


def _sec_notify(sh, text: str):
    """Gửi thông báo tới khách đang thuê (lỗi thì bỏ qua)."""
    safe = str(text or "").replace('"', "'").replace("`", "").replace("$", "").replace("\n", " ").strip()
    if not safe:
        return
    try:
        _run_sh(sh, f'cmd notification post -S bigtext -t "CloudBlue" cb_sec "{safe}" >/dev/null 2>&1', 10)
    except Exception:
        pass


def _sec_dedup_allow(dedup_map: dict, serial: str, kind: str, pkg: str, now_ts: float, window_s: float = SEC_DEDUP_S) -> bool:
    """Chống trùng: mỗi (máy, loại, gói) tối đa 1 lần / giờ."""
    key = (str(serial or "").strip(), str(kind or "").strip(), str(pkg or "").strip().lower())
    with _SEC_LOCK:
        last = dedup_map.get(key)
        if last is not None and (now_ts - float(last)) < float(window_s):
            return False
        dedup_map[key] = float(now_ts)
        if len(dedup_map) > 5000:
            cutoff = now_ts - float(window_s)
            for k in [k for k, v in dedup_map.items() if float(v) < cutoff]:
                dedup_map.pop(k, None)
        return True


def _is_a11y_kept(pkg_l: str, mode: str, sys_pkgs: set, a11y_allow: set, block_allow: set) -> bool:
    """True nếu dịch vụ trợ năng của gói `pkg_l` được giữ lại."""
    if not pkg_l:
        return True
    if mode == "off":
        return True
    if pkg_l in a11y_allow or any(al.endswith(".") and pkg_l.startswith(al) for al in a11y_allow):
        return True
    if mode == "block_tools":
        if pkg_l in block_allow or any(al.endswith(".") and pkg_l.startswith(al) for al in block_allow):
            return True
        return pkg_l not in ADBTOOLS_PKGS
    # mode == "block_all"
    if pkg_l in sys_pkgs:
        return True
    if _is_protected(pkg_l, set()):
        return True
    return False


def update_sec_history(prev_list, new_events, limit: int = 10) -> list:
    """Gộp tối đa `limit` (10) sự kiện bảo mật gần nhất cho `real_devices.info.sec`."""
    out = [dict(x) for x in (prev_list or []) if isinstance(x, dict) and x.get("kind")]
    for ev in (new_events or []):
        if isinstance(ev, dict) and ev.get("kind"):
            out.append(dict(ev))
    return out[-max(1, int(limit)):]


def merge_info_sec(old_info, new_events, limit: int = 10) -> str:
    """Gộp sự kiện vào `real_devices.info.sec` (tối đa 10 mục gần nhất), GIỮ NGUYÊN mọi khoá khác."""
    base = {}
    if isinstance(old_info, dict):
        base = dict(old_info)
    elif isinstance(old_info, str) and old_info.strip():
        try:
            parsed = json.loads(old_info)
            if isinstance(parsed, dict):
                base = dict(parsed)
        except Exception:
            base = {}
    base["sec"] = update_sec_history(base.get("sec"), new_events, limit=limit)
    return json.dumps(base, ensure_ascii=False)


def scan_sec(
    sh,
    cfg=None,
    serial: str = "",
    label: str = "",
    rented: bool = False,
    state_path: str = "",
    sec_log_path: str = "",
    block_log_path: str = "",
    now_ts: float = None,
    dedup: dict = None,
) -> dict:
    """#241/#242: Kiểm tra & chặn bảo mật trên máy thật online (thuê hay rảnh):
      1. `adb_wifi`: tắt `adb_wifi_enabled` nếu đang bật (KHÔNG đụng adb_enabled / development_settings_enabled / service.adb.tcp.port).
      2. `tools`: suspend nhóm `adbtools` (+ `extra`) với lời nhắn bảo vệ + `appops set <pkg> PROJECT_MEDIA ignore` (`allow` của admin thắng).
      3. `a11y`: lọc `enabled_accessibility_services` theo `block_all` / `block_tools` / `off`.
      4. Chống trùng (máy, loại, gói) tối đa 1 lần / giờ, ghi `logs/real-sec.jsonl`, thông báo khách nếu đang thuê.
    """
    p = normalize_cfg(cfg)
    sec = p["sec"]
    sr = str(serial or "").strip()
    nt = time.time() if now_ts is None else float(now_ts)
    now_i = int(nt)
    dedup_map = _SEC_DEDUP if dedup is None else dedup
    allow = set(p["allow"])
    a11y_allow = set(sec["a11y_allow"])

    res = {
        "on": bool(sec["on"]),
        "adb_wifi_off": False,
        "tools_blocked": [],
        "tools_unblocked": [],
        "a11y_removed": [],
        "events": [],
        "notified": [],
    }

    state = load_block_state(state_path) if state_path else {}
    rec = dict(state.get(sr) or {}) if sr else {}
    state_dirty = False

    if not sec["on"]:
        # Nếu bảo mật tắt → mở chặn các gói adbtools đã từng khoá (nếu không còn bị chặn bởi extra)
        if rec:
            for pk in list(rec.keys()):
                ent = rec.get(pk) or {}
                if ent.get("cat") == "adbtools":
                    blk_now, _, _ = check_package(pk, p)
                    if not blk_now:
                        rec.pop(pk, None)
                        state_dirty = True
                        if _PKG_SAFE_RE.fullmatch(pk):
                            u_act = _unblock_one(sh, pk, ent)
                            res["tools_unblocked"].append({"pkg": pk, "cat": "adbtools", "action": u_act, "at": now_i})
        if state_dirty and state_path and sr:
            if rec:
                state[sr] = rec
            else:
                state.pop(sr, None)
            save_block_state(state_path, state)
        return res

    events = []

    # 1. Gỡ lỗi không dây (adb_wifi) — mọi máy online (thuê hay rảnh)
    if sec["adb_wifi"]:
        _, o_aw = _run_sh(sh, "settings get global adb_wifi_enabled 2>/dev/null", 10)
        if (o_aw or "").strip() == "1":
            _run_sh(sh, "settings put global adb_wifi_enabled 0", 10)
            res["adb_wifi_off"] = True
            if _sec_dedup_allow(dedup_map, sr, "adb_wifi", "", nt):
                events.append({"t": now_i, "serial": sr, "kind": "adb_wifi"})
                if rented:
                    _sec_notify(sh, SEC_MSG_ADB_WIFI)
                    res["notified"].append("adb_wifi")

    # 2. Nhóm công cụ ADB/Shizuku (`adbtools` + `extra`), áp cả khi cats cũ tắt; `allow` thắng
    if sec["tools"]:
        # Mở chặn gói adbtools trong sổ nếu nay đã vào allow
        if rec:
            for pk in list(rec.keys()):
                ent = rec.get(pk) or {}
                if ent.get("cat") == "adbtools" and _is_protected(pk.lower(), allow):
                    rec.pop(pk, None)
                    state_dirty = True
                    if _PKG_SAFE_RE.fullmatch(pk):
                        u_act = _unblock_one(sh, pk, ent)
                        res["tools_unblocked"].append({"pkg": pk, "cat": "adbtools", "action": u_act, "at": now_i})

        c_e, o_e = _run_sh(sh, "pm list packages -e 2>/dev/null || pm list packages 2>/dev/null", 20)
        if c_e == 0 or o_e:
            enabled = _parse_pkg_lines(o_e)
            extra_list = p["extra"]
            blk_logs = []
            for pk in enabled:
                pk_l = pk.lower()
                if not _PKG_SAFE_RE.fullmatch(pk) or _is_protected(pk_l, allow):
                    continue
                is_adbtool = pk_l in ADBTOOLS_PKGS
                is_extra = any(
                    pk_l == ep or (ep.endswith(".") and pk_l.startswith(ep)) or pk_l.startswith(ep + ".")
                    for ep in extra_list
                )
                if not (is_adbtool or is_extra):
                    continue
                if pk in rec:
                    continue
                cat = "adbtools" if is_adbtool else "custom"
                _run_sh(sh, f"am force-stop {pk} >/dev/null 2>&1", 15)
                action = _suspend_pkg(sh, pk, dialog_msg=ADBTOOLS_DIALOG_MSG if is_adbtool else BLOCK_DIALOG_MSG)
                _run_sh(sh, f"appops set {pk} PROJECT_MEDIA ignore >/dev/null 2>&1", 10)
                item = {"pkg": pk, "cat": cat, "action": action, "at": now_i}
                res["tools_blocked"].append(item)
                if sr:
                    rec[pk] = dict(item)
                    state_dirty = True
                blk_logs.append({"ts": now_i, "serial": sr, "label": str(label or ""), **item})
                if _sec_dedup_allow(dedup_map, sr, "tools", pk_l, nt):
                    events.append({"t": now_i, "serial": sr, "kind": "tools", "pkg": pk})
            if block_log_path and blk_logs:
                _append_jsonl(block_log_path, blk_logs)
    else:
        # tools=False → mở chặn các gói adbtools từng khoá
        if rec:
            for pk in list(rec.keys()):
                ent = rec.get(pk) or {}
                if ent.get("cat") == "adbtools":
                    blk_now, _, _ = check_package(pk, p)
                    if not blk_now:
                        rec.pop(pk, None)
                        state_dirty = True
                        if _PKG_SAFE_RE.fullmatch(pk):
                            u_act = _unblock_one(sh, pk, ent)
                            res["tools_unblocked"].append({"pkg": pk, "cat": "adbtools", "action": u_act, "at": now_i})

    if state_dirty and state_path and sr:
        if rec:
            state[sr] = rec
        else:
            state.pop(sr, None)
        save_block_state(state_path, state)

    # 3. Trợ năng (a11y): block_all | block_tools | off
    a11y_mode = sec["a11y"]
    if a11y_mode != "off":
        _, o_a11y = _run_sh(sh, "settings get secure enabled_accessibility_services 2>/dev/null", 10)
        raw_a11y = (o_a11y or "").strip()
        if raw_a11y and raw_a11y.lower() != "null":
            svcs = [s.strip() for s in raw_a11y.split(":") if s.strip() and s.strip().lower() != "null"]
            if svcs:
                sys_pkgs = set()
                if a11y_mode == "block_all":
                    _, o_sys = _run_sh(sh, "pm list packages -s 2>/dev/null", 15)
                    sys_pkgs = {x.lower() for x in _parse_pkg_lines(o_sys)}
                kept = []
                removed_pkgs = []
                for sv in svcs:
                    if "/" not in sv:
                        kept.append(sv)
                        continue
                    pk_raw = sv.split("/", 1)[0].strip()
                    pk_l = pk_raw.lower()
                    if _is_a11y_kept(pk_l, a11y_mode, sys_pkgs, a11y_allow, allow):
                        kept.append(sv)
                    else:
                        if pk_raw and pk_raw not in removed_pkgs:
                            removed_pkgs.append(pk_raw)
                if removed_pkgs:
                    res["a11y_removed"] = list(removed_pkgs)
                    kept_safe = [s for s in kept if _SVC_SAFE_RE.fullmatch(s)]
                    if kept_safe:
                        joined = ":".join(kept_safe)
                        _run_sh(sh, f'settings put secure enabled_accessibility_services "{joined}"', 10)
                    else:
                        _run_sh(sh, 'settings put secure enabled_accessibility_services ""', 10)
                        _run_sh(sh, "settings put secure accessibility_enabled 0", 10)
                    fresh_pkgs = [pk for pk in removed_pkgs if _sec_dedup_allow(dedup_map, sr, "a11y", pk.lower(), nt)]
                    if fresh_pkgs:
                        events.append({"t": now_i, "serial": sr, "kind": "a11y", "pkgs": fresh_pkgs})
                        if rented:
                            _sec_notify(sh, sec_a11y_notify_msg(fresh_pkgs))
                            res["notified"].append("a11y")

    if events:
        res["events"] = events
        if sec_log_path:
            _append_jsonl(sec_log_path, events)

    return res
