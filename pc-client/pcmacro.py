# -*- coding: utf-8 -*-
"""30/11 · ⚡ TỰ ĐỘNG CLICK cho CloudBlue PC (Ghi thao tác giống OSLink + Canh hình / màu kiểu CloudBlueClick).

Định dạng kịch bản JSON tương thích 100% với bản Web (play.html) và App Android (MacroTool.java).
"""
import datetime, json, os, threading, time


def _ui_font(root):
    """12/12a (#107): app chính đã nạp Be Vietnam Pro cho tiến trình (bluepc.fonts_register) — Tk thấy thì dùng, không thì Segoe UI như cũ."""
    try:
        import tkinter.font as tkf
        if "be vietnam pro" in {str(x).lower() for x in tkf.families(root)}: return "Be Vietnam Pro"
    except Exception:
        pass
    return "Segoe UI"


def _def_cfg():
    return {"mode": "count", "count": 1, "mins": 30, "gap": 1.0, "speed": 1.0}


def _cfg_desc(c):
    c = {**_def_cfg(), **(c or {})}
    m = c.get("mode", "count")
    lm = "Lặp vô hạn" if m == "forever" else f"Lặp {c.get('mins', 30)} phút" if m == "time" else f"Lặp {c.get('count', 1)} lần"
    return f"{lm} · nghỉ {c.get('gap', 1)}s · {c.get('speed', 1)}x"


def _fmt_t(sec):
    s = max(0, int(sec))
    return f"{s // 60:02d}:{s % 60:02d}"


