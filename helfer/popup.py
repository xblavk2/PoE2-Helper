"""Fenster im Spiel wie bei Exiled Exchange 2: Strg+D zeigt Preis, Upgrade-Urteil und Map-Check direkt
neben dem Inventar bzw. der Truhe – ohne dem Spiel den Fokus zu nehmen.

Ablauf wie bei EE2:
- Das Fenster erscheint neben dem Spiel-Panel, auf dessen Seite das Item liegt (Panelbreite = Fensterhöhe
  × 986/1600). Ohne Spielfenster erscheint es neben dem Mauszeiger.
- Es schließt sich von selbst, sobald die Maus sich vom Item wegbewegt – außer Strg ist gedrückt.
- Mit gedrückter Strg-Taste hineinfahren: dann bleibt es offen und lässt sich bedienen (Filter, Knöpfe).
- Esc oder × schließt es und gibt den Fokus ans Spiel zurück. Ein Klick daneben schließt es auch.

Tk läuft in einem eigenen Thread; alle Aufrufe von außen gehen über eine Warteschlange.
Es wird nichts im Spiel ausgelöst – das Fenster zeigt nur an.
"""
from __future__ import annotations

import os
import queue
import threading
import webbrowser

from . import winapi as W
from .sprache import T, prozent

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "fonts")
FONT_FILES = ("alegreya-sc-latin-500-normal.ttf", "alegreya-sc-latin-700-normal.ttf",
              "alegreya-sans-latin-400-normal.ttf", "alegreya-sans-latin-500-normal.ttf",
              "alegreya-sans-latin-700-normal.ttf")

# Farben wie in style.css
VOID, PANEL, PANEL2, WELL = "#0b0a08", "#13110d", "#1c1914", "#070605"
LINE, LINE2, BRONZE, BRONZE_DIM = "#2a2319", "#43372a", "#8d672c", "#4f3b1e"
GOLD, GOLD_HI, TITLE = "#d5b863", "#e9d687", "#e0cb98"
TEXT, LABEL, MOD = "#d2cfc8", "#8c867b", "#8888ff"
GOOD, WARN, BAD, COOL, CORR = "#84c46c", "#e3a74b", "#ea4f4f", "#9fc7e0", "#dd0022"
# Seltenheit: (Textfarbe, Kante, Balken)
RARITY = {"normal": ("#c8c8c8", "#6d6a64", "#262421"), "magic": ("#8888ff", "#5b4fb3", "#1c1938"),
          "rare": ("#ffff77", "#c9a959", "#3a2e12"), "unique": ("#d88a4f", "#d18a52", "#3d1f0e"),
          "gem": ("#74cabf", "#3e8e86", "#0f2c29"), "currency": ("#aa9e82", "#8a7f63", "#26221a")}
VERDICT = {"upgrade": GOOD, "first": GOOD, "sidegrade": WARN, "worse": BAD, "unsuitable": LABEL, "info": LABEL}
MAP_VERDICT = {"run": GOOD, "careful": WARN, "avoid": BAD, "info": LABEL}
MAP_COL = {"d": BAD, "w": WARN, "g": GOOD, "s": LABEL, "": TEXT}
MAP_SYM = {"d": "☠", "w": "!", "g": "✓", "s": "·", "": "○"}

BASE_W = 440                 # Breite bei 100 % (EE2: 28,75 rem ≈ 460 px)
CLOSE_DIST = 48              # so weit darf die Maus vom Item weg, bevor das Fenster zugeht (EE2: 2,5 × Schrift)
VK_CONTROL, VK_ESCAPE, VK_LBUTTON, VK_RBUTTON = 0x11, 0x1B, 0x01, 0x02


# ------------------------------------------------------------------ Windows-Helfer
if W.IS_WINDOWS:
    import ctypes
    from ctypes import wintypes as wt

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    _u32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    _u32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _u32.GetAsyncKeyState.restype = ctypes.c_short
    _u32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    _u32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
    _u32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
    _u32.FindWindowW.restype = wt.HWND
    _u32.GetForegroundWindow.restype = wt.HWND
    _u32.SetForegroundWindow.argtypes = [wt.HWND]
    _u32.IsIconic.argtypes = [wt.HWND]
    _u32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
    _u32.GetParent.argtypes = [wt.HWND]
    _u32.GetParent.restype = wt.HWND
    _u32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
    _u32.MonitorFromPoint.restype = wt.HMONITOR
    _gdi.AddFontResourceExW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.c_void_p]

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    _u32.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(_MONITORINFO)]


