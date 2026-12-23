"""Baut helfer/data/tree_art.json aus GGGs offiziellem Passivbaum-Export.

Quelle: https://github.com/grindinggear/poe2-skilltree-export (Tag 1.0.0, „1.0.0 preview“, 11.12.2026).
Übernommen werden nur Daten: welcher Knoten welches Symbol hat, die Koordinaten der Symbole in den
Sprite-Bildern. Die Bilder selbst (skills.webp, skills-disabled.webp, frame.webp)
lädt der Helfer beim ersten Öffnen des Skillbaums von GitHub und speichert sie im Datenordner.

Aufruf:  python tools/build_tree_art.py <Ordner mit data.json und assets/*.json>
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TAG = "1.0.0"
BASE = f"https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/{TAG}/assets/"
FRAMES = [
    "PSSkillFrame", "PSSkillFrameHighlighted", "PSSkillFrameActive",
    "NotableFrameUnallocated", "NotableFrameCanAllocate", "NotableFrameAllocated",
    "KeystoneFrameUnallocated", "KeystoneFrameCanAllocate", "KeystoneFrameAllocated",
    "JewelFrameUnallocated", "JewelFrameCanAllocate", "JewelFrameAllocated",
    "AscendancyFrameNormalUnallocated", "AscendancyFrameNormalCanAllocate", "AscendancyFrameNormalAllocated",
    "AscendancyFrameNotableUnallocated", "AscendancyFrameNotableCanAllocate", "AscendancyFrameNotableAllocated",
    "AscendancyStartNode",
]
PREFIX = {0: "normal", 1: "notable", 2: "keystone", 5: "normal"}


def rect(fr: dict) -> list[int]:
    f = fr["frame"]
    return [f["x"], f["y"], f["w"], f["h"]]


def main(src: str) -> None:
    data = json.load(open(os.path.join(src, "data.json"), encoding="utf-8"))
    sheet = {}
    for name in ("skills", "skills-disabled", "frame"):
        sheet[name] = json.load(open(os.path.join(src, "assets", f"{name}.json"), encoding="utf-8"))
    act, dis = sheet["skills"]["frames"], sheet["skills-disabled"]["frames"]

    icons: list[list[int]] = []
    index: dict[str, int] = {}

    def icon_for(path: str, prefix: str) -> int | None:
        for p in (prefix, "normal", "notable", "keystone"):
            a = act.get(f"{p}Active:{path}")
            if a:
                key = f"{p}:{path}"
                if key not in index:
                    d = dis.get(f"{p}Inactive:{path}") or a
                    index[key] = len(icons)
                    icons.append(rect(a) + rect(d))
                return index[key]
        return None

    tree = json.load(open(os.path.join(ROOT, "helfer", "data", "tree.json"), encoding="utf-8"))
    node_icon, missing, deco = {}, 0, []
    for n in tree["nodes"]:
        nid, kind = n[0], n[3]
        g = data["nodes"].get(str(nid))
        if g and (g.get("isMastery") or g.get("isOnlyImage") or (kind == 0 and not g.get("icon"))):
            deco.append(nid)                   # in 1.0 nur Verzierung, im Spiel kein klickbarer Knoten
            continue
        if not g or kind not in PREFIX:
            continue
        i = icon_for(g.get("icon", ""), PREFIX[kind])
        if i is None:
            missing += 1
            continue
        node_icon[str(nid)] = i

    out = {
        "version": TAG, "base": BASE,
        "sheets": {k: [s["meta"]["size"]["w"], s["meta"]["size"]["h"]] for k, s in sheet.items()},
        "frames": {f: rect(sheet["frame"]["frames"][f"frame:{f}"]) for f in FRAMES},
        "icons": icons, "node": node_icon, "deco": sorted(deco),
        "credit": "Passivbaum-Daten und Grafiken: Grinding Gear Games, offizieller Export poe2-skilltree-export " + TAG,
    }
    path = os.path.join(ROOT, "helfer", "data", "tree_art.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(node_icon)} Knoten mit Symbol, {missing} ohne, {len(deco)} Verzierungen, {len(icons)} Symbole "
          f"-> {path} ({os.path.getsize(path) // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
