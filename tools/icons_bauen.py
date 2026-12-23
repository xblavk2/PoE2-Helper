"""Baut helfer/web/icons.svg aus zwei freien Symbol-Sammlungen (nur für die Entwicklung nötig).

  npm i @iconify-json/game-icons lucide-static
  python tools/icons_bauen.py <Ordner mit node_modules>

Spielsymbole: game-icons.net, CC BY 3.0. Bedien-Symbole: Lucide, ISC.
"""
import json
import os
import re
import sys

GAME = {
    # Reiter
    "overview": "campfire", "fahrplan": "treasure-map", "gear": "breastplate", "tree": "skills",
    "crafting": "anvil-impact", "begriffe": "spell-book", "kampagne": "direction-signs", "maps": "magic-portal", "bosses": "daemon-skull", "markt": "two-coins",
    "suche": "magnifying-glass",
    # Werte
    "fire": "flame", "cold": "snowflake-1", "lightning": "power-lightning", "chaos": "vortex",
    "life": "hearts", "spirit": "spark-spirit", "move": "wingfoot", "evasion": "dodging", "es": "energy-shield",
    "str": "biceps", "dex": "feather", "int": "brain",
    # Slots
    "bow": "pocket-bow", "quiver": "quiver", "helmet": "light-helm", "body": "leather-armor", "gloves": "gauntlet",
    "boots": "leather-boot", "amulet": "gem-pendant", "ring": "ring", "belt": "belt-buckles",
    "life_flask": "health-potion", "mana_flask": "potion-ball", "jewel": "cut-diamond", "charm": "totem-mask",
    "gem": "emerald", "waystone": "rune-stone", "item": "swap-bag",
    # Spielweisen
    "crossbow": "crossbow", "spear": "barbed-spear", "staff": "wizard-staff", "twohand": "warhammer",
    "onehand": "broadsword", "dagger": "plain-dagger", "trap": "wolf-trap", "talisman": "paw-print",
    "spell": "fairy-wand", "minion": "raise-skeleton", "weapon": "crossed-swords", "offhand": "bordered-shield",
    # Zahlen und Themen
    "zeit": "stopwatch", "tempo": "hourglass", "level": "upgrade", "tod": "tombstone", "spielzeit": "gamepad",
    "trophae": "trophy-cup", "buch": "open-book", "krone": "laurel-crown", "farmen": "mining", "truhe": "strongbox",
    "kaufen": "swap-bag", "schild": "bordered-shield", "zahnrad": "gears", "regeln": "scales", "waffen": "crossed-swords",
}
UI = ["check", "x", "plus", "minus", "triangle-alert", "external-link", "copy", "trash-2", "lock", "chevron-down",
      "settings", "refresh-cw", "lightbulb", "star", "clipboard-paste", "save", "arrow-right", "arrow-up", "history",
      "message-circle", "circle", "eye", "pencil", "info", "equal-approximately"]


def main(root: str) -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "helfer", "web", "icons.svg")
    with open(os.path.join(root, "node_modules/@iconify-json/game-icons/icons.json"), encoding="utf-8") as f:
        game = json.load(f)["icons"]
    parts = ["<svg xmlns=\"http://www.w3.org/2000/svg\">",
             "<!-- Spielsymbole: game-icons.net (CC BY 3.0). Bedien-Symbole: Lucide (ISC). -->"]
    for key, name in GAME.items():
        if name not in game:
            raise SystemExit(f"fehlt: {name}")
        parts.append(f'<symbol id="{key}" viewBox="0 0 512 512">{game[name]["body"]}</symbol>')
    for name in UI:
        with open(os.path.join(root, f"node_modules/lucide-static/icons/{name}.svg"), encoding="utf-8") as f:
            body = re.sub(r"\s+", " ", re.search(r"<svg[^>]*>(.*)</svg>", f.read(), re.S).group(1)).strip()
        parts.append(f'<symbol id="u-{name}" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="2.25" '
                     f'stroke-linecap="round" stroke-linejoin="round">{body}</g></symbol>')
    parts.append("</svg>\n")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))
    print(len(GAME) + len(UI), "Symbole,", os.path.getsize(out), "Bytes")


if __name__ == "__main__":
    main(sys.argv[1])
