# -*- coding: utf-8 -*-
# cb-gen: 2026121509
"""
cbblock.py — Hệ thống CHẶN Mạng xã hội · Trung tâm mua sắm · Game cờ bạc (Cloud Phone & Cloud Thật).

Thiết kế độc lập hoàn toàn (chỉ dùng thư viện chuẩn Python, KHÔNG phụ thuộc giả lập hay phần cứng máy thật):
  1. Danh sách chặn mặc định BẬT sẵn (có thể bật/tắt hoặc tuỳ chỉnh từ web Admin `settings.data.app_block`):
     - `social`   : Facebook, Messenger, FB Lite, TikTok, TikTok Lite, Douyin, Instagram, Threads, X/Twitter,
                    Zalo, Telegram, WhatsApp, Viber, Line, WeChat, QQ, Snapchat, Reddit, Pinterest, LinkedIn,
                    Bigo, Likee, Kwai, VK, Tumblr, Gapo, Lotus, Tinder, Bumble, Badoo, Xiaohongshu...
     - `shop`     : Shopee, ShopeePay, ShopeeFood, Lazada, Tiki, Sendo, TikTok Shop, Temu, Shein, AliExpress,
                    Alibaba, Taobao, Tmall, 1688, Pinduoduo, Amazon, eBay, Chợ Tốt, TGDD, ĐMX, BHX, FPT Shop,
                    CellphoneS, Hasaki, Con Cưng...
     - `gambling` : Sunwin, Go88, 789Club, HitClub, Rikvip, B52, Gemwin, ManClub, Win79, iWin, Yo88, Zowin,
                    Kubet, Jun88, Hi88, New88, 8Xbet, F8bet, 789bet, SHBet, MB66, OK9, W88, M88, Fun88,
                    188Bet, 1xBet, Bet365, Dafabet, Sbobet, Bong88, Tài Xỉu, Nổ Hũ, Xóc Đĩa, Lô Đề, Casino...
  2. Lớp bảo vệ an toàn (NEVER_BLOCK): tuyệt đối KHÔNG chặn hệ thống Android, Google Play/GMS/Chrome,
     CloudBlue, Magisk, Termux/MT/ZArchiver, và các game hợp lệ (Roblox, Garena, VNG, MiHoYo, Supercell...).
  3. Chặn đa tầng:
     - Tầng API (cpapi / real_api): chặn cài APK/XAPK/APKS/APKM (soi AndroidManifest.xml + tên file),
       chặn mở link / tải link / mở trang CH Play / mở app / clone app thuộc danh sách cấm.
     - Tầng thiết bị (`enforce_device`): tự dừng + gỡ cài đặt (`pm uninstall --user 0` ở mọi user/clone)
       + tắt (`pm disable-user --user 0`) mọi app cấm (chạy được cả máy CHƯA root lẫn ĐÃ root), dọn APK cấm
       trong /sdcard/Download, và chặn tên miền ở `/system/etc/hosts` (bind-mount + SELinux context +
       Magisk systemless hosts trên máy có root).
"""

import base64
import gzip
import hashlib
import json
import os
import re
import struct
import time
import urllib.parse
import zipfile

CBBLOCK_VER = "15/12h"

# ---------------------------------------------------------------------------
# 1. Lớp bảo vệ an toàn — TUYỆT ĐỐI KHÔNG CHẶN
# ---------------------------------------------------------------------------

NEVER_BLOCK_PKGS = frozenset({
    "android",
    "com.android.vending",
    "com.android.chrome",
    "com.android.settings",
    "com.android.systemui",
    "com.android.shell",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.webview",
    "com.google.android.youtube",
    "com.google.android.apps.nbu.files",
    "com.topjohnwu.magisk",
    "io.github.vvb2060.magisk",
    "me.bmax.apatch",
    "me.weishu.kernelsu",
    "vn.cloudblue.launcher",
    "vn.cloudblue.xoay",
    "vn.cloudblue.realguard",
    "com.termux",
    "bin.mt.plus",
    "bin.mt.plus.canary",
    "ru.zdevs.zarchiver",
    "ru.zdevs.zarchiver.pro",
    "com.rarlab.rar",
    "com.roblox.client",
    "com.tencent.ig",
    "com.pubg.imobile",
    "com.pubg.krmobile",
    "com.dts.freefireth",
    "com.dts.freefiremax",
    "com.mobile.legends",
    "com.miHoYo.GenshinImpact",
    "com.HoYoverse.hkrpgoversea",
    "com.HoYoverse.Nap",
})

NEVER_BLOCK_PREFIXES = (
    "com.android.",
    "com.google.android.",
    "com.samsung.",
    "com.sec.",
    "com.qualcomm.",
    "com.qti.",
    "com.mediatek.",
    "vn.cloudblue.",
    "shop.blueroblox.",
    "com.termux.",
    "com.roblox.",
    "com.garena.game.",
    "com.dts.freefire",
    "com.vng.",
    "com.miHoYo.",
    "com.HoYoverse.",
    "com.supercell.",
    "com.riotgames.",
    "com.mojang.",
    "com.activision.",
    "com.netease.",
    "com.epicgames.",
    "com.ea.",
    "com.king.",
    "com.playrix.",
    "com.innersloth.",
    "com.miniclip.",
    "com.gameloft.",
    "com.nianticlabs.",
    "com.konami.",
    "com.bandainamcoent.",
    "com.nexon.",
    "com.netmarble.",
    "com.com2us.",
    "com.pearlabyss.",
    "com.ncsoft.",
    "com.lilithgame.",
    "com.habby.",
    "com.plarium.",
    "com.kabam.",
    "com.igg.",
    "com.funplus.",
    "com.yostar.",
    "com.kurogame.",
    "com.levelinfinite.",
    "com.proximabeta.",
    "com.krafton.",
    "com.haegin.",
    "org.chromium.",
    "org.mozilla.",
)

NEVER_BLOCK_DOMAINS = frozenset({
    "localhost",
    "google.com",
    "googleapis.com",
    "gstatic.com",
    "googleusercontent.com",
    "gvt1.com",
    "gvt2.com",
    "ggpht.com",
    "android.com",
    "play.google.com",
    "youtube.com",
    "youtu.be",
    "roblox.com",
    "rbxcdn.com",
    "cloudblue.vn",
    "blueroblox.shop",
    "supabase.co",
    "github.com",
    "githubusercontent.com",
    "cloudflare.com",
    "garena.vn",
    "garena.com",
    "vnggames.com",
    "hoyoverse.com",
    "mihoyo.com",
    "supercell.com",
    "riotgames.com",
})

