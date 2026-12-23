"""Symbol im Infobereich (unten rechts) – nur Windows, nur Standardbibliothek (ctypes).

Rechtsklick: Menü mit „Upgrade-Fahrplan“, „Helfer öffnen“, „Mit Windows starten“ und „Beenden“.
Doppelklick: Fahrplan. Die Klicks landen als Namen in derselben Queue wie die Hotkeys, die
Hauptschleife des Helfers kümmert sich darum. Klappt hier etwas nicht, läuft der Helfer einfach
ohne Symbol weiter.
"""
from __future__ import annotations

import ctypes
import os
import queue
import sys
import threading
from .sprache import T

IS_WINDOWS = sys.platform == "win32"

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_USER = 0x0400
WM_APP = 0x8000
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_NULL = 0x0000
TRAY_MSG = WM_APP + 1
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_INFO = 0x1
MF_STRING, MF_SEPARATOR, MF_CHECKED = 0x0, 0x800, 0x8
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
IDI_APPLICATION = 32512
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x10, 0x40

CMD_PLAN, CMD_OPEN, CMD_AUTOSTART, CMD_QUIT = 1, 2, 3, 9

if IS_WINDOWS:
    from ctypes import wintypes as wt

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                    ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                    ("lpszClassName", wt.LPCWSTR)]

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                    ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                    ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                    ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                    ("guidItem", GUID), ("hBalloonIcon", wt.HICON)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wt.ATOM
    user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
    user32.CreateWindowExW.restype = wt.HWND
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.LoadIconW.argtypes = [wt.HINSTANCE, wt.LPCWSTR]
    user32.LoadIconW.restype = wt.HICON
    user32.CreatePopupMenu.restype = wt.HMENU
    user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
    user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND,
                                      wt.LPVOID]
    user32.TrackPopupMenu.restype = ctypes.c_int
    user32.DestroyMenu.argtypes = [wt.HMENU]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wt.UINT
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wt.BOOL
    user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
    user32.LoadImageW.restype = wt.HANDLE
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wt.HMODULE


class Tray(threading.Thread):
    """Eigener Thread mit unsichtbarem Fenster und Nachrichtenschleife für das Symbol."""

    def __init__(self, out: queue.Queue, tip: str, autostart_on, plan_hotkey: str = "", icon_path: str = ""):
        super().__init__(daemon=True, name="tray")
        self.out = out
        self.tip = tip[:127]
        self.autostart_on = autostart_on          # Funktion → bool, für das Häkchen im Menü
        self.plan_hotkey = plan_hotkey
        self.icon_path = icon_path
        self.hwnd = None
        self.error = ""
        self._nid = None
        self._proc = None                          # Referenz halten, sonst räumt Python sie weg
        self._ready = threading.Event()
        self._taskbar_created = 0

    # -------------------------------------------------------------- Thread
    def run(self) -> None:
        if not IS_WINDOWS:
            self._ready.set()
            return
        try:
            self._create()
        except Exception as e:  # noqa: BLE001 – ohne Symbol weiterlaufen
            self.error = str(e)
            self._ready.set()
            return
        self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def wait_ready(self, timeout: float = 2.0) -> None:
        self._ready.wait(timeout)

    def stop(self) -> None:
        if IS_WINDOWS and self.hwnd:
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def notify(self, title: str, text: str) -> None:
        """Kurze Sprechblase am Symbol (z. B. nach dem Autostart)."""
        if not (IS_WINDOWS and self.hwnd and self._nid is not None):
            return
        nid = self._nid
        nid.uFlags = NIF_INFO
        nid.szInfoTitle = title[:63]
        nid.szInfo = text[:255]
        nid.dwInfoFlags = NIIF_INFO
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    # -------------------------------------------------------------- intern
    def _icon(self):
        ico = self.icon_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "helfer.ico")
        if os.path.isfile(ico):
            h = user32.LoadImageW(None, ico, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if h:
                return h
        return user32.LoadIconW(None, ctypes.cast(ctypes.c_void_p(IDI_APPLICATION), wt.LPCWSTR))

    def _create(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)
        self._proc = WNDPROC(self._wndproc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = "PoE2HelferTray"
        user32.RegisterClassW(ctypes.byref(wc))      # schlägt beim zweiten Mal fehl – egal
        self.hwnd = user32.CreateWindowExW(0, "PoE2HelferTray", "PoE2-Helfer", 0, 0, 0, 0, 0,
                                           None, None, hinst, None)
        if not self.hwnd:
            raise OSError(T("Fenster für das Symbol fehlt ({})", ctypes.get_last_error()))
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self._add_icon()

    def _add_icon(self) -> None:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = TRAY_MSG
        nid.hIcon = self._icon()
        nid.szTip = self.tip
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            raise OSError(T("Symbol im Infobereich ließ sich nicht anlegen"))
        self._nid = nid

    def _menu(self) -> None:
        menu = user32.CreatePopupMenu()
        plan = T("Fahrplan") + (f"\t{self.plan_hotkey}" if self.plan_hotkey else "")
        user32.AppendMenuW(menu, MF_STRING, CMD_PLAN, plan)
        user32.AppendMenuW(menu, MF_STRING, CMD_OPEN, T("Helfer im Browser öffnen"))
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        try:
            on = bool(self.autostart_on())
        except Exception:  # noqa: BLE001
            on = False
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if on else 0), CMD_AUTOSTART, T("Mit Windows starten"))
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_QUIT, T("Beenden"))
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)       # sonst schließt das Menü nicht beim Wegklicken
        cmd = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, pt.x, pt.y, 0,
                                    self.hwnd, None)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        name = {CMD_PLAN: "tray_plan", CMD_OPEN: "tray_open", CMD_AUTOSTART: "tray_autostart",
                CMD_QUIT: "tray_quit"}.get(cmd)
        if name:
            self.out.put(name)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == TRAY_MSG:
                ev = lparam & 0xFFFF
                if ev == WM_LBUTTONDBLCLK:
                    self.out.put("tray_plan")
                elif ev in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._menu()
                return 0
            if self._taskbar_created and msg == self._taskbar_created:
                self._add_icon()                     # Explorer neu gestartet – Symbol wieder anlegen
                return 0
            if msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                if self._nid is not None:
                    shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
                    self._nid = None
                user32.PostQuitMessage(0)
                return 0
        except Exception:  # noqa: BLE001 – nie eine Ausnahme in den Windows-Rückruf durchreichen
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
