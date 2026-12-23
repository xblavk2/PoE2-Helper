"""Die Tests prüfen die deutschen Texte im Quelltext; für andere Sprachen gibt es test_sprache.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helfer import sprache  # noqa: E402

sprache.load("de")

import pytest  # noqa: E402

from helfer import liga as LG  # noqa: E402
from helfer import profiles as PR  # noqa: E402
from helfer import spieldaten as SD  # noqa: E402
from helfer import updates as UP  # noqa: E402


def _bogen():
    PR.apply(None, 0, "bow", "any", "Ranger")


@pytest.fixture(autouse=True)
def _grundzustand(monkeypatch):
    """Kein Test geht ins Netz, und jeder beginnt mit einer Bogenschützin."""
    monkeypatch.setattr(LG.Leagues, "ensure", lambda self: None)
    monkeypatch.setattr(SD.Updater, "start", lambda self, install=False: None)
    monkeypatch.setattr(UP.UpdateCheck, "ensure", lambda self: None)
    _bogen()
    yield
    _bogen()
