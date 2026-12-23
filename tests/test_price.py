"""Kurse aus dem öffentlichen Currency-Exchange-Feed und Links zur Trade-Seite."""
import json
import time

import pytest

from helfer import fahrplan as FP
from helfer import pricecheck as PC
from helfer import spieldaten as SD
from helfer.itemparse import parse_item

RING = """Item Class: Rings
Rarity: Rare
Glyph Spiral
Topaz Ring
--------
Requires: Level 60
--------
Item Level: 76
--------
+25% to Lightning Resistance (implicit)
--------
Adds 7 to 9 Physical Damage to Attacks
38% increased Fire Damage
21% increased Lightning Damage
+32 to Dexterity
38% increased Mana Regeneration Rate
+29% to Fire Resistance
"""

BOW = """Item Class: Bows
Rarity: Rare
Oblivion Mark
Obliterator Bow
--------
Quality: +23% (augmented)
Physical Damage: 277-500 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.32 (augmented)
--------
Requires: Level 78, 163 Dex
--------
Item Level: 82
--------
40% increased Physical Damage (rune)
--------
90% increased Elemental Damage with Attacks
168% increased Physical Damage
Gain 42 Mana per enemy killed
15% increased Attack Speed
Adds 24 to 41 Physical Damage
+2 to Level of all Attack Skills
--------
Corrupted
"""

UNIQUE = """Item Class: Helmets
Rarity: Unique
Radiant Grief
Lace Hood
--------
Evasion Rating: 165 (augmented)
--------
Requires: Level 16, 25 Dex
--------
Item Level: 76
--------
96% increased Evasion Rating
+34 to maximum Life
+31% to Fire Resistance
"""

OMENS = """Item Class: Stackable Currency
Rarity: Currency
Omen of Abyssal Echoes
--------
Stack Size: 3/10
--------
Some text
"""

PLAIN_GEM = """Item Class: Skill Gems
Rarity: Gem
Ice Shot
--------
Level: 20
"""

NAMES = {v: k for k, v in SD.spiel()["goods"].items()}
DIV, CHAOS, EX, OMEN = (NAMES[n] for n in ("Divine Orb", "Chaos Orb", "Exalted Orb", "Omen of Abyssal Echoes"))
LIGA = "Testliga"


def mk(a, va, b, vb, league=LIGA):
    return {"league": league, "market_id": f"{a}|{b}", "market_pair": [a, b], "volume_traded": {a: va, b: vb}}


MARKETS = [mk(DIV, 10, CHAOS, 250), mk(DIV, 10, EX, 3000), mk(OMEN, 4, CHAOS, 100), mk(OMEN, 100, EX, 40000), mk(DIV, 0, OMEN, 0),
           mk(DIV, 1, CHAOS, 5, "HC " + LIGA)]


class Feed:
    def __init__(self, hours=None):
        self.calls, self.hours = [], hours

    def __call__(self, url):
        h = int(url.rsplit("/", 1)[1])
        self.calls.append(h)
        if self.hours is not None and h not in self.hours:
            raise PC.PriceError("fehlt")
        return {"markets": MARKETS}


def market(tmp_path, http=None, now=100.5 * 3600):
    clock = [now]
    m = PC.Market(str(tmp_path), LIGA, http=http or Feed(), clock=lambda: clock[0])
    return m, clock


def test_rates_use_what_was_really_traded():
    r = PC.rates_from(MARKETS, SD.spiel()["goods"])[LIGA]
    assert r["Divine Orb"] == 1 and r["Chaos Orb"] == pytest.approx(1 / 25) and r["Exalted Orb"] == pytest.approx(1 / 300)
    assert r["Omen of Abyssal Echoes"] == pytest.approx(400 / 300)          # der Markt mit dem größeren Umsatz zählt


def test_feed_is_asked_once_per_hour_and_kept_on_disk(tmp_path):
    http = Feed()
    m, clock = market(tmp_path, http)
    m.refresh()
    m.refresh()
    assert http.calls == [99 * 3600]
    assert PC.Market(str(tmp_path), LIGA, http=http, clock=lambda: clock[0]).find("Omen of Abyssal Echoes")
    clock[0] += 3600
    m.refresh()
    assert http.calls == [99 * 3600, 100 * 3600]


