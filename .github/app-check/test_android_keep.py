# -*- coding: utf-8 -*-
"""Kiểm tĩnh tính năng xoay ô "Xem tất cả" (WallGrid) + giữ kết nối máy vừa rời 5 phút (StreamPool + KeepService)
   trên app Android (04/12d).
   Chạy:  python test_android_keep.py [thư mục gốc repo]"""
import os, re, sys, xml.etree.ElementTree as ET
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
APP_DIR = os.path.join(ROOT, "android-app", "app", "src")
JAVA_DIR = os.path.join(APP_DIR, "main", "java", "shop", "blueroblox", "app")

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])

def read_text(path):
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""

def extract_method(src, sig):
    i = src.find(sig)
    if i < 0: return ""
    j = src.find("{", i)
    if j < 0: return ""
    depth = 0
    for k in range(j, len(src)):
        ch = src[k]
        if ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return ""

def brace_balance(src):
    tok = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', re.S)
    s = tok.sub("", src)
    return s.count("{") - s.count("}")

wall = read_text(os.path.join(JAVA_DIR, "WallGrid.java"))
live = read_text(os.path.join(JAVA_DIR, "LivePreview.java"))
main = read_text(os.path.join(JAVA_DIR, "MainActivity.java"))
ctrl = read_text(os.path.join(JAVA_DIR, "ControlActivity.java"))
multi = read_text(os.path.join(JAVA_DIR, "MultiActivity.java"))
cli = read_text(os.path.join(JAVA_DIR, "StreamClient.java"))
pool = read_text(os.path.join(JAVA_DIR, "StreamPool.java"))
keep = read_text(os.path.join(JAVA_DIR, "KeepService.java"))

man_main = read_text(os.path.join(APP_DIR, "main", "AndroidManifest.xml"))
man_play = read_text(os.path.join(APP_DIR, "play", "AndroidManifest.xml"))
man_web = read_text(os.path.join(APP_DIR, "web", "AndroidManifest.xml"))

print("1. WallGrid.java + LivePreview.java — hướng ô lưới 'Xem tất cả'")
ck("WallGrid.java tồn tại và kế thừa ViewGroup", "class WallGrid extends ViewGroup" in wall)
ck("WallGrid có ngưỡng trễ (hysteresis) 1.1", "1.1" in wall and "w > h * 1.1" in wall and "h > w * 1.1" in wall)
ck('WallGrid dùng khoá prefs "wor_" và lưu "l" / "p"', '"wor_"' in wall and '"l"' in wall and '"p"' in wall)
ck("WallGrid có quy tắc dọc (16/9), ngang gộp 2 cột (9/16), nhảy hàng khi không vừa",
   "Math.min(2, c)" in wall and "* 16 / 9" in wall and "* 9 / 16" in wall and "col + span > c" in wall)
set_land = extract_method(wall, "boolean setLand(")
ck("WallGrid.setLand đổi hướng tại chỗ + requestLayout() không dựng lại",
   bool(set_land) and "requestLayout()" in set_land)
ck("LivePreview ghi đè onVideoSize(int w, int h) và báo lên callback",
   "@Override public void onVideoSize(int w, int h)" in live and "sizeListener" in live)

print("2. MainActivity / ControlActivity / MultiActivity — nối WallGrid và lưu hướng")
fill_grid = extract_method(main, "private void fillGrid()")
ck("MainActivity.fillGrid dùng WallGrid cho các ô Cloud Phone (giữ nguyên VPS)",
   "new WallGrid(" in fill_grid and "wall.addCell(" in fill_grid and "PcVps.gridItems()" in fill_grid)
ck("MainActivity nối onPreviewSize gọi WallGrid.orientOf + saveOrient + setLand",
   "onPreviewSize" in main and "WallGrid.orientOf(" in main and "WallGrid.saveOrient(" in main and "wg.setLand(" in main)