# ---------------------------------------------------------------------------
# 2. Danh sách chặn MẠNG XÃ HỘI (social)
# ---------------------------------------------------------------------------

SOCIAL_PKGS = frozenset({
    # Facebook & Messenger
    "com.facebook.katana",
    "com.facebook.lite",
    "com.facebook.orca",
    "com.facebook.mlite",
    "com.facebook.pages.app",
    "com.facebook.adsmanager",
    "com.facebook.work",
    "com.facebook.workchat",
    "com.facebook.talk",
    "com.facebook.groups",
    "com.facebook.moments",
    "com.facebook.creatorstudio",
    "com.facebook.wakizashi",
    "com.facebook.system",
    "com.facebook.appmanager",
    "com.facebook.services",
    # Instagram & Threads
    "com.instagram.android",
    "com.instagram.lite",
    "com.instagram.barcelona",
    "com.instagram.boomerang",
    "com.instagram.layout",
    "com.instagram.igtv",
    # TikTok / Douyin / Kwai / Likee / Bigo
    "com.zhiliaoapp.musically",
    "com.zhiliaoapp.musically.go",
    "com.ss.android.ugc.trill",
    "com.ss.android.ugc.trill.go",
    "com.ss.android.ugc.aweme",
    "com.ss.android.ugc.aweme.lite",
    "com.ss.android.ugc.live",
    "com.tiktok.lite.go",
    "com.ss.android.ugc.tiktok.livewallpaper",
    "com.kwai.video",
    "com.smile.gifmaker",
    "video.like",
    "video.like.lite",
    "sg.bigo.live",
    "sg.bigo.live.lite",
    # X / Twitter
    "com.twitter.android",
    "com.twitter.android.lite",
    # Zalo / Telegram / WhatsApp / Viber / Line / WeChat / QQ / Snapchat / Kakao
    "com.zing.zalo",
    "com.zing.zalo.beta",
    "org.telegram.messenger",
    "org.telegram.messenger.web",
    "org.telegram.plus",
    "org.thunderdog.challegram",
    "tw.nekomimi.nekogram",
    "com.whatsapp",
    "com.whatsapp.w4b",
    "com.viber.voip",
    "jp.naver.line.android",
    "com.linecorp.linelite",
    "com.tencent.mm",
    "com.tencent.mobileqq",
    "com.snapchat.android",
    "com.kakao.talk",
    # Reddit / Pinterest / LinkedIn / VK / Tumblr / Bluesky / Mastodon / VN Social / Dating
    "com.reddit.frontpage",
    "com.pinterest",
    "com.pinterest.twa",
    "com.linkedin.android",
    "com.linkedin.android.lite",
    "com.vkontakte.android",
    "com.tumblr",
    "xyz.blueskyweb.app",
    "org.joinmastodon.android",
    "vn.gapo.app",
    "vn.lotus.app",
    "com.tinder",
    "com.bumble.app",
    "com.badoo.mobile",
    "com.ftw_and_co.happn",
    "com.litmatch.app",
    "com.ometv.android",
    "com.azarlive.android",
    "com.xingin.xhs",
    "com.sina.weibo",
    "com.weico.international",
    "com.quora.android",
    "com.zhihu.android",
})

SOCIAL_PREFIXES = (
    "com.facebook.",
    "com.instagram.",
    "com.zhiliaoapp.musically",
    "com.ss.android.ugc.trill",
    "com.ss.android.ugc.aweme",
    "com.tiktok.",
    "com.twitter.android",
    "com.zing.zalo",
    "org.telegram.",
    "com.whatsapp",
    "com.snapchat.",
)

SOCIAL_DOMAINS = (
    # Facebook & Messenger
    "facebook.com", "www.facebook.com", "m.facebook.com", "mbasic.facebook.com",
    "web.facebook.com", "touch.facebook.com", "business.facebook.com", "adsmanager.facebook.com",
    "graph.facebook.com", "api.facebook.com", "b-graph.facebook.com", "b-api.facebook.com",
    "edge-mqtt.facebook.com", "mqtt-mini.facebook.com", "connect.facebook.net",
    "fb.com", "www.fb.com", "fb.me", "m.me", "fbcdn.net", "fbsbx.com",
    "messenger.com", "www.messenger.com", "m.messenger.com",
    # Instagram & Threads
    "instagram.com", "www.instagram.com", "m.instagram.com", "i.instagram.com",
    "api.instagram.com", "graph.instagram.com", "cdninstagram.com",
    "threads.net", "www.threads.net", "threads.com", "www.threads.com",
    # TikTok & Douyin & Kwai & Likee & Bigo
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
    "ads.tiktok.com", "business.tiktok.com", "tiktokv.com", "api.tiktokv.com",
    "api-h2.tiktokv.com", "api16-normal-c-alisg.tiktokv.com", "api19-normal-c-alisg.tiktokv.com",
    "api22-normal-c-alisg.tiktokv.com", "api16-core-c-alisg.tiktokv.com",
    "tiktokcdn.com", "tiktokcdn-us.com", "musical.ly", "byteoversea.com",
    "ibytedtos.com", "ibyteimg.com", "douyin.com", "www.douyin.com", "iesdouyin.com",
    "kwai.com", "www.kwai.com", "likee.video", "bigo.tv", "www.bigo.tv",
    # X / Twitter
    "x.com", "www.x.com", "mobile.x.com", "api.x.com",
    "twitter.com", "www.twitter.com", "mobile.twitter.com", "api.twitter.com", "t.co",
    # Zalo / Telegram / WhatsApp / Line / Viber / WeChat / Snapchat
    "zalo.me", "www.zalo.me", "chat.zalo.me", "id.zalo.me", "oa.zalo.me", "zalo.vn", "zaloapp.com",
    "telegram.org", "www.telegram.org", "web.telegram.org", "core.telegram.org", "t.me", "telegram.me",
    "whatsapp.com", "www.whatsapp.com", "web.whatsapp.com", "api.whatsapp.com", "wa.me", "whatsapp.net",
    "snapchat.com", "www.snapchat.com", "web.snapchat.com",
    "viber.com", "www.viber.com", "line.me", "wechat.com", "www.wechat.com", "wx.qq.com",
    # Other Social Networks
    "reddit.com", "www.reddit.com", "old.reddit.com",
    "pinterest.com", "www.pinterest.com",
    "linkedin.com", "www.linkedin.com",
    "vk.com", "www.vk.com", "m.vk.com",
    "tumblr.com", "www.tumblr.com",
    "bsky.app", "tinder.com", "www.tinder.com", "bumble.com", "badoo.com",
    "gapo.vn", "www.gapo.vn", "lotus.vn", "www.lotus.vn",
    "xiaohongshu.com", "www.xiaohongshu.com", "weibo.com", "www.weibo.com",
)

