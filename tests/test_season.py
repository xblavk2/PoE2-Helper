"""Liga- und klassenunabhängig: jede Spielweise, neue Season, Ligen-Liste, Einsteiger-Ansicht."""
import json
import os

import pytest

from helfer import einfach as EF
from helfer import liga as LG
from helfer import profiles as PR
from helfer import spieldaten as SD
from helfer import spielweisen as SW
from helfer import webstate as WS
from helfer.core import Core
from helfer.itemparse import ParseError, parse_item
from helfer.storage import Store
from helfer.webserver import Hub

WEAPON = {"spell": ("Wands", "Bone Wand", '{ Prefix Modifier "A" (Tier: 7) }\n34(30-39)% more Spell Damage'),
          "minion": ("Sceptres", "Rattling Sceptre", '{ Suffix Modifier "A" (Tier: 5) }\n+1 to Level of all Minion Skills'),
          "twohand": ("Two Hand Maces", "Oak Greathammer", '{ Prefix Modifier "A" (Tier: 8) }\n45(40-49)% increased Physical Damage')}
HELM = """Item Class: Helmets
Rarity: Rare
Grim Crown
Rusted Greathelm
--------
Armour: 80
--------
Requires: Level 18, 30 Str
--------
Item Level: 20
--------
{ Prefix Modifier "Healthy" (Tier: 8) — Life }
+38(30-39) to maximum Life
{ Suffix Modifier "of the Drake" (Tier: 7) — Elemental, Fire, Resistance }
+14(11-15)% to Fire Resistance
"""


def weapon(kind):
    cls, base, mods = WEAPON[kind]
    dmg = "Physical Damage: 40-60 (augmented)\nAttacks per Second: 1.05\n--------\n" if kind == "twohand" else ""
    return f"Item Class: {cls}\nRarity: Magic\n{base}\n--------\n{dmg}Item Level: 21\n--------\n{mods}\n"


@pytest.fixture
def core(tmp_path):
    c = Core(Store(str(tmp_path / "daten")))
    c.set_manual_level(24)
    return c


@pytest.mark.parametrize("arch", list(SW.ARCH))
@pytest.mark.parametrize("element", list(SW.ELEMENTS))
def test_every_playstyle_builds_a_full_state(core, arch, element):
    core.set_style("Witch", arch, element)
    for t in [HELM, *(weapon(k) for k in WEAPON)]:
        assert core.evaluate_text(t) is not None
    core.save_text(HELM)
    st = WS.build(core, league="Test")
    json.dumps(st)
    assert st["fahrplan"]["next"]
    assert [g["slot"] for g in st["gear"]] == PR.gear_slots()
    assert all(s["now"] for s in st["fahrplan"]["slots"])
    assert len(st["vendor_regex"]) <= 250


@pytest.mark.parametrize("klasse,arch,good,bad", [("Sorceress", "spell", "spell", "twohand"), ("Witch", "minion", "minion", "twohand"),
                                                   ("Warrior", "twohand", "twohand", "spell")])
def test_weapon_fits_the_class(core, klasse, arch, good, bad):
    core.set_style(klasse, arch, "any")
    assert core.evaluate_text(weapon(good)).verdict == "first"
    assert core.evaluate_text(weapon(bad)).verdict == "unsuitable"


def test_every_class_has_playstyle_start_and_note():
    assert len(SD.classes()) >= 10
    for c in SD.classes():
        assert SW.for_class(c["name"]) and c["start"] and SW.CLASS_INFO[c["name"]][0]


def test_league_pick():
    assert LG.pick(["HC Season X", "Season X", "Standard", "Hardcore", "Early Access"]) == "Season X"
    assert LG.pick(["Standard", "Hardcore", "Ruthless", "HC Early Access"]) == "Standard"


def test_league_source_falls_back_and_asks(tmp_path):
    def kaputt():
        raise OSError("weg")
    L = LG.Leagues(str(tmp_path), {}, "Alt", source=kaputt)
    assert not L.refresh() and L.current == "Alt" and L.error
    L.source = lambda: ["A", "B", "Standard"]
    assert L.refresh() and L.current == "A" and L.to_ui()["ask"] == ["A", "B"]
    L.settings["league"] = "Meine (PL77)"            # private Liga steht nie in der Liste
    assert L.current == "Meine (PL77)" and not L.ended
    L.settings["league"] = "Vorbei"
    assert L.current == "A" and L.ended == "Vorbei"


