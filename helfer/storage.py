"""Speichert Einstellungen und die getragene Ausrüstung als JSON neben dem Programm."""
from __future__ import annotations

import json
import os

from .itemparse import Item, ParseError, parse_item

DEFAULT_SETTINGS = {
    "hotkey_evaluate": "ctrl+d",
    "hotkey_save": "ctrl+alt+d",
    "hotkey_toggle": "ctrl+alt+h",
    "hotkey_plan": "ctrl+shift+u",   # Upgrade-Fahrplan öffnen (nochmal drücken: zurück ins Spiel)
    "sprache": "",              # de oder en; leer = wie Windows
    "autostart": False,         # mit Windows starten (fragt der Start-Assistent)
    "tray": True,               # Symbol im Infobereich unten rechts
    "log_path": "",
    "manual_level": 1,
    "only_when_game_focused": True,
    "advanced_copy": True,      # Strg+Alt+C statt Strg+C: liefert Prefix/Suffix und Stufen fürs Crafting
    "web_port": 8765,
    "open_browser": True,       # beim Start den Browser öffnen
    "price_check": True,        # Marktpreis zum geprüften Item (Currency Exchange, sonst Link)
    "update_check": True,       # einmal am Tag auf GitHub nach einer neuen Version sehen
    "overlay_popup": True,      # Strg+D zeigt das Urteil im Fenster neben dem Inventar
    "overlay_mode": "auto",     # auto = Omen/Währung als kleines Preisschild, small = alles klein, full = immer Fenster
    "overlay_scale": 1.0,       # Größe dieses Fensters
    "chat_macros": False,       # Chat-Tasten (eine Chat-Zeile pro Tastendruck)
    "macro_hideout": "f5",      # /hideout
    "macro_exit": "f9",         # /exit (zurück zur Charakterauswahl)
    "web_scale": 1.0,
    "sound": True,              # Hinweiston bei neuen Hinweisen (Level-Up)
    "klasse": "",               # Klasse; leer = aus der Client.txt
    "spielweise": "",           # siehe spielweisen.ARCH; leer = nach Klasse
    "element": "any",           # Hauptschaden: any, physical, fire, cold, lightning, chaos
    "einsteiger": True,         # einfache Ansicht: nächster Schritt, Kampagne, Begriffe; Rest erst später
    "eingerichtet": False,      # Start-Assistent schon durchlaufen
    "league": "",               # leer = aktuelle Liga automatisch
    "daten_liga": "",           # Liga, aus der Gear und Fahrplan-Haken stammen (für „Neue Season“)
    "import_spec": 0,           # welcher Baum aus dem importierten PoB-Build
}


def write_json(path: str, obj, indent: int | None = 2) -> None:
    """Erst in eine Hilfsdatei schreiben, dann ersetzen: Ein Absturz mitten im Speichern lässt die alte
    Datei heil, statt eine halbe zu hinterlassen."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=indent, ensure_ascii=False)
    for i in range(5):                       # Virenscanner oder Editor halten die Datei manchmal kurz fest
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 4:
                break
            import time
            time.sleep(0.05 * (i + 1))
    with open(path, "w", encoding="utf-8") as f:   # notfalls direkt schreiben
        json.dump(obj, f, indent=indent, ensure_ascii=False)
    try:
        os.remove(tmp)
    except OSError:
        pass


def read_json(path: str, want=dict):
    """JSON lesen. Eine kaputte Datei wird als *.kaputt.json beiseitegelegt (nicht still überschrieben)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        return None
    except ValueError:
        try:
            os.replace(path, path[:-5] + ".kaputt.json" if path.endswith(".json") else path + ".kaputt")
        except OSError:
            pass
        return None
    return data if isinstance(data, want) else None


class Store:
    def __init__(self, folder: str):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.settings_path = os.path.join(folder, "einstellungen.json")
        self.gear_path = os.path.join(folder, "ausruestung.json")
        self.progress_path = os.path.join(folder, "fortschritt.json")
        self.settings = dict(DEFAULT_SETTINGS)
        self.equipped: dict[str, Item] = {}
        self.load()

    def load(self) -> None:
        if os.path.isfile(self.settings_path):
            data = read_json(self.settings_path)
            if data:
                self.settings.update(data)
        else:
            self.save_settings()
        raw = read_json(self.gear_path) if os.path.isfile(self.gear_path) else None
        if raw is None and os.path.isfile(self.gear_path + ".bak"):
            raw = read_json(self.gear_path + ".bak")       # Sicherung vom letzten Speichern
        for slot, text in (raw or {}).items():
            try:
                self.equipped[slot] = parse_item(str(text))
            except ParseError:
                pass

    def save_settings(self) -> None:
        write_json(self.settings_path, self.settings)

    def save_gear(self) -> None:
        if os.path.isfile(self.gear_path):
            try:
                import shutil
                shutil.copyfile(self.gear_path, self.gear_path + ".bak")
            except OSError:
                pass
        write_json(self.gear_path, {k: v.raw for k, v in self.equipped.items()})

    def put(self, slot: str, item: Item) -> None:
        self.equipped[slot] = item
        self.save_gear()

    def _gear_file(self, owner: str) -> str:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in owner)[:60] or "unbekannt"
        return os.path.join(self.folder, f"ausruestung_{safe}.json")

    def switch_gear(self, old_owner: str, new_owner: str) -> bool:
        """Gear des alten Charakters wegsichern und das des neuen laden. True, wenn es für den neuen
        Charakter schon gespeichertes Gear gab."""
        if self.equipped:
            write_json(self._gear_file(old_owner), {k: v.raw for k, v in self.equipped.items()})
        self.equipped = {}
        known = False
        data = read_json(self._gear_file(new_owner))
        if data is not None:
            for slot, text in data.items():
                try:
                    self.equipped[slot] = parse_item(str(text))
                except ParseError:
                    pass
            known = True
        self.save_gear()
        return known

    def remove(self, slot: str) -> None:
        self.equipped.pop(slot, None)
        self.save_gear()

    def archive(self) -> str:
        """Season-Daten in daten/archiv/<Datum> verschieben: Ausrüstung, Fahrplan, Verlauf, Ziel-Build."""
        import shutil
        import time
        root = os.path.join(self.folder, "archiv")
        name = time.strftime("%Y-%m-%d")
        n = 2
        while os.path.exists(os.path.join(root, name)):
            name, n = f"{time.strftime('%Y-%m-%d')}_{n}", n + 1
        target = os.path.join(root, name)
        os.makedirs(target)
        shutil.copyfile(self.settings_path, os.path.join(target, "einstellungen.json"))
        for f in sorted(os.listdir(self.folder)):
            if f.startswith("ausruestung") or f in ("fahrplan_status.json", "fortschritt.json", "ziel_build.json"):
                shutil.move(os.path.join(self.folder, f), os.path.join(target, f))
        self.equipped = {}
        return name

    # --- Fortschritt aus dem Log (Gebiet, Passivpunkte, Belohnungen) ---
    def load_progress(self) -> dict | None:
        if not os.path.isfile(self.progress_path):
            return None
        return read_json(self.progress_path)

    def save_progress(self, data: dict) -> None:
        write_json(self.progress_path, data, indent=None)
