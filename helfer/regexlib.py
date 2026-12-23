"""Suchtexte für Truhe und Händler (wie poe2.re): ein Klick kopiert, im Spiel Strg+F und Strg+V.

PoE2 versteht in den Suchfeldern reguläre Ausdrücke wie PoE1: Text in Anführungszeichen, „|“ für oder,
„!“ am Anfang für „ohne“. Mehrere Blöcke in Anführungszeichen müssen alle passen.
"""
from __future__ import annotations

from . import mapcheck as MC
from .sprache import T


def vendor(arch: dict, level: int) -> str:
    """Händler-Suche für jede Spielweise: Tempo, Leben, Resistenz und die Schadenswerte des Builds."""
    dmg = {"attack": "to.att|increased phys|attack sp", "spell": "spell dam|cast sp", "minion": "minion|increased spirit"}[arch["kind"]]
    life = "[2-9]\\d to.*life" if level < 25 else "[5-9]\\d to.*life|1\\d\\d to.*life"
    res = "[1-4]\\d% to.*res" if level < 25 else "[2-4]\\d% to.*res"
    return f'"movem|{life}|{res}|level of all|{dmg}"'


def presets(vendor: str, ratings: MC.Ratings) -> list[dict]:
    out = []
    way = MC.stash_regex(ratings)
    out.append({"id": "way_safe", "title": T("Waystones ohne deine tödlichen Mods"),
                "text": way, "where": T("Truhe"),
                "why": T("Blendet Waystones mit Mods aus, die du im Map-Check als tödlich markiert hast.")
                       if way else T("Markiere im Map-Check (Strg+D auf einen Waystone) Mods als tödlich – dann steht hier der "
                                     "passende Suchtext.")})
    out.append({"id": "way_high", "title": T("Waystones ab Tier 14"), "text": '"tier 1[4-9]"', "where": T("Truhe"),
                "why": T("Findet die Waystones für deine nächsten Maps.")})
    out.append({"id": "way_loot", "title": T("Waystones mit viel Seltenheit (ab +50 %)"),
                "text": '"rarity: \\+([5-9]\\d|\\d{3})%"', "where": T("Truhe"),
                "why": T("Seltenheit bringt mehr Rares und Uniques – diese zuerst laufen.")})
    out.append({"id": "uniques", "title": T("Alle Uniques"), "text": '"rarity: unique"', "where": T("Truhe"),
                "why": T("Zum schnellen Durchsehen vor dem Preis-Check mit Strg+D.")})
    out.append({"id": "move", "title": T("Stiefel mit Bewegungstempo"), "text": '"movement speed"', "where": T("Truhe/Händler"),
                "why": T("Bewegungstempo ist auf Stiefeln Pflicht.")})
    out.append({"id": "vendor", "title": T("Händler: Teile für deinen Build"), "text": vendor, "where": T("Händler"),
                "why": T("Hebt Teile mit Leben, Resistenz, Bewegungstempo oder Schaden für deinen Build hervor.")})
    return out
