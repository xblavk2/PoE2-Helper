"""Spielweisen: Bewertung für jede Klasse, ohne festen Guide.

Statt eines einzelnen Builds beschreibt eine Spielweise, womit man Schaden macht (Waffe, Zauber, Diener)
und welche Werte dafür zählen. Dazu kommen das Element und die Verteidigung, die sich aus der Klasse ergibt
(Str = Rüstung, Dex = Evasion, Int = Energy Shield). profiles.apply() setzt daraus Gewichte und Ziel-Werte.
"""
from __future__ import annotations

from . import spieldaten as SD
from .sprache import T

MARTIAL_1H = ("one hand maces", "one hand axes", "one hand swords", "flails", "claws", "daggers")
MARTIAL_2H = ("two hand maces", "two hand axes", "two hand swords")
SHIELDS = ("shields", "bucklers")

# kind: attack (Waffenschaden zählt), spell (Zauber), minion (Diener)
# levels: welche „+# to Level of all … Skills“ zählen; None im Paar = Element des Spielers
ARCH: dict[str, dict] = {
    "bow": {"name": T("Bogen"), "short": T("Bogenschütze"), "main": "bow", "off": "quiver", "kind": "attack",
            "weapons": ("bows",), "offhands": ("quivers",), "levels": ("projectile", "attack"),
            "about": T("Aus der Entfernung schießen und in Bewegung bleiben.")},
    "crossbow": {"name": T("Armbrust"), "short": T("Armbrust"), "main": "weapon", "off": None, "kind": "attack",
                 "weapons": ("crossbows",), "offhands": (), "levels": ("projectile", "attack"),
                 "about": T("Schießen mit wechselnder Munition und Granaten.")},
    "spear": {"name": T("Speer"), "short": T("Speerkämpfer"), "main": "weapon", "off": "offhand", "kind": "attack",
              "weapons": ("spears",), "offhands": SHIELDS, "levels": ("projectile", "melee", "attack"),
              "about": T("Mischung aus Nahkampf und Speerwürfen, sehr beweglich.")},
    "staff": {"name": T("Kampfstab"), "short": T("Stabkämpfer"), "main": "weapon", "off": None, "kind": "attack",
              "weapons": ("quarterstaves",), "offhands": (), "levels": ("melee", "attack"),
              "about": T("Schneller Nahkampf mit Elementarschaden.")},
    "twohand": {"name": T("Zweihandwaffe"), "short": T("Zweihandkämpfer"), "main": "weapon", "off": None, "kind": "attack",
                "weapons": MARTIAL_2H, "offhands": (), "levels": ("melee", "attack"),
                "about": T("Langsame, sehr harte Schläge mit Keule oder Schwert.")},
    "onehand": {"name": T("Einhandwaffe und Schild"), "short": T("Schildkämpfer"), "main": "weapon", "off": "offhand",
                "kind": "attack", "weapons": MARTIAL_1H, "offhands": SHIELDS + MARTIAL_1H, "levels": ("melee", "attack"),
                "about": T("Nahkampf mit guter Verteidigung.")},
    "dagger": {"name": T("Dolch"), "short": T("Dolchkämpfer"), "main": "weapon", "off": "offhand", "kind": "attack",
               "weapons": ("daggers",), "offhands": ("daggers", "foci") + SHIELDS, "levels": ("melee", "attack"),
               "about": T("Sehr schneller Nahkampf mit viel kritischem Schaden.")},
    "trap": {"name": T("Fallen"), "short": T("Fallensteller"), "main": "weapon", "off": None, "kind": "attack",
             "weapons": ("traps",), "offhands": (), "levels": ("trap", "projectile", "attack"),
             "about": T("Fallen legen und Gegner hineinlocken.")},
    "talisman": {"name": T("Talisman (Verwandlung)"), "short": T("Gestaltwandler"), "main": "weapon", "off": None,
                 "kind": "attack", "weapons": ("talismans",), "offhands": (), "levels": ("melee", "attack"),
                 "about": T("Als Tier kämpfen: Bär, Wolf oder Wyvern.")},
    "spell": {"name": T("Zauber"), "short": T("Zauberer"), "main": "weapon", "off": "offhand", "kind": "spell",
              "weapons": ("wands", "staves"), "offhands": ("foci",) + SHIELDS, "levels": ("spell", None),
              "about": T("Zauber aus der Entfernung. Der Waffenschaden ist egal, es zählen Zauberschaden und Skill-Level.")},
    "minion": {"name": T("Diener"), "short": T("Beschwörer"), "main": "weapon", "off": "offhand", "kind": "minion",
               "weapons": ("sceptres", "wands", "staves"), "offhands": ("foci",) + SHIELDS, "levels": ("minion",),
               "about": T("Diener kämpfen für dich, du hältst Abstand. Dafür brauchst du viel Spirit.")},
}
ELEMENTS = {"any": T("Noch offen"), "physical": T("Physisch"), "fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz"),
            "chaos": "Chaos"}
