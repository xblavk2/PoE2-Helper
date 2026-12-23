# PoE2-Helfer

**A companion for your first character in Path of Exile 2.** It shows you the next step from the beach to your first maps, tells you in plain words whether an item is good for you, and explains the terms of the game. Every class, every league, in English and German.

[Deutsche Fassung](README.de.md)

![Roadmap with the next step and the item you checked last](docs/roadmap-en.png)

## Download

1. Get **PoE2-Helfer-win-x64.zip** from the [latest release](../../releases/latest) and unpack it. Windows 10 or 11, nothing else to install.
2. Start **PoE2-Helfer.exe**. The helper opens in your browser and asks a few short questions.
3. Set the game to **English** and to **Windowed Fullscreen** (Options, Interface and Graphics).

**Windows shows a warning?** The program is new and not signed, so SmartScreen doesn't know it yet. Click "More info", then "Run anyway". If Smart App Control is on in Windows 11, it may block unsigned programs completely; then [run it from source](#run-from-source). Every release is built by GitHub from the code you see here. You can check that with the checksum in `SHA256SUMS.txt` or with `gh attestation verify PoE2-Helfer-win-x64.zip --repo <owner>/<repo>`.

## What it does

![The window next to your inventory: verdict, comparison and exchange rate](docs/window-en.png)

| In the game | What happens |
|---|---|
| **Ctrl+D** on an item | A small window says whether it is good for you, and why. For currency it says whether to use or keep it, from maps on with the current exchange rate |
| **Ctrl+Alt+D** on an item you wear | The helper remembers it and compares from now on |
| **Ctrl+Shift+U** | Shows your next step |

- **Roadmap:** 45 steps through all six acts to your first maps. What the game writes to its log is ticked off by itself.
- **Gear:** what matters in each slot for your weapon and class, and which slot to improve next.
- **Campaign:** every boss and quest that makes your character permanently stronger.
- **Passive tree:** load a build file or a Path of Building link from any guide, and the helper shows you point by point what to take. It can also send the next steps to the game's own Build Planner.
- **Later on:** map tracker, warnings for dangerous Waystones, search texts for stash and vendors, crafting steps.

New players see a simple view with only the next step, gear, campaign and glossary. One click shows everything.

## Is this allowed?

The helper follows the rules in Grinding Gear Games' [developer documentation](https://www.pathofexile.com/developer/docs) as we understand them. GGG does not approve individual tools, so use it at your own risk.

- It does **not** read the game's memory, change game files or play for you.
- One key press copies one item. One optional chat key sends one chat line.
- It reads the game's log file (`Client.txt`) to know your level, area and passive points.
- Prices of tradeable goods come from GGG's public hourly exchange data. For gear it only opens a prepared search on the official trade site in your browser. It does not query the trade site itself.

## What it reads and sends

Everything stays on your PC, in `%LOCALAPPDATA%\PoE2-Helfer`. There is no account, no tracking and no server of ours. The helper connects only to:

| Address | Why | When |
|---|---|---|
| `web.poecdn.com` | hourly exchange rates and league names | about twice a day, and hourly while you check currency |
| `raw.githubusercontent.com` | look for new game data; tree icons once | at start; loading only after your click |
| `api.github.com` | is there a new version? | once a day, can be turned off |
| the build site you paste a link from | your import | only when you import |

The page in your browser is served from your own PC (`127.0.0.1`) and loads nothing from the internet.

## Questions

**Does it work with a German or other game client?** Items are only understood in English. The roadmap and the glossary work with any client.

**Does it choose a build for me?** No. It rates items by weapon, class and damage type. For a full plan, load the build of a guide you like.

**A new league starts. What now?** The helper finds the new league by itself and offers to archive your old gear and ticks. After a patch it offers to load the new game data.

**Something is wrong or missing?** Please [open an issue](../../issues/new/choose). German and English are both fine.

## Run from source

You need [Python 3.12 or newer](https://www.python.org/downloads/), nothing else. Download the code and start `start.bat`, or run `python app.py`. Your data is then in the folder `daten` next to it.

Want to help? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits and license

The code is under the [MIT License](LICENSE). This does not cover game data, names and images (© Grinding Gear Games) or the third-party parts listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md): game data from [Path of Building](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) and [RePoE](https://github.com/repoe-fork/poe2), icons by Lorc, Delapouite, Skoll, Carl Olsen and Sbed from [game-icons.net](https://game-icons.net) (CC BY 3.0), [Lucide](https://lucide.dev), and the fonts [Alegreya](https://github.com/huertatipografica/Alegreya) and [Alegreya Sans](https://github.com/huertatipografica/Alegreya-Sans).

The program was developed with the help of AI.

**This product isn't affiliated with or endorsed by Grinding Gear Games in any way.**
