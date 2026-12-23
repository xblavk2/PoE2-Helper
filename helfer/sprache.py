"""Sprache der Oberfläche.

Im Quelltext stehen deutsche Texte. T("…") liefert sie in der eingestellten Sprache: Für alles außer
Deutsch steht die Übersetzung in data/sprache_<kürzel>.json als {deutscher Text: Übersetzung}.
Platzhalter sind {} oder {0}, {1}, wenn sich die Reihenfolge ändert.

load() muss vor allen anderen Modulen laufen, weil viele Texte schon beim Laden der Module entstehen.
Wer die Sprache umstellt, startet den Helfer deshalb einmal neu.
"""
from __future__ import annotations

import html as _html
import json
import os
import re
import sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SPRACHEN = {"de": "Deutsch", "en": "English"}

lang = "de"
texte: dict[str, str] = {}


def system() -> str:
    """Sprache von Windows (oder LANG): Deutsch bleibt Deutsch, alles andere wird Englisch."""
    if sys.platform == "win32":
        try:
            import ctypes
            return "de" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"
        except Exception:  # noqa: BLE001
            return "en"
    env = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return "de" if env.lower().startswith("de") else "en"


def gewaehlt(folder: str) -> str:
    """Eingestellte Sprache, ohne storage.py zu laden (das zieht schon Module mit Texten nach sich)."""
    try:
        with open(os.path.join(folder, "einstellungen.json"), encoding="utf-8") as f:
            return str(json.load(f).get("sprache") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def load(wahl: str | None = "") -> str:
    """Stellt die Sprache ein. Leer = wie Windows."""
    global lang
    lang = wahl if wahl in SPRACHEN else system()
    texte.clear()
    if lang != "de":
        with open(os.path.join(DATA, f"sprache_{lang}.json"), encoding="utf-8") as f:
            texte.update(json.load(f))
    return lang


def T(text: str, *werte) -> str:
    out = texte.get(text, text)
    return out.format(*werte) if werte else out


def anfang(text: str) -> str:
    """Fester Anfang eines übersetzten Textes bis zum ersten Platzhalter, um eigene Meldungen wiederzuerkennen."""
    return texte.get(text, text).split("{")[0]


def tief(x):
    """Übersetzt alle Texte in einer Datenstruktur (für die JSON-Dateien). Schlüssel bleiben."""
    if isinstance(x, str):
        return texte.get(x, x)
    if isinstance(x, list):
        return [tief(v) for v in x]
    if isinstance(x, dict):
        return {k: tief(v) for k, v in x.items()}
    return x


def zahl(text: str) -> str:
    """Punkt als Dezimalzeichen in die Schreibweise der Sprache bringen: „1.5“ wird im Deutschen „1,5“."""
    return text.replace(".", ",") if lang == "de" else text


def prozent(wert) -> str:
    return f"{wert} %" if lang == "de" else f"{wert}%"


_TEXT = re.compile(r">([^<>]*[A-Za-zÄÖÜäöüß][^<>]*)<")
_ATTR = re.compile(r'\b(title|aria-label|placeholder)="([^"]+)"')


def seite(quelle: str) -> str:
    """Die feste HTML-Seite übersetzen: Text zwischen den Tags und die lesbaren Attribute."""
    if lang == "de":
        return quelle

    def eins(t: str) -> str:
        roh = re.sub(r"\s+", " ", _html.unescape(t)).strip()
        neu = texte.get(roh)
        if neu is None:
            return t
        vorn = t[:len(t) - len(t.lstrip())]
        hinten = t[len(t.rstrip()):]
        return vorn + _html.escape(neu, quote=True) + hinten

    quelle = _TEXT.sub(lambda m: f">{eins(m.group(1))}<", quelle)
    quelle = _ATTR.sub(lambda m: f'{m.group(1)}="{eins(m.group(2))}"', quelle)
    return quelle.replace('<html lang="de">', f'<html lang="{lang}">', 1)
