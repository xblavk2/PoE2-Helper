"""Grafiken für den Skillbaum: Knoten-Symbole und Rahmen wie im Spiel.

Die Bilder stammen aus GGGs offiziellem Passivbaum-Export (github.com/grindinggear/poe2-skilltree-export,
Tag 1.0.0). Der Helfer liefert sie nicht mit, sondern lädt sie beim ersten Öffnen des Skillbaums einmal
herunter (zusammen knapp 1 MB) und speichert sie im Datenordner unter baum-grafik. Ohne Internet zeichnet die Seite
den Baum wie bisher mit einfachen Kreisen.
"""
from __future__ import annotations

import json
import os
import threading
import urllib.request
from functools import lru_cache

from . import version
from .sprache import T

HERE = os.path.dirname(os.path.abspath(__file__))
ART_JSON = os.path.join(HERE, "data", "tree_art.json")
FILES = ("skills.webp", "skills-disabled.webp", "frame.webp")


@lru_cache(maxsize=1)
def art_bytes() -> bytes:
    with open(ART_JSON, "rb") as f:
        return f.read()


@lru_cache(maxsize=1)
def _meta() -> dict:
    return json.loads(art_bytes())


class TreeArt:
    def __init__(self, data_folder: str, on_change=None):
        self.folder = os.path.join(data_folder, "baum-grafik")
        self.on_change = on_change
        self.error = ""
        self._thread: threading.Thread | None = None

    def path(self, name: str) -> str | None:
        if name not in FILES:
            return None
        p = os.path.join(self.folder, name)
        return p if os.path.isfile(p) else None

    @property
    def ready(self) -> bool:
        return all(self.path(f) for f in FILES)

    @property
    def loading(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def status(self) -> dict:
        return {"ready": self.ready, "loading": self.loading, "error": self.error}

    def ensure(self) -> None:
        """Fehlende Bilder im Hintergrund laden (einmalig)."""
        if self.ready or self.loading:
            return
        self.error = ""
        self._thread = threading.Thread(target=self._download, name="baum-grafik", daemon=True)
        self._thread.start()

    def _download(self) -> None:
        base = _meta()["base"]
        try:
            os.makedirs(self.folder, exist_ok=True)
            for name in FILES:
                if self.path(name):
                    continue
                req = urllib.request.Request(base + name, headers={"User-Agent": version.user_agent()})
                with urllib.request.urlopen(req, timeout=30) as r:
                    body = r.read(8_000_000)
                if body[:4] != b"RIFF" or body[8:12] != b"WEBP":
                    raise ValueError(T("{} ist kein WebP-Bild", name))
                tmp = os.path.join(self.folder, name + ".tmp")
                with open(tmp, "wb") as f:
                    f.write(body)
                os.replace(tmp, os.path.join(self.folder, name))
        except Exception as e:  # noqa: BLE001 – Netzfehler dürfen den Helfer nicht stören
            self.error = T("Baum-Grafiken nicht geladen ({}). Der Baum wird ohne Symbole gezeichnet.", e.__class__.__name__)
        if self.on_change:
            self.on_change()
