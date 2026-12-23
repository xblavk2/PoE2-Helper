"""Grundwerte der Bewertung: Gewichte, Resistenz-Stufen, Flask-Stufen, Bezeichnungen.

profiles.apply() passt sie an Klasse und Spielweise an (siehe spielweisen.py).
"""
from .sprache import T

BUILD_NAME = ""
WRONG_ITEM = ""

# Schadensmodell: attack (Waffe zählt), spell oder minion. Die freien Spielweisen (spielweisen.py) setzen das um.
MODEL = {"kind": "attack", "element": "any"}
LEVEL_KINDS = {"projectile", "attack"}       # welche „+Level of all … Skills“ zählen
IGNORE_STATS = {"spell_inc", "spell_more", "spell_phys_inc", "cast_speed", "crit_spell", "fire_inc", "chaos_inc", "minion_inc", "minion_life",
                "spirit_pct", "extra_dmg", "block"}
GEAR_CLASSES = {"bows", "quivers"}           # Waffen und Nebenhand-Teile, die der Build trägt

# Ab diesem Level gilt die Maps-Gewichtung (kurz vor den ersten Maps)
MAPS_LEVEL = 60

# Gewicht pro Punkt eines Stats: (Kampagne, Maps)
WEIGHTS: dict[str, tuple[float, float]] = {
    # Schaden
    "atk_lightning": (1.0, 1.0),     # Ø flacher Blitzschaden zu Angriffen
    "atk_cold": (0.9, 0.8),
    "atk_physical": (0.9, 0.85),
    "atk_fire": (0.75, 0.7),
    "atk_chaos": (0.3, 0.3),
    "atk_speed": (2.0, 2.5),         # pro % Angriffstempo
    "proj_lvl": (25.0, 45.0),        # pro +1 Level Projektil-/Angriffs-Skills
    "extra_arrow": (30.0, 40.0),
    "bow_dmg": (0.8, 0.7),
    "lightning_inc": (0.7, 0.7),
    "ele_inc": (0.6, 0.6),
    "proj_dmg": (0.6, 0.6),
    "proj_speed": (0.25, 0.35),
    "phys_inc": (0.2, 0.2),
    "cold_inc": (0.1, 0.1),
    "crit_inc": (0.05, 0.15),
    "crit_dmg": (0.03, 0.1),
    "accuracy": (0.04, 0.03),
    # Leben und Verteidigung
    "life": (0.35, 0.4),
    "life_pct": (2.5, 3.0),
    "life_regen": (0.3, 0.15),
    "life_kill": (1.0, 0.5),
    "res_fire": (0.6, 0.7),
    "res_cold": (0.6, 0.7),
    "res_lightning": (0.6, 0.7),
    "res_chaos": (0.3, 0.5),
    "eva_flat": (0.04, 0.03),
    "eva_pct": (0.3, 0.3),
    "es_flat": (0.05, 0.08),
    "def_evasion": (0.04, 0.03),     # Evasion vom Rüstungsteil selbst
    "def_es": (0.05, 0.08),
    "def_armour": (0.015, 0.015),
    "stun": (0.02, 0.02),
    # Mana
    "mana": (0.08, 0.06),
    "mana_regen": (0.25, 0.2),
    "mana_kill": (0.4, 0.3),     # pro Mana je Kill – nur Komfort, kaum Schaden
    "mana_hit": (1.0, 0.8),
    # Sonstiges
    "str": (0.15, 0.12),
    "dex": (0.2, 0.15),
    "int": (0.12, 0.1),
    "spirit": (0.5, 0.8),
    "move": (3.0, 3.5),
    "rarity": (0.05, 0.35),
    # Flasks
    "flask_instant": (0.8, 0.8),
    "flask_amount": (0.3, 0.3),
    "flask_charges": (0.15, 0.15),
}

# Bogen: gewichtete DPS je Schadensart
BOW_DPS_WEIGHT = {"lightning": 1.0, "cold": 0.9, "fire": 0.85, "elemental": 0.9,
                  "physical": 0.9, "chaos": 0.3}
BOW_PER_PROJ_LEVEL = 0.10   # +10 % Bogenwert pro +1 Projektil-Level
BOW_PER_EXTRA_ARROW = 0.03  # 1.0: Von gleichzeitigen Projektilen trifft nur eines dasselbe Ziel
DEFAULT_APS = 1.2           # Angriffe pro Sekunde, wenn noch kein Bogen gespeichert ist

# Angenommener %-Schaden aus dem Passivbaum: (Kampagne, Maps).
# Damit wird „+20 % Blitzschaden“ auf einem Ring nicht überschätzt – er addiert sich zu dem, was der Baum gibt.
TREE_INC = (60.0, 150.0)

# Werte, die das Schadensmodell rechnet (nicht zusätzlich über WEIGHTS)
DAMAGE_STATS = {"atk_lightning", "atk_cold", "atk_physical", "atk_fire", "atk_chaos", "atk_speed", "proj_lvl",
                "extra_arrow", "bow_dmg", "lightning_inc", "ele_inc", "proj_dmg", "phys_inc",
                "cold_inc"}


def tree_inc(level: int) -> float:
    return TREE_INC[1] if level >= MAPS_LEVEL else TREE_INC[0]

