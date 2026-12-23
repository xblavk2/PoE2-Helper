"""Kurzer Selbsttest für das fertige Paket: python app.py --selbsttest (Ergebnis 0 = alles in Ordnung).

Startet den Webserver auf einem freien Port, ruft Seite und Zustand ab, bewertet ein Item und zeichnet das
Fenster im Spiel einmal. So fällt beim automatischen Bau auf, wenn im Paket eine Datei oder Tk fehlt.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from urllib.request import ProxyHandler, build_opener

from . import sprache
from .core import Core
from .storage import Store
from .webserver import Hub, make_server

ITEM = """Item Class: Boots
Rarity: Rare
Test Stride
Rawhide Boots
--------
Item Level: 12
--------
{ Prefix Modifier "Sprinter's" (Tier: 5) — Speed }
15% increased Movement Speed
{ Suffix Modifier "of the Drake" (Tier: 7) — Elemental, Fire, Resistance }
+14(11-15)% to Fire Resistance
"""


def run(_store: Store | None = None) -> int:
    ok = True
    lines = []

    def step(name: str, good: bool, info: str = "") -> None:
        nonlocal ok
        ok = ok and good
        lines.append(f"{'ok  ' if good else 'FEHLT'} {name} {info}".rstrip())

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = Store(folder)
        store.settings.update(update_check=False, price_check=False)
        core = Core(store)
        hub = Hub(core)
        server = make_server(hub, 0)
        port = server.server_address[1]
        server.RequestHandlerClass.port = port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        web = build_opener(ProxyHandler({}))

        def get(path: str) -> bytes:
            with web.open(f"http://127.0.0.1:{port}{path}", timeout=10) as r:
                return r.read()
        for path in ("/", "/app.js", "/sprache.js", "/style.css", "/icons.svg", "/favicon.svg", "/api/tree", "/api/tree-art",
                     "/fonts/alegreya-sans-latin-400-normal.woff2"):
            try:
                step(path, len(get(path)) > 40)
            except OSError as e:
                step(path, False, str(e))
        core.evaluate_text(ITEM)
        st = json.loads(get("/api/state"))
        step("Bewertung", bool(st["last"]) and st["last"]["slot"] == "boots", st["last"]["headline"] if st["last"] else "")
        step("Sprachen", all(os.path.isfile(os.path.join(sprache.DATA, f"sprache_{k}.json")) for k in sprache.SPRACHEN if k != "de"))

        from . import popup
        p = popup.Popup(lambda: {"eval": st["last"], "price": None, "map": None}, {})
        p.start()
        p.show((300, 300))
        for _ in range(60):
            if p.visible or p.error:
                break
            time.sleep(.1)
        step("Fenster im Spiel", bool(p.visible), p.error or "")
        p.stop()
        p.thread.join(timeout=2)
        server.shutdown()
        server.server_close()
    text = "\n".join(lines)
    if sys.stdout:
        print(text)
    out = os.environ.get("POE2_HELFER_SELBSTTEST")          # ohne Konsole (pythonw, fertige .exe) in eine Datei
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 0 if ok else 1