DEFENCE = {"str": ("def_armour", T("Rüstung (Armour)")), "dex": ("def_evasion", "Evasion"), "int": ("def_es", "Energy Shield")}
CLASS_DE = {"str": T("Stärke"), "dex": T("Geschick"), "int": T("Intelligenz")}

# Welche Spielweise zur Klasse passt, die häufigste zuerst (Vorschlag im Start-Assistenten, alles bleibt wählbar)
CLASS_ARCH = {"Ranger": ("bow",), "Huntress": ("spear",), "Warrior": ("twohand", "onehand"),
              "Duelist": ("onehand", "twohand"), "Mercenary": ("crossbow",), "Druid": ("talisman", "spell"),
              "Witch": ("minion", "spell"), "Sorceress": ("spell",), "Shadow": ("dagger", "trap", "spell"), "Monk": ("staff",)}

# Einschätzung für Neue (Stand Dezember 2026, Mittel aus zwei 1.0-Klassenlisten)
CLASS_INFO = {
    "Ranger": ("leicht", T("Bogen aus der Entfernung, sehr beweglich.")),
    "Witch": ("leicht", T("Diener kämpfen für dich, oder du verfluchst Gegner mit Chaos.")),
    "Sorceress": ("mittel", T("Feuer, Eis und Blitz aus der Entfernung, hält wenig aus.")),
    "Huntress": ("mittel", T("Speer im Nahkampf und als Wurfwaffe.")),
    "Warrior": ("mittel", T("Langsame, wuchtige Schläge, hält viel aus.")),
    "Mercenary": ("mittel", T("Armbrust mit wechselnder Munition und Granaten.")),
    "Monk": ("mittel", T("Schneller Nahkampf mit dem Kampfstab.")),
    "Druid": ("anspruchsvoll", T("Verwandelt sich in Tiere oder ruft Pflanzen und Stürme.")),
    "Shadow": ("anspruchsvoll", T("Dolche und Fallen, braucht gutes Timing.")),
    "Duelist": ("anspruchsvoll", T("Schwerter im Nahkampf, bisher wenige Guides.")),
}

LEVEL_WORD = {"physical": "physical spell", "fire": "fire spell", "cold": "cold spell", "lightning": "lightning spell",
              "chaos": "chaos spell"}


def for_class(name: str | None) -> tuple:
    c = SD.class_of(name)
    return CLASS_ARCH.get(c["name"], ("onehand", "spell")) if c else tuple(ARCH)


def defences(class_name: str | None) -> list[str]:
    """Verteidigungs-Werte der Klasse; ohne bekannte Klasse zählen alle gleich."""
    c = SD.class_of(class_name)
    return [DEFENCE[a][0] for a in (c["attr"] if c else ("str", "dex", "int"))]


def level_kinds(arch: dict, element: str) -> set[str]:
    out = {k for k in arch["levels"] if k}
    if None in arch["levels"]:
        out |= {LEVEL_WORD[element]} if element in LEVEL_WORD else set()
    return out


