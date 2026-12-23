"""Map-Tracker, Map-Check, Suchtexte, Speichern und Overlay-Platzierung."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from helfer import mapcheck as MC                      # noqa: E402
from helfer import maptracker as MT                    # noqa: E402
from helfer import popup as PU                         # noqa: E402
from helfer import regexlib as RX                      # noqa: E402
from helfer import storage as ST                       # noqa: E402
from helfer import winapi as W                         # noqa: E402
from helfer.itemparse import parse_item                # noqa: E402
from helfer.logwatch import LogState, apply_line, state_from_dict, state_to_dict  # noqa: E402

PID = "[DEBUG Client 1288512]"
INFO = "[INFO Client 1288512]"


def line(t: str, text: str, kind: str = PID) -> str:
    """Zeile im Format der PoE2-1.0-Client.txt (Datum Uhrzeit Tick Hash [LEVEL Client pid] Text)."""
    return f"2026/12/22 {t} 3303620671 2caa05ff {kind} {text}"


def area(t: str, aid: str, seed: int, lvl: int = 78) -> list[str]:
    name = MT.nice_name(aid)
    return [line(t, f'Generating level {lvl} area "{aid}" with seed {seed}'),
            line(t, f"[SCENE] Set Source [{name}]", INFO)]


def feed(lines: list[str]) -> LogState:
    st = LogState()
    for ln in lines:
        apply_line(st, ln)
    return st


LOG = [line("10:00:00", ": Drittheld (Deadeye) is now level 83", INFO)]
LOG += area("10:00:05", "HideoutSummit", 1, 65)
LOG += area("10:01:00", "MapRiverside", 111, 77)
LOG += [line("10:02:30", ": Drittheld has been slain.", INFO)]
LOG += area("10:02:32", "MapRiverside", 111, 77)            # Wiedereinstieg nach dem Tod: gleicher Lauf
LOG += area("10:04:00", "HideoutSummit", 1, 65)             # Pause im Versteck
LOG += area("10:06:00", "MapRiverside", 111, 77)            # durchs Portal zurück
LOG += area("10:07:00", "Abyss_Depths_1", 9, 77)            # Unterbereich zählt zur Map
LOG += area("10:08:00", "HideoutSummit", 1, 65)
LOG += area("10:09:00", "MapSandspit", 222, 79)             # neue Map beendet den alten Lauf
LOG += [line("10:10:00", ": Drittheld (Deadeye) is now level 84", INFO)]
LOG += area("10:12:30", "HideoutSummit", 1, 65)
LOG += [line("10:13:00", '@From <GUILD> Halvar: Hi, I would like to buy your Gale Grasp, Tempest Palm listed for '
             '2 divine in Conquerors of Wraeclast (stash tab "Verkauf"; position: left 4, top 7)', INFO)]


def test_runs_from_log():
    st = feed(LOG)
    mt = st.maps
    assert len(mt.runs) == 1 and mt.cur is not None
    r = mt.runs[0]
    assert r.area == "MapRiverside" and r.name == "Riverside" and r.tier == 13
    # 10:01–10:04 (3 min) + 10:06–10:08 (2 min), Unterbereich mitgezählt, Versteck nicht
    assert r.secs == 300 and r.deaths == 1 and r.visits == 2
    cur = mt.cur
    assert cur.area == "MapSandspit" and cur.tier == 15 and cur.levels == 1 and cur.entered is None
    assert abs(cur.secs - 210) < 1
    s = mt.session(mt.last_ts)
    assert s["maps"] == 2 and s["deaths"] == 1 and s["levels"] == 1


def test_trade_whisper_and_roundtrip():
    st = feed(LOG)
    t = st.maps.trades[-1]
    assert t["buyer"] == "Halvar" and t["item"] == "Gale Grasp, Tempest Palm" and t["price"] == "2"
    assert t["currency"] == "divine" and t["league"] == "Conquerors of Wraeclast"
    assert (t["tab"], t["left"], t["top"]) == ("Verkauf", "4", "7")
    back = state_from_dict(json.loads(json.dumps(state_to_dict(st))))
    assert len(back.maps.runs) == 1 and back.maps.cur.area == "MapSandspit" and back.maps.trades[-1]["buyer"] == "Halvar"


def test_session_gap_and_restart():
    lines = area("10:00:00", "MapBluff", 5, 77) + area("10:04:00", "HideoutSummit", 1, 65)
    lines += [line("12:00:00", "irgendwas")]                    # zwei Stunden Pause: neue Sitzung
    lines += area("12:00:10", "MapForge", 6, 78)
    lines += ["2026/12/22 12:03:00 ***** LOG FILE OPENING *****"]  # Spiel neu gestartet: Lauf endet
    st = feed(lines)
    mt = st.maps
    assert len(mt.sessions) == 1 and mt.sessions[0]["maps"] == 1
    assert [r.area for r in mt.runs] == ["MapBluff", "MapForge"] and mt.cur is None


def test_records():
    st = feed(LOG)
    names = [r["name"] for r in st.maps.records(84)]
    assert any(n.startswith("Höchstes Tier: T15") for n in names)
    assert "Erste T15-Map" in names and "Level 85" in names
    got = {r["name"]: r["got"] for r in st.maps.records(84)}
    assert got["Erste T15-Map"] and not got["Erste T16-Map"]


def test_area_kinds():
    assert MT.area_kind("HideoutSummit") == "hideout"
    assert MT.area_kind("G_Endgame_Town") == "town" and MT.area_kind("G1_town") == "town"
    assert MT.area_kind("MapRiverside") == "map"
    assert MT.area_kind("Abyss_Depths_2") == "sub" and MT.area_kind("ExpeditionSubArea_Ruins") == "sub"
    assert MT.area_kind("G1_1") == "other"
    assert MT.tier_for(65) == 1 and MT.tier_for(80) == 16 and MT.tier_for(60) is None


WAY = """Item Class: Waystones
Rarity: Rare
Grim Passage
Waystone (Tier 15)
--------
Monster Level: 79
Revives Available: 1 (augmented)
Item Rarity: +61% (augmented)
Pack Size: +14% (augmented)
--------
Item Level: 81
--------
{ Prefix Modifier "Tough" (Tier: 1) }
22(20-25)% more Monster Life
{ Suffix Modifier "of Erosion" (Tier: 1) }
Players are periodically Cursed with Elemental Weakness — Unscalable Value
{ Suffix Modifier "of Stasis" (Tier: 1) }
Players have 40(40-50)% less Recovery Rate of Life and Energy Shield
--------
Can be used in a Map Device, allowing you to enter a Map. Waystones can only be used once.
"""


def test_map_check(tmp_path):
    item = parse_item(WAY)
    assert MC.is_waystone(item)
    rt = MC.Ratings(str(tmp_path))
    rep = MC.check(item, rt)
    texts = [m.text for m in rep.mods]
    assert len(texts) == 3 and not any("Monster Level" in t or "Map Device" in t for t in texts)
    assert texts[1].endswith("Elemental Weakness")                    # „— Unscalable Value“ weg
    assert rep.tier == 15 and rep.props["Item Rarity"] == 61 and rep.props["Pack Size"] == 14
    assert rep.verdict == "avoid" and [m.rating for m in rep.mods] == ["w", "w", "d"]
    # eigene Wertung schlägt den Vorschlag und bleibt gespeichert
    key = rep.mods[2].key
    assert rt.cycle(key) == "w"
    again = MC.Ratings(str(tmp_path))
    rep2 = MC.check(item, again)
    assert rep2.mods[2].rating == "w" and not rep2.mods[2].default and rep2.verdict == "careful"


def test_stash_regex(tmp_path):
    rt = MC.Ratings(str(tmp_path))
    rx = MC.stash_regex(rt)
    assert rx.startswith('"!') and "less rec" in rx
    rt.user[MC.norm("Monsters fire 2 additional Projectiles")] = "d"
    assert "additional" in MC.stash_regex(rt) or "projectil" in MC.stash_regex(rt)
    presets = RX.presets('"movem"', rt)
    ids = [p["id"] for p in presets]
    assert ids[0] == "way_safe" and "vendor" in ids and all(p["text"] or p["id"] == "way_safe" for p in presets)


def test_write_json_and_broken_file(tmp_path):
    p = tmp_path / "a.json"
    ST.write_json(str(p), {"x": 1})
    assert ST.read_json(str(p)) == {"x": 1} and not (tmp_path / "a.json.tmp").exists()
    p.write_text("{kaputt", encoding="utf-8")
    assert ST.read_json(str(p)) is None
    assert (tmp_path / "a.kaputt.json").exists() and not p.exists()


def test_store_keeps_gear_backup(tmp_path):
    from tests.samples import BOOTS_MS as BOOTS_GOOD
    store = ST.Store(str(tmp_path))
    store.put("boots", parse_item(BOOTS_GOOD))
    store.put("boots", parse_item(BOOTS_GOOD))
    assert (tmp_path / "ausruestung.json.bak").exists()
    (tmp_path / "ausruestung.json").write_text("{kaputt", encoding="utf-8")
    again = ST.Store(str(tmp_path))
    assert "boots" in again.equipped                    # aus der Sicherung geladen


def test_hotkey_scopes():
    assert W.scope_allows(W.SCOPE_GAME, "game") and not W.scope_allows(W.SCOPE_GAME, "helper")
    assert W.scope_allows(W.SCOPE_GAME_HELPER, "helper") and not W.scope_allows(W.SCOPE_GAME_HELPER, "other")
    assert W.scope_allows(W.SCOPE_GLOBAL, "other")


def test_popup_place_next_to_panel():
    game = (0, 0, 2560, 1440)
    panel = int(1440 * 986 / 1600)
    x, y, max_h = PU.place(450, 600, (2300, 700), game)          # Item im Inventar (rechts)
    assert x == 2560 - panel - 450 - 8 and y == int(1440 * .05) and max_h > 1200
    x, _y, _h = PU.place(450, 600, (300, 700), game)             # Item in der Truhe (links)
    assert x == panel + 8
    x, y, _h = PU.place(450, 600, (1500, 500), None, screen=(1600, 1000))   # ohne Spiel: neben der Maus
    assert x + 450 <= 1600 and y >= 8


def test_price_tag():
    omen = {"eval": {"headline": ""}, "price": {"status": "ok", "title": "ca. 1,9 Div", "stack": 3,
                                                "conv": ["1,9 Div", "46 Chaos", "560 Ex"],
                                                "conv_stack": ["5,6 Div", "138 Chaos", "1.680 Ex"]}}
    gear = {"eval": {"slot": "gloves", "headline": "Upgrade +12 % (Schaden)", "verdict": "upgrade"}, "price": {"status": "loading"}}
    way = {"eval": {"headline": ""}, "map": {"headline": "Lieber nicht laufen", "verdict": "avoid"}, "price": None}
    assert PU.use_tag("auto", omen) and not PU.use_tag("auto", gear) and not PU.use_tag("auto", way)
    assert PU.use_tag("small", gear) and not PU.use_tag("full", omen)
    assert [t for t, _c in PU.tag_parts(omen)] == ["1,9 Div", "46 Chaos", "560 Ex"]
    assert PU.tag_stack(omen) == "×3 = 5,6 Div  /  138 Chaos  /  1.680 Ex"
    assert [t for t, _c in PU.tag_parts(gear)] == ["…", "Upgrade +12 %"]
    assert [t for t, _c in PU.tag_parts(way)] == ["Lieber nicht laufen"]
    assert PU.place_tag(100, 30, (500, 500), (0, 0, 1000, 1000)) == (520, 520)
    assert PU.place_tag(100, 30, (980, 990), (0, 0, 1000, 1000)) == (860, 940)      # am Rand umklappen


def test_tag_for_every_non_gear_item(tmp_path):
    from helfer import webstate as WS
    from helfer.core import Core
    from tests import test_price as T
    c = Core(ST.Store(str(tmp_path)))
    frag = "Item Class: Map Fragments\nRarity: Normal\nBreachstone\n--------\nText\n"
    def tag(text):
        ev = c.evaluate_text(text)
        return PU.use_tag("auto", {"eval": WS._eval(ev), "map": c.map_report()})
    assert all(tag(t) for t in (T.OMENS, T.PLAIN_GEM, frag))
    assert not any(tag(t) for t in (T.RING, T.UNIQUE, WAY))
