import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helfer.itemparse import parse_item, ParseError  # noqa: E402
from helfer.scoring import extract_stats, bow_dps, evaluate  # noqa: E402
from helfer.advisor import suggestions  # noqa: E402
from helfer.logwatch import LogState, apply_line, LogWatcher  # noqa: E402
from helfer.storage import Store  # noqa: E402
from helfer.core import Core  # noqa: E402
from tests import samples as S  # noqa: E402
from tests.baum import weg, ziel_baum  # noqa: E402


def test_parse_bow_advanced():
    it = parse_item(S.BOW_ADV)
    assert it.slot == "bow" and it.base == "Rider Bow" and it.name == "Oblivion Strike"
    assert it.req_level == 51 and it.req_dex == 103 and it.item_level == 80
    assert it.phys_dmg == (36, 61)
    assert it.ele_dmg["lightning"] == (5, 82) and it.ele_dmg["fire"] == (27, 36)
    assert abs(it.aps - 1.2) < 1e-9
    dps = bow_dps(it)
    assert round(dps["lightning"], 1) == round((5 + 82) / 2 * 1.2, 1)
    # lokale "Adds X to Y Lightning Damage" auf dem Bogen zählen nicht doppelt
    assert "atk_lightning" not in extract_stats(it)


def test_parse_ring_and_stats():
    it = parse_item(S.RING_RES)
    st = extract_stats(it)
    assert st["res_cold"] == 8 + 15 and st["res_fire"] == 8 and st["str"] == 12
    assert st["eva_flat"] == 143 and st["mana_regen"] == 8
    it2 = parse_item(S.RING_DMG)
    st2 = extract_stats(it2)
    assert st2["atk_lightning"] == 25.5 and st2["life"] == 68 and st2["res_lightning"] == 29


def test_parse_amulet():
    st = extract_stats(parse_item(S.AMULET))
    assert st["spirit"] == 30 and st["proj_lvl"] == 3 and st["res_fire"] == 17 and st["res_chaos"] == 17
    assert st["rarity"] == 18


def test_not_an_item():
    try:
        parse_item("hallo")
    except ParseError:
        return
    assert False


def test_ring_upgrade_vs_res_ring():
    eq = {"ring1": parse_item(S.RING_RES), "ring2": parse_item(S.RING_RES)}
    ev = evaluate(parse_item(S.RING_DMG), eq, 45)
    assert ev.verdict == "upgrade", (ev.headline, ev.pros, ev.cons)
    assert any("Blitzschaden zu Angriffen" in r.text for r in ev.pros)


def test_boots_ms_warning():
    eq = {"boots": parse_item(S.BOOTS_MS)}
    ev = evaluate(parse_item(S.BOOTS_NO_MS), eq, 35)
    assert ev.verdict != "upgrade"
    assert any("Bewegungsgeschwindigkeit" in w for w in ev.warnings)
    ev2 = evaluate(parse_item(S.BOOTS_MS), {"boots": parse_item(S.BOOTS_NO_MS)}, 35)
    assert ev2.verdict == "upgrade", ev2.headline


def test_bow_compare():
    eq = {"bow": parse_item(S.BOW_ADV)}
    ev = evaluate(parse_item(S.BOW_BIG), eq, 80)
    assert ev.verdict == "upgrade"
    ev2 = evaluate(parse_item(S.BOW_ADV), {"bow": parse_item(S.BOW_BIG)}, 80)
    assert ev2.verdict == "worse"


def test_level_requirement_warning():
    ev = evaluate(parse_item(S.BOW_BIG), {}, 20)
    assert any("Level 78" in w for w in ev.warnings)


def test_flask_and_unsuitable():
    ev = evaluate(parse_item(S.FLASK_NEW), {"life_flask": parse_item(S.FLASK_OLD)}, 25)
    assert any("Flask-Stufe" in r.text for r in ev.pros)
    ev2 = evaluate(parse_item(S.UNIQUE_FOCUS), {}, 30)
    assert ev2.verdict == "unsuitable"


