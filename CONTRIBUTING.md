# Contributing

Thank you for helping. Issues and pull requests are welcome in English or German. *(Kurz auf Deutsch: siehe unten.)*

## Ground rules

These keep the project within Grinding Gear Games' rules and friendly for new players:

- No reading or changing of game memory or files, no automation. One key press, one action.
- No requests to undocumented interfaces such as the trade site's API. Links that open in the player's browser are fine.
- No guide content without the author's permission. Players import builds themselves.
- No tracking, no accounts, no server of our own.
- Python's standard library only at runtime.
- Texts are short and in plain words. Explain a term or avoid it.

## Set up

```
git clone <this repository>
cd PoE2-Helfer
python -m pip install pytest pyflakes
python -m pytest -q
python app.py
```

You don't need the game or Windows for most changes: paste item text into the page (box on the right), or point the settings to a sample `Client.txt`. Hotkeys, tray icon and the in-game window only work on Windows. `python app.py --daten <folder>` keeps a separate data folder for testing.

## Where things are

| Path | What |
|---|---|
| `app.py` | start |
| `helfer/core.py` | brings log, gear and playstyle together |
| `helfer/itemparse.py`, `scoring.py`, `buildcheck.py` | read and rate items |
| `helfer/spielweisen.py` | what each class and weapon needs |
| `helfer/campaign.py`, `data/fahrplan_start.json`, `data/begriffe.json` | campaign, roadmap, glossary |
| `helfer/pricecheck.py`, `liga.py` | exchange rates, leagues |
| `helfer/buildimport.py`, `passives.py` | build import and passive tree |
| `helfer/webserver.py`, `webstate.py`, `web/` | local page |
| `helfer/popup.py`, `tray.py`, `winapi.py` | window in the game, tray icon, hotkeys |

Names and comments in the code are German for historical reasons. English comments are fine in new code.

## Texts and translations

The source text is German: `T("Noch {} Punkte", n)`, the same in Python and JavaScript. Every other language is one file, `helfer/data/sprache_<code>.json`, with the German text as key.

- **Changed or new text:** add the English version to `helfer/data/sprache_en.json`. A test fails if one is missing.
- **New language:** copy `sprache_en.json`, translate the values, add the code in `SPRACHEN` in `helfer/sprache.py` and in the language list in `helfer/web/index.html`.
- `{}` marks a value. If the order changes, number them: `{1} of {0}`.

## Game data after a patch

Players get new data with one click. To update the shipped data:

```
python tools/spieldaten_bauen.py <PathOfBuilding-PoE2 checkout> <repoe-fork/poe2 checkout>
```

## Release

1. Raise `VERSION` in `helfer/version.py` and add a section to `CHANGELOG.md`.
2. Run the workflow *Release* by hand once. It builds and tests without publishing.
3. Push a tag with the same number, for example `v1.0.1`. The workflow publishes the release.

## Kurz auf Deutsch

Fehler und Ideen gern auf Deutsch melden. Im Code stehen deutsche Texte, die englische Fassung liegt in `helfer/data/sprache_en.json` und muss bei jedem neuen Text ergänzt werden. Bitte keine Automatik im Spiel, keine Abfragen an die Trade-Seite und keine Inhalte aus Guides ohne Erlaubnis.
