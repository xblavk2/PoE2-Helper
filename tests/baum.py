"""Erfundener Ziel-Baum für die Tests: zusammenhängend ab dem Start der Rangerin, mit zwei Waffensets."""
from functools import lru_cache

from helfer import passives as PS


@lru_cache(maxsize=None)
def weg(start: int) -> dict[int, int]:
    """Abstand jedes Knotens vom Start."""
    nodes, adj, _by, _st = PS._data()
    dist, q = {start: 0}, [start]
    for x in q:
        for y in sorted(adj[x]):
            if y not in dist and nodes[y]["kind"] != 4:
                dist[y] = dist[x] + 1
                q.append(y)
    return dist


def ziel_baum() -> dict:
    _nodes, _adj, by_sid, _st = PS._data()
    start = by_sid["ranger596"]
    near = [n for n in weg(start) if n != start][:100]
    return {"title": "Test", "main": near[:70], "set1": near[70:85], "set2": near[85:100], "attr": {}, "asc": [], "unknown": 0}