def test_missing_newest_hour_falls_back(tmp_path):
    http = Feed({98 * 3600})
    m, _ = market(tmp_path, http)
    m.refresh()
    assert m.hour == 98 * 3600 and http.calls == [99 * 3600, 98 * 3600]


def test_leagues_come_from_the_feed_busiest_first(tmp_path):
    m, _ = market(tmp_path)
    assert m.leagues() == [LIGA, "HC " + LIGA]


def test_currency_price_and_stack(tmp_path):
    m, _ = market(tmp_path)
    r = PC.check(parse_item(OMENS), m, now=1.0)
    assert r.status == "ok" and r.source == "feed" and r.value_div == pytest.approx(4 / 3) and r.title.startswith("ca. 1,3 Div")
    assert r.stack > 1 and r.conv_stack and "Stapel" in r.lines[0]
    assert PC.check(parse_item(OMENS.replace("Abyssal Echoes", "Something New")), m, now=1.0).title == "Kein Kurs"


def test_gear_gets_a_link_and_no_request(tmp_path):
    m, _ = market(tmp_path)
    for text, want in ((RING, "type_filters"), (BOW, "equipment_filters"), (UNIQUE, "name"), (PLAIN_GEM, "type")):
        r = PC.check(parse_item(text), m, now=1.0)
        assert r.status == "none" and r.source == "link"
        assert r.url.startswith("https://www.pathofexile.com/trade2/search/poe2/Testliga/")
        q = FP.decode_trade_id(r.url.rsplit("/", 1)[1])
        assert want in json.dumps(q)


def test_checker_history_switch_and_offline(tmp_path):
    def kaputt(_url):
        raise PC.PriceError("offline")
    m, _ = market(tmp_path, kaputt)
    an = [True]
    pc = PC.PriceChecker(m, enabled=lambda: an[0])

    def wait(raw):
        pc.request(raw)
        for _ in range(200):
            if pc.result(raw)["status"] != "loading":
                return pc.result(raw)
            time.sleep(.01)
    assert wait(OMENS)["status"] == "error"
    assert wait(RING)["status"] == "none"                     # Links brauchen kein Netz
    assert [h["item"]["class"] for h in pc.history()] == ["Rings"]
    an[0] = False
    pc.request(BOW)
    assert pc.result(BOW) is None


def test_amounts_are_short_and_readable():
    rates = {"Chaos Orb": 1 / 25, "Exalted Orb": 1 / 300}
    assert PC.convert(1.86, rates) == ["1,9 Div", "46 Chaos", "558 Ex"]
    assert PC.convert(24, rates) == ["24 Div", "600 Chaos", "7.200 Ex"]
    assert PC.fmt_price(0.2, rates) == "5 Chaos" and PC.fmt_price(0.02, rates) == "6 Exalted"


def test_status_lines_in_parser():
    it = parse_item(UNIQUE + "--------\nTwice Corrupted\n")
    assert it.corrupted and not any("Twice" in m.text for m in it.mods)
    assert parse_item(RING + "--------\nUnidentified (Tier 3)\n").unidentified


def test_popup_gets_price_without_browser(tmp_path):
    """Das Fenster im Spiel muss den Preis selbst anfordern – es ist nicht immer ein Browser-Tab offen."""
    from helfer.browserapp import BrowserApp
    from helfer.core import Core
    from helfer.storage import Store
    store = Store(str(tmp_path))
    store.settings["einsteiger"] = False
    app = BrowserApp(Core(store))
    app.hub.prices.market.http = Feed()
    app.hub.prices.market.league = LIGA
    app.core.evaluate_text(OMENS)
    for _ in range(200):
        d = app._popup_data()
        if d["price"] and d["price"]["status"] != "loading":
            break
        time.sleep(.01)
    assert d["price"]["status"] == "ok" and d["eval"]["headline"] == ""
