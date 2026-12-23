"""Beispiel-Items im Format von PoE2 (Strg+C bzw. Strg+Alt+C)."""

BOW_ADV = """Item Class: Bows
Rarity: Rare
Oblivion Strike
Rider Bow
--------
Physical Damage: 36-61
Elemental Damage: 27-36 (fire), 9-13 (cold), 5-82 (lightning)
Critical Hit Chance: 5.00%
Attacks per Second: 1.20
--------
Requires: Level 51, 103 (augmented) Dex
--------
Item Level: 80
--------
{ Prefix Modifier "Shocking" (Tier: 4) — Damage, Elemental, Lightning, Attack }
Adds 5(1-5) to 82(62-89) Lightning Damage
{ Prefix Modifier "Scorching" (Tier: 5) — Damage, Elemental, Fire, Attack }
Adds 27(20-30) to 36(31-46) Fire Damage
{ Prefix Modifier "Icy" (Tier: 8) — Damage, Elemental, Cold, Attack }
Adds 9(6-9) to 13(10-15) Cold Damage
{ Suffix Modifier "of Radiance" (Tier: 1) — Attack }
+57(41-60) to Accuracy Rating
15% increased Light Radius
"""

BOW_BIG = """Item Class: Bows
Rarity: Rare
Oblivion Branch
Obliterator Bow
--------
Quality: +20% (augmented)
Physical Damage: 288-534 (augmented)
Fire Damage: 47-92 (fire)
Critical Hit Chance: 8.45% (augmented)
Attacks per Second: 1.27 (augmented)
--------
Requires: Level 78, 163 Dex
--------
Sockets: S S S
--------
Item Level: 80
--------
38% increased Physical Damage (rune)
Bow Attacks fire an additional Arrow (rune)
--------
{ Implicit Modifier }
50% reduced Projectile Range
--------
{ Prefix Modifier "Cruel" (Tier: 3) — Damage, Physical, Attack }
151(135-154)% increased Physical Damage
{ Prefix Modifier "Blasting" (Tier: 3) — Damage, Elemental, Fire, Attack }
Adds 47(47-59) to 92(74-97) Fire Damage
{ Suffix Modifier "of Renown" (Tier: 2) — Attack, Speed }
15(14-16)% increased Attack Speed
--------
Corrupted
"""

RING_RES = """Item Class: Rings
Rarity: Rare
Rune Loop
Prismatic Ring
--------
Requires: Level 45
--------
Item Level: 79
--------
{ Implicit Modifier — Elemental, Fire, Cold, Lightning, Resistance }
+8(7-10)% to all Elemental Resistances
--------
{ Prefix Modifier "Vaporous" (Tier: 3) — Defences }
+143(124-151) to Evasion Rating
{ Suffix Modifier "of the Wrestler" (Tier: 7) — Attribute }
+12(9-12) to Strength
{ Suffix Modifier "of Warmth" (Tier: 3) — Mana }
8(8-12)% increased Mana Regeneration Rate
5% increased Light Radius
{ Suffix Modifier "of the Penguin" (Tier: 7) — Elemental, Cold, Resistance }
+15(11-15)% to Cold Resistance
"""

RING_DMG = """Item Class: Rings
Rarity: Rare
Grim Loop
Prismatic Ring
--------
Requires: Level 40
--------
Item Level: 52
--------
+9% to all Elemental Resistances (implicit)
--------
Adds 3 to 48 Lightning damage to Attacks
+68 to maximum Life
+20% to Lightning Resistance
+9 to Dexterity
"""

BOOTS_MS = """Item Class: Boots
Rarity: Rare
Gale Stride
Lizardscale Boots
--------
Evasion Rating: 120
--------
Requires: Level 30, 45 Dex
--------
Item Level: 35
--------
25% increased Movement Speed
+55 to maximum Life
+18% to Fire Resistance
"""

