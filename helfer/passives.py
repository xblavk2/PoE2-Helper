"""Passivbaum: Ziel-Baum aus dem Import gegen deine verteilten Punkte (aus der Client.txt).

Liefert einen Umskill-Plan in gültiger Reihenfolge:
1. Entfernen – immer von außen nach innen, damit nichts vom Startpunkt abgeschnitten wird.
2. Verteilen – Weg für Weg zu den Notables des Ziel-Baums, was nah am Start liegt zuerst.
3. Zum Schluss entfernen – Knoten, an denen noch etwas hängt, bis der neue Weg steht.
"""
from __future__ import annotations

import json
import os
from collections import deque

from . import plan as P
from . import profiles as PR
from . import spieldaten as SD
from .sprache import T

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
KIND = {0: "klein", 1: "Notable", 2: "Keystone", 3: "Juwelsockel", 4: "Start", 5: "Attribut"}


@SD.cached
def tree_bytes() -> bytes:
    with open(SD.path("tree.json"), "rb") as f:
        return f.read()


@SD.cached
def _data():
    t = json.loads(tree_bytes())
    nodes = {n[0]: {"id": n[0], "kind": n[3], "name": n[4], "sid": n[5]} for n in t["nodes"]}
    adj: dict[int, set] = {i: set() for i in nodes}
    for a, b, _r, _s in t["edges"]:
        x, y = t["nodes"][a][0], t["nodes"][b][0]
        adj[x].add(y)
        adj[y].add(x)
    by_sid = {n["sid"]: i for i, n in nodes.items() if n["sid"]}
    stats = {int(k): v for k, v in t["stats"].items()}
    return nodes, adj, by_sid, stats


# Gold pro zurückgegebenem Punkt (PoE2 1.0); Attribut-Knoten kosten die Hälfte, Aufstiegspunkte das Fünffache
_GOLD = [(80, 2904), (90, 5081), (100, 10129)]


def refund_gold(level: int) -> int:
    import math
    lvl = max(1, min(100, int(level or 1)))
    pts = _GOLD
    if lvl <= pts[0][0]:
        (l0, g0), (l1, g1) = pts[0], pts[1]
    elif lvl >= pts[-2][0]:
        (l0, g0), (l1, g1) = pts[-2], pts[-1]
    else:
        (l0, g0), (l1, g1) = next((a, b) for a, b in zip(pts, pts[1:]) if a[0] <= lvl <= b[0])
    k = (math.log(g1) - math.log(g0)) / (l1 - l0)
    return int(round(math.exp(math.log(g0) + k * (lvl - l0)), -1))


def _connected(alloc: set, start: int, adj: dict) -> set:
    seen = {start}
    q = deque([start])
    while q:
        x = q.popleft()
        for y in adj[x]:
            if y in alloc and y not in seen:
                seen.add(y)
                q.append(y)
    return seen


def _path(alloc: set, goal: int, allowed: set, adj: dict) -> list[int]:
    """Kürzester Weg (nur über erlaubte Knoten) von den verteilten Knoten zum Ziel – ohne die schon verteilten."""
    prev = {x: None for x in alloc}
    q = deque(alloc)
    while q:
        x = q.popleft()
        if x == goal:
            break
        for y in adj[x]:
            if y in allowed and y not in prev:
                prev[y] = x
                q.append(y)
    if goal not in prev:
        return []
    out = []
    x = goal
    while x is not None and x not in alloc:
        out.append(x)
        x = prev[x]
    return out[::-1]


def resolve_ids(alloc_ids: dict) -> tuple[set[int], int]:
    """Knoten-IDs aus dem Log -> Knotennummern im Hauptbaum (Ascendancy und Unbekanntes zählen extra)."""
    _n, _a, by_sid, _s = _data()
    have, other = set(), 0
    for sid, cnt in alloc_ids.items():
        if cnt <= 0:
            continue
        if sid in by_sid:
            have.add(by_sid[sid])
        else:
            other += 1
    return have, other


def _distance_rank(target: set[int]) -> dict[int, int]:
    """Reihenfolge für importierte Bäume: Notables nach Weglänge vom Start (nah zuerst)."""
    nodes, adj, by_sid, _stats = _data()
    start = by_sid[PR.start_node()]
    dist = {start: 0}
    q = deque([start])
    while q:
        x = q.popleft()
        for y in adj[x]:
            if y in target and y not in dist:
                dist[y] = dist[x] + 1
                q.append(y)
    return dist