# ------------------------------------------------------------------ Gewichte (Kampagne, Maps)
def weights(arch: dict, element: str, defs: list[str], base: dict) -> dict:
    w = dict(base)
    for k in ("def_armour", "def_evasion", "def_es"):
        on = k in defs
        w[k] = {"def_armour": (.035, .025), "def_evasion": (.04, .03), "def_es": (.12, .14)}[k] if on else (.01, .01)
    w.update(eva_flat=w["def_evasion"], es_flat=w["def_es"], block=(.3, .4))
    w.update(rarity=(.05, .15), mana=(.08, .06), str=(.15, .1), dex=(.15, .1), int=(.15, .1))
    kind = arch["kind"]
    if kind != "attack":
        w.update(atk_speed=(0, 0), accuracy=(0, 0), mana=(.12, .1), mana_regen=(.4, .35), mana_hit=(0, 0),
                 crit_inc=(0, 0), proj_speed=(0, 0), crit_spell=(.15, .3) if kind == "spell" else (0, 0))
    if kind == "minion":
        w.update(spirit=(1.2, 1.4), minion_life=(.3, .4), crit_dmg=(0, 0), spirit_pct=(0, 0))   # steckt im Spirit-Wert des Sceptres
    return w


def element_weights(arch: dict, element: str) -> dict:
    """Gewicht der Waffen-DPS je Schadensart (nur Angriffe)."""
    out = dict.fromkeys(("physical", "fire", "cold", "lightning", "elemental", "chaos"), 1.0)
    if element == "physical":
        out.update(fire=.6, cold=.6, lightning=.6, elemental=.6, chaos=.6)
    elif element != "any":
        out.update({k: .75 for k in ("fire", "cold", "lightning", "chaos", "elemental")})
        out[element] = 1.0
    return out


def model(arch_id: str, element: str) -> dict:
    arch = ARCH[arch_id]
    return {"kind": arch["kind"], "element": element}


# ------------------------------------------------------------------ Was je Slot zählt
def wants(arch: dict, defs: list[str]) -> tuple[dict, dict]:
    """(Kampagne, Maps): Slot -> [(Kennung, Text, Pflicht?)], gleiche Form wie plan.SLOT_WANTS."""
    kind = arch["kind"]
    d_text = T(" oder ").join(t for k, t in DEFENCE.values() if k in defs) if len(defs) < 3 else T("Rüstung, Evasion oder Energy Shield")
    life, res, dfn = ("life", T("Leben"), True), ("res", T("Resistenzen"), False), ("def", d_text, False)
    if kind == "attack":
        weapon = [("fresh", T("passt zu deinem Level"), True), ("phys_pct", T("% erhöhter physischer Schaden"), False),
                  ("flat_dmg", T("zusätzlicher Schaden (Adds … Damage)"), False), ("aspd", T("Angriffstempo"), False),
                  ("proj_lvl", T("+Level für deine Skills"), False)]
        ring = [("flat_atk", T("zusätzlicher Schaden zu Angriffen"), False), life, res]
        gloves = [life, res, ("flat_atk", T("zusätzlicher Schaden zu Angriffen"), False), ("aspd", T("Angriffstempo"), False)]
    elif kind == "spell":
        weapon = [("proj_lvl", T("+Level für deine Zauber"), False), ("spell_dmg", T("% mehr Zauberschaden (more Spell Damage)"), True),
                  ("cast", T("Zaubertempo (Cast Speed)"), False)]
        ring = [life, res, ("mana", "Mana", False)]
        gloves = [life, res, dfn]
    else:
        weapon = [("proj_lvl", T("+Level für Diener"), True), ("minion_dmg", T("mehr Schaden für Diener oder Verbündete"), False),
                  ("spirit_w", T("mehr Spirit"), False)]
        ring = [life, res, ("mana", "Mana", False)]
        gloves = [life, res, dfn]
    amulet = [("proj_lvl", T("+Level für deine Skills"), False), life, ("spirit", "Spirit", False), res]
    camp = {
        arch["main"]: weapon, "helmet": [life, res, dfn], "body": [life, dfn, res], "gloves": gloves,
        "boots": [("move", T("Bewegungstempo (Movement Speed)"), True), ("life", T("Leben"), False), res],
        "ring": ring, "belt": [life, res], "amulet": [("life", T("Leben"), False), res, ("attr", T("Attribute"), False)],
        "life_flask": [], "mana_flask": [],
    }
    if arch["off"] == "quiver":
        camp["quiver"] = [("flat_atk", T("zusätzlicher Schaden zu Angriffen"), False), ("aspd", T("Angriffstempo"), False),
                          ("bow_dmg", T("erhöhter Bogenschaden"), False), ("proj_lvl", T("+Level Projektil-Skills"), False)]
    elif arch["off"]:
        camp["offhand"] = ([("spell_dmg", T("% mehr Zauberschaden"), False), dfn, ("life", T("Leben"), False), res]
                           if kind == "spell" else [dfn, ("life", T("Leben"), False), res])
    maps = {"amulet": amulet, "ring": [ring[0], *ring[1:]]}
    return camp, {**camp, **maps}


