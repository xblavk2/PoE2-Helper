"""Leitet aus der gespeicherten Ausrüstung und dem Level die nächsten
sinnvollen Upgrades ab."""
from __future__ import annotations

from dataclasses import dataclass

from . import basis as B
from . import profiles as PR
from .itemparse import Item, SLOT_NAMES
from .scoring import extract_stats, flask_tier, gear_totals
from .sprache import T, prozent


@dataclass
class Suggestion:
    priority: int      # höher = wichtiger
    text: str


def _res_gaps(tot: dict, level: int) -> list[tuple[float, str, float]]:
    """(Lücke, Name, Wert nach Abzug) für jede Resistenz unter dem Ziel."""
    out = []
    for k, name in (("res_fire", T("Feuer")), ("res_cold", T("Kälte")), ("res_lightning", T("Blitz"))):
        v = tot.get(k, 0) - B.res_penalty(level)
        if v < B.res_goal(level):
            out.append((B.res_goal(level) - v, name, v))
    return out


def suggestions(equipped: dict[str, Item], level: int, extra: dict | None = None) -> list[Suggestion]:
    """Nächste Schritte für jede Klasse: Waffe, Stiefel, Resistenzen, Leben, Flasks."""
    slots = [s for s in PR.gear_slots() if not s.endswith("flask")]
    missing = [SLOT_NAMES[s] for s in slots if s not in equipped]
    if len(missing) == len(slots):
        return [Suggestion(100, T("Speichere dein Gear: über jedes getragene Item fahren und Strg+Alt+D drücken"))]
    out: list[Suggestion] = []
    arch = PR.arch()
    weapon = equipped.get(arch["main"])
    if weapon is None:
        out.append(Suggestion(85, T("Waffe speichern, damit der Helfer neue Waffen vergleichen kann")))
    elif level - weapon.req_level > max(8, level // 6 + 4):
        what = {"attack": T("Achte auf mehr Schaden pro Sekunde."), "spell": T("Achte auf +Level und Zauberschaden."),
                "minion": T("Achte auf +Level für Diener und Spirit.")}[arch["kind"]]
        out.append(Suggestion(90, T("Neue Waffe: Deine ist {} Level alt. {}", level - weapon.req_level, what)))
    boots = equipped.get("boots")
    want = 10 if level < 30 else 20 if level < B.MAPS_LEVEL else 25
    if boots is not None:
        ms = extract_stats(boots).get("move", 0)
        if ms < want:
            out.append(Suggestion(88 if ms == 0 else 60, T("Stiefel mit Movement Speed ab {} % (jetzt {} %)", want, int(ms))))
    tot = gear_totals(equipped)
    for k, v in (extra or {}).items():
        tot[k] = tot.get(k, 0.0) + v
    gaps = sorted(_res_gaps(tot, level), reverse=True)
    if gaps and len(missing) <= 3 and level >= 10:
        parts = ", ".join(f"{n} {prozent(int(v))}" for _g, n, v in gaps)
        out.append(Suggestion(86 if gaps[0][0] >= 25 else 55, T("Mehr Resistenz, Ziel {} %: {}", B.res_goal(level), parts)))
    if B.weight("life", level) and len(missing) <= 3 and level >= 15 and tot.get("life", 0) < level * 3:
        out.append(Suggestion(50, T("Mehr Leben auf Rüstung und Schmuck (jetzt {}, gut wären {})", int(tot.get('life', 0)), level * 3)))
    for slot, name in (("life_flask", "Life Flask"), ("mana_flask", "Mana Flask")):
        fl = equipped.get(slot)
        best = max(i for i, (_n, lvl) in enumerate(B.FLASK_TIERS) if lvl <= level)
        if fl is not None and flask_tier(fl) < best:
            out.append(Suggestion(75, T("{} {} beim Händler kaufen (deine ist {})", B.FLASK_TIERS[best][0], name, B.FLASK_TIERS[flask_tier(fl)][0])))
    if missing and len(missing) <= 6:
        out.append(Suggestion(20, T("Noch nicht gespeichert: ") + ", ".join(missing)))
    out.sort(key=lambda s: -s.priority)
    return out
