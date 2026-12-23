import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helfer import fahrplan as FP  # noqa: E402
from helfer.itemparse import parse_item  # noqa: E402
from helfer.storage import Store  # noqa: E402

BRIMSTONE = """Item Class: Bows
Rarity: Rare
Brimstone Arch
Warmonger Bow
--------
Quality: +20% (augmented)
Physical Damage: 266-388 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.36 (augmented)
--------
Requires: Level 77, 163 Dex
--------
Item Level: 81
--------
18% increased Physical Damage (rune)
--------
+30 to Dexterity
163% increased Physical Damage
83% increased Elemental Damage with Attacks
13% increased Attack Speed
Companions have 14% increased Attack Speed
Adds 23 to 31 Physical Damage
+2 to Level of all Attack Skills
"""

KLEINER_BOGEN = """Item Class: Bows
Rarity: Rare
Test Reach
Warmonger Bow
--------
Quality: +20% (augmented)
Physical Damage: 211-298 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.20
--------
Requires: Level 77, 163 Dex
--------
Item Level: 80
--------
74% increased Elemental Damage with Attacks
Gain 32 Mana per enemy killed
66% increased Physical Damage
+160 to Accuracy Rating
Adds 31 to 39 Physical Damage
Bow Attacks have +132% Surpassing chance to fire an additional Projectile
+2 to Level of all Attack Skills
"""

GHOUL_GRIP = """Item Class: Rings
Rarity: Rare
Ghoul Grip
Iron Ring
--------
Requires: Level 54
--------
Item Level: 80
--------
Adds 1 to 4 Physical Damage to Attacks (implicit)
--------
Adds 11 to 17 Physical Damage to Attacks
Adds 9 to 15 Cold damage to Attacks
31% increased Cold Damage
+15% to all Elemental Resistances
+29% to Cold Resistance
+29% to Lightning Resistance
"""

VENGEANCE_HOLD = """Item Class: Rings
Rarity: Rare
Vengeance Hold
Sapphire Ring
--------
Requires: Level 65
--------
Item Level: 82
--------
+24% to Cold Resistance (implicit)
--------
Adds 8 to 15 Physical Damage to Attacks
Adds 11 to 19 Cold damage to Attacks
39% increased Cold Damage
+27 to Dexterity
+41% to Fire Resistance
+34% to Lightning Resistance
"""

SLIPSTRIKE = """Item Class: Body Armours
Rarity: Rare
Storm Shell
Slipstrike Vest
--------
Quality: +20% (augmented)
Evasion Rating: 1016 (augmented)
--------
Requires: Level 70, 121 Dex
--------
Item Level: 81
--------
+57 to Evasion Rating
37% increased Evasion Rating
+231 to maximum Life
+42 to Spirit
+8% to Fire Resistance
+27% to Cold Resistance
"""


def _store(d, **items):
    st = Store(d)
    for slot, text in items.items():
        st.put(slot, parse_item(text))
    return st


def test_trade_id_matches_site():
    # ID, die die Trade-Seite selbst für diese Suche vergeben hat
    site = ("H4sIAAAAAAAAA6tWKi5JLCktVrKqVsovKMnMz1OyUipOTS4tSkzKSVWq1VHKS8xNBYo5J6ZkFuWrFyu4J-YmZZYo6SiVVBaA"
            "JAKKMnNTUxQCSzPLUouUagFEV-x6UQAAAA")
    q = {"status": {"option": "securable"}, "name": "Cadiro's Gambit", "type": "Primed Quiver"}
    assert FP.trade_id(q) == site
    assert FP.decode_trade_id(site) == q
    assert FP.trade_url(q).startswith("https://www.pathofexile.com/trade2/search/poe2/Conquerors%20of%20Wraeclast/")


def test_expand_any_group():
    q = FP.expand_query({"stats": [{"any": "atk_lvl", "min": 2}],
                         "filters": {"type_filters": {"filters": {"category": {"option": "weapon.bow"}}}}})
    g = q["stats"][0]
    assert g["type"] == "count" and g["value"] == {"min": 1}
    ids = {f["id"] for f in g["filters"]}
    assert "explicit.stat_3035140377" in ids and "crafted.stat_3035140377" in ids
    assert q["status"] == {"option": "securable"}


def test_conditions_on_items():
    bow = parse_item(BRIMSTONE)
    assert round(FP.item_pdps(bow)) == 445
    cond = {"slot": "bow", "pdps_min": 420, "mods": ["Level of all Attack Skills", "Elemental Damage with Attacks"]}
    assert FP.item_matches(bow, cond)
    assert not FP.item_matches(parse_item(KLEINER_BOGEN), cond)       # 305 pDPS
    body = parse_item(SLIPSTRIKE)
    assert FP.item_spirit(body) == 42 and FP.item_life(body) == 231
    assert FP.item_matches(body, {"slot": "body", "spirit_min": 30, "evasion_min": 800})


def test_rings_count():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _store(d, ring1=GHOUL_GRIP, ring2=VENGEANCE_HOLD)
        cond = {"slot": "ring", "count": 2, "mods": ["Physical Damage to Attacks", "Cold [Dd]amage to Attacks",
                                                      "increased Cold Damage"]}
        assert FP.condition_met(st.equipped, cond) is True
        st.remove("ring2")
        assert FP.condition_met(st.equipped, cond) is False
        st.remove("ring1")
        assert FP.condition_met(st.equipped, cond) is None


def test_next_step_and_toggle():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _store(d)
        nxt = FP.build_state(st, 5)["next"]
        assert nxt and nxt["status"] == "open"
        FP.toggle(st, nxt["id"], 5)                  # abhaken schiebt den nächsten Schritt weiter
        assert FP.build_state(st, 5)["next"]["id"] != nxt["id"]
        assert FP.build_state(Store(d), 5)["next"]["id"] != nxt["id"]          # bleibt nach dem Neuladen erhalten


def test_all_links_are_valid_trade_urls():
    state = FP.build_state(Store(tempfile.mkdtemp()), 78)
    urls = [l["url"] for ph in state["phases"] for s in ph["steps"] for l in s["links"]]
    urls += [l["url"] for s in state["slots"] for l in s["links"]]
    assert urls
    for u in urls:
        assert u.startswith("https://")
        if "/trade2/search/" in u:
            q = FP.decode_trade_id(u.rsplit("/", 1)[1])
            assert "status" in q


def test_plan_dependencies_point_backwards():
    seen = set()
    for st in FP.all_steps(FP.load_plan()):
        for dep in st.get("after", []):
            assert dep in seen, f"{st['id']} wartet auf {dep}, das erst später kommt"
        seen.add(st["id"])
