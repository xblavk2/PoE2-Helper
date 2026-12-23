"""Windows-Anbindung: globale Hotkeys, Strg+C ans Spiel senden, Zwischenablage,
Fensterprüfung. Liest keinen Spielspeicher und automatisiert nichts im Spiel:
ein Tastendruck löst genau eine Kopier-Aktion aus (wie bei Trade-Tools)."""
from __future__ import annotations

import ctypes
import queue
import sys
import threading
import time
from .sprache import T

IS_WINDOWS = sys.platform == "win32"

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
VK_CONTROL, VK_MENU, VK_SHIFT = 0x11, 0x12, 0x10
KEYEVENTF_KEYUP = 0x2
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x2
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST = 0x08000000, 0x00000080, 0x00000008

if IS_WINDOWS:
    from ctypes import wintypes as wt

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
    user32.RegisterHotKey.restype = wt.BOOL
    user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.keybd_event.argtypes = [wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p]
    user32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
    user32.MapVirtualKeyW.restype = wt.UINT
    user32.GetForegroundWindow.restype = wt.HWND
    user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    user32.OpenClipboard.argtypes = [wt.HWND]
    user32.OpenClipboard.restype = wt.BOOL
    user32.GetClipboardData.argtypes = [wt.UINT]
    user32.GetClipboardData.restype = wt.HANDLE
    user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user32.SetClipboardData.restype = wt.HANDLE
    user32.GetClipboardSequenceNumber.restype = wt.DWORD
    user32.GetParent.argtypes = [wt.HWND]
    user32.GetParent.restype = wt.HWND
    user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
    user32.FindWindowW.restype = wt.HWND
    user32.IsIconic.argtypes = [wt.HWND]
    user32.IsIconic.restype = wt.BOOL
    user32.IsWindowVisible.argtypes = [wt.HWND]
    user32.IsWindowVisible.restype = wt.BOOL
    user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.SetForegroundWindow.restype = wt.BOOL
    ENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    user32.EnumWindows.argtypes = [ENUMPROC, wt.LPARAM]
    user32.EnumWindows.restype = wt.BOOL
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = wt.LPVOID
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wt.HGLOBAL
    kernel32.GetCurrentThreadId.restype = wt.DWORD
    WINEVENTPROC = ctypes.WINFUNCTYPE(None, wt.HANDLE, wt.DWORD, wt.HWND, wt.LONG, wt.LONG, wt.DWORD, wt.DWORD)
    user32.SetWinEventHook.argtypes = [wt.DWORD, wt.DWORD, wt.HMODULE, WINEVENTPROC, wt.DWORD, wt.DWORD, wt.DWORD]
    user32.SetWinEventHook.restype = wt.HANDLE
    user32.UnhookWinEvent.argtypes = [wt.HANDLE]
    user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
    user32.SetTimer.restype = ctypes.c_size_t
    user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
    try:
        _GetWindowLong = user32.GetWindowLongPtrW
        _SetWindowLong = user32.SetWindowLongPtrW
    except AttributeError:  # 32-Bit-Python
        _GetWindowLong = user32.GetWindowLongW
        _SetWindowLong = user32.SetWindowLongW
    _GetWindowLong.argtypes = [wt.HWND, ctypes.c_int]
    _GetWindowLong.restype = ctypes.c_ssize_t
    _SetWindowLong.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _SetWindowLong.restype = ctypes.c_ssize_t


def parse_hotkey(spec: str) -> tuple[int, int]:
    """'ctrl+alt+d' -> (Modifier, Virtual-Key)."""
    mods, vk = 0, 0
    for part in spec.lower().replace(" ", "").split("+"):
        if part in ("ctrl", "strg", "control"):
            mods |= MOD_CONTROL
        elif part == "alt":
            mods |= MOD_ALT
        elif part in ("shift", "umschalt"):
            mods |= MOD_SHIFT
        elif part == "win":
            mods |= MOD_WIN
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 12:
            vk = 0x70 + int(part[1:]) - 1
        else:
            raise ValueError(T("Unbekannte Taste: {}", part))
    if not vk:
        raise ValueError(T("Hotkey ohne Taste: {}", spec))
    return mods, vk


def pretty_hotkey(spec: str) -> str:
    names = {"ctrl": T("Strg"), "alt": "Alt", "shift": T("Umschalt"), "win": "Win"}
    return "+".join(names.get(p, p.upper()) for p in spec.lower().split("+"))


