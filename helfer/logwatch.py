"""Liest die Log-Datei des Spiels (Client.txt) mit, um Level und Charakter zu
erkennen. Das ist erlaubt und wird von vielen Tools genutzt."""
from __future__ import annotations

import datetime as _dt
import os
import re
from dataclasses import dataclass, field

from .maptracker import WHISPER_RE, MapTracker

LEVEL_RE = re.compile(r"\] : (.+?) \(([A-Za-z ]+)\) is now level (\d+)")
AREA_RE = re.compile(r'Generating level (\d+) area "([^"]+)"(?: with seed (\d+))?')
SCENE_RE = re.compile(r"\[SCENE\] Set Source \[(.+)\]")
PASSIVE_RE = re.compile(r"Successfully (allocated|unallocated) passive skill id: (.+?), name: (.+)$")
BONUS_RE = re.compile(r"\] : (.+?) has received (.+?)\.?$")
DEATH_RE = re.compile(r"\] : (.+?) has been slain\.?$")
IDLE_GAP = 300          # Pausen über 5 Minuten zählen nicht als Spielzeit
ENDGAME_ACT = 99        # Schlüssel für „Endgame“ in der Akt-Statistik
POINTS_RE = re.compile(r"\] : You have received (\d+|an?) (Passive|Weapon Set Passive) Skill Points?\.")
_SCENE_IGNORE = re.compile(r"^(\(null\)|\(unknown\)|Atlas|Act \d+|Interlude.*)$")

DEFAULT_PATHS = [
    r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt",
    r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"C:\Program Files\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"D:\SteamLibrary\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"E:\SteamLibrary\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"D:\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"D:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt",
]


@dataclass
class CharProgress:
    allocated: dict = field(default_factory=dict)   # Name -> Anzahl (kleine Knoten heißen oft gleich)
    bonuses: list = field(default_factory=list)      # Texte der dauerhaften Belohnungen
    passive_points: int = 0
    weapon_points: int = 0
    zones: list = field(default_factory=list)        # besuchte Gebiets-IDs
    active_s: float = 0.0                            # aktive Spielzeit in Sekunden
    act_start: dict = field(default_factory=dict)    # Akt -> aktive Zeit beim ersten Betreten
    deaths: int = 0
    deaths_by_act: dict = field(default_factory=dict)
    death_log: list = field(default_factory=list)    # [(Akt, Gebiet, Level)], die letzten 5
    alloc_ids: dict = field(default_factory=dict)    # Knoten-ID (z. B. "ranger_notable2") -> Anzahl
    ids_scanned: bool = False                        # ganze Client.txt einmal nach Knoten-IDs durchsucht


@dataclass
class LogState:
    character: str | None = None
    char_class: str | None = None
    level: int | None = None
    area_level: int | None = None
    zone_id: str | None = None
    zone_name: str | None = None
    chars: dict = field(default_factory=dict)        # Charaktername -> CharProgress
    last_ts: float | None = None                     # Zeitstempel der letzten Log-Zeile
    act: int | None = None                           # aktueller Akt (für Tode)
    maps: MapTracker = field(default_factory=MapTracker)   # Map-Läufe, Sitzungen, Kaufanfragen

    def progress(self, name: str | None = None) -> CharProgress:
        key = name or self.character or "?"
        if key not in self.chars:
            self.chars[key] = CharProgress()
        return self.chars[key]


def _vdf_libraries(text: str) -> list[str]:
    """Bibliotheksordner aus Steams libraryfolders.vdf."""
    return [m.group(1).replace("\\\\", "\\") for m in re.finditer(r'"path"\s+"([^"]+)"', text)]


