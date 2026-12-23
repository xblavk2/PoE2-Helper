"""Ziel-Build importieren und für den Build Planner im Spiel speichern.

Quellen:
- Path-of-Building-Code oder -Link (pob.codes, pobb.in, maxroll, poe2db, pastebin).
  Links werden über dieselben öffentlichen Rohdaten-Adressen geladen, die Path of Building selbst nutzt.
- Build-Planner-Dateien (*.build) aus Dokumente/My Games/Path of Exile 2/BuildPlanner –
  viele Guides bieten so eine Datei zum Herunterladen an.

Ausgabe: das offizielle Build-Planner-Format von GGG (Version 1), damit du den Baum im Spiel
direkt am Passivbaum siehst.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zlib

from . import spieldaten as SD
from . import version
from .sprache import T

MAX_DOWNLOAD = 2 * 1024 * 1024
MAX_XML = 8 * 1024 * 1024

# Link -> Rohdaten-Adresse (wie in Path of Building, Modules/BuildSiteTools.lua)
SITES = [
    (re.compile(r"pob\.codes/b/([\w-]+)"), "https://api.pob.codes/{}/raw"),
    (re.compile(r"pobb\.in/(?:pob/)?([\w-]+)"), "https://pobb.in/pob/{}"),
    (re.compile(r"maxroll\.gg/poe2/(?:api/)?pob/([\w-]+)"), "https://maxroll.gg/poe2/api/pob/{}"),
    (re.compile(r"poe2db\.tw/(?:\w+/)?pob/([\w-]+)"), "https://poe2db.tw/pob/{}/raw"),
    (re.compile(r"pastebin\.com/(?:raw/)?(\w+)"), "https://pastebin.com/raw/{}"),
]


def _asc_internal(name: str | None) -> str | None:
    a = SD.ascendancy(name)
    return a["id"] if a else None


def _asc_by_internal(iid: str) -> tuple[str, str]:
    """(Aufstieg, Klasse) zur internen Kennung, z. B. Ranger1."""
    for c in SD.classes():
        for a in c["asc"]:
            if a["id"] == iid:
                return a["name"], c["name"]
    return iid, ""


class ImportError_(Exception):
    """Fehler mit einer Meldung, die man dem Nutzer zeigen kann."""


@SD.cached
def _tree_index():
    t = SD.load("tree.json")
    by_id = {n[0]: n for n in t["nodes"]}
    by_sid = {n[5]: n[0] for n in t["nodes"] if n[5]}
    asc = {int(k): v for c in SD.classes() for a in c["asc"] for k, v in a["nodes"].items()}
    asc_by_sid = {v[1]: k for k, v in asc.items() if v[1]}
    return by_id, by_sid, asc, asc_by_sid


# ------------------------------------------------------------------ Code holen
def raw_url(text: str) -> str | None:
    t = text.strip()
    if not re.match(r"^(https?://)?[\w.-]+\.\w+/", t):
        return None
    for rx, fmt in SITES:
        m = rx.search(t)
        if m:
            return fmt.format(m.group(1))
    return None


def _download(url: str, timeout: float = 15.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": version.user_agent(), "Accept": "text/plain, */*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 – nur feste https-Adressen
            data = r.read(MAX_DOWNLOAD + 1)
    except Exception as e:  # noqa: BLE001
        raise ImportError_(T("Download von {} fehlgeschlagen ({}). Kopiere den PoB-Code auf der Seite und füge ihn direkt ein.", url.split('/')[2], e.__class__.__name__)) from e
    if len(data) > MAX_DOWNLOAD:
        raise ImportError_(T("Antwort ist zu groß für einen PoB-Code."))
    return data.decode("utf-8", "replace").strip()


def get_code(text: str) -> tuple[str, str]:
    """Liefert (PoB-Code, Herkunft). Text ist ein Link oder schon der Code."""
    t = (text or "").strip()
    if not t:
        raise ImportError_(T("Kein Code und kein Link angegeben."))
    url = raw_url(t)
    if url:
        if not url.startswith("https://"):
            raise ImportError_(T("Nur https-Links werden geladen."))
        code = _download(url)
        return code, t
    if t.startswith("http"):
        raise ImportError_(T("Diesen Link kenne ich nicht. Unterstützt: pob.codes, pobb.in, maxroll.gg/poe2/pob, "
                             "poe2db.tw/pob, pastebin.com – oder den Code direkt einfügen."))
    return t, "Code"


def decode(code: str) -> str:
    s = re.sub(r"\s+", "", code)
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    try:
        raw = base64.b64decode(s, validate=True)
    except ValueError as e:
        raise ImportError_(T("Das ist kein Path-of-Building-Code (Base64 ungültig).")) from e
    try:
        d = zlib.decompressobj()
        xml = d.decompress(raw, MAX_XML)
        if d.unconsumed_tail:
            raise ImportError_(T("PoB-Code ist ungewöhnlich groß – abgebrochen."))
    except zlib.error as e:
        raise ImportError_(T("Das ist kein Path-of-Building-Code (nicht entpackbar).")) from e
    return xml.decode("utf-8", "replace")


def encode(xml: str) -> str:
    return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii")


# ------------------------------------------------------------------ Lesen
def _ids(s: str | None) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", s or "")]


def _gem(gem_id: str, name: str) -> dict:
    gems = SD.spiel()["gem_ids"]
    gem_id = SD.spiel()["gem_game"].get(gem_id, gem_id)      # so heißt das Gem im Spiel
    info = gems.get(gem_id) or gems.get(gem_id.replace("/Gem/", "/Gems/")) or gems.get(gem_id.replace("/Gems/", "/Gem/"))
    if info:
        return {"name": name or info[0], "id": gem_id, "support": bool(info[1])}
    sup = "Support" in gem_id or name.endswith(" Support")
    return {"name": name or gem_id.rsplit("/", 1)[-1], "id": gem_id, "support": sup}


def _spec(title: str, nodes: list[int], sets: dict[int, int], attr: dict[int, str]) -> dict:
    by_id, _sid, asc, _asid = _tree_index()
    main, s1, s2, asc_nodes, unknown = [], [], [], [], 0
    for i in nodes:
        if i in asc:
            asc_nodes.append(i)
        elif i in by_id:
            if by_id[i][3] == 4:                      # Startpunkt der Klasse zählt nicht
                continue
            {1: s1, 2: s2}.get(sets.get(i, 0), main).append(i)
        else:
            unknown += 1
    attr = {i: a for i, a in attr.items() if i in by_id}
    for i in main + s1 + s2:
        if by_id[i][3] == 5 and i not in attr:
            attr[i] = "any"
    return {"title": title, "main": sorted(main), "set1": sorted(s1), "set2": sorted(s2),
            "attr": {str(k): v for k, v in sorted(attr.items())},
            "asc": [asc[i][0] for i in asc_nodes if len(asc[i]) > 2 and asc[i][2]],
            "asc_ids": sorted(asc_nodes), "unknown": unknown}


def parse_pob(xml_text: str, origin: str = "Code") -> dict:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ImportError_(T("PoB-Code enthält kein gültiges XML.")) from e
    b = root.find("Build")
    if b is None:
        raise ImportError_(T("PoB-Code ohne <Build> – ist das ein PoE2-Build?"))
    tree = root.find("Tree")
    if tree is None or not tree.findall("Spec"):
        raise ImportError_(T("PoB-Code ohne Passivbaum."))
    specs = []
    for i, sp in enumerate(tree.findall("Spec"), 1):
        sets = {}
        for child in sp:
            m = re.match(r"WeaponSet(\d)", child.tag)
            if m:
                for nid in _ids(child.get("nodes")):
                    sets[nid] = int(m.group(1))
        attr = {}
        for ov in sp.iter("AttributeOverride"):
            for key, name in (("strNodes", "str"), ("dexNodes", "dex"), ("intNodes", "int")):
                for nid in _ids(ov.get(key)):
                    attr[nid] = name
        title = (sp.get("title") or "").strip() or T("Baum {}", i)
        specs.append(_spec(title, _ids(sp.get("nodes")), sets, attr))
    try:
        active = max(0, min(len(specs) - 1, int(tree.get("activeSpec", "1")) - 1))
    except ValueError:
        active = 0

    skills = []
    main_name = ""
    sk = root.find("Skills")
    if sk is not None:
        sets_ = sk.findall("SkillSet")
        if sets_:
            want = sk.get("activeSkillSet", "1")
            chosen = next((s for s in sets_ if s.get("id") == want), sets_[0])
            groups = chosen.findall("Skill")
        else:
            groups = sk.findall("Skill")
        try:
            main_idx = int(b.get("mainSocketGroup") or 0) - 1
        except ValueError:
            main_idx = -1
        for gi, g in enumerate(groups):
            gems = [_gem(x.get("gemId") or "", (x.get("nameSpec") or "").strip())
                    for x in g.findall("Gem") if x.get("enabled", "true") != "false"]
            gems = [x for x in gems if x["name"]]
            if not gems:
                continue
            if gi == main_idx:
                main_name = next((x["name"] for x in gems if not x["support"]), "")
            gems.sort(key=lambda x: x["support"])           # aktive Gems vorn
            skills.append({"label": (g.get("label") or "").strip(), "slot": g.get("slot") or "",
                           "enabled": g.get("enabled", "true") != "false", "gems": gems})

    level = int(b.get("level") or 0) if (b.get("level") or "").isdigit() else 0
    asc_name = b.get("ascendClassName") or ""
    title = f"{asc_name or b.get('className') or 'Build'} Lv {level}" if level else (asc_name or T("PoB-Build"))
    main_skill = main_name or _main_skill(skills)
    if main_skill:
        title = f"{main_skill} {title}"
    return {"source": "pob", "origin": origin, "title": title, "level": level, "class": b.get("className") or "",
            "ascendancy": asc_name, "specs": specs, "active": active, "skills": skills,
            "imported": time.strftime("%Y-%m-%d %H:%M")}


def _main_skill(skills: list[dict]) -> str:
    g = next((s for s in skills if s["enabled"] and s["gems"] and not s["gems"][0]["support"]), None)
    return g["gems"][0]["name"] if g else ""


def parse_build_file(obj: dict, fname: str = "") -> dict:
    """Build-Planner-Datei (offizielles GGG-Format, Version 1)."""
    if not isinstance(obj, dict) or not isinstance(obj.get("passives", []), list):
        raise ImportError_(T("Keine gültige Build-Planner-Datei."))
    _by_id, by_sid, _asc, asc_by_sid = _tree_index()
    nodes, sets, unknown = [], {}, 0
    for p in obj.get("passives") or []:
        sid = p if isinstance(p, str) else (p.get("id") if isinstance(p, dict) else None)
        if not sid:
            continue
        nid = by_sid.get(sid) or asc_by_sid.get(sid)
        if nid is None:
            unknown += 1
            continue
        nodes.append(nid)
        ws = p.get("weapon_set") if isinstance(p, dict) else None
        if isinstance(ws, int) and ws in (1, 2):
            sets[nid] = ws
    spec = _spec(str(obj.get("name") or fname or "Build-Planner"), nodes, sets, {})
    spec["unknown"] += unknown
    skills = []
    for s in obj.get("skills") or []:
        sid = s if isinstance(s, str) else (s.get("id") if isinstance(s, dict) else None)
        if not sid:
            continue
        gems = [_gem(sid, "")]
        for sup in (s.get("support_skills") or []) if isinstance(s, dict) else []:
            gid = sup if isinstance(sup, str) else (sup.get("id") if isinstance(sup, dict) else None)
            if gid:
                g = _gem(gid, "")
                g["support"] = True
                gems.append(g)
        skills.append({"label": "", "slot": "", "enabled": True, "gems": gems})
    asc_internal = str(obj.get("ascendancy") or "")
    asc_name, cls_name = _asc_by_internal(asc_internal)
    title = str(obj.get("name") or fname or T("Build-Planner-Datei"))
    return {"source": "build", "origin": fname or "Build-Planner", "title": title, "level": 0,
            "class": cls_name, "ascendancy": asc_name,
            "specs": [spec], "active": 0, "skills": skills, "author": str(obj.get("author") or ""),
            "imported": time.strftime("%Y-%m-%d %H:%M")}


def import_text(text: str) -> dict:
    """PoB-Code, PoB-Link oder der Inhalt einer .build-Datei."""
    t = (text or "").strip()
    if t.startswith("{"):
        try:
            return parse_build_file(json.loads(t))
        except ValueError as e:
            raise ImportError_(T("JSON ist ungültig.")) from e
    code, origin = get_code(t)
    if code.lstrip().startswith("<"):
        return parse_pob(code, origin)
    return parse_pob(decode(code), origin)


# ------------------------------------------------------------------ Build Planner im Spiel
def planner_dir() -> str:
    docs = None
    if sys.platform == "win32":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:   # CSIDL_PERSONAL
                docs = buf.value
        except (OSError, AttributeError):
            docs = None
    docs = docs or os.path.join(os.path.expanduser("~"), "Documents")
    return os.path.join(docs, "My Games", "Path of Exile 2", "BuildPlanner")


def list_planner_files(folder: str | None = None) -> list[dict]:
    folder = folder or planner_dir()
    try:
        names = [n for n in os.listdir(folder) if n.lower().endswith(".build")]
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(folder, n)
        try:
            st = os.stat(p)
        except OSError:
            continue
        out.append({"name": n, "mtime": st.st_mtime, "size": st.st_size})
    out.sort(key=lambda x: -x["mtime"])
    return out[:40]


def read_planner_file(name: str, folder: str | None = None) -> dict:
    folder = folder or planner_dir()
    base = os.path.basename(name)
    if base != name or not base.lower().endswith(".build"):
        raise ImportError_(T("Ungültiger Dateiname."))
    path = os.path.join(folder, base)
    try:
        if os.path.getsize(path) > MAX_DOWNLOAD:
            raise ImportError_(T("Datei ist zu groß."))
        with open(path, encoding="utf-8-sig") as f:
            obj = json.load(f)
    except OSError as e:
        raise ImportError_(T("Datei nicht lesbar: {}", base)) from e
    except ValueError as e:
        raise ImportError_(T("{} ist kein gültiges JSON.", base)) from e
    return parse_build_file(obj, base[:-6])


_ATTR_DE = {"str": T("Stärke"), "dex": T("Geschick"), "int": T("Intelligenz")}


def to_build_file(b: dict, spec_index: int | None = None, order: list | None = None,
                  notes: dict | None = None) -> dict:
    """order: Knoten in der Reihenfolge des Umskill-Plans (schon verteilte zuerst), notes: Text je Ziel-Knoten."""
    by_id, _sid, asc, _asid = _tree_index()
    i = b.get("active", 0) if spec_index is None else spec_index
    spec = b["specs"][max(0, min(len(b["specs"]) - 1, i))]
    attr = spec.get("attr", {})
    passives: list = []
    cls = SD.class_of(b.get("ascendancy")) or SD.class_of(b.get("class"))
    if cls and cls.get("start"):
        passives.append(cls["start"][1])              # Startpunkt der Klasse (PoB exportiert ihn auch)
    pos = {nid: i for i, nid in enumerate(order or [])}
    notes = notes or {}
    for key, ws in (("main", 0), ("set1", 1), ("set2", 2)):
        for nid in sorted(spec[key], key=lambda n: pos.get(n, -1)):
            sid = by_id[nid][5]
            if not sid:
                continue
            a = attr.get(str(nid))
            entry: dict = {"id": sid}
            if ws:
                entry["weapon_set"] = ws
            text = [notes[nid]] if nid in notes else []
            if a in _ATTR_DE:
                text.append(T("Attribut: {}", _ATTR_DE[a]))
            if text:
                entry["additional_text"] = " – ".join(text)
            passives.append(entry if len(entry) > 1 else sid)
    for nid in spec.get("asc_ids", []):
        if nid in asc and asc[nid][1]:
            passives.append(asc[nid][1])
    skills = []
    for g in b.get("skills", []):
        if not g.get("enabled", True):
            continue
        act = [x for x in g["gems"] if not x["support"] and x.get("id")]
        sup = [x["id"] for x in g["gems"] if x["support"] and x.get("id")]
        if not act:
            continue
        skills.append({"id": act[0]["id"], "support_skills": sup} if sup else act[0]["id"])
    title = b.get("title") or T("Ziel-Build")
    if len(b.get("specs", [])) > 1 and spec["title"] not in title:
        title = f"{title} – {spec['title']}"
    out = {"name": title[:80],
           "author": version.NAME,
           "description": T("Importiert aus {} am {}. Attribut-Knoten: Wahl steht im Tooltip.", b.get('origin') or 'PoB', b.get('imported', '')),
           "passives": passives, "skills": skills}
    if _asc_internal(b.get("ascendancy")):
        out["ascendancy"] = _asc_internal(b["ascendancy"])
    return out


def safe_name(title: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip().rstrip(".")
    return (s or T("Ziel-Build"))[:60]


def write_planner_file(b: dict, spec_index: int | None = None, folder: str | None = None,
                       order: list | None = None, notes: dict | None = None) -> str:
    folder = folder or planner_dir()
    os.makedirs(folder, exist_ok=True)
    data = to_build_file(b, spec_index, order, notes)
    name = safe_name(data["name"]) + " (Helfer).build"
    path = os.path.join(folder, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def summary(b: dict | None) -> dict | None:
    if not b:
        return None
    return {"title": b.get("title"), "origin": b.get("origin"), "level": b.get("level"),
            "ascendancy": b.get("ascendancy"), "imported": b.get("imported"), "active": b.get("active", 0),
            "specs": [{"title": s["title"], "points": len(s["main"]), "sets": [len(s["set1"]), len(s["set2"])],
                       "asc": s.get("asc", []), "unknown": s.get("unknown", 0)} for s in b.get("specs", [])],
            "skills": [{"label": g.get("label", ""), "enabled": g.get("enabled", True),
                        "gems": [x["name"] for x in g["gems"]], "supports": [x["support"] for x in g["gems"]]}
                       for g in b.get("skills", [])]}