BOOTS_NO_MS = """Item Class: Boots
Rarity: Rare
Dread Tread
Lizardscale Boots
--------
Evasion Rating: 180 (augmented)
--------
Requires: Level 32, 48 Dex
--------
Item Level: 40
--------
+90 to maximum Life
+30% to Fire Resistance
+25% to Cold Resistance
"""

AMULET = """Item Class: Amulets
Rarity: Rare
Brood Locket
Gold Amulet
--------
Requires: Level 60
--------
Item Level: 81
--------
Allocates Cooked (enchant)
--------
{ Implicit Modifier }
18(12-20)% increased Rarity of Items found
--------
{ Prefix Modifier "Lady's" (Tier: 5) }
+30(30-33) to Spirit
{ Prefix Modifier "Gentian" (Tier: 6) — Mana }
+90(90-104) to maximum Mana
{ Fractured Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }
+37(36-40)% to Cold Resistance
{ Suffix Modifier "of the Sorcerer" (Tier: 1) — Caster, Gem }
+3 to Level of all Projectile Skills
{ Desecrated Suffix Modifier "of Amanamu" (Tier: 1) — Elemental, Fire, Chaos, Resistance }
+17(13-17)% to Fire and Chaos Resistances
--------
Fractured Item
"""

FLASK_OLD = """Item Class: Life Flasks
Rarity: Magic
Medium Life Flask of the Novice
--------
Recovers 140 Life over 3 Seconds
Consumes 10 of 60 Charges on use
Currently has 60 Charges
--------
Requires: Level 10
--------
Item Level: 12
--------
20% of Recovery applied Instantly
"""

FLASK_NEW = """Item Class: Life Flasks
Rarity: Normal
Grand Life Flask
--------
Recovers 420 Life over 3 Seconds
Consumes 10 of 60 Charges on use
Currently has 60 Charges
--------
Requires: Level 23
--------
Item Level: 25
"""

UNIQUE_FOCUS = """Item Class: Foci
Rarity: Unique
The Eternal Spark
Crystal Focus
--------
Energy Shield: 44 (augmented)
--------
Requires: Level 26, 43 (augmented) Int
--------
Item Level: 81
--------
56% increased Energy Shield
+26% to Lightning Resistance
--------
A flash of blue, a stormcloud's kiss,
her motionless dance the pulse of bliss
"""

LOG_LINES = """2026/12/11 20:31:05 167830843 3ef232c2 [INFO Client 438888] : Testheldin (Ranger) is now level 2
2026/12/11 20:35:17 167845515 2caa1afc [DEBUG Client 438888] Generating level 3 area "G1_2" with seed 3515667606
2026/12/11 21:40:02 168130500 3ef232c2 [INFO Client 438888] : Testheldin (Deadeye) is now level 17
"""

# Ausschnitt im echten Client.txt-Format (Zeilenaufbau aus Exiled-Exchange-2-Mitschnitten)
LOG_CAMPAIGN = """2026/12/11 20:01:00 1 f0c29dd2 [INFO Client 4388] [SCENE] Set Source [(null)]
2026/12/11 20:01:10 2 2caa1afc [DEBUG Client 4388] Generating level 1 area "G1_1" with seed 1
2026/12/11 20:01:10 2 775aed1e [INFO Client 4388] [SCENE] Set Source [The Riverbank]
2026/12/11 20:03:00 3 3ef232c2 [INFO Client 4388] : Testheldin (Ranger) is now level 2
2026/12/11 20:03:05 3 f4ab5af9 [INFO Client 4388] Successfully allocated passive skill id: dexterity13, name: Attribute
2026/12/11 20:05:00 4 2caa1afc [DEBUG Client 4388] Generating level 2 area "G1_2" with seed 2
2026/12/11 20:05:00 4 775aed1e [INFO Client 4388] [SCENE] Set Source [Clearfell]
2026/12/11 20:09:00 5 3ef232c2 [INFO Client 4388] : Testheldin (Ranger) is now level 4
2026/12/11 20:09:30 5 f4ab5af9 [INFO Client 4388] Successfully allocated passive skill id: ranger_huntress_notable2, name: Honed Instincts
2026/12/11 20:12:00 6 2caa1afc [DEBUG Client 4388] Generating level 4 area "G1_4" with seed 3
2026/12/11 20:12:00 6 775aed1e [INFO Client 4388] [SCENE] Set Source [Act 1]
2026/12/11 20:12:01 6 775aed1e [INFO Client 4388] [SCENE] Set Source [The Grelwood]
"""
LOG_BEIRA = """2026/12/11 20:20:00 7 f0c29dd3 [INFO Client 4388] : Testheldin has received +10% to [Resistances|Cold Resistance].
2026/12/11 20:20:05 7 f0c29dd3 [INFO Client 4388] : You have received 2 Passive Skill Points.
2026/12/11 20:21:00 8 f4ab5af9 [INFO Client 4388] Successfully allocated passive skill id: projectiles23, name: Clean Shot
2026/12/11 20:22:00 8 f4ab5af9 [INFO Client 4388] Successfully unallocated passive skill id: projectiles23, name: Clean Shot
"""