EVENT_SYSTEM_FOREGROUND = 0x0003
WINEVENT_OUTOFCONTEXT = 0x0000
WM_TIMER = 0x0113
HELPER_TITLE = "PoE2 Helfer"            # Titel der eigenen Fenster (Browser-Tab, Overlay)

# Wann eine Taste gilt: nur im Spiel, im Spiel und in den Helfer-Fenstern oder überall.
SCOPE_GAME, SCOPE_GAME_HELPER, SCOPE_GLOBAL = "game", "game_helper", "global"


def window_kind(hwnd) -> str:
    """'game', 'helper' oder 'other' für ein Fenster."""
    if not IS_WINDOWS or not hwnd:
        return "other"
    cls = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, cls, 128)
    if cls.value == "POEWindowClass":
        return "game"
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    title = buf.value.strip()
    if title.startswith("Path of Exile 2"):
        return "game"
    if HELPER_TITLE.lower() in title.lower():
        return "helper"
    return "other"


def scope_allows(scope: str, kind: str) -> bool:
    if scope == SCOPE_GLOBAL:
        return True
    if scope == SCOPE_GAME_HELPER:
        return kind in ("game", "helper")
    return kind == "game"


class HotkeyThread(threading.Thread):
    """Registriert globale Hotkeys und meldet sie über eine Queue.

    Die Tasten werden nur angemeldet, solange das passende Fenster vorn ist (wie bei EE2): Strg+D im
    Browser setzt dann wieder ein Lesezeichen, statt im Helfer zu landen. Fensterwechsel kommen sofort
    über SetWinEventHook, zur Sicherheit prüft ein Timer jede Sekunde nach. Meldet außerdem
    'focus:game' / 'focus:helper' / 'focus:other', wenn sich das Vordergrundfenster ändert."""

    def __init__(self, bindings: dict, out: queue.Queue, scopes: dict | None = None):
        super().__init__(daemon=True)
        self.bindings = bindings              # Name -> "ctrl+d"
        self.scopes = scopes or {}            # Name -> SCOPE_* (fehlt = überall)
        self.out = out
        self.failed: list[str] = []
        self._tid = None
        self._ready = threading.Event()
        self._keys: dict[int, tuple[str, int, int]] = {}
        self._on: set[int] = set()
        self._kind = None
        self._proc = None

    # ---- Anmelden/Abmelden je nach Vordergrundfenster
    def _apply(self, kind: str, probe: bool = False) -> None:
        for i, (name, mods, vk) in self._keys.items():
            want = scope_allows(self.scopes.get(name, SCOPE_GLOBAL), kind)
            if (want or probe) and i not in self._on:
                if user32.RegisterHotKey(None, i, mods | MOD_NOREPEAT, vk):
                    self._on.add(i)
                    if name in self.failed:
                        self.failed.remove(name)
                elif name not in self.failed:
                    self.failed.append(name)
            elif not want and i in self._on and not probe:
                user32.UnregisterHotKey(None, i)
                self._on.discard(i)

    def _check(self) -> None:
        kind = window_kind(user32.GetForegroundWindow())
        if kind != self._kind:
            self._kind = kind
            self._apply(kind)
            self.out.put("focus:" + kind)

    def run(self) -> None:
        if not IS_WINDOWS:
            self._ready.set()
            return
        self._tid = kernel32.GetCurrentThreadId()
        for i, (name, spec) in enumerate(self.bindings.items(), start=1):
            try:
                mods, vk = parse_hotkey(spec)
            except ValueError:
                self.failed.append(name)
                continue
            self._keys[i] = (name, mods, vk)
        self._apply("", probe=True)           # einmal alle anmelden: zeigt Konflikte mit anderen Programmen
        self._check()
        self._ready.set()
        hook = timer = None
        try:
            self._proc = WINEVENTPROC(lambda *_a: self._check())
            hook = user32.SetWinEventHook(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, None, self._proc,
                                          0, 0, WINEVENT_OUTOFCONTEXT)
        except Exception:  # noqa: BLE001 – dann bleibt der Timer
            hook = None
        timer = user32.SetTimer(None, 0, 1000, None)
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in self._keys:
                kind = window_kind(user32.GetForegroundWindow())
                name = self._keys[msg.wParam][0]
                if scope_allows(self.scopes.get(name, SCOPE_GLOBAL), kind):
                    self.out.put(name)
            elif msg.message == WM_TIMER:
                self._check()
        if hook:
            user32.UnhookWinEvent(hook)
        if timer:
            user32.KillTimer(None, timer)
        for i in list(self._on):
            user32.UnregisterHotKey(None, i)

    def wait_ready(self, timeout: float = 2.0) -> None:
        self._ready.wait(timeout)

    def stop(self) -> None:
        if IS_WINDOWS and self._tid:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)


