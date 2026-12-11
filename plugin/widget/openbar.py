#!/usr/bin/env python3
"""OpenBar (glass Tk version, text-only widget). No visible branding:
only session first-word + percent text rows docked above the taskbar.

Tiny always-on-top transparent widget. Hover a row for a compact
100x30 black glass tooltip (full session name + percent); move away
or click the widget to dismiss it. Semi-transparent with Windows
acrylic blur (dark tint). Drag to move, right-click for menu.

Per-session status: reads status_*.json files (plus legacy
status.json). ONLY sessions that called @pet (keep_on=true) are
displayed, one text row per pinned session. No @pet -> idle blank.

Usage:
  pythonw openbar.py                    # widget only, no auto-off
  pythonw openbar.py --auto-off-done 60 # exit when no pinned session remains
  pythonw openbar.py --demo             # demo cycle (status_demo.json, pinned)
"""
import ctypes
import json
import sys
import time
from pathlib import Path
from tkinter import Canvas, Menu, Toplevel, Tk, font as tkfont
from PIL import Image, ImageTk

# Crisp text on scaled displays: per-monitor DPI aware before any window
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

BASE = Path(__file__).resolve().parent
STATUS_FILE = BASE / "status.json"
CONFIG_FILE = BASE / "openbar_config.json"
ICON_FILE = BASE / "icon.png"
PET_W, PET_H = 190, 32
WIN_W = 120
ROW_H = 20
PAD = 4
MAX_ROWS = 6

# ui-ux-pro-max tokens, light glass adaptation
# SquirrelDisk-inspired dark purple glass palette (user preference)
GLASS_BG = "#21162E"
CORNER_KEY = GLASS_BG  # transparentcolor: corners outside radius are see-through
CARD_BG = "#2D213F"
CARD_EDGE = "#5B4A7A"
SHADOW = "#140B1E"
INK = "#F5F1FF"
MUTED = "#B9AECB"
FAINT = "#9A8FB3"
TEAL = "#B7A6FF"
TEAL_B = "#8B7CF6"
AMBER = "#F5B544"
ORANGE = "#FB7185"
GREEN = "#A3E635"
TRACK = "#17101F"
GREY = "#8A7FA3"


def acrylic_blur(window, alpha=150):
    """Best-effort Windows acrylic blur with a dark plum frosted tint."""
    try:
        window.update_idletasks()
        hwnd = window.winfo_id()
        # GradientColor packing: alpha<<24 | blue<<16 | green<<8 | red
        gradient = (alpha << 24) | (46 << 16) | (22 << 8) | 33

        class ACCENTPOLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class DATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.POINTER(ACCENTPOLICY)),
                        ("SizeOfData", ctypes.c_size_t)]

        accent = ACCENTPOLICY()
        accent.AccentState = 4  # ACCENT_ENABLE_ACRYLIC_BLURBEHIND
        accent.AccentFlags = 2
        accent.GradientColor = gradient
        accent.AnimationId = 0
        data = DATA()
        data.Attribute = 19  # WCA_ACCENT_POLICY
        data.Data = ctypes.pointer(accent)
        data.SizeOfData = ctypes.sizeof(accent)
        ctypes.windll.user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
    except Exception:
        pass


def _idle_status():
    return {"task": "No session", "percent": 0, "state": "idle",
            "detail": "Waiting for a session to start.",
            "steps": [{"label": "Waiting for session", "status": "current"}],
            "elapsed_sec": 0, "eta_sec": None, "updated_at": ""}


def load_best_status(auto_off_sec=0):
    """Newest pinned (@pet / keep_on=true) session status, or None."""
    files = sorted(BASE.glob("status_*.json"))
    if not files and STATUS_FILE.exists():
        files = [STATUS_FILE]
    best = None
    best_mt = None
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            mt = f.stat().st_mtime
        except Exception:
            continue
        if not data.get("keep_on"):
            continue
        if best_mt is None or mt > best_mt:
            best_mt = mt
            best = {**data, "_source": f.name, "_mtime": mt}
    return best


