"""Kleiner lokaler Webserver für die Browser-Oberfläche (nur Python-Standardbibliothek).

Lauscht nur auf 127.0.0.1. Die Seite holt sich den Zustand über /api/state und bekommt
Änderungen (Strg+D, Level-Up, neue Hinweise) sofort über Server-Sent Events (/api/events).
"""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib.request import ProxyHandler, build_opener

from . import buildimport as BI
from . import fahrplan as FP
from . import liga as LG
from . import spieldaten as SD
from . import sprache
from . import pricecheck as PC
from . import treeart as TA
from . import updates as UP
from . import version
from . import webstate
from . import winapi as W
from .core import Core
from .sprache import T

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/favicon.svg": ("favicon.svg", "image/svg+xml"),
          "/icons.svg": ("icons.svg", "image/svg+xml")}
for _f in ("alegreya-sc-latin-500-normal", "alegreya-sc-latin-700-normal", "alegreya-sans-latin-400-normal",
           "alegreya-sans-latin-500-normal", "alegreya-sans-latin-700-normal", "alegreya-sans-latin-400-italic"):
    STATIC[f"/fonts/{_f}.woff2"] = (f"fonts/{_f}.woff2", "font/woff2")

# Die Seite lädt nichts von fremden Servern und lässt sich nicht einbetten
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
       "connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")

_SETTING_KEYS = {"hotkey_evaluate": str, "hotkey_save": str, "hotkey_toggle": str, "hotkey_plan": str,
                 "autostart": bool, "log_path": str,
                 "manual_level": int, "sound": bool, "advanced_copy": bool,
                 "only_when_game_focused": bool, "open_browser": bool,
                 "web_port": int, "web_scale": float, "sprache": str,
                 "price_check": bool, "update_check": bool, "overlay_popup": bool, "overlay_mode": str, "overlay_scale": float, "chat_macros": bool,
                 "macro_hideout": str, "macro_exit": str, "einsteiger": bool, "league": str}


