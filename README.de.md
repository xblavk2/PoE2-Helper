# PoE2-Helfer

**Ein Begleiter für deinen ersten Charakter in Path of Exile 2.** Er zeigt dir den nächsten Schritt vom Strand bis zu den ersten Maps, sagt in einfachen Worten, ob ein Item gut für dich ist, und erklärt die Begriffe des Spiels. Für jede Klasse und jede Liga, auf Deutsch und Englisch.

[English version](README.md)

![Fahrplan mit dem nächsten Schritt und dem zuletzt geprüften Item](docs/roadmap-de.png)

## Herunterladen

1. **PoE2-Helfer-win-x64.zip** aus der [neuesten Version](../../releases/latest) laden und entpacken. Windows 10 oder 11, sonst brauchst du nichts.
2. **PoE2-Helfer.exe** starten. Der Helfer öffnet sich im Browser und stellt ein paar kurze Fragen.
3. Das Spiel auf **Englisch** und auf **Windowed Fullscreen** stellen (Options, Interface und Graphics).

**Windows zeigt eine Warnung?** Das Programm ist neu und nicht signiert, deshalb kennt SmartScreen es noch nicht. Klick auf „Weitere Informationen“, dann „Trotzdem ausführen“. Ist unter Windows 11 die „Intelligente App-Steuerung“ an, kann sie unsignierte Programme ganz blockieren; dann hilft nur der [Start aus dem Quellcode](#aus-dem-quellcode-starten). Jede Version baut GitHub aus genau dem Code, der hier steht. Prüfen kannst du das mit der Prüfsumme in `SHA256SUMS.txt` oder mit `gh attestation verify PoE2-Helfer-win-x64.zip --repo <besitzer>/<projekt>`.

## Was er macht

![Das Fenster neben dem Inventar: Urteil, Vergleich und Kurs](docs/window-de.png)

| Im Spiel | Was passiert |
|---|---|
| **Strg+D** auf ein Item | Ein kleines Fenster sagt, ob es gut für dich ist und warum. Bei Währung steht, ob du sie benutzen oder aufheben solltest, ab den Maps mit aktuellem Kurs |
| **Strg+Alt+D** auf ein Teil, das du trägst | Der Helfer merkt es sich und vergleicht ab jetzt damit |
| **Strg+Umschalt+U** | Zeigt deinen nächsten Schritt |

- **Fahrplan:** 45 Schritte durch alle sechs Akte bis zu den ersten Maps. Was das Spiel ins Log schreibt, hakt der Helfer selbst ab.
- **Gear:** was auf jedem Platz für deine Waffe und Klasse zählt und welches Teil du als Nächstes verbessern solltest.
- **Kampagne:** alle Bosse und Aufgaben, die deinen Charakter dauerhaft stärker machen.
- **Skillbaum:** Lade eine Build-Datei oder einen Path-of-Building-Link aus einem Guide. Der Helfer zeigt dir Punkt für Punkt, was du setzt, und gibt die nächsten Schritte auf Wunsch an den Build Planner im Spiel weiter.
- **Für später:** Map-Tracker, Warnung vor gefährlichen Waystones, Suchtexte für Truhe und Händler, Crafting-Schritte.

Neue Spieler sehen eine einfache Ansicht: nur nächster Schritt, Gear, Kampagne und Begriffe. Ein Klick zeigt alles.

## Ist das erlaubt?

Der Helfer hält sich an die Regeln aus der [Entwickler-Dokumentation](https://www.pathofexile.com/developer/docs) von Grinding Gear Games, so wie wir sie verstehen. GGG gibt einzelne Programme nicht frei, du benutzt ihn auf eigenes Risiko.

- Er liest **nicht** den Speicher des Spiels, ändert keine Spieldateien und spielt nicht für dich.
- Ein Tastendruck kopiert ein Item. Eine Chat-Taste (wenn du sie einschaltest) schickt genau eine Chat-Zeile.
- Er liest die Log-Datei des Spiels (`Client.txt`), um Level, Gebiet und Passivpunkte zu kennen.
- Kurse kommen aus den öffentlichen stündlichen Börsendaten von GGG. Für Ausrüstung öffnet er nur eine fertige Suche auf der offiziellen Trade-Seite in deinem Browser. Er fragt die Trade-Seite nicht selbst ab.

## Was er liest und sendet

Alles bleibt auf deinem PC, im Ordner `%LOCALAPPDATA%\PoE2-Helfer`. Es gibt kein Konto, keine Nutzungsstatistik und keinen Server von uns. Verbindungen gibt es nur zu:

| Adresse | Wofür | Wann |
|---|---|---|
| `web.poecdn.com` | stündliche Kurse und Namen der Ligen | etwa zweimal am Tag, und stündlich, wenn du Währung prüfst |
| `raw.githubusercontent.com` | nach neuen Spieldaten sehen; einmal die Symbole des Skillbaums | beim Start; geladen wird erst nach deinem Klick |
| `api.github.com` | Gibt es eine neue Version? | einmal am Tag, abschaltbar |
| die Build-Seite, deren Link du einfügst | dein Import | nur beim Import |

Die Seite im Browser kommt von deinem eigenen PC (`127.0.0.1`) und lädt nichts aus dem Internet.

## Fragen

**Geht das mit einem deutschen Spiel?** Items versteht der Helfer nur auf Englisch. Fahrplan und Begriffe funktionieren mit jeder Sprache.

**Sucht er mir einen Build aus?** Nein. Er bewertet Items nach Waffe, Klasse und Schadensart. Für einen ganzen Plan lädst du den Build aus einem Guide, der dir gefällt.

**Eine neue Liga startet. Was nun?** Der Helfer erkennt die neue Liga selbst und bietet an, altes Gear und alte Haken ins Archiv zu legen. Nach einem Patch bietet er neue Spieldaten an.

**Etwas ist falsch oder fehlt?** Bitte [melde es hier](../../issues/new/choose), auf Deutsch oder Englisch.

## Aus dem Quellcode starten

Du brauchst nur [Python 3.12 oder neuer](https://www.python.org/downloads/). Code herunterladen und `start.bat` starten oder `python app.py` ausführen. Deine Daten liegen dann daneben im Ordner `daten`.

Du willst mithelfen? Siehe [CONTRIBUTING.md](CONTRIBUTING.md).

## Dank und Lizenz

Der Code steht unter der [MIT-Lizenz](LICENSE). Sie gilt nicht für Spieldaten, Namen und Bilder (© Grinding Gear Games) und nicht für die fremden Teile in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md): Spieldaten aus [Path of Building](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) und [RePoE](https://github.com/repoe-fork/poe2), Symbole von Lorc, Delapouite, Skoll, Carl Olsen und Sbed von [game-icons.net](https://game-icons.net) (CC BY 3.0), [Lucide](https://lucide.dev) und die Schriften [Alegreya](https://github.com/huertatipografica/Alegreya) und [Alegreya Sans](https://github.com/huertatipografica/Alegreya-Sans).

Das Programm ist mit Hilfe von KI entstanden.

**This product isn't affiliated with or endorsed by Grinding Gear Games in any way.**
