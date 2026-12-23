"""Kampagne: Gebiete, Bosse und dauerhafte Belohnungen (Akt 1–6).

Gebiets-IDs, Gebiete und Bosse stammen aus Client.txt-Mitschnitten und den Spieldaten von Path of Building.
Die Belohnungen sind aus öffentlichen Checklisten zur Version 1.0 in eigenen Worten zusammengestellt.

Jeder Boss: (Name, Art, Hinweis). Art: "akt" = Aktboss, "pflicht" = für den
Fortschritt nötig, "bonus" = dauerhafte Belohnung, "optional" = lohnt sich.
Für Belohnungen, die das Spiel ins Log schreibt, steht unter "log" der Text,
an dem der Helfer erkennt, dass du sie schon hast.
"""
from __future__ import annotations

import re
from .sprache import T

# (Gebiets-ID, Name, Gebietslevel, [Bosse/Ziele])
ACTS: dict[int, list] = {
    1: [
        ("G1_1", "The Riverbank", 1, [("The Bloated Miller", "pflicht", "")]),
        ("G1_2", "Clearfell", 2, [
            ("Abandoned Stash", "optional", T("Uncut Skill Gem – im Lager beim Wegpunkt")),
            ("Beira of the Rotten Pack", "bonus", T("+10 % Kälteresistenz: Head of the Winter Wolf benutzen")),
        ]),
        ("G1_3", "Mud Burrow", 3, [("The Devourer", "optional", "Uncut Support Gem")]),
        ("G1_4", "The Grelwood", 4, [
            ("Areagne", "optional", T("in der Hexenhütte – droppt immer ein Support-Gem, nie auslassen")),
            ("The Brambleghast", "optional", T("Uncut Skill Gem, überspringbar")),
        ]),
        ("G1_5", "The Red Vale", 5, [("The Rust King", "pflicht", T("erst 3 Rost-Altäre aktivieren"))]),
        ("G1_6", "The Grim Tangle", 6, [("The Rotten Druid", "optional", T("Support-Gem"))]),
        ("G1_8", "Mausoleum of the Praetor", 8, [("Draven, the Eternal Praetor", "pflicht", "")]),
        ("G1_9", "Tomb of the Consort", 8, [("Asinia, the Praetor's Consort", "pflicht", "")]),
        ("G1_7", "Cemetery of the Eternals", 7, [("Lachlann of Endless Lament", "pflicht", T("nach Draven und Asinia"))]),
        ("G1_11", "Hunting Grounds", 10, [("The Crowbell", "bonus", T("+2 Weapon-Set-Punkte"))]),
        ("G1_12", "Freythorn", 11, [("The King in the Mists", "bonus", T("+30 Spirit – 3 Rituale, dann Boss"))]),
        ("G1_13_1", "Ogham Farmlands", 12, [("Una's Lute", "bonus", T("in der Hütte – zu Una bringen: +2 Weapon-Set-Punkte"))]),
        ("G1_13_2", "Ogham Village", 13, [("The Executioner", "pflicht", "")]),
        ("G1_14", "The Manor Ramparts", 14, []),
        ("G1_15", "Ogham Manor", 15, [
            ("Candlemass, the Living Rite", "bonus", T("+20 Leben")),
            ("Count Geonor", "akt", T("Kälteschaden – Sapphire Charm hilft")),
        ]),
    ],
    2: [
        ("G2_1", "Vastiri Outskirts", 16, [("Rathbreaker", "pflicht", "")]),
        ("G2_10_1", "Mawdun Quarry", 17, []),
        ("G2_10_2", "Mawdun Mine", 18, [("Rudja, the Dread Engineer", "pflicht", T("Feuerresistenz hochziehen"))]),
        ("G2_2", "Traitor's Passage", 19, [
            ("Balbala, the Traitor", "pflicht", T("Barya für die 1. Ascendancy-Prüfung (Sekhemas)")),
        ]),
        ("G2_3", "The Halani Gates", 20, [("Jamanra", "pflicht", "")]),
        ("SEKHEMAS", "Trial of the Sekhemas", 22, [
            ("Rattlecage, the Earthbreaker", "bonus", T("die ersten 2 Aufstiegspunkte")),
        ]),
        ("G2_4_1", "Keth", 21, [("Kabala, Constrictor Queen", "bonus", T("+2 Weapon-Set-Punkte (Grube in der Mitte)"))]),
        ("G2_4_2", "The Lost City", 22, []),
        ("G2_4_3", "Buried Shrines", 23, [("Azarian, the Forsaken Son", "pflicht", "")]),
        ("G2_5_1", "Mastodon Badlands", 21, []),
        ("G2_5_2", "The Bone Pits", 22, [(T("Iktab und Ekbab"), "pflicht", T("Sun Clan Relic sammeln"))]),
        ("G2_6", "Valley of the Titans", 21, [("Relic Altar", "bonus", T("+1 Charm-Slot"))]),
        ("G2_7", "The Titan Grotto", 22, [("Zalmarath, the Colossus", "pflicht", "")]),
        ("G2_8", "Deshar", 28, [("Final Letter", "bonus", T("Brief zu Shambrin: +2 Weapon-Set-Punkte"))]),
        ("G2_9_1", "Path of Mourning", 29, []),
        ("G2_9_2", "The Spires of Deshar", 30, [
            ("Sisters of Garukhan", "bonus", T("+10 % Blitzresistenz (Schrein)")),
            ("Tor Gul, the Defiler", "pflicht", ""),
        ]),
        ("G2_12_1", "The Dreadnought", 31, []),
        ("G2_12_2", "Dreadnought Vanguard", 32, [("Jamanra, the Abomination", "akt", "")]),
    ],
    3: [
        ("G3_1", "Sandswept Marsh", 33, [("Rootdredge", "optional", T("Gem der Stufe 9"))]),
        ("G3_3", "Jungle Ruins", 34, [("Mighty Silverfist", "bonus", T("+2 Weapon-Set-Punkte"))]),
        ("G3_4", "The Venom Crypts", 35, [("Venom Draught", "bonus", T("Gift zu Servi – Wahl ist endgültig"))]),
        ("G3_2_1", "Infested Barrens", 35, []),
        ("G3_5", "Chimeral Wetlands", 36, [
            ("Xyclucian, the Chimera", "pflicht", T("Ultimatum für die 2. Ascendancy-Prüfung (Chaos)")),
        ]),
        ("G3_6_1", "Jiquani's Machinarium", 37, [("Blackjaw, the Remnant", "bonus", T("+10 % Feuerresistenz"))]),
        ("G3_6_2", "Jiquani's Sanctum", 38, [("Zicoatl, Warden of the Core", "pflicht", "")]),
        ("G3_2_2", "The Matlan Waterways", 39, []),
        ("G3_7", "The Azak Bog", 40, [("Ignagduk, the Bog Witch", "bonus", T("+30 Spirit – Feuerschaden"))]),
        ("G3_10_Airlock", "The Temple of Chaos", 38, [
            ("Trial of Chaos", "bonus", T("Aufstiegspunkte 3 und 4")),
        ]),
        ("G3_8", "The Drowned City", 40, []),
        ("MOLTEN", "The Molten Vault", 41, [
            ("Mektul, the Forgemaster", "optional", T("DPS-Check mit Zeitlimit – notfalls später")),
        ]),
        ("G3_11", "Apex of Filth", 41, [("The Queen of Filth", "pflicht", "")]),
        ("G3_12", "Temple of Kopec", 42, [("Ketzuli, High Priest of the Sun", "pflicht", "")]),
        ("G3_14", "Utzaal", 43, [("Viper Napuatzi", "pflicht", "")]),
        ("G3_16", "Aggorat", 44, [("Sacrificial Altar", "bonus", T("Sacrificial Heart opfern: +2 Weapon-Set-Punkte"))]),
        ("G3_17", "The Black Chambers", 45, [("Doryani, Royal Thaumaturge", "akt", "")]),
    ],
    4: [
        ("G4_5_1", "Abandoned Prison", 46, [("Goddess of Justice", "bonus", T("Flask-Bonus (änderbar)"))]),
        ("G4_5_2", "Solitary Confinement", 47, [("The Prisoner", "pflicht", T("Waffenteil"))]),
        ("G4_2_1", "Kedge Bay", 46, []),
        ("G4_2_2", "Journey's End", 47, [
            ("Captain Hartlin", "optional", "Uncut Gem"),
            ("Omniphobia, Fear Manifest", "bonus", T("Quest Dark Mists bei Tujen: +2 Weapon-Set-Punkte")),
        ]),
        ("G4_7", "Shrike Island", 46, [("Scourge of the Skies", "pflicht", T("Waffenteil"))]),
        ("G4_3_1", "Whakapanu Island", 46, [("The Great White One", "bonus", T("Shark Fin: +30 % Verteidigung"))]),
        ("G4_3_2", "Singing Caverns", 47, [("Diamora, Song of Death", "pflicht", T("Waffenteil, schaltet Handel frei"))]),
        ("G4_4_1", "Eye of Hinekora", 46, [("Navali's Rest", "bonus", T("+5 % Mana"))]),
        ("G4_4_2", "Halls of the Dead", 47, [(T("3 Prüfungen"), "bonus", T("je +5 % Resistenz oder +5 Attribut"))]),
        ("G4_4_3", "Trial of the Ancestors", 51, [("Yama the White", "bonus", T("+2 Weapon-Set-Punkte"))]),
        ("G4_1_1", "Isle of Kin", 46, [("The Blind Beast", "optional", "Greater Rune")]),
        ("G4_1_2", "Volcanic Warrens", 47, [("Krutog, Lord of Kin", "pflicht", "")]),
        ("G4_8b", "Arastas", 52, [("Torvian, Hand of the Saviour", "pflicht", "")]),
        ("G4_10", "The Excavation", 52, [("Benedictus, First Herald of Utopia", "pflicht", "")]),
        ("G4_11_1a", "Ngakanu", 53, []),
        ("G4_11_2", "Heart of the Tribe", 53, [("Tavakai, the Chieftain", "akt", T("3 Phasen, phys. und Kälte"))]),
    ],
    5: [
        ("G5_1", "Oriath Harbour", 54, [("Odyg, the Watch Sergeant", "pflicht", "")]),
        ("G5_2", "Slums of Theopolis", 54, [("Ursea, Matron of the Slumborn", "optional", "")]),
        ("G5_3_1", "The Cisterns", 55, [("Mysterious Vial", "bonus", T("Wasserrad zerstören, dann zu Elwynian: +5 % Leben"))]),
        ("G5_5", "Plaza of Patrons", 55, [("The Profane Colossus", "optional", "")]),
        ("G5_6", "The Grand Arena", 56, [("Thrax, Cyclops of Trarthus", "bonus", T("+2 Weapon-Set-Punkte (Quest: Dear Veronica)"))]),
        ("G5_7", "Eternal Pantheon", 56, [("Phanos, Last Disciple of Auria", "optional", "")]),
        ("G5_8_1", "The Hallowed Tombs", 56, [("Caelus, Blighted Knight", "optional", T("hier geht es zur Blighted Crypt"))]),
        ("G5_9", "Gardens of Cecilia", 57, []),
        ("G5_10", "Fallen Estates", 57, []),
        ("G5_8_2", "Blighted Crypt", 58, [("Heart of the Blight", "bonus", T("+40 Spirit: Gemcrust Skull benutzen"))]),
        ("G5_11", "Estate of the High Templar", 58, [("Siro, the Tortured Beast", "pflicht", "")]),
        ("G5_12", "The Undercroft", 58, []),
        ("G5_4", "Den of Pleasure", 59, [("Armando, the Showman", "bonus", T("+2 Weapon-Set-Punkte (Tür in den Fallen Estates)"))]),
        ("G5_13", "Cradle of the Nine", 59, [("Paulius, Protector of the Nine", "pflicht", "")]),
        ("G5_14", "The Procession Hall", 59, [("Nero, Pontifex of Utopia", "pflicht", "")]),
        ("G5_15", "Noble Terraces", 60, [("Magnus, Gavel of the Saviour", "pflicht", "")]),
        ("G5_16", "Square of the Saviour", 60, [("Lumerius, the Saviour", "akt", T("Blitz- und Feuerresistenz hochziehen"))]),
    ],
    6: [
        ("G6_1", "Corrupted Expanse", 61, []),
        ("G6_2", "Asala's Dream", 61, [("Asala, the Divine Sekhema", "pflicht", "")]),
        ("G6_3", "Doryani's Dream", 61, [("Doryani, the Prodigium", "pflicht", "")]),
        ("G6_4", "Tavakai's Dream", 61, [("Tavakai, the Ngakuramakoi", "pflicht", "")]),
        ("G6_5", "Oriana's Dream", 63, [("Oriana, the Fractured", "bonus", T("+2 Weapon-Set-Punkte: Buch aufheben und benutzen"))]),
        ("G6_6_1", "Domain of the Beast", 64, []),
        ("G6_6_2", "Nexus of Nightmare", 64, [("The Beast", "akt", T("alle drei Resistenzen auf 75 %, danach zu Doryani")),
                                               (T("Gespräch mit Doryani"), "bonus", T("+2 Weapon-Set-Punkte und dein erster Waystone"))]),
    ],
}

