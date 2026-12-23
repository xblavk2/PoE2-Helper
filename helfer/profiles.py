"""Spielweise und Ziel-Build: passt die Bewertung an Klasse, Waffe und Element an.

Alle anderen Module lesen ihre Werte zur Laufzeit aus basis (B) und plan (P), deshalb setzt apply() sie dort um.
Der Ziel-Baum kommt aus einem Import (Path-of-Building-Code, Link oder Build-Planner-Datei).
"""
from __future__ import annotations

from . import basis as B
from . import plan as P
from . import spieldaten as SD
from . import spielweisen as SW
from .sprache import T


_state = {"target": None, "spec": 0, "arch": "bow", "element": "any", "klass": "", "ci": False}
_saved: dict[tuple[object, str], object] = {}


def _set(mod, attr: str, value) -> None:
    key = (mod, attr)
    if key not in _saved:
        _saved[key] = getattr(mod, attr)
    setattr(mod, attr, value)


def _restore() -> None:
    for (mod, attr), v in _saved.items():
        setattr(mod, attr, v)


def name() -> str:
    el = _state["element"]
    return arch()["name"] + (f", {SW.ELEMENTS[el]}" if el != "any" else "")


def arch() -> dict:
    return SW.ARCH[_state["arch"]]


def arch_id() -> str:
    return _state["arch"]


def element() -> str:
    return _state["element"]


def klass() -> str:
    """Klasse oder Aufstieg (aus dem Log oder dem Start-Assistenten); leer, wenn noch unbekannt."""
    return _state["klass"]


def ascendancy() -> str:
    """Aufstieg des Ziel-Builds, leer ohne Ziel."""
    return str((_state["target"] or {}).get("ascendancy") or "")


def gear_slots() -> list[str]:
    a = arch()
    return [a["main"], *([a["off"]] if a["off"] else []), "helmet", "body", "gloves", "boots", "amulet", "ring1", "ring2", "belt",
            "life_flask", "mana_flask"]


def start_node() -> str:
    """Startpunkt im Passivbaum: Klasse des importierten Builds, sonst die eigene."""
    t = _state["target"]
    c = (SD.class_of((t or {}).get("ascendancy")) or SD.class_of((t or {}).get("class")) or SD.class_of(klass()))
    return c["start"][1] if c and c.get("start") else "ranger596"


def target() -> dict | None:
    return _state["target"]


def spec_index() -> int:
    t = _state["target"]
    if not t:
        return 0
    return max(0, min(len(t["specs"]) - 1, _state["spec"]))


def target_spec() -> dict | None:
    t = _state["target"]
    return t["specs"][spec_index()] if t else None


def _tree_variant() -> dict:
    """Ziel-Baum: Notables nach Weglänge vom Start."""
    spec = target_spec()
    if not spec:
        return {"name": T("Ziel-Baum importieren"), "from": 1, "to": 100, "points": (0, 0, 0), "asc": 4,
                "notables": []}
    from . import passives as PS                    # spät importieren (passives nutzt plan)
    nodes, _adj, _by_sid, _st = PS._data()
    target_all = set(spec["main"]) | set(spec["set1"]) | set(spec["set2"])
    dist = PS._distance_rank(target_all)
    rows = []
    for key, t in (("main", "H"), ("set1", "1"), ("set2", "2")):
        for i in spec[key]:
            if i in nodes and nodes[i]["kind"] in (1, 2):
                rows.append((t != "H", dist.get(i, 999), nodes[i]["name"], t))
    rows.sort()
    return {"name": spec["title"], "from": 1, "to": 100,
            "points": (len(spec["main"]), len(spec["set1"]), len(spec["set2"])), "asc": 4,
            "notables": [(n, t) for _a, _d, n, t in rows]}


def _free_gems(build: dict | None) -> tuple[dict, dict]:
    """Gems aus dem importierten Build: Name -> Rolle bzw. zu welchem Skill der Support gehört."""
    skills, supports = {}, {}
    for g in (build or {}).get("skills", []):
        act = [x["name"] for x in g["gems"] if not x["support"]]
        for a in act:
            skills.setdefault(a, (T("Skill aus deinem Ziel-Build"), 1, 100))
        for x in g["gems"]:
            if x["support"]:
                old = supports.get(x["name"])
                now = ", ".join(act) or T("Ziel-Build")
                supports[x["name"]] = f"{old}, {now}" if old and now not in old else now
    return skills, supports