vid_sized = extract_method(ctrl, "private void videoSized(")
ck("ControlActivity.videoSized lưu hướng wor_<id> qua WallGrid.saveOrient",
   "WallGrid.saveOrient(" in vid_sized, vid_sized)
multi_sz = extract_method(multi, "@Override public void onVideoSize(")
ck("MultiActivity.onVideoSize lưu hướng wor_<id> qua WallGrid.saveOrient",
   "WallGrid.saveOrient(" in multi_sz, multi_sz)

print("3. StreamClient.java — đổi listener, nhớ trạng thái, không nối lại khi parked")
ck("StreamClient có volatile Listener ui và setListener(Listener)",
   "volatile Listener ui" in cli and "public void setListener(Listener" in cli)
ck("StreamClient có setParked(boolean) và ghi nhớ endpoint/welcome/size",
   "public void setParked(boolean" in cli and "lastEndpoint()" in cli and "lastWelcome()" in cli and "lastWidth()" in cli and "lastHeight()" in cli)
run_fn = extract_method(cli, "private void run()")
ck('StreamClient.run không tự nối lại khi parked (dừng và báo PARKED_LOST / mã lỗi)',
   'if (parked)' in run_fn and '"PARKED_LOST"' in run_fn and run_fn.count("if (parked)") >= 4, run_fn[:300])
ck("StreamClient.run khi parked bắt Stop (KICKED…) không retry AUTH",
   "catch (Stop e)" in run_fn and "if (parked) { stop(e.code, e.msg); break; }" in run_fn)

print("4. StreamPool.java — TTL 5 phút, tối đa 3 máy, quét 15 giây, xoá im lặng khi KICKED")
ck("StreamPool TTL 5 phút (5 * 60_000L), tối đa 3 máy (MAX_PARKED = 3), quét 15s",
   "5 * 60_000L" in pool and "MAX_PARKED = 3" in pool and "15_000L" in pool)
park_fn = extract_method(pool, "static boolean park(Context c, String id, StreamClient client, JSONObject phoneMeta)")
ck("StreamPool.park tách màn (setVideoSink(null)), setParked(true), đổi listener, chế độ nhẹ limit(10, 300)",
   "setVideoSink(null)" in park_fn and "setParked(true)" in park_fn and "setListener(" in park_fn and "limit(10, 300)" in park_fn)
ck("StreamPool.park đuổi máy đậu lâu nhất (old.close()) khi quá MAX_PARKED",
   "POOL.size() > MAX_PARKED" in park_fn and "old.close()" in park_fn)
pl_fn = extract_method(pool, "private static StreamClient.Listener parkedListener(")
ck("parkedListener khi onStopped (KICKED / mất mạng) xoá im lặng khỏi POOL + close(), không toast",
   "POOL.remove(id)" in pl_fn and "cli.close()" in pl_fn and "toast" not in pl_fn.lower())
ck("StreamPool có ActivityLifecycleCallbacks đếm Activity để bật/tắt KeepService",
   "registerActivityLifecycleCallbacks" in pool and "KeepService.start(" in pool and "KeepService.stop(" in pool)

print("5. ControlActivity + MainActivity — park / adopt / closeAll / công tắc cài đặt")
conn_fn = extract_method(ctrl, "private void connect()")
adopt_fn = extract_method(ctrl, "private void adopt(")
park_ctrl = extract_method(ctrl, "private void parkStream()")
on_pause = extract_method(ctrl, "@Override protected void onPause()")
on_load = extract_method(ctrl, "private void load()")
main_dest = extract_method(main, "@Override protected void onDestroy()")
ck("ControlActivity.connect ưu tiên StreamPool.take(id) rồi adopt",
   "StreamPool.take(id)" in conn_fn and "adopt(e)" in conn_fn)
ck("ControlActivity.adopt gắn lại màn, trả limit(0,0), xin keyframe, phát lại endpoint/welcome, ẩn veil",
   all(x in adopt_fn for x in ("setParked(false)", "setListener(net)", "screen.attach(client)",
                               "screen.onVideoFormat(", "limit(0, 0)", "requestKeyframe()",
                               "net.onEndpoint(", "net.onWelcome(", "veil.setVisibility(View.GONE)")), adopt_fn)