# ---------------------------------------------------------------------------
# 3. Danh sách chặn TRUNG TÂM MUA SẮM / THƯƠNG MẠI ĐIỆN TỬ (shop)
# ---------------------------------------------------------------------------

SHOP_PKGS = frozenset({
    # Shopee / ShopeePay / ShopeeFood
    "com.shopee.vn",
    "com.shopee.vn.lite",
    "com.shopee.lite",
    "com.shopee.sg",
    "com.shopee.id",
    "com.shopee.th",
    "com.shopee.ph",
    "com.shopee.my",
    "com.shopee.tw",
    "com.shopee.br",
    "com.shopee.cl",
    "com.shopee.co",
    "com.shopee.mx",
    "com.shopee.pl",
    "com.shopee.merchant",
    "com.shopee.partner",
    "com.shopee.foody.driver.vn",
    "com.shopeepay.vn",
    "com.beeasy.airpay",
    "com.garena.airpay.vn",
    "com.foody.vn.activity",
    "com.deliverynow.android",
    # Lazada
    "com.lazada.android",
    "com.lazada.android.lite",
    "com.lazada.seller",
    # Tiki / Sendo / Chợ Tốt / TikTok Shop Seller
    "vn.tiki.app.tikiandroid",
    "vn.tiki.seller",
    "com.sendo",
    "com.sendo.seller",
    "vn.chotot.activity",
    "com.zhiliaoapp.musically.seller",
    "com.tiktok.shop.seller",
    "com.ss.android.ugc.tiktok.seller",
    "com.bytedance.tiktok.seller",
    # Temu / Shein / AliExpress / Alibaba / Taobao / Tmall / 1688 / Pinduoduo / JD / Amazon / eBay
    "com.einnovation.temu",
    "com.zzkko",
    "com.alibaba.aliexpresshd",
    "com.alibaba.intl.android.apps.poseidon",
    "com.alibaba.wireless",
    "com.taobao.taobao",
    "com.taobao.litetao",
    "com.tmall.wireless",
    "com.xunmeng.pinduoduo",
    "com.jingdong.app.mall",
    "com.amazon.mShop.android.shopping",
    "com.amazon.windowshop",
    "com.ebay.mobile",
    "com.contextlogic.wish",
    "com.etsy.android",
    "com.walmart.android",
    "com.zalora.android",
    # Trung tâm mua sắm & chuỗi bán lẻ Việt Nam
    "com.mwg.tgdd",
    "com.mwg.dmx",
    "com.mwg.bhx",
    "com.tgdd.bhx",
    "vn.fptshop",
    "com.cellphones.app",
    "vn.hasaki.hasaki",
    "com.concung.app",
    "vn.vinid.app",
    "com.vincom.app",
    "vn.aeon.app",
    "vn.lottemart.app",
    "vn.lotte.speedl",
    "com.watsons.vn",
    "vn.guardian.app",
    "com.fahasa.android.fahasa",
    "vn.meta.app",
    "com.nguyenkim.app",
    "vn.mediamart.app",
    "com.dienmaycholon.app",
})

SHOP_PREFIXES = (
    "com.shopee.",
    "com.shopeepay.",
    "com.lazada.",
    "vn.tiki.",
    "com.sendo.",
    "com.einnovation.temu",
    "com.taobao.",
    "com.tmall.",
    "com.alibaba.aliexpress",
    "com.amazon.mShop",
    "com.ebay.",
)

SHOP_DOMAINS = (
    # Shopee
    "shopee.vn", "www.shopee.vn", "banhang.shopee.vn", "seller.shopee.vn", "mall.shopee.vn",
    "live.shopee.vn", "shope.ee", "shp.ee", "shopee.com", "www.shopee.com",
    "shopee.sg", "shopee.co.id", "shopee.co.th", "shopee.ph", "shopee.com.my",
    "shopee.tw", "shopee.com.br", "shopeepay.vn", "shopeefood.vn",
    "cf.shopee.vn", "deo.shopeemobile.com",
    # Lazada
    "lazada.vn", "www.lazada.vn", "m.lazada.vn", "pages.lazada.vn", "sellercenter.lazada.vn",
    "lzd.co", "lazada.com", "www.lazada.com", "lazada.sg", "lazada.co.id",
    "lazada.co.th", "lazada.com.ph", "lazada.com.my",
    # Tiki / Sendo / TikTok Shop / Chợ Tốt
    "tiki.vn", "www.tiki.vn", "sellercenter.tiki.vn",
    "sendo.vn", "www.sendo.vn", "ban.sendo.vn",
    "shop.tiktok.com", "seller-vn.tiktok.com", "seller.tiktok.com",
    "chotot.com", "www.chotot.com",
    # Quốc tế
    "temu.com", "www.temu.com", "shein.com", "www.shein.com", "vn.shein.com",
    "aliexpress.com", "www.aliexpress.com", "vi.aliexpress.com", "m.aliexpress.com",
    "alibaba.com", "www.alibaba.com", "taobao.com", "www.taobao.com", "world.taobao.com",
    "tmall.com", "www.tmall.com", "1688.com", "www.1688.com",
    "pinduoduo.com", "www.pinduoduo.com", "jd.com", "www.jd.com",
    "amazon.com", "www.amazon.com", "ebay.com", "www.ebay.com",
    "wish.com", "etsy.com", "zalora.vn",
    # Trung tâm mua sắm / bán lẻ VN
    "thegioididong.com", "www.thegioididong.com",
    "dienmayxanh.com", "www.dienmayxanh.com",
    "bachhoaxanh.com", "www.bachhoaxanh.com",
    "fptshop.com.vn", "www.fptshop.com.vn",
    "cellphones.com.vn", "www.cellphones.com.vn",
    "hasaki.vn", "www.hasaki.vn",
    "concung.com", "www.concung.com",
    "nguyenkim.com", "www.nguyenkim.com",
    "mediamart.vn", "dienmaycholon.vn", "fahasa.com", "www.fahasa.com",
    "meta.vn", "aeoneshop.com", "lottemart.vn",
)

