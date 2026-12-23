"""Zusatz-Bewertungen: Gems, Runen, Charms, Crafting-Basen und Tauschteile für Bosse."""
from __future__ import annotations

import re

from . import basis as B
from . import plan as P
from . import profiles as PR
from .itemparse import Item
from . import spieldaten as SD
from .scoring import Evaluation, Reason, extract_stats
from .sprache import T

_EL_DE = {"fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz"), "chaos": "Chaos"}
_UNCUT = re.compile(r"^Uncut (Skill|Support|Spirit) Gem(?: \(Level (\d+)\))?", re.I)
_GEM_TIER = re.compile(r"^(.*?)(?: (I|II|III))?$")


def is_special(item: Item) -> bool:
    cls = (item.item_class or "").lower()
    return ("gem" in cls or item.rarity == "Gem" or _rune_name(item) is not None
            or "socketable" in cls or "augment" in cls)


def _rune_name(item: Item) -> str | None:
    for n in (item.name, item.base):
        if n and (n in SD.spiel()["runes"]):
            return n
    return None


def _rune_effect(name: str) -> dict:
    """Wirkung in der eigenen Waffe („weapon“) und in Rüstung."""
    eff = SD.spiel()["runes"].get(name) or {}
    arch = PR.arch()
    keys = ("caster", "wand", "staff", "sceptre") if arch["kind"] != "attack" else (arch["weapons"][0].rstrip("s"), "weapon", "bow")
    out = {}
    w = next((eff[k] for k in keys if k in eff), None)
    a = eff.get("armour") or eff.get("body armour")
    if w:
        out["weapon"] = w
    if a:
        out["armour"] = a
    return out


def evaluate_special(item: Item, level: int, res_totals: dict) -> Evaluation:
    cls = (item.item_class or "").lower()
    if "gem" in cls or item.rarity == "Gem":
        return _evaluate_gem(item, level)
    return _evaluate_rune(item, level, res_totals)


# ------------------------------------------------------------------- Gems
def _evaluate_gem(item: Item, level: int) -> Evaluation:
    name = (item.name or "").strip()
    m = _UNCUT.match(name)
    if m:
        kind = m.group(1).lower()
        lvl = m.group(2)
        label = {"skill": "Uncut Skill Gem", "support": "Uncut Support Gem", "spirit": "Uncut Spirit Gem"}[kind]
        ev = Evaluation(item, None, label, "upgrade", T("Was du daraus schneiden solltest"))
        if lvl:
            ev.headline = T("Stufe {} – was du daraus schneiden solltest", lvl)
        ev.tips = list(P.UNCUT_ADVICE[kind])
        return ev
    ev = Evaluation(item, None, "Gem", "info", "")
    if not P.SKILL_GEMS:
        return _gem_info(ev, name, level)
    if name in P.SKILL_GEMS:
        role, lo, hi = P.SKILL_GEMS[name]
        ev.tips.append(role)
        if level < lo:
            ev.verdict, ev.headline = "sidegrade", T("Im Build ab Lv {} – aufheben", lo)
        elif level > hi:
            ev.verdict, ev.headline = "worse", T("Brauchst du in deiner Phase nicht mehr")
        else:
            ev.verdict, ev.headline = "upgrade", T("Gehört in deinen Build")
        return ev
    if name in P.SUPPORT_GEMS:
        ev.verdict, ev.headline = "upgrade", T("Support in deinem Build")
        ev.tips.append(P.SUPPORT_GEMS[name])
        return ev
    base = _GEM_TIER.match(name).group(1)
    near = [s for s in P.SUPPORT_GEMS if s.startswith(base + " ")]
    if near:
        ev.verdict, ev.headline = "sidegrade", T("Andere Stufe als im Build")
        ev.tips.append(T("Dein Build nutzt: ") + ", ".join(f"{s} ({P.SUPPORT_GEMS[s]})" for s in near))
        return ev
    ev.verdict, ev.headline = "worse", T("Nicht in deinem Build")
    ev.tips.append(T("Kannst du verkaufen oder liegen lassen"))
    return ev


def _gem_info(ev: Evaluation, name: str, level: int) -> Evaluation:
    """Ohne importierten Build: sagen, was der Gem ist und ob er zur Waffe passt, statt ihn zu bewerten."""
    g = SD.spiel()["gems"].get(name)
    if not g:
        ev.headline = T("Diesen Gem kenne ich noch nicht")
        if "Support" in (ev.item.item_class or ""):
            ev.tips.append(T("Ein Support Gem verstärkt einen Skill. Er passt nur, wenn der Skill die Tags aus der ersten "
                             "Zeile hat."))
        return ev
    kind, _tier, weapons, tags, *_req = g
    if kind == "support":
        ev.headline = T("Support: verstärkt einen deiner Skills")
        ev.tips.append(T("Passt zu Skills mit: {}", tags) if tags else T("Im Skill-Fenster siehst du, wozu er passt."))
        return ev
    ev.headline = "Skill Gem"
    if tags:
        ev.tips.append(T("Art: {}", tags))
    own = {w.rstrip("s").replace("quarterstave", "quarterstaff").replace("stave", "staff") for w in PR.arch()["weapons"]}
    need = {w.strip().lower() for w in weapons.split(",") if w.strip()}
    if need and not need & own:
        ev.verdict, ev.headline = "worse", T("Braucht eine andere Waffe")
        ev.tips.append(T("Nötig: {}", weapons))
    elif need:
        ev.verdict, ev.headline = "upgrade", T("Passt zu deiner Waffe")
    return ev


