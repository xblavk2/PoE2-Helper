"""Hauptschleife für die Browser-Oberfläche: Hotkeys, Client.txt und der lokale Webserver.

Ablauf bei Strg+D: Strg+Alt+C ans Spiel schicken (genau eine Kopier-Aktion), Text bewerten,
Browser per Server-Sent Event benachrichtigen. Im Spiel wird nichts automatisiert.
"""
from __future__ import annotations

import queue
import threading
import time
import webbrowser

from . import autostart as AS
from . import einfach as EF
from . import winapi as W
from .core import Core
from .webserver import Hub, is_helper, make_server
from .sprache import T, anfang


class BrowserApp:
    def __init__(self, core: Core, close_with_game: bool = False, background: bool = False, wait: bool = False):
        self.core = core
        self.background = background      # Start mit Windows: kein Browser, nur Symbol und Tasten
        self.tray = None
        self.hub = Hub(core)
        self._hotkeys_dirty = threading.Event()
        # Hotkeys nicht im Server-Thread neu starten: der hält dabei die Sperre, die Hauptschleife nicht
        self.hub.on_settings = self._hotkeys_dirty.set
        self.hub.on_quit = self.quit
        self.hub.on_restart = self.restart
        self.neustart = False                # nach dem Beenden neu starten (andere Sprache)
        self.wait = wait                     # gerade neu gestartet: warten, bis der alte Port frei ist
        self.hub.on_autostart = self._apply_autostart
        self.close_with_game = close_with_game
        self.events: queue.Queue = queue.Queue()
        self.hotkeys: W.HotkeyThread | None = None
        self.server = None
        self.running = False
        self.port = int(core.store.settings.get("web_port") or 8765)
        self.url = f"http://127.0.0.1:{self.port}/"
        self._popup_text = ""                # Hinweis statt Item (z. B. deutscher Client)
        self.popup = None                    # Fenster im Spiel (Tk)
        self.hub.on_overlay = lambda: self.events.put("show_overlay")
        self.hub.listeners.append(self._hub_changed)

    # ------------------------------------------------------------ Start
    def start(self) -> bool:
        """False, wenn schon ein Helfer läuft (Port belegt) – dann nur den Browser öffnen."""
        if not self._bind():
            if not self.background:          # läuft schon – beim Autostart nichts öffnen
                webbrowser.open(self.url)
            return False
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True).start()
        self._start_popup()
        self.restart_hotkeys()
        self._start_tray()
        self._apply_autostart()
        if self.background:
            if self.tray is not None:
                self.tray.notify(T("PoE2-Helfer läuft"),
                                 T("{} öffnet den Fahrplan.", W.pretty_hotkey(self.core.store.settings.get('hotkey_plan', 'ctrl+shift+u'))))
        elif not self.wait and self.core.store.settings.get("open_browser", True):
            webbrowser.open(self.url)
        self.hub.leagues.ensure()
        self.hub.updates.ensure()
        self.hub.data.start(install=False)       # nur nachsehen, ob es nach einem Patch neue Spieldaten gibt
        self.running = True
        self._loop()
        return True

    def _bind(self) -> bool:
        """Port öffnen. False, wenn dort schon ein Helfer läuft. Gehört der Port einem fremden Programm, den nächsten nehmen."""
        for _ in range(60 if self.wait else 0):
            try:
                self.server = make_server(self.hub, self.port)
                return True
            except OSError:
                time.sleep(.25)
        for port in range(self.port, self.port + 10):
            self.url = f"http://127.0.0.1:{port}/"
            try:
                self.server = make_server(self.hub, port)
                return True
            except OSError:
                if is_helper(port):
                    return False
        raise RuntimeError(T("Die Ports {} bis {} sind belegt", self.port, self.port + 9))

    def restart_hotkeys(self) -> None:
        s = self.core.store.settings
        if self.hotkeys:
            self.hotkeys.stop()
            self.hotkeys.join(timeout=1)
        game_only = bool(s.get("only_when_game_focused", True))
        g, gh = (W.SCOPE_GAME, W.SCOPE_GAME_HELPER) if game_only else (W.SCOPE_GLOBAL, W.SCOPE_GLOBAL)
        keys = {
            "hotkey_evaluate": s.get("hotkey_evaluate", "ctrl+d"),
            "hotkey_save": s.get("hotkey_save", "ctrl+alt+d"),
            "hotkey_toggle": s.get("hotkey_toggle", "ctrl+alt+h"),
            "hotkey_plan": s.get("hotkey_plan", "ctrl+shift+u"),
        }
        scopes = {"hotkey_evaluate": g, "hotkey_save": g, "hotkey_toggle": gh, "hotkey_plan": gh}
        if s.get("chat_macros"):                 # Chat-Tasten nur im Spiel (eine Chat-Zeile pro Druck)
            for name in ("macro_hideout", "macro_exit"):
                if (s.get(name) or "").strip():
                    keys[name] = s[name]
                    scopes[name] = W.SCOPE_GAME
        self.hotkeys = W.HotkeyThread(keys, self.events, scopes=scopes)
        self.hotkeys.start()
        self.hotkeys.wait_ready()
        self.hub.hotkeys_failed = list(self.hotkeys.failed)
        self.hub.changed("hotkeys")

    # ------------------------------------------------------------ Schleife
    def _loop(self) -> None:
        last_log = last_game = last_tick = 0.0
        game_seen, game_missing = False, 0
        while self.running:
            if self._hotkeys_dirty.is_set():
                self._hotkeys_dirty.clear()
                self.restart_hotkeys()
            self._handle_hotkeys()
            now = time.time()
            if now - last_log >= 1.0:
                last_log = now
                with self.hub.lock:
                    changed = self.core.poll_log()
                if changed:
                    self.hub.changed("log")
                    self._after_notice()
            if now - last_tick >= 30:          # Spielzeit im Reiter „Lauf“ aktuell halten
                last_tick = now
                self.hub.leagues.ensure()
                self.hub.updates.ensure()
                self.hub.changed("tick")
            if self.close_with_game and now - last_game >= 5:
                last_game = now
                if W.poe_window_exists():
                    game_seen, game_missing = True, 0
                elif game_seen:
                    game_missing += 1
                    if game_missing >= 3:
                        self.quit()
                        break
            time.sleep(0.03)

    def _handle_hotkeys(self) -> None:
        try:
            while True:
                name = self.events.get_nowait()
                if name == "hotkey_evaluate":
                    pos = self._cursor()
                    text = self._copy_from_game()
                    ev = None
                    if text is not None:
                        with self.hub.lock:
                            ev = self.core.evaluate_text(text)
                    self.hub.changed("eval")
                    # ein deutscher Client soll im Spiel nicht wie „nichts passiert“ aussehen
                    self._popup_text = self.core.message if ev is None and EF.GERMAN in (self.core.message or "") else ""
                    if ev is not None or self._popup_text:
                        self._show_popup(pos)
                elif name == "hotkey_save":
                    pos = self._cursor()
                    text = self._copy_from_game()
                    msg, ev = "", None
                    if text:
                        with self.hub.lock:
                            ev = self.core.evaluate_text(text)     # Urteil gegen das bisher getragene Teil
                            msg = self.core.save_text(text) if ev is not None else self.core.message
                    self._popup_text = ""
                    self.hub.changed("save")
                    if ev is not None and msg.startswith(anfang(T("Gespeichert als {}: {}"))):
                        self._show_popup(pos, msg)
                elif name in ("macro_hideout", "macro_exit"):
                    if W.poe_is_foreground():
                        W.send_chat({"macro_hideout": "/hideout", "macro_exit": "/exit"}[name])
                elif name.startswith("focus:"):
                    if self.popup is not None:
                        kind = name[6:]
                        self.popup.focus_changed(kind)
                        if kind == "other":
                            self.popup.hide()            # Alt+Tab weg vom Spiel: Fenster nicht über fremden Programmen lassen
                elif name == "show_overlay":
                    self._show_popup(None)
                elif name == "hotkey_toggle":
                    if self.hub.clients == 0:
                        webbrowser.open(self.url)
                elif name in ("hotkey_plan", "tray_plan"):
                    self.show_plan(toggle=name == "hotkey_plan")
                elif name == "tray_open":
                    if not W.activate_window("PoE2 Helfer"):
                        webbrowser.open(self.url)
                elif name == "tray_autostart":
                    s = self.core.store.settings
                    s["autostart"] = not AS.is_enabled()
                    self.core.store.save_settings()
                    self._apply_autostart()
                    self.hub.changed("settings")
                elif name == "tray_quit":
                    self.quit()
        except queue.Empty:
            pass

    # ------------------------------------------------------------ Overlay im Spiel
    def _start_popup(self) -> None:
        s = self.core.store.settings
        if not (W.IS_WINDOWS and s.get("overlay_popup", True)):
            return
        try:
            from . import popup as PU
            actions = {
                "rate_mod": self._popup_rate,
                "open_url": PU.open_url,
                "open_helper": self._open_helper,
            }
            self.popup = PU.Popup(self._popup_data, actions, scale=lambda: s.get("overlay_scale", 1.0),
                                  mode=lambda: "full" if s.get("einsteiger") else s.get("overlay_mode", "auto"),
                                  log_error=self.core.log_error)
            if not self.popup.start():
                self.core.log_error("Overlay", RuntimeError(self.popup.error or T("startet nicht")))
                self.popup = None
        except Exception as e:  # noqa: BLE001 – ohne Overlay weiterlaufen
            self.core.log_error("Overlay", e)
            self.popup = None

    def _cursor(self):
        if self.popup is None:
            return None
        try:
            from . import popup as PU
            return PU.cursor_pos()
        except Exception:  # noqa: BLE001
            return None

    def _show_popup(self, pos, note: str = "") -> None:
        if self.popup is not None and self.core.store.settings.get("overlay_popup", True):
            self.popup.show(pos, note)

    def _hub_changed(self, reason: str) -> None:
        if self.popup is not None and reason in ("price", "rate_mod", "mapcheck",
                                                 "price_refresh"):
            self.popup.refresh()

    def _popup_data(self) -> dict | None:
        from . import webstate as WS
        if self._popup_text:
            head, _, how = self._popup_text.partition(". ")
            return {"eval": {"title": T("Nicht lesbar"), "verdict": "info",
                             "simple": {"word": T("Spiel auf Englisch stellen"), "tone": "warn", "reason": head + ".", "hint": how + "."}},
                    "raw_key": "text",
                    "tab": "fahrplan"}
        with self.hub.lock:
            ev = self.core.last_eval
            if ev is None:
                return None
            s = self.core.store.settings
            evd = EF.add(WS._eval(ev), bool(s.get("einsteiger")), W.pretty_hotkey(s.get("hotkey_save", "ctrl+alt+d")))
            mp = self.core.map_report()
            raw = ev.item.raw
        self.hub.prices.request(raw)         # auch ohne offenen Browser-Tab; fragt nur, wenn nichts Frisches da ist
        return {"eval": evd, "map": mp, "price": self.hub.prices.result(raw), "raw_key": raw,
                "tab": "maps" if mp else "markt"}

    def _last_raw(self) -> str | None:
        ev = self.core.last_eval
        return ev.item.raw if ev is not None else None


    def _popup_rate(self, key: str) -> None:
        with self.hub.lock:
            self.core.map_ratings.cycle(key)
        self.hub.changed("mapcheck")

    def _open_helper(self, tab: str = "") -> None:
        if tab:
            self.hub.changed("goto:" + tab)
        if self.hub.clients and W.activate_window("PoE2 Helfer"):
            return
        webbrowser.open(self.url + (f"#{tab}" if tab else ""))

    def show_plan(self, toggle: bool = False) -> None:
        """Fahrplan zeigen. Mit der Taste ein zweites Mal: zurück ins Spiel."""
        if toggle and W.IS_WINDOWS and "PoE2 Helfer" in W.foreground_title():
            if W.activate_poe():
                return
        self.hub.changed("goto:fahrplan")
        if self.hub.clients and W.activate_window("PoE2 Helfer"):
            return
        webbrowser.open(self.url + "#fahrplan")

    def _start_tray(self) -> None:
        s = self.core.store.settings
        if not (W.IS_WINDOWS and s.get("tray", True)):
            return
        try:
            from .tray import Tray
            self.tray = Tray(self.events, "PoE2-Helfer", AS.is_enabled,
                             W.pretty_hotkey(s.get("hotkey_plan", "ctrl+shift+u")))
            self.tray.start()
            self.tray.wait_ready()
            if self.tray.error:
                self.core.log_error("Symbol im Infobereich", RuntimeError(self.tray.error))
                self.tray = None
        except Exception as e:  # noqa: BLE001 – ohne Symbol weiterlaufen
            self.core.log_error("Symbol im Infobereich", e)
            self.tray = None

    def _apply_autostart(self) -> None:
        try:
            note = AS.apply(bool(self.core.store.settings.get("autostart", False)))
        except Exception as e:  # noqa: BLE001
            self.core.log_error("Autostart", e)
            return
        if note:
            self.core.message = note
            self.hub.changed("message")

    def _copy_from_game(self) -> str | None:
        """Strg+(Alt+)C ans Spiel, auf die neue Zwischenablage warten. None = Spiel nicht im Vordergrund."""
        s = self.core.store.settings
        if s.get("only_when_game_focused", True) and not W.poe_is_foreground():
            with self.hub.lock:
                self.core.message = T("Path of Exile 2 ist nicht im Vordergrund")
            return None
        seq = W.clipboard_seq()
        W.send_copy(bool(s.get("advanced_copy", True)))
        start = time.time()
        while time.time() - start < 0.6 and W.clipboard_seq() == seq:
            time.sleep(0.015)
        text = W.get_clipboard_text() if W.clipboard_seq() != seq else ""
        return text or ""


    def _after_notice(self) -> None:
        if self.core.notice_new:
            self.core.notice_new = False
            if self.core.store.settings.get("sound", True):
                W.beep()
            self.hub.changed("notice")


    def restart(self) -> None:
        """Beenden; app.py startet das Programm danach neu."""
        self.neustart = True
        self.quit()

    def quit(self) -> None:
        self.running = False
        with self.hub.lock:
            self.core.save_progress(force=True)
        if self.hotkeys:
            self.hotkeys.stop()
        if self.popup is not None:
            self.popup.stop()
            self.popup.thread.join(timeout=1.5)      # Tk im eigenen Thread sauber beenden lassen
        if self.tray is not None:
            self.tray.stop()
        if self.server:
            self.server.stopping = True
            self.hub.changed("quit")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