def cursor_pos() -> tuple[int, int] | None:
    if not W.IS_WINDOWS:
        return None
    pt = wt.POINT()
    return (pt.x, pt.y) if _u32.GetCursorPos(ctypes.byref(pt)) else None


def key_down(vk: int) -> bool:
    return bool(W.IS_WINDOWS and _u32.GetAsyncKeyState(vk) & 0x8000)


def key_pressed(vk: int) -> bool:
    """Gerade gedrückt oder seit der letzten Abfrage kurz angetippt."""
    return bool(W.IS_WINDOWS and _u32.GetAsyncKeyState(vk) & 0x8001)


def game_window():
    if not W.IS_WINDOWS:
        return None
    try:
        return _u32.FindWindowW("POEWindowClass", None) or _u32.FindWindowW(None, "Path of Exile 2") or None
    except Exception:  # noqa: BLE001
        return None


def client_rect(hwnd) -> tuple[int, int, int, int] | None:
    """Spielbereich in Bildschirmpixeln: (x, y, Breite, Höhe)."""
    if not (W.IS_WINDOWS and hwnd):
        return None
    try:
        if _u32.IsIconic(hwnd):
            return None
        r = wt.RECT()
        if not _u32.GetClientRect(hwnd, ctypes.byref(r)):
            return None
        pt = wt.POINT(0, 0)
        _u32.ClientToScreen(hwnd, ctypes.byref(pt))
        w, h = r.right - r.left, r.bottom - r.top
        return (pt.x, pt.y, w, h) if w > 200 and h > 200 else None
    except Exception:  # noqa: BLE001
        return None


def work_area(x: int, y: int) -> tuple[int, int, int, int] | None:
    if not W.IS_WINDOWS:
        return None
    try:
        mon = _u32.MonitorFromPoint(wt.POINT(x, y), 2)
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if not _u32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return None
        r = mi.rcWork
        return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:  # noqa: BLE001
        return None


def load_fonts() -> bool:
    """Alegreya (OFL) nur für diesen Prozess laden – nichts wird im System installiert."""
    if not W.IS_WINDOWS:
        return False
    ok = False
    for f in FONT_FILES:
        p = os.path.join(FONT_DIR, f)
        if os.path.isfile(p):
            try:
                ok = bool(_gdi.AddFontResourceExW(p, 0x10, None)) or ok      # FR_PRIVATE
            except Exception:  # noqa: BLE001
                pass
    return ok


def use_tag(mode: str, data: dict) -> bool:
    """Kleines Preisschild statt Fenster? auto = alles außer Ausrüstung und Waystones."""
    if mode == "small":
        return True
    if mode == "full":
        return False
    return not data.get("map") and not (data.get("eval") or {}).get("slot")


def tag_parts(data: dict) -> list[tuple[str, str]]:
    """Inhalt des Preisschilds: [(Text, Farbe)] – Preis, Stapelwert und bei Ausrüstung/Waystones das Urteil."""
    pr, ev, mp = data.get("price") or {}, data.get("eval") or {}, data.get("map")
    st = pr.get("status")
    out: list[tuple[str, str]] = []
    if st == "ok":
        title = pr.get("title") or ""
        conv = pr.get("conv") or [title[4:] if title.startswith("ca. ") else title]
        out += [(c, GOLD_HI if k == 0 else TEXT) for k, c in enumerate(conv)]
    elif st == "loading":
        out.append(("…", LABEL))
    elif not mp:
        out.append((T("kein Preis"), LABEL))
    head = (mp or ev).get("headline") or ""
    if head and (mp or ev.get("slot")):      # Gems und Runen: nur der Preis, Tipps stehen im Fenster
        col = (MAP_VERDICT if mp else VERDICT).get((mp or ev).get("verdict"), LABEL)
        out.append((head.split(" – ")[0].split(" (")[0], col))
    return out


def tag_stack(data: dict) -> str:
    """Zweite Zeile im Preisschild: Wert des ganzen Stapels."""
    pr = data.get("price") or {}
    cs = pr.get("conv_stack") or []
    return f"×{pr.get('stack')} = " + "  /  ".join(cs) if cs else ""