# ---------------------------------------------------------------------------
# 4. Danh sách chặn GAME CỜ BẠC / CÁ CƯỢC / ĐỔI THƯỞNG (gambling)
# ---------------------------------------------------------------------------

GAMBLING_BRANDS = (
    "sunwin", "go88", "hitclub", "789club", "rikvip", "b52club", "b52game",
    "gemwin", "manclub", "win79", "iwin68", "iwinclub", "yo88", "zowin",
    "top88", "vicclub", "68gamebai", "88vin", "gamvip", "kubet", "ku11",
    "ku777", "jun88", "hi88", "new88", "f8bet", "shbet", "8xbet", "789bet",
    "mb66", "ok9", "j88", "vn88", "fb88", "bk8", "w88", "m88", "fun88",
    "188bet", "1xbet", "bet365", "dafabet", "sbobet", "bong88", "lode88",
    "sin88", "debet", "zbet", "sky88", "may88", "five88", "one88", "red88",
    "uk88", "oxbet", "sv388", "ae888", "s666", "qh88", "mu88", "tk88",
    "ee88", "bj88", "alo789", "sodo66", "v9bet", "88clb", "33win", "23win",
    "69vn", "77win", "99ok", "bet88", "good88", "king88", "luck8", "nohu90",
    "pg88", "rr88", "win55", "xoso66", "viva88", "dabet", "fabet", "mibet",
    "xo88", "vip79", "nhatvip", "sumvip", "socvip", "kingfun", "fa88",
    "dwin68", "kwin68", "twin68", "cf68", "sonclub", "bayvip", "nagavip",
    "bancah5", "banca30", "banca28", "bancaxeng", "nohu52", "nohu88", "nohu79",
    "taixiu88", "taixiumd5",
)

# Top thương hiệu cờ bạc phổ biến nhất để sinh danh sách tên miền /etc/hosts gọn nhẹ (< 60KB)
_GAMBLING_HOST_BRANDS = (
    "sunwin", "go88", "hitclub", "789club", "rikvip", "b52club", "gemwin",
    "manclub", "win79", "iwin68", "yo88", "zowin", "top88", "vicclub",
    "68gamebai", "kubet", "ku11", "jun88", "hi88", "new88", "f8bet",
    "shbet", "8xbet", "789bet", "mb66", "ok9", "w88", "m88", "fun88",
    "fb88", "vn88", "bk8", "188bet", "1xbet", "bet365", "dafabet",
    "sbobet", "bong88", "lode88", "debet", "sin88", "five88", "sv388",
    "ae888", "qh88", "bj88", "v9bet", "88clb", "33win", "nohu90",
)
_GAMBLING_TLDS = ("com", "net", "vn", "vip", "club", "win", "bet", "io", "me", "top", "org", "live", "pro")

GAMBLING_DOMAINS = tuple(
    d
    for b in _GAMBLING_HOST_BRANDS
    for tld in _GAMBLING_TLDS
    for d in (f"{b}.{tld}", f"www.{b}.{tld}")
)

GAMBLING_PKGS = frozenset({
    "com.sunwin.game", "com.go88.game", "com.hitclub.game", "com.789club.game",
    "com.rikvip.game", "com.b52.game", "com.iwin.game", "com.kubet.app",
    "com.bet365.bet365", "org.xbet.client1", "com.dafabet.sports",
    "com.w88.mobile", "com.fun88.app", "com.m88.app", "com.sbobet.app",
    "com.pokerstars.net", "com.ggpoker.app", "com.zynga.livepoker",
    "com.productmadness.hovmobile", "com.huuuge.casino.slots",
    "com.playtika.slotomania", "com.doubleugames.DoubleUCasino",
})

# Regex khớp tên gói / tên file / tên miền cờ bạc (chỉ chạy SAU khi đã loại NEVER_BLOCK)
_GAMBLING_GENERIC_RE = re.compile(
    r"(?:^|[._\-/])("
    r"tai[_.\-]?xiu|xoc[_.\-]?dia|no[_.\-]?hu|doi[_.\-]?thuong|"
    r"game[_.\-]?bai|danh[_.\-]?bai|nha[_.\-]?cai|ca[_.\-]?cuoc|"
    r"lo[_.\-]?de(?:88|online)?|xoso\d+|baccarat|roulette|blackjack|sicbo|"
    r"slot(?:machine|casino|omania|s?777|vip)|casinos?|"
    r"gambling|sportsbook|betting|poker(?:club|cash|stars|vip)|"
    r"banca(?:h5|30|28|88|79|99|vip|club|win|xeng|doithuong)|"
    r"tienlen[_.\-]?doi"
    r")(?:$|[._\-/\d])",
    re.I,
)

_GAMBLING_BRAND_RE = re.compile(
    r"(?:^|[._\-/])(" + "|".join(re.escape(b) for b in GAMBLING_BRANDS) + r")(?:$|[._\-/\d])",
    re.I,
)

# Regex nhận diện tên file APK bị đổi tên (ví dụ Facebook_v450.apk, TikTok.xapk, Shopee_VN.apk, Sunwin.apk)
_SOCIAL_FILE_RE = re.compile(
    r"(?:^|[._\-\s])(facebook|fb[_.\-]?lite|messenger|instagram|threads|tiktok|douyin|"
    r"zalo|telegram|whatsapp|snapchat|twitter|viber|wechat|bigo|likee|kwai|tinder|bumble)(?:$|[._\-\s\d])",
    re.I,
)
_SHOP_FILE_RE = re.compile(
    r"(?:^|[._\-\s])(shopee|shopeepay|shopeefood|lazada|tiki|sendo|temu|shein|"
    r"aliexpress|alibaba|taobao|tmall|pinduoduo|chotot|thegioididong|dienmayxanh|bachhoaxanh)(?:$|[._\-\s\d])",
    re.I,
)