TOWNS = {"G1_town": 1, "G2_town": 2, "G3_town": 3, "G4_town": 4, "G5_town": 5, "G6_town": 6}

# Log-Texte für dauerhafte Belohnungen ("<Name> has received …")
REWARD_LOG = {
    "Mysterious Vial": "5% increased maximum Life",
    "Beira of the Rotten Pack": "+10% to [Resistances|Cold Resistance]",
    "Candlemass, the Living Rite": "+20 to maximum Life",
    "Sisters of Garukhan": "+10% to [Resistances|Lightning Resistance]",
    "Blackjaw, the Remnant": "+10% to [Resistances|Fire Resistance]",
    "Relic Altar": "+1 [Charm] Slot",
    "Heart of the Blight": "+40 to [Spirit|Spirit]",
    "Navali's Rest": "5% increased maximum Mana",
}
# Spirit +30 gibt es zweimal (King in the Mists, Ignagduk) – Reihenfolge zählt
SPIRIT_REWARDS = ["The King in the Mists", "Ignagduk, the Bog Witch"]        # dazu +40 in der Blighted Crypt


def checklist() -> list[dict]:
    """Alle dauerhaften Boni der Kampagne, in Spielreihenfolge – die Liste „Nicht verpassen“."""
    out = []
    for act, zones in ACTS.items():
        for zid, zname, lvl, bosses in zones:
            for name, kind, hint in bosses:
                if kind == "bonus":
                    out.append({"id": f"kamp:{zid}:{name}", "act": act, "zone": zname, "zone_id": zid, "level": lvl, "name": name,
                                "reward": hint})
    return out

