"""Baut aus dem Core den kompletten Zustand als JSON für die Browser-Oberfläche."""
from __future__ import annotations

from . import buildimport as BI
from . import crafting as CR
from . import fahrplan as FP
from . import profiles as PR
from . import einfach as EF
from . import spieldaten as SD
from . import sprache
from . import spielweisen as SW
from . import plan as P
from . import mapcheck as MC
from . import regexlib as RX
from . import winapi as W
from .core import Core
from .scoring import Evaluation


def _eval(ev: Evaluation | None, best: set[int] | None = None) -> dict | None:
    if ev is None:
        return None
    it = ev.item
    bc = ev.match
    match = None
    if bc is not None and getattr(bc, "checks", None):
        match = {"summary": bc.summary, "checks": [[ok, text] for ok, text in bc.checks], "hits": bc.hits, "total": bc.total, "missing_must": bc.missing_must}
    return {
        "id": id(ev), "title": it.title, "name": it.name, "base": it.base, "rarity": it.rarity,
        "item_class": it.item_class, "item_level": it.item_level, "quality": it.quality, "sockets": it.sockets,
        "corrupted": it.corrupted, "slot": it.slot, "slot_label": ev.slot_label, "verdict": ev.verdict, "headline": ev.headline,
        "compared_with": ev.compared_with, "value_note": getattr(ev, "value_note", ""),
        "pros": [r.text for r in ev.pros], "cons": [r.text for r in ev.cons], "warnings": list(ev.warnings),
        "tips": list(ev.tips), "match": match, "craft": CR.to_dict(ev.craft),
        "best": bool(best and id(ev) in best),
    }


def _respec(core: Core) -> dict | None:
    try:
        return core.respec_plan()
    except Exception as e:  # noqa: BLE001 – der Baum darf die restliche Oberfläche nie mitreißen
        core.log_error("Umskill-Plan", e)
        return None


def _fahrplan(core: Core, stats: dict, league: str | None) -> dict | None:
    try:
        return FP.build_state(core.store, core.level, stats, league, core.plan_context())
    except Exception as e:  # noqa: BLE001 – ein Fehler im Fahrplan darf den Rest nicht mitreißen
        core.log_error("Fahrplan", e)
        return None


def _hk(core: Core, key: str) -> str:
    return W.pretty_hotkey(core.store.settings.get(key, ""))


def _setup() -> dict:
    """Auswahl für den Start-Assistenten und die Einstellungen."""
    return {"classes": [{"name": c["name"], "attr": c["attr"], "asc": [a["name"] for a in c["asc"]],
                         "arch": list(SW.for_class(c["name"])),
                         "ease": SW.CLASS_INFO.get(c["name"], ("", ""))[0], "about": SW.CLASS_INFO.get(c["name"], ("", ""))[1]}
                        for c in SD.classes()],
            "arch": [{"id": k, "name": a["name"], "about": a["about"]} for k, a in SW.ARCH.items()],
            "elements": SW.ELEMENTS}


@SD.cached
def _terms() -> list:
    return sprache.tief(SD.load("begriffe.json"))