CATEGORY_LABEL = {
    "social": "Mạng xã hội",
    "shop": "Trung tâm mua sắm / TMĐT",
    "gambling": "Game cờ bạc / cá cược",
    "custom": "Danh sách chặn riêng của quản trị",
}

DEFAULT_POLICY = {
    "on": True,
    "social": True,
    "shop": True,
    "gambling": True,
    "hosts": True,
    "extra_pkgs": [],
    "extra_domains": [],
    "allow_pkgs": [],
    "allow_domains": [],
}

# ---------------------------------------------------------------------------
# 5. Đọc / chuẩn hoá chính sách chặn (settings.data.app_block)
# ---------------------------------------------------------------------------

def _split_list(val) -> list:
    if isinstance(val, (list, tuple, set)):
        raw = [str(x).strip().lower() for x in val]
    elif isinstance(val, str):
        raw = [x.strip().lower() for x in re.split(r"[\s,;]+", val)]
    else:
        return []
    out = []
    seen = set()
    for x in raw:
        if x and len(x) <= 128 and x not in seen:
            seen.add(x)
            out.append(x)
    return out[:500]


def normalize_policy(raw=None) -> dict:
    """Chuẩn hoá cấu hình settings.data.app_block. Thiếu / None → BẬT MẶC ĐỊNH cả 3 nhóm."""
    p = dict(DEFAULT_POLICY)
    if raw is False:
        p["on"] = False
        return p
    if not isinstance(raw, dict):
        return p
    if "on" in raw:
        p["on"] = bool(raw["on"])
    for k in ("social", "shop", "gambling", "hosts"):
        if k in raw:
            p[k] = bool(raw[k])
    for k in ("extra_pkgs", "extra_domains", "allow_pkgs", "allow_domains"):
        if k in raw:
            p[k] = _split_list(raw[k])
    return p


def policy_file(home: str = "") -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(b, "logs", "cbblock-policy.json")


def save_policy_cache(policy: dict, home: str = "") -> str:
    fp = policy_file(home)
    norm = normalize_policy(policy)
    try:
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        tmp = fp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"at": time.time(), "ver": CBBLOCK_VER, "policy": norm}, fh, ensure_ascii=False)
        os.replace(tmp, fp)
    except OSError:
        pass
    return fp


def load_policy_cache(home: str = "", env_cfg: dict = None) -> dict:
    """Đọc chính sách đã đồng bộ xuống đĩa; nếu CB_BLOCK=0 trong cloudphone.conf thì tắt riêng máy chủ đó."""
    if isinstance(env_cfg, dict):
        ov = str(env_cfg.get("CB_BLOCK", "")).strip().lower()
        if ov in ("0", "false", "no", "off"):
            return normalize_policy({"on": False})
    fp = policy_file(home)
    try:
        with open(fp, encoding="utf-8") as fh:
            j = json.load(fh)
        if isinstance(j, dict) and isinstance(j.get("policy"), dict):
            return normalize_policy(j["policy"])
    except Exception:
        pass
    return normalize_policy(None)


# ---------------------------------------------------------------------------
# 6. Hàm kiểm tra gói (package), tên miền (domain), URL, tên file & file APK
# ---------------------------------------------------------------------------

_NEVER_BLOCK_PKGS_L = frozenset(x.lower() for x in NEVER_BLOCK_PKGS)
_NEVER_BLOCK_PREFIXES_L = tuple(x.lower() for x in NEVER_BLOCK_PREFIXES)
_SOCIAL_PKGS_L = frozenset(x.lower() for x in SOCIAL_PKGS)
_SOCIAL_PREFIXES_L = tuple(x.lower() for x in SOCIAL_PREFIXES)
_SHOP_PKGS_L = frozenset(x.lower() for x in SHOP_PKGS)
_SHOP_PREFIXES_L = tuple(x.lower() for x in SHOP_PREFIXES)
_GAMBLING_PKGS_L = frozenset(x.lower() for x in GAMBLING_PKGS)


def _is_never_block_pkg(pkg_l: str, allow_pkgs: set) -> bool:
    if not pkg_l:
        return True
    if pkg_l in allow_pkgs or pkg_l in _NEVER_BLOCK_PKGS_L:
        return True
    # Lưu ý: com.facebook.* / com.shopee.* / com.zing.zalo không nằm trong NEVER_BLOCK_PREFIXES
    for pre in _NEVER_BLOCK_PREFIXES_L:
        if pkg_l.startswith(pre):
            return True
    return False


def _is_never_block_domain(host_l: str, allow_domains: set) -> bool:
    if not host_l:
        return True
    for d in allow_domains:
        if host_l == d or host_l.endswith("." + d):
            return True
    for d in NEVER_BLOCK_DOMAINS:
        if host_l == d or host_l.endswith("." + d):
            return True
    return False