def _key(vk: int, up: bool) -> None:
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    user32.keybd_event(vk, scan, KEYEVENTF_KEYUP if up else 0, None)


def send_copy(advanced: bool = False) -> None:
    """Strg+C (bzw. Strg+Alt+C für die erweiterte Kopie mit Prefix/Suffix und Stufen) an das aktive
    Fenster schicken. Kopiert das Item unter der Maus – genau eine Aktion pro Tastendruck."""
    if not IS_WINDOWS:
        return
    _key(VK_CONTROL, False)
    if advanced:
        _key(VK_MENU, False)
    _key(0x43, False)
    time.sleep(0.01)
    _key(0x43, True)
    time.sleep(0.01)                     # wie EE2: Zusatztasten erst danach loslassen
    if advanced:
        _key(VK_MENU, True)
    _key(VK_CONTROL, True)


VK_RETURN, VK_V = 0x0D, 0x56


def send_chat(text: str) -> bool:
    """Eine Chat-Zeile ans Spiel (z. B. /hideout) – genau eine Aktion pro Tastendruck, wie GGG es erlaubt.
    Wie EE2: Text in die Zwischenablage, Enter, Strg+V, Enter, alte Zwischenablage zurück."""
    if not IS_WINDOWS or not text:
        return False
    old = get_clipboard_text()
    set_clipboard_text(text)
    time.sleep(0.02)
    for vk in (VK_CONTROL, VK_MENU, VK_SHIFT):     # gedrückte Zusatztasten loslassen, sonst wird es Strg+Enter
        _key(vk, True)
    _key(VK_RETURN, False)
    _key(VK_RETURN, True)
    time.sleep(0.03)
    _key(VK_CONTROL, False)
    _key(VK_V, False)
    time.sleep(0.01)
    _key(VK_V, True)
    _key(VK_CONTROL, True)
    time.sleep(0.03)
    _key(VK_RETURN, False)
    _key(VK_RETURN, True)
    if old is not None:
        time.sleep(0.15)
        set_clipboard_text(old)
    return True


def foreground_title() -> str:
    if not IS_WINDOWS:
        return ""
    hwnd = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def poe_is_foreground() -> bool:
    if not IS_WINDOWS:
        return True
    hwnd = user32.GetForegroundWindow()
    cls = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, cls, 128)
    if cls.value == "POEWindowClass":
        return True
    return foreground_title().strip().startswith("Path of Exile 2")


def poe_window_exists() -> bool:
    """Läuft das Spiel gerade (gibt es ein PoE2-Fenster)?"""
    if not IS_WINDOWS:
        return False
    try:
        if user32.FindWindowW("POEWindowClass", None):
            return True
        return bool(user32.FindWindowW(None, "Path of Exile 2"))
    except Exception:  # noqa: BLE001
        return False


def _activate(hwnd) -> bool:
    """Fenster nach vorn holen. Klappt, weil unser Prozess gerade den Hotkey bekommen hat."""
    SW_RESTORE = 9
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        return bool(user32.SetForegroundWindow(hwnd))
    except Exception:  # noqa: BLE001
        return False


def find_window(title_part: str, exclude: str = "Overlay"):
    """Erstes sichtbares Fenster, dessen Titel den Text enthält (z. B. der Browser-Tab des Helfers).
    Das eigene Overlay-Fenster zählt nicht mit."""
    if not IS_WINDOWS:
        return None
    found = []

    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        if title_part.lower() in buf.value.lower() and not (exclude and exclude.lower() in buf.value.lower()):
            found.append(hwnd)
            return False
        return True

    try:
        user32.EnumWindows(ENUMPROC(cb), 0)
    except Exception:  # noqa: BLE001
        return None
    return found[0] if found else None


def activate_window(title_part: str) -> bool:
    hwnd = find_window(title_part)
    return _activate(hwnd) if hwnd else False


