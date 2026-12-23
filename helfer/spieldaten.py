"""Spieldaten: Mods, Basen, Skillbaum, Klassen, Gebiete, Gems und Runen – und wie sie aktuell bleiben.

Mitgeliefert wird ein Stand in ``helfer/data``. Nach einem Patch lädt der Helfer auf Knopfdruck neue Daten
aus den offenen Projekten Path of Building (PoE2) und RePoE (beide MIT-Lizenz) und legt sie im Datenordner unter
``spieldaten`` ab. Dort liegende Dateien haben Vorrang. Geht etwas schief (kein Netz, neues Format), bleibt der alte Stand aktiv.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import threading
import time
import urllib.request

from . import version
from .luatable import as_list, parse_return
from .sprache import T

HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, "data")
BASE_URL = "https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/master/"
MAX_FILE = 12 * 1024 * 1024
OUTPUTS = ("mods.json", "tree.json", "spiel.json", "stand.json")

# Dateien in Path of Building: Basen je Waffenart/Rüstung -> unser Slot
BASE_FILES = {"bow": "bow", "quiver": "quiver", "ring": "ring", "amulet": "amulet", "belt": "belt", "helmet": "helmet",
              "body": "body", "gloves": "gloves", "boots": "boots", "axe": "weapon", "claw": "weapon",
              "crossbow": "weapon", "dagger": "weapon", "flail": "weapon", "mace": "weapon", "sceptre": "weapon",
              "spear": "weapon", "staff": "weapon", "sword": "weapon", "talisman": "weapon", "traptool": "weapon",
              "wand": "weapon", "focus": "offhand", "shield": "offhand"}
DATA_FILES = ["Data/ModItem.lua", "Data/Essence.lua", "Data/WorldAreas.lua", "Data/Gems.lua", "Data/ModRunes.lua"]
# Namen der Tauschware für die Kurse (Item-ID -> Name) aus RePoE, eine Datei je Item-Klasse
ITEM_URL = "https://raw.githubusercontent.com/repoe-fork/poe2/master/data/base_items/"
ITEM_FILES = ["StackableCurrency", "Omen", "SoulCore", "UncutSkillGemStackable", "UncutSupportGemStackable",
              "UncutReservationGemStackable", "PinnacleKeyStackable", "TowerAugmentation", "Expedition2Logbooks", "MapFragment"]

_override: str | None = None


def set_folder(folder: str | None) -> None:
    """Ordner mit nachgeladenen Daten (daten/spieldaten). Vor dem ersten Zugriff aufrufen."""
    global _override
    _override = os.path.join(folder, "spieldaten") if folder else None


def path(name: str) -> str:
    if _override and name in OUTPUTS:
        p = os.path.join(_override, name)
        if os.path.isfile(p) and os.path.isfile(os.path.join(_override, "stand.json")):
            return p
    return os.path.join(SHIPPED, name)


def load(name: str) -> dict:
    """JSON lesen. Eine kaputte nachgeladene Datei zählt nicht, dann gilt der mitgelieferte Stand."""
    p = path(name)
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        with open(os.path.join(SHIPPED, name), encoding="utf-8") as f:
            return json.load(f)


_spiel: dict | None = None


def spiel() -> dict:
    global _spiel
    if _spiel is None:
        _spiel = load("spiel.json")
    return _spiel


def stand() -> dict:
    return load("stand.json")


# ------------------------------------------------------------------ Klassen
def classes() -> list[dict]:
    return spiel()["classes"]


def class_of(name: str | None) -> dict | None:
    """Klasse zu einem Klassen- oder Aufstiegsnamen (so steht es in der Client.txt)."""
    n = (name or "").strip().lower()
    if not n:
        return None
    for c in classes():
        if c["name"].lower() == n or any(a["name"].lower() == n for a in c["asc"]):
            return c
    return None


def ascendancy(name: str | None) -> dict | None:
    n = (name or "").strip().lower()
    return next((a for c in classes() for a in c["asc"] if a["name"].lower() == n), None) if n else None


# ------------------------------------------------------------------ Bauen aus den Lua-Dateien
def _mods(read) -> dict:
    ess_raw = parse_return(read("Data/Essence.lua"))
    cls = {"Bow": "bow", "Quiver": "quiver", "Ring": "ring", "Amulet": "amulet", "Belt": "belt", "Helmet": "helmet",
           "Body Armour": "body", "Gloves": "gloves", "Boots": "boots"}
    essences, need = [], set()
    for e in ess_raw.values():
        per = {cls[c]: mid for c, mid in (e.get("mods") or {}).items() if c in cls}
        if per:
            essences.append([e["name"], e.get("tierLevel", 1), per])
            need.update(per.values())
    essences.sort(key=lambda e: (e[1], e[0]))

    bases, tags_used = {}, set()
    for fname, slot in BASE_FILES.items():
        for b in parse_return(read(f"Data/Bases/{fname}.lua")).values():
            if not isinstance(b, dict) or "name" not in b:
                continue
            tags = sorted(k for k, v in (b.get("tags") or {}).items() if v)
            tags_used.update(tags)
            row = {"class": slot, "tags": tags, "implicit": b.get("implicit"),
                   "level": (b.get("req") or {}).get("level", 1), "sockets": b.get("socketLimit"), "sub": b.get("subType")}
            if slot in ("weapon", "offhand"):
                row["type"] = b.get("type")
            bases[b["name"]] = row
    tags_used.discard("default")

    mods = {}
    for mid, m in parse_return(read("Data/ModItem.lua")).items():
        if m.get("type") not in ("Prefix", "Suffix"):
            continue
        wk, wv = as_list(m.get("weightKey")), as_list(m.get("weightVal"))
        if mid not in need and not any(k in tags_used and v > 0 for k, v in zip(wk, wv)):
            continue
        mods[mid] = [m["type"][0], m.get("affix", ""), as_list(m), int(m.get("level", 1)), m.get("group", mid), wk, wv,
                     as_list(m.get("modTags"))]
    return {"mods": mods, "bases": bases, "essences": essences}


def _tree(tree: dict) -> dict:
    c = tree["constants"]
    radii = as_list(c["orbitRadii"])
    angles = [as_list(a) for a in as_list(c["orbitAnglesByOrbit"])]
    groups = tree["groups"]
    nodes, index, stats, pos = [], {}, {}, {}
    for nid, n in tree["nodes"].items():
        if not isinstance(nid, int) or n.get("ascendancyName") or n.get("group") not in groups:
            continue
        if str(n.get("stringId", "")).startswith("QuestFlagReward"):
            continue                                       # Expedition-Belohnungen, keine Punkte im Baum
        g = groups[n["group"]]
        o, oi = n.get("orbit", 0), n.get("orbitIndex", 0)
        a = angles[o][oi]
        x, y = g["x"] + math.sin(a) * radii[o], g["y"] - math.cos(a) * radii[o]
        kind = (2 if n.get("isKeystone") else 1 if n.get("isNotable") else 3 if n.get("isJewelSocket")
                else 4 if n.get("classesStart") or n.get("classStartIndex") is not None
                else 5 if n.get("isAttribute") else 0)
        index[nid] = len(nodes)
        pos[nid] = (x, y, n["group"], o)
        nodes.append([nid, round(x), round(y), kind, n.get("name", ""), n.get("stringId", "")])
        st = as_list(n.get("stats"))
        if st:
            stats[nid] = st
    edges, seen = [], set()
    for nid, n in tree["nodes"].items():
        if nid not in index:
            continue
        for con in as_list(n.get("connections")):
            other = con.get("id")
            if other not in index or (min(nid, other), max(nid, other)) in seen:
                continue
            seen.add((min(nid, other), max(nid, other)))
            edges.append([index[nid], index[other], *_arc(pos[nid], pos[other], con.get("orbit", 0) or 0, radii, groups)])
    xs, ys = [n[1] for n in nodes], [n[2] for n in nodes]
    return {"nodes": nodes, "edges": edges, "stats": stats, "bounds": [min(xs), min(ys), max(xs), max(ys)]}


def _arc(p1, p2, corb, radii, groups) -> tuple[int, int]:
    """Radius und Drehrichtung der Verbindungslinie (0 = gerade)."""
    x1, y1, g1, o1 = p1
    x2, y2, g2, o2 = p2
    r = cx = cy = 0
    if corb and abs(corb) < len(radii):
        r = radii[abs(corb)]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if 0 < dist < 2 * r:
            perp = math.sqrt(r * r - dist * dist / 4) * (1 if corb > 0 else -1)
            cx, cy = x1 + dx / 2 + perp * (dy / dist), y1 + dy / 2 - perp * (dx / dist)
        else:
            r = 0
    elif g1 == g2 and o1 == o2 and o1 > 0:
        r = radii[o1]
        cx, cy = groups[g1]["x"], groups[g1]["y"]
    if not r:
        return 0, 0
    d = (math.atan2(y2 - cy, x2 - cx) - math.atan2(y1 - cy, x1 - cx) + math.pi) % (2 * math.pi) - math.pi
    return round(r), 1 if d > 0 else 0


def _classes(tree: dict) -> list[dict]:
    starts, asc_nodes = {}, {}
    for nid, n in tree["nodes"].items():
        if not isinstance(nid, int):
            continue
        for cname in as_list(n.get("classesStart")):
            starts[cname] = [nid, n.get("stringId", "")]
        a = n.get("ascendancyName")
        if a:
            asc_nodes.setdefault(a, {})[str(nid)] = [n.get("name", ""), n.get("stringId", ""), bool(n.get("isNotable"))]
    out = []
    for c in as_list(tree["classes"]):
        attr = {a: c.get(f"base_{a}", 0) for a in ("str", "dex", "int")}
        top = max(attr.values())
        out.append({"name": c["name"], "attr": [a for a, v in attr.items() if v == top], "start": starts.get(c["name"]),
                    "asc": [{"name": a.get("name"), "id": a.get("internalId"), "nodes": asc_nodes.get(a.get("name"), {})}
                            for a in as_list(c.get("ascendancies"))]})
    return out


_AREA = re.compile(r'worldAreas\["([^"]+)"\] = \{\n(.*?)\n\}', re.S)


def _areas(src: str) -> dict:
    out = {}
    for m in _AREA.finditer(src):
        body = m.group(2)

        def val(key, default=""):
            x = re.search(rf'^\t{key} = "?([^"\n]*?)"?,$', body, re.M)
            return x.group(1) if x else default
        zid = m.group(1)
        if not re.match(r"G\d+_", zid):
            continue
        boss = re.search(r"bossVarieties = \{(.*?)\}", body, re.S)
        out[zid] = [val("baseName"), int(val("act", "0") or 0), int(val("level", "0") or 0),
                    re.findall(r'"([^"]+)"', boss.group(1)) if boss else []]
    return out


def _gems(raw: dict) -> dict:
    """Name -> [Art, Stufe, Waffen, Tags, Str, Dex, Int] für aktive Skills und Supports."""
    out = {}
    for g in raw.values():
        name = g.get("name") or g.get("baseTypeName")
        if not name:
            continue
        tags = g.get("tags") or {}
        out[name] = ["support" if tags.get("support") else "skill", int(g.get("Tier") or 0), g.get("weaponRequirements") or "",
                     g.get("tagString") or "", g.get("reqStr", 0), g.get("reqDex", 0), g.get("reqInt", 0)]
    return out


def _gem_ids(raw: dict) -> tuple[dict, dict]:
    ids, game = {}, {}
    for key, g in raw.items():
        name = g.get("name") or g.get("baseTypeName")
        if not name:
            continue
        for gid in {key, g.get("gameId") or key}:
            ids[gid] = [name, bool((g.get("tags") or {}).get("support"))]
        if g.get("gameId") and g["gameId"] != key:
            game[key] = g["gameId"]
    return ids, game


def _runes(raw: dict) -> dict:
    """Name -> {Platz: Wirkung}; Plätze wie im Spiel (weapon, caster, armour, helmet, focus …)."""
    out = {}
    for name, slots in raw.items():
        eff = {}
        for slot, e in slots.items():
            lines = as_list(e) if isinstance(e, dict) else []
            if lines and all(isinstance(x, str) for x in lines):
                eff[slot] = " / ".join(lines)
        if eff:
            out[name] = eff
    return out


def goods(read_items) -> dict[str, str]:
    """read_items(klasse) -> Text der JSON-Datei. Ergebnis: Item-ID -> Name."""
    out = {}
    for cls in ITEM_FILES:
        for k, v in json.loads(read_items(cls)).items():
            name = v.get("name") or ""
            if name and v.get("release_state") == "released" and not name.startswith("["):
                out[k] = name
    return out


def build(read, tree_file: str, goods_: dict[str, str]) -> dict:
    """read(pfad) -> Text der Lua-Datei. Ergebnis: Dateiname -> Inhalt."""
    tree_raw = parse_return(read(tree_file))
    gems_raw = parse_return(read("Data/Gems.lua"))
    ids, game = _gem_ids(gems_raw)
    data = {"mods.json": _mods(read), "tree.json": _tree(tree_raw),
            "spiel.json": {"classes": _classes(tree_raw), "areas": _areas(read("Data/WorldAreas.lua")),
                           "gems": _gems(gems_raw), "gem_ids": ids, "gem_game": game,
                           "runes": _runes(parse_return(read("Data/ModRunes.lua"))),
                           "goods": goods_}}
    check(data)
    return data


def check(data: dict) -> None:
    """Grobe Plausibilität – lieber die alten Daten behalten als halbe übernehmen."""
    m, t, s = data["mods.json"], data["tree.json"], data["spiel.json"]
    need = {"Mods": (len(m["mods"]), 800), T("Basen"): (len(m["bases"]), 800), T("Baum-Knoten"): (len(t["nodes"]), 2000),
            T("Verbindungen"): (len(t["edges"]), 2000), T("Klassen"): (len(s["classes"]), 6), T("Gebiete"): (len(s["areas"]), 60),
            "Gems": (len(s["gems"]), 400), T("Tauschware"): (len(s["goods"]), 200)}
    bad = [f"{k} ({n})" for k, (n, lo) in need.items() if n < lo]
    if bad or not all(c["start"] for c in s["classes"]):
        raise ValueError(T("Neue Spieldaten sind unvollständig: ") + (", ".join(bad) or T("Startpunkte fehlen")))


def tree_version(files: list[str]) -> str:
    """Neueste Baum-Datei aus der Dateiliste (TreeData/1_0/tree.lua, TreeData/1_1/tree.lua …)."""
    vs = [(tuple(int(x) for x in m.group(1).split("_")), f) for f in files
          if (m := re.match(r"TreeData/(\d+(?:_\d+)*)/tree\.lua$", f))]
    if not vs:
        raise ValueError(T("Kein Skillbaum in der Dateiliste"))
    return max(vs)[1]


def write(folder: str, data: dict, stand_: dict) -> None:
    """Erst alles daneben schreiben, dann austauschen; stand.json zuletzt, weil path() darauf schaut."""
    os.makedirs(folder, exist_ok=True)
    old = os.path.join(folder, "stand.json")
    if os.path.isfile(old):
        os.remove(old)
    for name, obj in [*data.items(), ("stand.json", stand_)]:
        tmp = os.path.join(folder, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, os.path.join(folder, name))


# ------------------------------------------------------------------ Aktualisieren
def _http(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": version.user_agent()})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read(MAX_FILE + 1)
    if len(body) > MAX_FILE:
        raise ValueError(T("Datei ist zu groß"))
    return body


def manifest(raw: bytes) -> dict[str, str]:
    """Dateiliste von Path of Building: Name -> SHA1."""
    txt = raw.decode("utf-8", "replace")
    out = {}
    for tag in re.findall(r"<File [^>]*>", txt):
        n, h = re.search(r'name="([^"]+)"', tag), re.search(r'sha1="([0-9a-f]{40})"', tag)
        if n and h:
            out[n.group(1).replace("{space}", " ")] = h.group(1)
    v = re.search(r'<Version number="([^"]+)"', txt)
    out["#version"] = v.group(1) if v else ""
    return out


def wanted(files: dict[str, str]) -> list[str]:
    return [tree_version(list(files)), *DATA_FILES, *(f"Data/Bases/{b}.lua" for b in BASE_FILES)]


def fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha1("".join(files.get(f, "-") for f in wanted(files)).encode()).hexdigest()


class Updater:
    """Prüft auf neue Spieldaten und lädt sie im Hintergrund."""

    def __init__(self, data_folder: str, on_change=None, http=None):
        self.folder = os.path.join(data_folder, "spieldaten")
        self.on_change = on_change or (lambda: None)
        self.http = http or _http
        self.state = {"running": False, "error": "", "info": "", "new": False}
        self._thread: threading.Thread | None = None

    def start(self, install: bool) -> bool:
        if self.state["running"]:
            return False
        self.state = {"running": True, "error": "", "info": T("Suche nach neuen Spieldaten …"), "new": False}
        self._thread = threading.Thread(target=self._run, args=(install,), name="spieldaten", daemon=True)
        self._thread.start()
        return True

    def _run(self, install: bool) -> None:
        try:
            self.state = self.run(install)
        except Exception as e:  # noqa: BLE001 – ohne Netz oder bei neuem Format bleibt der alte Stand aktiv
            self.state = {"running": False, "info": "", "new": False,
                          "error": T("Neue Spieldaten ließen sich nicht laden ({}). Der bisherige Stand bleibt aktiv.", e)}
        self.on_change()

    def run(self, install: bool) -> dict:
        files = manifest(self.http(BASE_URL + "manifest.xml"))
        fp = fingerprint(files)
        if fp == stand().get("fingerprint"):
            return {"running": False, "error": "", "info": T("Die Spieldaten sind aktuell."), "new": False}
        if not install:
            return {"running": False, "error": "", "info": T("Es gibt neue Spieldaten."), "new": True}

        def read(name: str) -> str:
            body = self.http(BASE_URL + "src/" + name)
            if hashlib.sha1(body).hexdigest() != files.get(name) and \
                    hashlib.sha1(body.replace(b"\n", b"\r\n")).hexdigest() != files.get(name):
                raise ValueError(T("{} ist gerade in Arbeit, bitte später noch einmal versuchen", name))
            return body.decode("utf-8")
        tree_file = tree_version(list(files))
        try:
            names = goods(lambda cls: self.http(ITEM_URL + cls + ".json").decode("utf-8"))
        except Exception:  # noqa: BLE001 – ohne RePoE fehlen nur Namen neuer Tauschware
            names = {}
        data = build(read, tree_file, names or spiel().get("goods") or {})
        write(self.folder, data, {"fingerprint": fp, "baum": tree_file.split("/")[1].replace("_", "."),
                                  "pob": files["#version"], "geladen": time.strftime("%d.%m.%Y")})
        reset()
        return {"running": False, "error": "", "info": T("Neue Spieldaten sind aktiv."), "new": False, "installed": True}


_caches: list = []


def cached(fn):
    """Wie lru_cache, wird aber nach einem Daten-Update geleert."""
    from functools import lru_cache
    c = lru_cache(maxsize=64)(fn)
    _caches.append(c)
    return c


def reset() -> None:
    global _spiel
    _spiel = None
    for c in _caches:
        c.cache_clear()


def remove_override(data_folder: str) -> None:
    shutil.rmtree(os.path.join(data_folder, "spieldaten"), ignore_errors=True)
    reset()
