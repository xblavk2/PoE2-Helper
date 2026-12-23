"""Was beim Erreichen eines Levels zu tun ist."""
from __future__ import annotations

from . import basis as B
from .sprache import T


def for_level(level: int) -> list[str]:
    """Hinweise genau für dieses Level (leer, wenn nichts Besonderes ansteht)."""
    out: list[str] = []
    if level <= 1:
        return out
    for name, lvl in B.FLASK_TIERS:
        if lvl == level and name != "Ultimate":
            out.append(T("Neue Flask-Stufe: {} Life und Mana Flask beim Händler kaufen", name))
    return out + [f"{ph['name']}: {t}" for ph in B.PHASES if ph["from"] == level for t in ph["tips"]]


def between(old: int, new: int) -> list[str]:
    out: list[str] = []
    for lv in range(old + 1, new + 1):
        out += [f"Lv {lv}: {t}" for t in for_level(lv)]
    return out
