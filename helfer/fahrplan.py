"""Fahrplan: der nächste sinnvolle Schritt von der Kampagne bis zu den ersten Maps.

Die Schritte stehen in data/fahrplan_start.json. Was sich aus der Client.txt oder dem gespeicherten Gear ablesen
lässt, hakt der Helfer selbst ab. Trade-Links baut trade_url() lokal, abgefragt wird die Trade-Seite nicht.
"""
from __future__ import annotations

import base64
import gzip
import json
import os
import re
import struct
import zlib
from urllib.parse import quote

from .itemparse import Item
from .sprache import T, tief

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN_FILE = os.path.join(HERE, "data", "fahrplan_start.json")
TRADE_BASE = "https://www.pathofexile.com/trade2/search/poe2/"
DEFAULT_LEAGUE = "Conquerors of Wraeclast"

SLOT_LABEL = {
    "bow": T("Bogen"), "quiver": T("Köcher"), "helmet": T("Helm"), "body": T("Brustrüstung"), "gloves": T("Handschuhe"),
    "boots": T("Stiefel"), "amulet": T("Amulett"), "ring": T("Ringe"), "ring1": "Ring 1", "ring2": "Ring 2",
    "belt": T("Gürtel"), "life_flask": T("Lebensflask"), "mana_flask": T("Manaflask"), "gem": "Gems",
    "weapon": T("Waffe"), "offhand": T("Nebenhand"), "level": T("Skillpunkte"), "spirit": "Spirit", "life": T("Leben"), "bosses": "Boss",
    "buch": T("Vorbereitung"), "waffen": T("Kampf"), "suche": T("Helfer"), "schild": T("Resistenzen"), "kaufen": T("Handel"),
    "waystone": "Maps", "maps": "Maps",
    "jewel": T("Juwelen"), "charm": "Charms", "atlas": "Atlas", "ascendancy": T("Aufstieg"), "farming": "Farming",
}


# ------------------------------------------------------------------ Trade-Links
# Stat-IDs der Trade-Seite (Stand 21.12.2026, aus /api/trade2/data/stats). Ein Wert kann je nach
# Herkunft (normal, fractured, Essenz, Rune …) eine eigene ID haben – „any“ deckt alle ab.
STAT_IDS = {
    "atk_lvl": [("3035140377", ("explicit", "fractured", "crafted"))],
    "proj_lvl": [("1202301673", ("explicit", "fractured", "desecrated"))],
    "ele_atk": [("387439868", ("explicit", "fractured", "rune", "desecrated"))],
    "cold_inc": [("3291658075", ("explicit", "fractured", "crafted", "desecrated"))],
    "add_phys": [("3032590688", ("explicit", "fractured", "rune", "desecrated"))],
    "add_cold": [("4067062424", ("explicit", "fractured", "desecrated"))],
    "spirit": [("3981240776", ("explicit", "fractured", "crafted", "rune", "desecrated")),
               ("2704225257", ("explicit", "fractured", "rune", "desecrated"))],
    "move": [("2250533757", ("explicit", "fractured", "crafted", "rune", "desecrated"))],
    "eva_inc": [("2106365538", ("explicit", "fractured", "crafted", "desecrated"))],
    "deflect": [("3033371881", ("explicit", "implicit", "fractured", "rune", "desecrated"))],
    "life": [("3299347043", ("explicit", "fractured", "crafted", "rune"))],
    "es": [("3489782002", ("explicit", "fractured", "rune"))],
    "chaos_res": [("2923486259", ("explicit", "fractured", "crafted", "rune"))],
    "rarity": [("3917489142", ("explicit", "fractured", "crafted", "rune", "desecrated"))],
    "extra_cold": [("2505884597", ("explicit", "desecrated"))],
    "atk_speed": [("681332047", ("explicit", "fractured", "crafted", "rune", "desecrated"))],
}


