"""Welche Essence auf welchem Slot welchen Mod gibt (aus den Spieldaten)."""
from __future__ import annotations

from . import spieldaten as SD


@SD.cached
def _table() -> dict[tuple[str, str], dict]:
    md = SD.load("mods.json")
    out = {}
    for name, _level, per in md.get("essences", []):
        for slot, mid in per.items():
            m = md["mods"].get(mid)
            if m:
                out[(slot, name)] = {"type": m[0], "text": " / ".join(m[2])}
    return out


def mod(slot: str, name: str) -> dict | None:
    """{type: P oder S, text}"""
    return _table().get((slot, name))
