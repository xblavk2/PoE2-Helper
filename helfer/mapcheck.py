"""Map-Check für Waystones: gefährliche Mods markieren, Belohnung zeigen.

Jeder Mod lässt sich per Klick durchschalten: tödlich → Warnung → gut → gesehen → ohne Wertung.
Die eigenen Wertungen liegen im Datenordner in mapcheck.json und gelten für alle künftigen Waystones.
Vorbelegt sind Vorschläge für Mods, die fast jedem Build gefährlich werden: keine Heilung, Flüche,
viel Chaos-Schaden. Alles lässt sich ändern.

Erkannt wird über Textstücke im Mod (Zahlen egal), damit kleine Textänderungen im Spiel nicht alles
brechen. Aus den tödlichen Mods baut der Helfer außerdem einen Suchtext für die Truhe.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from .itemparse import Item
from .storage import read_json, write_json
from .sprache import T

# Wertungen: d = tödlich, w = Warnung, g = gut, s = gesehen (ohne Farbe)
LEVELS = ("d", "w", "g", "s")
NEXT = {"": "d", "d": "w", "w": "g", "g": "s", "s": ""}
LABEL = {"d": T("tödlich"), "w": T("Vorsicht"), "g": T("gut"), "s": T("gesehen"), "": ""}

# (Textstück im normalisierten Mod, Wertung, kurzer Suchbegriff für die Truhe)
DEFAULT_RULES: list[tuple[str, str, str]] = [
    ("less recovery rate of life", "d", "less rec"),
    ("cannot regenerate", "d", "regen"),
    ("of damage as extra chaos", "w", "xtra ch"),
    ("cursed with temporal chains", "w", "tempo"),
    ("cursed with elemental weakness", "w", "elemental w"),
    ("cursed with enfeeble", "w", "enfee"),
    ("reduced flask charges", "w", "flask ch"),
    ("less flask charges", "w", "flask ch"),
    ("additional projectiles", "w", "l proj"),
    ("chain # additional times", "w", "chain"),
    ("increased critical hit chance", "w", "crit"),
    ("monster elemental resistances", "w", "nt res"),
    ("more monster life", "w", "nster life"),
    ("increased accuracy", "w", "accur"),
    ("patches of", "w", "patches"),
]

_NUM = re.compile(r"[+-]?\d+(?:[.,]\d+)?(?:\(\d+-\d+\))?")
_TIER = re.compile(r"\(Tier (\d+)\)")
_PROP = re.compile(r"^(Monster Level|Revives Available|Item Rarity|Pack Size|Monster Rarity|Waystone Drop Chance|"
                   r"Magic Monsters|Rare Monsters|Monster Effectiveness|Item Quantity):\s*([+-]?\d+)", re.M)

# Belohnung: welche Eigenschaften zählen und wie stark (Faustregel für das Gesamturteil)
REWARD_WEIGHT = {"Item Rarity": 1.0, "Pack Size": 1.6, "Waystone Drop Chance": .25, "Monster Rarity": .4,
                 "Rare Monsters": .3, "Magic Monsters": .2, "Item Quantity": 1.6}


def norm(text: str) -> str:
    t = text.lower().replace("—", " ").replace("–", " ")
    t = re.sub(r"\s*unscalable value\s*", " ", t)
    t = _NUM.sub("#", t)
    return re.sub(r"\s+", " ", t).strip()


def is_waystone(item: Item) -> bool:
    cls = (item.item_class or "").lower()
    return "waystone" in cls or "waystone" in (item.base or "").lower()


@dataclass
class ModLine:
    text: str
    key: str                  # normalisierter Text (Schlüssel für die Wertung)
    rating: str = ""          # d / w / g / s / ""
    default: bool = False     # Wertung stammt aus den Vorschlägen, nicht vom Spieler


@dataclass
class MapReport:
    tier: int | None
    props: dict = field(default_factory=dict)
    mods: list[ModLine] = field(default_factory=list)
    verdict: str = "info"     # run / careful / avoid / info
    headline: str = ""
    reward: float = 0.0
    corrupted: bool = False

    def to_dict(self) -> dict:
        return {"tier": self.tier, "props": self.props, "verdict": self.verdict, "headline": self.headline,
                "reward": round(self.reward), "corrupted": self.corrupted,
                "mods": [{"text": m.text, "key": m.key, "rating": m.rating, "label": LABEL[m.rating],
                          "default": m.default} for m in self.mods]}


class Ratings:
    """Eigene Wertungen der Mods (daten/mapcheck.json)."""

    def __init__(self, folder: str | None):
        self.path = os.path.join(folder, "mapcheck.json") if folder else None
        self.user: dict[str, str] = {}
        if self.path and os.path.isfile(self.path):
            data = read_json(self.path) or {}
            self.user = {str(k): str(v) for k, v in (data.get("ratings") or {}).items() if v in LEVELS + ("",)}

    def save(self) -> None:
        if self.path:
            write_json(self.path, {"ratings": self.user})

    def rate(self, key: str) -> tuple[str, bool]:
        """Wertung für einen normalisierten Mod: (Wertung, aus den Vorschlägen?)."""
        if key in self.user:
            return self.user[key], False
        for part, lvl, _rx in DEFAULT_RULES:
            if part in key:
                return lvl, True
        return "", False

    def cycle(self, key: str) -> str:
        cur, _ = self.rate(key)
        new = NEXT.get(cur, "d")
        self.user[key] = new
        self.save()
        return new

    def deadly_terms(self) -> list[str]:
        """Kurze Suchbegriffe aller tödlichen Mods (für den Truhen-Suchtext)."""
        terms: list[str] = []
        for part, lvl, rx in DEFAULT_RULES:
            if self.user.get(_rule_key(part), lvl) == "d" and lvl == "d" and rx not in terms:
                terms.append(rx)
        for key, lvl in self.user.items():
            if lvl == "d":
                term = _short_term(key)
                if term and term not in terms:
                    terms.append(term)
        return terms


def _rule_key(part: str) -> str:
    return part


def _short_term(key: str) -> str:
    """Ein kurzes, möglichst eindeutiges Textstück aus einem Mod für die Truhensuche."""
    words = [w for w in re.split(r"[^a-z]+", key) if len(w) >= 4 and w not in
             ("monsters", "monster", "players", "have", "with", "increased", "reduced", "more", "less", "damage",
              "area", "your", "from", "that", "periodically")]
    if not words:
        return ""
    w = max(words, key=len)
    return w[:9]


_PROP_LINE = re.compile(r"^[A-Z][A-Za-z' ]+:\s*[+-]?\d")
_FLAVOUR = re.compile(r"can be used in a map device|waystones can only be used once|^item level:", re.I)


def clean(text: str) -> str:
    return re.sub(r"\s*[—–-]\s*Unscalable Value\s*$", "", text).strip()


def parse(item: Item) -> tuple[int | None, dict, list[str]]:
    raw = item.raw or ""
    m = _TIER.search(item.base or "") or _TIER.search(raw)
    tier = int(m.group(1)) if m else None
    props = {k: int(v) for k, v in _PROP.findall(raw)}
    mods = [clean(md.text) for md in item.mods if md.text and md.kind not in ("enchant",)
            and not _PROP_LINE.match(md.text.strip()) and not _FLAVOUR.search(md.text)
            and "(augmented)" not in md.text]
    return tier, props, [t for t in mods if t]


def check(item: Item, ratings: Ratings) -> MapReport:
    tier, props, texts = parse(item)
    rep = MapReport(tier=tier, props=props, corrupted=bool(item.corrupted))
    for t in texts:
        key = norm(t)
        lvl, default = ratings.rate(key)
        rep.mods.append(ModLine(t, key, lvl, default))
    rep.reward = sum(props.get(k, 0) * w for k, w in REWARD_WEIGHT.items())
    deadly = [m for m in rep.mods if m.rating == "d"]
    warns = [m for m in rep.mods if m.rating == "w"]
    if deadly:
        rep.verdict = "avoid"
        rep.headline = T("Lieber nicht laufen") if len(deadly) == 1 else T("{} tödliche Mods – nicht laufen", len(deadly))
    elif len(warns) >= 3:
        rep.verdict = "careful"
        rep.headline = T("Vorsicht: {} unangenehme Mods", len(warns))
    elif warns:
        rep.verdict = "run"
        rep.headline = T("Laufen – mit etwas Vorsicht")
    else:
        rep.verdict = "run"
        rep.headline = T("Laufen")
    return rep


def stash_regex(ratings: Ratings, max_len: int = 250) -> str:
    """Suchtext für Truhe/Händler: zeigt Waystones ohne deine tödlichen Mods."""
    terms = ratings.deadly_terms()
    if not terms:
        return ""
    out = '"!' + "|".join(terms) + '"'
    while len(out) > max_len and len(terms) > 1:
        terms = terms[:-1]
        out = '"!' + "|".join(terms) + '"'
    return out
