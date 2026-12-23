"""Einfache Sprache für die Einsteiger-Ansicht: aus dem Urteil wird ein Wort mit einem Grund.

Bei Currency sagt der Helfer statt eines Preises, was sie macht und ob man sie gleich benutzen darf."""
from __future__ import annotations

import re
from .sprache import T, anfang

USE, KEEP = T("Gleich benutzen"), T("Aufheben")
# Reihenfolge zählt: der erste Treffer gewinnt (Lesser Jeweller's vor Jeweller's)
CURRENCY = [
    (r"^Scroll of Wisdom$", USE, T("Zeigt die Werte eines unbekannten Items.")),
    (r"Orb of Transmutation$", USE, T("Macht ein weißes Item blau und gibt ihm einen Mod.")),
    (r"Orb of Augmentation$", USE, T("Gibt einem blauen Item mit nur einem Mod einen zweiten.")),
    (r"Regal Orb$", USE, T("Macht ein blaues Item gelb und gibt ihm einen Mod dazu. Lohnt sich, wenn beide blauen Mods gut "
                           "sind.")),
    (r"^Orb of Alchemy$", USE, T("Macht aus einem weißen oder blauen Item ein gelbes mit vier neuen Mods. Die alten Mods sind "
                                 "dann weg.")),
    (r"^Artificer's Orb$", USE, T("Setzt einen Sockel für Runen in eine Waffe oder ein Rüstungsteil.")),
    (r"^Lesser Jeweller's Orb$", USE, T("Gibt einem Skill den dritten Support-Platz. Nimm ihn für deinen Hauptskill.")),
    (r"^Greater Jeweller's Orb$", KEEP, T("Gibt einem Skill den vierten Support-Platz. Nur für deinen Hauptskill.")),
    (r"^Perfect Jeweller's Orb$", KEEP, T("Gibt einem Skill den fünften Support-Platz. Selten, erst für die Maps.")),
    (r"^Armourer's Scrap$", USE, T("Erhöht die Qualität eines Rüstungsteils. Das gibt mehr Schutz.")),
    (r"^Blacksmith's Whetstone$", USE, T("Erhöht die Qualität einer Waffe mit Waffenschaden. Das gibt mehr Schaden.")),
    (r"^Arcanist's Etcher$", USE, T("Erhöht die Qualität von Wand, Staff oder Sceptre.")),
    (r"^Glassblower's Bauble$", USE, T("Erhöht die Qualität einer Flask.")),
    (r"^Gemcutter's Prism$", KEEP, T("Erhöht die Qualität eines Skill Gems. Nur für deinen Hauptskill.")),
    (r"^(Lesser )?Essence of ", USE, T("Gibt einem blauen Item einen bestimmten Mod und macht es gelb. Welcher Mod es ist, steht auf "
                                       "der Essence.")),
    (r"Essence of ", KEEP, T("Gibt einem blauen Item einen bestimmten starken Mod und macht es gelb. Zu gut für die Kampagne.")),
    (r"Exalted Orb$", KEEP, T("Gibt einem gelben Item einen Mod dazu. Damit bezahlt man auch bei anderen Spielern.")),
    (r"Chaos Orb$", KEEP, T("Tauscht einen Mod auf einem gelben Item aus. Wird auch als Geld benutzt.")),
    (r"^Divine Orb$", KEEP, T("Würfelt die Zahlen auf einem Item neu. Die wertvollste gängige Währung, also nicht benutzen.")),
    (r"^Orb of Annulment$", KEEP, T("Entfernt einen zufälligen Mod von einem Item.")),
    (r"^Fracturing Orb$", KEEP, T("Sperrt einen Mod auf einem gelben Item für immer. Wertvoll, besser verkaufen.")),
    (r"^Orb of Chance$", KEEP, T("Macht aus einem weißen Item vielleicht ein Unique. Klappt es nicht, ist das Item weg.")),
    (r"^Vaal Orb$", KEEP, T("Verändert ein Item zufällig. Danach kannst du es nicht mehr bearbeiten. Nie auf dein bestes Teil.")),
    (r"^Mirror of Kalandra$", KEEP, T("Kopiert ein Item. Das seltenste Stück im Spiel.")),
    (r"^Omen of ", KEEP, T("Verändert, was dein nächster Orb macht. Brauchst du erst beim Crafting in den Maps, bis dahin "
                           "verkaufen.")),
    (r"\bShard$", KEEP, T("Zehn davon werden von selbst zu einem ganzen Orb.")),
]
GERMAN = T("Dein Spiel läuft auf Deutsch")


