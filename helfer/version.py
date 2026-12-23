"""Name, Version und Projektadresse an einer Stelle."""
import os

NAME = "PoE2-Helfer"
VERSION = "1.0.0"


def repo() -> str:
    """„besitzer/projekt“ auf GitHub. Der Workflow schreibt die Datei beim Bauen; ohne sie gibt es keine Update-Prüfung."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "repo.txt"), encoding="ascii") as f:
            r = f.read().strip()
    except (OSError, ValueError):
        return ""
    return r if r.count("/") == 1 and all(c.isalnum() or c in "-_./" for c in r) else ""


def user_agent() -> str:
    r = repo()
    return f"{NAME}/{VERSION}" + (f" (+https://github.com/{r})" if r else "")
