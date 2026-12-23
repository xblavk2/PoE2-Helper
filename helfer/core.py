"""Verbindet Parser, Bewertung, Speicher und Log – ohne Oberfläche, damit es testbar bleibt."""
from __future__ import annotations

import copy
import os
import re
import time
from dataclasses import dataclass, field

from . import basis as B
from . import buildimport as BI
from . import profiles as PR
from . import campaign as C
from . import crafting as CR
from . import passives as PS
from . import einfach as EF
from . import extras as X
from . import milestones as M
from . import plan as P
from . import mapcheck as MC
from . import spieldaten as SD
from . import spielweisen as SW
from . import regexlib as RX
from .advisor import suggestions
from .buildcheck import check as build_check
from .itemparse import SLOT_NAMES as _SLOT_NAMES
from .itemparse import ParseError, SLOT_NAMES, parse_item
from .logwatch import ENDGAME_ACT, CharProgress, LogState, LogWatcher, find_log, scan_passive_ids, state_from_dict, state_to_dict
from .scoring import Evaluation, evaluate, gear_totals, ring_target
from .storage import Store
from .sprache import T, anfang, prozent

_RES_BONUS = re.compile(r"^\+(\d+)% to \[Resistances\|(Fire|Cold|Lightning|Chaos) Resistance\]$")
_FLAT_BONUS = re.compile(r"^\+(\d+) to \[?(maximum Life|Spirit|Strength|Dexterity|Intelligence)")
_FLAT_KEY = {"maximum Life": "life", "Spirit": "spirit", "Strength": "str", "Dexterity": "dex",
             "Intelligence": "int"}


def xp_multiplier(player: int, area: int) -> float:
    """XP-Anteil wie in Exiled Exchange 2: Schutzbereich 3 + Level/16, aber 0, wenn du über dem Gebiet bist."""
    safe = player // 16 + 3 if area > player else 0
    diff = max(abs(area - player) - safe, 0)
    return max(0.01, ((player + 5) / (player + 5 + diff ** 2.5)) ** 1.3)


@dataclass
class GearRow:
    slot: str
    label: str
    item: object | None
    check: object | None        # BuildCheck
    weak: bool = False


@dataclass
class ActTime:
    label: str
    seconds: float
    deaths: int
    running: bool


@dataclass
class TreeNode:
    name: str
    tree: str            # H, 1, 2
    done: bool


@dataclass
class TreeStatus:
    variant: dict
    nodes: list[TreeNode]
    next_nodes: list[TreeNode]
    asc_done: list[str]
    asc_next: tuple[str, str] | None
    tracked: bool                       # Passivbaum wird aus dem Log mitgelesen
    points_have: int | None = None      # verfügbare Hauptbaum-Punkte laut Log
    weapon_have: int | None = None


@dataclass
class BossZone:
    zone_id: str
    name: str
    area_level: int
    bosses: list            # (Name, Art, Hinweis, erledigt?)
    current: bool = False
    visited: bool = False


@dataclass
class BossStatus:
    act: int | None
    zone_name: str | None
    area_level: int | None
    zones: list[BossZone] = field(default_factory=list)
    note: str = ""
    level_warning: str = ""
    res: dict = field(default_factory=dict)      # deine Resistenzen (Gear + Quests)
    res_target: int = 50