ACT1_TIP = T("Reihenfolge: Devourer, Beira, Areagne, Rust King")

_BY_ID = {}
_BY_NAME = {}
for _act, _zones in ACTS.items():
    for _i, (_zid, _name, _lvl, _b) in enumerate(_zones):
        _BY_ID[_zid.lower()] = (_act, _i)
        _BY_NAME[_name.lower()] = (_act, _i)

# Varianten derselben Gebiete
ALIASES = {"g2_3a": "g2_3", "g2_3s": "g2_3", "g2_8a": "g2_8", "g4_11_1b": "g4_11_1a", "g4_8a": "g4_8b",
           "g2_13": "sekhemas", "sanctum_1": "sekhemas", "g2_12": "g2_12_2", "g3_9": "molten", "g3_10": "g3_10_airlock"}
for _alias, _orig in ALIASES.items():
    _BY_ID[_alias] = _BY_ID[_orig]

_ACT_RE = re.compile(r"^(?:c_)?g(\d+)_", re.I)


def locate(zone_id: str | None, zone_name: str | None) -> tuple[int | None, int | None]:
    """(Akt, Index im Akt) für ein Gebiet. Index None = Stadt oder unbekannt."""
    if zone_id:
        hit = _BY_ID.get(zone_id.lower())
        if hit:
            return hit
        if zone_id in TOWNS:
            return TOWNS[zone_id], None
    if zone_name:
        hit = _BY_NAME.get(zone_name.strip().lower())
        if hit:
            return hit
    if zone_id:
        m = _ACT_RE.match(zone_id)
        if m:
            return int(m.group(1)), None
    return None, None


def is_endgame(zone_id: str | None) -> bool:
    return bool(zone_id) and zone_id.lower().startswith(("map", "g_endgame"))


def is_safe(zone_id: str | None) -> bool:
    """Stadt oder Versteck – dort gibt es nichts zu tun."""
    z = (zone_id or "").lower()
    return z.endswith("town") or z.startswith("hideout")

# Schadensart einiger Bosse (für den Resistenz-Hinweis im Reiter Bosse)
BOSS_ELEMENT = {
    "Count Geonor": "cold",
    "Rudja, the Dread Engineer": "fire",
    "Ignagduk, the Bog Witch": "fire",
    "Tavakai, the Chieftain": "cold",
    "Lumerius, the Saviour": "lightning",
}