def _steam_roots() -> list[str]:
    roots = [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    try:
        import winreg  # nur unter Windows vorhanden
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.insert(0, winreg.QueryValueEx(k, "SteamPath")[0].replace("/", "\\"))
    except Exception:  # noqa: BLE001
        pass
    return roots


def _candidates():
    yield from DEFAULT_PATHS
    if os.name != "nt":
        return
    tail = os.path.join("steamapps", "common", "Path of Exile 2", "logs", "Client.txt")
    for root in _steam_roots():
        yield os.path.join(root, tail)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                for lib in _vdf_libraries(f.read()):
                    yield os.path.join(lib, tail)
        except OSError:
            pass
    for d in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        if not os.path.isdir(f"{d}:\\"):
            continue
        for sub in ("SteamLibrary\\steamapps\\common", "Steam\\steamapps\\common", "Games\\Steam\\steamapps\\common",
                    "Program Files (x86)\\Steam\\steamapps\\common", "Games",
                    "Program Files (x86)\\Grinding Gear Games", "Grinding Gear Games"):
            yield f"{d}:\\{sub}\\Path of Exile 2\\logs\\Client.txt"


def find_log(configured: str | None = None) -> str | None:
    """Sucht die Client.txt: erst den eingestellten Pfad, dann Steam-Bibliotheken auf allen Laufwerken.
    Wichtig: Client.txt, nicht LatestClient.txt (die wird bei jedem Spielstart neu angelegt)."""
    if configured and os.path.isfile(configured):
        if os.path.basename(configured).lower() == "latestclient.txt":
            alt = os.path.join(os.path.dirname(configured), "Client.txt")
            if os.path.isfile(alt):
                return alt
        return configured
    for p in _candidates():
        if os.path.isfile(p):
            return p
    return None


def _timestamp(line: str) -> float | None:
    if len(line) < 19 or not line[0].isdigit() or line[4] != "/":
        return None
    try:
        return _dt.datetime(int(line[0:4]), int(line[5:7]), int(line[8:10]),
                            int(line[11:13]), int(line[14:16]), int(line[17:19])).timestamp()
    except ValueError:
        return None


def _track_time(state: LogState, line: str) -> float | None:
    ts = _timestamp(line)
    if ts is None:
        return None
    state.maps.tick(ts)
    key = state.character or ("?" if state.level == 1 else None)
    if key is not None and state.last_ts is not None:
        delta = ts - state.last_ts
        if 0 < delta <= IDLE_GAP:
            state.progress(key).active_s += delta
    state.last_ts = ts
    return ts


def _enter_act(state: LogState) -> None:
    from . import campaign as C          # spät importieren, campaign braucht logwatch nicht
    zid = state.zone_id or ""
    if C.is_endgame(zid):
        act = ENDGAME_ACT
    else:
        act, _ = C.locate(zid, None)
    if act is None:
        return
    state.act = act
    if state.character is None and state.level != 1:
        return
    pr = state.progress()
    if act not in pr.act_start:
        pr.act_start[act] = pr.active_s


def apply_line(state: LogState, line: str) -> bool:
    """Wertet eine Log-Zeile aus. True, wenn sich etwas geändert hat."""
    ts = _track_time(state, line)
    if "] : " not in line and "Generating level" not in line and "[SCENE]" not in line \
            and "passive skill id" not in line and "] @From" not in line and "LOG FILE OPENING" not in line:
        return False
    if "LOG FILE OPENING" in line:
        state.maps.log_opened(ts)
        return False
    if "] @From" in line:
        mw = WHISPER_RE.search(line)
        return bool(mw and state.maps.whisper(ts or 0.0, mw.group("name"), mw.group("msg")))
    m = LEVEL_RE.search(line)
    if m:
        name = m.group(1)
        if state.character is None and "?" in state.chars and name not in state.chars:
            state.chars[name] = state.chars.pop("?")
        if name == state.character and state.level and int(m.group(3)) > state.level:
            state.maps.level_up()
        state.character, state.char_class, state.level = name, m.group(2).strip(), int(m.group(3))
        return True
    m = AREA_RE.search(line)
    if m:
        state.area_level = int(m.group(1))
        state.zone_id = m.group(2)
        state.zone_name = None
        if ts is not None:
            state.maps.area(ts, state.zone_id, int(m.group(3) or 0), state.area_level, state.character or "")
        if state.zone_id.lower() == "g1_1" and (state.level or 0) >= 3:
            # Jeder neue Charakter startet am Riverbank – sofort umschalten, der Name kommt mit dem 1. Level-Up
            state.character, state.char_class, state.level = None, None, 1
            state.chars.pop("?", None)
        zones = state.progress().zones
        if not zones or zones[-1] != state.zone_id:
            if state.zone_id not in zones:
                zones.append(state.zone_id)
        _enter_act(state)
        return True
    m = SCENE_RE.search(line)
    if m:
        name = m.group(1).strip()
        if not _SCENE_IGNORE.match(name):
            state.zone_name = name
            state.maps.scene(name)
            return True
        return False
    m = PASSIVE_RE.search(line)
    if m:
        pr = state.progress()
        for alloc, key in ((pr.allocated, m.group(3).strip()), (pr.alloc_ids, m.group(2).strip())):
            if m.group(1) == "allocated":
                alloc[key] = alloc.get(key, 0) + 1
            else:
                alloc[key] = alloc.get(key, 0) - 1
                if alloc[key] <= 0:
                    alloc.pop(key, None)
        return True
    m = DEATH_RE.search(line)
    if m:
        if state.character and m.group(1) != state.character:
            return False                    # jemand anderes in der Gruppe
        pr = state.progress()
        pr.deaths += 1
        state.maps.death()
        act = state.act or 0
        pr.deaths_by_act[act] = pr.deaths_by_act.get(act, 0) + 1
        pr.death_log = (pr.death_log + [(act, state.zone_name or state.zone_id or "?", state.level or 0)])[-5:]
        return True
    m = POINTS_RE.search(line)
    if m:
        n = 1 if m.group(1).startswith("a") else int(m.group(1))
        pr = state.progress()
        if m.group(2) == "Passive":
            pr.passive_points += n
        else:
            pr.weapon_points += n
        return True
    m = BONUS_RE.search(line)
    if m:
        state.progress(m.group(1)).bonuses.append(m.group(2).strip())
        return True
    return False


class LogWatcher:
    """Liest neue Zeilen nach. Ohne gespeicherten Stand werden beim Start die
    letzten 8 MB gelesen, mit gespeichertem Stand nur das, was seitdem dazukam."""

    FIRST_READ = 8 * 1024 * 1024

    def __init__(self, path: str, state: LogState | None = None, pos: int | None = None):
        self.path = path
        self.state = state or LogState()
        self._pos = 0
        size = os.path.getsize(path)
        if pos is not None and 0 <= pos <= size and state is not None:
            self._pos = pos
        elif pos is not None and pos > size and state is not None:
            self._pos = 0                       # Log wurde neu angelegt
        else:
            self._pos = max(0, size - self.FIRST_READ)
        self.poll()

    @property
    def pos(self) -> int:
        return self._pos

    def skip_to_end(self) -> None:
        """Alles bisher Geschriebene überspringen (Start einer neuen Season)."""
        try:
            self._pos = os.path.getsize(self.path)
        except OSError:
            pass

    def poll(self) -> bool:
        """Neue Zeilen lesen. True bei Änderungen."""
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return False
        if size < self._pos:          # Datei wurde neu angelegt
            self._pos = 0
        if size == self._pos:
            return False
        changed = False
        with open(self.path, "rb") as f:
            f.seek(self._pos)
            data = f.read(64 * 1024 * 1024)       # höchstens 64 MB auf einmal, der Rest beim nächsten Mal
        # nur vollständige Zeilen verarbeiten
        cut = data.rfind(b"\n")
        if cut < 0:
            return False
        self._pos += cut + 1
        for line in data[:cut].decode("utf-8", "replace").splitlines():
            changed |= apply_line(self.state, line)
        return changed


def state_to_dict(st: LogState) -> dict:
    return {
        "character": st.character, "char_class": st.char_class, "level": st.level,
        "area_level": st.area_level, "zone_id": st.zone_id, "zone_name": st.zone_name,
        "last_ts": st.last_ts, "act": st.act, "maps": st.maps.to_dict(),
        "chars": {k: {"allocated": v.allocated, "bonuses": v.bonuses, "passive_points": v.passive_points,
                      "weapon_points": v.weapon_points, "zones": v.zones, "active_s": v.active_s,
                      "act_start": {str(a): t for a, t in v.act_start.items()}, "deaths": v.deaths,
                      "deaths_by_act": {str(a): n for a, n in v.deaths_by_act.items()},
                      "death_log": v.death_log, "alloc_ids": v.alloc_ids, "ids_scanned": v.ids_scanned}
                  for k, v in st.chars.items()},
    }


def state_from_dict(d: dict) -> LogState:
    st = LogState(d.get("character"), d.get("char_class"), d.get("level"), d.get("area_level"),
                  d.get("zone_id"), d.get("zone_name"))
    st.last_ts, st.act = d.get("last_ts"), d.get("act")
    st.maps = MapTracker.from_dict(d.get("maps"))
    for k, v in (d.get("chars") or {}).items():
        st.chars[k] = CharProgress(
            dict(v.get("allocated") or {}), list(v.get("bonuses") or []),
            int(v.get("passive_points") or 0), int(v.get("weapon_points") or 0), list(v.get("zones") or []),
            float(v.get("active_s") or 0.0), {int(a): t for a, t in (v.get("act_start") or {}).items()},
            int(v.get("deaths") or 0), {int(a): n for a, n in (v.get("deaths_by_act") or {}).items()},
            [tuple(x) for x in (v.get("death_log") or [])],
            dict(v.get("alloc_ids") or {}), bool(v.get("ids_scanned")))
    return st


_SCAN_KEYS = (b"passive skill id", b"is now level", b"Generating level")


def scan_passive_ids(path: str, chunk: int = 4 * 1024 * 1024) -> dict[str, dict]:
    """Liest die ganze Client.txt und spielt nur Level-, Gebiets- und Passiv-Zeilen nach.
    Ergebnis: Charaktername -> {Knoten-ID: Anzahl}. Für Charaktere, deren Punkte vor dem
    Update nur mit Namen gespeichert wurden (kleine Knoten heißen oft gleich)."""
    st = LogState()
    rest = b""
    with open(path, "rb") as f:
        while True:
            data = f.read(chunk)
            if not data:
                break
            data = rest + data
            cut = data.rfind(b"\n")
            if cut < 0:
                rest = data
                continue
            rest = data[cut + 1:]
            for raw in data[:cut].split(b"\n"):
                if any(k in raw for k in _SCAN_KEYS):
                    apply_line(st, raw.decode("utf-8", "replace").rstrip("\r"))
    return {name: dict(pr.alloc_ids) for name, pr in st.chars.items()}