UNCUT_SUPPORT = """Item Class: Uncut Support Gems
Rarity: Currency
Uncut Support Gem (Level 5)
--------
Creates a Support Gem
--------
Right Click to engrave a Support Gem.
"""

GEM_INNERVATE = """Item Class: Support Gems
Rarity: Gem
Innervate
--------
Support, Attack, Lightning
--------
Requires: Level 5
"""

GEM_UNKNOWN = """Rarity: Gem
Rain of Arrows
--------
Attack, AoE, Projectile, Rain
Level: 14
Reservation: 60 Spirit
--------
Requires: Level 58, 103 Dex
"""

RUNE_STORM = """Item Class: Socketable
Rarity: Currency
Storm Rune
--------
Stack Size: 1/10
--------
Requires: Level 31
"""

BOW_WHITE = """Item Class: Bows
Rarity: Normal
Artillery Bow
--------
Physical Damage: 41-76
Critical Hit Chance: 5.00%
Attacks per Second: 1.10
--------
Requires: Level 45, 81 Dex
--------
Item Level: 47
"""

CHARM_SILVER = """Item Class: Charms
Rarity: Magic
Sprouting Silver Charm of the Bountiful
--------
Quality: +14% (augmented)
Lasts 3.40 (augmented) Seconds
--------
Requires: Level 37
--------
Item Level: 80
--------
Recover 106(96-130) Life when Used
51(47-54)% increased Charges
"""

RING_PRISMATIC = """Item Class: Rings
Rarity: Rare
Behemoth Finger
Prismatic Ring
--------
Requires: Level 48
--------
Item Level: 65
--------
{ Implicit Modifier — Elemental, Fire, Cold, Lightning, Resistance }
+9(7-10)% to all Elemental Resistances
--------
{ Prefix Modifier "Rotund" (Tier: 2) — Life }
+101(100-119) to maximum Life
{ Prefix Modifier "Acrobat's" (Tier: 7) — Evasion }
+46(39-51) to Evasion Rating
{ Prefix Modifier "Hoarder's" (Tier: 1) }
18(16-19)% increased Rarity of Items found
{ Suffix Modifier "of the Polar Bear" (Tier: 3) — Elemental, Cold, Resistance }
+31(31-35)% to Cold Resistance
{ Suffix Modifier "of Success" (Tier: 6) — Life }
Gain 6(4-6) Life per enemy killed
{ Crafted Suffix Modifier "of the Thunderhead" (Tier: 5) — Elemental, Lightning, Resistance }
+25(21-25)% to Lightning Resistance
"""