def test_new_season_archives_and_starts_clean(core):
    hub = Hub(core)
    core.set_style("Witch", "minion", "any")
    core.save_text(HELM)
    core.store.settings.update(eingerichtet=True, hotkey_evaluate="f3")
    hub.leagues.known = ["Alte Season", "Standard"]
    assert hub.state()["league"]["old"] == ""
    hub.leagues.known = ["Neue Season", "Standard"]
    assert hub.state()["league"]["old"] == "Alte Season"
    assert hub.action({"action": "new_season"})["ok"] is False        # nur mit Bestätigung
    assert core.store.equipped.get("helmet")
    assert hub.action({"action": "new_season", "sure": True})["ok"]
    st = hub.state()
    assert st["league"]["old"] == "" and hub.prices.market.league == "Neue Season"
    assert not any(g["title"] for g in st["gear"]) and st["settings"]["eingerichtet"] is False
    assert core.store.settings["hotkey_evaluate"] == "f3"
    arch = os.path.join(core.store.folder, "archiv")
    files = [f for _r, _d, fs in os.walk(arch) for f in fs]
    assert "ausruestung.json" in files


def test_keep_everything_silences_the_season_note(core):
    hub = Hub(core)
    hub.leagues.known = ["A", "Standard"]
    hub.state()
    hub.leagues.known = ["B", "Standard"]
    hub.action({"action": "league_keep"})
    assert hub.state()["league"]["old"] == ""


def test_german_client_is_named():
    with pytest.raises(ParseError, match=EF.GERMAN):
        parse_item("Gegenstandsklasse: Gürtel\nSeltenheit: Selten\nX")


def test_simple_words(core):
    core.set_style("Witch", "minion", "any")
    say = lambda t: EF.verdict(WS._eval(core.evaluate_text(t)))  # noqa: E731
    assert say(weapon("twohand"))["word"] == "Liegen lassen"
    assert say(weapon("spell"))["word"] == "Nur zur Not"
    core.set_manual_level(5)
    assert say(HELM)["word"] == "Für später aufheben" or "Level 18" in say(HELM)["hint"]
    core.set_manual_level(20)
    core.save_text(weapon("spell").replace("Wands", "Sceptres"))
    assert say(HELM)["word"] == "Anziehen"
    orb = "Item Class: Stackable Currency\nRarity: Currency\n%s\n--------\nStack Size: 1/20\n"
    assert say(orb % "Regal Orb")["word"] == EF.USE
    assert say(orb % "Divine Orb")["word"] == EF.KEEP
    assert EF.currency("Lesser Essence of the Body")[0] == EF.USE and EF.currency("Greater Essence of the Body")[0] == EF.KEEP


def test_prices_wait_for_maps_in_simple_view(core, monkeypatch):
    hub = Hub(core)
    core.store.settings["einsteiger"] = True
    monkeypatch.setattr(core, "act", lambda: 3)
    assert not hub._prices_wanted()
    monkeypatch.setattr(core, "act", lambda: 99)
    assert hub._prices_wanted()


def test_checklist_can_be_ticked_by_hand(core):
    core.set_style("Ranger", "bow", "any")
    hub = Hub(core)
    first = hub.state()["campaign"][0]
    assert not first["done"]
    hub.action({"action": "fp_toggle", "id": first["id"]})
    assert hub.state()["campaign"][0]["done"]
    hub.action({"action": "fp_toggle", "id": first["id"]})
    assert not hub.state()["campaign"][0]["done"]


def test_resistance_goal_counts_the_campaign_penalty():
    from helfer import basis as B
    assert B.res_penalty(80) == 60 and B.res_target(80) == 135
    assert B.res_target(5) == B.res_goal(5)


def test_three_deaths_in_one_zone_give_a_checklist(tmp_path):
    p = tmp_path / "Client.txt"
    p.write_text("2026/12/23 10:00:00 1 a [INFO Client 1] : N (Witch) is now level 9\n"
                 '2026/12/23 10:00:01 1 a [DEBUG Client 1] Generating level 8 area "G1_9" with seed 1\n', encoding="utf-8")
    store = Store(str(tmp_path / "daten"))
    store.settings["log_path"] = str(p)
    c = Core(store)
    c.poll_log()

    def die(n):
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"2026/12/23 10:0{n}:30 1 a [INFO Client 1] : N has been slain.\n")
        c.poll_log()
    die(1)
    die(2)
    assert not any("gestorben" in n for n in c.notices)
    die(3)
    assert sum("Dreimal gestorben" in n for n in c.notices) == 1


def test_spell_builds_do_not_want_sceptres(core):
    core.set_style("Sorceress", "spell", "any")
    assert core.evaluate_text(weapon("minion")).verdict == "unsuitable"