class Hub:
    """Gemeinsamer Zustand zwischen Hauptschleife (Hotkeys, Log) und den Browser-Verbindungen."""

    def __init__(self, core: Core):
        self.core = core
        self.lock = threading.RLock()
        self.cond = threading.Condition()
        self.version = 0
        self.reason = ""
        self.recent: list[tuple[int, str]] = []
        self.clients = 0
        self.hotkeys_failed: list[str] = []
        self.on_settings = None          # Rückruf, wenn sich Hotkeys geändert haben
        self.on_quit = None
        self.on_restart = None           # Rückruf: Helfer beenden und neu starten (Sprache)
        self.on_autostart = None         # Rückruf, wenn Autostart an/aus geschaltet wurde
        self.on_overlay = None           # Rückruf: Overlay-Fenster zeigen (zum Ausprobieren)
        self.listeners: list = []        # werden bei jeder Änderung mit dem Grund aufgerufen (Overlay)
        self.art = TA.TreeArt(core.store.folder, on_change=lambda: self.changed("tree_art"))
        market = PC.Market(core.store.folder)
        self.leagues = LG.Leagues(core.store.folder, core.store.settings, FP.DEFAULT_LEAGUE, source=market.leagues,
                                  on_change=self._league_changed)
        market.set_league(self.leagues.current)
        self.data = SD.Updater(core.store.folder, on_change=self._data_changed)
        self.updates = UP.UpdateCheck(core.store.folder, enabled=lambda: bool(core.store.settings.get("update_check", True)),
                                      on_change=lambda: self.changed("update"))
        self.prices = PC.PriceChecker(market,
                                      on_change=lambda: self.changed("price"),
                                      enabled=self._prices_wanted)

    def _prices_wanted(self) -> bool:
        """In der einfachen Ansicht gibt es Preise erst ab den Maps: vorher lenken sie nur ab."""
        s = self.core.store.settings
        return bool(s.get("price_check", True)) and not (s.get("einsteiger") and self.core.act() < 99)

    def _league_changed(self) -> None:
        self.prices.market.set_league(self.leagues.current)
        self.changed("league")

    def _season(self) -> str:
        """Liga, aus der die gespeicherten Daten stammen, wenn inzwischen eine andere läuft (sonst leer)."""
        s, now = self.core.store.settings, self.leagues.current
        if not self.leagues.known:               # noch nie abgefragt: nichts behaupten
            return ""
        if not s.get("daten_liga"):
            s["daten_liga"] = now
            self.core.store.save_settings()
        return s["daten_liga"] if s["daten_liga"] != now else ""

    def _data_changed(self) -> None:
        if self.data.state.get("installed"):
            with self.lock:
                self.core.apply_profile()
        self.changed("spieldaten")

    def changed(self, reason: str = "") -> None:
        with self.cond:
            self.version += 1
            self.reason = reason
            self.recent.append((self.version, reason))
            del self.recent[:-64]
            self.cond.notify_all()
        for fn in list(self.listeners):
            try:
                fn(reason)
            except Exception:  # noqa: BLE001
                pass

    def reasons_since(self, seen: int) -> list[str]:
        """Alle Gründe seit einer Version – sonst geht z. B. „goto:fahrplan“ verloren, wenn gleich danach
        ein Preis eintrifft."""
        with self.cond:
            return [r for v, r in self.recent if v > seen and r]

    def state(self) -> dict:
        with self.lock:
            st = webstate.build(self.core, self.hotkeys_failed, league=self.leagues.current)
            ev = self.core.last_eval
            raw = ev.item.raw if ev is not None else None
        self.prices.request(raw)                 # läuft im Hintergrund, meldet sich mit changed("price")
        st["price"] = self.prices.result(raw)
        keep = ("raw", "item", "title", "status", "source", "total", "checked_at", "value_div")
        st["market"] = [{k: h.get(k) for k in keep} for h in self.prices.history(30)]
        st["version"] = self.version
        st["tree_art"] = self.art.status()
        st["league"] = {**self.leagues.to_ui(), "old": self._season()}
        st["update"] = self.updates.to_ui()
        st["data"] = {**self.data.state, "stand": SD.stand()}
        return st

    # ------------------------------------------------------------ Aktionen
    def action(self, data: dict) -> dict:
        name = data.get("action")
        c = self.core
        reply: dict = {"ok": True}
        with self.lock:
            if name == "tree_art":
                self.art.ensure()
                reply["tree_art"] = self.art.status()
                return reply
            if name == "ack_notices":
                c.ack_notices()
            elif name == "bump_level":
                c.set_manual_level(c.level + int(data.get("delta", 0)))
            elif name == "show_history":
                hid = int(data.get("id", 0))
                for h in c.history:
                    if id(h) == hid:
                        c.last_eval = h
                        break
            elif name == "clear_slot":
                c.clear_slot(str(data.get("slot", "")))
            elif name == "eval_text":
                c.evaluate_text(str(data.get("text", "")))
            elif name == "save_text":
                reply["message"] = c.save_text(str(data.get("text", "")))
            elif name == "clear_message":
                c.message = ""
            elif name == "copy_regex":
                text = c.vendor_regex()
                if W.IS_WINDOWS:
                    W.set_clipboard_text(text)
                reply["text"] = text
                c.message = T("Suchtext kopiert. Beim Händler ins Suchfeld klicken und Strg+V drücken.")
            elif name == "price_refresh":
                ev = c.last_eval
                if ev is not None:
                    self.prices.request(ev.item.raw, force=True)
            elif name == "rate_mod":
                key = str(data.get("key", ""))[:300]
                if key:
                    if "rating" in data:
                        r = str(data.get("rating") or "")
                        if r in ("", "d", "w", "g", "s"):
                            c.map_ratings.user[key] = r
                            c.map_ratings.save()
                    else:
                        c.map_ratings.cycle(key)
            elif name == "copy_text":
                text = str(data.get("text", ""))[:500]
                if W.IS_WINDOWS and text:
                    W.set_clipboard_text(text)
                reply["text"] = text
                c.message = T("Kopiert – im Spiel Strg+F, dann Strg+V")
            elif name == "show_overlay":
                if self.on_overlay:
                    self.on_overlay()
            elif name == "tree_alias":
                src = data.get("source")
                c.set_tree_alias(None if src is None else str(src))
            elif name == "import_build":
                text = str(data.get("text", ""))[:200_000]
                if not c.start_import(text):
                    reply = {"ok": False, "error": T("Import läuft schon")}
            elif name == "list_planner":
                reply["files"] = BI.list_planner_files()
                reply["dir"] = BI.planner_dir()
            elif name == "import_planner":
                c.import_planner_file(str(data.get("name", "")))
            elif name == "export_planner":
                c.message = c.export_planner_file()
            elif name == "export_planner_next":
                c.message = c.export_planner_next()
                reply["message"] = c.message
            elif name == "set_import_spec":
                try:
                    c.set_import_spec(int(data.get("index", 0)))
                except (TypeError, ValueError):
                    reply = {"ok": False, "error": T("Ungültiger Baum")}
            elif name == "clear_import":
                c.clear_target()
            elif name == "fp_toggle":
                FP.toggle(c.store, str(data.get("id", "")), c.level, c.plan_context())
            elif name == "set_style":
                c.set_style(*(str(data[k]) if k in data else None for k in ("klasse", "spielweise", "element")))
            elif name == "setup_done":
                c.store.settings.update(eingerichtet=True, einsteiger=bool(data.get("einsteiger", True)))
                c.store.save_settings()
            elif name == "setup_open":
                c.store.settings["eingerichtet"] = False
                c.store.save_settings()
            elif name == "set_view":
                c.store.settings["einsteiger"] = bool(data.get("einsteiger"))
                c.store.save_settings()
            elif name == "new_season":
                if data.get("sure") is not True:
                    return {"ok": False, "error": T("Bitte erst bestätigen")}
                c.new_season()
                c.store.settings["daten_liga"] = ""
                self.prices.market.set_league(self.leagues.current)
            elif name == "league_keep":
                c.store.settings["daten_liga"] = self.leagues.current
                c.store.save_settings()
            elif name == "set_league":
                c.store.settings["league"] = str(data.get("league", ""))[:80].strip()
                c.store.save_settings()
                self.prices.market.set_league(self.leagues.current)
            elif name == "league_refresh":
                self.leagues.checked = 0.0
                self.leagues.ensure()
            elif name == "data_check":
                self.data.start(install=False)
            elif name == "data_install":
                self.data.start(install=True)
            elif name == "save_settings":
                reply.update(self._save_settings(data.get("settings") or {}))
            elif name == "quit":
                if self.on_quit:
                    threading.Timer(0.3, self.on_quit).start()
            else:
                return {"ok": False, "error": T("Unbekannte Aktion: {}", name)}
        self.changed(name or "")
        return reply

    def _save_settings(self, new: dict) -> dict:
        s = self.core.store.settings
        before = {k: s.get(k) for k in _SETTING_KEYS}
        for k, typ in _SETTING_KEYS.items():
            if k not in new:
                continue
            v = new[k]
            try:
                if typ is bool:
                    v = bool(v)
                elif typ is int:
                    v = int(v)
                elif typ is float:
                    v = float(v)
                else:
                    v = str(v).strip()
            except (TypeError, ValueError):
                continue
            if k == "manual_level":
                v = max(1, min(100, v))
            if k in ("web_scale", "overlay_scale"):
                v = max(0.7, min(2.0, v))
            if k == "web_port":
                v = max(1024, min(65535, v))
            if k == "sprache" and v and v not in sprache.SPRACHEN:
                continue
            if k == "overlay_mode" and v not in ("auto", "small", "full"):
                continue
            s[k] = v
        self.core.store.save_settings()
        out: dict = {"restart": []}
        if before["autostart"] != s.get("autostart") and self.on_autostart:
            self.on_autostart()
        if any(before[k] != s.get(k) for k in ("hotkey_evaluate", "hotkey_save", "hotkey_toggle", "hotkey_plan",
                                               "chat_macros", "macro_hideout", "macro_exit")):
            if self.on_settings:
                self.on_settings()
        if before["log_path"] != s.get("log_path"):
            found = self.core.reload_log()
            self.core.message = (T("Client.txt gefunden: ") + self.core.log.path) if found else \
                T("Client.txt nicht gefunden – Pfad prüfen")
        if before["league"] != s.get("league"):
            self.prices.market.set_league(self.leagues.current)
        if before["web_port"] != s.get("web_port"):
            out["restart"].append("port")
            self.core.message = T("Gespeichert. Der neue Port gilt nach einem Neustart des Helfers.")
        elif not self.core.message:
            self.core.message = T("Einstellungen gespeichert")
        if before["sprache"] != s.get("sprache") and (s.get("sprache") or sprache.system()) != sprache.lang and self.on_restart:
            out["restart"].append("sprache")             # Texte entstehen beim Laden der Module: einmal neu starten
            threading.Timer(0.3, self.on_restart).start()
        return out