# ------------------------------------------------------------------ Runen
def _evaluate_rune(item: Item, level: int, res_totals: dict) -> Evaluation:
    name = _rune_name(item) or item.name
    eff = _rune_effect(name)
    ev = Evaluation(item, None, "Rune" if "Rune" in name else "Socketable", "info", "")
    bow, armour = eff.get("weapon"), eff.get("armour")
    bow_good = bool(bow) and (re.search(r"increased Physical Damage", bow) is not None
                              or re.search(r"^Adds \d+ to \d+ (Lightning|Cold|Fire) Damage", bow) is not None
                              or "additional Arrow" in bow)
    if bow and PR.arch()["kind"] != "attack":
        bow_good = re.search(r"Spell Damage|Cast Speed|Extra .* Damage|Minion|Spirit|Level of all", bow) is not None
    wpn = T("Waffe") if PR.arch()["main"] != "bow" else T("Bogen")
    armour_good = False
    if armour:
        m = re.search(r"\+(\d+)% to (Fire|Cold|Lightning) Resistance", armour)
        if m:
            el = m.group(2).lower()
            have = res_totals.get(f"res_{el}", 0.0)
            target = B.res_target(level)
            armour_good = True
            net = int(have - B.res_penalty(level))
            gap = T("du hast {} % von {} %", net, B.res_goal(level)) if have < target else T("du hast schon {} %", net)
            ev.pros.append(Reason(T("Rüstung: {} ({})", armour, gap), 2 if have < target else 0.5))
        elif re.search(r"maximum Life", armour):
            armour_good = True
            ev.pros.append(Reason(T("Rüstung: {}", armour), 2))
        elif "Armour, Evasion and Energy Shield" in armour:
            armour_good = level >= B.MAPS_LEVEL
            (ev.pros if armour_good else ev.cons).append(
                Reason(T("Rüstung: {}", armour) + ("" if armour_good else T(" – in der Kampagne lieber Res/Leben")),
                       1 if armour_good else -0.5))
        else:
            ev.cons.append(Reason(T("Rüstung: {}", armour), -0.5))
    if bow:
        (ev.pros if bow_good else ev.cons).append(Reason(f"{wpn}: {bow}", 2 if bow_good else -0.5))
    if bow_good and armour_good:
        ev.verdict, ev.headline = "upgrade", T("Gut für {} und Rüstung", wpn)
    elif bow_good:
        ev.verdict, ev.headline = "upgrade", T("Gehört in den Bogen") if PR.arch()["main"] == "bow" else T("Gehört in die Waffe")
    elif armour_good:
        ev.verdict, ev.headline = "upgrade", T("Gehört in ein Rüstungsteil")
    elif eff:
        ev.verdict, ev.headline = "worse", T("Bringt deinem Build wenig")
    else:
        ev.headline = T("Diese Rune kenne ich noch nicht (neu in 1.0?)")
    if level < B.MAPS_LEVEL and (bow_good or armour_good):
        ev.tips.append(T("Setz sie in ein Teil, das du noch ein paar Level trägst."))
    return ev


# ----------------------------------------------------------------- Charms
def charm_tips(item: Item) -> tuple[str, list[str]] | None:
    base = item.base or item.name
    for name, advice in P.CHARM_ADVICE.items():
        if name.lower() in (base or "").lower():
            verdict = "upgrade" if name == "Thawing Charm" else "sidegrade"
            return verdict, [f"{name}: {advice}"]
    return "sidegrade", [T("Lies, wovor er schützt. Für den Anfang ist ein Thawing Charm (gegen Einfrieren) am nützlichsten.")]




# ---------------------------------------------------------- Behalten-Tipp
def keep_tip(item: Item, ev: Evaluation, res_totals: dict, level: int) -> str | None:
    """Schmuck mit Resistenzen aufheben, um sie vor Bossen zu tauschen."""
    if ev.verdict not in ("worse", "sidegrade") or item.slot not in ("ring", "amulet", "belt"):
        return None
    st = extract_stats(item)
    best = None
    for el in ("fire", "cold", "lightning"):
        v = st.get(f"res_{el}", 0)
        if v >= 20 and (best is None or v > best[1]):
            best = (el, v)
    if not best:
        return None
    el, v = best
    have = res_totals.get(f"res_{el}", 0.0)
    return (T("Behalten statt verkaufen: +{} % {}res – zum Tauschen vor {}-Bossen (du hast {} %)", int(v), _EL_DE[el], _EL_DE[el], int(have - B.res_penalty(level))))