def check_package(pkg: str, cfg=None) -> tuple:
    """Kiểm tra tên gói Android → (blocked: bool, category: str, reason: str)."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return False, "", ""
    pk = (pkg or "").strip().lower()
    if not pk:
        return False, "", ""
    allow = set(p["allow_pkgs"])
    if _is_never_block_pkg(pk, allow):
        return False, "", ""
    # 1. Danh sách chặn thêm của Admin
    for ep in p["extra_pkgs"]:
        if pk == ep or (ep.endswith(".") and pk.startswith(ep)) or pk.startswith(ep + "."):
            return True, "custom", f"Ứng dụng bị chặn ({CATEGORY_LABEL['custom']}): {pkg}"
    # 2. Khớp chính xác trước (ví dụ com.tiktok.shop.seller thuộc nhóm shop kể cả khi tắt social)
    if p["shop"] and pk in _SHOP_PKGS_L:
        return True, "shop", f"Chặn {CATEGORY_LABEL['shop']} ({pkg}) theo chính sách CloudBlue."
    if p["social"] and pk in _SOCIAL_PKGS_L:
        return True, "social", f"Chặn {CATEGORY_LABEL['social']} ({pkg}) theo chính sách CloudBlue."
    if p["gambling"] and pk in _GAMBLING_PKGS_L:
        return True, "gambling", f"Chặn {CATEGORY_LABEL['gambling']} ({pkg}) theo chính sách CloudBlue."
    # 3. Khớp tiền tố & mẫu regex
    if p["shop"] and any(pk.startswith(pre) for pre in _SHOP_PREFIXES_L):
        return True, "shop", f"Chặn {CATEGORY_LABEL['shop']} ({pkg}) theo chính sách CloudBlue."
    if p["social"] and any(pk.startswith(pre) for pre in _SOCIAL_PREFIXES_L):
        return True, "social", f"Chặn {CATEGORY_LABEL['social']} ({pkg}) theo chính sách CloudBlue."
    if p["gambling"] and (_GAMBLING_GENERIC_RE.search(pk) or _GAMBLING_BRAND_RE.search(pk)):
        return True, "gambling", f"Chặn {CATEGORY_LABEL['gambling']} ({pkg}) theo chính sách CloudBlue."
    return False, "", ""


def _base_domains_for(domains_tuple) -> set:
    bases = set()
    for d in domains_tuple:
        dl = d.lower().strip(".")
        if dl.startswith("www."):
            dl = dl[4:]
        if dl:
            bases.add(dl)
    return bases


_SOCIAL_BASE_DOMAINS = frozenset(_base_domains_for(SOCIAL_DOMAINS))
_SHOP_BASE_DOMAINS = frozenset(_base_domains_for(SHOP_DOMAINS))
_GAMBLING_BASE_DOMAINS = frozenset(_base_domains_for(GAMBLING_DOMAINS))


def _host_matches_set(host_l: str, dom_set: frozenset) -> bool:
    if host_l in dom_set:
        return True
    parts = host_l.split(".")
    for i in range(1, len(parts) - 1):
        sub = ".".join(parts[i:])
        if sub in dom_set:
            return True
    return False


def check_domain(host: str, cfg=None) -> tuple:
    """Kiểm tra tên miền → (blocked: bool, category: str, reason: str)."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return False, "", ""
    h = (host or "").strip().lower().strip(".")
    if ":" in h and not h.startswith("["):
        h = h.split(":", 1)[0]
    if not h:
        return False, "", ""
    allow = set(p["allow_domains"])
    if _is_never_block_domain(h, allow):
        return False, "", ""
    for ed in p["extra_domains"]:
        ed_c = ed.lstrip(".")
        if h == ed_c or h.endswith("." + ed_c):
            return True, "custom", f"Tên miền bị chặn ({CATEGORY_LABEL['custom']}): {h}"
    if p["social"] and _host_matches_set(h, _SOCIAL_BASE_DOMAINS):
        return True, "social", f"Chặn {CATEGORY_LABEL['social']} ({h}) theo chính sách CloudBlue."
    if p["shop"] and _host_matches_set(h, _SHOP_BASE_DOMAINS):
        return True, "shop", f"Chặn {CATEGORY_LABEL['shop']} ({h}) theo chính sách CloudBlue."
    if p["gambling"]:
        if _host_matches_set(h, _GAMBLING_BASE_DOMAINS) or _GAMBLING_GENERIC_RE.search(h) or _GAMBLING_BRAND_RE.search(h):
            return True, "gambling", f"Chặn {CATEGORY_LABEL['gambling']} ({h}) theo chính sách CloudBlue."
    return False, "", ""


def check_url(url: str, cfg=None) -> tuple:
    """Kiểm tra đường dẫn URL (kể cả link Play Store market:// hoặc play.google.com/store/apps/details?id=...)."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return False, "", ""
    u = (url or "").strip()
    if not u:
        return False, "", ""
    try:
        pr = urllib.parse.urlparse(u)
    except Exception:
        return False, "", ""
    host = (pr.hostname or "").lower()
    # Kiểm link CH Play / APKPure / APKCombo chứa id=<pkg>
    qs = urllib.parse.parse_qs(pr.query or "")
    for key in ("id", "pkg", "package", "app"):
        for val in qs.get(key, ()):
            blk, cat, rsn = check_package(val, p)
            if blk:
                return True, cat, rsn
    # Kiểm đường dẫn dạng /com.facebook.katana hoặc tên file .apk ở cuối URL
    for seg in (pr.path or "").split("/"):
        if "." in seg and re.fullmatch(r"[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+", seg):
            blk, cat, rsn = check_package(seg, p)
            if blk:
                return True, cat, rsn
        if seg.lower().endswith((".apk", ".xapk", ".apks", ".apkm")):
            blk, cat, rsn = check_filename(seg, p)
            if blk:
                return True, cat, rsn
    return check_domain(host, p)


def check_filename(filename: str, cfg=None) -> tuple:
    """Kiểm tra tên file APK/XAPK tải về hoặc tải lên."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return False, "", ""
    fn = os.path.basename(filename or "").strip()
    if not fn:
        return False, "", ""
    stem = re.sub(r"\.(apk|xapk|apks|apkm)$", "", fn, flags=re.I)
    # Nếu tên file chính là tên gói (vd com.facebook.katana.apk)
    if re.fullmatch(r"[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+", stem):
        blk, cat, rsn = check_package(stem, p)
        if blk:
            return True, cat, rsn
    # Nếu tên file trùng allow_pkgs
    sl = stem.lower()
    for al in p["allow_pkgs"]:
        if al and al in sl:
            return False, "", ""
    if p["social"] and _SOCIAL_FILE_RE.search(stem):
        return True, "social", f"Chặn tệp {CATEGORY_LABEL['social']} ({fn}) theo chính sách CloudBlue."
    if p["shop"] and _SHOP_FILE_RE.search(stem):
        return True, "shop", f"Chặn tệp {CATEGORY_LABEL['shop']} ({fn}) theo chính sách CloudBlue."
    if p["gambling"] and (_GAMBLING_GENERIC_RE.search(stem) or _GAMBLING_BRAND_RE.search(stem)):
        return True, "gambling", f"Chặn tệp {CATEGORY_LABEL['gambling']} ({fn}) theo chính sách CloudBlue."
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
    """Trích xuất danh sách package name từ file .apk / .xapk / .apks / .apkm."""
    pkgs = []
    seen = set()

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
            # Gói XAPK / APKS / APKM chứa nhiều .apk bên trong → đọc tối đa 4 apk đầu tiên (ưu tiên base.apk)
            inner = [n for n in names if n.lower().endswith(".apk")]
            inner.sort(key=lambda n: (0 if os.path.basename(n).lower() in ("base.apk", "base-master.apk") else 1, len(n)))
            for nm in inner[:4]:
                try:
                    raw_apk = z.read(nm)
                    import io
                    with zipfile.ZipFile(io.BytesIO(raw_apk)) as iz:
                        if "AndroidManifest.xml" in iz.namelist():
                            _add(_parse_axml_package(iz.read("AndroidManifest.xml")))
                except Exception:
                    continue
    except Exception:
        pass
    return pkgs