ck("ControlActivity.parkStream gọi macro.stopAll(true), chỉ đậu Cloud Phone đang sống (!pc && !kicked && !stopped)",
   "macro.stopAll(true)" in park_ctrl and "!pc && !kicked && !stopped" in park_ctrl and "StreamPool.park(" in park_ctrl)
ck("ControlActivity.onPause và load dùng parkStream (onPause trừ isChangingConfigurations)",
   "isChangingConfigurations()" in on_pause and "parkStream()" in on_pause and "parkStream()" in on_load)
ck('ControlActivity có công tắc "Giữ kết nối máy vừa rời 5 phút" cạnh dải vuốt (mặc định BẬT)',
   "toggleKeep" in ctrl and "Giữ kết nối máy vừa rời 5 phút" in ctrl and 'PREF_KEY = "keep_alive"' in pool and "getBoolean(PREF_KEY, true)" in pool)
ck("MainActivity.onDestroy gọi StreamPool.closeAll() khi thoát hẳn app (isFinishing && !isChangingConfigurations)",
   "isFinishing() && !isChangingConfigurations()" in main_dest and "StreamPool.closeAll()" in main_dest)

print("6. KeepService.java + AndroidManifest (chỉ khai báo ở bản web)")
ck("KeepService có kiểm tra isDeclared (PackageManager) để bản CH Play tự bỏ qua",
   "isDeclared(" in keep and "resolveService(" in keep)
ck("KeepService dùng NotificationChannel (API 26+), 3-arg startForeground FOREGROUND_SERVICE_TYPE_DATA_SYNC (API 29+)",
   "Build.VERSION.SDK_INT >= 26" in keep and "NotificationChannel" in keep
   and "Build.VERSION.SDK_INT >= 29" in keep and "FOREGROUND_SERVICE_TYPE_DATA_SYNC" in keep)
ck('KeepService có nút "Tắt" → closeAll(), onTaskRemoved và onTimeout → closeAll() + stopSelf()',
   "ACTION_STOP" in keep and '"Tắt"' in keep and "onTaskRemoved" in keep and "onTimeout" in keep and "StreamPool.closeAll()" in keep)
ck("src/web/AndroidManifest.xml khai báo KeepService (dataSync, exported=false) + quyền FGS",
   'shop.blueroblox.app.KeepService' in man_web and 'android:exported="false"' in man_web
   and 'android:foregroundServiceType="dataSync"' in man_web
   and 'android.permission.FOREGROUND_SERVICE' in man_web
   and 'android.permission.FOREGROUND_SERVICE_DATA_SYNC' in man_web)
ck("src/main và src/play AndroidManifest.xml KHÔNG khai báo KeepService hay FOREGROUND_SERVICE_DATA_SYNC",
   "KeepService" not in man_main and "FOREGROUND_SERVICE_DATA_SYNC" not in man_main
   and "KeepService" not in man_play and "FOREGROUND_SERVICE_DATA_SYNC" not in man_play)

print("7. Cân bằng ngoặc { } và XML hợp lệ")
for name, src in [("WallGrid.java", wall), ("LivePreview.java", live), ("MainActivity.java", main),
                  ("ControlActivity.java", ctrl), ("MultiActivity.java", multi), ("StreamClient.java", cli),
                  ("StreamPool.java", pool), ("KeepService.java", keep)]:
    ck(f"{name} cân bằng ngoặc {{ }}", bool(src) and brace_balance(src) == 0, brace_balance(src))

for mname, msrc in [("main/AndroidManifest.xml", man_main), ("play/AndroidManifest.xml", man_play), ("web/AndroidManifest.xml", man_web)]:
    ok_xml = False
    try:
        ET.fromstring(msrc)
        ok_xml = True
    except Exception as ex:
        ok_xml = False
    ck(f"{mname} là XML hợp lệ", ok_xml)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
