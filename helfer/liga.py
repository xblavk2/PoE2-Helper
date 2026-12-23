"""Aktuelle Liga herausfinden, damit Preise und Trade-Links in jeder Season stimmen.

Die Namen stehen im Currency-Exchange-Feed von Grinding Gear Games (siehe pricecheck.py), die belebteste Liga
zuerst. Höchstens zweimal am Tag; ohne Netz gilt die letzte bekannte Liga.
"""
from __future__ import annotations

import os
import re
import threading
import time

from .storage import read_json, write_json
from .sprache import T

MAX_AGE = 12 * 3600
# Hardcore, Solo Self-Found, Ruthless und die Dauer-Ligen sind keine Vorauswahl, bleiben aber wählbar
_SPECIAL = re.compile(r"^(HC|SSF|Solo|Standard|Early Access)\b|\b(SSF|Hardcore|Ruthless)\b|\(PL\d+\)$", re.I)
_PRIVATE = re.compile(r"\(PL\d+\)$")


def candidates(leagues: list[str]) -> list[str]:
    """Normale Season-Ligen in der Reihenfolge der Quelle (meist genau eine)."""
    return [x for x in leagues if not _SPECIAL.search(x)]


def pick(leagues: list[str]) -> str | None:
    """Die normale Season-Liga; gibt es gerade keine, Standard."""
    normal = candidates(leagues)
    return normal[0] if normal else next((x for x in leagues if x == "Standard"), leagues[0] if leagues else None)


class Leagues:
    def __init__(self, folder: str, settings: dict, default: str, source=None, on_change=None, clock=time.time):
        self.path = os.path.join(folder, "ligen.json")
        self.settings, self.default, self.source, self.clock = settings, default, source, clock
        self.on_change = on_change or (lambda: None)
        d = read_json(self.path) or {}
        self.known: list[str] = [str(x) for x in d.get("ligen", [])]
        self.checked = float(d.get("stand") or 0)
        self.error = ""
        self._thread: threading.Thread | None = None

    @property
    def current(self) -> str:
        """Gewählte Liga; ohne Wahl die aktuelle. Eine beendete Liga fällt auf die aktuelle zurück."""
        want = str(self.settings.get("league") or "")
        if want and (not self.known or want in self.known or _PRIVATE.search(want)):
            return want
        return pick(self.known) or self.default

    @property
    def ended(self) -> str:
        """Fest gewählte Liga, die es nicht mehr gibt."""
        want = str(self.settings.get("league") or "")
        return want if want and self.known and want not in self.known and not _PRIVATE.search(want) else ""

    def refresh(self) -> bool:
        """Liste jetzt laden. True, wenn sich die Liga dadurch geändert hat."""
        before = self.current
        try:
            found = [str(x) for x in self.source()]
        except Exception:  # noqa: BLE001 – ohne Netz bleibt der letzte Stand
            found = []
        if not found:
            self.error = T("Die Liste der Ligen war nicht abrufbar. Es gilt der letzte Stand.")
            return False
        self.known, self.checked, self.error = found, self.clock(), ""
        write_json(self.path, {"ligen": found, "stand": self.checked})
        return self.current != before

    def ensure(self) -> None:
        if self.source is None or self.clock() - self.checked < MAX_AGE or (self._thread and self._thread.is_alive()):
            return

        def work():
            self.refresh()
            self.on_change()
        self._thread = threading.Thread(target=work, name="ligen", daemon=True)
        self._thread.start()

    def to_ui(self) -> dict:
        two = candidates(self.known)
        return {"current": self.current, "ask": two if len(two) > 1 and not self.settings.get("league") else [],
                "auto": not self.settings.get("league"), "known": list(self.known), "ended": self.ended,
                "error": self.error}
