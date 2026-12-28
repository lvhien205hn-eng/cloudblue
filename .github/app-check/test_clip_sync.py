# -*- coding: utf-8 -*-
"""Tự đồng bộ bộ nhớ copy (clipboard) 2 chiều trên app Android (ControlActivity) và app PC (bluepc).
   Khi quay lại cửa sổ điều khiển hoặc máy vừa nối xong: tự đẩy chữ khách vừa copy vào bộ nhớ copy của máy cloud
   (chỉ đặt, không dán: paste=false/False), tránh đẩy lặp và tránh đọc lại clipboard khi không đổi trên Android 12+.
   Kiểm tĩnh. Chạy:  python .github/app-check/test_clip_sync.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
CA = open(os.path.join(J, "ControlActivity.java"), encoding="utf-8").read().replace("\r\n", "\n")
PC = open(os.path.join(ROOT, "pc-client", "bluepc.py"), encoding="utf-8").read().replace("\r\n", "\n")
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


print("ControlActivity (Android)")
ck("import ClipDescription và Build",
   "import android.content.ClipDescription;" in CA and "import android.os.Build;" in CA)

owf_i = CA.find("public void onWindowFocusChanged(boolean hasFocus)")
owf = CA[owf_i:owf_i + 350] if owf_i >= 0 else ""
ck("onWindowFocusChanged gọi clipSyncRun khi hasFocus",
   owf_i >= 0 and "super.onWindowFocusChanged(hasFocus);" in owf
   and "if (hasFocus)" in owf and "h.removeCallbacks(clipSyncRun);" in owf
   and "h.postDelayed(clipSyncRun, 250);" in owf, owf)

csi_i = CA.find("private void clipSyncIn() {")
csi = CA[csi_i:csi_i + 1900] if csi_i >= 0 else ""
ck("clipSyncIn dùng getPrimaryClipDescription + getTimestamp gác SDK >= 26",
   csi_i >= 0 and "getPrimaryClipDescription()" in csi
   and "Build.VERSION.SDK_INT >= 26" in csi and "d.getTimestamp()" in csi
   and "ts == clipSeenTs" in csi and "clipSeenTs = ts;" in csi, csi[:600])

ck("clipSyncIn gọi client.clipSet(text, false), bỏ qua lastPhoneClip / clipPushed / ownClip, trần 16000",
   "!clipSyncOn" in csi and "!client.isLive()" in csi and "!hasWindowFocus()" in csi
   and 'hasMimeType("text/*")' in csi and "16000" in csi
   and "lastPhoneClip" in csi and "clipPushed" in csi and "ownClip(text)" in csi
   and "rememberClip(text);" in csi and "client.clipSet(text, false);" in csi, csi)

pc_i = CA.find("private void phoneCopied(String text) {")
pc_m = CA[pc_i:pc_i + 900] if pc_i >= 0 else ""
ck("phoneCopied ghi clipSeenTs khi SDK >= 26 để không đẩy ngược chữ máy vừa copy",
   pc_i >= 0 and "Build.VERSION.SDK_INT >= 26" in pc_m
   and "getPrimaryClipDescription()" in pc_m and "clipSeenTs = " in pc_m and "getTimestamp()" in pc_m, pc_m)

pt_i = CA.find("private void pasteText(String text) {")
pt_m = CA[pt_i:pt_i + 500] if pt_i >= 0 else ""
ck("pasteText gán clipPushed = text và hiện toast nội dung đã dán",
   pt_i >= 0 and "clipPushed = text;" in pt_m and "client.clipSet(text, true);" in pt_m
   and "Đã dán:" in pt_m and "Pasted:" in pt_m, pt_m)

ti_i = CA.find("private Object[][] toolItems() {")
te_i = CA.find("private Object[][] toolExtras() {")
ti = CA[ti_i:te_i] if ti_i >= 0 and te_i > ti_i else ""
pcp, php = (ti.split("} : new Object[][]{", 1) + [""])[:2]
tsh_i = CA.find("private boolean toolShown(String k) {")
tsh = CA[tsh_i:tsh_i + 1100] if tsh_i >= 0 else ""
ck('mục menu "clipsync" có ở cả 2 danh sách (PC + điện thoại), không bị ẩn trong toolShown',
   '"clipsync"' in pcp and "this::toggleClipSync, clipSyncOn}" in pcp
   and '"clipsync"' in php and "this::toggleClipSync, clipSyncOn}" in php
   and '"clipsync"' not in tsh)

ck('pref "clipsync" mặc định true và toggleClipSync lưu pref',
   'pref.getBoolean("clipsync", true)' in CA
   and 'pref.edit().putBoolean("clipsync", clipSyncOn).apply();' in CA)

ow_i = CA.find("@Override public void onWelcome(JSONObject w, boolean direct) {")
ow = CA[ow_i:ow_i + 1200] if ow_i >= 0 else ""
ck("onWelcome hẹn clipSyncRun khi hasWindowFocus()",
   ow_i >= 0 and "if (hasWindowFocus())" in ow
   and "h.removeCallbacks(clipSyncRun);" in ow
   and "h.postDelayed(clipSyncRun, 700);" in ow, ow)

print("bluepc.py (PC)")
bs_i = PC.find("def _clip_sync_in(self):")
bs = PC[bs_i:bs_i + 1300] if bs_i >= 0 else ""
ck("bluepc có _clip_sync_in kiểm pref clipsync, bỏ qua _clip_in / _clip_out, trần 16000, gọi clip_set(t, False)",
   bs_i >= 0 and 'prefs().get("clipsync", True)' in bs
   and "16000" in bs and "self._clip_in" in bs and "self._clip_out" in bs
   and "c.clip_set(t, False)" in bs, bs)

inp_i = PC.find("def _input(self, e, pygame):")
inp = PC[inp_i:inp_i + 650] if inp_i >= 0 else ""
ck("bluepc WINDOWFOCUSGAINED gọi _clip_sync_in() trước nhánh docked",
   inp_i >= 0 and 'getattr(pygame, "WINDOWFOCUSGAINED", -2)' in inp
   and "self._clip_sync_in()" in inp
   and inp.find("self._clip_sync_in()") < inp.find("self.docked and self.dock is not None"), inp[:450])

ev_i = PC.find("def on_event(self, k, d):")
ev = PC[ev_i:ev_i + 2400] if ev_i >= 0 else ""
ck('bluepc welcome gọi _clip_sync_in() khi có focus và sự kiện clip ghi _clip_in trước clip_put',
   ev_i >= 0 and "pygame.key.get_focused()" in ev and "self._clip_sync_in()" in ev
   and "self._clip_in =" in ev and ev.find("self._clip_in =") < ev.find("clip_put(d)"), ev[:1800])

inp_end = PC.find("\ndef run_viewer(", inp_i) if inp_i >= 0 else -1
inp_full = PC[inp_i:inp_end] if inp_i >= 0 and inp_end > inp_i else ""
ck("bluepc vẫn dán Ctrl+V bằng clip_set(txt, True) và cập nhật _clip_out",
   "c.clip_set(txt, True)" in inp_full
   and "c.clip_set(txt, 2 if mods & pygame.KMOD_SHIFT else True)" in inp_full
   and "self._clip_out = txt.replace" in inp_full)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
