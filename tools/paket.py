"""Hilfen für den Bau des Windows-Pakets (siehe .github/workflows/release.yml).

    python tools/paket.py vorher [besitzer/projekt]   schreibt version_info.txt und helfer/data/repo.txt
    python tools/paket.py nachher <dist-ordner>       legt Lizenzen und Hinweise in das fertige Paket
    python tools/paket.py tag v1.0.0                  bricht ab, wenn Tag und Programmversion nicht zusammenpassen
"""
from __future__ import annotations

import glob
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from helfer import version  # noqa: E402

INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers=({n}), prodvers=({n}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'PoE2-Helfer-Projekt'),
      StringStruct('FileDescription', 'PoE2-Helfer, a companion for Path of Exile 2 (unofficial)'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('InternalName', '{name}'),
      StringStruct('LegalCopyright', 'MIT License'),
      StringStruct('OriginalFilename', '{name}.exe'),
      StringStruct('ProductName', '{name}'),
      StringStruct('ProductVersion', '{v}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def vorher(repo: str = "") -> None:
    nums = ([int(x) for x in version.VERSION.split(".")] + [0, 0, 0, 0])[:4]
    with open(os.path.join(ROOT, "version_info.txt"), "w", encoding="utf-8") as f:
        f.write(INFO.format(n=", ".join(map(str, nums)), v=version.VERSION, name=version.NAME))
    if repo:
        with open(os.path.join(ROOT, "helfer", "data", "repo.txt"), "w", encoding="ascii") as f:
            f.write(repo)


def nachher(dist: str) -> None:
    out = os.path.join(dist, "licenses")
    shutil.copytree(os.path.join(ROOT, "licenses"), out, dirs_exist_ok=True)
    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
        shutil.copy(os.path.join(ROOT, name), dist)
    for name in ("README.md", "README.de.md"):          # im Paket ohne Bilder, deshalb als kurzer Hinweis
        with open(os.path.join(ROOT, "docs", "package-" + name), encoding="utf-8") as f:
            text = f.read().replace("{version}", version.VERSION).replace("{url}", f"https://github.com/{version.repo()}" if version.repo() else "GitHub")
        with open(os.path.join(dist, name.replace(".md", ".txt")), "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(text)
    # Python samt Tcl/Tk und der Starter von PyInstaller stecken im Paket: ihre Lizenztexte gehören dazu
    found = []
    for src, dst in [(os.path.join(sys.base_prefix, "LICENSE.txt"), "Python.txt"),
                     *((p, f"{os.path.basename(os.path.dirname(p))}.txt") for p in
                       glob.glob(os.path.join(sys.base_prefix, "tcl", "**", "license.terms"), recursive=True))]:
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(out, dst))
            found.append(dst)
    try:
        from importlib.metadata import files
        for f in files("pyinstaller") or []:
            if f.name.upper().startswith("COPYING"):
                shutil.copy(f.locate(), os.path.join(out, "PyInstaller.txt"))
                found.append("PyInstaller.txt")
    except ImportError:
        pass
    print("Lizenzen aus der Umgebung:", ", ".join(found) or "keine")
    if "Python.txt" not in found or "PyInstaller.txt" not in found:
        sys.exit("Lizenztext von Python oder PyInstaller fehlt")


def tag(name: str) -> None:
    if name != "v" + version.VERSION:
        sys.exit(f"Tag {name} passt nicht zur Version {version.VERSION} in helfer/version.py")


if __name__ == "__main__":
    {"vorher": vorher, "nachher": nachher, "tag": tag}[sys.argv[1]](*sys.argv[2:])