def expand_query(q: dict) -> dict:
    """Kurzschreibweise der Stat-IDs in eine echte trade2-Suche umsetzen.

    {"any": "ele_atk", "min": 60} in "stats" wird zu einer count-Gruppe über alle Herkunfts-IDs.
    """
    q = json.loads(json.dumps(q))           # Kopie
    stats = []
    for g in q.get("stats", []):
        if "any" in g:
            val = {k: g[k] for k in ("min", "max") if k in g}
            filters = [{"id": f"{src}.stat_{num}", "value": val}
                       for num, sources in STAT_IDS[g["any"]] for src in sources]
            stats.append({"type": "count", "value": {"min": 1}, "filters": filters})
        else:
            stats.append(g)
    if stats:
        q["stats"] = stats
    q.setdefault("status", {"option": "securable"})
    return q


def trade_id(query: dict) -> str:
    """Such-ID wie sie trade2 selbst vergibt: gzip(JSON) → Base64 (URL-sicher, ohne '=')."""
    raw = json.dumps(query, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = comp.compress(raw) + comp.flush()
    # gzip-Kopf wie beim Server: keine Zeit, keine Extra-Flags, Betriebssystem 3 (Unix)
    packed = (b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03" + body
              + struct.pack("<II", zlib.crc32(raw) & 0xFFFFFFFF, len(raw) & 0xFFFFFFFF))
    return base64.urlsafe_b64encode(packed).decode("ascii").rstrip("=")


def trade_url(query: dict, league: str = DEFAULT_LEAGUE) -> str:
    return TRADE_BASE + quote(league) + "/" + trade_id(query)


def decode_trade_id(tid: str) -> dict:
    """Umkehrung von trade_id – nur für Tests und zum Nachsehen."""
    raw = base64.urlsafe_b64decode(tid + "=" * (-len(tid) % 4))
    return json.loads(gzip.decompress(raw).decode("utf-8"))


# ------------------------------------------------------------------ Daten laden
_CACHE: dict = {}


def load_plan(path: str = PLAN_FILE) -> dict:
    """Fahrplan-Daten (gecacht, lädt neu wenn die Datei sich ändert)."""
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {"phases": [], "slots": [], "wissen": []}
    hit = _CACHE.get(path)
    if hit and hit[0] == mtime:
        return hit[1]
    with open(path, encoding="utf-8") as f:
        data = tief(json.load(f))
    _CACHE[path] = (mtime, data)
    return data


def all_steps(plan: dict) -> list[dict]:
    out = []
    for ph in plan.get("phases", []):
        for st in ph.get("steps", []):
            out.append(st)
    return out


# ------------------------------------------------------------------ Gear prüfen
_LIFE = re.compile(r"^\+(\d+) to maximum Life$", re.I)
_SPIRIT = re.compile(r"^\+?(\d+) to Spirit$", re.I)


def _mod_texts(it: Item) -> list[str]:
    return [m.text.strip() for m in it.mods]


def item_life(it: Item) -> int:
    return sum(int(m.group(1)) for t in _mod_texts(it) if (m := _LIFE.match(t)))


def item_spirit(it: Item) -> int:
    return sum(int(m.group(1)) for t in _mod_texts(it) if (m := _SPIRIT.match(t)))


def item_pdps(it: Item) -> float:
    if not it.phys_dmg:
        return 0.0
    return sum(it.phys_dmg) / 2 * (it.aps or 1.0)


def item_matches(it: Item | None, cond: dict) -> bool:
    """Erfüllt ein gespeichertes Item die Bedingung eines Schritts?"""
    if it is None:
        return False
    if "unique" in cond and (it.name or "").lower() != str(cond["unique"]).lower():
        return False
    if "base" in cond and str(cond["base"]).lower() not in (it.base or "").lower():
        return False
    if "pdps_min" in cond and item_pdps(it) < float(cond["pdps_min"]):
        return False
    if "evasion_min" in cond and (it.evasion or 0) < float(cond["evasion_min"]):
        return False
    if "life_min" in cond and item_life(it) < float(cond["life_min"]):
        return False
    if "spirit_min" in cond and item_spirit(it) < float(cond["spirit_min"]):
        return False
    texts = _mod_texts(it)
    for pat in cond.get("mods", []):
        rx = re.compile(pat, re.I)
        if not any(rx.search(t) for t in texts):
            return False
    return True


def _progress_met(cond: dict, ctx: dict, equipped: dict[str, Item]) -> bool | None:
    """Bedingungen aus dem Spielstand (Client.txt und gespeichertes Gear). None = nichts davon gefragt."""
    if "act" in cond:
        return (ctx.get("act") or 0) >= cond["act"]
    if "log_level" in cond:                    # Level kam aus dem Log: Der Helfer versteht die Spielsprache
        return (ctx.get("log_level") or 0) >= cond["log_level"]
    if "level" in cond:
        return (ctx.get("level") or 1) >= cond["level"]
    if "zone" in cond:
        return cond["zone"].lower() in ctx.get("zones", ())
    if "reward" in cond:
        return cond["reward"] in ctx.get("rewards", ())
    if "ascended" in cond:
        return bool(ctx.get("ascended"))
    if "endgame" in cond:
        return bool(ctx.get("endgame"))
    if "maps" in cond:
        return ctx.get("maps", 0) >= cond["maps"]
    if "tier" in cond:
        return ctx.get("tier", 0) >= cond["tier"]
    if "gear" in cond:
        return sum(1 for v in equipped.values() if v is not None) >= cond["gear"]
    if "gear_mod" in cond:
        slot, text = cond["gear_mod"]
        it = equipped.get(slot)
        return it is not None and any(text.lower() in t.lower() for t in _mod_texts(it))
    if "res" in cond:
        net = ctx.get("res_net") or {}
        return len(equipped) >= 6 and all(net.get(e, -99) >= cond["res"] for e in ("fire", "cold", "lightning"))
    return None


def condition_met(equipped: dict[str, Item], cond: dict | None, ctx: dict | None = None) -> bool | None:
    """True/False laut gespeichertem Gear und Spielstand, None wenn sich das nicht prüfen lässt."""
    if not cond:
        return None
    if "slot" not in cond:
        return _progress_met(cond, ctx or {}, equipped)
    slot = cond.get("slot", "")
    if slot == "ring":
        rings = [equipped.get("ring1"), equipped.get("ring2")]
        if not any(rings):
            return None
        need = int(cond.get("count", 1))
        return sum(1 for r in rings if item_matches(r, cond)) >= need
    it = equipped.get(slot)
    if it is None:
        return None
    return item_matches(it, cond)


# ------------------------------------------------------------------ Status (abgehakt)
class Status:
    def __init__(self, folder: str):
        self.path = os.path.join(folder, "fahrplan_status.json")
        self.done: set[str] = set()
        self.undone: set[str] = set()      # automatisch erkannt, aber von Hand wieder geöffnet
        self.load()

    def load(self) -> None:
        if not os.path.isfile(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError):
            return
        self.done = set(raw.get("done", []))
        self.undone = set(raw.get("undone", []))

    def save(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"done": sorted(self.done), "undone": sorted(self.undone)},
                      f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def toggle(self, step_id: str, currently_done: bool) -> None:
        if currently_done:
            self.done.discard(step_id)
            self.undone.add(step_id)
        else:
            self.undone.discard(step_id)
            self.done.add(step_id)
        self.save()

# ------------------------------------------------------------------ Zustand für die Oberfläche


def _links(step: dict, league: str) -> list[dict]:
    out = []
    for t in step.get("trade", []):
        q = t.get("query")
        if q:
            out.append({"label": t.get("label", "Trade-Suche"), "url": trade_url(expand_query(q), league)})
        elif t.get("url"):
            out.append({"label": t.get("label", "Link"), "url": t["url"]})
    for t in step.get("links", []):
        out.append({"label": t.get("label", "Link"), "url": t.get("url", "")})
    return out


def main_slots() -> list[str]:
    from . import profiles as PR
    return [s for s in PR.gear_slots() if not s.endswith("flask")]


def _warnings(stats: dict | None, level: int, equipped: dict) -> list[str]:
    """Resistenzen aus dem gespeicherten Gear prüfen – nur wenn (fast) alles gespeichert ist."""
    slots = main_slots()
    saved = sum(1 for k in slots if equipped.get(k) is not None)
    if not stats or saved < len(slots) - 1:
        return []
    out = []
    target = stats.get("res_goal", 75) or 75
    names = {"fire": T("Feuer"), "cold": T("Kälte"), "lightning": T("Blitz")}
    for k, label in names.items():
        v = stats["res_net"].get(k, 0)
        if v < target:
            out.append(T("{}-Resistenz nur {} % (Ziel {} %) – laut gespeichertem Gear", label, int(v), int(target)))
    return out


def slot_goals(level: int) -> list[dict]:
    """Ziele je Slot für deine Spielweise, mit einer Trade-Suche, die zum Level passt."""
    from . import plan as P
    from . import profiles as PR
    out = []
    for slot in [*main_slots(), "life_flask", "mana_flask"]:
        key = "ring" if slot.startswith("ring") else slot
        if key in [x["slot"] for x in out]:
            continue
        now = P.SLOT_WANTS.get(key, [])
        late = P.SLOT_WANTS_MAPS.get(key, now)
        goal = {"slot": key, "now": ", ".join(t for _k, t, _m in now), "next": "", "later": ""}
        if late != now:
            goal["later"] = ", ".join(t for _k, t, _m in late)
        if key.endswith("flask"):
            goal["now"] = T("höchste Stufe, die dein Level erlaubt (beim Händler)")
        q = trade_goal(key, level, PR.arch())
        if q and level >= 30:
            goal["trade"] = [{"label": T("Passende Angebote"), "query": q}]
        out.append(goal)
    return out


_TRADE_CAT = {"helmet": "armour.helmet", "body": "armour.chest", "gloves": "armour.gloves", "boots": "armour.boots",
              "amulet": "accessory.amulet", "ring": "accessory.ring", "belt": "accessory.belt", "bow": "weapon.bow",
              "quiver": "armour.quiver"}


def trade_goal(slot: str, level: int, arch: dict) -> dict | None:
    from .pricecheck import CATEGORY
    cat = _TRADE_CAT.get(slot) or CATEGORY.get((arch["weapons"] if slot == "weapon" else arch["offhands"] or ("",))[0])
    if not cat:
        return None
    life, res = min(60, max(15, level - 10)), min(50, max(10, level - 25))
    stats = []
    if slot not in ("weapon", "bow", "quiver"):
        stats.append({"type": "and", "filters": [{"id": "pseudo.pseudo_total_life", "value": {"min": life}},
                                                 {"id": "pseudo.pseudo_total_elemental_resistance", "value": {"min": res}}]})
    if slot == "boots":
        stats.append({"any": "move", "min": 15 if level < 45 else 25})
    filters = {"type_filters": {"filters": {"category": {"option": cat}, "rarity": {"option": "nonunique"}}},
               "req_filters": {"filters": {"lvl": {"max": level}}}}
    if slot in ("weapon", "bow"):
        filters["req_filters"]["filters"]["lvl"]["min"] = max(1, level - 8)
    return {"stats": stats, "filters": filters}


def build_state(store, level: int, char_stats: dict | None = None, league: str | None = None,
                ctx: dict | None = None) -> dict:
    """ctx: Spielstand aus der Client.txt (Akt, Gebiete, Belohnungen …) für den Fahrplan."""
    plan = load_plan()
    league = league or DEFAULT_LEAGUE
    ctx = {"level": level, "res_net": (char_stats or {}).get("res_net"), **(ctx or {})}
    act_now = ctx.get("act") or 0
    st = getattr(store, "_fahrplan_status", None)
    if st is None or st.path != os.path.join(store.folder, "fahrplan_status.json"):
        st = Status(store.folder)
        store._fahrplan_status = st          # einmal pro Store laden
    equipped = store.equipped
    phases_out = []
    next_step = None
    done_ids: set[str] = set()

    for ph in plan.get("phases", []):
        steps_out = []
        for s in ph.get("steps", []):
            sid = s["id"]
            auto = condition_met(equipped, s.get("done_if"), ctx)
            if sid in st.done:
                done, how = True, "abgehakt"
            elif sid in st.undone:
                done, how = False, ""
            elif auto:
                done, how = True, "erkannt"
            else:
                done, how = False, ""
            if done:
                done_ids.add(sid)
            need_lvl = int(s.get("min_level", 0) or 0)
            blocked_by = [r for r in s.get("after", []) if r not in done_ids]
            if done:
                status = "done"
            elif level and need_lvl and level < need_lvl:
                status = "locked"
            elif blocked_by:
                status = "wait"
            else:
                status = "open"
            item = {
                "id": sid, "title": s.get("title", ""), "slot": s.get("slot", ""),
                "slot_label": SLOT_LABEL.get(s.get("slot", ""), s.get("slot", "")),
                "why": s.get("why", ""), "how": s.get("how", []), "check": s.get("check", []),
                "status": status, "done_how": how, "min_level": need_lvl,
                "waiting_for": blocked_by, "links": _links(s, league), "kind": s.get("kind", "item"),
            }
            here = ph.get("act", 0) >= act_now       # offene Boni aus früheren Akten drängen sich nicht vor
            if status == "open" and here and s.get("kind", "item") != "optional" and next_step is None:
                next_step = item
            steps_out.append(item)
        total = len(steps_out)
        phases_out.append({"act": ph.get("act"), "id": ph.get("id", ""), "title": ph.get("title", ""), "note": ph.get("note", ""),
                           "sum": ph.get("sum", ""),
                           "steps": steps_out, "done": sum(1 for x in steps_out if x["status"] == "done"),
                           "total": total})

    slots_out = []
    for sl in slot_goals(level):
        key = sl.get("slot", "")
        if key == "ring":
            cur = [equipped.get("ring1"), equipped.get("ring2")]
            cur_title = " / ".join(r.title for r in cur if r) or None
        else:
            it = equipped.get(key)
            cur_title = it.title if it else None
        slots_out.append({"slot": key, "label": SLOT_LABEL.get(key, key), "current": cur_title,
                          "now": sl.get("now", ""), "next": sl.get("next", ""), "later": sl.get("later", ""),
                          "links": _links(sl, league)})

    gear_saved = bool(equipped)
    return {
        "version": plan.get("version", ""), "league": league,
        "next": next_step, "phases": phases_out, "slots": slots_out,
        "wissen": plan.get("wissen", []),
        "warnings": _warnings(char_stats, level, equipped), "gear_saved": gear_saved,
        "gear_count": sum(1 for k in main_slots() if equipped.get(k) is not None), "gear_total": len(main_slots()),
        "act": act_now,
    }


def toggle(store, step_id: str, level: int, ctx: dict | None = None) -> None:
    if step_id.startswith("kamp:"):                       # Liste „Nicht verpassen“ im Reiter Kampagne
        if getattr(store, "_fahrplan_status", None) is None:
            store._fahrplan_status = Status(store.folder)
        store._fahrplan_status.toggle(step_id, step_id in store._fahrplan_status.done)
        return
    state = build_state(store, level, ctx=ctx)
    for ph in state["phases"]:
        for s in ph["steps"]:
            if s["id"] == step_id:
                store._fahrplan_status.toggle(step_id, s["status"] == "done")
                return


