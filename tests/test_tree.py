import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helfer import buildimport as BI  # noqa: E402
from helfer import passives as PS  # noqa: E402
from helfer import treeart as TA  # noqa: E402
from tests.baum import ziel_baum  # noqa: E402

def test_refund_gold_curve():
    assert PS.refund_gold(80) == 2900
    assert PS.refund_gold(90) == 5080
    assert PS.refund_gold(100) == 10130
    assert 2400 < PS.refund_gold(78) < 2900


def test_steps_cover_every_new_point_once():
    out = PS.plan_import(ziel_baum(), set())
    flat = [n for g in out["goals"] for n in g["nodes"]]
    assert flat == [x["id"] for x in out["add"]] and len(flat) == len(set(flat)) == 100
    assert {x["tree"] for x in out["add"]} == {"", "1", "2"}


def test_tree_art_covers_tree():
    art = json.loads(TA.art_bytes())
    tree = json.loads(PS.tree_bytes())
    deco = set(art["deco"])
    for n in tree["nodes"]:
        if n[3] in (0, 1, 2, 5) and n[0] not in deco:
            assert str(n[0]) in art["node"], n
    for f in ("PSSkillFrame", "NotableFrameCanAllocate", "AscendancyFrameNotableAllocated"):
        assert len(art["frames"][f]) == 4
    assert art["base"].startswith("https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/")


def test_treeart_only_serves_known_files(tmp_path):
    ta = TA.TreeArt(str(tmp_path))
    assert ta.path("../einstellungen.json") is None
    assert not ta.ready
    (tmp_path / "baum-grafik").mkdir()
    for f in TA.FILES:
        (tmp_path / "baum-grafik" / f).write_bytes(b"RIFF0000WEBP")
    assert ta.ready and ta.path("frame.webp")


def test_planner_file_order_and_notes():
    b = {"title": "Test", "klass": "Ranger", "ascendancy": "Deadeye", "level": 80, "skills": [], "specs": [ziel_baum()], "active": 0}
    out = PS.plan_import(b["specs"][0], set())
    order = [x["id"] for x in out["add"]]
    first = out["goals"][0]
    data = BI.to_build_file(b, 0, order=order, notes={first["id"]: "Schritt 1: Test"})
    entries = [p for p in data["passives"] if isinstance(p, dict) and "additional_text" in p]
    assert any(p["additional_text"].startswith("Schritt 1") for p in entries)
