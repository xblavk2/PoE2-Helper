"""Schaut höchstens einmal am Tag auf GitHub nach, ob es eine neue Version gibt. Geladen wird nichts, es erscheint nur ein Link."""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.request

from . import version
from .storage import read_json, write_json

URL = "https://api.github.com/repos/{}/releases/latest"
DAY = 24 * 3600


def number(tag: str) -> tuple[int, ...]:
    m = re.match(r"v?(\d+(?:\.\d+)*)$", tag or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def _http(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": version.user_agent(), "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


class UpdateCheck:
    def __init__(self, folder: str, enabled=lambda: True, on_change=None, http=_http, clock=time.time):
        self.path = os.path.join(folder, "update.json")
        self.enabled, self.on_change, self.http, self.clock = enabled, on_change or (lambda: None), http, clock
        d = read_json(self.path) or {}
        self.latest, self.checked = str(d.get("version") or ""), float(d.get("stand") or 0)
        self._thread: threading.Thread | None = None

    def to_ui(self) -> dict:
        new = bool(self.enabled() and version.repo() and number(self.latest) > number(version.VERSION))
        return {"version": version.VERSION, "new": self.latest if new else "",
                "url": f"https://github.com/{version.repo()}/releases/latest" if version.repo() else ""}

    def refresh(self) -> None:
        self.checked = self.clock()
        try:
            tag = str(self.http(URL.format(version.repo())).get("tag_name") or "")
            if number(tag):
                self.latest = tag
        except Exception:  # noqa: BLE001 – ohne Netz einfach morgen wieder
            pass
        write_json(self.path, {"version": self.latest, "stand": self.checked})

    def ensure(self) -> None:
        if not (self.enabled() and version.repo()) or self.clock() - self.checked < DAY or (self._thread and self._thread.is_alive()):
            return

        def work():
            self.refresh()
            self.on_change()
        self._thread = threading.Thread(target=work, name="update-check", daemon=True)
        self._thread.start()