def activate_poe() -> bool:
    if not IS_WINDOWS:
        return False
    hwnd = user32.FindWindowW("POEWindowClass", None) or user32.FindWindowW(None, "Path of Exile 2")
    return _activate(hwnd) if hwnd else False


def beep() -> None:
    if not IS_WINDOWS:
        return
    try:
        import winsound
        winsound.MessageBeep(0x40)    # MB_ICONASTERISK – leiser Windows-Hinweiston
    except Exception:  # noqa: BLE001
        pass


def clipboard_seq() -> int:
    return int(user32.GetClipboardSequenceNumber()) if IS_WINDOWS else 0


def _open_clipboard() -> bool:
    for _ in range(10):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.01)
    return False


def get_clipboard_text() -> str | None:
    if not IS_WINDOWS or not _open_clipboard():
        return None
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return None
        p = kernel32.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            kernel32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> None:
    if not IS_WINDOWS or text is None or not _open_clipboard():
        return
    try:
        user32.EmptyClipboard()
        data = ctypes.create_unicode_buffer(text)
        size = ctypes.sizeof(data)
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
        if not h:
            return
        p = kernel32.GlobalLock(h)
        ctypes.memmove(p, data, size)
        kernel32.GlobalUnlock(h)
        user32.SetClipboardData(CF_UNICODETEXT, h)
    finally:
        user32.CloseClipboard()


WS_EX_APPWINDOW = 0x00040000
SWP_FLAGS = 0x0001 | 0x0002 | 0x0010 | 0x0020   # NOSIZE | NOMOVE | NOACTIVATE | FRAMECHANGED


def _hwnd(tk_widget):
    return user32.GetParent(tk_widget.winfo_id()) or tk_widget.winfo_id()


def make_overlay_window(tk_widget, topmost: bool = True) -> None:
    """Nimmt dem Spiel beim Anklicken nicht den Fokus. Im Vordergrund-Modus ohne Taskleisten-Eintrag,
    sonst mit Eintrag, damit man das Fenster wiederfindet."""
    if not IS_WINDOWS:
        return
    try:
        hwnd = _hwnd(tk_widget)
        style = _GetWindowLong(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE
        if topmost:
            style = (style | WS_EX_TOOLWINDOW | WS_EX_TOPMOST) & ~WS_EX_APPWINDOW
        else:
            style = (style | WS_EX_APPWINDOW) & ~(WS_EX_TOOLWINDOW | WS_EX_TOPMOST)
        _SetWindowLong(hwnd, GWL_EXSTYLE, style)
        insert_after = -1 if topmost else -2           # HWND_TOPMOST / HWND_NOTOPMOST
        user32.SetWindowPos(hwnd, ctypes.c_void_p(insert_after), 0, 0, 0, 0, SWP_FLAGS)
    except Exception:  # noqa: BLE001 - kosmetisch, darf nie abstürzen
        pass


def monitor_workarea(tk_widget):
    """(x, y, Breite, Höhe) des Arbeitsbereichs des Monitors, auf dem das Fenster steht."""
    if not IS_WINDOWS:
        return None
    try:
        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                        ("dwFlags", ctypes.c_ulong)]
        user32.MonitorFromWindow.restype = ctypes.c_void_p
        mon = user32.MonitorFromWindow(_hwnd(tk_widget), 2)          # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(ctypes.c_void_p(mon), ctypes.byref(mi)):
            return None
        r = mi.rcWork
        return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:  # noqa: BLE001
        return None


def secondary_workarea():
    """Arbeitsbereich des ersten Monitors, der nicht der Hauptmonitor ist – oder None."""
    if not IS_WINDOWS:
        return None
    try:
        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                        ("dwFlags", ctypes.c_ulong)]
        found = []
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.POINTER(wt.RECT), ctypes.c_void_p)

        def cb(hmon, _hdc, _rect, _data):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(ctypes.c_void_p(hmon), ctypes.byref(mi)) and not (mi.dwFlags & 1):
                r = mi.rcWork
                found.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
            return 1

        user32.EnumDisplayMonitors(None, None, proc_type(cb), None)
        return found[0] if found else None
    except Exception:  # noqa: BLE001
        return None


def virtual_screen():
    """(x, y, Breite, Höhe) über alle Monitore."""
    if not IS_WINDOWS:
        return None
    try:
        g = user32.GetSystemMetrics
        return g(76), g(77), g(78), g(79)
    except Exception:  # noqa: BLE001
        return None
