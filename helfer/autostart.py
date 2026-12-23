"""Autostart mit Windows über den Run-Schlüssel des eigenen Benutzers (keine Admin-Rechte nötig).

Eintrag: HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run → "PoE2-Helfer".
Gestartet wird die .exe (bzw. pythonw + app.py) mit --hintergrund: kein Browserfenster beim
Hochfahren, der Helfer wartet still im Infobereich, bis du Strg+Shift+U drückst.
"""
from __future__ import annotations

import os
import sys
from .sprache import T

NAME = "PoE2-Helfer"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # Ordner mit app.py


def exe_path() -> str | None:
    """Pfad der .exe, wenn der Helfer als fertiges Paket läuft (PyInstaller), sonst None."""
    return sys.executable if getattr(sys, "frozen", False) else None


def command() -> str:
    exe = exe_path()
    if exe:
        return f'"{exe}" --hintergrund'
    py = sys.executable or "pythonw.exe"
    low = py.lower()
    if low.endswith("python.exe"):
        alt = py[: -len("python.exe")] + "pythonw.exe"
        if os.path.isfile(alt):
            py = alt
    return f'"{py}" "{os.path.join(HERE, "app.py")}" --hintergrund'


def _winreg():
    if sys.platform != "win32":
        return None
    import winreg  # noqa: PLC0415 – nur unter Windows vorhanden
    return winreg


def is_enabled() -> bool:
    wr = _winreg()
    if wr is None:
        return False
    try:
        with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_READ) as k:
            wr.QueryValueEx(k, NAME)
            return True
    except OSError:
        return False


def apply(enabled: bool) -> str:
    """Eintrag setzen bzw. entfernen. Gibt einen kurzen Hinweis zurück (leer = nichts zu sagen)."""
    wr = _winreg()
    if wr is None:
        return ""
    try:
        with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_READ | wr.KEY_SET_VALUE) as k:
            if enabled:
                cmd = command()
                try:
                    cur, _t = wr.QueryValueEx(k, NAME)
                except OSError:
                    cur = None
                if cur != cmd:
                    wr.SetValueEx(k, NAME, 0, wr.REG_SZ, cmd)
                    return T("Autostart eingerichtet – der Helfer startet ab jetzt mit Windows")
            else:
                try:
                    wr.DeleteValue(k, NAME)
                    return T("Autostart ausgeschaltet")
                except OSError:
                    pass
    except OSError as e:
        return T("Autostart ließ sich nicht ändern ({})", e)
    return ""