def build(core: Core, hotkeys_failed: list[str] | None = None, offline_note: str = "", league: str | None = None) -> dict:
    c = core
    s = c.store.settings
    lvl = c.level
    xp = c.xp_status()
    best = c.best_in_history()
    hist = [_eval(h, best) for h in c.history if h is not c.last_eval][:6]

    rows, weakest = c.gear_overview()
    gear = []
    for r in rows:
        bc = r.check
        gear.append({
            "slot": r.slot, "label": r.label, "title": r.item.title if r.item else None,
            "rarity": r.item.rarity if r.item else None, "weak": r.weak,
            "name": r.item.name if r.item else None, "base": r.item.base if r.item else None,
            "hits": bc.hits if bc is not None else None, "total": bc.total if bc is not None else None,
            "missing_must": bool(bc is not None and bc.missing_must),
            "checks": [[ok, text.split(" (")[0].split(" – ")[0]] for ok, text in (bc.checks if bc else [])
                       if ok is not None],
        })

    ts = c.tree_status()
    v = ts.variant
    tree = {
        "variant": v["name"], "points": list(v["points"]), "tracked": ts.tracked,
        "points_have": ts.points_have, "weapon_have": ts.weapon_have,
        "next": [{"name": n.name, "tree": P.TREE_LABEL[n.tree]} for n in ts.next_nodes],
        "nodes": [{"name": n.name, "tree": P.TREE_LABEL[n.tree], "done": n.done} for n in ts.nodes],
        "asc": [{"name": name, "where": where, "done": name in ts.asc_done,
                 "next": bool(ts.asc_next and ts.asc_next[0] == name)} for name, where in P.ASCENDANCY],
    }

    bs = c.boss_status()
    bosses = {
        "act": bs.act, "zone": bs.zone_name, "area_level": bs.area_level, "note": bs.note,
        "level_warning": bs.level_warning, "res": {k: int(v) for k, v in bs.res.items()},
        "res_target": bs.res_target,
        "zones": [{"name": z.name, "level": z.area_level, "current": z.current,
                   "bosses": [{"name": b[0], "kind": b[1], "hint": b[2], "done": b[3]} for b in z.bosses]}
                  for z in bs.zones],
    }

    rs = c.run_stats()
    run = None
    if rs:
        run = {"char": rs["char"], "active_s": rs["active_s"], "level": rs["level"], "lvl_per_h": rs["lvl_per_h"],
               "deaths": rs["deaths"],
               "acts": [{"label": a.label, "seconds": a.seconds, "deaths": a.deaths, "running": a.running}
                        for a in rs["acts"]],
               "death_log": [{"act": a, "zone": z, "level": lv} for a, z, lv in rs["death_log"]]}

    ph = c.phase()
    st = c.char_stats()
    import time as _t
    now = _t.time()
    maps = None
    if c.log:
        try:
            maps = c.log.state.maps.to_ui(now, lvl)
        except Exception as e:  # noqa: BLE001 – der Tracker darf die Oberfläche nie mitreißen
            c.log_error("Map-Tracker", e)
    ratings = [{"key": k, "rating": v, "label": MC.LABEL.get(v, "")} for k, v in sorted(c.map_ratings.user.items())
               if v]
    return {
        "level": lvl, "level_source": c.level_source, "manual_level": not (c.log and c.log.state.level),
        "char": {"name": c.log.state.character, "class": c.log.state.char_class} if c.log else None,
        "zone": c.log.state.zone_name if c.log else None,
        "xp": {"mult": xp[0], "diff": xp[1], "text": xp[2]} if xp else None,
        "stats": st, "notices": list(c.notices), "message": c.message, "offline": offline_note,
        "last": EF.add(_eval(c.last_eval, best), bool(s.get("einsteiger")), _hk(c, "hotkey_save")), "history": hist,
        "upgrades": [{"priority": u.priority, "text": u.text} for u in c.next_upgrades(5)],
        "phase": {"name": ph["name"], "tips": list(ph["tips"])},
        "gear": gear, "weakest": weakest, "tree": tree, "bosses": bosses, "run": run,
        "vendor_regex": c.vendor_regex(),
        "craft_guide": CR.guide(),
        "hotkeys": {"evaluate": _hk(c, "hotkey_evaluate"), "save": _hk(c, "hotkey_save"),
                    "toggle": _hk(c, "hotkey_toggle"), "plan": _hk(c, "hotkey_plan")},
        "fahrplan": _fahrplan(c, st, league),
        "maps": maps, "now": now,
        "mapcheck": {"last": c.map_report(), "ratings": ratings, "regex": MC.stash_regex(c.map_ratings),
                     "defaults": [{"text": t, "rating": r} for t, r, _x in MC.DEFAULT_RULES]},
        "regex": RX.presets(c.vendor_regex(), c.map_ratings),
        "hotkeys_failed": [_hk(c, n) for n in (hotkeys_failed or [])],
        "log_path": c.log.path if c.log else None,
        "settings": {k: s.get(k) for k in ("hotkey_evaluate", "hotkey_save", "hotkey_toggle", "hotkey_plan",
                                            "autostart", "log_path",
                                            "manual_level", "sound", "advanced_copy",
                                            "only_when_game_focused", "open_browser",
                                            "web_port", "web_scale", "price_check", "update_check", "overlay_popup", "overlay_scale", "overlay_mode",
                                            "chat_macros", "macro_hideout", "macro_exit", "einsteiger", "eingerichtet",
                                            "klasse", "spielweise", "element", "league", "sprache")},
        "lang": sprache.lang, "act": c.act(), "campaign": c.campaign_checklist(), "setup": _setup(), "terms": _terms(),
        "currency_help": EF.CURRENCY_LIST,
        "respec": _respec(c),
        "build": {"name": PR.name(), "target": BI.summary(c.target_build), "spec": PR.spec_index(), "import": dict(c.import_state),
                  "asc": PR.ascendancy(), "slots": PR.gear_slots(),
                  "arch": PR.arch_id(), "element": PR.element(), "klass": PR.klass(),
                  "klass_log": c.log.state.char_class if c.log else None},
    }
