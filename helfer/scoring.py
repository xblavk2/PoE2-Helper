"""Bewertet Items für den Build und vergleicht sie mit der getragenen Ausrüstung."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import basis as B
from .itemparse import Item, SLOT_NAMES
from .sprache import T, anfang, prozent, zahl

ARMOUR_SLOTS = {"helmet", "body", "gloves", "boots", "offhand"}
ELEMENTS = ("physical", "fire", "cold", "lightning", "chaos")

# (Regex, Funktion(match) -> {stat: wert}, gilt_für)
# gilt_für: "all", "nonweapon" (nicht auf dem Bogen, dort steckt es schon in den DPS),
#           "nonarmour" (nicht auf Rüstungsteilen, dort steckt es schon im Grundwert)
_RULES: list[tuple[re.Pattern, callable, str]] = []


def _rule(pattern: str, scope: str = "all"):
    def deco(fn):
        _RULES.append((re.compile(pattern, re.I), fn, scope))
        return fn
    return deco


def _avg(m, a=1, b=2):
    return (float(m.group(a)) + float(m.group(b))) / 2


@_rule(r"^adds (\d+) to (\d+) (physical|fire|cold|lightning|chaos) damage to attacks$")
def _(m):
    return {f"atk_{m.group(3).lower()}": _avg(m)}


@_rule(r"^adds (\d+) to (\d+) (physical|fire|cold|lightning|chaos) damage$", "nonweapon")
def _(m):
    return {f"atk_{m.group(3).lower()}": _avg(m)}


@_rule(r"^\+?(\d+) to level of all ([a-z ]+?) ?skills$")
def _(m):
    """Zählt nur die Skill-Arten, die der Build nutzt (B.LEVEL_KINDS)."""
    return {"proj_lvl": float(m.group(1))} if m.group(2).lower() in B.LEVEL_KINDS else {}


@_rule(r"^gain (\d+)% of (?:physical )?damage as extra (?:physical|fire|cold|lightning|chaos) damage$")
def _(m):
    return {"extra_dmg": float(m.group(1))}


@_rule(r"^(\d+)% increased spell damage$")
def _(m):
    return {"spell_inc": float(m.group(1))}


@_rule(r"^(\d+)% more spell damage$")
def _(m):
    return {"spell_more": float(m.group(1))}


@_rule(r"^(\d+)% increased spell physical damage$")
def _(m):
    return {"spell_phys_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased cast speed$")
def _(m):
    return {"cast_speed": float(m.group(1))}


@_rule(r"^(\d+)% increased critical (?:hit chance for spells|spell damage bonus)$")
def _(m):
    return {"crit_spell": float(m.group(1))}


@_rule(r"^(\d+)% increased (fire|chaos) damage$")
def _(m):
    return {f"{m.group(2).lower()}_inc": float(m.group(1))}


@_rule(r"^(?:minions|allies in your presence) deal (\d+)% increased damage$")
def _(m):
    return {"minion_inc": float(m.group(1))}


@_rule(r"^minions have (\d+)% increased maximum life$")
def _(m):
    return {"minion_life": float(m.group(1))}


@_rule(r"^(\d+)% increased spirit$")
def _(m):
    return {"spirit_pct": float(m.group(1))}


@_rule(r"^(\d+)% increased block chance$", "nonarmour")
def _(m):
    return {"block": float(m.group(1))}


@_rule(r"^bow attacks fire (?:an|(\d+)) additional arrows?$")
def _(m):
    return {"extra_arrow": float(m.group(1) or 1)}


@_rule(r"^(?:bow attacks have )?\+?(\d+)% surpassing chance to fire an additional (?:arrow|projectile)$")
def _(m):
    return {"extra_arrow": float(m.group(1)) / 100}


@_rule(r"^(\d+)% increased attack speed$", "nonweapon")
def _(m):
    return {"atk_speed": float(m.group(1))}


@_rule(r"^(\d+)% increased attack speed with bows$")
def _(m):
    return {"atk_speed": float(m.group(1))}


@_rule(r"^(\d+)% increased damage with bow(?: skill)?s$")
def _(m):
    return {"bow_dmg": float(m.group(1))}


@_rule(r"^(\d+)% increased lightning damage$")
def _(m):
    return {"lightning_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased cold damage$")
def _(m):
    return {"cold_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased elemental damage(?: with attacks)?$")
def _(m):
    return {"ele_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased projectile damage$")
def _(m):
    return {"proj_dmg": float(m.group(1))}


@_rule(r"^(\d+)% increased (?:projectile|arrow) speed$")
def _(m):
    return {"proj_speed": float(m.group(1))}


@_rule(r"^(\d+)% increased physical damage$", "nonweapon")
def _(m):
    return {"phys_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased critical hit chance(?: for attacks)?$", "nonweapon")
def _(m):
    return {"crit_inc": float(m.group(1))}


@_rule(r"^(\d+)% increased critical damage bonus(?: for attack damage)?$")
def _(m):
    return {"crit_dmg": float(m.group(1))}


@_rule(r"^\+?(\d+) to accuracy rating$")
def _(m):
    return {"accuracy": float(m.group(1))}


@_rule(r"^\+?(\d+) to maximum life$")
def _(m):
    return {"life": float(m.group(1))}


@_rule(r"^(\d+)% increased maximum life$")
def _(m):
    return {"life_pct": float(m.group(1))}


@_rule(r"^([\d.]+) life regeneration per second$")
def _(m):
    return {"life_regen": float(m.group(1))}


@_rule(r"^gain (\d+) life per enemy killed$")
def _(m):
    return {"life_kill": float(m.group(1))}


@_rule(r"^\+?(\d+) to maximum mana$")
def _(m):
    return {"mana": float(m.group(1))}


@_rule(r"^(\d+)% increased mana regeneration rate$")
def _(m):
    return {"mana_regen": float(m.group(1))}


@_rule(r"^gain (\d+) mana per enemy killed$")
def _(m):
    return {"mana_kill": float(m.group(1))}


@_rule(r"^gain (\d+) mana per enemy hit with attacks$")
def _(m):
    return {"mana_hit": float(m.group(1))}


@_rule(r"^\+?(\d+)% to (fire|cold|lightning|chaos) resistance$")
def _(m):
    return {f"res_{m.group(2).lower()}": float(m.group(1))}


@_rule(r"^\+?(\d+)% to all elemental resistances$")
def _(m):
    v = float(m.group(1))
    return {"res_fire": v, "res_cold": v, "res_lightning": v}


@_rule(r"^\+?(\d+)% to (fire|cold|lightning|chaos) and (fire|cold|lightning|chaos) resistances$")
def _(m):
    v = float(m.group(1))
    return {f"res_{m.group(2).lower()}": v, f"res_{m.group(3).lower()}": v}


_ATTR = {"strength": "str", "dexterity": "dex", "intelligence": "int"}


@_rule(r"^\+?(\d+) to (strength|dexterity|intelligence)$")
def _(m):
    return {_ATTR[m.group(2).lower()]: float(m.group(1))}


@_rule(r"^\+?(\d+) to (strength|dexterity|intelligence) and (strength|dexterity|intelligence)$")
def _(m):
    v = float(m.group(1))
    return {_ATTR[m.group(2).lower()]: v, _ATTR[m.group(3).lower()]: v}


@_rule(r"^\+?(\d+) to all attributes$")
def _(m):
    v = float(m.group(1))
    return {"str": v, "dex": v, "int": v}


@_rule(r"^\+?(\d+) to spirit$")
def _(m):
    return {"spirit": float(m.group(1))}


@_rule(r"^(\d+)% increased movement speed$")
def _(m):
    return {"move": float(m.group(1))}


@_rule(r"^\+?(\d+) to evasion rating$", "nonarmour")
def _(m):
    return {"eva_flat": float(m.group(1))}


@_rule(r"^(\d+)% increased evasion rating$", "nonarmour")
def _(m):
    return {"eva_pct": float(m.group(1))}


@_rule(r"^\+?(\d+) to maximum energy shield$", "nonarmour")
def _(m):
    return {"es_flat": float(m.group(1))}


@_rule(r"^(\d+)% increased rarity of items found$")
def _(m):
    return {"rarity": float(m.group(1))}


@_rule(r"^(?:\+?(\d+) to stun threshold|(\d+)% increased stun threshold)$")
def _(m):
    return {"stun": float(m.group(1) or m.group(2) or 0) * (1 if m.group(1) else 5)}


@_rule(r"^(\d+)% of (?:flask )?recovery applied instantly$")
def _(m):
    return {"flask_instant": float(m.group(1))}


@_rule(r"^(\d+)% increased amount recovered$")
def _(m):
    return {"flask_amount": float(m.group(1))}


@_rule(r"^(\d+)% increased (?:charges|charges gained|maximum charges)$")
def _(m):
    return {"flask_charges": float(m.group(1))}


def mod_stats(text: str, is_weapon: bool = False, is_armour: bool = False) -> dict[str, float]:
    """Werte einer einzelnen Mod-Zeile; Werte, die der Build gar nicht nutzt, fallen weg."""
    text = text.strip()
    for rx, fn, scope in _RULES:
        if (scope == "nonweapon" and is_weapon) or (scope == "nonarmour" and is_armour):
            continue
        m = rx.match(text)
        if m:
            return {k: v for k, v in fn(m).items() if k not in B.IGNORE_STATS}
    return {}


def extract_stats(item: Item) -> dict[str, float]:
    """Alle für den Build relevanten Werte eines Items."""
    stats: dict[str, float] = {}
    is_weapon = item.slot == "bow" or item.is_martial
    is_armour = item.slot in ARMOUR_SLOTS
    for mod in item.mods:
        for k, v in mod_stats(mod.text, is_weapon, is_armour).items():
            stats[k] = stats.get(k, 0.0) + v
    if item.spirit and B.MODEL["kind"] == "minion":
        stats["spirit"] = stats.get("spirit", 0.0) + item.spirit
    if is_armour:
        if item.evasion:
            stats["def_evasion"] = float(item.evasion)
        if item.energy_shield:
            stats["def_es"] = float(item.energy_shield)
        if item.armour:
            stats["def_armour"] = float(item.armour)
    return stats


def bow_dps(item: Item) -> dict[str, float]:
    """DPS je Schadensart laut Kopfzeilen des Bogens."""
    out: dict[str, float] = {}
    aps = item.aps or 1.0
    if item.phys_dmg:
        out["physical"] = sum(item.phys_dmg) / 2 * aps
    for el, (lo, hi) in item.ele_dmg.items():
        out[el] = out.get(el, 0.0) + (lo + hi) / 2 * aps
    return out


_FLASK_TIER = {name.lower(): i for i, (name, _lvl) in enumerate(B.FLASK_TIERS)}


def flask_tier(item: Item) -> int:
    base = (item.base or item.name).lower()
    for name, idx in _FLASK_TIER.items():
        if base.startswith(name) or f" {name} " in f" {base} ":
            return idx
    return 0


@dataclass
class Reason:
    text: str
    value: float          # Beitrag zum Score (positiv = besser)


@dataclass
class Evaluation:
    item: Item
    slot: str | None
    slot_label: str
    verdict: str            # upgrade, sidegrade, worse, first, unsuitable, info
    headline: str
    score_new: float = 0.0
    score_old: float | None = None
    pros: list[Reason] = field(default_factory=list)
    cons: list[Reason] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    compared_with: str | None = None
    match: object | None = None     # BuildCheck (passt es zur Spielweise?)
    tips: list[str] = field(default_factory=list)   # Crafting, Behalten, Gems, Runen …
    craft: object | None = None     # CraftReport (Crafting-Potenzial und nächste Schritte)
    value_note: str = ""            # z. B. „Slot-Wert +24 % gegenüber dem alten Teil“


def _fmt(v: float) -> str:
    if abs(v - round(v)) < 0.05:
        return f"{int(round(v))}"
    return zahl(f"{v:.1f}")


def _mit(v: float, key: str) -> str:
    """Wert mit Bezeichnung: „12 % Feuerresistenz“, im Englischen „12% fire resistance“."""
    label = B.LABELS.get(key, key)
    return f"{prozent(_fmt(v))}{label[1:]}" if label.startswith("%") else f"{_fmt(v)} {label}"


def _stat_contrib(stat: str, new: float, old: float, level: int, res_totals_old: dict, res_totals_new: dict) -> float:
    w = B.weight(stat, level)
    if stat.startswith("res_"):
        target = B.res_target(level)
        t_old = res_totals_old.get(stat, 0.0)
        t_new = res_totals_new.get(stat, 0.0)
        useful = min(t_new, target) - min(t_old, target)
        over = max(t_new - target, 0) - max(t_old - target, 0)
        return w * useful + w * B.RES_OVERCAP_FACTOR * over
    return w * (new - old)


def gear_totals(equipped: dict[str, Item], stats_cache=None) -> dict[str, float]:
    tot: dict[str, float] = {}
    for it in equipped.values():
        if it is None:
            continue
        st = extract_stats(it)
        for k, v in st.items():
            tot[k] = tot.get(k, 0.0) + v
    return tot


# ------------------------------------------------------------- Schadensmodell
_DMG_TYPES = ("physical", "fire", "cold", "lightning", "chaos", "elemental")


def damage_index(items, level: int) -> float:
    """Schadensindex der ganzen Ausrüstung in „gewichteten DPS“.

    Pro Pfeil zählt der Schaden des Bogens plus der flache Schaden zu Angriffen von Köcher, Ringen,
    Handschuhen usw. Das Ganze mal Angriffe pro Sekunde (Bogen × %-Angriffstempo vom Gear), mal
    Skill-Level und Extra-Pfeile. %-Schaden vom Gear addiert sich zum angenommenen
    %-Schaden aus dem Passivbaum. Kein exakter DPS-Rechner, aber alle Teile im selben Maßstab.
    """
    items = [it for it in items if it is not None]
    if B.MODEL["kind"] != "attack":
        return _cast_index(items, level)
    bow = next((it for it in items if it.is_weapon), None)
    tot: dict[str, float] = {}
    for it in items:
        for k, v in extract_stats(it).items():
            tot[k] = tot.get(k, 0.0) + v
    hit = {t: 0.0 for t in _DMG_TYPES}
    if bow is not None:
        if bow.phys_dmg:
            hit["physical"] += sum(bow.phys_dmg) / 2
        for el, (lo, hi) in bow.ele_dmg.items():
            hit[el if el in hit else "elemental"] += (lo + hi) / 2
    for t in ("physical", "fire", "cold", "lightning", "chaos"):
        hit[t] += tot.get(f"atk_{t}", 0.0)
    tree = B.tree_inc(level)
    generic = tot.get("bow_dmg", 0.0) + tot.get("proj_dmg", 0.0)
    ele = tot.get("ele_inc", 0.0)
    typed = {"lightning": tot.get("lightning_inc", 0.0) + ele, "cold": tot.get("cold_inc", 0.0) + ele,
             "fire": ele, "elemental": ele, "physical": tot.get("phys_inc", 0.0), "chaos": 0.0}
    base = sum(B.BOW_DPS_WEIGHT.get(t, 0.5) * hit[t] * (100 + tree + generic + typed[t]) / (100 + tree)
               for t in _DMG_TYPES)
    aps = ((bow.aps if bow is not None and bow.aps else B.DEFAULT_APS)
           * (1 + tot.get("atk_speed", 0.0) / 100))
    mult = ((1 + B.BOW_PER_PROJ_LEVEL * tot.get("proj_lvl", 0.0))
            * (1 + B.BOW_PER_EXTRA_ARROW * tot.get("extra_arrow", 0.0))
            * (1 + tot.get("extra_dmg", 0.0) / 100))
    return base * aps * mult


def _cast_index(items: list, level: int) -> float:
    """Schadensindex für Zauber und Diener: Hier zählt nicht die Waffe, sondern Skill-Level und %-Schaden.
    Die Grundgröße wächst mit dem Level, damit Schaden und Leben im selben Verhältnis bleiben."""
    tot: dict[str, float] = {}
    for it in items:
        for k, v in extract_stats(it).items():
            tot[k] = tot.get(k, 0.0) + v
    el = B.MODEL["element"]
    if B.MODEL["kind"] == "minion":
        inc, speed = tot.get("minion_inc", 0.0), 0.0
    else:
        inc, speed = tot.get("spell_inc", 0.0), tot.get("cast_speed", 0.0)
        for k, stat in (("physical", "spell_phys_inc"), ("fire", "fire_inc"), ("cold", "cold_inc"),
                        ("lightning", "lightning_inc"), ("chaos", "chaos_inc")):
            inc += tot.get(stat, 0.0) * (1.0 if el == k else 0.4 if el == "any" else 0.0)
        if el in ("any", "fire", "cold", "lightning"):
            inc += tot.get("ele_inc", 0.0)
    tree = B.tree_inc(level)
    return ((5 * level + 20) * (100 + tree + inc) / (100 + tree) * (1 + speed / 100) * (1 + tot.get("spell_more", 0.0) / 100)
            * (1 + B.BOW_PER_PROJ_LEVEL * tot.get("proj_lvl", 0.0)) * (1 + tot.get("extra_dmg", 0.0) / 100))


def _other_value(new_stats: dict, old_stats: dict, level: int, tot_old: dict, tot_new: dict,
                 reasons: list | None = None) -> float:
    """Wert aller Nicht-Schadens-Werte (Leben, Resistenzen mit Deckel, Tempo, Spirit, Evasion …)."""
    total = 0.0
    for k in sorted(set(new_stats) | set(old_stats)):
        if k in B.DAMAGE_STATS:
            continue
        nv, ov = new_stats.get(k, 0.0), old_stats.get(k, 0.0)
        d = nv - ov
        if abs(d) < 0.01:
            continue
        c = _stat_contrib(k, nv, ov, level, tot_old, tot_new)
        total += c
        if reasons is not None:
            sign = "+" if d > 0 else "−"
            reasons.append(Reason(f"{sign}{_mit(abs(d), k)}",
                                  c if abs(c) > 1e-9 else (0.0005 if d > 0 else -0.0005)))
    return total


def _totals(items, extra: dict | None) -> dict[str, float]:
    tot = gear_totals({i: it for i, it in enumerate(items)})
    for k, v in (extra or {}).items():
        tot[k] = tot.get(k, 0.0) + v
    return tot


def slot_value(item: Item, rest: list, level: int, extra: dict | None = None) -> float:
    """Was ein Teil im Zusammenspiel mit der restlichen Ausrüstung wert ist (gleicher Maßstab wie der Vergleich)."""
    d = damage_index(rest + [item], level) - damage_index(rest, level)
    tot_rest = _totals(rest, extra)
    st = extract_stats(item)
    tot_with = dict(tot_rest)
    for k, v in st.items():
        tot_with[k] = tot_with.get(k, 0.0) + v
    other = _other_value(st, {}, level, tot_rest, tot_with)
    if item.slot in ("life_flask", "mana_flask"):
        other += flask_tier(item) * 20
    return d + other


def ring_target(equipped: dict[str, Item], level: int, extra: dict | None = None) -> tuple[str, Item | None]:
    """Welcher Ring ersetzt würde: ein freier Platz, sonst der schwächere im Zusammenspiel mit dem Rest."""
    r1, r2 = equipped.get("ring1"), equipped.get("ring2")
    if r1 is None or r2 is None:
        return ("ring1" if r1 is None else "ring2"), None
    others = [v for k, v in equipped.items() if k not in ("ring1", "ring2") and v is not None]
    v1 = slot_value(r1, others + [r2], level, extra)
    v2 = slot_value(r2, others + [r1], level, extra)
    return ("ring1", r1) if v1 <= v2 else ("ring2", r2)


def evaluate(item: Item, equipped: dict[str, Item], level: int, extra: dict | None = None) -> Evaluation:
    """extra: Werte außerhalb der Ausrüstung, z. B. Resistenzen aus Quest-Belohnungen.

    Prozent = Änderung des Gesamtwerts geteilt durch den Wert des alten Teils – beides mit derselben
    Rechnung (Schadensmodell + Gewichte, Resistenzen bis zum Ziel voll, darüber kaum).
    Bei Bogen und Köcher steht im Urteil die Änderung des Gesamtschadens."""
    slot = item.slot
    if slot in ("bow", "quiver", "weapon", "offhand") and item.item_class.lower() not in B.GEAR_CLASSES:
        slot = None                          # Waffe, die der Build nicht trägt
    if slot is None:
        return Evaluation(item, None, item.item_class or "Item", "unsuitable",
                          B.WRONG_ITEM,
                          warnings=[T("{} wird von {} nicht genutzt", item.item_class or T("Dieser Itemtyp"), B.BUILD_NAME)])
    if slot in ("jewel", "charm"):
        return _evaluate_standalone(item, level)

    # Gegenstück bestimmen (bei Ringen der schwächere im Zusammenspiel)
    old: Item | None
    target_slot: str
    if slot == "ring":
        target_slot, old = ring_target(equipped, level, extra)
    else:
        target_slot, old = slot, equipped.get(slot)

    rest = [v for k, v in equipped.items() if k != target_slot and v is not None]
    new_stats = extract_stats(item)
    old_stats = extract_stats(old) if old else {}

    # Resistenzsummen vorher/nachher
    tot_old = _totals(rest + ([old] if old else []), extra)
    tot_new = _totals(rest + [item], extra)

    ev = Evaluation(item, target_slot, SLOT_NAMES.get(target_slot, target_slot), "first", "")
    reasons: list[Reason] = []

    # Schaden: ganze Ausrüstung vorher/nachher
    d_old = damage_index(rest + ([old] if old else []), level)
    d_new = damage_index(rest + [item], level)
    d_diff = d_new - d_old
    dmg_pct = (d_new / d_old - 1) * 100 if d_old > 0 else None
    if dmg_pct is not None and abs(dmg_pct) >= 0.5:
        reasons.append(Reason(T("Schaden gesamt ca. {}{} %", '+' if dmg_pct >= 0 else '−', _fmt(abs(dmg_pct))), d_diff))
    if slot == "bow" or item.is_martial:
        w_name = T("Bogen") if slot == "bow" else T("Waffen")
        dps_new = sum(bow_dps(item).values())
        if old:
            dps_old = sum(bow_dps(old).values())
            if dps_old > 0 and abs(dps_new - dps_old) >= 0.5:
                pct = (dps_new / dps_old - 1) * 100
                reasons.append(Reason(T("{}-DPS {} → {} ({}{} %, ohne Gear-Schaden)", w_name, _fmt(dps_old), _fmt(dps_new), '+' if pct >= 0 else '−', _fmt(abs(pct))),
                                      0.002 if pct > 0 else -0.002))
        else:
            reasons.append(Reason(T("{}-DPS ca. {}", w_name, _fmt(dps_new)), 0.002))
    # einzelne Schadenswerte zur Info (stecken schon im Schaden gesamt)
    for k in sorted((set(new_stats) | set(old_stats)) & B.DAMAGE_STATS):
        d = new_stats.get(k, 0.0) - old_stats.get(k, 0.0)
        if abs(d) > 0.01:
            reasons.append(Reason(f"{'+' if d > 0 else '−'}{_mit(abs(d), k)}",
                                  0.001 if d > 0 else -0.001))

    other_diff = _other_value(new_stats, old_stats, level, tot_old, tot_new, reasons)
    if slot in ("life_flask", "mana_flask"):
        t_new = flask_tier(item)
        t_old = flask_tier(old) if old else 0
        other_diff += (t_new - t_old) * 20
        if old and t_new != t_old:
            reasons.append(Reason(T("Flask-Stufe {} → {}", B.FLASK_TIERS[t_old][0], B.FLASK_TIERS[t_new][0]),
                                  (t_new - t_old) * 20))
    diff = d_diff + other_diff

    ev.score_new = round(slot_value(item, rest, level, extra), 1)
    ev.score_old = round(slot_value(old, rest, level, extra), 1) if old else None
    ev.compared_with = old.title if old else None

    pros = sorted([r for r in reasons if r.value > 0.0], key=lambda r: -r.value)
    cons = sorted([r for r in reasons if r.value < 0.0], key=lambda r: r.value)
    ev.pros, ev.cons = pros[:7], cons[:7]

    # Warnungen
    if item.req_level and item.req_level > level:
        ev.warnings.append(T("Erst ab Level {} tragbar (du bist {})", item.req_level, level))
    if item.unidentified:
        ev.warnings.append(T("Nicht identifiziert – erst identifizieren, dann neu bewerten"))
    if slot == "boots" and old:
        mv_new, mv_old = new_stats.get("move", 0), old_stats.get("move", 0)
        if mv_new < mv_old:
            ev.warnings.append(T("Weniger Bewegungsgeschwindigkeit ({} % statt {} %)", _fmt(mv_new), _fmt(mv_old)))
    for el, name in (("res_fire", T("Feuer")), ("res_cold", T("Kälte")), ("res_lightning", T("Blitz")), ("res_chaos", "Chaos")):
        drop = tot_old.get(el, 0) - tot_new.get(el, 0)
        tgt = B.res_target(level)
        if drop >= 10 and tot_new.get(el, 0) < tgt and el != "res_chaos":
            after = tot_new.get(el, 0) - B.res_penalty(level)
            ev.warnings.append(T("{}resistenz sinkt um {} % (danach {} %, Ziel {} %)", name, _fmt(drop), _fmt(after), B.res_goal(level)))

    # Urteil
    if old is None:
        ev.verdict = "first"
        ev.headline = T("Freier Slot – anziehen lohnt sich (Wert {})", _fmt(ev.score_new))
        if not equipped:
            ev.headline = T("Wert {} – speichere dein Gear (Strg+Alt+D) für Vergleiche", _fmt(ev.score_new))
        return ev

    base = max(ev.score_old or 0.0, 10.0)
    rel = diff / base
    # Bei Bogen und Köcher zählt der Gesamtschaden – der Slot-Wert würde dort nur verwirren
    ev.value_note = "" if slot in ("bow", "quiver", "weapon") else _value_note(rel)

    # Überschrift: die Wirkung, die man im Spiel merkt – Schaden in %, dazu der wichtigste andere Wert
    dmg_txt = None
    if dmg_pct is not None and abs(dmg_pct) >= 1:
        dmg_txt = T("Schaden {}{} %", '+' if dmg_pct >= 0 else '−', _fmt(abs(dmg_pct)))
    others = [r for r in reasons if abs(r.value) >= 0.01 and not r.text.startswith(anfang(T("Schaden gesamt ca. {}{} %")))]
    pos = ([dmg_txt] if dmg_txt and dmg_pct > 0 else []) + [r.text for r in sorted(others, key=lambda r: -r.value)
                                                              if r.value > 0]
    neg = ([dmg_txt] if dmg_txt and dmg_pct < 0 else []) + [r.text for r in sorted(others, key=lambda r: r.value)
                                                              if r.value < 0]
    critical = slot == "boots" and old_stats.get("move", 0) > new_stats.get("move", 0)
    if rel >= 0.08 and not critical:
        ev.verdict = "upgrade"
        ev.headline = "Upgrade" + (" – " + ", ".join(pos[:2]) if pos else "")
    elif rel >= 0.08:
        ev.verdict = "sidegrade"
        ev.headline = T("Mehr Wert, aber mit Haken") + (" – " + pos[0] if pos else "")
    elif rel > -0.05:
        ev.verdict = "sidegrade"
        mix = pos[:1] + neg[:1]
        ev.headline = T("Ungefähr gleichwertig") + (" – " + ", ".join(mix) if mix else "")
    else:
        ev.verdict = "worse"
        ev.headline = T("Kein Upgrade") + (" – " + ", ".join(neg[:2]) if neg else "")
    return ev


def _value_note(rel: float) -> str:
    """Slot-Wert im Vergleich zum alten Teil – bei sehr großen Sprüngen in Worten statt Riesenzahlen."""
    if rel >= 1.5:
        return T("Slot-Wert mehr als doppelt so hoch wie beim alten Teil")
    if rel <= -0.6:
        return T("Slot-Wert weniger als halb so hoch wie beim alten Teil")
    return T("Slot-Wert {}{} % gegenüber dem alten Teil", '+' if rel >= 0 else '−', _fmt(abs(rel) * 100))


def _evaluate_standalone(item: Item, level: int) -> Evaluation:
    st = extract_stats(item)
    reasons = []
    for k, v in st.items():
        c = B.weight(k, level) * v
        if c > 0:
            reasons.append(Reason(f"+{_mit(v, k)}", c))
    reasons.sort(key=lambda r: -r.value)
    total = sum(r.value for r in reasons)
    label = "Jewel" if item.slot == "jewel" else "Charm"
    if item.slot == "jewel":
        useful = len(reasons)
        if useful >= 3:
            head = T("Gutes Jewel für dich ({} passende Werte)", useful)
            verdict = "upgrade"
        elif useful:
            head = T("Brauchbar ({} passende Werte)", useful)
            verdict = "sidegrade"
        else:
            head = T("Keine passenden Werte für den Build")
            verdict = "worse"
    else:
        head = T("Charms bewertet der Helfer nicht")
        verdict = "info"
    ev = Evaluation(item, item.slot, label, verdict, head, score_new=round(total, 1))
    ev.pros = reasons[:6]
    return ev