# ------------------------------------------------------------------ Wichtigkeit einzelner Mods (Crafting-Teil)
IMPORTANCE = {
    "life": 3, "life_pct": 3, "res_fire": 3, "res_cold": 3, "res_lightning": 3, "res_chaos": 2, "move": 3, "spirit": 2,
    "mana": 1, "mana_regen": 1, "mana_kill": 1, "life_regen": 1, "life_kill": 1, "rarity": 1, "str": 1, "dex": 1, "int": 1,
    "proj_lvl": 3, "extra_dmg": 3, "spell_inc": 3, "spell_more": 3, "cast_speed": 2, "atk_speed": 2, "bow_dmg": 2, "proj_dmg": 2, "phys_inc": 2,
    "ele_inc": 2, "minion_inc": 3, "minion_life": 1, "spirit_pct": 3, "crit_spell": 2, "crit_inc": 1, "crit_dmg": 1,
    "extra_arrow": 3, "block": 1,
}
SHORT = {
    "life": T("Leben"), "life_pct": T("%-Leben"), "res_fire": T("Resistenz"), "res_cold": T("Resistenz"), "res_lightning": T("Resistenz"),
    "res_chaos": T("Chaos-Res"), "move": T("Bewegungstempo"), "spirit": "Spirit", "spirit_pct": T("%-Spirit"), "mana": "Mana",
    "mana_regen": T("Mana-Regeneration"), "mana_kill": T("Mana pro Kill"), "life_regen": T("Leben-Regeneration"), "life_kill": T("Leben pro Kill"),
    "rarity": "Rarity", "str": T("Attribut"), "dex": T("Attribut"), "int": T("Attribut"), "proj_lvl": T("+Skill-Level"), "extra_dmg": T("Extra-Schaden"),
    "spell_inc": T("Zauberschaden"), "spell_more": T("Zauberschaden"), "cast_speed": T("Zaubertempo"), "atk_speed": T("Angriffstempo"), "bow_dmg": T("%-Schaden"),
    "proj_dmg": T("%-Schaden"), "phys_inc": T("%-Phys"), "ele_inc": T("%-Elementar"), "minion_inc": T("Diener-Schaden"), "minion_life": T("Diener-Leben"),
    "crit_spell": T("Zauber-Krit"), "crit_inc": T("Krit"), "crit_dmg": T("Krit"), "extra_arrow": T("Extra-Pfeil"), "block": "Block",
    "accuracy": "Accuracy", "stun": T("Stun-Schwelle"),
}


def essence_names(arch: dict, element: str) -> list[str]:
    if arch["kind"] == "spell":
        return ["Greater Essence of Sorcery", "Greater Essence of Alacrity"]
    if arch["kind"] == "minion":
        return ["Greater Essence of Command", "Greater Essence of Sorcery"]
    el = {"fire": "Flames", "cold": "Ice", "lightning": "Electricity"}.get(element)
    return ([f"Greater Essence of {el}"] if el else []) + ["Greater Essence of Abrasion", "Greater Essence of Haste"]
