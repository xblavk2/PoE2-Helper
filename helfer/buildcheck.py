"""Prüft, ob ein Item die Werte hat, die deine Spielweise auf diesem Slot braucht."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import basis as B
from . import plan as P
from . import profiles as PR
from .itemparse import Item
from .scoring import extract_stats, flask_tier
from .sprache import T, prozent

_LOCAL_PHYS = re.compile(r"^(\d+)% increased physical damage$", re.I)
_LOCAL_FLAT = re.compile(r"^adds (\d+) to (\d+) (physical|fire|cold|lightning) damage(?: to attacks)?$", re.I)
_LOCAL_ASPD = re.compile(r"^(\d+)% increased attack speed$", re.I)
_EL_DE = {"physical": "phys.", "fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz")}


@dataclass
class BuildCheck:
    title: str
    checks: list = field(default_factory=list)    # (True/False/None, Text)
    hits: int = 0
    total: int = 0
    missing_must: bool = False

    @property
    def summary(self) -> str:
        if not self.total:
            return self.title
        tail = T(" – Pflichtwert fehlt") if self.missing_must else ""
        return f"{self.title}: {self.hits}/{self.total}{tail}"


def _wants(slot: str, level: int):
    if level >= B.MAPS_LEVEL and slot in P.SLOT_WANTS_MAPS:
        return P.SLOT_WANTS_MAPS[slot]
    return P.SLOT_WANTS.get(slot, [])


def _flat_text(st: dict) -> str:
    parts = [_EL_DE[e] for e in ("lightning", "cold", "fire", "physical") if st.get(f"atk_{e}", 0) > 0]
    return "/".join(parts)


def check(item: Item, level: int) -> BuildCheck | None:
    slot = item.slot
    if slot in (None, "jewel", "charm"):
        return None
    if slot in ("bow", "quiver", "weapon", "offhand") and item.item_class.lower() not in B.GEAR_CLASSES:
        return None
    key = "ring" if slot == "ring" else slot
    bc = BuildCheck(T("Passt zu deiner Spielweise"))
    st = extract_stats(item)
    mods = [m.text.strip() for m in item.mods if m.kind not in ("implicit", "rune", "enchant")]

    for k, text, must in _wants(key, level):
        ok, extra = _has(k, item, st, mods, level)
        bc.total += 1
        if ok:
            bc.hits += 1
        elif must:
            bc.missing_must = True
        bc.checks.append((ok, text + (f" ({extra})" if extra else "")))
    if slot == "life_flask":
        best = 0
        for i, (_name, lvl) in enumerate(B.FLASK_TIERS):
            if level >= lvl:
                best = i
        t = flask_tier(item)
        ok = t >= best
        bc.total += 1
        bc.hits += int(ok)
        bc.checks.append((ok, T("Stufe {}", B.FLASK_TIERS[t][0]) + ("" if ok else T(" – kaufbar: {}", B.FLASK_TIERS[best][0]))))
    return bc


def _has(k: str, item: Item, st: dict, mods: list[str], level: int):
    if k == "phys_pct":
        for m in mods:
            mm = _LOCAL_PHYS.match(m)
            if mm:
                return True, prozent(mm.group(1))
        return False, ""
    if k == "flat_dmg":
        found = []
        for m in mods:
            mm = _LOCAL_FLAT.match(m)
            if mm:
                found.append(_EL_DE[mm.group(3).lower()])
        return (bool(found), "/".join(found))
    if k == "aspd":
        if item.is_martial:
            for m in mods:
                mm = _LOCAL_ASPD.match(m)
                if mm:
                    return True, prozent(mm.group(1))
            return False, ""
        v = st.get("atk_speed", 0)
        return v > 0, (prozent(int(v)) if v else "")
    if k == "fresh":                                   # Waffe nicht zu weit unter dem eigenen Level
        gap = level - item.req_level
        return gap <= max(8, level // 6 + 4), (T("ab Level {}", item.req_level) if item.req_level else "")
    if k == "def":
        own = [d for d in ("def_armour", "def_evasion", "def_es") if st.get(d, 0) > 0]
        good = [d for d in own if B.weight(d, level) > 0.012]
        return bool(good), ""
    if k == "spell_dmg":
        v = st.get("spell_inc", 0) + st.get("spell_more", 0) + st.get("spell_phys_inc", 0) + st.get("extra_dmg", 0)
        el = PR.element()
        v += sum(st.get(f"{e}_inc", 0) for e in ("fire", "cold", "lightning", "chaos") if el in ("any", e))
        return v > 0, (prozent(int(v)) if v else "")
    if k == "cast":
        v = st.get("cast_speed", 0)
        return v > 0, (prozent(int(v)) if v else "")
    if k == "minion_dmg":
        v = st.get("minion_inc", 0)
        return v > 0, (prozent(int(v)) if v else "")
    if k == "spirit_w":
        return any(re.match(r"\d+% increased spirit$", m, re.I) for m in mods), (f"{item.spirit}" if item.spirit else "")
    if k == "mana":
        v = st.get("mana", 0)
        return v > 0, (f"+{int(v)}" if v else "")
    if k == "proj_lvl":
        v = st.get("proj_lvl", 0)
        return v > 0, (f"+{int(v)}" if v else "")
    if k == "flat_atk":
        t = _flat_text(st)
        return bool(t), t
    if k == "life":
        v = st.get("life", 0)
        return v > 0 or st.get("life_pct", 0) > 0, (f"+{int(v)}" if v else "")
    if k == "res":
        parts = []
        for e, de in (("fire", T("Feuer")), ("cold", T("Kälte")), ("lightning", T("Blitz")), ("chaos", "Chaos")):
            v = st.get(f"res_{e}", 0)
            if v:
                parts.append(f"{de} {prozent(int(v))}")
        return bool(parts), ", ".join(parts)
    if k == "str":
        v = st.get("str", 0)
        return v > 0, (f"+{int(v)}" if v else "")
    if k == "attr":
        return any(st.get(a, 0) > 0 for a in ("str", "dex", "int")), ""
    if k == "spirit":
        v = st.get("spirit", 0)
        return v > 0, (f"+{int(v)}" if v else "")
    if k == "move":
        v = st.get("move", 0)
        return v > 0, (prozent(int(v)) if v else "")
    if k == "instant":
        v = st.get("flask_instant", 0)
        return v > 0, (prozent(int(v)) if v else "")
    if k == "mana_flask":
        return any(re.search(r"recovery|charges", m, re.I) for m in mods), ""
    return False, ""
