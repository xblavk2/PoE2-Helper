"""Mitgelieferten Datenstand (helfer/data) neu bauen (nur Entwicklung).

    python tools/spieldaten_bauen.py <Ordner von PathOfBuilding-PoE2> <Ordner von repoe-fork/poe2>
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from helfer import spieldaten as SD  # noqa: E402


def main(root: str, repoe: str) -> None:
    with open(os.path.join(root, "manifest.xml"), "rb") as f:
        files = SD.manifest(f.read())

    def read(name: str) -> str:
        with open(os.path.join(root, "src", name), encoding="utf-8") as f:
            return f.read()
    tree = SD.tree_version(list(files))

    def items(cls: str) -> str:
        with open(os.path.join(repoe, "data", "base_items", cls + ".json"), encoding="utf-8") as f:
            return f.read()
    data = SD.build(read, tree, SD.goods(items))
    SD.write(SD.SHIPPED, data, {"fingerprint": SD.fingerprint(files), "baum": tree.split("/")[1].replace("_", "."),
                                "pob": files["#version"], "geladen": time.strftime("%d.%m.%Y")})
    for n, d in data.items():
        print(n, os.path.getsize(os.path.join(SD.SHIPPED, n)), {k: len(v) for k, v in d.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