class Core:
    def __init__(self, store: Store):
        self.store = store
        self.log: LogWatcher | None = None
        self.last_eval: Evaluation | None = None
        self.history: list[Evaluation] = []     # zuletzt bewertete Items, neuestes zuerst
        self.message: str = ""
        self.notices: list[str] = []            # Hinweise, die bis zum Bestätigen stehen bleiben
        self.notice_new = False                 # für den Hinweiston
        self._seen_level: tuple | None = None
        self._seen_deaths: tuple | None = None
        self._last_save = 0.0
        self._scan: dict | None = None          # Ergebnis der einmaligen Suche nach Knoten-IDs
        self.scan_running = False
        self._respec_cache: tuple | None = None
        self.import_state: dict = {"running": False, "error": "", "info": ""}
        self._import_result: dict | None = None
        self.target_build: dict | None = None
        self.target_path = os.path.join(store.folder, "ziel_build.json")
        self.map_ratings = MC.Ratings(store.folder)        # eigene Wertungen im Map-Check
        self._applied: tuple = ("", "", False)
        SD.set_folder(store.folder)
        SD.reset()
        self._load_target()
        self.apply_profile()
        self.reload_log()
        self.apply_profile()                               # jetzt mit der Klasse aus dem Log

    # --- Build-Profil und Ziel-Build (Import)
    def _load_target(self) -> None:
        try:
            import json
            with open(self.target_path, encoding="utf-8") as f:
                b = json.load(f)
            if isinstance(b, dict) and b.get("specs"):
                self.target_build = b
        except (OSError, ValueError):
            self.target_build = None

    def _save_target(self) -> None:
        import json
        if self.target_build is None:
            try:
                os.remove(self.target_path)
            except OSError:
                pass
            return
        tmp = self.target_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.target_build, f, ensure_ascii=False)
        os.replace(tmp, self.target_path)

    def apply_profile(self) -> None:
        s = self.store.settings
        klass = s.get("klasse") or (self.log.state.char_class if self.log else "") or ""
        arch = s.get("spielweise") or (SW.for_class(klass)[0] if klass else "bow")
        pr = self.progress()
        ci = bool(pr and "Chaos Inoculation" in pr.allocated)
        self._applied = (klass, arch, ci)
        PR.apply(self.target_build, int(s.get("import_spec") or 0), arch, s.get("element") or "any", klass, ci)
        self._respec_cache = None

    def _profile_stale(self) -> bool:
        """Hat sich im Log etwas geändert, das die Bewertung betrifft (Klasse, Chaos Inoculation)?"""
        if not self.log:
            return False
        s = self.store.settings
        klass = s.get("klasse") or self.log.state.char_class or ""
        pr = self.progress()
        ci = bool(pr and "Chaos Inoculation" in pr.allocated)
        return (klass, ci) != (self._applied[0], self._applied[2])

    def set_style(self, klasse: str | None = None, spielweise: str | None = None, element: str | None = None) -> None:
        """Klasse und Spielweise wählen (Start-Assistent und Einstellungen)."""
        s = self.store.settings
        if klasse is not None:
            s["klasse"] = klasse if SD.class_of(klasse) else ""
        if spielweise is not None:
            s["spielweise"] = spielweise if spielweise in SW.ARCH else ""
        if element is not None:
            s["element"] = element if element in SW.ELEMENTS else "any"
        self.store.save_settings()
        self.apply_profile()
        self._reevaluate()

    def new_season(self) -> str:
        """Alles Alte ins Archiv und leer anfangen. Einstellungen, Tasten und Map-Wertungen bleiben."""
        name = self.store.archive()
        self.last_eval, self.history, self.notices, self.target_build = None, [], [], None
        s = self.store.settings
        s.update(gear_owner=None, klasse="", spielweise="", element="any", league="", import_spec=0,
                 tree_alias={}, eingerichtet=False)
        self.store.save_settings()
        self.store._fahrplan_status = None
        if self.log:                              # nur noch Neues aus dem Log zählt
            self.log.state = LogState()
            self.log.skip_to_end()
            self.save_progress(force=True)
        self.apply_profile()
        self.message = T("Neue Season: Die alten Daten liegen im Ordner archiv, {}.", name)
        return name


    def set_import_spec(self, i: int) -> None:
        if self.target_build and 0 <= i < len(self.target_build["specs"]):
            self.store.settings["import_spec"] = i
            self.store.save_settings()
            self.apply_profile()

    def _reevaluate(self) -> None:
        """Nach Profilwechsel das zuletzt bewertete Item neu bewerten."""
        if self.last_eval is not None and getattr(self.last_eval.item, "raw", None):
            try:
                self.evaluate_text(self.last_eval.item.raw)
            except Exception as e:  # noqa: BLE001
                self.log_error("Neu bewerten", e)

    def set_target(self, build: dict, info: str) -> None:
        self.target_build = build
        self._save_target()
        self.store.settings["import_spec"] = build.get("active", 0)
        self.store.save_settings()
        self.apply_profile()
        self._reevaluate()
        self.import_state = {"running": False, "error": "", "info": info}

    def clear_target(self) -> None:
        self.target_build = None
        self._save_target()
        self.apply_profile()
        self.import_state = {"running": False, "error": "", "info": T("Ziel-Baum entfernt")}

    def start_import(self, text: str) -> bool:
        """PoB-Code/-Link im Hintergrund laden (Download kann ein paar Sekunden dauern)."""
        if self.import_state.get("running"):
            return False
        import threading
        self.import_state = {"running": True, "error": "", "info": T("Lade Build …")}

        def work():
            try:
                self._import_result = {"ok": BI.import_text(text)}
            except BI.ImportError_ as e:
                self._import_result = {"error": str(e)}
            except Exception as e:  # noqa: BLE001
                self.log_error("Build-Import", e)
                self._import_result = {"error": T("Import fehlgeschlagen ({})", e.__class__.__name__)}

        threading.Thread(target=work, name="build-import", daemon=True).start()
        return True

    def _apply_import(self) -> bool:
        res, self._import_result = self._import_result, None
        if res is None:
            return False
        if "error" in res:
            self.import_state = {"running": False, "error": res["error"], "info": ""}
            return True
        b = res["ok"]
        n = len(b["specs"])
        self.set_target(b, T("Importiert: {} ({})", b['title'], T("1 Baum") if n == 1 else T("{} Bäume", n)))
        return True


    def import_planner_file(self, name: str) -> None:
        try:
            b = BI.read_planner_file(name)
        except BI.ImportError_ as e:
            self.import_state = {"running": False, "error": str(e), "info": ""}
            return
        self.set_target(b, T("Build-Planner-Datei geladen: {}", name))

    def export_planner_file(self) -> str:
        if not self.target_build:
            return T("Erst einen Ziel-Baum importieren")
        try:
            order, notes = [], {}
            rp = self.respec_plan()
            if not rp.get("need_import"):
                order = [x["id"] for x in rp.get("add", [])]
                for k, g in enumerate((g for g in rp.get("goals", []) if g.get("id") is not None), 1):
                    notes[g["id"]] = T("Schritt {}", k)
            path = BI.write_planner_file(self.target_build, PR.spec_index(), order=order, notes=notes)
        except OSError as e:
            self.log_error("Build-Planner speichern", e)
            return T("Speichern fehlgeschlagen: {}", e)
        return T("Gespeichert: {} – im Spiel: Passivbaum → Build Planner", os.path.basename(path))

    def export_planner_next(self) -> str:
        """Build-Planner-Datei nur mit deinem passenden Baum und den nächsten Schritten.

        Im Spiel zeichnet der Build Planner dann die blaue Linie genau zum nächsten Klick."""
        if not self.target_build:
            return T("Erst einen Ziel-Baum importieren")
        rp = self.respec_plan()
        if rp.get("need_import"):
            return T("Erst einen Ziel-Baum importieren")
        target = {i for ids in rp["target"].values() for i in ids}
        keep = set(rp["have"]) & target
        nxt: list[int] = []
        for g in rp.get("goals", []):
            nxt += g["nodes"]
            if len(nxt) >= 3:
                break
        if not nxt:
            return T("Keine offenen Schritte – dein Baum passt schon zum Ziel.")
        allowed = keep | set(nxt)
        b = copy.deepcopy(self.target_build)
        i = PR.spec_index()
        specs = b.get("specs", [])
        i = max(0, min(len(specs) - 1, i or 0))
        for key in ("main", "set1", "set2"):
            specs[i][key] = [n for n in specs[i][key] if n in allowed]
        b["title"] = T("{} – nächste Schritte", b.get('title') or T("Ziel-Build"))
        b["specs"] = [specs[i]]
        b["active"] = 0
        goal_of = {n: g for g in rp.get("goals", []) for n in g["nodes"]}
        notes = {}
        for k, n in enumerate(nxt, 1):
            g = goal_of.get(n)
            notes[n] = T("Schritt {} von {}", k, len(nxt)) + (T(": Weg zu {}", g['name']) if g and g.get("id") not in (None, n) else "")
        try:
            path = BI.write_planner_file(b, 0, order=nxt, notes=notes)
        except OSError as e:
            self.log_error("Build-Planner speichern", e)
            return T("Speichern fehlgeschlagen: {}", e)
        return (T("Gespeichert: {} mit den nächsten {} Punkten – im Spiel: P, oben links Build Planner, dann der "
                  "blauen Linie folgen", os.path.basename(path), len(nxt)))

    def reload_log(self) -> bool:
        """Client.txt (neu) suchen und öffnen – beim Start und wenn der Pfad in den Einstellungen geändert wird."""
        store = self.store
        self.log = None
        path = find_log(store.settings.get("log_path") or None)
        if path:
            saved = store.load_progress() or {}
            state = state_from_dict(saved["state"]) if saved.get("path") == path and saved.get("state") else None
            pos = saved.get("pos") if state is not None else None
            try:
                self.log = LogWatcher(path, state, pos)
                self.save_progress(force=True)
            except OSError:
                self.log = None
        self._check_gear_owner()
        if self.log:
            self._seen_level = (self.log.state.character, self.log.state.level)
            self.start_id_scan()
        return self.log is not None

    # --- Passivbaum: Knoten-IDs nachlesen (einmalig, im Hintergrund)
    def start_id_scan(self) -> bool:
        """Charaktere aus der Zeit vor dem Update kennen ihre Punkte nur mit Namen – einmal die ganze
        Client.txt nach den Knoten-IDs durchsuchen. Läuft im Hintergrund, Ergebnis holt poll_log ab."""
        if not self.log or self.scan_running:
            return False
        chars = self.log.state.chars
        if chars and all(pr.ids_scanned for pr in chars.values()):
            return False
        import threading
        path = self.log.path
        self.scan_running = True

        def work():
            try:
                self._scan = {"ok": scan_passive_ids(path)}
            except Exception as e:  # noqa: BLE001
                self._scan = {"error": e}

        threading.Thread(target=work, name="id-scan", daemon=True).start()
        return True

    def _apply_scan(self) -> bool:
        res, self._scan = self._scan, None
        if res is None:
            return False
        self.scan_running = False
        if "error" in res:
            self.log_error("Knoten-IDs nachlesen", res["error"])
            return False
        found = res["ok"]
        for name, pr in self.log.state.chars.items() if self.log else []:
            if not pr.ids_scanned:
                if name in found:
                    pr.alloc_ids = found[name]
                pr.ids_scanned = True
        self._respec_cache = None
        self.save_progress(force=True)
        return True

    def tree_ids(self) -> tuple[dict, str | None]:
        """Knoten-IDs deines Baums. Wurde der Charakter umbenannt, kennt das Log unter dem neuen
        Namen nur die Punkte seit der Umbenennung – dann den Baum des alten Namens dazunehmen."""
        pr = self.progress()
        ids = dict(pr.alloc_ids) if pr else {}
        st = self.log.state if self.log else None
        if not pr or not st or not st.character:
            return ids, None
        alias = (self.store.settings.get("tree_alias") or {}).get(st.character)
        if alias == "":                       # „Stimmt nicht“ gedrückt
            return ids, None
        src = alias if alias in st.chars and alias != st.character else self._guess_renamed_from(st, ids)
        if not src:
            return ids, None
        merged = dict(st.chars[src].alloc_ids)
        for k, v in ids.items():
            merged[k] = merged.get(k, 0) + v
            if merged[k] <= 0:
                merged.pop(k)
        return merged, src

    def _guess_renamed_from(self, st, ids: dict) -> str | None:
        """Ein Charakter mit hohem Level, von dem das Log kaum Punkte kennt, ist meist umbenannt.
        Dann den anderen Charakter nehmen, dessen Baum zum Level passt (eindeutig, sonst keinen)."""
        expected = max(self.level - 1, 1)
        have = len(PS.resolve_ids(ids)[0])
        if self.level < 20 or have >= expected * 0.5:
            return None
        cands = []
        for name, other in st.chars.items():
            if name in (st.character, "?"):
                continue
            n = len(PS.resolve_ids(other.alloc_ids)[0])
            if expected * 0.6 <= n <= expected + 40:
                cands.append((n, name))
        return cands[0][1] if len(cands) == 1 else None

    def set_tree_alias(self, source: str | None) -> None:
        """source=None: automatisch; "": nicht übernehmen; sonst Name des alten Charakters."""
        st = self.log.state if self.log else None
        if not st or not st.character:
            return
        al = dict(self.store.settings.get("tree_alias") or {})
        if source is None:
            al.pop(st.character, None)
        else:
            al[st.character] = source
        self.store.settings["tree_alias"] = al
        self.store.save_settings()
        self._respec_cache = None


    def respec_plan(self) -> dict:
        """Umskill-Plan von deinem Baum zum Ziel-Baum (importierter Build)."""
        spec = PR.target_spec()
        if spec is None:
            return {"need_import": True, "scan_running": self.scan_running, "log": bool(self.log)}
        vid = f"imp{PR.spec_index()}"
        ids, adopted = self.tree_ids()
        stamp = (self.target_build or {}).get("imported", "")
        key = (vid, stamp, adopted, tuple(sorted(ids.items())))
        if not (self._respec_cache and self._respec_cache[0] == key):
            have, other = PS.resolve_ids(ids)
            out = PS.plan_import(spec, have, vid=vid)
            out["tracked"] = bool(ids)
            out["other"] = other
            out["adopted"] = adopted
            out["character"] = self.log.state.character if self.log else None
            self._respec_cache = (key, out)
        out = self._respec_cache[1]
        per = PS.refund_gold(self.level)
        rem = out.get("remove", []) + out.get("remove_last", [])
        gold = int(sum(per * (0.5 if x.get("kind") == T("Attribut") else 1) for x in rem))
        return {**out, "scan_running": self.scan_running, "log": bool(self.log), "level": self.level,
                "gold": {"per_point": per, "total": gold}}

    # --- Level
    @property
    def level(self) -> int:
        if self.log and self.log.state.level:
            return self.log.state.level
        return int(self.store.settings.get("manual_level") or 1)

    @property
    def level_source(self) -> str:
        if self.log and self.log.state.level and not self.log.state.character:
            return T("neuer Charakter – Name kommt mit dem ersten Level-Up")
        if self.log and self.log.state.level:
            who = self.log.state.character or ""
            return f"{who} ({self.log.state.char_class})" if who else T("aus dem Log")
        if self.log:
            return T("Log gefunden, noch kein Level-Up gelesen")
        return T("manuell (Client.txt nicht gefunden)")

    def set_manual_level(self, lvl: int) -> None:
        self.store.settings["manual_level"] = max(1, min(100, int(lvl)))
        self.store.save_settings()

    def poll_log(self) -> bool:
        changed = bool(self.log and self.log.poll())
        if self._scan is not None:
            changed = self._apply_scan() or changed
        if changed and self.log:
            self.save_progress()
            self._check_gear_owner()
            self._check_level_up()
            self._check_deaths()
            if self._profile_stale():
                self.apply_profile()
        if self._import_result is not None:            # Build-Import läuft auch ohne Client.txt
            changed = self._apply_import() or changed
        return changed

    # --- Hinweise
    def _check_level_up(self) -> None:
        st = self.log.state
        cur = (st.character, st.level)
        prev = self._seen_level
        self._seen_level = cur
        if not prev or not cur[1] or not prev[1] or cur[1] <= prev[1]:
            return
        if prev[0] is not None and cur[0] != prev[0]:
            return                       # anderer Charakter, kein echtes Level-Up
        new = M.between(prev[1], cur[1])
        if new:
            self.notices = [n for n in self.notices if n not in new] + new
            self.notice_new = True

    def _check_deaths(self) -> None:
        """Dreimal im selben Gebiet gestorben: der Reihe nach sagen, woran es meist liegt."""
        pr = self.progress()
        log = pr.death_log if pr else []
        seen, self._seen_deaths = self._seen_deaths, (self.log.state.character, log[-1] if log else None, pr.deaths if pr else 0)
        if not log or seen is None or seen[0] != self._seen_deaths[0] or seen[2] >= self._seen_deaths[2]:
            return
        zone = log[-1][1]
        if len(log) < 3 or any(x[1] != zone for x in log[-3:]):
            return
        net = self.char_stats()["res_net"]
        goal = B.res_goal(self.level)
        de = {"fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz")}
        low = [de[e] for e in de if net[e] < goal] if self.store.equipped else []
        note = (T("Dreimal gestorben in {}. Prüf der Reihe nach: Waffe älter als 8 bis 10 Level? ", zone)
                + (T("{}-Resistenz unter {} %? ", T(" und ").join(low), goal) if low else T("Alle Resistenzen im Ziel? "))
                + T("Bessere Life Flask beim Händler? Sonst zwei Level in einem leichteren Gebiet holen."))
        self.notices = [n for n in self.notices if not n.startswith(anfang(T("Dreimal gestorben in {}. Prüf der Reihe nach: Waffe älter als 8 bis 10 Level? ")))] + [note]
        self.notice_new = True


    def ack_notices(self) -> None:
        self.notices = []

    def _check_gear_owner(self) -> None:
        """Gespeichertes Gear gehört immer zum aktuellen Charakter. Bei einem Wechsel wird das alte
        weggesichert und – falls vorhanden – das des anderen Charakters geladen."""
        if not self.log:
            return
        st = self.log.state
        current = st.character or ("?" if st.level == 1 else None)
        if current is None:
            return
        s = self.store.settings
        owner = s.get("gear_owner")
        if owner == current:
            return
        if owner is None or owner == "?":
            s["gear_owner"] = current          # Gear übernehmen (erster Start bzw. Name jetzt bekannt)
            self.store.save_settings()
            return
        known = self.store.switch_gear(owner, current)
        s["gear_owner"] = current
        self.store.save_settings()
        self.last_eval = None
        self.history = []
        if current == "?":
            self.message = T("Neuer Charakter erkannt – speichere dein Gear neu (Strg+Alt+D)")
        elif known:
            self.message = T("Charakter {}: dessen gespeichertes Gear geladen", current)
        else:
            self.message = T("Neuer Charakter {} – speichere dein Gear neu (Strg+Alt+D)", current)

    def save_progress(self, force: bool = False) -> None:
        if not self.log:
            return
        now = time.time()
        if not force and now - self._last_save < 5:
            return
        self._last_save = now
        try:
            self.store.save_progress({"path": self.log.path, "pos": self.log.pos,
                                      "state": state_to_dict(self.log.state)})
        except OSError:
            pass

    def progress(self) -> CharProgress | None:
        if not self.log:
            return None
        st = self.log.state
        if not st.character and "?" not in st.chars:
            return None
        return st.progress()

    def quest_bonus_totals(self) -> dict:
        """Resistenzen aus dauerhaften Quest-Belohnungen (laut Log)."""
        pr = self.progress()
        out: dict[str, float] = {}
        if not pr:
            return out
        for b in pr.bonuses:
            m = _RES_BONUS.match(b)
            if m:
                k = f"res_{m.group(2).lower()}"
                out[k] = out.get(k, 0.0) + float(m.group(1))
        return out

    def quest_totals_all(self) -> dict:
        """Alle Werte aus Quest-Belohnungen: Resistenzen, Leben, Spirit, Attribute."""
        out = dict(self.quest_bonus_totals())
        pr = self.progress()
        for b in (pr.bonuses if pr else []):
            m = _FLAT_BONUS.match(b)
            if m:
                k = _FLAT_KEY[m.group(2)]
                out[k] = out.get(k, 0.0) + float(m.group(1))
        return out

    # --- Übersicht wie die Seitenleiste von Path of Building
    def char_stats(self) -> dict:
        tot = dict(gear_totals(self.store.equipped))
        for k, v in self.quest_totals_all().items():
            tot[k] = tot.get(k, 0.0) + v
        return {
            "life": tot.get("life", 0.0), "spirit": tot.get("spirit", 0.0), "move": tot.get("move", 0.0),
            "evasion": tot.get("def_evasion", 0.0), "es": tot.get("def_es", 0.0),
            "armour": tot.get("def_armour", 0.0),
            "res": {e: tot.get(f"res_{e}", 0.0) for e in ("fire", "cold", "lightning", "chaos")},
            "res_net": {e: tot.get(f"res_{e}", 0.0) - (self.res_penalty() if e != "chaos" else 0)
                        for e in ("fire", "cold", "lightning", "chaos")},
            "res_goal": B.res_goal(self.level), "res_penalty": self.res_penalty(),
            "attr": {a: tot.get(a, 0.0) for a in ("str", "dex", "int")},
            "res_target": B.res_target(self.level),
            "chaos_target": 30 if self.level >= B.MAPS_LEVEL else 0,
            "boots_saved": "boots" in self.store.equipped,
        }

    def act(self) -> int:
        """Weitester erreichter Akt laut Log (99 = Endgame); ohne Log nach Level geschätzt."""
        pr = self.progress()
        best = 0
        for z in (pr.zones if pr else []):
            if C.is_endgame(z):
                return ENDGAME_ACT
            best = max(best, C.locate(z, None)[0] or 0)
        if best:
            return best
        for lvl, a in ((15, 1), (31, 2), (45, 3), (53, 4), (60, 5), (64, 6)):
            if self.level <= lvl:
                return a if self.level > 1 else 0
        return ENDGAME_ACT

    def res_penalty(self) -> int:
        """Resistenz-Abzug: nach Akt, wenn das Log ihn kennt, sonst nach Level."""
        if not self.progress():
            return B.res_penalty(self.level)
        a = self.act()
        return 60 if a >= 7 else 10 * max(a - 1, 0)

    def plan_context(self) -> dict:
        """Spielstand für den Fahrplan."""
        pr = self.progress()
        a = self.act()
        st = self.log.state if self.log else None
        bonuses = pr.bonuses if pr else []
        spirit = sum(1 for b in bonuses if b.startswith("+30 to [Spirit"))
        names = [x["name"] for x in C.checklist() if _reward_done(x["name"], bonuses, spirit)]
        runs = (self.log.state.maps.runs + [r for r in [self.log.state.maps.cur] if r]) if self.log else []
        return {"act": a, "log_level": (st.level if st else 0) or 0, "endgame": a >= ENDGAME_ACT, "zones": {z.lower() for z in (pr.zones if pr else [])}, "rewards": names,
                "ascended": bool(SD.ascendancy(self.log.state.char_class)) if self.log else False,
                "maps": len(runs), "tier": max((r.tier or 0 for r in runs), default=0)}

    def campaign_checklist(self) -> list[dict]:
        """Dauerhafte Boni der Kampagne: erledigt laut Log oder von Hand abgehakt."""
        ctx = self.plan_context()
        st = getattr(self.store, "_fahrplan_status", None)
        done = st.done if st else set()
        return [{**x, "done": x["name"] in ctx["rewards"] or x["id"] in done, "auto": x["name"] in ctx["rewards"],
                 "seen": x["zone_id"].lower() in ctx["zones"]} for x in C.checklist()]

    # --- XP
    def xp_status(self) -> tuple[float, int, str] | None:
        """(XP-Anteil, Level über(+)/unter(−) dem Gebiet, Hinweis) – None in Stadt/Versteck oder ohne Daten."""
        st = self.log.state if self.log else None
        if not st or not st.level or not st.area_level or C.is_safe(st.zone_id):
            return None
        mult = xp_multiplier(st.level, st.area_level)
        diff = st.level - st.area_level
        if diff > 0 and mult < 0.9:
            return mult, diff, (T("XP nur {}: du bist {} Level über dem Gebiet – weitergehen", prozent(round(mult * 100)), diff))
        if diff < -2:
            txt = T("Gebiet ist {} Level über dir – gefährlich", -diff)
            if mult < 0.9:
                txt += T(", XP nur {}", prozent(round(mult * 100)))
            return mult, diff, txt
        return None

    # --- Lauf-Statistik
    def run_stats(self) -> dict | None:
        pr = self.progress()
        if not pr:
            return None
        acts = sorted(pr.act_start.items())
        rows = []
        for i, (act, start) in enumerate(acts):
            end = acts[i + 1][1] if i + 1 < len(acts) else pr.active_s
            label = "Endgame" if act >= 99 else T("Akt {}", act)
            rows.append(ActTime(label, max(0.0, end - start), pr.deaths_by_act.get(act, 0), i + 1 == len(acts)))
        hours = pr.active_s / 3600
        lvl = self.level
        return {
            "char": self.log.state.character or T("neuer Charakter"), "active_s": pr.active_s, "level": lvl,
            "lvl_per_h": (lvl - 1) / hours if hours >= 0.1 else None, "deaths": pr.deaths, "acts": rows,
            "death_log": list(pr.death_log),
        }

    # --- Gear-Übersicht
    def gear_overview(self) -> tuple[list[GearRow], list[str]]:
        level = self.level
        rows: list[GearRow] = []
        for slot in PR.gear_slots():
            it = self.store.equipped.get(slot)
            bc = build_check(it, level) if it else None
            rows.append(GearRow(slot, _SLOT_NAMES[slot], it, bc))
        scored = []
        for r in rows:
            if r.check is not None and r.check.total:
                ratio = r.check.hits / r.check.total
                if r.check.missing_must or ratio < 1:
                    # Bewegungstempo und die Waffe zuerst
                    prio = {"boots": 0, "bow": 1, "weapon": 1}.get(r.slot, 2)
                    scored.append((0 if r.check.missing_must else 1, prio, ratio, r))
        scored.sort(key=lambda x: (x[0], x[1], x[2]))
        weakest = []
        for _m, _p, _r, r in scored[:3]:
            r.weak = True
            missing = [t.split(" (")[0] for ok, t in r.check.checks if ok is False]
            weakest.append(f"{r.label}: " + (", ".join(missing[:2]) if missing else "schwach"))
        return rows, weakest

    # --- Aktionen
    def res_totals(self) -> dict:
        """Resistenzen aus gespeichertem Gear plus Quest-Belohnungen."""
        tot = {k: v for k, v in gear_totals(self.store.equipped).items() if k.startswith("res_")}
        for k, v in self.quest_bonus_totals().items():
            tot[k] = tot.get(k, 0.0) + v
        return tot

    def log_error(self, what: str, exc: BaseException) -> None:
        """Fehler in daten/fehler.log schreiben, ohne den Helfer anzuhalten."""
        import datetime
        import traceback
        try:
            with open(os.path.join(self.store.folder, "fehler.log"), "a", encoding="utf-8") as f:
                f.write(f"\n--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} {what}\n")
                f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        except OSError:
            pass

    def evaluate_text(self, text: str) -> Evaluation | None:
        try:
            item = parse_item(text)
        except ParseError as e:
            self.message = str(e) + ("" if EF.GERMAN in str(e) else T(". Halte den Mauszeiger über ein Item."))
            return None
        level = self.level
        totals = self.res_totals()
        if X.is_special(item):
            ev = X.evaluate_special(item, level, totals)
        else:
            ev = evaluate(item, self.store.equipped, level, self.quest_bonus_totals())
            ev.match = build_check(item, level)
            if item.slot == "charm":
                ev.verdict, ev.tips = X.charm_tips(item)
                ev.headline = {"upgrade": T("Passt zum Build"), "sidegrade": T("Nur für bestimmte Bosse"),
                               "worse": T("Eher nicht")}[ev.verdict]
            keep = X.keep_tip(item, ev, totals, level)
            if keep:
                ev.tips.append(keep)
            ev.craft = CR.analyze(item, level, totals)
        if ev.verdict == "unsuitable" and item.slot is not None:
            ev.craft = ev.match = None         # Waffe einer anderen Spielweise: nur Hinweis und Preis
        if item.slot is None and not X.is_special(item):
            # Währung, Omen, Essenzen, Fragmente, Tablets, Relikte …: kein Ausrüstungsteil, hier zählt nur der Marktwert
            ev.verdict, ev.headline, ev.pros, ev.cons, ev.warnings, ev.craft = (
                "info", "", [], [], [], None)
        self.last_eval = ev
        self.history = [h for h in self.history if h.item.raw != item.raw]
        self.history.insert(0, ev)
        del self.history[8:]
        self.message = ""
        return ev

    def best_in_history(self) -> set[int]:
        """ids der Bewertungen, die je Slot im Verlauf vorne liegen (nur bei mehreren gleichen Slots)."""
        best: dict[str, Evaluation] = {}
        count: dict[str, int] = {}
        for h in self.history:
            if not h.slot or h.score_new <= 0:
                continue
            key = "ring" if h.slot.startswith("ring") else h.slot
            count[key] = count.get(key, 0) + 1
            if key not in best or h.score_new > best[key].score_new:
                best[key] = h
        return {id(e) for k, e in best.items() if count[k] > 1}

    def save_text(self, text: str) -> str:
        try:
            item = parse_item(text)
        except ParseError as e:
            self.message = str(e)
            return self.message
        slot = item.slot
        if slot in ("bow", "quiver", "weapon", "offhand") and item.item_class.lower() not in B.GEAR_CLASSES:
            self.message = T("{} passt nicht zu deiner Spielweise ({}). Ändern kannst du sie im Reiter Gear.", item.item_class, PR.name())
            return self.message
        if slot is None or slot in ("jewel", "charm"):
            self.message = T("{} wird nicht als getragenes Gear gespeichert", item.item_class or 'Item')
            return self.message
        eq = self.store.equipped
        if slot == "ring":
            for s in ("ring1", "ring2"):
                if s in eq and eq[s].raw == item.raw:
                    self.message = T("{} ist schon gespeichert", SLOT_NAMES[s])
                    return self.message
            slot, _old = ring_target(eq, self.level, self.quest_bonus_totals())
        self.store.put(slot, item)
        self.message = T("Gespeichert als {}: {}", SLOT_NAMES[slot], item.title)
        return self.message

    def clear_slot(self, slot: str) -> None:
        self.store.remove(slot)

    def next_upgrades(self, n: int = 4):
        return suggestions(self.store.equipped, self.level, self.quest_bonus_totals())[:n]

    def phase(self) -> dict:
        return B.phase_for(self.level)

    # --- Passivbaum
    def tree_status(self) -> TreeStatus:
        v = P.variant_for(self.level)
        pr = self.progress()
        have = set(pr.allocated) if pr else set()
        tracked = bool(pr and pr.allocated)
        nodes = [TreeNode(n, t, n in have) for n, t in v["notables"]]
        nxt = [x for x in nodes if not x.done][:3] if tracked else []
        asc_done = [a for a, _w in P.ASCENDANCY if a in have]
        asc_next = None
        for a, where in P.ASCENDANCY[: v["asc"]]:
            if a not in have:
                asc_next = (a, where)
                break
        ts = TreeStatus(v, nodes, nxt, asc_done, asc_next, tracked)
        if pr and self.log and self.log.state.level:
            ts.points_have = (self.log.state.level - 1) + pr.passive_points
            ts.weapon_have = pr.weapon_points
        return ts

    # --- Kampagne
    def boss_status(self, ahead: int = 4) -> BossStatus:
        st = self.log.state if self.log else None
        if not st or not (st.zone_id or st.zone_name):
            return BossStatus(None, None, None, note=T("Gebiet unbekannt – wird aus der Client.txt gelesen, sobald du ein Gebiet betrittst"))
        pr = self.progress()
        visited_list = pr.zones if pr else []
        act, idx = C.locate(st.zone_id, st.zone_name)
        bs = BossStatus(act, st.zone_name or st.zone_id, st.area_level)
        bs.res, bs.res_target = self.res_totals(), B.res_target(self.level)
        if st.area_level and st.level and not C.is_safe(st.zone_id) \
                and not C.is_endgame(st.zone_id) and st.level < st.area_level - 2:
            bs.level_warning = (T("Du bist {} Level unter dem Gebiet (Gebiet {}, du {})", st.area_level - st.level, st.area_level, st.level))
        endgame = C.is_endgame(st.zone_id) or any(C.is_endgame(z) for z in visited_list)
        if endgame:
            bs.note = T("Endgame – hier gibt es keine Kampagnen-Bosse mehr")
            return bs
        if C.is_safe(st.zone_id) or idx is None:
            # in der Stadt/im Versteck: am weitesten erreichtes Kampagnengebiet nehmen
            for z in reversed(visited_list):
                a, i = C.locate(z, None)
                if a and i is not None and (act is None or a >= act):
                    act, idx = a, i
                    bs.act = a
                    bs.note = T("In Stadt/Versteck – zuletzt: {}", C.ACTS[a][i][1])
                    break
        if act is None:
            return bs
        zones = C.ACTS.get(act)
        if not zones:
            bs.note = T("Akt {} kenne ich noch nicht", act)
            return bs
        visited = set(z.lower() for z in visited_list)
        bonuses = pr.bonuses if pr else []
        spirit_got = sum(1 for b in bonuses if b.startswith("+30 to [Spirit"))
        start = idx if idx is not None else 0
        # Gebiete ab dem aktuellen, plus noch offene Bonus-Bosse aus früheren Gebieten dieses Akts
        shown = 0
        for i, (zid, name, lvl, bosses) in enumerate(zones):
            current = idx is not None and i == idx
            if i < start:
                open_bonus = [b for b in bosses if b[1] == "bonus" and not _reward_done(b[0], bonuses, spirit_got)]
                if not open_bonus or zid.lower() not in visited:
                    continue
                items = [(b[0], b[1], b[2] + T(" – noch offen"), False) for b in open_bonus]
                bs.zones.append(BossZone(zid, name, lvl, items, False, True))
                continue
            if not bosses and not current:
                continue
            if shown >= ahead and not current:
                break
            items = [(b[0], b[1], self._boss_hint(b[0], b[2], bs), _reward_done(b[0], bonuses, spirit_got))
                     for b in bosses]
            bs.zones.append(BossZone(zid, name, lvl, items, current, zid.lower() in visited))
            shown += 1
        if act == 1 and not bs.note:
            bs.note = C.ACT1_TIP
        return bs

    @staticmethod
    def _boss_hint(name: str, hint: str, bs: BossStatus) -> str:
        el = C.BOSS_ELEMENT.get(name)
        if not el or not bs.res and not hint:
            return hint
        de = {"fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz")}[el]
        have = int(bs.res.get(f"res_{el}", 0))
        extra = T("deine {}res: {} %", de, have) + (T(" – zu wenig!") if have < bs.res_target else "")
        return f"{hint} · {extra}" if hint else extra

    def map_report(self) -> dict | None:
        """Map-Check zum zuletzt geprüften Item, falls es ein Waystone ist."""
        ev = self.last_eval
        if ev is None or not MC.is_waystone(ev.item):
            return None
        rep = MC.check(ev.item, self.map_ratings).to_dict()
        rep["rarity"] = (ev.item.rarity or "normal").lower()
        return rep

    def vendor_regex(self) -> str:
        return RX.vendor(PR.arch(), self.level)


def _reward_done(name: str, bonuses: list[str], spirit_got: int) -> bool:
    if name in C.REWARD_LOG:
        want = C.REWARD_LOG[name]
        return any(b == want or ("[Spirit" in want and b.startswith(want.split("|")[0])) for b in bonuses)
    if name in C.SPIRIT_REWARDS:
        return spirit_got > C.SPIRIT_REWARDS.index(name)
    return False