RING_PRISMATIC_2 = """Item Class: Rings
Rarity: Rare
Behemoth Finger
Prismatic Ring
--------
Requires: Level 36
--------
Item Level: 65
--------
{ Implicit Modifier — Elemental, Fire, Cold, Lightning, Resistance }
+9(7-10)% to all Elemental Resistances
--------
{ Prefix Modifier "Rotund" (Tier: 2) — Life }
+101(100-119) to maximum Life
{ Crafted Suffix Modifier "of the Thunderhead" (Tier: 5) — Elemental, Lightning, Resistance }
+25(21-25)% to Lightning Resistance
"""

BODY_STUDDED = """Item Class: Body Armours
Rarity: Rare
Chimeric Skin
Studded Vest
--------
Quality: +15% (augmented)
Evasion Rating: 455 (augmented)
--------
Requires: Level 48, 43 Dex
--------
Sockets: S S 
--------
Item Level: 62
--------
+32% to Lightning Resistance (rune)
--------
{ Prefix Modifier "Virile" (Tier: 6) — Life }
+130(120-139) to maximum Life
{ Prefix Modifier "Caribou's" (Tier: 2) — Evasion }
+70(54-70) to Evasion Rating
36(33-38)% increased Evasion Rating
{ Prefix Modifier "Fawn's" (Tier: 5) — Life, Evasion }
14(14-20)% increased Evasion Rating
+16(11-19) to maximum Life
{ Suffix Modifier "of the Polar Bear" (Tier: 3) — Elemental, Cold, Resistance }
+35(31-35)% to Cold Resistance
{ Suffix Modifier "of the Furnace" (Tier: 4) — Elemental, Fire, Resistance }
+30(26-30)% to Fire Resistance
{ Suffix Modifier "of the Antitoxin" (Tier: 5) — Chaos, Ailment }
36(40-36)% reduced Poison Duration on you
"""

BOW_OBLIT_MAGIC = """Item Class: Bows
Rarity: Magic
Heavy Obliterator Bow of Valour
--------
Physical Damage: 70-130 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.15
--------
Requires: Level 78, 163 Dex
--------
Item Level: 81
--------
{ Implicit Modifier }
Bow Rain Skills fire 50% increased number of Projectiles
--------
{ Prefix Modifier "Heavy" (Tier: 8) — Damage, Physical, Attack }
43(40-49)% increased Physical Damage
{ Suffix Modifier "of Valour" (Tier: 3) — Life }
Gain 45(40-49) Life per enemy killed
"""

BOW_OBLIT_MAGIC_TOP = """Item Class: Bows
Rarity: Magic
Merciless Obliterator Bow
--------
Physical Damage: 120-224 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.15
--------
Requires: Level 78, 163 Dex
--------
Item Level: 82
--------
{ Implicit Modifier }
Bow Rain Skills fire 50% increased number of Projectiles
--------
{ Prefix Modifier "Merciless" (Tier: 1) — Damage, Physical, Attack }
160(155-169)% increased Physical Damage
"""

BOW_OBLIT_RARE = """Item Class: Bows
Rarity: Rare
Cataclysm Blast
Obliterator Bow
--------
Physical Damage: 88-164 (augmented)
Lightning Damage: 3-60 (lightning)
Critical Hit Chance: 5.00%
Attacks per Second: 1.15
--------
Requires: Level 78, 163 Dex
--------
Item Level: 80
--------
{ Implicit Modifier }
Bow Rain Skills fire 50% increased number of Projectiles
--------
{ Prefix Modifier "Cruel" (Tier: 6) — Damage, Physical, Attack }
80(75-84)% increased Physical Damage
{ Prefix Modifier "Sparking" (Tier: 6) — Damage, Elemental, Lightning, Attack }
Adds 3(1-4) to 60(55-65) Lightning Damage
{ Suffix Modifier "of the Remora" (Tier: 2) — Life, Physical, Attack }
Leeches 8.73(8-8.9)% of Physical Damage as Life
{ Suffix Modifier "of Absorption" (Tier: 5) — Mana }
Gain 10(8-12) Mana per enemy killed
"""