def _apply(build: dict | None) -> None:
    a, el = arch(), _state["element"]
    defs = SW.defences(_state["klass"])
    _set(B, "BUILD_NAME", T("deiner Spielweise ({})", a['name']))
    _set(B, "WRONG_ITEM", T("Gehört nicht zu deiner Spielweise"))
    _set(B, "MODEL", SW.model(_state["arch"], el))
    _set(B, "LEVEL_KINDS", SW.level_kinds(a, el))
    _set(B, "GEAR_CLASSES", set(a["weapons"]) | set(a["offhands"]))
    w = SW.weights(a, el, defs, _saved.get((B, "WEIGHTS"), B.WEIGHTS))
    if _state["ci"]:                     # Chaos Inoculation: immer 1 Leben, immun gegen Chaos
        w.update(life=(0, 0), life_pct=(0, 0), life_regen=(0, 0), life_kill=(0, 0), res_chaos=(0, 0), def_es=(.18, .2),
                 es_flat=(.18, .2))
    _set(B, "WEIGHTS", w)
    _set(B, "BOW_DPS_WEIGHT", SW.element_weights(a, el))
    attack = a["kind"] == "attack"
    minion = a["kind"] == "minion"
    ignore = ({"spell_inc", "spell_more", "spell_phys_inc", "cast_speed", "crit_spell"} if attack else
              {"atk_lightning", "atk_cold", "atk_physical", "atk_fire", "atk_chaos", "atk_speed", "extra_arrow", "bow_dmg",
               "proj_speed", "accuracy", "mana_hit", "phys_inc", "crit_inc"})
    if not minion:
        ignore |= {"minion_inc", "minion_life", "spirit_pct"}
    else:
        ignore |= {"spell_inc", "spell_more", "spell_phys_inc", "cast_speed", "crit_spell", "crit_dmg", "extra_dmg", "ele_inc", "fire_inc",
                   "cold_inc", "lightning_inc", "chaos_inc", "proj_dmg"}
    if a["main"] != "bow":
        ignore |= {"bow_dmg", "extra_arrow"}
    _set(B, "IGNORE_STATS", ignore)
    dmg = _saved.get((B, "DAMAGE_STATS"), B.DAMAGE_STATS) | {"spell_inc", "spell_more", "spell_phys_inc", "cast_speed", "minion_inc", "extra_dmg",
                                                            "fire_inc", "chaos_inc"}
    _set(B, "DAMAGE_STATS", dmg)
    labels = dict(_saved.get((B, "LABELS"), B.LABELS))
    labels["proj_lvl"] = T("Level für deine Skills")
    _set(B, "LABELS", labels)
    _set(B, "PHASES", [{"from": lo, "to": hi, "name": n, "tips": t} for lo, hi, n, t in FREE_PHASES])
    camp, maps = SW.wants(a, defs)
    if _state["ci"]:
        camp, maps = ({k: [x for x in v if x[0] != "life"] for k, v in d.items()} for d in (camp, maps))
    _set(P, "SLOT_WANTS", camp)
    _set(P, "SLOT_WANTS_MAPS", maps)
    skills, supports = _free_gems(build)
    _set(P, "SKILL_GEMS", skills)
    _set(P, "SUPPORT_GEMS", supports)
    _set(P, "UNCUT_ADVICE", FREE_UNCUT)
    _set(P, "CHARM_ADVICE", FREE_CHARMS)
    _set(P, "VARIANTS", [_tree_variant()])
    _set(P, "ASCENDANCY", _free_asc(build))


FREE_PHASES = [
    (1, 15, T("Akt 1"), [T("Steck jeden besseren Uncut Skill Gem zuerst in deinen Hauptskill."),
                      T("Bei jedem Level-up kurz die Händler ansehen: Sie haben dann neue Ware.")]),
    (16, 31, T("Akt 2"), [T("Hol dir hier die ersten Aufstiegspunkte (Trial of the Sekhemas)."),
                       T("Ab jetzt zieht das Spiel pro Akt 10 % Resistenz ab.")]),
    (32, 45, T("Akt 3"), [T("Setz den ersten Lesser Jeweller's Orb auf deinen Hauptskill."),
                       T("Zweite Aufstiegsprüfung: The Temple of Chaos.")]),
    (46, 53, T("Akt 4"), [T("Die Reihenfolge der Inseln ist frei."), T("Verteidigung wird jetzt wichtiger: Leben und Resistenzen.")]),
    (54, 60, T("Akt 5"), [T("Feuer- und Blitzresistenz vor Lumerius hochziehen.")]),
    (61, 64, T("Akt 6"), [T("Vor Oriana und The Beast alle drei Resistenzen auf 75 % bringen.")]),
    (65, 100, "Maps", [T("Ab hier kostet ein Tod 10 % der Erfahrung eines Levels."),
                       T("Erst das Tier erhöhen, wenn du die Maps ohne Tod schaffst.")]),
]
FREE_UNCUT = {
    "skill": [T("Zuerst deinen Hauptskill auf diese Stufe heben (Rechtsklick auf den Gem)."),
              T("Hat er schon diese Stufe, den nächsten Skill nehmen, den du oft benutzt.")],
    "support": [T("In den Hauptskill. Das Spiel schlägt im Fenster passende Supports vor."),
                T("Text lesen: Manche Supports machen einen Skill auch schwächer.")],
    "spirit": [T("Daraus wird ein dauerhafter Buff, eine Aura oder ein Diener. Das kostet Spirit."),
               T("Nach dem Einsetzen einmal einschalten, sonst wirkt er nicht.")],
}
FREE_CHARMS = {
    "Thawing Charm": T("schützt automatisch vor dem Einfrieren, für fast jeden sinnvoll"),
    "Staunching Charm": T("stoppt Blutungen"),
    "Antidote Charm": T("hilft gegen Gift"),
    "Sapphire Charm": T("hilft gegen Kälte-Bosse (Count Geonor)"),
    "Ruby Charm": T("hilft gegen Feuer-Bosse"),
    "Topaz Charm": T("hilft gegen Blitz-Bosse"),
}
_TRIALS = [T("1. Prüfung (Akt 2: Trial of the Sekhemas)"), T("2. Prüfung (Akt 3: The Temple of Chaos)"),
           T("3. Prüfung (Endgame)"), T("4. Prüfung (Endgame)")]


def _free_asc(build: dict | None) -> list[tuple[str, str]]:
    spec = target_spec() if build else None
    names = (spec or {}).get("asc", [])[:4]
    return [(n, _TRIALS[i]) for i, n in enumerate(names)]


def apply(build: dict | None = None, spec: int = 0, arch_: str = "bow", element_: str = "any", klass_: str = "",
          ci: bool = False) -> None:
    """build = importierter Ziel-Build (oder None), ci = Chaos Inoculation ist verteilt."""
    _restore()
    _state.update(target=build, spec=spec, arch=arch_ if arch_ in SW.ARCH else "bow",
                  element=element_ if element_ in SW.ELEMENTS else "any", klass=klass_ or "", ci=ci)
    _apply(build)