class _Handler(BaseHTTPRequestHandler):
    hub: Hub = None            # wird von make_server gesetzt
    port: int = 0
    server_version = version.NAME
    sys_version = ""

    def log_message(self, *_a) -> None:      # keine Konsole voller Zugriffe
        pass

    # Schutz: nur Aufrufe von dieser Seite selbst (gegen DNS-Rebinding und fremde Webseiten)
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin and origin.lower() not in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"):
            return False
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
            return False
        return self.headers.get("X-Helfer") == "1"

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        extra = dict(extra or {})
        self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._send(403, b"forbidden", "text/plain")
            return
        path = urlparse(self.path).path
        if path == "/api/ping":
            self._json({"app": version.NAME, "version": version.VERSION})
            return
        if path == "/api/state":
            self._json(self.hub.state())
            return
        if path == "/api/events":
            self._events()
            return
        if path == "/api/tree":
            from . import passives
            self._send(200, passives.tree_bytes(), "application/json; charset=utf-8")
            return
        if path == "/api/tree-art":
            self._send(200, TA.art_bytes(), "application/json; charset=utf-8")
            return
        if path.startswith("/baum/"):
            fp = self.hub.art.path(path[6:])
            if not fp:
                self._send(404, b"not found", "text/plain")
                return
            with open(fp, "rb") as f:
                self._send(200, f.read(), "image/webp", {"Cache-Control": "max-age=604800"})
            return
        if path == "/sprache.js":
            body = "window.SPRACHE = " + json.dumps({"lang": sprache.lang, "texte": sprache.texte}, ensure_ascii=False) + ";"
            self._send(200, body.encode("utf-8"), "text/javascript; charset=utf-8")
            return
        if path in STATIC:
            name, ctype = STATIC[path]
            try:
                with open(os.path.join(WEB_DIR, name), "rb") as f:
                    body = f.read()
            except OSError:
                self._send(404, b"not found", "text/plain")
                return
            if name == "index.html":
                body = sprache.seite(body.decode("utf-8")).encode("utf-8")
            extra = {"Cache-Control": "max-age=604800"} if ctype == "font/woff2" else None
            self._send(200, body, ctype, extra)
            return
        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok() or not self._origin_ok():
            self._send(403, b"forbidden", "text/plain")
            return
        if urlparse(self.path).path != "/api/action":
            self._send(404, b"not found", "text/plain")
            return
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 200_000)
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._json({"ok": False, "error": T("Ungültige Anfrage")}, 400)
            return
        self._json(self.hub.action(data if isinstance(data, dict) else {}))

    def _events(self) -> None:
        hub = self.hub
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        with hub.cond:
            hub.clients += 1
            seen = hub.version
        try:
            self.wfile.write(f"retry: 2000\nevent: update\ndata: {json.dumps({'version': seen})}\n\n".encode())
            self.wfile.flush()
            while not getattr(self.server, "stopping", False):
                with hub.cond:
                    hub.cond.wait_for(lambda: hub.version != seen, timeout=15)
                    ver, reason = hub.version, hub.reason
                if ver != seen:
                    reasons = hub.reasons_since(seen)
                    seen = ver
                    msg = json.dumps({"version": ver, "reason": reason, "reasons": reasons})
                    self.wfile.write(f"event: update\ndata: {msg}\n\n".encode())
                else:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with hub.cond:
                hub.clients -= 1


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"      # unter Windows hieße das: zwei Programme auf demselben Port
    stopping = False


def make_server(hub: Hub, port: int) -> Server:
    handler = type("Handler", (_Handler,), {"hub": hub, "port": port})
    return Server(("127.0.0.1", port), handler)


def is_helper(port: int) -> bool:
    """Läuft auf diesem Port schon ein Helfer (und nicht irgendein anderes Programm)?"""
    try:
        with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            return json.loads(r.read(2000).decode("utf-8")).get("app") == version.NAME
    except (OSError, ValueError, AttributeError):
        return False