# Resistenzen: Das Spiel zieht pro Akt 10 % ab, ab Gebiet-Level 65 sind es 60 % (1.0). Im Spiel zählt also
# die Summe vom Gear minus Abzug. (bis Level, Abzug, sinnvolles Ziel nach Abzug)
RES_STEPS = [(15, 0, 30), (31, 10, 40), (45, 20, 50), (53, 30, 60), (60, 40, 70), (64, 50, 75), (100, 60, 75)]
# Was Resistenz über dem Ziel noch wert ist (Anteil des normalen Gewichts)
RES_OVERCAP_FACTOR = 0.2

LABELS = {
    "atk_lightning": T("Blitzschaden zu Angriffen (Ø)"),
    "atk_cold": T("Kälteschaden zu Angriffen (Ø)"),
    "atk_physical": T("phys. Schaden zu Angriffen (Ø)"),
    "atk_fire": T("Feuerschaden zu Angriffen (Ø)"),
    "atk_chaos": T("Chaosschaden zu Angriffen (Ø)"),
    "atk_speed": T("% Angriffstempo"),
    "proj_lvl": T("Level Projektil-Skills"),
    "extra_arrow": T("zusätzlicher Pfeil"),
    "bow_dmg": T("% Bogenschaden"),
    "lightning_inc": T("% Blitzschaden"),
    "ele_inc": T("% Elementarschaden"),
    "proj_dmg": T("% Projektilschaden"),
    "proj_speed": T("% Projektilgeschwindigkeit"),
    "phys_inc": T("% phys. Schaden"),
    "cold_inc": T("% Kälteschaden"),
    "crit_inc": T("% Krit-Chance"),
    "crit_dmg": T("% Krit-Schaden"),
    "accuracy": T("Genauigkeit"),
    "life": T("Leben"),
    "life_pct": T("% Leben"),
    "life_regen": T("Lebensregeneration/s"),
    "life_kill": T("Leben pro Kill"),
    "res_fire": T("% Feuerresistenz"),
    "res_cold": T("% Kälteresistenz"),
    "res_lightning": T("% Blitzresistenz"),
    "res_chaos": T("% Chaosresistenz"),
    "eva_flat": "Evasion",
    "eva_pct": T("% Evasion"),
    "es_flat": "Energy Shield",
    "def_evasion": T("Evasion (Teil)"),
    "def_es": T("Energy Shield (Teil)"),
    "def_armour": T("Rüstung (Teil)"),
    "stun": T("Stun-Schwelle"),
    "mana": "Mana",
    "mana_regen": T("% Manaregeneration"),
    "mana_kill": T("Mana pro Kill"),
    "mana_hit": T("Mana pro Treffer"),
    "str": T("Stärke"),
    "dex": T("Geschicklichkeit"),
    "int": T("Intelligenz"),
    "spirit": "Spirit",
    "move": T("% Bewegungsgeschwindigkeit"),
    "rarity": T("% Rarity"),
    "flask_instant": T("% sofortige Heilung"),
    "flask_amount": T("% mehr Heilung"),
    "flask_charges": T("% Ladungen"),
    "spell_inc": T("% Zauberschaden"),
    "spell_more": T("% mehr Zauberschaden"),
    "spell_phys_inc": T("% phys. Zauberschaden"),
    "cast_speed": T("% Zaubertempo"),
    "crit_spell": T("% Zauber-Krit"),
    "fire_inc": T("% Feuerschaden"),
    "chaos_inc": T("% Chaosschaden"),
    "minion_inc": T("% Schaden der Diener"),
    "minion_life": T("% Leben der Diener"),
    "spirit_pct": T("% Spirit"),
    "extra_dmg": T("% Extra-Schaden"),
    "block": T("% Blockchance"),
}

# Flask-Stufen: (Basisname, ab Level), beim Händler zu kaufen
FLASK_TIERS = [
    ("Lesser", 1), ("Medium", 10), ("Greater", 16), ("Grand", 23), ("Giant", 30),
    ("Colossal", 40), ("Gargantuan", 50), ("Transcendent", 60), ("Ultimate", 65),
]


PHASES: list[dict] = [{"from": 1, "to": 100, "name": "", "tips": []}]          # setzt profiles.apply()


def phase_for(level: int) -> dict:
    for p in PHASES:
        if p["from"] <= level <= p["to"]:
            return p
    return PHASES[-1]


def weight(stat: str, level: int) -> float:
    w = WEIGHTS.get(stat)
    if not w:
        return 0.0
    return w[1] if level >= MAPS_LEVEL else w[0]


def _res_step(level: int) -> tuple[int, int, int]:
    return next((s for s in RES_STEPS if level <= s[0]), RES_STEPS[-1])


def res_penalty(level: int) -> int:
    """Abzug auf Feuer, Kälte und Blitz (nach Level geschätzt, im Spiel hängt er am Akt)."""
    return _res_step(level)[1]


def res_goal(level: int) -> int:
    """Ziel, wie es im Charakterbogen stehen soll."""
    return _res_step(level)[2]


def res_target(level: int) -> int:
    """Summe, die Gear und Quest-Belohnungen dafür liefern müssen."""
    s = _res_step(level)
    return s[1] + s[2]