_SHOW = {r"^(Lesser )?Essence of ": "Lesser Essence, Essence", r"Essence of ": "Greater Essence, Perfect Essence", r"\bShard$": "Shards"}
CURRENCY_LIST = [(_SHOW.get(p) or p.strip("^$ ").removesuffix(" of"), w, t) for p, w, t in CURRENCY]


def currency(name: str) -> tuple[str, str] | None:
    for pat, word, text in CURRENCY:
        if re.search(pat, name or ""):
            return word, text
    return None


def verdict(ev: dict) -> dict | None:
    """{word, tone, reason, hint} zu einem Urteil aus webstate._eval, None ohne einfache Fassung."""
    rar = (ev.get("rarity") or "").lower()
    v = ev.get("verdict")
    first = lambda key: next(iter(ev.get(key) or []), "")  # noqa: E731
    if not ev.get("slot"):
        cur = currency(ev.get("name") or ev.get("base") or ev.get("title") or "")
        if cur:
            return {"word": cur[0], "tone": "good" if cur[0] == USE else "warn", "reason": cur[1], "hint": ""}
        return None
    sell = T("Teile, die du nicht brauchst, zerlegst du beim Händler (Disenchant). Das gibt Splitter für neue "
             "Orbs.") \
        if rar in ("magic", "rare") else ""
    needs = "|".join(["Level", T("Stärke"), T("Geschick"), T("Intelligenz"), T("Attribut")])
    late = next((w for w in ev.get("warnings") or [] if re.search(needs, w, re.I)), "")
    if late.startswith(anfang(T("Erst ab Level {} tragbar (du bist {})"))) and v in ("upgrade", "first") and first("pros"):
        return {"word": T("Für später aufheben"), "tone": "warn", "reason": first("pros"), "hint": late + "."}
    if v == "upgrade" or (v == "first" and (ev.get("headline") or "").startswith(anfang(T("Freier Slot – anziehen lohnt sich (Wert {})")))):
        return {"word": T("Anziehen"), "tone": "good", "reason": first("pros") or T("Besser als dein jetziges Teil."),
                "hint": late or T("Danach einmal {save} drücken, dann merkt sich der Helfer das Teil.")}
    if v == "first":
        m = ev.get("match") or {}
        if m and (m.get("missing_must") or not m.get("hits")):
            return {"word": T("Nur zur Not"), "tone": "warn", "reason": T("Es hat nichts, was deine Spielweise braucht."),
                    "hint": T("Zieh es an, wenn der Platz leer ist.")}
        return {"word": T("Kann passen"), "tone": "warn", "reason": first("pros") or T("Zieh es an, wenn der Platz leer ist."),
                "hint": late or T("Drück auf das Teil, das du dort trägst, {save}. Dann kann der Helfer vergleichen.")}
    if v == "sidegrade":
        return {"word": T("Unklar, behalten"), "tone": "warn", "reason": first("pros") or T("Etwa gleich gut wie deins."),
                "hint": first("cons") or late}
    if v in ("worse", "unsuitable"):
        why = T("Das ist nichts für deine Spielweise.") if v == "unsuitable" else first("cons") or T("Dein jetziges Teil ist besser.")
        if rar == "unique":
            sell = T("Uniques kannst du in die Truhe legen. Vielleicht passt es zu einem anderen Charakter.")
        return {"word": T("Liegen lassen"), "tone": "bad" if v == "worse" else "off", "reason": why, "hint": sell}
    return None


def add(ev: dict | None, on: bool, save_key: str = T("Strg+Alt+D")) -> dict | None:
    if ev is not None:
        s = verdict(ev) if on else None
        if s:
            s["hint"] = s["hint"].replace("{save}", save_key)
        ev["simple"] = s
    return ev