def place_tag(w: int, h: int, trigger: tuple[int, int] | None, area: tuple[int, int, int, int],
              gap: int = 20) -> tuple[int, int]:
    """Preisschild rechts unter der Maus, am Rand auf die andere Seite geklappt."""
    ax, ay, aw, ah = area
    tx, ty = trigger or (ax + aw // 2, ay + ah // 2)
    x = tx + gap if tx + gap + w <= ax + aw else tx - gap - w
    y = ty + gap if ty + gap + h <= ay + ah else ty - gap - h
    return max(ax, x), max(ay, y)


def place(win_w: int, win_h: int, trigger: tuple[int, int] | None, game: tuple[int, int, int, int] | None,
          margin: int = 8, screen: tuple[int, int] = (1920, 1080)) -> tuple[int, int, int]:
    """Wohin mit dem Fenster? (x, y, maximale Höhe). Neben dem Panel wie bei EE2: Liegt das Item rechts
    (Inventar), kommt das Fenster links neben das Inventar, sonst rechts neben die Truhe."""
    if game:
        gx, gy, gw, gh = game
        panel = int(gh * 986 / 1600)
        cx = trigger[0] if trigger else gx + gw
        if cx >= gx + gw / 2:
            x = gx + gw - panel - win_w - margin
        else:
            x = gx + panel + margin
        x = max(gx + margin, min(x, gx + gw - win_w - margin))
        top = gy + int(gh * .05)
        max_h = gh - int(gh * .05) - margin
        return x, top, max_h
    # ohne Spielfenster: neben dem Mauszeiger, im Arbeitsbereich des Monitors
    tx, ty = trigger or (100, 100)
    wa = work_area(tx, ty) or (0, 0, screen[0], screen[1])
    ax, ay, aw, ah = wa
    x = tx + 24 if tx + 24 + win_w <= ax + aw else tx - 24 - win_w
    x = max(ax + margin, min(x, ax + aw - win_w - margin))
    max_h = ah - 2 * margin
    y = max(ay + margin, min(ty - 40, ay + ah - min(win_h, max_h) - margin))
    return x, y, max_h


# ------------------------------------------------------------------ Fenster
class Popup:
    """provider() liefert den Inhalt (dict), actions sind Rückrufe für Knöpfe und Filter."""

    def __init__(self, provider, actions: dict, scale=lambda: 1.0, log_error=None, mode=lambda: "full"):
        self.provider = provider
        self.actions = actions
        self.scale_fn = scale
        self.mode_fn = mode                 # auto / small / full
        self.expanded = False               # Preisschild wurde zum Fenster aufgeklappt
        self.is_tag = False
        self.log_error = log_error or (lambda *_a: None)
        self.q: queue.Queue = queue.Queue()
        self.error: str | None = None
        self.visible = False
        self.locked = False                 # Maus war drin (mit Strg) – bleibt offen
        self.active = False                 # das Fenster hat den Fokus (wurde angeklickt)
        self.trigger: tuple[int, int] | None = None
        self.game_hwnd = None
        self.raw_key: str | None = None
        self._ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="overlay", daemon=True)

    # ---- von außen (jeder Thread)
    def start(self) -> bool:
        self.thread.start()
        self._ready.wait(5)
        return self.error is None

    def show(self, trigger: tuple[int, int] | None = None, note: str = "") -> None:
        self.q.put(("show", trigger, note))

    def refresh(self) -> None:
        self.q.put(("refresh",))

    def hide(self) -> None:
        self.q.put(("hide",))

    def focus_changed(self, kind: str) -> None:
        self.q.put(("focus", kind))

    def stop(self) -> None:
        self.q.put(("stop",))

    # ---- Tk-Thread
    def _run(self) -> None:
        try:
            import tkinter as tk
            import tkinter.font as tkfont
        except Exception as e:  # noqa: BLE001 – Python ohne Tk: Overlay einfach aus
            self.error = T("Tkinter fehlt: {}", e)
            self._ready.set()
            return
        try:
            self.tk, self.tkfont = tk, tkfont
            fonts_ok = load_fonts()
            root = tk.Tk()
            self.root = root
            root.withdraw()
            root.title(T("PoE2 Helfer – Overlay"))
            root.configure(bg=BRONZE_DIM)
            root.overrideredirect(True)
            try:
                root.attributes("-topmost", True)
            except tk.TclError:
                pass
            # Windows ignoriert das erste Anzeigen, wenn der Starter (Go, HideWindow) SW_HIDE vorgibt:
            # einmal unsichtbar außerhalb des Bildschirms zeigen und wieder verstecken.
            root.geometry("1x1-32000-32000")
            root.deiconify()
            root.update_idletasks()
            root.withdraw()
            self.dpi = max(1.0, root.winfo_fpixels("1i") / 96.0)
            families = set(tkfont.families(root))
            self.f_sc = "Alegreya SC Medium" if "Alegreya SC Medium" in families else (
                "Alegreya SC" if "Alegreya SC" in families else "Palatino Linotype")
            self.f_scb = "Alegreya SC" if "Alegreya SC" in families else "Palatino Linotype"
            self.f_sans = "Alegreya Sans" if "Alegreya Sans" in families else "Segoe UI"
            self.f_sym = "Segoe UI Symbol" if "Segoe UI Symbol" in families else self.f_sans
            self.fonts_loaded = fonts_ok
            root.bind("<Escape>", lambda _e: self._close(return_focus=True))
            root.bind("<FocusIn>", lambda _e: self._set_active(True))
            root.bind("<MouseWheel>", self._wheel)
            self._ready.set()
            root.after(40, self._tick)
            root.mainloop()
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            self.log_error("Overlay", e)
            self._ready.set()
        finally:
            self._cleanup()

    def _cleanup(self) -> None:
        """Alle Tk-Objekte in diesem Thread freigeben – sonst bricht Tcl beim Beenden mit einer Meldung ab."""
        self.canvas = self.body = None
        self.root = None
        import gc
        gc.collect()

    def _set_active(self, on: bool) -> None:
        self.active = on
        if on:
            self.locked = True

    def _tick(self) -> None:
        try:
            while True:
                cmd = self.q.get_nowait()
                if cmd[0] == "show":
                    self._show(cmd[1], cmd[2])
                elif cmd[0] == "refresh" and self.visible:
                    self._render()
                elif cmd[0] == "hide":
                    self._close(return_focus=False)
                elif cmd[0] == "focus":
                    if cmd[1] == "game" and self.visible and self.active:
                        self._close(return_focus=False)       # zurück ins Spiel geklickt
                    if cmd[1] != "helper":
                        self.active = False
                elif cmd[0] == "stop":
                    self.visible = False
                    self.root.destroy()          # beendet mainloop; aufgeräumt wird in _run
                    return
        except queue.Empty:
            pass
        except Exception as e:  # noqa: BLE001 – das Overlay darf den Helfer nie mitreißen
            self.log_error("Overlay", e)
        if self.visible:
            self._watch_mouse()
        self.root.after(40 if self.visible else 120, self._tick)

    def _watch_mouse(self) -> None:
        # Esc auch ohne Fokus: Das Spiel bekommt die Taste ebenfalls (schließt z. B. das Inventar)
        if not self.active and key_pressed(VK_ESCAPE):
            self._close(return_focus=False)
            return
        pos = cursor_pos()
        if pos is None:
            return
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        inside = x - 4 <= pos[0] <= x + w + 4 and y - 4 <= pos[1] <= y + h + 4
        if self.is_tag:                          # Preisschild: mit Strg darauf fahren klappt das Fenster auf
            if inside and key_down(VK_CONTROL):
                self._expand()
            elif not key_down(VK_CONTROL) and self.trigger and not inside and \
                    ((pos[0] - self.trigger[0]) ** 2 + (pos[1] - self.trigger[1]) ** 2) ** .5 > CLOSE_DIST * self.dpi:
                self._close(return_focus=False)
            return
        if not self.locked:
            if inside and key_down(VK_CONTROL):
                self.locked = True
            elif inside:
                self.locked = True              # auch ohne Strg: wer hineinfährt, will lesen
            elif key_down(VK_CONTROL):
                return
            elif self.trigger and ((pos[0] - self.trigger[0]) ** 2 + (pos[1] - self.trigger[1]) ** 2) ** .5 \
                    > CLOSE_DIST * self.dpi:
                self._close(return_focus=False)
            return
        # festgehalten: ein Klick daneben schließt (der Klick geht ganz normal ans Spiel)
        if not inside and (key_down(VK_LBUTTON) or key_down(VK_RBUTTON)) and not self.active:
            self._close(return_focus=False)

    def _wheel(self, e) -> None:
        if getattr(self, "canvas", None) is not None and self._scrollable:
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _expand(self) -> None:
        self.expanded = True
        self.locked = True
        self._render()

    def _show(self, trigger, note: str) -> None:
        self.expanded = bool(note)           # „Gespeichert …“ immer im Fenster zeigen
        self.trigger = trigger or cursor_pos()
        self.locked = False
        self.active = False
        self.note = note
        self.game_hwnd = game_window()
        key_pressed(VK_ESCAPE)               # alten Tastendruck vergessen
        self._render(new_item=True)

    def _close(self, return_focus: bool) -> None:
        if not self.visible:
            return
        if return_focus and self.game_hwnd and W.IS_WINDOWS:
            try:
                _u32.SetForegroundWindow(self.game_hwnd)   # erst das Spiel nach vorn, dann verstecken
            except Exception:  # noqa: BLE001
                pass
        self.root.withdraw()
        self.visible = False
        self.locked = False
        self.active = False

    # ------------------------------------------------------------------ Aufbau
    def _font(self, fam: str, size: float, bold: bool = False):
        s = max(.75, min(2.0, float(self.scale_fn() or 1.0)))
        return (fam, -round(size * s * self.dpi), "bold" if bold else "normal")

    def _render(self, new_item: bool = False) -> None:
        tk = self.tk
        try:
            data = self.provider() or {}
        except Exception as e:  # noqa: BLE001
            self.log_error("Overlay-Daten", e)
            return
        ev = data.get("eval")
        mp = data.get("map")
        if not ev and not mp:
            return
        raw_key = data.get("raw_key")
        if new_item or raw_key != self.raw_key:
            self.raw_key = raw_key
        s = max(.75, min(2.0, float(self.scale_fn() or 1.0)))
        self.W = int(BASE_W * s * self.dpi)
        self.pad = int(12 * s * self.dpi)
        for wdg in self.root.winfo_children():
            wdg.destroy()
        self.is_tag = not self.expanded and use_tag(self.mode_fn(), data)
        if self.is_tag:
            self._render_tag(data)
            return
        outer = tk.Frame(self.root, bg=BRONZE, padx=1, pady=1)
        outer.pack(fill="both", expand=True)
        inner = tk.Frame(outer, bg=VOID, padx=1, pady=1)
        inner.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(inner, bg=PANEL, highlightthickness=0, bd=0, width=self.W)
        self.canvas.pack(fill="both", expand=True)
        body = tk.Frame(self.canvas, bg=PANEL)
        self.canvas.create_window((0, 0), window=body, anchor="nw", width=self.W)
        self.body = body

        rarity = ((ev or {}).get("rarity") or "normal").lower()
        if mp:
            rarity = (mp.get("rarity") or rarity).lower()
        self._band(body, ev or {}, rarity, mp)
        if getattr(self, "note", ""):
            self._text(body, self.note, GOLD_HI, self._font(self.f_sans, 14, True), pady=(6, 0))
        if mp:
            self._map_block(body, mp)
        elif ev:
            self._verdict_block(body, ev)
        pr = data.get("price")
        if pr:
            self._price_block(body, pr, ev or {})
        self._footer(body, data)

        body.update_idletasks()
        req_h = body.winfo_reqheight()
        x, y, max_h = place(self.W + 4, req_h + 4, self.trigger, client_rect(self.game_hwnd),
                            screen=(self.root.winfo_screenwidth(), self.root.winfo_screenheight()))
        h = min(req_h, max_h - 4)
        self._scrollable = req_h > h
        self.canvas.configure(height=h, scrollregion=(0, 0, self.W, req_h))
        self.root.geometry(f"{self.W + 4}x{h + 4}+{x}+{y}")
        if not self.visible:
            self.root.deiconify()           # override-redirect: Tk zeigt ohne Fokus (SW_SHOWNOACTIVATE)
            self.visible = True
        self.root.lift()
        self._topmost()

    def _render_tag(self, data: dict) -> None:
        tk = self.tk
        self.canvas, self._scrollable = None, False
        outer = tk.Frame(self.root, bg=BRONZE, padx=1, pady=1, cursor="hand2")
        outer.pack()
        row = tk.Frame(outer, bg=WELL, padx=int(7 * self.dpi), pady=int(2 * self.dpi))
        row.pack(fill="x")
        widgets = [outer, row]
        for i, (text, col) in enumerate(tag_parts(data)):
            lbl = tk.Label(row, text=text, bg=WELL, fg=col, font=self._font(self.f_sans, 17 if i == 0 else 14, i == 0))
            lbl.pack(side="left", padx=(0 if i == 0 else int(8 * self.dpi), 0))
            widgets.append(lbl)
        stack = tag_stack(data)
        if stack:
            lbl = tk.Label(outer, text=stack, bg=WELL, fg=LABEL, font=self._font(self.f_sans, 13), anchor="w",
                           padx=int(7 * self.dpi))
            lbl.pack(fill="x")
            widgets.append(lbl)
        for wdg in widgets:
            wdg.bind("<Button-1>", lambda _e: self._expand())
        outer.update_idletasks()
        w, h = outer.winfo_reqwidth(), outer.winfo_reqheight()
        t = self.trigger or (100, 100)
        area = client_rect(self.game_hwnd) or work_area(*t) or \
            (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        x, y = place_tag(w, h, t, area, int(20 * self.dpi))
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        if not self.visible:
            self.root.deiconify()
            self.visible = True
        self.root.lift()
        self._topmost()

    def _topmost(self) -> None:
        if not W.IS_WINDOWS:
            return
        try:
            hwnd = _u32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            # HWND_TOPMOST, ohne Aktivieren/Verschieben/Größe
            _u32.SetWindowPos(hwnd, wt.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        except Exception:  # noqa: BLE001
            pass

    # ---- Bausteine
    def _text(self, parent, text, fg=TEXT, font=None, pady=(0, 0), padx=None, anchor="w", justify="left"):
        lbl = self.tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=font or self._font(self.f_sans, 14),
                            anchor=anchor, justify=justify, wraplength=self.W - 2 * self.pad)
        lbl.pack(fill="x", padx=self.pad if padx is None else padx, pady=pady)
        return lbl

    def _sep(self, parent, color=BRONZE_DIM, pady=6) -> None:
        c = self.tk.Canvas(parent, bg=parent["bg"], height=7, highlightthickness=0, bd=0, width=self.W)
        c.pack(fill="x", pady=(pady, pady))
        w = self.W
        steps = 24
        for i in range(steps):         # läuft zu den Enden aus wie im Spiel
            t = i / (steps - 1)
            a = min(t, 1 - t) * 2
            col = _mix(PANEL, color, min(1.0, a * 1.6))
            c.create_line(int(w * i / steps), 3, int(w * (i + 1) / steps), 3, fill=col)
        c.create_polygon(w // 2, 0, w // 2 + 3, 3, w // 2, 6, w // 2 - 3, 3, fill=PANEL, outline=color)

    def _band(self, parent, ev: dict, rarity: str, mp: dict | None) -> None:
        tk = self.tk
        rc, edge, band = RARITY.get(rarity, RARITY["normal"])
        name = (ev.get("name") or ev.get("title") or "Item")
        base = ev.get("base") if ev.get("base") and ev.get("base") != name else ""
        f1 = self._font(self.f_sc, 21)
        f2 = self._font(self.f_sc, 16)
        fm1 = self.tkfont.Font(font=f1)
        lines = 1 + (1 if base and rarity in ("rare", "unique") else 0)
        h = int(fm1.metrics("linespace") * (1.25 if lines == 1 else 2.25)) + int(10 * self.dpi)
        c = tk.Canvas(parent, bg=band, height=h, highlightthickness=0, bd=0, width=self.W)
        c.pack(fill="x")
        dark = _mix(band, "#000000", .45)
        for i in range(h):               # Verlauf: dunkel – Balkenfarbe – dunkel
            t = i / max(1, h - 1)
            k = 1 - abs(t - .45) / .55
            c.create_line(0, i, self.W, i, fill=_mix(dark, band, max(0.0, min(1.0, k))))
        c.create_line(0, 0, self.W, 0, fill=edge)
        c.create_line(0, h - 1, self.W, h - 1, fill=edge)
        for x in (int(14 * self.dpi), self.W - int(14 * self.dpi)):
            r = int(5 * self.dpi)
            c.create_polygon(x, h // 2 - r, x + r, h // 2, x, h // 2 + r, x - r, h // 2, fill=dark, outline=edge)
        if lines == 2:
            c.create_text(self.W // 2, int(h * .34), text=name, fill=rc, font=f1, width=self.W - int(60 * self.dpi))
            c.create_text(self.W // 2, int(h * .72), text=base, fill=rc, font=f2, width=self.W - int(60 * self.dpi))
        else:
            c.create_text(self.W // 2, h // 2, text=name, fill=rc, font=f1, width=self.W - int(60 * self.dpi))
        meta = []
        if ev.get("item_level"):
            meta.append(T("Item-Level {}", ev['item_level']))
        if ev.get("quality"):
            meta.append(T("Qualität {} %", ev['quality']))
        if mp and mp.get("tier"):
            meta.insert(0, f"Tier {mp['tier']}")
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=self.pad, pady=(6, 0))
        if meta:
            tk.Label(row, text="   ".join(meta), bg=PANEL, fg=LABEL, font=self._font(self.f_sans, 13)).pack(side="left")
        if ev.get("corrupted") or (mp and mp.get("corrupted")):
            tk.Label(row, text=T("Korrumpiert"), bg=PANEL, fg=CORR, font=self._font(self.f_sans, 13, True)).pack(side="right")

    def _verdict_block(self, parent, ev: dict) -> None:
        easy = ev.get("simple")
        if easy:                             # Einsteiger-Ansicht: ein Wort, ein Grund, ein Hinweis
            self._text(parent, easy["word"], {"good": GOOD, "warn": WARN, "bad": BAD}.get(easy["tone"], LABEL),
                       self._font(self.f_scb, 24, True), pady=(6, 0))
            self._text(parent, easy["reason"], TEXT, self._font(self.f_sans, 15))
            if easy.get("hint"):
                self._text(parent, easy["hint"], LABEL, self._font(self.f_sans, 13), pady=(4, 4))
            return
        col = VERDICT.get(ev.get("verdict"), LABEL)
        if ev.get("headline"):
            self._text(parent, ev["headline"], col, self._font(self.f_scb, 20, True), pady=(6, 0))
        if ev.get("compared_with"):
            self._text(parent, T("statt: ") + ev["compared_with"], LABEL, self._font(self.f_sans, 13))
        rows = [("+", GOOD, t) for t in ev.get("pros", [])[:4]] + [("−", BAD, t) for t in ev.get("cons", [])[:3]]
        rows += [("!", WARN, t) for t in ev.get("warnings", [])[:2]]
        if rows:
            box = self.tk.Frame(parent, bg=PANEL)
            box.pack(fill="x", padx=self.pad, pady=(4, 0))
            f = self._font(self.f_sans, 14)
            for sym, col2, t in rows:
                r = self.tk.Frame(box, bg=PANEL)
                r.pack(fill="x")
                self.tk.Label(r, text=sym, bg=PANEL, fg=col2, font=self._font(self.f_sans, 14, True), width=2,
                              anchor="nw").pack(side="left", anchor="n")
                self.tk.Label(r, text=t, bg=PANEL, fg=col2, font=f, anchor="w", justify="left",
                              wraplength=self.W - 2 * self.pad - int(24 * self.dpi)).pack(side="left", fill="x")

    def _map_block(self, parent, mp: dict) -> None:
        col = MAP_VERDICT.get(mp.get("verdict"), LABEL)
        self._text(parent, mp.get("headline") or "", col, self._font(self.f_scb, 20, True), pady=(6, 2))
        props = mp.get("props") or {}
        short = {"Item Rarity": T("Seltenheit"), "Pack Size": T("Gruppengröße"), "Waystone Drop Chance": "Waystones",
                 "Monster Rarity": T("Monster-Seltenheit"), "Revives Available": T("Wiederbelebungen"),
                 "Rare Monsters": T("Rare Monster"), "Magic Monsters": T("Magische Monster")}
        bits = [f"{short[k]} {'+' if k != 'Revives Available' else ''}{v if k == 'Revives Available' else prozent(v)}"
                for k, v in props.items() if k in short]
        if bits:
            self._text(parent, "   ".join(bits), TEXT, self._font(self.f_sans, 13))
        self._sep(parent, pady=4)
        box = self.tk.Frame(parent, bg=PANEL)
        box.pack(fill="x", padx=self.pad)
        f = self._font(self.f_sans, 14)
        for m in mp.get("mods", []):
            rating = m.get("rating", "")
            r = self.tk.Frame(box, bg=PANEL, cursor="hand2")
            r.pack(fill="x", pady=1)
            sym = self.tk.Label(r, text=MAP_SYM.get(rating, "○"), bg=PANEL, fg=MAP_COL.get(rating, TEXT),
                                font=(self.f_sym, -round(14 * self.dpi)), width=2)
            sym.pack(side="left", anchor="n")
            txt = self.tk.Label(r, text=m.get("text", ""), bg=PANEL, fg=MAP_COL.get(rating, MOD) if rating else MOD,
                                font=f, anchor="w", justify="left", wraplength=self.W - 2 * self.pad - int(28 * self.dpi))
            txt.pack(side="left", fill="x")
            for wdg in (r, sym, txt):
                wdg.bind("<Button-1>", lambda _e, k=m.get("key"): self._do("rate_mod", k))
        self._text(parent, T("Klick auf einen Mod: tödlich → Vorsicht → gut → gesehen"), LABEL,
                   self._font(self.f_sans, 12), pady=(4, 0))

    def _price_block(self, parent, pr: dict, ev: dict) -> None:
        tk = self.tk
        self._sep(parent, BRONZE)
        head = tk.Frame(parent, bg=PANEL)
        head.pack(fill="x", padx=self.pad)
        tk.Label(head, text=T("Marktwert"), bg=PANEL, fg="#aa9e82", font=self._font(self.f_sc, 15)).pack(side="left")
        st = pr.get("status")
        val_col = GOLD_HI if st == "ok" else (LABEL if st == "loading" else TEXT)
        tk.Label(head, text=pr.get("title") or "", bg=PANEL, fg=val_col,
                 font=self._font(self.f_sans, 19 if st == "ok" else 15, True)).pack(side="left", padx=(10, 0))
        if pr.get("conv"):
            self._text(parent, "  =  ".join(pr["conv"]), GOLD, self._font(self.f_sans, 14, True))
        for line in [ln for ln in pr.get("lines") or [] if not ln.startswith("≈")][:3]:
            self._text(parent, line, TEXT, self._font(self.f_sans, 13))

    def _footer(self, parent, data: dict) -> None:
        self._sep(parent, BRONZE_DIM, pady=6)
        row = self.tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=self.pad, pady=(0, self.pad))
        pr = data.get("price") or {}
        if pr.get("url"):
            self._button(row, T("Im Trade öffnen"), lambda u=pr["url"]: self._do("open_url", u), primary=True).pack(side="left")
        self._button(row, T("Im Helfer"), lambda: self._do("open_helper", data.get("tab", ""))).pack(side="left", padx=(6, 0))
        self._button(row, "×", lambda: self._close(return_focus=True)).pack(side="right")
        hint = T("Esc schließt, Strg halten: bleibt offen") if not self.locked else T("Esc schließt")
        self.tk.Label(parent, text=hint, bg=PANEL, fg=LABEL, font=self._font(self.f_sans, 11)).pack(
            fill="x", padx=self.pad, pady=(0, int(6 * self.dpi)))

    def _button(self, parent, text, cmd, primary: bool = False):
        tk = self.tk
        bg, fg, hb = ("#4a3719", GOLD_HI, BRONZE) if primary else ("#1d1913", TEXT, LINE2)
        b = tk.Label(parent, text=text, bg=bg, fg=fg, cursor="hand2", padx=int(10 * self.dpi), pady=int(3 * self.dpi),
                     font=self._font(self.f_sc if primary else self.f_sans, 14), highlightthickness=1,
                     highlightbackground=hb)
        b.bind("<Button-1>", lambda _e: cmd())
        b.bind("<Enter>", lambda _e: b.configure(highlightbackground=GOLD))
        b.bind("<Leave>", lambda _e: b.configure(highlightbackground=hb))
        return b

    def _do(self, name: str, *args) -> None:
        fn = self.actions.get(name)
        if not fn:
            return
        self.locked = True
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001
            self.log_error(f"Overlay-Aktion {name}", e)
        if name in ("rate_mod",):
            self._render()
        if name in ("open_url", "open_helper"):
            self._close(return_focus=False)


def _mix(a: str, b: str, t: float) -> str:
    """Farbe zwischen a und b (t = 0 … 1)."""
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def open_url(url: str) -> None:
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
