"""Vorgaben zum Ziel-Build. Alle Werte setzt profiles.apply() nach Spielweise und importiertem Build."""
from __future__ import annotations

TREE_LABEL = {"H": "", "1": "1", "2": "2"}         # Waffenset, leer = Hauptbaum
ASCENDANCY: list[tuple[str, str]] = []        # (Knoten, wo es die Punkte gibt)
VARIANTS: list[dict] = [{"name": "", "from": 1, "to": 100, "points": (0, 0, 0), "asc": 4, "notables": []}]
SLOT_WANTS: dict[str, list] = {}              # Slot -> [(Wert, Text, Pflicht?)] in der Kampagne
SLOT_WANTS_MAPS: dict[str, list] = {}         # dasselbe ab den Maps
SKILL_GEMS: dict[str, tuple] = {}             # Name -> (Rolle, ab Level, bis Level)
SUPPORT_GEMS: dict[str, str] = {}             # Name -> zu welchem Skill
UNCUT_ADVICE: dict[str, list[str]] = {}
CHARM_ADVICE: dict[str, str] = {}


def variant_for(level: int) -> dict:
    for v in VARIANTS:
        if v["from"] <= level <= v["to"]:
            return v
    return VARIANTS[-1]