def test_advisor():
    eq = {"boots": parse_item(S.BOOTS_NO_MS), "life_flask": parse_item(S.FLASK_OLD), "ring1": parse_item(S.RING_RES)}
    sug = suggestions(eq, 30)
    texts = " | ".join(s.text for s in sug)
    assert "Movement Speed" in texts and "Giant Life Flask" in texts and "Waffe speichern" in texts
    assert "Speichere dein Gear" in suggestions({}, 5)[0].text


def test_log():
    st = LogState()
    for ln in S.LOG_LINES.splitlines():
        apply_line(st, ln)
    assert st.level == 17 and st.character == "Testheldin" and st.char_class == "Deadeye"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        p = os.path.join(d, "Client.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(S.LOG_LINES)
        w = LogWatcher(p)
        assert w.state.level == 17
        with open(p, "a", encoding="utf-8") as f:
            f.write("2026/12/11 22:00:00 1 2 [INFO Client 1] : Testheldin (Deadeye) is now level 18\n")
        assert w.poll() and w.state.level == 18


def test_core_save_rings():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        store = Store(d)
        core = Core(store)
        core.set_manual_level(45)
        assert "Ring 1" in core.save_text(S.RING_RES)
        assert "schon gespeichert" in core.save_text(S.RING_RES)
        assert "Ring 2" in core.save_text(S.RING_DMG)
        # dritter Ring ersetzt den schwächeren (RING_RES)
        msg = core.save_text(S.RING_DMG.replace("Grim Loop", "Other Loop"))
        assert "Ring 1" in msg
        store2 = Store(d)
        assert set(store2.equipped) == {"ring1", "ring2"}
        ev = core.evaluate_text(S.BOOTS_MS)
        assert ev.verdict == "first"
        assert core.evaluate_text("kein item") is None and core.message


def _core_with_log(d, text, level=None):
    p = os.path.join(d, "Client.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    store = Store(os.path.join(d, "daten"))
    store.settings["log_path"] = p
    if level:
        store.settings["manual_level"] = level
    return Core(store), p


def test_log_campaign_tracking():
    st = LogState()
    for ln in (S.LOG_CAMPAIGN + S.LOG_BEIRA).splitlines():
        apply_line(st, ln)
    assert st.zone_id == "G1_4" and st.zone_name == "The Grelwood" and st.area_level == 4
    pr = st.progress()
    assert "Honed Instincts" in pr.allocated and "Clean Shot" not in pr.allocated
    assert pr.passive_points == 2 and pr.zones == ["G1_1", "G1_2", "G1_4"]
    assert "+10% to [Resistances|Cold Resistance]" in pr.bonuses


def test_tree_and_bosses():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core, p = _core_with_log(d, S.LOG_CAMPAIGN)
        ts = core.tree_status()
        assert ts.tracked and ts.nodes == [] and ts.variant["name"] == "Ziel-Baum importieren"
        bs = core.boss_status()
        assert bs.act == 1 and bs.zone_name == "The Grelwood"
        names = [z.name for z in bs.zones]
        # Beira (Clearfell) ist noch offen und wird zuerst gezeigt
        assert names[0] == "Clearfell" and "noch offen" in bs.zones[0].bosses[0][2]
        cur = [z for z in bs.zones if z.current][0]
        assert cur.name == "The Grelwood" and cur.bosses[0][0] == "Areagne"
        # Beira erledigt -> Clearfell verschwindet, Kälteresistenz zählt mit
        with open(p, "a", encoding="utf-8") as f:
            f.write(S.LOG_BEIRA)
        assert core.poll_log()
        assert [z.name for z in core.boss_status().zones][0] == "The Grelwood"
        assert core.quest_bonus_totals() == {"res_cold": 10.0}
        core.save_progress(force=True)
        # Neustart: setzt an der gespeicherten Stelle fort, ohne doppelt zu zählen
        core2 = Core(core.store)
        pr = core2.progress()
        assert pr.passive_points == 2 and pr.bonuses.count("+10% to [Resistances|Cold Resistance]") == 1


def test_unknown_act_and_level_warning():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        txt = S.LOG_CAMPAIGN + ('2026/12/11 23:00:00 9 2caa1afc [DEBUG Client 4388] '
                                'Generating level 58 area "G5_1" with seed 9\n')
        core, _p = _core_with_log(d, txt)
        bs = core.boss_status()
        assert bs.act == 5 and bs.zones[0].name == "Oriath Harbour"
        assert "Level unter dem Gebiet" in bs.level_warning


def test_buildcheck_bow():
    from helfer.buildcheck import check
    bc = check(parse_item(S.BOW_ADV), 50)
    assert bc.total >= 3 and any(ok is True for ok, _t in bc.checks) and any(ok is False for ok, _t in bc.checks)
    boots = check(parse_item(S.BOOTS_NO_MS), 30)
    assert boots.missing_must and not boots.checks[0][0]


def test_evaluate_has_buildcheck():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        store = Store(d)
        core = Core(store)
        core.set_manual_level(20)
        ev = core.evaluate_text(S.BOOTS_MS)
        assert ev.match is not None and ev.match.checks[0][0] is True


def test_gems_runes_charms():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core = Core(Store(d))
        core.set_manual_level(20)
        ev = core.evaluate_text(S.UNCUT_SUPPORT)
        assert ev.slot_label == "Uncut Support Gem" and "Hauptskill" in ev.tips[0]
        ev = core.evaluate_text(S.GEM_INNERVATE)
        assert ev.verdict == "info" and "verstärkt" in ev.headline
        ev = core.evaluate_text(S.GEM_UNKNOWN)
        assert ev.headline
        ev = core.evaluate_text(S.RUNE_STORM)
        assert ev.verdict == "upgrade" and ev.headline == "Gut für Bogen und Rüstung"
        ev = core.evaluate_text(S.CHARM_SILVER)
        assert "Thawing" in ev.tips[0]


def test_crafting_keep_history():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core = Core(Store(d))
        core.set_manual_level(46)
        # Ring mit Resistenz ist schlechter als ein Schadensring -> behalten fürs Tauschen
        core.set_manual_level(45)
        core.save_text(S.RING_DMG)
        core.save_text(S.RING_DMG.replace("Grim Loop", "Other Loop"))
        ev = core.evaluate_text(S.RING_RES)
        assert ev.verdict in ("worse", "sidegrade")
        assert any(t.startswith("Behalten statt verkaufen") for t in ev.tips)
        core.evaluate_text(S.RING_DMG.replace("Grim Loop", "Third Loop"))
        assert len(core.history) >= 2 and core.best_in_history()


def test_boss_res_hint():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        txt = S.LOG_CAMPAIGN + ('2026/12/11 21:00:00 9 2caa1afc [DEBUG Client 4388] '
                                'Generating level 15 area "G1_15" with seed 9\n')
        core, _p = _core_with_log(d, txt)
        bs = core.boss_status()
        geonor = [b for z in bs.zones for b in z.bosses if b[0] == "Count Geonor"][0]
        assert "deine Kälteres: 0 %" in geonor[2] and "zu wenig" in geonor[2]


def test_find_log_helpers():
    from helfer.logwatch import _vdf_libraries, find_log
    vdf = '"libraryfolders"\n{\n "0"\n {\n  "path"  "C:\\\\Program Files (x86)\\\\Steam"\n }\n "1"\n {\n  "path"  "G:\\\\SteamLibrary"\n }\n}'
    assert _vdf_libraries(vdf) == ["C:\\Program Files (x86)\\Steam", "G:\\SteamLibrary"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for n in ("Client.txt", "LatestClient.txt"):
            open(os.path.join(d, n), "w").close()
        # versehentlich LatestClient.txt gewählt -> Client.txt wird genommen
        assert find_log(os.path.join(d, "LatestClient.txt")) == os.path.join(d, "Client.txt")


NEW_CHAR = """2026/12/11 20:05:00 1 2caa22f9 [DEBUG Client 6036] Generating level 1 area "G1_1" with seed 1
2026/12/11 20:05:01 1 7fbd1225 [INFO Client 6036] [SCENE] Set Source [The Riverbank]
2026/12/11 20:07:00 2 3ef23348 [INFO Client 6036] : Neue_Heldin (Ranger) is now level 2
"""


def test_new_character_switch():
    old = ("2026/12/06 19:29:30 22713218 3ef23348 [INFO Client 18508] : zweitheldin (Ranger) is now level 10\n"
           '2026/12/10 18:24:23 2779281 2caa22f9 [DEBUG Client 6036] Generating level 15 area "G1_town" with seed 1\n')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core, p = _core_with_log(d, old)
        assert core.level == 10 and core.store.settings["gear_owner"] == "zweitheldin"
        core.save_text(S.BOOTS_MS)
        assert "boots" in core.store.equipped
        lines = NEW_CHAR.splitlines(keepends=True)
        with open(p, "a", encoding="utf-8") as f:
            f.writelines(lines[:2])
        assert core.poll_log()
        # sofort umgeschaltet: Level 1, Gear leer, altes Gear gesichert
        assert core.level == 1 and "neuer Charakter" in core.level_source
        assert core.store.equipped == {} and "Neuer Charakter" in core.message
        assert os.path.isfile(os.path.join(d, "daten", "ausruestung_zweitheldin.json"))
        core.save_text(S.RING_RES)
        with open(p, "a", encoding="utf-8") as f:
            f.writelines(lines[2:])
        core.poll_log()
        assert core.log.state.character == "Neue_Heldin" and core.level == 2
        assert core.store.settings["gear_owner"] == "Neue_Heldin" and "ring1" in core.store.equipped
        assert core.progress().zones == ["G1_1"]
        # zurück zum alten Charakter -> dessen Gear kommt wieder
        with open(p, "a", encoding="utf-8") as f:
            f.write("2026/12/11 21:00:00 3 3ef23348 [INFO Client 6036] : zweitheldin (Ranger) is now level 11\n")
        core.poll_log()
        assert "boots" in core.store.equipped and "ring1" not in core.store.equipped


def test_level_up_notices():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core, p = _core_with_log(d, S.LOG_CAMPAIGN)          # Testheldin, Level 4
        assert core.notices == []                             # Startstand löst nichts aus
        with open(p, "a", encoding="utf-8") as f:
            f.write("2026/12/11 21:00:00 1 3ef23348 [INFO Client 4388] : Testheldin (Ranger) is now level 10\n")
        core.poll_log()
        assert core.notice_new and any("Lv 10: Neue Flask-Stufe: Medium" in n for n in core.notices)
        with open(p, "a", encoding="utf-8") as f:
            f.write("2026/12/11 21:30:00 1 3ef23348 [INFO Client 4388] : Testheldin (Ranger) is now level 16\n")
        core.poll_log()
        joined = " | ".join(core.notices)
        assert "Lv 16: Neue Flask-Stufe: Greater" in joined
        core.ack_notices()
        assert core.notices == []
        # anderer Charakter mit höherem Level -> keine falschen Hinweise
        with open(p, "a", encoding="utf-8") as f:
            f.write("2026/12/11 22:00:00 1 3ef23348 [INFO Client 4388] : Alt_Char (Ranger) is now level 50\n")
        core.poll_log()
        assert core.notices == []


def test_milestones():
    from helfer import milestones as M
    assert M.for_level(2) == []
    assert any("Medium" in t for t in M.for_level(10))


def test_xp_multiplier():
    from helfer.core import xp_multiplier
    assert xp_multiplier(20, 20) == 1.0
    assert xp_multiplier(20, 23) == 1.0            # Schutzbereich 4 nach unten
    assert 0.5 < xp_multiplier(23, 20) < 0.57      # 3 Level drüber: nur noch ~56 %
    assert xp_multiplier(60, 1) == 0.01


def test_stats_run_gear():
    log = (S.LOG_CAMPAIGN
           + "2026/12/11 20:13:00 7 f0c29dd3 [INFO Client 4388] : Testheldin has been slain.\n"
           + "2026/12/11 20:13:30 7 f0c29dd3 [INFO Client 4388] : Somebody has been slain.\n"
           + "2026/12/11 20:14:00 7 f0c29dd3 [INFO Client 4388] : Testheldin has received +20 to maximum Life.\n"
           + "2026/12/11 20:15:00 8 2caa1afc [DEBUG Client 4388] Generating level 16 area \"G2_1\" with seed 4\n"
           + "2026/12/11 20:16:00 9 3ef232c2 [INFO Client 4388] : Testheldin (Ranger) is now level 5\n")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        core, _p = _core_with_log(d, log)
        rs = core.run_stats()
        assert rs["deaths"] == 1 and rs["death_log"][0][1] == "The Grelwood"
        assert [a.label for a in rs["acts"]] == ["Akt 1", "Akt 2"] and rs["acts"][1].running
        assert rs["acts"][0].deaths == 1 and 600 < rs["active_s"] < 1000
        xp = core.xp_status()
        assert xp and xp[1] == -11 and "gefährlich" in xp[2]
        core.save_text(S.BOOTS_NO_MS)
        core.save_text(S.RING_RES)
        st = core.char_stats()
        assert st["life"] >= 20 and st["res"]["cold"] > 0 and st["move"] == 0
        rows, weakest = core.gear_overview()
        assert [r.slot for r in rows][:2] == ["bow", "quiver"]
        assert weakest and weakest[0].startswith("Stiefel")



# ------------------------------------------------------------- Crafting und Browser
def test_affix_parse():
    it = parse_item(S.BODY_STUDDED)
    assert it.sockets == 2 and len(it.prefixes) == 3 and len(it.suffixes) == 3
    life = it.prefixes[0]
    assert life.name == "Virile" and life.tier == 6 and life.rolls == [(130, 120, 139)]
    assert abs(life.roll_pct - 10 / 19) < 1e-6
    assert it.prefixes[1].lines == ["+70 to Evasion Rating", "36% increased Evasion Rating"]
    ring = parse_item(S.RING_PRISMATIC)
    assert ring.suffixes[2].source == "crafted" and ring.affixes[0].kind == "implicit"
    # einfache Kopie ohne { … }-Blöcke: keine Affix-Infos, Mods trotzdem da
    simple = "\n".join(ln for ln in S.RING_PRISMATIC.splitlines() if not ln.startswith("{"))
    it2 = parse_item(simple)
    assert not it2.has_affix_info and len(it2.mods) == 7
    from helfer.crafting import analyze
    assert analyze(it2, 66, {}).needs_advanced_copy


def test_craft_magic_bases():
    from helfer.crafting import analyze
    top = analyze(parse_item(S.BOW_OBLIT_MAGIC_TOP), 66, {})
    assert top.potential in ("Hoch", "Mittel") and any("Abrasion" in s.title for s in top.steps)
    weak = analyze(parse_item(S.BOW_OBLIT_MAGIC), 66, {})
    assert weak.potential in ("Gering", "Kaum") and weak.score < top.score


def test_craft_rare_steps():
    from helfer.crafting import analyze
    res_gap = {"res_fire": 88, "res_cold": 45, "res_lightning": 62}
    ring = analyze(parse_item(S.RING_PRISMATIC_2), 66, res_gap)
    assert "Dextral Exaltation" in ring.steps[0].title          # Resistenzen fehlen -> Suffix
    assert any("Essenz-Mod" in n for n in ring.notes)
    body = analyze(parse_item(S.BODY_STUDDED), 66, res_gap)
    assert any("Annulment" in s.title or "Annulment" in s.detail for s in body.steps)
    bow = analyze(parse_item(S.BOW_OBLIT_RARE), 66, {})
    assert "Sinistral Exaltation" in bow.steps[0].title


def test_craft_five_mods_desecrate():
    from helfer.crafting import analyze
    txt = S.BOW_OBLIT_RARE.replace('''{ Suffix Modifier "of Absorption"''', '''{ Prefix Modifier "Glinting" (Tier: 3) — Damage, Physical, Attack }
Adds 20(18-24) to 35(30-40) Physical Damage
{ Suffix Modifier "of Absorption"''')
    rep = analyze(parse_item(txt), 66, {})
    assert any(s.title.startswith("Desecraten: Preserved Jawbone") for s in rep.steps), [s.title for s in rep.steps]


def test_web_state_and_actions():
    import json
    import threading
    import urllib.request
    from helfer.webserver import Hub, make_server
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        store = Store(d)
        store.settings["manual_level"] = 66
        store.put("body", parse_item(S.BODY_STUDDED))
        core = Core(store)
        hub = Hub(core)
        # freien Port suchen
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        srv = make_server(hub, port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"

        def post(data, header=True):
            req = urllib.request.Request(base + "/api/action", data=json.dumps(data).encode(), method="POST",
                                         headers={"Content-Type": "application/json", **({"X-Helfer": "1"} if header else {})})
            return json.loads(urllib.request.urlopen(req).read())

        try:
            assert post({"action": "eval_text", "text": S.BOW_OBLIT_MAGIC_TOP})["ok"]
            st = json.loads(urllib.request.urlopen(base + "/api/state").read())
            assert st["last"]["craft"]["potential"] in ("Hoch", "Mittel") and st["level"] == 66
            assert st["gear"][3]["title"].startswith("Chimeric Skin")
            try:
                post({"action": "ack_notices"}, header=False)
                assert False, "POST ohne X-Helfer muss abgelehnt werden"
            except urllib.error.HTTPError as e:
                assert e.code == 403
            assert post({"action": "save_settings", "settings": {"web_scale": 5, "sound": False}})["ok"]
            assert store.settings["web_scale"] == 2.0 and store.settings["sound"] is False
            html = urllib.request.urlopen(base + "/").read().decode()
            assert "PoE2 Helfer" in html
        finally:
            srv.shutdown()


def test_damage_model_counts_gear_flat():
    """Bogen-Vergleich: flacher Schaden von Köcher/Ringen kommt auf jeden Pfeil – die Bogen-DPS allein überschätzen."""
    from helfer.scoring import damage_index
    bow_big, bow_small = parse_item(S.BOW_BIG), parse_item(S.BOW_ADV)
    ring = parse_item(S.RING_DMG)
    only_bow = damage_index([bow_big], 66) / damage_index([bow_small], 66)
    with_ring = damage_index([bow_big, ring, ring], 66) / damage_index([bow_small, ring, ring], 66)
    assert with_ring < only_bow          # Gear-Schaden verdünnt den Unterschied der Bögen
    # gleiches Teil gegen sich selbst: 0 %
    eq = {"bow": bow_small, "ring1": ring, "ring2": parse_item(S.RING_RES)}
    ev = evaluate(bow_small, eq, 66)
    assert ev.verdict == "sidegrade" and "Ungefähr gleichwertig" in ev.headline
    # Kehrwert: A statt B und B statt A passen zueinander
    a = evaluate(bow_big, eq, 66)
    eq2 = dict(eq, bow=bow_big)
    b = evaluate(bow_small, eq2, 66)
    import re
    pa = float(re.search(r"Schaden \+([\d,]+) %", a.headline).group(1).replace(",", "."))
    pb = float(re.search(r"Schaden −([\d,]+) %", b.headline).group(1).replace(",", "."))
    assert abs((1 + pa / 100) * (1 - pb / 100) - 1) < 0.01


def test_res_overcap_not_inflated():
    """Resistenz über dem Ziel zählt im Vergleich und im Slot-Wert gleich wenig."""
    from helfer.scoring import slot_value
    r = parse_item(S.RING_RES)
    capped = [parse_item(S.BODY_STUDDED), parse_item(S.RING_PRISMATIC)]
    v_capped = slot_value(r, capped, 66, {"res_cold": 80, "res_fire": 80, "res_lightning": 80})
    v_open = slot_value(r, capped, 66, {})
    assert v_capped < v_open


def test_passive_ids_and_respec():
    """Log merkt sich Knoten-IDs; der Umskill-Plan entfernt von außen nach innen und verteilt zusammenhängend."""
    from collections import deque
    from helfer import passives as PS
    from helfer.logwatch import scan_passive_ids
    st = LogState()
    for ln in (S.LOG_CAMPAIGN + S.LOG_BEIRA).splitlines():
        apply_line(st, ln)
    pr = st.chars["Testheldin"]
    assert pr.alloc_ids == {"dexterity13": 1, "ranger_huntress_notable2": 1}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        path = os.path.join(d, "Client.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(S.LOG_CAMPAIGN + S.LOG_BEIRA)
        assert scan_passive_ids(path, chunk=64)["Testheldin"] == pr.alloc_ids
    nodes, adj, by_sid, _st = PS._data()
    spec = ziel_baum()
    want = set(spec["main"]) | set(spec["set1"]) | set(spec["set2"])
    start = by_sid["ranger596"]
    dist = weg(start)
    aussen = next(n for n in dist if n != start and n not in want and adj[n] & want)          # ein Punkt am Rand, der nicht zum Ziel gehört
    have = {n for n in want if dist[n] <= dist[aussen] - 1}
    plan = PS.plan_import(spec, have | {aussen})
    assert aussen in {x["id"] for x in plan["remove"] + plan["remove_last"]}
    alloc = have | {aussen, start}
    for x in plan["remove"]:                # jeder Schritt lässt den Rest am Start hängen
        alloc.discard(x["id"])
        seen, q = {start}, deque([start])
        while q:
            y = q.popleft()
            for z in adj[y]:
                if z in alloc and z not in seen:
                    seen.add(z)
                    q.append(z)
        assert seen == alloc
    for x in plan["add"]:                   # jeder neue Punkt grenzt an einen verteilten
        assert adj[x["id"]] & alloc
        alloc.add(x["id"])
    assert alloc - {start} - {x["id"] for x in plan["remove_last"]} == want
    assert plan["counts"]["keep"] + plan["counts"]["add"] == len(want)
    assert len(PS.plan_import(spec, set())["add"]) == len(want)


def test_core_respec_and_ring_save():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        log = os.path.join(d, "Client.txt")
        with open(log, "w", encoding="utf-8") as f:
            f.write(S.LOG_CAMPAIGN)
        store = Store(os.path.join(d, "daten"))
        store.settings.update({"log_path": log})
        core = Core(store)
        import time
        for _ in range(50):                 # Hintergrundsuche nach Knoten-IDs abwarten
            core.poll_log()
            if not core.scan_running:
                break
            time.sleep(0.05)
        assert core.respec_plan().get("need_import") and core.progress().ids_scanned
        # Ringe: der schwächere im Zusammenspiel wird ersetzt – wie in der Bewertung
        core.save_text(S.RING_RES)
        core.save_text(S.RING_DMG)
        ev = core.evaluate_text(S.RING_PRISMATIC)
        core.save_text(S.RING_PRISMATIC)
        assert store.equipped[ev.slot].title == parse_item(S.RING_PRISMATIC).title


def _pob_xml():
    """PoB-Export (PoE2-Format) mit einem erfundenen Baum."""
    from helfer import passives as PS
    v = ziel_baum()
    nodes_, _adj, by_sid, _st = PS._data()
    start = by_sid["ranger596"]
    dex = next(i for i in v["main"] if nodes_[i]["kind"] == 5)
    nodes = ",".join(str(i) for i in v["main"] + v["set1"] + v["set2"] + [start, 46990, 30, 12033, 99999999])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2>
 <Build level="94" className="Ranger" ascendClassName="Deadeye" mainSocketGroup="1"/>
 <Tree activeSpec="2">
  <Spec title="Lv 70" treeVersion="1_0" nodes="{v['main'][0]}"/>
  <Spec title="Lv 94" treeVersion="1_0" ascendancyInternalId="Ranger1" nodes="{nodes}">
   <WeaponSet1 nodes="{','.join(map(str, v['set1']))}"/>
   <WeaponSet2 nodes="{','.join(map(str, v['set2']))}"/>
   <Overrides><AttributeOverride strNodes="" dexNodes="{dex}" intNodes=""/></Overrides>
  </Spec>
 </Tree>
 <Skills activeSkillSet="1"><SkillSet id="1">
  <Skill enabled="true" label="Clear"><Gem nameSpec="Rapid Attacks II" gemId="Metadata/Items/Gems/SupportGemRapidAttacksTwo"/>
   <Gem nameSpec="Ice Shot" gemId="Metadata/Items/Gem/SkillGemIceShot"/><Gem nameSpec="Fork" gemId="Metadata/Items/Gems/SupportGemFork"/></Skill>
  <Skill enabled="false"><Gem nameSpec="Snipe" gemId="Metadata/Items/Gems/SkillGemSnipe"/></Skill>
 </SkillSet></Skills>
</PathOfBuilding2>""", v, dex


def test_build_import_pob_and_planner_roundtrip():
    from helfer import buildimport as BI
    xml, v, dex = _pob_xml()
    code = BI.encode(xml)
    b = BI.import_text(code)
    assert b["level"] == 94 and b["ascendancy"] == "Deadeye" and b["active"] == 1 and len(b["specs"]) == 2
    sp = b["specs"][1]
    assert sp["main"] == sorted(v["main"]) and sp["set1"] == sorted(v["set1"]) and sp["set2"] == sorted(v["set2"])
    assert sp["attr"][str(dex)] == "dex" and sp["unknown"] == 1
    assert sp["asc"] == ["Gathering Winds", "Endless Munitions"] or set(sp["asc"]) == {"Gathering Winds",
                                                                                      "Endless Munitions"}
    assert b["title"].startswith("Ice Shot Deadeye Lv 94")
    clear = b["skills"][0]
    assert [g["name"] for g in clear["gems"]] == ["Ice Shot", "Rapid Attacks II", "Fork"]
    assert [g["support"] for g in clear["gems"]] == [False, True, True]
    # Links erkennen (ohne Download)
    assert BI.raw_url("https://pob.codes/b/5HRfrwDc0Ab") == "https://api.pob.codes/5HRfrwDc0Ab/raw"
    assert BI.raw_url("pobb.in/AbC_12-x") == "https://pobb.in/pob/AbC_12-x"
    assert BI.raw_url("https://maxroll.gg/poe2/pob/1a2b")
    assert BI.raw_url(code) is None
    for bad in ("kein code!!", "https://example.com/build/1"):
        try:
            BI.import_text(bad)
            raise AssertionError("Fehler erwartet")
        except BI.ImportError_:
            pass
    # Build-Planner-Datei schreiben und wieder lesen
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        path = BI.write_planner_file(b, 1, d)
        assert path.endswith("(Helfer).build")
        import json
        data = json.load(open(path, encoding="utf-8"))
        assert data["ascendancy"] == "Ranger1"
        assert any(isinstance(p, dict) and p.get("weapon_set") == 2 for p in data["passives"])
        assert "AscendancyRanger1Notable3" in data["passives"]
        assert data["skills"][0]["id"] == "Metadata/Items/Gem/SkillGemIceShot"
        files = BI.list_planner_files(d)
        assert len(files) == 1
        b2 = BI.read_planner_file(files[0]["name"], d)
        s2 = b2["specs"][0]
        assert s2["main"] == sp["main"] and s2["set1"] == sp["set1"] and s2["set2"] == sp["set2"]
        assert b2["ascendancy"] == "Deadeye" and b2["skills"][0]["gems"][0]["name"] == "Ice Shot"
        try:
            BI.read_planner_file("../x.build", d)
            raise AssertionError("Pfad außerhalb des Ordners")
        except BI.ImportError_:
            pass


def test_core_import_respec():
    from helfer import buildimport as BI, profiles as PR
    xml, v, _dex = _pob_xml()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        log = os.path.join(d, "Client.txt")
        with open(log, "w", encoding="utf-8") as f:
            f.write(S.LOG_CAMPAIGN)
        store = Store(os.path.join(d, "daten"))
        store.settings.update({"log_path": log})
        if True:
            core = Core(store)
            assert core.respec_plan().get("need_import")
            assert core.start_import(BI.encode(xml))
            import time
            for _ in range(100):
                if core.poll_log() and not core.import_state["running"]:
                    break
                time.sleep(0.02)
            assert core.import_state["info"].startswith("Importiert"), core.import_state
            assert os.path.isfile(core.target_path)
            rp = core.respec_plan()
            assert rp["vid"] == "imp1" and rp["counts"]["target"] == len(v["main"]) + len(v["set1"]) + len(v["set2"])
            assert rp["add"] and all(a["name"] for a in rp["add"])
            core.set_import_spec(0)
            assert core.respec_plan()["counts"]["target"] == 1
            # neu starten: Ziel-Baum und Profil bleiben erhalten
            core2 = Core(Store(os.path.join(d, "daten")))
            assert core2.target_build and PR.spec_index() == 0
            core2.clear_target()
            assert core2.respec_plan().get("need_import")
            # Import ohne Client.txt (Log nicht gefunden)
            store3 = Store(os.path.join(d, "daten3"))
            store3.settings["log_path"] = os.path.join(d, "fehlt.txt")
            core3 = Core(store3)
            core3.log = None
            assert core3.start_import(BI.encode(xml))
            for _ in range(100):
                if core3.poll_log():
                    break
                time.sleep(0.02)
            assert core3.target_build
