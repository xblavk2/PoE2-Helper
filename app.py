"""PoE2-Helfer: Start. Die Oberfläche öffnet sich im Browser (http://127.0.0.1:8765)."""
from __future__ import annotations

import datetime
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def data_folder() -> str:
    """Eigene Daten: im fertigen Paket unter %LOCALAPPDATA%, damit sie ein Update überleben; sonst neben app.py."""
    if "--daten" in sys.argv[:-1]:
        return os.path.abspath(sys.argv[sys.argv.index("--daten") + 1])
    if getattr(sys, "frozen", False):
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "PoE2-Helfer")
    return os.path.join(HERE, "daten")


def _log_error(exc_text: str) -> None:
    folder = data_folder()
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "fehler.log"), "a", encoding="utf-8") as f:
        f.write(f"\n--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{exc_text}\n")


def _dpi_aware() -> None:
    """Scharfe Schrift auf Monitoren mit Skalierung (Windows). Pro Monitor, damit Mausposition und
    Fensterkoordinaten des Overlays in echten Pixeln übereinstimmen."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):   # Per Monitor v2
            return
    except Exception:  # noqa: BLE001
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    from helfer import sprache

    sprache.load(sprache.gewaehlt(data_folder()))    # vor allen anderen Modulen: Texte entstehen beim Laden
    from helfer.storage import Store
    store = Store(data_folder())
    _dpi_aware()
    if "--selbsttest" in sys.argv:
        from helfer.selbsttest import run
        sys.exit(run(store))
    from helfer.browserapp import BrowserApp
    from helfer.core import Core
    app = BrowserApp(Core(store), close_with_game="--mit-spiel" in sys.argv, background="--hintergrund" in sys.argv,
                     wait="--neustart" in sys.argv)
    app.start()
    if app.neustart:                                 # Sprache umgestellt
        import subprocess
        prog = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.join(HERE, "app.py")]
        args = [x for x in sys.argv[1:] if x not in ("--neustart", "--hintergrund")]
        subprocess.Popen(prog + args + ["--neustart"], close_fds=True, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        _log_error(traceback.format_exc())
        raise
