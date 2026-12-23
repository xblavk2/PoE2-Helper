"""Liest den Text, den Path of Exile 2 beim Kopieren eines Items (Strg+C
oder Strg+Alt+C) in die Zwischenablage legt, und macht daraus ein Item-Objekt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from .sprache import T

SEP = "--------"

# Item Class -> Slot im Helfer
CLASS_TO_SLOT = {
    "bows": "bow",
    "quivers": "quiver",
    "rings": "ring",
    "amulets": "amulet",
    "belts": "belt",
    "gloves": "gloves",
    "boots": "boots",
    "helmets": "helmet",
    "body armours": "body",
    "jewels": "jewel",
    "life flasks": "life_flask",
    "mana flasks": "mana_flask",
    "charms": "charm",
}
# Weitere Waffen und Nebenhand-Teile. Welche davon zählen, entscheidet die Spielweise (profiles.fits).
CLASS_TO_SLOT.update(dict.fromkeys(("crossbows", "spears", "quarterstaves", "one hand maces", "two hand maces",
                                    "one hand axes", "two hand axes", "one hand swords", "two hand swords", "flails", "claws",
                                    "daggers", "talismans", "wands", "staves", "sceptres", "traps"), "weapon"))
CLASS_TO_SLOT.update(dict.fromkeys(("foci", "shields", "bucklers"), "offhand"))

SLOT_NAMES = {
    "bow": T("Bogen"),
    "quiver": T("Köcher"),
    "ring": "Ring",
    "ring1": "Ring 1",
    "ring2": "Ring 2",
    "amulet": T("Amulett"),
    "belt": T("Gürtel"),
    "gloves": T("Handschuhe"),
    "boots": T("Stiefel"),
    "helmet": T("Helm"),
    "body": T("Brust"),
    "jewel": "Jewel",
    "life_flask": "Life Flask",
    "mana_flask": "Mana Flask",
    "charm": "Charm",
    "weapon": T("Waffe"),
    "offhand": T("Nebenhand"),
}

# Zahlen mit Wertebereich aus der erweiterten Kopie: "+68(60-69)" -> "+68"
_RANGE = re.compile(r"(\d+(?:\.\d+)?)\((?:-?\d+(?:\.\d+)?)-(?:-?\d+(?:\.\d+)?)\)")
_TAG = re.compile(r"\s*\((implicit|rune|enchant|crafted|fractured|desecrated|augmented|unmet|mutated|bonded)\)\s*$", re.I)


@dataclass
class Mod:
    text: str          # bereinigter Text, z. B. "+68 to maximum Life"
    kind: str = "explicit"   # implicit, rune, enchant, explicit, ...


@dataclass
class Affix:
    """Ein Mod-Block aus der erweiterten Kopie (Strg+Alt+C): { Prefix Modifier "Virile" (Tier: 6) — Life }."""
    kind: str                     # prefix, suffix, implicit, unique, enchant, other
    source: str = ""              # "", crafted (Essenz), fractured, desecrated
    name: str = ""
    tier: int | None = None
    tags: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    rolls: list[tuple[float, float, float]] = field(default_factory=list)   # (Wert, min, max)
    unrevealed: bool = False

    @property
    def roll_pct(self) -> float | None:
        """Wie gut die Werte innerhalb ihrer Spanne liegen (0 = schlechtester, 1 = bester Wert)."""
        parts = []
        for v, lo, hi in self.rolls:
            if hi > lo:
                parts.append((v - lo) / (hi - lo))
        return sum(parts) / len(parts) if parts else None


@dataclass
class Item:
    raw: str
    item_class: str = ""
    rarity: str = ""
    name: str = ""
    base: str = ""
    slot: str | None = None
    req_level: int = 0
    req_str: int = 0
    req_dex: int = 0
    req_int: int = 0
    item_level: int = 0
    quality: int = 0
    armour: int = 0
    evasion: int = 0
    energy_shield: int = 0
    phys_dmg: tuple[float, float] | None = None
    ele_dmg: dict = field(default_factory=dict)  # {"lightning": (min, max), ...}
    crit: float = 0.0
    aps: float = 0.0
    spirit: int = 0              # Grundwert eines Sceptres („Spirit: 100“)
    mods: list[Mod] = field(default_factory=list)
    corrupted: bool = False
    sanctified: bool = False
    unidentified: bool = False
    sockets: int = 0
    affixes: list[Affix] = field(default_factory=list)   # nur mit erweiterter Kopie (Strg+Alt+C)

    @property
    def has_affix_info(self) -> bool:
        return any(a.kind in ("prefix", "suffix") for a in self.affixes)

    @property
    def prefixes(self) -> list[Affix]:
        return [a for a in self.affixes if a.kind == "prefix"]

    @property
    def suffixes(self) -> list[Affix]:
        return [a for a in self.affixes if a.kind == "suffix"]

    @property
    def title(self) -> str:
        if self.name and self.base and self.name != self.base:
            return f"{self.name} ({self.base})"
        return self.name or self.base or self.item_class

    @property
    def is_weapon(self) -> bool:
        return self.slot in ("bow", "weapon")

    @property
    def is_martial(self) -> bool:
        """Waffe mit eigenem Angriffsschaden (kein Wand, Staff oder Sceptre)."""
        return self.is_weapon and bool(self.phys_dmg or self.ele_dmg or self.aps)

    def to_dict(self) -> dict:
        return {"raw": self.raw}


class ParseError(ValueError):
    pass


_HEADER_TIER = re.compile(r"\((?:Tier|Rank):\s*(\d+)\)")
_HEADER_NAME = re.compile(r'"([^"]+)"')
_ROLL = re.compile(r"(-?\d+(?:\.\d+)?)\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")


def _parse_header(line: str) -> Affix:
    inner = line.strip().strip("{}").strip()
    head, _, tags = inner.partition("—")
    if not tags:
        head, _, tags = inner.partition(" - ")
    low = head.lower()
    kind = "other"
    for k in ("prefix", "suffix", "implicit", "unique", "enchant"):
        if k in low:
            kind = k
            break
    source = ""
    for k in ("fractured", "desecrated", "crafted", "essence"):
        if k in low:
            source = "crafted" if k == "essence" else k
            break
    m_name = _HEADER_NAME.search(head)
    m_tier = _HEADER_TIER.search(head)
    return Affix(kind=kind, source=source, name=m_name.group(1) if m_name else "",
                 tier=int(m_tier.group(1)) if m_tier else None,
                 tags=[t.strip() for t in tags.split(",") if t.strip()],
                 unrevealed="unrevealed" in low)


def _rolls(line: str) -> list[tuple[float, float, float]]:
    out = []
    for m in _ROLL.finditer(line):
        v, a, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
        out.append((v, min(a, b), max(a, b)))
    return out


def _clean_line(line: str) -> str:
    line = _RANGE.sub(r"\1", line)
    return line.strip()


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def parse_item(text: str) -> Item:
    """Wandelt den kopierten Item-Text in ein Item um.

    Wirft ParseError, wenn der Text kein PoE2-Item ist.
    """
    if text and ("Gegenstandsklasse:" in text or "Seltenheit:" in text):
        raise ParseError(T("Dein Spiel läuft auf Deutsch, der Helfer versteht nur englische Items. Umstellen: Esc, "
                           "Optionen, Interface, Sprache English, dann das Spiel neu starten"))
    if not text or "Rarity:" not in text or ("Item Class:" not in text and "Rarity: Gem" not in text):
        raise ParseError(T("Kein Item in der Zwischenablage"))

    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    sections = [
        [ln for ln in (s.strip("\n").split("\n")) if ln.strip()]
        for s in text.split(SEP)
    ]
    sections = [s for s in sections if s]
    item = Item(raw=text)

    # --- Kopf: Item Class, Rarity, Name, Basis
    head = sections[0]
    names: list[str] = []
    for ln in head:
        if ln.startswith("Item Class:"):
            item.item_class = ln.split(":", 1)[1].strip()
        elif ln.startswith("Rarity:"):
            item.rarity = ln.split(":", 1)[1].strip()
        else:
            names.append(ln.strip())
    if len(names) >= 2:
        item.name, item.base = names[0], names[1]
    elif names:
        item.name = item.base = names[0]
    if not item.item_class and item.rarity == "Gem":
        item.item_class = "Skill Gems"
    item.slot = CLASS_TO_SLOT.get(item.item_class.lower())

    # --- Restliche Abschnitte
    for sec in sections[1:]:
        first = sec[0]
        if first.startswith("Requires") or first.startswith("Requirements"):
            _parse_requirements(item, sec)
            continue
        if first.startswith("Item Level:"):
            item.item_level = int(_num(first.split(":", 1)[1].split()[0]))
            continue
        if first.startswith("Sockets:"):
            item.sockets = len(first.split(":", 1)[1].split())
            continue
        if first.startswith("Note:"):
            continue
        if any(_is_property(ln) for ln in sec):
            for ln in sec:
                _parse_property(item, ln)
            continue
        current: Affix | None = None
        for ln in sec:
            ln_s = ln.strip()
            if ln_s in ("Corrupted", "Twice Corrupted", "Unmodifiable"):
                item.corrupted = True
                continue
            if ln_s == "Unidentified" or ln_s.startswith("Unidentified (Tier"):
                item.unidentified = True
                continue
            if ln_s == "Sanctified":
                item.sanctified = True
                continue
            if ln_s == "Foil Unique":
                continue
            if ln_s.startswith("{"):
                current = _parse_header(ln_s)
                item.affixes.append(current)
                continue
            if ln_s in ("Fractured Item", "Mirrored", "Split"):
                continue
            if "unrevealed" in ln_s.lower() and "desecrated" in ln_s.lower():
                # unaufgedeckter Desecrated-Mod (grüne Symbole): belegt einen Slot, wirkt aber noch nicht
                if current is not None:
                    current.unrevealed = True
                    current.source = current.source or "desecrated"
                continue
            kind = "explicit"
            m = _TAG.search(ln_s)
            if m:
                kind = m.group(1).lower()
                ln_s = _TAG.sub("", ln_s)
            rolls = _rolls(ln_s)
            ln_s = _clean_line(ln_s)
            if not ln_s:
                continue
            item.mods.append(Mod(ln_s, kind))
            if current is not None:
                current.lines.append(ln_s)
                current.rolls.extend(rolls)
                if kind in ("fractured", "desecrated", "crafted") and not current.source:
                    current.source = kind
        # Flavour-Text eines Uniques landet sonst als Mod-Zeile in keinem Block – nur Blöcke zählen
    return item


_PROPERTY_PREFIXES = (
    "Quality:", "Armour:", "Evasion Rating:", "Energy Shield:", "Physical Damage:",
    "Elemental Damage:", "Fire Damage:", "Cold Damage:", "Lightning Damage:", "Chaos Damage:",
    "Critical Hit Chance:", "Attacks per Second:", "Reload Time:", "Block chance:",
    "Recovers", "Consumes", "Currently has", "Lasts", "Spirit:", "Limited to:", "Radius:",
)


def _is_property(line: str) -> bool:
    return line.strip().startswith(_PROPERTY_PREFIXES)


_RANGE_PAIR = re.compile(r"(\d+)-(\d+)(?:\s*\((fire|cold|lightning|chaos|augmented)\))?")


def _parse_property(item: Item, line: str) -> None:
    line = _clean_line(line)
    key, _, val = line.partition(":")
    key = key.strip()
    val = val.strip()
    first_num = re.search(r"[\d.]+", val)
    if key == "Quality" and first_num:
        item.quality = int(float(first_num.group()))
    elif key == "Armour" and first_num:
        item.armour = int(float(first_num.group()))
    elif key == "Evasion Rating" and first_num:
        item.evasion = int(float(first_num.group()))
    elif key == "Energy Shield" and first_num:
        item.energy_shield = int(float(first_num.group()))
    elif key == "Physical Damage":
        m = _RANGE_PAIR.search(val)
        if m:
            item.phys_dmg = (float(m.group(1)), float(m.group(2)))
    elif key in ("Elemental Damage", "Fire Damage", "Cold Damage", "Lightning Damage", "Chaos Damage"):
        default_el = key.split()[0].lower() if key != "Elemental Damage" else "elemental"
        for m in _RANGE_PAIR.finditer(val):
            el = m.group(3) if m.group(3) in ("fire", "cold", "lightning", "chaos") else default_el
            lo, hi = float(m.group(1)), float(m.group(2))
            prev = item.ele_dmg.get(el, (0.0, 0.0))
            item.ele_dmg[el] = (prev[0] + lo, prev[1] + hi)
    elif key == "Spirit" and first_num:
        item.spirit = int(float(first_num.group()))
    elif key == "Critical Hit Chance" and first_num:
        item.crit = float(first_num.group())
    elif key == "Attacks per Second" and first_num:
        item.aps = float(first_num.group())


def _parse_requirements(item: Item, sec: list[str]) -> None:
    joined = " ".join(_clean_line(ln) for ln in sec)
    joined = re.sub(r"\((augmented|unmet)\)", "", joined)
    m = re.search(r"Level:?\s*(\d+)", joined)
    if m:
        item.req_level = int(m.group(1))
    for attr, field_name in (("Str", "req_str"), ("Dex", "req_dex"), ("Int", "req_int")):
        m = re.search(r"(\d+)\s+" + attr + r"\w*", joined) or re.search(attr + r"\w*:\s*(\d+)", joined)
        if m:
            setattr(item, field_name, int(m.group(1)))
