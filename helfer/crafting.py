"""Crafting-Helfer: Wie viel Potenzial hat ein Item zum Craften, und was ist der nächste Schritt?

Arbeitet mit der erweiterten Kopie (Strg+Alt+C), weil nur dort Prefix/Suffix und Stufe stehen.
Die Regeln folgen dem Crafting von 1.0 (Essenzen, Omen, Abyss-Knochen, Reforging). Es ist eine Faustregel, kein Simulator.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import basis as B
from . import essenzen as ES
from . import profiles as PR
from . import spielweisen as SW
from .itemparse import Affix, Item
from .sprache import T

ARMOUR = {"helmet", "body", "gloves", "boots"}
JEWELLERY = {"ring", "amulet", "belt"}
_EL_DE = {"fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz"), "physical": "Phys", "chaos": "Chaos"}

def classify(slot: str | None, text: str) -> tuple[str, int]:
    """Kurzname und Wichtigkeit (0–3) eines Mods. Sie folgt aus den Werten, die Schadensmodell und Klasse nutzen."""
    from . import scoring as S                       # spät importieren, scoring braucht crafting nicht
    text = text.lower()
    if slot in ARMOUR | {"offhand"} and re.search(r"(increased|to) (armour|evasion|maximum energy shield|energy shield)", text):
        want = {"def_armour": "armour", "def_evasion": "evasion", "def_es": "energy shield"}
        hit = any(w in text and B.WEIGHTS[k][1] > 0.012 for k, w in want.items())
        return T("Verteidigung"), (3 if slot == "body" else 2) if hit else 0
    martial = slot in ("bow", "weapon") and PR.arch()["kind"] == "attack"
    if martial and re.match(r"^\d+% increased physical damage", text):
        return T("%-Phys"), 3
    if martial and re.match(r"^adds \d+ to \d+ (\w+) damage$", text):
        return T("Flacher Schaden"), 3
    if martial and re.match(r"^\d+% increased attack speed$", text):
        return T("Angriffstempo"), 3
    st = S.mod_stats(text)
    if not st:
        return T("Sonstiges"), 0
    if any(k.startswith("atk_") and k != "atk_speed" for k in st):
        return T("Flacher Schaden auf Angriffe"), 3 if slot in ("ring", "quiver") else 2
    key = max(st, key=lambda k: SW.IMPORTANCE.get(k, 0))
    imp = SW.IMPORTANCE.get(key, 0)
    if B.WEIGHTS.get(key, (1, 1))[1] == 0 and key not in B.DAMAGE_STATS and key != "spirit_pct":
        imp = 0
    if key == "spirit" and PR.arch()["kind"] == "minion":
        imp = 3
    return SW.SHORT.get(key, B.LABELS.get(key, key)), imp


# --------------------------------------------------------------- Ergebnis
@dataclass
class AffixRow:
    side: str                 # "P", "S", "I", "U"
    tier: int | None
    text: str
    label: str
    importance: int           # 0–3
    rating: str               # top, gut, ok, schwach, unnötig
    roll: float | None
    source: str = ""
    unrevealed: bool = False


@dataclass
class CraftStep:
    title: str
    detail: str = ""
    currency: list[str] = field(default_factory=list)


@dataclass
class CraftReport:
    potential: str            # Hoch, Mittel, Gering, Kaum, Keins, Unique
    score: int | None
    headline: str
    facts: list[str] = field(default_factory=list)
    rows: list[AffixRow] = field(default_factory=list)
    prefixes: tuple[int, int] = (0, 3)
    suffixes: tuple[int, int] = (0, 3)
    steps: list[CraftStep] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    needs_advanced_copy: bool = False


def _tier_factor(tier: int | None) -> float:
    if tier is None:
        return 0.65
    if tier <= 2:
        return 1.0
    if tier <= 4:
        return 0.8
    if tier <= 6:
        return 0.55
    return 0.35


def _rating(importance: int, tier: int | None) -> str:
    if importance == 0:
        return "unnötig"
    f = _tier_factor(tier)
    if tier is None:
        return "gut" if importance >= 2 else "ok"
    return "top" if f >= 1 else ("gut" if f >= 0.8 else ("ok" if f >= 0.55 else "schwach"))


def _row(slot: str | None, a: Affix) -> AffixRow:
    text = " / ".join(a.lines) if a.lines else (T("Unaufgedeckter Desecrated-Mod") if a.unrevealed else "")
    if a.unrevealed:
        label, imp = T("Desecrated (noch verdeckt)"), 2
    elif "mark of the abyssal lord" in text.lower():
        label, imp = "Mark of the Abyssal Lord", 1
    else:
        label, imp = classify(slot, text)
        # Hybrid-Mods: die wichtigere Zeile zählt
        for ln in a.lines[1:]:
            l2, i2 = classify(slot, ln)
            if i2 > imp:
                label, imp = l2, i2
    side = {"prefix": "P", "suffix": "S", "implicit": "I", "unique": "U"}.get(a.kind, "?")
    return AffixRow(side, a.tier, text, label, imp, _rating(imp, a.tier), a.roll_pct, a.source, a.unrevealed)


# Wichtigste Mods je Slot (bringen einen Bonus auf das Potenzial)
_WEAPON_KEYS = (T("%-Phys"), T("Flacher Schaden"), T("+Skill-Level"), T("Zauberschaden"), T("Diener-Schaden"))
_KEY = {
    "bow": _WEAPON_KEYS, "weapon": _WEAPON_KEYS,
    "quiver": (T("Flacher Schaden auf Angriffe"), T("Angriffstempo"), T("+Skill-Level")),
    "boots": (T("Bewegungstempo"), T("Leben")),
    "body": (T("Leben"), T("Verteidigung")),
    "ring": (T("Leben"), T("Flacher Schaden auf Angriffe"), T("Alle Res")),
    "amulet": (T("+Skill-Level"), T("Leben"), "Spirit"),
}


def _base_fit(item: Item) -> tuple[float, str]:
    slot = item.slot
    if slot in ARMOUR | {"offhand"}:
        vals = {"def_armour": item.armour, "def_evasion": item.evasion, "def_es": item.energy_shield}
        own = [k for k, v in vals.items() if v]
        good = [k for k in own if B.WEIGHTS[k][1] > 0.012]
        if own and not good:
            return 0.5, T("Die Verteidigung dieser Basis passt nicht zu deiner Klasse")
        return (1.0 if len(good) == len(own) else 0.75), ""
    return 1.0 if slot in JEWELLERY else 0.9, ""


def _ilvl_fit(item: Item, level: int) -> tuple[float, str]:
    il = item.item_level
    if not il:
        return 1.0, ""
    if level >= B.MAPS_LEVEL:
        if il >= 81:
            return 1.0, T("Itemlevel {}: alle Mod-Stufen möglich", il)
        if il >= 75:
            return 0.9, T("Itemlevel {}: fast alle Mod-Stufen möglich", il)
        if il >= 65:
            return 0.7, T("Itemlevel {}: die höchsten Stufen fehlen – für Endgame lieber 75+", il)
        return 0.5, T("Itemlevel {} ist für Maps niedrig – nur obere Mittelklasse möglich", il)
    if il >= level:
        return 1.0, T("Itemlevel {}", il)
    return 0.8, T("Itemlevel {} (unter deinem Level)", il)


_QUALITY = {"bow": "Blacksmith's Whetstone", "helmet": "Armourer's Scrap", "body": "Armourer's Scrap",
            "gloves": "Armourer's Scrap", "boots": "Armourer's Scrap", "offhand": "Armourer's Scrap",
            "weapon": "Blacksmith's Whetstone"}


def _quality_orb(item: Item) -> str:
    """Zauberwaffen brauchen einen anderen Orb als Waffen mit eigenem Schaden."""
    return "Arcanist's Etcher" if item.slot == "weapon" and not item.is_martial else _QUALITY[item.slot]
_MAX_SOCKETS = {"bow": 2, "body": 2, "helmet": 1, "gloves": 1, "boots": 1, "weapon": 1, "offhand": 1}


def _bone(item: Item) -> str | None:
    kind = {"bow": "Jawbone", "weapon": "Jawbone", "quiver": "Jawbone", "ring": "Collarbone", "amulet": "Collarbone",
            "belt": "Collarbone", "jewel": "Cranium"}.get(item.slot or "")
    if item.slot in ARMOUR:
        kind = "Rib"
    if not kind:
        return None
    if kind == "Cranium":
        return "Preserved Cranium"
    if item.item_level and item.item_level <= 64:
        return T("Gnawed oder Preserved {}", kind)
    return T("Preserved {} (Ancient {} für höhere Stufen)", kind, kind)


_RES_ESS = {"fire": ("Insulation", T("Feuer")), "cold": ("Thawing", T("Kälte")), "lightning": ("Grounding", T("Blitz"))}


def _res_essence(res: dict, cap: int = 75) -> tuple[str, str] | None:
    """Essenz für die Resistenz, die dir am meisten fehlt – keine, wenn alle am Cap sind."""
    if not res:
        return None
    el = min(("fire", "cold", "lightning"), key=lambda e: res.get(f"res_{e}", 0))
    if res.get(f"res_{el}", 0) >= cap:
        return None
    return f"Greater Essence of {_RES_ESS[el][0]}", _RES_ESS[el][1]


def _ess_step(slot: str, name: str, why: str = "", prefix: str = "") -> CraftStep | None:
    """Schritt für eine Essenz – Text und Wertebereich kommen aus den Spieldaten."""
    m = ES.mod(slot, name)
    if m is None:
        return None
    side = "Prefix" if m["type"] == "P" else "Suffix"
    text = T("{} als {}", m['text'], side) + (f" – {why}" if why else "")
    return CraftStep(prefix + name, text, [name])


def _essences(item: Item, rows: list[AffixRow], level: int, res: dict) -> list[CraftStep]:
    """Passende Essenz für ein magisches Item (macht es rare und garantiert einen Mod)."""
    labels = {r.label for r in rows}
    slot = item.slot or ""
    out: list[CraftStep] = []

    def add(name: str, why: str = "") -> None:
        st = _ess_step(slot, name, why, T("oder ") if out else "")
        if st:
            out.append(st)

    if slot in ("bow", "weapon"):
        side = T("macht das Item rare und garantiert einen passenden Mod")
        for name in SW.essence_names(PR.arch(), PR.element())[:2]:
            out.append(CraftStep((T("oder ") if out else "") + name, side, [name]))
    elif slot == "quiver":
        out.append(CraftStep(T("Regal Orb statt Essenz"), T("Für Köcher gibt es nur Greater Battle (Accuracy) – das lohnt nicht"), ["Regal Orb"]))
    elif slot in ARMOUR or slot in JEWELLERY:
        if T("Leben") not in labels:
            if not _ess_step(slot, "Greater Essence of the Body"):
                add("Essence of the Body", T("Greater gibt es für diesen Slot nicht"))
            else:
                add("Greater Essence of the Body")
        ess = _res_essence(res)
        if ess:
            add(ess[0], T("die Resistenz, die dir gerade am meisten fehlt ({})", ess[1]))
    return out


def analyze(item: Item, level: int, res: dict | None = None) -> CraftReport | None:
    """Crafting-Bericht für Ausrüstung. None für Gems, Runen, Flasks und Charms."""
    res = res or {}
    slot = item.slot
    if slot is None or slot in ("charm", "life_flask", "mana_flask"):
        return None
    rarity = (item.rarity or "").lower()

    if rarity == "unique":
        rep = CraftReport("Unique", None, T("Unique: Mods lassen sich nicht craften"))
        if slot in _QUALITY and item.quality < 20:
            rep.steps.append(CraftStep(T("Qualität auf 20 % ({} % jetzt)", item.quality), "", [_quality_orb(item)]))
        if slot in _MAX_SOCKETS and item.sockets < _MAX_SOCKETS[slot] and not item.corrupted:
            rep.steps.append(CraftStep(T("Sockel hinzufügen, falls noch möglich, und Runen rein"),
                                       T("{} Sockel jetzt", item.sockets), ["Artificer's Orb"]))
        if not item.corrupted:
            rep.steps.append(CraftStep(T("Divine Orb, falls die Werte schlecht gerollt sind"),
                                       T("Würfelt nur die Zahlen neu"), ["Divine Orb"]))
        return rep

    fit, fit_txt = _base_fit(item)
    ilf, il_txt = _ilvl_fit(item, level)
    rep = CraftReport("Mittel", None, "")
    for t in (fit_txt, il_txt):
        if t:
            rep.facts.append(t)

    if rarity == "normal":
        score = int(45 * fit * ilf)
        rep.score = score
        rep.potential = _label(score)
        rep.headline = T("Weiße Basis – das Ergebnis ist Glückssache") if fit >= 0.7 else T("Basis passt nicht gut")
        if fit < 0.5:
            rep.steps.append(CraftStep(T("Nicht investieren"), T("Für deinen Build gibt es bessere Basen")))
            return rep
        if slot in _QUALITY:
            rep.steps.append(CraftStep(T("Qualität auf 20 %"), T("Zuerst, solange das Item weiß ist"), [_quality_orb(item)]))
        rep.steps.append(CraftStep("Orb of Transmutation", T("Weiß → Blau mit einem Mod"), ["Orb of Transmutation"]))
        rep.steps.append(CraftStep("Orb of Augmentation", T("Zweiter Mod – nur weitermachen, wenn ein guter Mod dabei ist"),
                                   ["Orb of Augmentation"]))
        rep.steps.append(CraftStep(T("Dann mit Strg+D neu prüfen"), T("Der Helfer schlägt dir die passende Essenz vor")))
        return rep

    if not item.has_affix_info:
        rep.needs_advanced_copy = True
        rep.potential, rep.headline = "?", T("Für die Mod-Analyse fehlen die Prefix/Suffix-Angaben")
        rep.notes.append(T("Schalte in den Einstellungen „Erweiterte Kopie“ ein, dann stehen Prefix, Suffix und Stufe im Text"))
        return rep

    rows = [_row(slot, a) for a in item.affixes if a.kind in ("prefix", "suffix", "implicit")]
    rep.rows = rows
    pre = [r for r in rows if r.side == "P"]
    suf = [r for r in rows if r.side == "S"]
    max_side = 1 if rarity == "magic" else 3
    rep.prefixes, rep.suffixes = (len(pre), max_side), (len(suf), max_side)
    mods = pre + suf

    w = {3: 1.0, 2: 0.7, 1: 0.3, 0: 0.0}
    good = sum(w[r.importance] * _tier_factor(r.tier) for r in mods)
    keys = _KEY.get(slot or "", ())
    key_hits = [r for r in mods if r.label in keys and (r.tier is None or r.tier <= 3)]
    bonus = min(1.0, 0.5 * len(key_hits))
    open_slots = 0 if item.corrupted else (3 - len(pre)) + (3 - len(suf))
    fractured_bad = sum(1 for r in mods if r.source == "fractured" and r.importance == 0)
    # offene Slots eines magischen Items werden zufällig gefüllt – zählen weniger als bei einem Rare
    open_value = 0.35 if rarity == "magic" else 0.55
    raw = good + bonus + open_value * open_slots - 0.3 * fractured_bad
    score = max(0, min(100, int(raw / 6 * 100 * fit * ilf)))
    if rarity == "magic" and keys:
        if not key_hits:
            score = min(score, 44)        # ohne starken Schlüssel-Mod lohnt eine magische Basis kaum
        else:                             # ein Top-Schlüssel-Mod ist genau das, was man als Basis sucht
            best = min((r.tier or 3) for r in key_hits)
            score = max(score, int((72 if best <= 2 else 62) * fit * ilf))
    rep.score = score
    rep.potential = _label(score)

    bad = [r for r in mods if r.importance == 0 and r.source != "fractured"]
    top = [r for r in mods if r.rating == "top" and r.importance >= 2]
    has_essence = any(r.source == "crafted" for r in mods)
    has_desecrated = any(r.source == "desecrated" or r.unrevealed for r in mods)
    unrevealed = any(r.unrevealed for r in mods)
    has_fractured = any(r.source == "fractured" for r in mods)

    if item.corrupted:
        rep.potential, rep.score = "Keins", 0
        rep.headline = T("Korrumpiert – kein Crafting mehr möglich")
        rep.notes.append(T("Nur noch tragen oder verkaufen"))
        return rep

    if top:
        rep.headline = T("Starke Basis: ") + ", ".join(f"{r.label} ({_tier_txt(r)})" for r in top[:3])
    elif any(r.importance >= 2 for r in mods):
        rep.headline = T("Brauchbare Mods, aber keine Top-Stufen")
    else:
        rep.headline = T("Kaum Mods, die dein Build braucht")

    if has_essence:
        rep.notes.append(T("Hat schon einen Essenz-Mod – eine zweite Essenz geht nicht"))
    if has_fractured:
        rep.notes.append(T("Hat einen fractured Mod – keine Forgemarks mehr möglich"))
    if has_desecrated and not unrevealed:
        rep.notes.append(T("Schon desecrated – ein zweites Mal geht nicht"))

    # ---------------------------------------------------------- Schritte
    if rarity == "magic":
        if not any(r.importance >= 2 for r in mods) and fit >= 0.5:
            rep.steps.append(CraftStep(T("Lohnt kaum"), T("Keiner der Mods hilft dir – lieber eine neue Basis nehmen")))
            return rep
        if len(mods) < 2:
            rep.steps.append(CraftStep("Optional: Orb of Augmentation", T("Füllt den freien Magic-Slot. Kommt Müll, trotzdem mit der Essenz weitermachen"), ["Orb of Augmentation"]))
        if slot in _QUALITY and item.quality < 20:
            rep.steps.insert(0, CraftStep(T("Qualität auf 20 % ({} % jetzt)", item.quality), "",
                                          [_quality_orb(item)]))
        rep.steps += _essences(item, rows, level, res)
        rep.steps.append(CraftStep(T("Danach als Rare weiter"), T("Mit Strg+D neu prüfen – der Helfer zeigt dann Exalts, Omen und Desecraten")))
        return rep

    # Rare
    if unrevealed:
        rep.steps.append(CraftStep(T("Am Well of Souls aufdecken"), T("1 aus 3 Mods wählen. Gefällt keiner: Omen of Abyssal Echoes für eine zweite Auswahl"), ["Omen of Abyssal Echoes"]))
    total = len(mods)
    if open_slots > 0:
        want_side, why = _want_side(slot, pre, suf, res, level)
        omen = "Omen of Sinistral Exaltation" if want_side == "P" else "Omen of Dextral Exaltation"
        side_de = "Prefix" if want_side == "P" else "Suffix"
        bone = _bone(item)
        if total <= 4 or has_desecrated or not bone:
            keep = T(" Lass danach einen Slot frei fürs Desecraten.") if (not has_desecrated and bone and total <= 4) else ""
            rep.steps.append(CraftStep(T("Exalted Orb mit {}", omen),
                                       T("Neuer Mod landet sicher als {} ({}).{}", side_de, why, keep),
                                       ["Exalted Orb", omen]))
        if total == 5 and not has_desecrated and bone:
            rep.steps.append(CraftStep(T("Desecraten: {}", bone), T("Füllt den letzten freien Slot. Am Well of Souls aus 3 Mods den besten nehmen"), [bone.split(" (")[0], "Omen of Abyssal Echoes"]))
    if bad:
        for r in bad[:2]:
            side = "Prefix" if r.side == "P" else "Suffix"
            omen = "Omen of Sinistral Annulment" if r.side == "P" else "Omen of Dextral Annulment"
            same = [x for x in (pre if r.side == "P" else suf)]
            risk = "" if len(same) == 1 else T(" – trifft zufällig einen deiner {} {}es", len(same), side)
            rep.steps.append(CraftStep(T("Schwachen Mod loswerden: {}", r.label),
                                       T("Orb of Annulment mit {}{}", omen, risk), ["Orb of Annulment", omen]))
        if not has_fractured:
            rep.steps.append(CraftStep(T("Alternative: Reforging (League)"),
                                       T("Forgemark auf den schwachen Mod, bei Varric reforgen. Ergebnis zufällig und danach fest – nur "
                                         "ein Versuch pro Item"), ["Forgemark"]))
    if open_slots == 0 and not bad and not unrevealed:
        rep.potential = "Fertig"
        rep.steps.append(CraftStep(T("Fertig ausgebaut"), T("Alle Slots sind mit nützlichen Mods belegt")))
        weak = sorted((r for r in mods if r.importance <= 1), key=lambda r: (r.importance, -(r.tier or 0)))
        if weak:
            rep.notes.append(T("Schwächste Mods: ") + ", ".join(f"{r.label} ({_tier_txt(r)})" for r in weak[:2]))

    # Feinschliff
    if slot in _QUALITY and item.quality < 20:
        rep.steps.append(CraftStep(T("Qualität auf 20 % ({} % jetzt)", item.quality), "", [_quality_orb(item)]))
    if slot in _MAX_SOCKETS and item.sockets < _MAX_SOCKETS[slot]:
        rune = T("eine Schadens-Rune") if slot in ("bow", "weapon") else T("Resistenz-Runen, wo dir Res fehlt")
        rep.steps.append(CraftStep(T("Sockel hinzufügen, falls noch möglich"),
                                   T("{} Sockel jetzt – dann {} rein", item.sockets, rune), ["Artificer's Orb"]))
    low_roll = [r for r in mods if r.importance >= 2 and r.roll is not None and r.roll < 0.4
                and (r.tier is None or r.tier <= 4)]
    if low_roll and open_slots == 0:
        rep.steps.append(CraftStep("Divine Orb", T("Würfelt die Zahlen neu – lohnt bei: ")
                                   + ", ".join(r.label for r in low_roll[:3]), ["Divine Orb"]))
    return rep


def _want_side(slot: str | None, pre: list[AffixRow], suf: list[AffixRow], res: dict,
               level: int) -> tuple[str, str]:
    """Auf welche Seite soll der nächste Exalt? (Seite, Begründung)"""
    p_txt, s_txt = ((T("Prefixes: Schaden"), T("Suffixes: Tempo, Krit")) if slot in ("bow", "weapon", "quiver") else
                    (T("Prefixes: Leben, Verteidigung"), T("Suffixes: Resistenzen, Attribute")))
    if len(pre) >= 3:
        return "S", T("Prefixes sind voll – {}", s_txt)
    if len(suf) >= 3:
        return "P", T("Suffixes sind voll – {}", p_txt)
    if slot in ("bow", "weapon"):
        return "P", p_txt
    if slot == "quiver":
        return ("P", p_txt) if len(pre) <= len(suf) else ("S", s_txt)
    target = B.res_target(level)
    gaps = [e for e in ("fire", "cold", "lightning") if res and res.get(f"res_{e}", 0) < target]
    if gaps:
        return "S", T("dir fehlen noch Resistenzen – ") + s_txt
    good_p = sum(1 for r in pre if r.importance >= 2)
    good_s = sum(1 for r in suf if r.importance >= 2)
    return ("P", p_txt) if good_p <= good_s else ("S", s_txt)


def _tier_txt(r: AffixRow) -> str:
    return f"{r.side}{r.tier}" if r.tier else r.side


def _label(score: int) -> str:
    if score >= 65:
        return "Hoch"
    if score >= 45:
        return "Mittel"
    if score >= 25:
        return "Gering"
    return "Kaum"


def to_dict(rep: CraftReport | None) -> dict | None:
    if rep is None:
        return None
    return {
        "potential": rep.potential, "score": rep.score, "headline": rep.headline, "facts": rep.facts,
        "prefixes": list(rep.prefixes), "suffixes": list(rep.suffixes), "notes": rep.notes,
        "needs_advanced_copy": rep.needs_advanced_copy,
        "rows": [{"side": r.side, "tier": r.tier, "text": r.text, "label": r.label, "importance": r.importance,
                  "rating": r.rating, "roll": None if r.roll is None else round(r.roll, 2), "source": r.source,
                  "unrevealed": r.unrevealed} for r in rep.rows],
        "steps": [{"title": s.title, "detail": s.detail, "currency": s.currency} for s in rep.steps],
    }


# ------------------------------------------------------------- Nachschlagen

GUIDE_RULES = [
    T("Essenz oder Regal Orb – nicht beides. Normale und Greater Essenzen wirken nur auf blaue Items."),
    T("Nur ein Essenz-Mod pro Item. Perfect Essences wirken auf Rares und ersetzen einen Mod."),
    T("Vor dem Desecraten einen Slot frei lassen. Bei 6 Mods fliegt sonst ein zufälliger raus."),
    T("Pro Item geht nur ein Desecrate."),
    T("Schlechter Mod? Sofort Orb of Annulment mit Sinistral/Dextral-Annulment-Omen, bevor du weiter "
      "exaltest."),
    T("Reforging (Forgemark): Ergebnis ist zufällig und fest. Danach gehen keine Forgemarks mehr."),
    T("Vaal Orb nur ganz am Ende – danach ist kein Crafting mehr möglich."),
]

GUIDE_NAMES = [
    (T("Qualität"), T("Blacksmith's Whetstone (Waffen), Armourer's Scrap (Rüstung)")),
    (T("Weiß → Blau"), "Orb of Transmutation, Orb of Augmentation"),
    (T("Blau → Rare"), T("Greater Essence (garantierter Mod) oder Regal Orb (zufällig)")),
    (T("Mods hinzufügen"), T("Exalted Orb; Omen of Sinistral/Dextral Exaltation steuert Prefix/Suffix")),
    (T("Mods entfernen"), "Orb of Annulment; Omen of Sinistral/Dextral Annulment"),
    (T("Desecraten"), T("Jawbone (Waffe, Köcher), Rib (Rüstung), Collarbone (Ring, Amulett, Gürtel), Preserved Cranium "
                     "(Jewel). Gnawed bis Itemlevel 64, Preserved immer, Ancient = höhere Stufen")),
    (T("Desecraten steuern"), "Omen of Sinistral/Dextral Necromancy, Omen of Abyssal Echoes, Omen of Light"),
    (T("Aufdecken"), T("Well of Souls – auf dem Atlas nach dem ersten Abyss, oder Akt 2: Mastodon Badlands → Lightless "
                    "Passage")),
    (T("Feinschliff"), T("Artificer's Orb (Sockel), Runen, Divine Orb (Werte)")),
    (T("Essenzen Waffe"), T("Abrasion (Phys), Electricity (Blitz), Haste (Tempo), Seeking (Krit)")),
    (T("Essenzen Rüstung/Schmuck"), T("Body (Leben), Thawing/Insulation/Grounding (Kälte/Feuer/Blitz-Res), Enhancement (Verteidigung "
                                   "%), Infinite (Attribute), Opulence (Rarity)")),
]


def guide() -> dict:
    """Anleitung zum Nachschlagen."""
    ess = SW.essence_names(PR.arch(), PR.element())[0]
    steps = [
        (T("Gute Basis suchen"), T("Weißes oder blaues Item, das du gerade tragen kannst. Je höher das Itemlevel, desto bessere "
                                "Mods sind möglich.")),
        ("Orb of Transmutation", T("Macht das weiße Item blau, mit einem Mod.")),
        ("Orb of Augmentation", T("Fügt den zweiten Mod hinzu. Ist keiner davon nützlich, nimm eine andere Basis.")),
        (T("{} oder Regal Orb", ess.replace('Greater ', '')), T("Macht es gelb. Die Essenz garantiert einen Mod, der Regal Orb wählt zufällig. Nicht beides.")),
        ("Exalted Orb", T("Fügt einen weiteren Mod hinzu, bis zu 6. In der Kampagne lieber aufheben.")),
        ("Artificer's Orb", T("Gibt dem Teil einen Sockel für eine Rune.")),
    ]
    return {"title": T("Dein erstes Item verbessern"), "steps": steps, "rules": GUIDE_RULES, "names": GUIDE_NAMES}
