"""Eigener Prozess für test_sprache.py: Texte entstehen beim Laden der Module, deshalb muss Englisch vorher feststehen."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from helfer import sprache  # noqa: E402

sprache.load("en")

from helfer import spielweisen as SW  # noqa: E402
from helfer import webstate as WS  # noqa: E402
from helfer.core import Core  # noqa: E402
from helfer.storage import Store  # noqa: E402
from tests import samples as S  # noqa: E402
from tests.test_season import HELM, WEAPON, weapon  # noqa: E402
from tests.test_sprache import DEUTSCH  # noqa: E402

ITEMS = [v for k, v in vars(S).items() if k.isupper() and isinstance(v, str) and ("Rarity:" in v)]
ORB = "Item Class: Stackable Currency\nRarity: Currency\n%s\n--------\nStack Size: 1/20\n"
found = set()


def scan(x, path=""):
    if isinstance(x, str):
        if DEUTSCH.search(x):
            found.add((path, x[:160]))
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in ("raw", "vendor_regex", "log_path", "rating", "potential", "kind", "defaults"):
                scan(v, f"{path}.{k}" if not k.isdigit() else path)
    elif isinstance(x, (list, tuple)):
        for v in x:
            scan(v, path)


for n, arch in enumerate(SW.ARCH):
    core = Core(Store(os.path.join(sys.argv[1], arch)))
    for level in (3, 24, 46, 78):
        core.set_manual_level(level)
        for el in list(SW.ELEMENTS)[: 6 if level == 24 else 1]:
            core.set_style("Witch", arch, el)
            scan(WS.build(core, league="Test"))
        for simple in (True, False):
            core.store.settings["einsteiger"] = simple
            for t in [HELM, *(weapon(k) for k in WEAPON), *ITEMS, *(ORB % o for o in ("Regal Orb", "Divine Orb", "Vaal Orb"))]:
                core.evaluate_text(t)
                scan(WS.build(core, league="Test"))
        scan(core.save_text(HELM))
        for t in ITEMS:
            scan(core.save_text(t))
        scan(core.evaluate_text("no item") and "")
        scan(core.message)

log = os.path.join(sys.argv[1], "Client.txt")
with open(log, "w", encoding="utf-8") as f:
    f.write(S.LOG_CAMPAIGN + S.LOG_BEIRA)
store = Store(os.path.join(sys.argv[1], "log"))
store.settings["log_path"] = log
core = Core(store)
for i, area in enumerate(("G1_15", "G2_1", "G3_1", "G4_1", "G5_1", "G6_1", "MapHiddenGrotto", "HideoutFelled")):
    with open(log, "a", encoding="utf-8") as f:
        f.write(f'2026/12/12 0{i}:00:00 9 2caa1afc [DEBUG Client 4388] Generating level {15 + i * 10} area "{area}" with seed 9\n'
                f"2026/12/12 0{i}:00:09 1 a [INFO Client 1] : Testheldin (Ranger) is now level {14 + i * 9}\n"
                + "".join(f"2026/12/12 0{i}:00:{10 + k} 1 a [INFO Client 1] : Testheldin has been slain.\n" for k in range(3)))
    core.poll_log()
    scan(WS.build(core, league="Test"))

for p, t in sorted(found):
    print(p, "|", t)
sys.exit(1 if found else 0)
