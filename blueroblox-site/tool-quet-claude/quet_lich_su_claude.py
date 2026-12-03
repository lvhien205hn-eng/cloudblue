# -*- coding: utf-8 -*-
"""
TOOL QUÉT & MỞ LỊCH SỬ CLAUDE — BẢN HOÀN CHỈNH v3
- Không cần cài thư viện ngoài (chỉ dùng Python 3 chuẩn + sqlite3 + tkinter).
- Tự động quét:
  1) Google Chrome, Edge, Brave, Cốc Cốc (TẤT CẢ Profile + đọc tên thật từng Profile, chạy được ngay cả khi trình duyệt đang mở).
  2) Claude Code CLI (%USERPROFILE%\.claude\projects\**\*.jsonl & history.jsonl).
  3) File xuất claude.ai (conversations.json / *.jsonl / *.zip) ở Desktop, Downloads và thư mục riêng đã nhớ.
- Mở thẳng đúng Profile Chrome khi bấm đúp hoặc bấm "🌐 Mở trên Chrome".
"""
import csv
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except Exception:
    tk = None

APP_DIR = Path(__file__).resolve().parent
CFG_FILE = APP_DIR / "cau_hinh_quet_claude.json"


def load_cfg():
    try:
        if CFG_FILE.exists():
            d = json.loads(CFG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {"extra_paths": []}


def save_cfg(cfg):
    try:
        CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def fmt_ts(val):
    if val is None or val == "":
        return ""
    try:
        if isinstance(val, (int, float)):
            if val <= 0:
                return ""
            ts = val / 1000.0 if val > 1e12 else float(val)
            return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
        s = str(val).strip()
        if s.isdigit():
            n = int(s)
            ts = n / 1000.0 if n > 1e12 else float(n)
            return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%d/%m/%Y %H:%M") if dt.tzinfo else dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(val)[:19]


def chrome_time_to_unix(webkit_us):
    try:
        v = int(webkit_us or 0)
        return (v / 1_000_000.0) - 11644473600.0 if v > 0 else 0.0
    except Exception:
        return 0.0


def extract_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                t = item.get("type", "")
                if t == "text" and item.get("text"):
                    parts.append(str(item["text"]))
                elif t == "thinking" and item.get("thinking"):
                    parts.append("[Suy nghĩ] " + str(item["thinking"])[:300])
                elif t == "tool_use":
                    parts.append(f"[Gọi công cụ: {item.get('name', '?')}]")
                elif item.get("text"):
                    parts.append(str(item["text"]))
        return "\n".join(p for p in parts if p).strip()
    if isinstance(content, dict):
        return extract_text(content.get("content") or content.get("text") or "")
    return str(content).strip()


def read_profile_names(user_data_dir: Path):
    """Đọc tên hiển thị thật của từng Profile Chrome/Edge từ file Local State."""
    names = {}
    ls = user_data_dir / "Local State"
    if not ls.exists():
        return names
    try:
        data = json.loads(ls.read_text(encoding="utf-8", errors="ignore"))
        info = data.get("profile", {}).get("info_cache", {})
        if isinstance(info, dict):
            for k, v in info.items():
                if isinstance(v, dict):
                    nm = (v.get("name") or v.get("gaia_name") or v.get("user_name") or "").strip()
                    if nm:
                        names[k] = nm
    except Exception:
        pass
    return names


def find_browser_exe(browser_label: str):
    if not sys.platform.startswith("win"):
        return None
    pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    pf86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
    loc = os.environ.get("LOCALAPPDATA", "")
    mapping = {
        "Chrome": [
            Path(pf) / "Google/Chrome/Application/chrome.exe",
            Path(pf86) / "Google/Chrome/Application/chrome.exe",
            Path(loc) / "Google/Chrome/Application/chrome.exe",
        ],
        "Edge": [
            Path(pf86) / "Microsoft/Edge/Application/msedge.exe",
            Path(pf) / "Microsoft/Edge/Application/msedge.exe",
        ],
        "Brave": [
            Path(pf) / "BraveSoftware/Brave-Browser/Application/brave.exe",
            Path(loc) / "BraveSoftware/Brave-Browser/Application/brave.exe",
        ],
        "Cốc Cốc": [
            Path(loc) / "CocCoc/Browser/Application/browser.exe",
            Path(pf86) / "CocCoc/Browser/Application/browser.exe",
        ],
    }
    for p in mapping.get(browser_label, []):
        if p.exists():
            return str(p)
    return None


def scan_chrome_history_db(hist_path: Path, browser_label: str, profile_dir: str, profile_display: str, seen_urls: set):
    items = []
    if not hist_path.exists() or not hist_path.is_file():
        return items

    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="cb_hist_", suffix=".sqlite")
        os.close(fd)
        try:
            shutil.copy2(str(hist_path), tmp_path)
        except Exception:
            with open(hist_path, "rb") as rf, open(tmp_path, "wb") as wf:
                wf.write(rf.read())

        conn = sqlite3.connect(f"file:{tmp_path}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT url, title, visit_count, last_visit_time
            FROM urls
            WHERE url LIKE '%claude.ai%'
            ORDER BY last_visit_time DESC
            LIMIT 1500
            """
        )
        rows = cur.fetchall()
        conn.close()

        for url, title, visits, lvt in rows:
            url = (url or "").strip()
            if not url:
                continue
            low = url.lower()
            if any(skip in low for skip in ("/oauth", "/api/", "accounts.google", "challenges.cloudflare", "/login")):
                continue
            key = f"{browser_label}|{profile_dir}|{url}"
            if key in seen_urls:
                continue
            seen_urls.add(key)

            unix_t = chrome_time_to_unix(lvt)
            clean_title = (title or "").replace(" - Claude", "").strip()
            if not clean_title:
                clean_title = url.split("/")[-1] or "Claude Chat"
            is_chat = "/chat/" in low
            prof_lbl = profile_display if profile_display and profile_display != profile_dir else profile_dir
            src_tag = f"{browser_label} · {prof_lbl}"
            items.append({
                "id": key,
                "kind": "chat" if is_chat else "browser",
                "browser": browser_label,
                "profile_dir": profile_dir,
                "source": src_tag,
                "title": ("💬 " if is_chat else "🌐 ") + clean_title,
                "raw_title": clean_title,
                "project": url,
                "url": url,
                "time_str": fmt_ts(unix_t) if unix_t > 0 else "",
                "mtime": unix_t,
                "path": str(hist_path),
                "visits": int(visits or 1),
                "messages": [
                    ("assistant",
                     f"Tiêu đề: {clean_title}\n"
                     f"Trình duyệt / Profile: {src_tag} ({profile_dir})\n"
                     f"Lần mở gần nhất: {fmt_ts(unix_t) if unix_t > 0 else 'Không rõ'}\n"
                     f"Số lần mở: {int(visits or 1)}\n"
                     f"Link trực tiếp:\n{url}\n\n"
                     f"👉 Bấm đúp dòng bên trái hoặc bấm '🌐 Mở trên Chrome' để mở lại đúng Profile & cuộc trò chuyện này.",
                     fmt_ts(unix_t) if unix_t > 0 else "")
                ],
            })
    except Exception:
        pass
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
    return items


def scan_all_browsers(extra_browser_roots=None):
    results, scanned = [], []
    seen_urls = set()

    local = os.environ.get("LOCALAPPDATA") or ""
    home = Path.home()
    roots = []
    if local:
        lp = Path(local)
        roots.extend([
            ("Chrome", lp / "Google" / "Chrome" / "User Data"),
            ("Edge", lp / "Microsoft" / "Edge" / "User Data"),
            ("Brave", lp / "BraveSoftware" / "Brave-Browser" / "User Data"),
            ("Cốc Cốc", lp / "CocCoc" / "Browser" / "User Data"),
        ])
    else:
        roots.extend([
            ("Chrome", home / ".config" / "google-chrome"),
            ("Chrome", home / "Library" / "Application Support" / "Google" / "Chrome"),
        ])

    if extra_browser_roots:
        for label, p in extra_browser_roots:
            roots.append((label, Path(p)))

    for label, udata in roots:
        if not udata.exists() or not udata.is_dir():
            continue
        scanned.append(f"{label}: {udata}")
        prof_names = read_profile_names(udata)
        try:
            for sub in udata.iterdir():
                if not sub.is_dir():
                    continue
                hist = sub / "History"
                if hist.exists() and hist.is_file():
                    results.extend(scan_chrome_history_db(hist, label, sub.name, prof_names.get(sub.name, sub.name), seen_urls))
        except Exception:
            pass
    return results, scanned


def parse_claude_jsonl(path: Path):
    msgs, title = [], ""
    proj = path.parent.name
    last_ts = path.stat().st_mtime if path.exists() else 0
    is_history_index = path.name.lower() == "history.jsonl"

    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or not line.startswith("{"):
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                if is_history_index:
                    disp = (obj.get("display") or obj.get("prompt") or "").strip()
                    if disp:
                        ts = fmt_ts(obj.get("timestamp"))
                        pdir = obj.get("project") or ""
                        msgs.append(("user", f"[{pdir}] {disp}" if pdir else disp, ts))
                        if not title:
                            title = "Lịch sử lệnh Claude Code (history.jsonl)"
                    continue
                if obj.get("cwd") and proj == path.parent.name:
                    proj = str(obj.get("cwd"))
                ts = fmt_ts(obj.get("timestamp"))
                m = obj.get("message")
                if isinstance(m, dict):
                    role = m.get("role") or obj.get("type") or ""
                    txt = extract_text(m.get("content"))
                    if txt and role in ("user", "assistant", "human"):
                        rn = "user" if role in ("user", "human") else "assistant"
                        msgs.append((rn, txt, ts))
                        if rn == "user" and not title:
                            title = txt.splitlines()[0][:80]
                elif obj.get("type") in ("user", "assistant") and obj.get("content"):
                    txt = extract_text(obj.get("content"))
                    if txt:
                        msgs.append((obj["type"], txt, ts))
                        if obj["type"] == "user" and not title:
                            title = txt.splitlines()[0][:80]
    except Exception:
        return []

    if not msgs:
        return []
    return [{
        "id": str(path),
        "kind": "code",
        "browser": "",
        "profile_dir": "",
        "source": "Claude Code",
        "title": "⌨ " + (title or path.stem),
        "raw_title": title or path.stem,
        "project": proj,
        "url": "",
        "time_str": fmt_ts(last_ts),
        "mtime": last_ts,
        "path": str(path),
        "messages": msgs,
    }]


def parse_claude_export_json(data, source_path: str, mtime: float):
    out = []
    items = data if isinstance(data, list) else (data.get("conversations") if isinstance(data, dict) else None)
    if not isinstance(items, list):
        return out
    for idx, conv in enumerate(items):
        if not isinstance(conv, dict):
            continue
        raw_msgs = conv.get("chat_messages") or conv.get("messages") or []
        if not isinstance(raw_msgs, list) or not raw_msgs:
            continue
        msgs = []
        for m in raw_msgs:
            if not isinstance(m, dict):
                continue
            sender = (m.get("sender") or m.get("role") or "").lower()
            role = "user" if sender in ("human", "user") else "assistant"
            txt = extract_text(m.get("text") or m.get("content"))
            ts = fmt_ts(m.get("created_at") or m.get("timestamp"))
            if txt:
                msgs.append((role, txt, ts))
        if not msgs:
            continue
        name = (conv.get("name") or conv.get("title") or "").strip() or msgs[0][1].splitlines()[0][:80]
        upd = conv.get("updated_at") or conv.get("created_at") or mtime
        uuid = conv.get("uuid") or ""
        out.append({
            "id": f"{source_path}#{idx}",
            "kind": "export",
            "browser": "",
            "profile_dir": "",
            "source": "Claude Export",
            "title": "📦 " + name,
            "raw_title": name,
            "project": os.path.basename(source_path),
            "url": f"https://claude.ai/chat/{uuid}" if uuid else "",
            "time_str": fmt_ts(upd),
            "mtime": mtime,
            "path": source_path,
            "messages": msgs,
        })
    return out


def scan_path_target(target: Path, seen_files: set, results: list):
    if not target.exists():
        return
    if target.is_file():
        fp = str(target.resolve())
        if fp in seen_files:
            return
        seen_files.add(fp)
        low = target.name.lower()
        try:
            mtime = target.stat().st_mtime
        except Exception:
            mtime = 0
        if low == "history" or low.endswith(".sqlite"):
            seen_u = set()
            results.extend(scan_chrome_history_db(target, "Chrome", target.parent.name, target.parent.name, seen_u))
        elif low.endswith(".jsonl"):
            results.extend(parse_claude_jsonl(target))
        elif low.endswith(".json"):
            try:
                data = json.loads(target.read_text(encoding="utf-8", errors="ignore"))
                results.extend(parse_claude_export_json(data, fp, mtime))
            except Exception:
                pass
        elif low.endswith(".zip"):
            try:
                with zipfile.ZipFile(target) as z:
                    for n in z.namelist():
                        if n.lower().endswith("conversations.json"):
                            data = json.loads(z.read(n).decode("utf-8", errors="ignore"))
                            results.extend(parse_claude_export_json(data, f"{fp}!{n}", mtime))
            except Exception:
                pass
        return

    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d.lower() not in ("node_modules", ".git", "cache", "code cache", "gpucache", "blob_storage")]
        for fn in files:
            low = fn.lower()
            if low == "history" or low.endswith(".jsonl") or low == "conversations.json" or ("claude" in low and low.endswith((".json", ".zip"))):
                scan_path_target(Path(root) / fn, seen_files, results)


def default_claude_dirs():
    home = Path.home()
    cands = [home / ".claude", home / ".config" / "claude"]
    for env_k in ("APPDATA", "LOCALAPPDATA", "USERPROFILE"):
        v = os.environ.get(env_k)
        if not v:
            continue
        p = Path(v)
        if env_k == "USERPROFILE":
            cands.extend([p / ".claude", p / "Downloads", p / "Desktop"])
        else:
            cands.extend([p / "Claude", p / "AnthropicClaude"])
    out, seen = [], set()
    for c in cands:
        k = str(c).lower()
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def auto_scan_all(extra_paths=None, extra_browser_roots=None):
    results, seen = [], set()
    scanned_dirs = []

    b_items, b_dirs = scan_all_browsers(extra_browser_roots)
    results.extend(b_items)
    scanned_dirs.extend(b_dirs)

    targets = list(default_claude_dirs())
    if extra_paths:
        targets.extend(Path(p) for p in extra_paths)
    for t in targets:
        if t.exists():
            scanned_dirs.append(str(t))
            if t.name.lower() in ("downloads", "desktop"):
                try:
                    for item in t.iterdir():
                        low = item.name.lower()
                        if item.is_file() and (low == "conversations.json" or ("claude" in low and low.endswith((".json", ".jsonl", ".zip")))):
                            scan_path_target(item, seen, results)
                except Exception:
                    pass
            else:
                scan_path_target(t, seen, results)

    results.sort(key=lambda x: x.get("mtime", 0), reverse=True)
    return results, scanned_dirs


class ClaudeHistoryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Tool Quét & Mở Lịch Sử Claude — Bản Hoàn Chỉnh v3")
        self.root.geometry("1200x710")
        self.root.configure(bg="#091022")

        self.cfg = load_cfg()
        self.all_items = []
        self.filtered = []
        self.current = None
        self.scanning = False
        self.mode_var = tk.StringVar(value="chat")

        self._style()
        self._build_ui()
        self.root.after(180, self.start_scan)

    def _style(self):
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("Treeview", background="#0e1730", foreground="#eaf1ff", fieldbackground="#0e1730", rowheight=29, borderwidth=0)
        st.configure("Treeview.Heading", background="#142245", foreground="#9ec5ff", font=("Segoe UI", 9, "bold"), relief="flat")
        st.map("Treeview", background=[("selected", "#1d4ed8")], foreground=[("selected", "#ffffff")])

    def _build_ui(self):
        top = tk.Frame(self.root, bg="#0d1730", pady=8, padx=10)
        top.pack(fill="x")

        self.btn_scan = tk.Button(top, text="🔍 Quét lịch sử", command=self.start_scan, bg="#2563eb", fg="#fff",
                                  activebackground="#1d4ed8", activeforeground="#fff", relief="flat", padx=12, pady=6, font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.btn_scan.pack(side="left", padx=(0, 6))

        tk.Button(top, text="📂 Thêm thư mục / Chrome Portable…", command=self.pick_custom, bg="#1e293b", fg="#e2e8f0",
                  activebackground="#334155", activeforeground="#fff", relief="flat", padx=10, pady=6, font=("Segoe UI", 9), cursor="hand2").pack(side="left", padx=(0, 6))

        tk.Button(top, text="📁 Mở thư mục lịch sử", command=self.open_history_folder, bg="#0f766e", fg="#fff",
                  activebackground="#0d9488", activeforeground="#fff", relief="flat", padx=10, pady=6, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="left", padx=(0, 6))

        tk.Button(top, text="💾 Xuất danh sách (.csv)", command=self.export_list_csv, bg="#1e293b", fg="#cbd5e1",
                  activebackground="#334155", activeforeground="#fff", relief="flat", padx=10, pady=6, font=("Segoe UI", 9), cursor="hand2").pack(side="left", padx=(0, 10))

        self.status_lbl = tk.Label(top, text="Sẵn sàng", bg="#0d1730", fg="#7dd3fc", font=("Segoe UI", 9))
        self.status_lbl.pack(side="right")

        # Filter bar
        fbar = tk.Frame(self.root, bg="#0b1328", pady=6, padx=10)
        fbar.pack(fill="x")
        for val, lbl in [("chat", "💬 Chỉ chat claude.ai"), ("all", "Tất cả"), ("browser", "🌐 Trình duyệt"), ("code", "⌨ Claude Code"), ("export", "📦 File Export")]:
            rb = tk.Radiobutton(fbar, text=lbl, value=val, variable=self.mode_var, command=self.apply_filter,
                                bg="#0b1328", fg="#cbd5e1", selectcolor="#1d4ed8", activebackground="#0b1328", activeforeground="#fff",
                                indicatoron=False, padx=10, pady=4, relief="flat", font=("Segoe UI", 8.5, "bold"), cursor="hand2")
            rb.pack(side="left", padx=(0, 6))

        tk.Label(fbar, text="Tìm nhanh:", bg="#0b1328", fg="#94a3b8", font=("Segoe UI", 9)).pack(side="left", padx=(14, 4))
        self.q_var = tk.StringVar()
        self.q_var.trace_add("write", lambda *_: self.apply_filter())
        tk.Entry(fbar, textvariable=self.q_var, bg="#070d1d", fg="#fff", insertbackground="#fff", relief="flat", width=32, font=("Segoe UI", 9)).pack(side="left", ipady=4)

        pane = tk.PanedWindow(self.root, orient="horizontal", bg="#091022", sashwidth=5, bd=0)
        pane.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        left = tk.Frame(pane, bg="#0e1730")
        cols = ("time", "src", "title", "cnt")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("time", text="Thời gian")
        self.tree.heading("src", text="Nguồn / Profile")
        self.tree.heading("title", text="Tiêu đề cuộc trò chuyện")
        self.tree.heading("cnt", text="Lượt")
        self.tree.column("time", width=116, minwidth=95, stretch=False)
        self.tree.column("src", width=150, minwidth=95, stretch=False)
        self.tree.column("title", width=290, minwidth=150, stretch=True)
        self.tree.column("cnt", width=46, minwidth=36, anchor="center", stretch=False)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda _e: self.open_cur_url())
        pane.add(left, minsize=500)

        right = tk.Frame(pane, bg="#0b1328")
        rbar = tk.Frame(right, bg="#111c38", pady=6, padx=8)
        rbar.pack(fill="x")
        self.cur_lbl = tk.Label(rbar, text="Chọn 1 mục bên trái · bấm đúp để mở ngay trên Chrome", bg="#111c38", fg="#e2e8f0", font=("Segoe UI", 9, "bold"), anchor="w")
        self.cur_lbl.pack(side="left", fill="x", expand=True)
        tk.Button(rbar, text="🌐 Mở trên Chrome", command=self.open_cur_url, bg="#16a34a", fg="#fff", relief="flat", padx=10, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="right", padx=3)
        tk.Button(rbar, text="📋 Copy link", command=self.copy_cur, bg="#1e293b", fg="#fff", relief="flat", padx=8, pady=4, cursor="hand2").pack(side="right", padx=3)
        tk.Button(rbar, text="💾 Lưu .txt", command=self.export_cur, bg="#1e293b", fg="#fff", relief="flat", padx=8, pady=4, cursor="hand2").pack(side="right", padx=3)

        self.txt = tk.Text(right, bg="#070d1d", fg="#e6eefc", insertbackground="#fff", wrap="word", font=("Consolas", 10), relief="flat", padx=12, pady=10)
        tsb = ttk.Scrollbar(right, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=tsb.set)
        self.txt.tag_configure("user", foreground="#60a5fa", font=("Segoe UI", 10, "bold"))
        self.txt.tag_configure("ai", foreground="#34d399", font=("Segoe UI", 10, "bold"))
        self.txt.tag_configure("meta", foreground="#64748b", font=("Segoe UI", 8))
        self.txt.pack(side="left", fill="both", expand=True)
        tsb.pack(side="right", fill="y")
        pane.add(right, minsize=400)

    def start_scan(self):
        if self.scanning:
            return
        self.scanning = True
        self.btn_scan.configure(state="disabled", text="⏳ Đang quét…")
        self.status_lbl.configure(text="Đang quét Chrome / Edge / Brave / Cốc Cốc / Claude…")
        extras = list(self.cfg.get("extra_paths") or [])

        def worker():
            try:
                items, dirs = auto_scan_all(extra_paths=extras)
                self.root.after(0, lambda: self._scan_done(items, dirs, None))
            except Exception as ex:
                self.root.after(0, lambda: self._scan_done([], [], str(ex)))

        threading.Thread(target=worker, daemon=True).start()

    def _scan_done(self, items, dirs, err):
        self.scanning = False
        self.btn_scan.configure(state="normal", text="🔍 Quét lịch sử")
        if err:
            self.status_lbl.configure(text=f"Lỗi quét: {err}")
            messagebox.showerror("Lỗi", err)
            return
        self.all_items = items
        # Nếu bộ lọc "Chỉ chat claude.ai" trống nhưng có mục khác → tự chuyển sang "Tất cả"
        if self.mode_var.get() == "chat" and items and not any(x["kind"] == "chat" for x in items):
            self.mode_var.set("all")
        self.apply_filter()
        self.status_lbl.configure(text=f"Tìm thấy {len(items)} mục lịch sử · đang hiện {len(self.filtered)} mục")
        if not items:
            self.txt.delete("1.0", "end")
            self.txt.insert("end", "Chưa tìm thấy lịch sử claude.ai trong các đường dẫn mặc định:\n" +
                            "\n".join(" • " + d for d in dirs) +
                            "\n\n👉 Bấm '📂 Thêm thư mục / Chrome Portable…' để chọn thư mục User Data hoặc file History của Chrome.")

    def pick_custom(self):
        p = filedialog.askdirectory(title="Chọn thư mục chứa lịch sử Chrome / Chrome Portable / Claude (bấm Cancel để chọn lẻ 1 file)")
        if not p:
            p = filedialog.askopenfilename(title="Chọn file History / .jsonl / .json / .zip", filetypes=[("Tất cả file", "*.*")])
        if p:
            extras = list(self.cfg.get("extra_paths") or [])
            if p not in extras:
                extras.append(p)
                self.cfg["extra_paths"] = extras
                save_cfg(self.cfg)
            self.start_scan()

    def open_history_folder(self):
        target = None
        if self.current:
            fp = self.current["path"].split("!")[0]
            if os.path.exists(fp):
                target = os.path.dirname(fp)
        if not target:
            local = os.environ.get("LOCALAPPDATA") or ""
            ch = Path(local) / "Google" / "Chrome" / "User Data" if local else Path.home()
            target = str(ch if ch.exists() else Path.home())
        try:
            if sys.platform.startswith("win"):
                os.startfile(target)
            elif sys.platform == "darwin":
                os.system(f'open "{target}"')
            else:
                os.system(f'xdg-open "{target}"')
        except Exception as e:
            messagebox.showerror("Không mở được thư mục", str(e))

    def apply_filter(self):
        q = self.q_var.get().strip().lower()
        mode = self.mode_var.get()
        self.tree.delete(*self.tree.get_children())
        self.filtered = []
        for it in self.all_items:
            if mode == "chat" and it["kind"] != "chat":
                continue
            if mode == "browser" and it["kind"] not in ("chat", "browser"):
                continue
            if mode == "code" and it["kind"] != "code":
                continue
            if mode == "export" and it["kind"] != "export":
                continue
            if q:
                hay = (it["title"] + " " + it["source"] + " " + it["project"] + " " + " ".join(m[1] for m in it["messages"][:6])).lower()
                if q not in hay:
                    continue
            idx = len(self.filtered)
            self.filtered.append(it)
            cnt = it.get("visits") or len(it["messages"])
            self.tree.insert("", "end", iid=str(idx), values=(it["time_str"], it["source"], it["title"], cnt))
        if self.all_items:
            self.status_lbl.configure(text=f"Tìm thấy {len(self.all_items)} mục · đang hiện {len(self.filtered)} mục")

    def on_select(self, _ev=None):
        sel = self.tree.selection()
        if not sel:
            return
        it = self.filtered[int(sel[0])]
        self.current = it
        self.cur_lbl.configure(text=f"{it['title']}  ·  {it['source']}")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", f"Nguồn: {it['source']}\nFile: {it['path']}\n" + "─" * 60 + "\n\n", "meta")
        for role, text, ts in it["messages"]:
            hdr = ("👤 Bạn" if role == "user" else "🤖 Claude") + (f"  ({ts})" if ts else "") + "\n"
            self.txt.insert("end", hdr, "user" if role == "user" else "ai")
            self.txt.insert("end", text + "\n\n")

    def open_cur_url(self):
        if not self.current:
            return
        u = self.current.get("url") or ""
        if u.startswith("http"):
            # Ưu tiên mở đúng trình duyệt & đúng Profile Chrome gốc!
            exe = find_browser_exe(self.current.get("browser") or "")
            pdir = self.current.get("profile_dir") or ""
            if exe and pdir:
                try:
                    subprocess.Popen([exe, f"--profile-directory={pdir}", u])
                    self.status_lbl.configure(text=f"Đã mở đúng Profile ({pdir}) trên {self.current.get('browser')}!")
                    return
                except Exception:
                    pass
            webbrowser.open(u)
            self.status_lbl.configure(text="Đã mở link trên trình duyệt!")
        else:
            fp = self.current["path"].split("!")[0]
            if os.path.exists(fp) and sys.platform.startswith("win"):
                os.startfile(fp)

    def copy_cur(self):
        if not self.current:
            return
        data = self.current.get("url") or self.txt.get("1.0", "end").strip()
        if not data:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(data)
        self.status_lbl.configure(text="Đã copy link / nội dung!")

    def export_cur(self):
        if not self.current:
            return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="claude_history.txt", filetypes=[("Text", "*.txt"), ("Markdown", "*.md")])
        if fp:
            Path(fp).write_text(self.txt.get("1.0", "end"), encoding="utf-8")
            self.status_lbl.configure(text=f"Đã lưu: {os.path.basename(fp)}")

    def export_list_csv(self):
        if not self.filtered:
            return
        fp = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="danh_sach_lich_su_claude.csv", filetypes=[("CSV Excel", "*.csv")])
        if not fp:
            return
        with open(fp, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Thời gian", "Nguồn / Profile", "Tiêu đề", "Lượt / Tin", "Link / File"])
            for it in self.filtered:
                w.writerow([it["time_str"], it["source"], it["raw_title"], it.get("visits") or len(it["messages"]), it.get("url") or it["path"]])
        self.status_lbl.configure(text=f"Đã xuất {len(self.filtered)} dòng ra CSV!")


if __name__ == "__main__":
    if tk is None:
        items, dirs = auto_scan_all()
        print(f"Found {len(items)} entries across {dirs}")
    else:
        root = tk.Tk()
        ClaudeHistoryApp(root)
        root.mainloop()
