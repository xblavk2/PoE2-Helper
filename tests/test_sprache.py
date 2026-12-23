"""Mehrsprachigkeit: Jeder deutsche Text hat eine Übersetzung, und die Platzhalter passen."""
import ast
import glob
import json
import os
import re
import subprocess
import sys

import pytest

from helfer import sprache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELFER = os.path.join(ROOT, "helfer")
EN = json.load(open(os.path.join(HELFER, "data", "sprache_en.json"), encoding="utf-8"))
# Typisch deutsche Wörter und Buchstaben, die in keinem englischen Text vorkommen
DEUTSCH = re.compile(r"[äöüßÄÖÜ„]|\b(der|die|das|und|mit|für|nicht|ist|dein\w*|auf|von|zu|ein|eine|einen|kein\w*|noch|bei|aus|vom|schon|oder|dann|"
                     r"alle|beim|fehlt|ohne|Stufe|Akt|Waffe\w*|Leben|Schaden|Blitz|Feuer|Gebiet|Händler|Speichern|Baum|jetzt|Rüstung|nur|mehr|gegen|unter|sinkt|hilft|gerade|gelaufen|neuer|"
                     r"Charakter|Spiel|Welt|laut|\w+(?:schaden|resistenz|tempo|punkte))\b")


def python_keys():
    for f in glob.glob(os.path.join(HELFER, "*.py")):
        with open(f, encoding="utf-8") as fh:
            for n in ast.walk(ast.parse(fh.read())):
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("T", "anfang") and n.args and isinstance(n.args[0], ast.Constant):
                    yield os.path.basename(f), n.args[0].value


def js_keys():
    with open(os.path.join(HELFER, "web", "app.js"), encoding="utf-8") as f:
        for m in re.finditer(r'\bT\(("(?:[^"\\]|\\.)*")', f.read()):
            yield "app.js", json.loads(m.group(1))


def holes(t: str) -> list[str]:
    return sorted(re.findall(r"\{\d*\}", t))


def test_every_text_is_translated():
    missing = sorted({(f, k) for f, k in [*python_keys(), *js_keys()] if k not in EN})
    assert not missing


def test_placeholders_match_and_no_german_left():
    for de, en in EN.items():
        assert len(holes(de)) == len(holes(en)), de
        assert not DEUTSCH.search(en), (de, en)
        assert de[:1].isspace() == en[:1].isspace() and de[-1:].isspace() == en[-1:].isspace(), de


def test_page_and_data_files_are_translated():
    sprache.load("en")
    try:
        with open(os.path.join(HELFER, "web", "index.html"), encoding="utf-8") as f:
            page = sprache.seite(f.read())
        text = " | ".join(re.findall(r">([^<>]+)<", page) + re.findall(r'(?:title|aria-label|placeholder)="([^"]+)"', page))
        assert '<html lang="en">' in page and not DEUTSCH.search(text.replace("Deutsch", "")), DEUTSCH.search(text)
        for name in ("begriffe.json", "fahrplan_start.json"):
            with open(os.path.join(HELFER, "data", name), encoding="utf-8") as f:
                out = json.dumps(sprache.tief(json.load(f)), ensure_ascii=False)
            assert not DEUTSCH.search(out), (name, out[max(0, DEUTSCH.search(out).start() - 60):][:120])
    finally:
        sprache.load("de")


def test_windows_or_env_language(monkeypatch):
    if sys.platform == "win32":
        pytest.skip("Windows fragt das System")
    for var in ("LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "de_AT.UTF-8")
    assert sprache.system() == "de"
    monkeypatch.setenv("LANG", "fr_FR.UTF-8")
    assert sprache.system() == "en"


def test_whole_program_speaks_english(tmp_path):
    """Startet alles in Englisch, spielt jede Spielweise und jedes Beispiel-Item durch und sucht deutsche Reste."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "englisch_durchlauf.py"), str(tmp_path)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300, cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]


def test_language_is_chosen_before_any_text_module(tmp_path):
    """app.py darf vor sprache.load() kein Modul laden, das Texte anlegt."""
    with open(tmp_path / "einstellungen.json", "w", encoding="utf-8") as f:
        json.dump({"sprache": "en"}, f)
    code = ("import sys, types; stub = types.ModuleType('helfer.selbsttest'); sys.modules['helfer.selbsttest'] = stub\n"
            "def run(store):\n    from helfer.itemparse import SLOT_NAMES\n    print(SLOT_NAMES['belt'])\n    return 0\n"
            "stub.run = run; sys.argv = ['app.py', '--daten', sys.argv[1], '--selbsttest']; import app; app.main()")
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, cwd=ROOT)
    assert r.stdout.strip() == "Belt", r.stderr