def plan_import(spec: dict, have: set[int], free_points: int | None = None, vid: str = "imp") -> dict:
    target = set(spec["main"]) | set(spec["set1"]) | set(spec["set2"])
    dist = _distance_rank(target)
    return plan_target(vid, spec["title"], spec["main"], spec["set1"], spec["set2"], spec.get("attr", {}), have,
                       dist, free_points)


def plan_target(vid: str, name: str, main, set1, set2, attr_in: dict, have: set[int], dist: dict,
                free_points: int | None = None) -> dict:
    nodes, adj, by_sid, stats = _data()
    start = by_sid[PR.start_node()]
    tree_of = {i: "H" for i in main if i in nodes}
    tree_of.update({i: "1" for i in set1 if i in nodes})
    tree_of.update({i: "2" for i in set2 if i in nodes})
    tree_of.pop(start, None)
    target = set(tree_of)
    have = {i for i in have if i in nodes and i != start}
    keep = have & target
    remove = have - target
    add = target - have
    attr = {int(k): x for k, x in attr_in.items()}

    # 1) entfernen, solange der Rest am Start hängt (von außen nach innen)
    alloc = set(have) | {start}
    depth = {}
    q = deque([start])
    depth[start] = 0
    while q:
        x = q.popleft()
        for y in adj[x]:
            if y in alloc and y not in depth:
                depth[y] = depth[x] + 1
                q.append(y)
    order_remove = []
    pending = sorted(remove, key=lambda i: -depth.get(i, 0))
    progress = True
    while pending and progress:
        progress = False
        for i in list(pending):
            rest = alloc - {i}
            if len(_connected(rest, start, adj)) == len(rest):
                alloc = rest
                pending.remove(i)
                order_remove.append(i)
                progress = True
                break
    # was in pending bleibt, trägt noch andere Knoten und kommt zuletzt dran

    # 2) verteilen: Weg zu jedem Notable, das Nächste am Start zuerst, danach der Rest
    goals = sorted((i for i in add if nodes[i]["kind"] in (1, 2, 3)), key=lambda i: (tree_of[i] != "H", dist.get(i, 999), i))
    order_add: list[tuple[int, int | None]] = []
    allowed = target | alloc
    for g in goals:
        if g in alloc:
            continue
        for x in _path(alloc, g, allowed, adj):
            alloc.add(x)
            order_add.append((x, g))
    left = [i for i in add if i not in alloc]
    while left:
        step = [i for i in left if adj[i] & alloc]
        if not step:
            break
        for i in sorted(step, key=lambda i: (tree_of[i], nodes[i]["name"])):
            alloc.add(i)
            order_add.append((i, None))
        left = [i for i in left if i not in alloc]

    def info(i: int, goal: int | None = None) -> dict:
        n = nodes[i]
        d = {"id": i, "name": n["name"] or KIND.get(n["kind"], T("Knoten")), "kind": KIND.get(n["kind"], ""),
             "tree": P.TREE_LABEL.get(tree_of.get(i, ""), ""), "stats": stats.get(i, [])}
        if i in attr:
            d["attr"] = attr[i]
        if goal is not None and goal != i:
            d["goal"] = nodes[goal]["name"]
        return d

    # Schritte: ein Ziel (Notable, Keystone, Juwelsockel) mit dem Weg dorthin
    groups: list[dict] = []
    for x, g in order_add:
        if not groups or groups[-1]["id"] != g:
            groups.append({"id": g, "name": nodes[g]["name"] if g is not None else T("Restliche Punkte"),
                           "kind": KIND.get(nodes[g]["kind"], "") if g is not None else "",
                           "tree": P.TREE_LABEL.get(tree_of.get(g, ""), "") if g is not None else "", "nodes": []})
        groups[-1]["nodes"].append(x)
    for gr in groups:
        gr["points"] = len(gr["nodes"])

    need = len(target)
    return {
        "goals": groups,
        "vid": vid, "variant": name,
        "target": {"H": sorted(i for i, t in tree_of.items() if t == "H"),
                   "1": sorted(i for i, t in tree_of.items() if t == "1"),
                   "2": sorted(i for i, t in tree_of.items() if t == "2")},
        "have": sorted(have), "attr": {str(k): x for k, x in attr.items()},
        "counts": {"have": len(have), "keep": len(keep), "remove": len(remove), "add": len(add), "target": need,
                   "main": sum(1 for t in tree_of.values() if t == "H"),
                   "sets": sum(1 for t in tree_of.values() if t == "1")},
        "remove": [info(i) for i in order_remove],
        "remove_last": [info(i) for i in pending],
        "add": [info(i, g) for i, g in order_add],
        "free_points": free_points,
        "start": start,
    }