def inspect_apk_file(path: str, filename: str = "", cfg=None) -> tuple:
    """Soi gói APK/XAPK/APKS/APKM trước khi cài → (blocked: bool, category: str, reason: str, pkg: str)."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return False, "", "", ""
    pkgs = extract_apk_packages(path) if path and os.path.isfile(path) else []
    for pk in pkgs:
        blk, cat, rsn = check_package(pk, p)
        if blk:
            return True, cat, rsn, pk
    # Nếu gói nằm trong allow_pkgs hoặc NEVER_BLOCK → bỏ qua kiểm tên file (tránh chặn nhầm Roblox đổi tên)
    allow = set(p["allow_pkgs"])
    if pkgs and all(_is_never_block_pkg(pk.lower(), allow) for pk in pkgs):
        return False, "", "", pkgs[0]
    fn = filename or (os.path.basename(path) if path else "")
    blk, cat, rsn = check_filename(fn, p)
    if blk:
        return True, cat, rsn, (pkgs[0] if pkgs else "")
    return False, "", "", (pkgs[0] if pkgs else "")


# ---------------------------------------------------------------------------
# 7. Sinh nội dung /system/etc/hosts và danh sách gói cho cbguard
# ---------------------------------------------------------------------------

def build_hosts_text(cfg=None) -> tuple:
    """Trả về (hosts_text: str, short_hash: str, domain_count: int)."""
    p = normalize_policy(cfg)
    if not p["on"] or not p["hosts"]:
        return "", "", 0
    allow = set(p["allow_domains"])
    doms = []
    seen = set()

    def _add_list(seq):
        for d in seq:
            dl = (d or "").strip().lower().strip(".")
            if not dl or "." not in dl or dl in seen:
                continue
            if not re.fullmatch(r"[a-z0-9][a-z0-9.\-]{1,120}[a-z0-9]", dl):
                continue
            if _is_never_block_domain(dl, allow):
                continue
            seen.add(dl)
            doms.append(dl)

    if p["social"]:
        _add_list(SOCIAL_DOMAINS)
    if p["shop"]:
        _add_list(SHOP_DOMAINS)
    if p["gambling"]:
        _add_list(GAMBLING_DOMAINS)
    _add_list(p["extra_domains"])
    doms.sort()
    body = "\n".join(f"0.0.0.0 {d}" for d in doms)
    h = hashlib.sha1(body.encode("utf-8")).hexdigest()[:12]
    header = (
        f"# cb-block-hash:{h} ver:{CBBLOCK_VER} n:{len(doms)}\n"
        "127.0.0.1 localhost\n"
        "::1 ip6-localhost\n"
    )
    return header + body + "\n", h, len(doms)


def build_guard_pkgs_text(cfg=None) -> str:
    """Danh sách gói chặn chính xác (1 dòng / gói) đẩy xuống /data/local/tmp/cb_block_pkgs cho cbguard máy thật."""
    p = normalize_policy(cfg)
    if not p["on"]:
        return ""
    allow = set(p["allow_pkgs"])
    pkgs = set()
    if p["social"]:
        pkgs.update(SOCIAL_PKGS)
    if p["shop"]:
        pkgs.update(SHOP_PKGS)
    if p["gambling"]:
        pkgs.update(GAMBLING_PKGS)
    for ep in p["extra_pkgs"]:
        if ep and not ep.endswith("."):
            pkgs.add(ep)
    clean = sorted(pk for pk in pkgs if not _is_never_block_pkg(pk, allow))
    return "\n".join(clean) + ("\n" if clean else "")


# ---------------------------------------------------------------------------
# 8. Thực thi trên 1 thiết bị Android (chạy chung cho cả Cloud Phone & Cloud Thật)
# ---------------------------------------------------------------------------

def _sh_run_root(sh, inner_cmd: str, is_uid0: bool, has_su: bool, timeout: int = 25):
    if is_uid0:
        return sh(inner_cmd, timeout)
    if has_su:
        q = inner_cmd.replace("'", "'\\''")
        return sh(f"su -c '{q}'", timeout)
    return 1, "no-root"


def enforce_device(sh, cfg=None, apply_hosts: bool = True, clean_downloads: bool = True, push_guard_list: bool = False) -> dict:
    """Thực thi chính sách chặn trên 1 máy Android qua callable `sh(cmd, timeout=30) -> (code, out)`.

    Hoạt động an toàn cho cả máy CHƯA root lẫn ĐÃ root:
      - Quét gói đang bật (`pm list packages -e`) → gỡ cài đặt (`pm uninstall --user 0` ở mọi user/clone)
        + tắt (`pm disable-user --user 0`) + dừng (`am force-stop`) các gói cấm.
      - Quét `/sdcard/Download` xoá file APK/XAPK cấm.
      - Nếu máy có root và `hosts=True`: ghi `/data/local/tmp/cb_hosts` + bind-mount lên `/system/etc/hosts`
        (kèm `chcon u:object_r:system_file:s0` cho SELinux Android 10–15 + chép vào Magisk hosts nếu có).
      - Nếu chính sách đang TẮT (`on=False`): gỡ bind-mount `/system/etc/hosts` & xoá `/data/local/tmp/cb_block_pkgs`.
    """
    p = normalize_policy(cfg)
    res = {
        "on": bool(p["on"]),
        "removed": [],
        "dl_removed": [],
        "hosts_ok": False,
        "hosts_domains": 0,
        "hosts_skipped": False,
        "rooted": False,
        "err": "",
    }
    if not p["on"]:
        # Gỡ chặn khi Admin tắt công tắc
        _c, id_out = sh("id 2>/dev/null; su -c id 2>/dev/null || true", 10)
        is_uid0 = "uid=0(" in (id_out.splitlines()[0] if id_out.splitlines() else "")
        has_su = "uid=0(" in id_out
        if is_uid0 or has_su:
            _sh_run_root(
                sh,
                "umount /system/etc/hosts 2>/dev/null || true; "
                "rm -f /data/local/tmp/cb_hosts /data/local/tmp/cb_block_pkgs 2>/dev/null || true",
                is_uid0,
                has_su,
                15,
            )
        else:
            sh("rm -f /data/local/tmp/cb_block_pkgs 2>/dev/null || true", 10)
        return res

    # 1. Quét toàn bộ gói đang bật trên máy (nhanh ~30ms)
    code, pk_out = sh("pm list packages -e 2>/dev/null || pm list packages 2>/dev/null", 20)
    if code != 0 and not pk_out:
        res["err"] = "pm-fail"
        return res
    installed = []
    for ln in (pk_out or "").splitlines():
        ln = ln.strip()
        if ln.startswith("package:"):
            pk = ln[8:].strip()
            if pk:
                installed.append(pk)

    blocked = []
    for pk in installed:
        blk, cat, _rsn = check_package(pk, p)
        if blk:
            blocked.append((pk, cat))

    if blocked:
        # Gỡ & tắt hàng loạt trên cả user 0 lẫn mọi hồ sơ CloneTab
        cmds = [
            "US=$(pm list users 2>/dev/null | sed -n 's/.*UserInfo{\\([0-9]*\\):.*/\\1/p'); [ -n \"$US\" ] || US=0"
        ]
        for pk, _cat in blocked:
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,128}", pk):
                continue
            cmds.append(
                f"am force-stop {pk} >/dev/null 2>&1; "
                f"pm clear {pk} >/dev/null 2>&1; "
                f"for u in $US; do "
                f"pm uninstall --user $u {pk} >/dev/null 2>&1; "
                f"pm disable-user --user $u {pk} >/dev/null 2>&1; "
                f"done; "
                f"pm uninstall {pk} >/dev/null 2>&1; "
                f"pm hide {pk} >/dev/null 2>&1"
            )
            res["removed"].append(pk)
        sh("; ".join(cmds) + "; true", 45)

    # 2. Dọn APK bị cấm nằm trong thư mục Download
    if clean_downloads:
        _cd, dl_out = sh(
            "ls -1 /sdcard/Download /sdcard/Downloads 2>/dev/null | grep -iE '\\.(apk|xapk|apks|apkm)$' | head -n 80",
            15,
        )
        rm_files = []
        for fn in (dl_out or "").splitlines():
            fn = fn.strip()
            if not fn or "/" in fn or ".." in fn:
                continue
            blk, _cat, _rsn = check_filename(fn, p)
            if blk:
                rm_files.append(fn)
        if rm_files:
            parts = []
            for fn in rm_files:
                qfn = "'" + fn.replace("'", "'\\''") + "'"
                parts.append(f"rm -f /sdcard/Download/{qfn} /sdcard/Downloads/{qfn} 2>/dev/null")
            sh("; ".join(parts) + "; true", 20)
            res["dl_removed"] = rm_files

    # 3. Đẩy danh sách gói cho cbguard (máy thật)
    if push_guard_list:
        gtxt = build_guard_pkgs_text(p)
        gh = hashlib.sha1(gtxt.encode("utf-8")).hexdigest()[:10]
        _cg, cur_gh = sh("head -n 1 /data/local/tmp/cb_block_pkgs 2>/dev/null", 10)
        if f"#cb:{gh}" not in (cur_gh or ""):
            payload = f"#cb:{gh}\n" + gtxt
            b64 = base64.b64encode(gzip.compress(payload.encode("utf-8"))).decode("ascii")
            sh(f"printf '%s' '{b64}' | base64 -d | gzip -dc > /data/local/tmp/cb_block_pkgs.tmp && mv -f /data/local/tmp/cb_block_pkgs.tmp /data/local/tmp/cb_block_pkgs", 20)

    # 4. Chặn tên miền qua /system/etc/hosts (cần root — Cloud Phone & Cloud Thật đã root)
    if apply_hosts and p["hosts"]:
        htxt, hhash, hcnt = build_hosts_text(p)
        res["hosts_domains"] = hcnt
        if htxt and hhash:
            _ch, cur_head = sh("head -n 1 /system/etc/hosts 2>/dev/null", 10)
            if f"cb-block-hash:{hhash}" in (cur_head or ""):
                res["hosts_ok"] = True
                res["hosts_skipped"] = True
            else:
                _ci, id_out = sh("id 2>/dev/null; su -c id 2>/dev/null || true", 10)
                lines = [x.strip() for x in (id_out or "").splitlines() if x.strip()]
                is_uid0 = bool(lines and "uid=0(" in lines[0])
                has_su = any("uid=0(" in x for x in lines)
                res["rooted"] = is_uid0 or has_su
                if res["rooted"]:
                    gz_b64 = base64.b64encode(gzip.compress(htxt.encode("utf-8"))).decode("ascii")
                    # Chia nhỏ theo lát 3000 ký tự để tránh giới hạn độ dài dòng lệnh trên Android cũ
                    sh("rm -f /data/local/tmp/cb_hosts.gz.b64", 10)
                    for i in range(0, len(gz_b64), 3000):
                        chunk = gz_b64[i:i + 3000]
                        sh(f"printf '%s' '{chunk}' >> /data/local/tmp/cb_hosts.gz.b64", 15)
                    sh(
                        "base64 -d /data/local/tmp/cb_hosts.gz.b64 | gzip -dc > /data/local/tmp/cb_hosts && "
                        "rm -f /data/local/tmp/cb_hosts.gz.b64",
                        20,
                    )
                    mount_cmd = (
                        "chmod 644 /data/local/tmp/cb_hosts 2>/dev/null; "
                        "chcon u:object_r:system_file:s0 /data/local/tmp/cb_hosts 2>/dev/null || true; "
                        "umount /system/etc/hosts 2>/dev/null || true; "
                        "(mount -o bind /data/local/tmp/cb_hosts /system/etc/hosts 2>/dev/null || "
                        "cp /data/local/tmp/cb_hosts /system/etc/hosts 2>/dev/null || true); "
                        "if [ -d /data/adb/modules/hosts/system/etc ]; then "
                        "cp /data/local/tmp/cb_hosts /data/adb/modules/hosts/system/etc/hosts 2>/dev/null || true; fi; "
                        "head -n 1 /system/etc/hosts 2>/dev/null"
                    )
                    _cm, mout = _sh_run_root(sh, mount_cmd, is_uid0, has_su, 25)
                    res["hosts_ok"] = f"cb-block-hash:{hhash}" in (mout or "")
    return res