def load_active_statuses():
    """All active session statuses, newest activity first.

    No @pet call needed: every session with a running status file
    is shown. Done sessions vanish 3s after proper completion;
    running sessions stale for over 30 minutes are hidden.
    """
    files = sorted(BASE.glob("status_*.json"))
    if not files and STATUS_FILE.exists():
        files = [STATUS_FILE]
    out = []
    now = time.time()
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            mt = f.stat().st_mtime
        except Exception:
            continue
        if data.get("state") == "done" and (now - mt) > 3:
            continue
        if data.get("state") != "done" and (now - mt) > 1800:
            continue
        out.append({**data, "_source": f.name, "_mtime": mt})
    out.sort(key=lambda d: d.get("_mtime", 0), reverse=True)
    return out


def fmt_time(sec):
    if sec is None:
        return "--:--"
    sec = int(max(0, sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def rounded_rect_points(x1, y1, x2, y2, r):
    pts = []
    for cx, cy, a0 in [(x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0),
                       (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)]:
        for i in range(5):
            import math
            ang = math.radians(a0 + i * 22.5)
            pts.extend([cx + r * math.cos(ang), cy + r * math.sin(ang)])
    return pts


def wrap_text(text, font_obj, max_width):
    words = str(text).split()
    if not words:
        return [""]
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if font_obj.measure(trial) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class OpenBarApp:
    def __init__(self, root, start_popup=False, auto_off_done=0):
        self.root = root
        self.auto_off_sec = int(auto_off_done or 0)
        self.sessions = load_active_statuses()
        self.had_pinned = bool(self.sessions)
        self.status = self.sessions[0] if self.sessions else _idle_status()
        self.found = bool(self.sessions)
        self._fill_items = []
        self.popup = None
        self.popup_canvas = None
        self.animation = True
        self.enabled = True
        try:
            _cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            self.enabled = bool(_cfg.get("enabled", True))
        except Exception:
            pass
        self._close_after = None
        self._popup_source = None
        self.bob_phase = 0
        self.drag = None
        self._last_sig = None

        root.title("")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=GLASS_BG)
        try:
            root.attributes("-transparentcolor", CORNER_KEY)
        except Exception:
            pass
        try:
            root.attributes("-alpha", 0.86)
        except Exception:
            pass
        x, y = self._saved_pos()
        root.geometry(f"{WIN_W}x{self._win_height()}+{x}+{y}")

        self.canvas = Canvas(root, width=PET_W, height=PET_H, bg=GLASS_BG, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack()
        # bar-only widget: _draw_bars() builds one row per pinned session
        self._draw_bars()

        for seq in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
            self.canvas.bind(seq, self._press if "Press" in seq else (self._motion if "Motion" in seq else self._release))
        self.canvas.bind("<Button-3>", self._menu)
        # No popup at all: hover/click on rows does nothing by design.
        root.bind("<Escape>", lambda e: self._close_popup())

        acrylic_blur(root)
        self._refresh_bar()
        self._tick()
        self._poll()
        # bar-only: --popup is ignored (no popup by design)

    # ---------- position ----------
    def _workarea(self):
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        r = RECT()
        try:
            ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)
            return r.left, r.top, r.right, r.bottom
        except Exception:
            return (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())

    def _win_height(self, count=None):
        if count is None:
            count = len(getattr(self, "sessions", []) or [])
        rows = max(1, min(count, MAX_ROWS) + (1 if count > MAX_ROWS else 0))
        return PAD * 2 + rows * ROW_H

    def _default_pos(self):
        _, _, wr, wb = self._workarea()
        h = self._win_height()
        return wr - WIN_W - 16, wb - h - 2

    def _saved_pos(self):
        wl, wt, wr, wb = self._workarea()
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            x, y = int(cfg["x"]), int(cfg["y"])
            if wl <= x <= wr - 20 and wt <= y <= wb - 12:
                return x, y
        except Exception:
            pass
        return self._default_pos()

    def _save_pos(self):
        try:
            CONFIG_FILE.write_text(json.dumps({"x": self.root.winfo_x(), "y": self.root.winfo_y(),
                                               "enabled": bool(getattr(self, "enabled", True))}),
                                   encoding="utf-8")
        except Exception:
            pass

    # ---------- drag / click ----------
    def _press(self, e):
        self.drag = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), False, time.time())

    def _motion(self, e):
        if not self.drag:
            return
        px, py, wx, wy, moved, t0 = self.drag
        dx, dy = e.x_root - px, e.y_root - py
        if abs(dx) + abs(dy) > 6:
            moved = True
            self.drag = (px, py, wx, wy, True, t0)
        if moved:
            self.root.geometry(f"+{wx + dx}+{wy + dy}")
            if self.popup is not None:
                self._close_popup()

    def _release(self, e):
        if self.drag and not self.drag[4]:
            self._close_popup()
        if self.drag and self.drag[4]:
            self._save_pos()
        self.drag = None

    def _menu(self, e):
        m = Menu(self.root, tearoff=0, bg=CARD_BG, fg=INK, activebackground=TEAL,
                 activeforeground="white", font=("Segoe UI", 9))
        m.add_command(label="Toggle on/off", command=self._toggle_enabled)
        m.add_command(label="Animation on/off", command=lambda: setattr(self, "animation", not self.animation))
        m.add_command(label="Reset position", command=self._reset_pos)
        m.add_separator()
        m.add_command(label="Exit", command=self.root.destroy)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _reset_pos(self):
        x, y = self._default_pos()
        self.root.geometry(f"{WIN_W}x{self._win_height()}+{x}+{y}")
        self._save_pos()
        self._close_popup()

    # ---------- animation / bar ----------
    def _tick(self):
        if self.animation and self.found:
            self.bob_phase += 1
            try:
                for item, state in getattr(self, "_fill_items", []):
                    if state == "running":
                        self.canvas.itemconfig(
                            item, fill=TEAL_B if (self.bob_phase // 2) % 2 == 0 else "#A78BFA")
            except Exception:
                pass
        self.root.after(700, self._tick)

    def _draw_bars(self):
        """Text-only rows: [session-id] [pct%]. No progress bars.
        Newest pinned on top; idle @pet? row when none pinned."""
        sessions = self.sessions if self.found else []
        rows = sessions[:MAX_ROWS]
        extra = len(sessions) - len(rows)
        total_rows = len(rows) + (1 if extra else 0) if rows else 1
        H = PAD * 2 + total_rows * ROW_H
        try:
            cur_x, cur_y = self.root.winfo_x(), self.root.winfo_y()
            cur_w, cur_h = self.root.winfo_width(), self.root.winfo_height()
            if cur_w >= 100 and cur_h >= 20:  # mapped window only (not pre-map 1x1)
                nx = max(0, cur_x + cur_w - WIN_W)
                ny = max(0, cur_y + cur_h - H)
                self.root.geometry(f"{WIN_W}x{H}+{nx}+{ny}")
        except Exception:
            pass
        cv = self.canvas
        cv.config(width=WIN_W, height=H)
        cv.delete("all")
        self._fill_items = []
        f_lab = tkfont.Font(family="Segoe UI", size=8, weight="bold")
        f_pct = tkfont.Font(family="Segoe UI", size=9, weight="bold")
        if not getattr(self, "enabled", True):
            cv.create_text(8, PAD + 4, text="off", anchor="nw", fill=FAINT, font=f_lab)
            return
        if not rows:
            y = PAD
            cv.create_text(8, y + 4, text="", anchor="nw", fill=FAINT, font=f_lab)
            return
        for i, s in enumerate(rows):
            y = PAD + i * ROW_H
            state = s.get("state", "idle")
            pct = s.get("percent")
            if pct is None:
                pct = 50 if state == "running" else 0
            pct = max(0, min(100, float(pct)))
            text_color = GREEN if state == "done" else (ORANGE if state == "error" else TEAL)
            _task = str(s.get("task", "")).strip()
            _first = _task.split()[0].strip("[]()") if _task.split() else ""
            sid = (_first or (s.get("_source", "").replace("status_", "").replace(".json", "") or "?"))[:14]
            while sid and f_lab.measure(sid) > 62:
                sid = sid[:-1].rstrip()
            cv.create_text(8, y + 4, text=sid, anchor="nw", fill=MUTED, font=f_lab)
            pct_item = cv.create_text(WIN_W - 8, y + 3, text=f"{int(round(pct))}%",
                                      anchor="ne", fill=text_color, font=f_pct)
            self._fill_items.append((pct_item, state))
        if extra:
            y = PAD + len(rows) * ROW_H
            cv.create_text(WIN_W // 2, y + 2, text=f"+{extra} more",
                           anchor="n", fill=FAINT, font=f_lab)

    def _refresh_bar(self):
        self._draw_bars()

    # ---------- polling (per-session, @pet gated) ----------
    def _poll(self):
        sessions = load_active_statuses()
        if not sessions:
            if self.had_pinned and self.auto_off_sec and getattr(self, "enabled", True):
                self.root.destroy()
                return
            cur, found = [], False
        else:
            cur, found = sessions, True
            self.had_pinned = True
        sig = json.dumps(cur, sort_keys=True, default=str)
        if sig != self._last_sig:
            self._last_sig = sig
            self.sessions = cur
            self.found = found
            self.status = cur[0] if cur else _idle_status()
            self._draw_bars()
            if self.popup is not None:
                self._draw_popup()
        self.root.after(600, self._poll)

    # ---------- hover popup (black glass) ----------
    def _hover_poll(self):
        # Transparent (colorkey) areas do not reliably deliver Tk
        # Enter/Motion, so poll the OS cursor position directly.
        try:
            if getattr(self, "enabled", True) and self.found:
                class POINT(ctypes.Structure):
                    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
                pt = POINT()
                ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
                wx, wy = self.root.winfo_rootx(), self.root.winfo_rooty()
                ww, wh = self.root.winfo_width(), self.root.winfo_height()
                rx, ry = pt.x - wx, pt.y - wy
                if 0 <= rx < ww and 0 <= ry < wh:
                    self._cancel_close()
                    from types import SimpleNamespace
                    self._hover_move(SimpleNamespace(y=ry))
                elif self.popup is not None:
                    px, py = self.popup.winfo_rootx(), self.popup.winfo_rooty()
                    pw, ph = self.popup.winfo_width(), self.popup.winfo_height()
                    if px <= pt.x < px + pw and py <= pt.y < py + ph:
                        self._cancel_close()
                    else:
                        self._schedule_close()
        except Exception:
            pass
        self.root.after(150, self._hover_poll)


    def _cancel_close(self):
        if getattr(self, "_close_after", None):
            try:
                self.root.after_cancel(self._close_after)
            except Exception:
                pass
            self._close_after = None

    def _schedule_close(self):
        self._cancel_close()
        self._close_after = self.root.after(300, self._close_popup)

    def _hover_enter(self, e):
        self._cancel_close()
        self._hover_move(e)

    def _hover_motion(self, e):
        self._cancel_close()
        self._hover_move(e)

    def _hover_leave(self, e):
        if self.popup is not None:
            self._schedule_close()

    def _hover_move(self, e):
        if not getattr(self, "enabled", True) or not self.found or not self.sessions:
            return
        vis = self.sessions[:MAX_ROWS]
        if not vis:
            return
        idx = int((e.y - PAD) // ROW_H)
        idx = max(0, min(idx, len(vis) - 1))
        src = vis[idx].get("_source")
        if self.popup is None:
            self._popup_source = src
            self._open_popup()
        elif self._popup_source != src:
            self._popup_source = src
            self._draw_popup()

    def _toggle_enabled(self):
        self.enabled = not getattr(self, "enabled", True)
        self._close_popup()
        self._save_pos()
        self._draw_bars()

    def _toggle_popup(self):
        if self.popup is not None:
            self._close_popup()
        else:
            self._open_popup()

    def _close_popup(self):
        self._cancel_close()
        if self.popup is not None:
            try:
                self.popup.destroy()
            except Exception:
                pass
            self.popup = None
            self.popup_canvas = None

    def _open_popup(self):
        win = Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=GLASS_BG)
        try:
            win.attributes("-transparentcolor", CORNER_KEY)
        except Exception:
            pass
        try:
            win.attributes("-alpha", 0.88)
        except Exception:
            pass
        self.popup = win
        self._popup_anchor = (self.root.winfo_x(), self.root.winfo_y())
        self.popup_canvas = Canvas(win, bg=GLASS_BG, highlightthickness=0, bd=0, cursor="arrow")
        self.popup_canvas.pack(fill="both", expand=True)
        self.popup_canvas.bind("<Enter>", lambda e: self._cancel_close())
        self.popup_canvas.bind("<Leave>", lambda e: self._schedule_close())
        acrylic_blur(win, alpha=150)
        try:
            self._popup_icon = ImageTk.PhotoImage(Image.open(ICON_FILE).resize((34, 34), Image.LANCZOS))
        except Exception:
            self._popup_icon = None
        self._draw_popup()
        win.bind("<Escape>", lambda e: self._close_popup())

    def _draw_popup(self):
        # Compact 100x30 hover tooltip: full session name + percent only.
        cv = self.popup_canvas
        win = self.popup
        if cv is None or win is None:
            return
        st = self.status
        if getattr(self, "_popup_source", None):
            for _s in getattr(self, "sessions", []) or []:
                if _s.get("_source") == self._popup_source:
                    st = _s
                    break
        state = st.get("state", "idle") if self.found else "idle"
        pct = st.get("percent")
        if pct is None:
            pct = 50 if state == "running" else 0
        pct = max(0, min(100, float(pct)))
        pct_text = f"{int(round(pct))}%" if self.found else "@pet?"
        color = GREEN if state == "done" else (ORANGE if state == "error" else TEAL)
        name = (st.get("task") or "No @pet session") if self.found else "No @pet session"
        W, H = 100, 30
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        ax, ay = getattr(self, "_popup_anchor", (self.root.winfo_x(), self.root.winfo_y()))
        x = max(8, min(ax + self.root.winfo_width() - W, sw - W - 8))
        y = ay - H - 8
        if y < 8:
            y = ay + self.root.winfo_height() + 8
        if y + H > sh - 8:
            y = max(8, sh - H - 8)
        try:
            win.geometry(f"{W}x{H}+{x}+{y}")
        except Exception:
            pass
        cv.config(width=W, height=H)
        cv.delete("all")
        cv.create_polygon(rounded_rect_points(1, 1, W - 1, H - 1, 14),
                          fill="#050507", outline="#3F3F46", width=1, smooth=True)
        f_name = tkfont.Font(family="Segoe UI", size=8, weight="bold")
        f_pct = tkfont.Font(family="Segoe UI", size=9, weight="bold")
        avail = W - 24 - f_pct.measure(pct_text)
        disp = name
        while disp and f_name.measure(disp) > avail:
            disp = disp[:-1].rstrip()
        if len(disp) < len(name):
            disp = disp.rstrip(" .") + "…"
        cv.create_text(8, 15, text=disp, anchor="w", fill=INK, font=f_name)
        cv.create_text(W - 8, 15, text=pct_text, anchor="e", fill=color, font=f_pct)


def demo_cycle(app, idx=0):
    seq = [
        ("Design widget", 20, 75),
        ("Build widget window", 55, 40),
        ("Wire session status", 80, 15),
        ("Final check", 100, 0),
    ]
    label, pct, eta = seq[idx % len(seq)]
    done_all = pct >= 100
    steps = []
    for j, (lab, _, _) in enumerate(seq):
        if done_all or j < (idx % len(seq)):
            st = "done"
        elif j == idx % len(seq):
            st = "current"
        else:
            st = "pending"
        steps.append({"label": lab, "status": st})
    data = {"task": "Demo preview", "percent": pct,
            "state": "done" if done_all else "running",
            "detail": label, "steps": steps,
            "elapsed_sec": (idx % len(seq)) * 20,
            "eta_sec": eta if not done_all else 0,
            "updated_at": time.strftime("%H:%M:%S")}
    try:
        (BASE / "status_demo.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    app.root.after(3000, lambda: demo_cycle(app, idx + 1))


def main():
    auto_off = 0
    if "--auto-off-done" in sys.argv:
        try:
            auto_off = int(sys.argv[sys.argv.index("--auto-off-done") + 1])
        except Exception:
            auto_off = 0
    # single instance: exclusive local port lock (plugin spawn is safe)
    import socket
    _lock = socket.socket()
    try:
        _lock.bind(("127.0.0.1", 48777))
        _lock.listen(1)
    except OSError:
        return
    root = Tk()
    app = OpenBarApp(root, start_popup=("--popup" in sys.argv), auto_off_done=auto_off)
    if "--demo" in sys.argv:
        root.after(500, lambda: demo_cycle(app, 0))
    root.mainloop()


if __name__ == "__main__":
    main()