class MacroController:
    """Quản lý ghi / phát lại thao tác chạm + canh điểm ảnh cho 1 cửa sổ máy CloudBlue PC."""

    def __init__(self, player, data_dir):
        self.p = player
        self.path = os.path.join(data_dir, "macros.json")
        self.lock = threading.RLock()
        self.macros = []
        self.imgs = []
        self.wcfg = {"mode": "forever", "count": 100, "mins": 60, "interval": 1.0, "miss_act": "wait"}
        self._load()

        # Trạng thái hiện tại: "" | "rec" | "play" | "pick" | "img"
        self.mode = ""
        self.paused = False
        self._rec_t0 = 0.0
        self._rec_pause_t = 0.0
        self._rec_pause_sum = 0.0
        self._rec_last_move = {}
        self._rec_ev = []

        self._play_run = 0
        self._play_loop = 0
        self._srv_play = False
        self._srv_pids = []
        self._play_down = set()
        self._img_run = 0
        self._img_draft = None

        self._bar_rect = None
        self._bar_pause_rect = None
        self._bar_stop_rect = None
        self._bar_pos = None
        self._bar_drag = None
        self._dlg_open = False

    # ---------------- Lưu / đọc JSON ----------------
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                j = json.load(f)
            if isinstance(j, dict):
                self.macros = list(j.get("macros") or [])
                self.imgs = list(j.get("imgs") or [])
                if isinstance(j.get("wcfg"), dict): self.wcfg.update(j["wcfg"])
                bp = j.get("bar_pos")
                if isinstance(bp, list) and len(bp) == 2:
                    self._bar_pos = (max(0.0, min(1.0, float(bp[0]))), max(0.0, min(1.0, float(bp[1]))))
        except Exception:
            self.macros, self.imgs = [], []

    def _save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 1, "macros": self.macros, "imgs": self.imgs, "wcfg": self.wcfg, "bar_pos": list(self._bar_pos) if self._bar_pos else None}, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except Exception:
            pass
        self._push_cloud()

    def _push_cloud(self):
        def job():
            try:
                auth = getattr(self.p, "auth", None)
                if auth: auth.rpc("user_macros_save", {"p_data": {"v": 1, "macros": self.macros, "imgs": self.imgs, "wcfg": self.wcfg}})
            except Exception:
                pass
        threading.Thread(target=job, daemon=True).start()

    def _pull_cloud(self):
        try:
            auth = getattr(self.p, "auth", None)
            if not auth: return
            d = auth.rpc("user_macros_get", {})
            if not isinstance(d, dict): return
            ch = False
            if isinstance(d.get("macros"), list):
                seen = {x.get("id") for x in self.macros}
                for r in d["macros"]:
                    if isinstance(r, dict) and r.get("id") and r["id"] not in seen:
                        self.macros.append(r); seen.add(r["id"]); ch = True
            if isinstance(d.get("imgs"), list):
                seen_i = {x.get("id") for x in self.imgs}
                for r in d["imgs"]:
                    if isinstance(r, dict) and r.get("id") and r["id"] not in seen_i:
                        self.imgs.append(r); seen_i.add(r["id"]); ch = True
            if ch:
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"v": 1, "macros": self.macros, "imgs": self.imgs, "wcfg": self.wcfg, "bar_pos": list(self._bar_pos) if self._bar_pos else None}, f, ensure_ascii=False, indent=2)
                os.replace(tmp, self.path)
        except Exception:
            pass

    # ---------------- Giao tiếp với Pygame ----------------
    def ui_key(self):
        if not self.mode:
            return None
        bp = (round(self._bar_pos[0], 3), round(self._bar_pos[1], 3)) if self._bar_pos else None
        if self.mode == "rec":
            el = int(self._rec_elapsed())
            return ("rec", self.paused, el, len(self._rec_ev), bp)
        if self.mode == "play":
            return ("play", self.paused, self._play_loop, bp)
        return (self.mode, len(self.imgs), bp)

    def _rec_elapsed(self):
        now = time.monotonic()
        extra = (now - self._rec_pause_t) if self.paused else 0.0
        return max(0.0, now - self._rec_t0 - self._rec_pause_sum - extra)

    def _post(self):
        try:
            self.p._post()
        except Exception:
            pass

    def _say(self, msg, secs=3.0):
        try:
            self.p._say(msg, secs)
        except Exception:
            pass

    def _send_touch(self, act, ptr, nx, ny):
        c = self.p._cx()
        if c:
            c.touch(act, ptr, max(0.0, min(1.0, float(nx))), max(0.0, min(1.0, float(ny))))

    def _release_held(self):
        for ptr in list(self._play_down):
            self._send_touch(1, ptr, 0.5, 0.5)
        self._play_down.clear()

    def on_touch(self, act, ptr, nx, ny):
        """Gọi từ cửa sổ Pygame khi khách chạm/kéo. Trả True nếu đã chặn (chế độ chọn điểm canh)."""
        with self.lock:
            m = self.mode
            if m == "pick":
                if act == 0:
                    patch = self._sample_patch(nx, ny)
                    self.mode = ""
                    self._post()
                    if not patch:
                        self._say("Chưa đọc được hình từ màn hình — thử lại khi hình đã hiện.", 3)
                        return True
                    self._img_draft = {"nx": round(nx, 4), "ny": round(ny, 4), "rgb": patch["rgb"], "avg": patch["avg"]}
                    self.open_dialog(start_tab=1)
                return True
            if m == "rec" and not self.paused:
                t_ms = int(self._rec_elapsed() * 1000)
                if act == 2:
                    last = self._rec_last_move.get(ptr, -999)
                    if t_ms - last < 25:
                        return False
                    self._rec_last_move[ptr] = t_ms
                self._rec_ev.append([t_ms, int(act), int(ptr), round(nx, 4), round(ny, 4)])
        return False

    def _sample_patch(self, nx, ny):
        with self.p.lock:
            arr = self.p.frame
        if arr is None:
            return None
        h, w = arr.shape[0], arr.shape[1]
        if w < 8 or h < 8:
            return None
        cx = max(3, min(w - 4, int(round(nx * w))))
        cy = max(3, min(h - 4, int(round(ny * h))))
        sub = arr[cy - 3:cy + 4, cx - 3:cx + 4, :3]
        flat = [int(v) for v in sub.reshape(-1)]
        avg = [int(sub[:, :, i].mean()) for i in range(3)]
        return {"rgb": flat, "avg": avg}

    @staticmethod
    def _patch_diff(a, b):
        if not a or not b or len(a) != len(b):
            return 999.0
        return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))

    def draw_bar(self, pygame, surf, aw, font_s):
        self._bar_rect = None
        self._bar_pause_rect = None
        self._bar_stop_rect = None
        if not self.mode:
            return
        if self.mode == "rec":
            dot = (255, 69, 58)
            txt = f"{'Tạm dừng ghi' if self.paused else 'Đang ghi'} {_fmt_t(self._rec_elapsed())} · {len(self._rec_ev)} bước"
            has_pause = True
        elif self.mode == "play":
            dot = (48, 209, 88)
            txt = f"{'Tạm dừng' if self.paused else 'Đang thi hành'} lần {self._play_loop}"
            has_pause = True
        elif self.mode == "pick":
            dot = (100, 210, 255)
            txt = "Bấm vào vị trí cần canh hình trên màn hình…"
            has_pause = False
        else:
            dot = (100, 210, 255)
            txt = f"Đang canh hình ({sum(1 for x in self.imgs if x.get('on', True))} điểm)"
            has_pause = False

        t_surf = font_s.render(txt, True, (238, 244, 255))
        p_w = 34 if has_pause else 0
        s_w = 62
        pad = 12
        total_w = min(aw - 16, pad + 14 + t_surf.get_width() + 10 + (p_w + 6 if has_pause else 0) + s_w + pad)
        h = 34
        sh = surf.get_height()
        max_x = max(0, aw - total_w - 8)
        max_y = max(0, sh - h - 8)
        if self._bar_pos:
            x = int(round(4 + max_x * max(0.0, min(1.0, self._bar_pos[0]))))
            y = int(round(4 + max_y * max(0.0, min(1.0, self._bar_pos[1]))))
        else:
            x = max(8, (aw - total_w) // 2)
            y = 10
        self._bar_rect = (x, y, total_w, h)
        pygame.draw.rect(surf, (7, 12, 34, 232), (x, y, total_w, h), border_radius=17)
        pygame.draw.rect(surf, (110, 160, 255, 130), (x, y, total_w, h), 1, border_radius=17)
        pygame.draw.circle(surf, dot, (x + 16, y + h // 2), 5)
        surf.blit(t_surf, (x + 28, y + (h - t_surf.get_height()) // 2))

        rx = x + total_w - pad - s_w
        sr = (rx, y + 4, s_w, h - 8)
        pygame.draw.rect(surf, (255, 69, 58, 70), sr, border_radius=12)
        pygame.draw.rect(surf, (255, 69, 58, 160), sr, 1, border_radius=12)
        st_s = font_s.render("Dừng", True, (255, 213, 210))
        surf.blit(st_s, st_s.get_rect(center=(sr[0] + sr[2] // 2, sr[1] + sr[3] // 2)))
        self._bar_stop_rect = sr

        if has_pause:
            pr = (rx - 6 - p_w, y + 4, p_w, h - 8)
            pygame.draw.rect(surf, (255, 255, 255, 30), pr, border_radius=12)
            pt_s = font_s.render(">" if self.paused else "||", True, (255, 255, 255))
            surf.blit(pt_s, pt_s.get_rect(center=(pr[0] + pr[2] // 2, pr[1] + pr[3] // 2)))
            self._bar_pause_rect = pr

    def hit_bar(self, pos):
        px, py = pos
        if self._bar_stop_rect:
            x, y, w, h = self._bar_stop_rect
            if x <= px <= x + w and y <= py <= y + h:
                self.stop_all(silent=False)
                return True
        if self._bar_pause_rect:
            x, y, w, h = self._bar_pause_rect
            if x <= px <= x + w and y <= py <= y + h:
                self.toggle_pause()
                return True
        if self._bar_rect:
            x, y, w, h = self._bar_rect
            if x <= px <= x + w and y <= py <= y + h:
                self._bar_drag = (px - x, py - y)
                return True
        return False

    def drag_bar_move(self, pos, aw, ah):
        if not self._bar_drag or not self._bar_rect:
            return False
        ox, oy = self._bar_drag
        _, _, w, h = self._bar_rect
        max_x = max(1, aw - w - 8)
        max_y = max(1, ah - h - 8)
        nx = max(0.0, min(1.0, (pos[0] - ox - 4) / float(max_x)))
        ny = max(0.0, min(1.0, (pos[1] - oy - 4) / float(max_y)))
        self._bar_pos = (nx, ny)
        return True

    def drag_bar_up(self):
        if not self._bar_drag:
            return False
        self._bar_drag = None
        self._save()
        return True

    # ---------------- Ghi / Phát / Canh hình ----------------
    def rec_start(self):
        self.stop_all(silent=True)
        with self.lock:
            self.mode = "rec"
            self.paused = False
            self._rec_t0 = time.monotonic()
            self._rec_pause_sum = 0.0
            self._rec_last_move = {}
            self._rec_ev = []
        self._say("Bắt đầu ghi thao tác — bấm Dừng trên đầu màn hình khi xong.", 3)
        self._post()

    def toggle_pause(self):
        with self.lock:
            if self.mode == "rec":
                if not self.paused:
                    self.paused = True
                    self._rec_pause_t = time.monotonic()
                else:
                    self._rec_pause_sum += time.monotonic() - self._rec_pause_t
                    self.paused = False
            elif self.mode == "play":
                self.paused = not self.paused
                if self._srv_play:
                    act = "pause" if self.paused else "resume"
                    pids = list(self._srv_pids) or [getattr(self.p, "pid", None)]
                    threading.Thread(target=lambda: [self._cp_macro("POST", {"do": act}, pid=x) for x in pids], daemon=True).start()
                elif self.paused:
                    self._release_held()
        self._post()

    def local_busy(self):
        """Đang ghi / chạy macro / canh hình / chọn vùng CỤC BỘ (không tính macro 24/7 trên máy chủ)."""
        with self.lock:
            if self.mode == "rec": return "rec"
            if self.mode in ("play", "img") and not self._srv_play: return self.mode
            if self.mode == "pick": return "pick"
            return ""

    def stop_all(self, silent=False):
        reopen = False
        with self.lock:
            was = self.mode
            self._play_run += 1
            self._img_run += 1
            if was == "rec":
                dur = int(self._rec_elapsed() * 1000)
                ev = list(self._rec_ev)
                self.mode = ""
                self.paused = False
                self._rec_ev = []
                if ev:
                    now = datetime.datetime.now().strftime("%m-%d %H:%M")
                    self.macros.insert(0, {
                        "id": f"m_{int(time.time() * 1000)}",
                        "name": f"Lịch sử thao tác {now}",
                        "created": int(time.time() * 1000),
                        "dur": dur,
                        "ev": ev,
                        "src_w": int(getattr(self.p, "vid_w", 0) or 0), "src_h": int(getattr(self.p, "vid_h", 0) or 0), "cfg": _def_cfg(),
                    })
                    self._save()
                    reopen = not silent
                    if not silent:
                        self._say(f"Đã ghi hoàn tất ({len(ev)} bước · {dur / 1000:.1f}s)", 3)
                elif not silent:
                    self._say("Chưa ghi nhận thao tác chạm nào.", 2.5)
            else:
                if was in ("play", "img"):
                    if self._srv_play and not silent:
                        pids = list(self._srv_pids) or [getattr(self.p, "pid", None)]
                        threading.Thread(target=lambda: [self._cp_macro("POST", {"do": "stop"}, pid=x) for x in pids], daemon=True).start()
                    if not self._srv_play:
                        self._release_held()
                self._srv_play = False
                self.mode = ""
                self.paused = False
                if not silent and was == "play":
                    self._say("Đã dừng tự động click.", 2.5)
                elif not silent and was == "img":
                    self._say("Đã dừng canh hình.", 2.5)
        self._post()
        if reopen:
            self.open_dialog(start_tab=0)

    def _cp_macro(self, method, body=None, pid=None):
        try:
            if getattr(self.p, "pc", False):
                c = getattr(self.p, "client", None)
                if c is None or not hasattr(c, "macro_rpc"):
                    return None
                req = dict(body) if isinstance(body, dict) else {"do": "status"}
                return c.macro_rpc(req, timeout=8.0)
            cp_cur = self.p._cp()
            if not pid or pid == getattr(self.p, "pid", None):
                return cp_cur.json(method, "macro", body, timeout=12)
            return type(cp_cur)(self.p.auth, pid).json(method, "macro", body, timeout=12)
        except Exception:
            return None

    def _srv_poll_worker(self, rid):
        while rid == self._play_run and self.mode == "play" and self._srv_play:
            time.sleep(3.0)
            if rid != self._play_run or not self._srv_play: break
            r = self._cp_macro("GET")
            if isinstance(r, dict):
                if r.get("running"):
                    self._play_loop = int(r.get("loop") or self._play_loop)
                    self.paused = bool(r.get("paused"))
                    self._post()
                else:
                    with self.lock:
                        self._srv_play = False; self.mode = ""; self.paused = False
                    self._post()
                    self._say("Auto click 24/7 trên máy chủ đã hoàn tất.", 3)
                    break

    def play_start(self, mid, pids=None):
        m = next((x for x in self.macros if x.get("id") == mid), None)
        if not m or not m.get("ev"):
            self._say("Kịch bản trống.", 2)
            return
        self.stop_all(silent=True)
        targets = pids if pids else [getattr(self.p, "pid", None)]
        body = {"do": "start", "name": m.get("name", ""), "ev": m.get("ev"), "cfg": {**_def_cfg(), **(m.get("cfg") or {})}}
        started = []
        for x in targets:
            r = self._cp_macro("POST", body, pid=x)
            if isinstance(r, dict) and r.get("ok"):
                started.append(x)
        if started:
            with self.lock:
                self.mode = "play"; self._srv_play = True; self._srv_pids = started; self.paused = False; self._play_loop = 1; rid = self._play_run
            self._post()
            self._say(f"Đã bật chạy ngầm 24/7 trên {len(started)} máy — thoát app máy vẫn tự click!", 3.5)
            threading.Thread(target=self._srv_poll_worker, args=(rid,), daemon=True).start()
            return
        with self.lock:
            self.mode = "play"; self._srv_play = False; self._srv_pids = []; self.paused = False; self._play_loop = 1; rid = self._play_run
        self._post()
        threading.Thread(target=self._play_worker, args=(rid, mid), daemon=True).start()

    def _sleep_cancelable(self, sec, rid):
        end = time.monotonic() + max(0.0, sec)
        while time.monotonic() < end:
            if rid != self._play_run or self.mode != "play":
                return False
            if self.paused:
                rem = end - time.monotonic()
                while self.paused and rid == self._play_run and self.mode == "play":
                    time.sleep(0.05)
                end = time.monotonic() + rem
            else:
                time.sleep(min(0.03, max(0.005, end - time.monotonic())))
        return rid == self._play_run and self.mode == "play"

    def _play_worker(self, rid, mid):
        start_wall = time.monotonic()
        while rid == self._play_run and self.mode == "play":
            m = next((x for x in self.macros if x.get("id") == mid), None)
            if not m:
                break
            c = {**_def_cfg(), **(m.get("cfg") or {})}
            spd = max(0.25, float(c.get("speed") or 1.0))
            evs = m.get("ev") or []
            prev_t = 0
            for t_ms, act, ptr, nx, ny in evs:
                wait = max(0.0, (t_ms - prev_t) / 1000.0 / spd)
                prev_t = t_ms
                if not self._sleep_cancelable(wait, rid):
                    return
                if act == 0:
                    self._play_down.add(ptr)
                elif act in (1, 3):
                    self._play_down.discard(ptr)
                self._send_touch(act, ptr, nx, ny)
            self._release_held()
            mode = c.get("mode", "count")
            done_cnt = mode == "count" and self._play_loop >= max(1, int(c.get("count") or 1))
            done_time = mode == "time" and (time.monotonic() - start_wall) >= max(1, int(c.get("mins") or 1)) * 60
            if done_cnt or done_time:
                name = m.get("name", "")
                loops = self._play_loop
                self.stop_all(silent=True)
                self._say(f"Đã thi hành xong “{name}” ({loops} lần).", 3)
                return
            self._play_loop += 1
            self._post()
            if not self._sleep_cancelable(max(0.05, float(c.get("gap") or 0.0)), rid):
                return

    def img_pick_start(self):
        self.stop_all(silent=True)
        with self.lock:
            self.mode = "pick"
            self.paused = False
        self._say("Bấm vào đúng vị trí nút / hình cần canh trên màn hình.", 4)
        self._post()

    def img_toggle(self):
        if self.mode == "img":
            self.stop_all(silent=False)
            return
        active = [x for x in self.imgs if x.get("on", True)]
        if not active:
            self._say("Hãy thêm ít nhất 1 điểm canh hình trước.", 3)
            return
        self.stop_all(silent=True)
        r = self._cp_macro("POST", {"do": "watch_start", "rules": active, "macros": self.macros, "cfg": self.wcfg})
        if isinstance(r, dict) and r.get("ok"):
            with self.lock:
                self.mode = "img"; self._srv_play = True; self._srv_pids = [getattr(self.p, "pid", None)]; self.paused = False; self._play_loop = 0; rid = self._play_run
            self._post()
            self._say("Đã bật Canh hình 24/7 trên máy chủ — thoát app máy vẫn tự canh!", 3.5)
            threading.Thread(target=self._srv_poll_worker, args=(rid,), daemon=True).start()
            return
        with self.lock:
            self.mode = "img"; self._srv_play = False; self.paused = False; rid = self._img_run
        self._post()
        threading.Thread(target=self._img_worker, args=(rid,), daemon=True).start()
        self._say("Đã bật canh hình tự động.", 2.5)

    def _img_worker(self, rid):
        cool = {}
        while rid == self._img_run and self.mode == "img":
            now = time.monotonic()
            for r in list(self.imgs):
                if not r.get("on", True):
                    continue
                if now < cool.get(r["id"], 0.0):
                    continue
                cur = self._sample_patch(r["nx"], r["ny"])
                if not cur:
                    continue
                diff = self._patch_diff(cur["rgb"], r["rgb"])
                hit = (diff > r["tol"]) if r.get("cond") == "change" else (diff <= r["tol"])
                if hit:
                    cool[r["id"]] = now + 3.5
                    act = r.get("act", "click")
                    if act == "click":
                        self._send_touch(0, 0, r["nx"], r["ny"])
                        time.sleep(0.055)
                        self._send_touch(1, 0, r["nx"], r["ny"])
                    elif act.startswith("macro:"):
                        mid = act[6:]
                        m = next((x for x in self.macros if x.get("id") == mid), None)
                        if m and m.get("ev"):
                            prev_t = 0
                            for t_ms, a, ptr, nx, ny in m["ev"]:
                                if rid != self._img_run or self.mode != "img":
                                    break
                                time.sleep(max(0.0, (t_ms - prev_t) / 1000.0))
                                prev_t = t_ms
                                self._send_touch(a, ptr, nx, ny)
                    break
            time.sleep(0.85)

    # ---------------- Cửa sổ quản lý Tkinter ----------------
    def open_dialog(self, start_tab=0):
        if self._dlg_open:
            return
        self._dlg_open = True
        threading.Thread(target=self._run_dialog, args=(start_tab,), daemon=True).start()

    def _run_dialog(self, start_tab=0):
        self._pull_cloud()
        try:
            import tkinter as tk
            from tkinter import ttk, simpledialog, messagebox, filedialog
        except Exception:
            self._dlg_open = False
            self._say("Không mở được hộp thoại Tự động click.", 3)
            return

        BG, CARD, FG, DIM, ACC = "#0b1333", "#111c48", "#eef4ff", "#9bb0dc", "#0b5fff"
        root = tk.Tk()
        UF = _ui_font(root)          # 12/12a (#107): font chuẩn Be Vietnam Pro của app (thiếu → Segoe UI)
        root.title("⚡ Tự động click — CloudBlue")
        root.geometry("460x560")
        root.configure(bg=BG)
        root.attributes("-topmost", True)

        def close():
            self._dlg_open = False
            try:
                root.destroy()
            except Exception:
                pass

        root.protocol("WM_DELETE_WINDOW", close)

        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=10, pady=10)
        f1 = tk.Frame(nb, bg=BG)
        f2 = tk.Frame(nb, bg=BG)
        nb.add(f1, text=" 🎬 Ghi thao tác ")
        nb.add(f2, text=" 🎯 CloudBlueClick (Canh hình) ")
        nb.select(f2 if start_tab == 1 else f1)

        # ---- Tab 1: Ghi thao tác ----
        top1 = tk.Frame(f1, bg=BG)
        top1.pack(fill="x", padx=8, pady=8)

        def do_rec():
            close()
            self.rec_start()

        def do_export():
            p = filedialog.asksaveasfilename(parent=root, defaultextension=".json", initialfile="cloudblue-autoclick.json", filetypes=[("JSON", "*.json")])
            if not p:
                return
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"v": 1, "macros": self.macros, "imgs": self.imgs, "wcfg": self.wcfg}, fh, ensure_ascii=False, indent=2)
            messagebox.showinfo("Xuất kịch bản", "Đã xuất file thành công.", parent=root)

        def do_import():
            p = filedialog.askopenfilename(parent=root, filetypes=[("JSON", "*.json")])
            if not p:
                return
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    j = json.load(fh)
                if isinstance(j.get("macros"), list):
                    ids = {x["id"] for x in j["macros"]}
                    self.macros = j["macros"] + [x for x in self.macros if x.get("id") not in ids]
                if isinstance(j.get("imgs"), list):
                    ids = {x["id"] for x in j["imgs"]}
                    self.imgs = j["imgs"] + [x for x in self.imgs if x.get("id") not in ids]
                self._save()
                render_macros()
                render_imgs()
            except Exception:
                messagebox.showerror("Lỗi", "File kịch bản không hợp lệ.", parent=root)

        tk.Button(top1, text="🔴 Quay ngay", bg=ACC, fg="#fff", relief="flat", padx=14, pady=7, font=(UF, 10, "bold"), command=do_rec).pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(top1, text="Xuất", bg=CARD, fg=FG, relief="flat", padx=10, pady=7, command=do_export).pack(side="left", padx=(0, 4))
        tk.Button(top1, text="Nhập", bg=CARD, fg=FG, relief="flat", padx=10, pady=7, command=do_import).pack(side="left")

        list_box = tk.Frame(f1, bg=BG)
        list_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        def open_cfg(m):
            c = {**_def_cfg(), **(m.get("cfg") or {})}
            win = tk.Toplevel(root)
            win.title("Cài đặt thông số thi hành")
            win.configure(bg=BG)
            win.geometry("380x320")
            win.attributes("-topmost", True)
            v_mode = tk.StringVar(value=c["mode"])
            v_cnt = tk.StringVar(value=str(c["count"]))
            v_mins = tk.StringVar(value=str(c["mins"]))
            v_gap = tk.StringVar(value=str(c["gap"]))
            v_spd = tk.StringVar(value=str(c["speed"]))

            def row():
                r = tk.Frame(win, bg=BG)
                r.pack(fill="x", padx=14, pady=5)
                return r

            rp = row()
            tk.Label(rp, text="Chọn nhanh:", bg=BG, fg=MUTED).pack(side="left", padx=(0, 6))
            tk.Button(rp, text="∞ Vô hạn", command=lambda: v_mode.set("forever"), bg=CARD, fg=FG, relief="flat", padx=8, pady=2).pack(side="left", padx=2)
            for _n in (10, 100, 1000):
                tk.Button(rp, text=f"{_n}", command=lambda n=_n: (v_mode.set("count"), v_cnt.set(str(n))), bg=CARD, fg=FG, relief="flat", padx=7, pady=2).pack(side="left", padx=2)

            r1 = row()
            tk.Radiobutton(r1, text="Thi hành tuần hoàn (số lần)", variable=v_mode, value="count", bg=BG, fg=FG, selectcolor=CARD, activebackground=BG, activeforeground=FG).pack(side="left")
            tk.Entry(r1, textvariable=v_cnt, width=7, bg=CARD, fg=FG, insertbackground=FG).pack(side="right")

            r2 = row()
            tk.Radiobutton(r2, text="Thi hành tới khi ngắt thủ công (vô hạn lần)", variable=v_mode, value="forever", bg=BG, fg=FG, selectcolor=CARD, activebackground=BG, activeforeground=FG).pack(side="left")

            r3 = row()
            tk.Radiobutton(r3, text="Tổng thời lượng tuần hoàn (phút)", variable=v_mode, value="time", bg=BG, fg=FG, selectcolor=CARD, activebackground=BG, activeforeground=FG).pack(side="left")
            tk.Entry(r3, textvariable=v_mins, width=7, bg=CARD, fg=FG, insertbackground=FG).pack(side="right")

            r4 = row()
            tk.Label(r4, text="Khoảng nghỉ giữa mỗi vòng (giây)", bg=BG, fg=FG).pack(side="left")
            tk.Entry(r4, textvariable=v_gap, width=7, bg=CARD, fg=FG, insertbackground=FG).pack(side="right")

            r5 = row()
            tk.Label(r5, text="Tốc độ thi hành", bg=BG, fg=FG).pack(side="left")
            ttk.Combobox(r5, textvariable=v_spd, values=["0.5", "1.0", "1.5", "2.0", "3.0"], width=7, state="readonly").pack(side="right")

            def save_c():
                try:
                    m["cfg"] = {
                        "mode": v_mode.get(),
                        "count": max(1, int(float(v_cnt.get() or 1))),
                        "mins": max(1, int(float(v_mins.get() or 30))),
                        "gap": max(0.0, float(v_gap.get() or 0)),
                        "speed": max(0.5, float(v_spd.get() or 1)),
                    }
                    self._save()
                    win.destroy()
                    render_macros()
                except Exception:
                    messagebox.showerror("Lỗi", "Giá trị số không hợp lệ.", parent=win)

            tk.Button(win, text="Lưu cài đặt", bg=ACC, fg="#fff", relief="flat", padx=16, pady=8, font=(UF, 10, "bold"), command=save_c).pack(fill="x", padx=14, pady=14)

        def render_macros():
            for w in list_box.winfo_children():
                w.destroy()
            if not self.macros:
                tk.Label(list_box, text="Chưa có kịch bản nào — bấm '🔴 Quay ngay' để ghi thao tác.", bg=BG, fg=DIM, wraplength=380, pady=24).pack()
                return
            for m in self.macros[:12]:
                card = tk.Frame(list_box, bg=CARD, padx=10, pady=8)
                card.pack(fill="x", pady=4)
                left = tk.Frame(card, bg=CARD)
                left.pack(side="left", fill="x", expand=True)
                tk.Label(left, text=m.get("name", ""), bg=CARD, fg=FG, font=(UF, 10, "bold"), anchor="w").pack(fill="x")
                tk.Label(left, text=f"{m.get('dur', 0) / 1000:.1f}s · {len(m.get('ev') or [])} bước · {_cfg_desc(m.get('cfg'))}", bg=CARD, fg=DIM, font=(UF, 8), anchor="w").pack(fill="x")

                def _run(mid=m["id"]):
                    phones = []
                    try:
                        if not getattr(self.p, "pc", False) and getattr(self.p, "auth", None):
                            rows = self.p.auth.rest("cloud_phones?status=eq.active&order=created_at.asc&select=id,name") or []
                            phones = [(x["id"], x.get("name") or "Cloud Phone") for x in rows if isinstance(x, dict) and x.get("id")]
                    except Exception:
                        phones = []
                    if len(phones) > 1:
                        pw = tk.Toplevel(root)
                        pw.title("Chọn máy chạy chung 24/7")
                        pw.configure(bg=BG)
                        pw.geometry("340x320")
                        pw.attributes("-topmost", True)
                        v_all = tk.BooleanVar(value=False)
                        vars_map = []
                        def tog_all():
                            for _, v in vars_map: v.set(v_all.get())
                        tk.Checkbutton(pw, text=f"Chọn tất cả ({len(phones)} máy)", variable=v_all, command=tog_all, bg=BG, fg=FG, selectcolor=CARD, activebackground=BG, activeforeground=FG, font=(UF, 10, "bold")).pack(anchor="w", padx=14, pady=(10, 4))
                        cur_pid = getattr(self.p, "pid", None)
                        for pid_, pnm_ in phones:
                            vv = tk.BooleanVar(value=(pid_ == cur_pid))
                            vars_map.append((pid_, vv))
                            tk.Checkbutton(pw, text=pnm_ + (" (đang mở)" if pid_ == cur_pid else ""), variable=vv, bg=BG, fg=FG, selectcolor=CARD, activebackground=BG, activeforeground=FG).pack(anchor="w", padx=20, pady=2)
                        def go_pick():
                            sel = [pid_ for pid_, vv in vars_map if vv.get()]
                            if not sel: return messagebox.showwarning("Chọn máy", "Hãy chọn ít nhất 1 máy.", parent=pw)
                            pw.destroy(); close()
                            threading.Thread(target=self.play_start, args=(mid, sel), daemon=True).start()
                        tk.Button(pw, text="▶ Vận hành ngay (24/7)", bg=ACC, fg="#fff", relief="flat", pady=8, font=(UF, 10, "bold"), command=go_pick).pack(fill="x", padx=14, pady=12)
                        return
                    close()
                    threading.Thread(target=self.play_start, args=(mid,), daemon=True).start()

                def _ren(mm=m):
                    nn = simpledialog.askstring("Đổi tên", "Tên kịch bản mới:", initialvalue=mm.get("name", ""), parent=root)
                    if nn and nn.strip():
                        mm["name"] = nn.strip()
                        self._save()
                        render_macros()

                def _del(mid=m["id"]):
                    self.macros = [x for x in self.macros if x.get("id") != mid]
                    self._save()
                    render_macros()

                tk.Button(card, text="🗑", bg="#3d1720", fg="#ff9b95", relief="flat", width=3, command=_del).pack(side="right", padx=2)
                tk.Button(card, text="⚙", bg="#1b2b66", fg=FG, relief="flat", width=3, command=lambda mm=m: open_cfg(mm)).pack(side="right", padx=2)
                tk.Button(card, text="✏", bg="#1b2b66", fg=FG, relief="flat", width=3, command=_ren).pack(side="right", padx=2)
                tk.Button(card, text="▶", bg=ACC, fg="#fff", relief="flat", width=3, command=_run).pack(side="right", padx=2)

        # ---- Tab 2: Canh hình / màu ----
        top2 = tk.Frame(f2, bg=BG)
        top2.pack(fill="x", padx=8, pady=8)

        def do_pick():
            close()
            self.img_pick_start()

        def do_img_run():
            close()
            self.img_toggle()

        tk.Button(top2, text="➕ Chọn điểm canh trên màn hình", bg=ACC, fg="#fff", relief="flat", padx=10, pady=7, font=(UF, 9, "bold"), command=do_pick).pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(top2, text=("⏹ Dừng canh" if self.mode == "img" else "▶ Bắt đầu canh"), bg=CARD, fg=FG, relief="flat", padx=10, pady=7, command=do_img_run).pack(side="left")

        if self._img_draft:
            ed = tk.Frame(f2, bg=CARD, padx=10, pady=10)
            ed.pack(fill="x", padx=8, pady=(0, 8))
            av = self._img_draft["avg"]
            hexc = f"#{av[0]:02x}{av[1]:02x}{av[2]:02x}"
            hd = tk.Frame(ed, bg=CARD)
            hd.pack(fill="x", pady=(0, 6))
            tk.Label(hd, text="  ", bg=hexc, width=2).pack(side="left", padx=(0, 8))
            tk.Label(hd, text="Lưu điểm canh vừa chọn", bg=CARD, fg=FG, font=(UF, 10, "bold")).pack(side="left")
            v_nm = tk.StringVar(value=f"Điểm canh {len(self.imgs) + 1}")
            v_cd = tk.StringVar(value="match")
            opts = ["Click tại vị trí này"] + [f"Chạy: {x['name']}" for x in self.macros]
            v_ac = tk.StringVar(value=opts[0])
            v_tl = tk.StringVar(value="28")
            tk.Entry(ed, textvariable=v_nm, bg=BG, fg=FG, insertbackground=FG).pack(fill="x", pady=3)
            ttk.Combobox(ed, textvariable=v_cd, values=["match", "change"], state="readonly").pack(fill="x", pady=3)
            ttk.Combobox(ed, textvariable=v_ac, values=opts, state="readonly").pack(fill="x", pady=3)

            def save_img():
                idx = opts.index(v_ac.get()) if v_ac.get() in opts else 0
                act = "click" if idx == 0 else f"macro:{self.macros[idx - 1]['id']}"
                self.imgs.insert(0, {
                    "id": f"i_{int(time.time() * 1000)}",
                    "name": v_nm.get().strip() or "Điểm canh",
                    "nx": self._img_draft["nx"], "ny": self._img_draft["ny"],
                    "rgb": self._img_draft["rgb"], "avg": self._img_draft["avg"],
                    "cond": v_cd.get(), "act": act, "tol": max(10, min(80, int(v_tl.get() or 28))), "on": True,
                })
                self._img_draft = None
                self._save()
                ed.destroy()
                render_imgs()

            tk.Button(ed, text="Lưu điểm canh", bg=ACC, fg="#fff", relief="flat", pady=6, command=save_img).pack(fill="x", pady=(6, 0))

        img_box = tk.Frame(f2, bg=BG)
        img_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        def render_imgs():
            for w in img_box.winfo_children():
                w.destroy()
            if not self.imgs:
                tk.Label(img_box, text="Chưa có điểm canh hình nào — bấm '➕ Chọn điểm canh' để theo dõi nút/hình và tự bấm.", bg=BG, fg=DIM, wraplength=380, pady=24).pack()
                return
            _thumbs = []
            for idx_i, r in enumerate(self.imgs[:12]):
                card = tk.Frame(img_box, bg=CARD, padx=10, pady=8)
                card.pack(fill="x", pady=4)
                shown_img = False
                if r.get("thumb"):
                    try:
                        ph = tk.PhotoImage(data=r["thumb"])
                        _thumbs.append(ph)
                        tk.Label(card, image=ph, bg=CARD).pack(side="left", padx=(0, 8))
                        shown_img = True
                    except Exception:
                        pass
                if not shown_img:
                    av = r.get("avg") or [120, 120, 120]
                    tk.Label(card, text="  ", bg=f"#{av[0]:02x}{av[1]:02x}{av[2]:02x}", width=2).pack(side="left", padx=(0, 8))
                left = tk.Frame(card, bg=CARD)
                left.pack(side="left", fill="x", expand=True)
                tk.Label(left, text=f"#{idx_i+1} {r.get('name', '')}", bg=CARD, fg=FG, font=(UF, 10, "bold"), anchor="w").pack(fill="x")
                c_txt = "Khi mất" if r.get("cond") == "absent" else "Khi đổi" if r.get("cond") == "change" else "Khi thấy"
                xy_txt = f"X={round(float(r.get('nx',0.5))*100)}%,Y={round(float(r.get('ny',0.5))*100)}%"
                tk.Label(left, text=f"{c_txt} ({xy_txt}) · giống ≥{r.get('sim', 78)}%", bg=CARD, fg=DIM, font=(UF, 8), anchor="w").pack(fill="x")

                def _di(iid=r["id"]):
                    self.imgs = [x for x in self.imgs if x.get("id") != iid]
                    self._save()
                    render_imgs()

                def _ti(rule=r):
                    def job():
                        res = self._cp_macro("POST", {"do": "test_rule", "rule": rule})
                        if isinstance(res, dict) and res.get("ok"):
                            if res.get("found"):
                                self._say(f"✅ Phát hiện {res.get('sim')}% tại X={round(res.get('nx',0.5)*100)}%, Y={round(res.get('ny',0.5)*100)}%", 4)
                            else:
                                self._say(f"❌ Chưa thấy ({res.get('sim')}% / cần ≥{res.get('min_sim')}%)", 4)
                        else:
                            self._say("Chưa thử được (máy chủ cần bản 30/11f).", 3)
                    threading.Thread(target=job, daemon=True).start()

                def _ei(rule=r):
                    ew = tk.Toplevel(root)
                    ew.title("Cài đặt bước CloudBlueClick")
                    ew.configure(bg=BG)
                    ew.geometry("360x320")
                    v_nm = tk.StringVar(value=rule.get("name", ""))
                    v_cd = tk.StringVar(value=rule.get("cond", "match"))
                    v_zn = tk.StringVar(value=rule.get("zone", "near"))
                    v_ac = tk.StringVar(value=rule.get("act", "click_found"))
                    v_sm = tk.StringVar(value=str(rule.get("sim", 78)))
                    v_cl = tk.StringVar(value=str(rule.get("cool", 2.5)))
                    def _er(lbl, widget_fn):
                        fr = tk.Frame(ew, bg=BG); fr.pack(fill="x", padx=12, pady=5)
                        tk.Label(fr, text=lbl, bg=BG, fg=FG, width=16, anchor="w").pack(side="left")
                        widget_fn(fr).pack(side="right", fill="x", expand=True)
                    _er("Tên bước:", lambda fr: tk.Entry(fr, textvariable=v_nm, bg=CARD, fg=FG, insertbackground=FG))
                    _er("Điều kiện:", lambda fr: ttk.Combobox(fr, textvariable=v_cd, values=["match", "absent", "change"], state="readonly"))
                    _er("Vùng tìm:", lambda fr: ttk.Combobox(fr, textvariable=v_zn, values=["near", "full", "exact"], state="readonly"))
                    act_vals = ["click_found", "click", "click_xy"] + [f"macro:{m['id']}" for m in self.macros[:8]]
                    _er("Hành động:", lambda fr: ttk.Combobox(fr, textvariable=v_ac, values=act_vals, state="readonly"))
                    _er("Độ giống (%):", lambda fr: tk.Entry(fr, textvariable=v_sm, bg=CARD, fg=FG, insertbackground=FG))
                    _er("Nghỉ sau bấm (s):", lambda fr: tk.Entry(fr, textvariable=v_cl, bg=CARD, fg=FG, insertbackground=FG))
                    def _sv():
                        rule["name"] = v_nm.get().strip() or rule.get("name", "Hình")
                        rule["cond"] = v_cd.get() or "match"
                        rule["zone"] = v_zn.get() or "near"
                        rule["act"] = v_ac.get() or "click_found"
                        try: rule["sim"] = max(60, min(98, int(float(v_sm.get() or 78))))
                        except Exception: rule["sim"] = 78
                        try: rule["cool"] = max(0.5, min(300.0, float(v_cl.get() or 2.5)))
                        except Exception: rule["cool"] = 2.5
                        rule["tol"] = max(10, min(80, int(round((100 - rule["sim"]) * 2.55))))
                        self._save(); ew.destroy(); render_imgs()
                    tk.Button(ew, text="💾 Lưu cài đặt", bg="#2563eb", fg="#fff", relief="flat", pady=6, command=_sv).pack(fill="x", padx=12, pady=12)

                tk.Button(card, text="🗑", bg="#3d1720", fg="#ff9b95", relief="flat", width=3, command=_di).pack(side="right", padx=(2, 0))
                tk.Button(card, text="⚙", bg="#1e293b", fg=FG, relief="flat", width=3, command=_ei).pack(side="right", padx=2)
                tk.Button(card, text="🧪", bg="#172554", fg="#93c5fd", relief="flat", width=3, command=_ti).pack(side="right", padx=2)
            img_box._thumbs = _thumbs

        render_macros()
        render_imgs()
        root.mainloop()
        self._dlg_open = False
