"""Minimaler Parser für Lua-Tabellenliterale (Datendateien von Path of Building)."""
from __future__ import annotations

import re

_TOKEN = re.compile(r'''\s*(?:(--\[\[.*?\]\])|(--[^\n]*)|("(?:\\.|[^"\\])*")|(\[\[.*?\]\])|([{}\[\]=,;])|(-?\d+\.?\d*(?:[eE][-+]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*))''', re.S)


def tokens(src: str):
    pos = 0
    n = len(src)
    while pos < n:
        m = _TOKEN.match(src, pos)
        if not m:
            if src[pos:].strip() == "":
                return
            nxt = len(src[pos:]) - len(src[pos:].lstrip())
            yield ("sym", src[pos + nxt])      # z. B. ( ) . : – nur außerhalb von Tabellen
            pos += nxt + 1
            continue
        pos = m.end()
        if m.group(1) or m.group(2):
            continue
        if m.group(3):
            yield ("str", bytes(m.group(3)[1:-1], "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8"))
        elif m.group(4):
            yield ("str", m.group(4)[2:-2])
        elif m.group(5):
            yield ("sym", m.group(5))
        elif m.group(6):
            t = m.group(6)
            yield ("num", float(t) if any(c in t for c in ".eE") else int(t))
        elif m.group(7):
            w = m.group(7)
            if w == "true":
                yield ("val", True)
            elif w == "false":
                yield ("val", False)
            elif w == "nil":
                yield ("val", None)
            else:
                yield ("name", w)


class _P:
    def __init__(self, toks):
        self.t = list(toks)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else (None, None)

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def value(self):
        kind, v = self.next()
        if kind == "sym" and v == "{":
            return self.table()
        if kind in ("str", "num", "val"):
            return v
        raise ValueError(f"Wert erwartet, bekam {kind} {v!r}")

    def table(self):
        out: dict = {}
        idx = 1
        while True:
            kind, v = self.peek()
            if kind == "sym" and v == "}":
                self.next()
                return out
            if kind == "sym" and v in (",", ";"):
                self.next()
                continue
            if kind == "sym" and v == "[":
                self.next()
                key = self.value()
                assert self.next() == ("sym", "]")
                assert self.next() == ("sym", "=")
                out[key] = self.value()
            elif kind == "name" and self.peek(1) == ("sym", "="):
                self.next()
                self.next()
                out[v] = self.value()
            else:
                out[idx] = self.value()
                idx += 1


def parse_return(src: str):
    """Liest `return { ... }` bzw. Dateien mit `itemBases["..."] = { ... }`-Zuweisungen."""
    toks = list(tokens(src))
    if toks and toks[0] == ("name", "return") and toks[1] == ("sym", "{"):
        return _P(toks[1:]).value()
    # Zuweisungen: name [ "key" ] = { ... }
    p = _P(toks)
    out = {}
    while p.i < len(p.t):
        kind, v = p.next()
        if kind == "name" and p.peek() == ("sym", "["):
            p.next()
            key = p.value()
            assert p.next() == ("sym", "]")
            assert p.next() == ("sym", "=")
            out[key] = p.value()
    return out


def as_list(t) -> list:
    if not isinstance(t, dict):
        return []
    return [t[i] for i in range(1, len(t) + 1) if i in t]
