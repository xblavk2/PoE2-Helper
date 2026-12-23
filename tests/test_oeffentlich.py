"""Was die öffentliche Fassung zusagt: Schutz der lokalen Seite, Update-Hinweis, Port-Erkennung, Regeln der Quellen."""
import glob
import json
import os
import re
import threading
import urllib.error
import urllib.request

import pytest

from helfer import updates as UP
from helfer import version
from helfer.browserapp import BrowserApp
from helfer.core import Core
from helfer.storage import Store
from helfer.webserver import Hub, is_helper, make_server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def server(tmp_path):
    hub = Hub(Core(Store(str(tmp_path))))
    srv = make_server(hub, 0)
    srv.RequestHandlerClass.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], hub
    srv.shutdown()
    srv.server_close()


def ask(port, path, data=None, **headers):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), ""


def test_page_loads_nothing_foreign_and_rejects_strangers(server):
    port, _hub = server
    code, head, body = ask(port, "/")
    assert code == 200 and "default-src 'none'" in head["Content-Security-Policy"] and head["Referrer-Policy"] == "no-referrer"
    assert not re.search(r'(?:src|href)="https?://(?!game-icons\.net)', body)
    assert ask(port, "/", Host="evil.example")[0] == 403
    act = json.dumps({"action": "clear_message"}).encode()
    assert ask(port, "/api/action", act)[0] == 403                                           # ohne eigenen Kopf
    assert ask(port, "/api/action", act, **{"X-Helfer": "1", "Origin": "https://evil.example"})[0] == 403
    assert ask(port, "/api/action", act, **{"X-Helfer": "1", "Sec-Fetch-Site": "cross-site"})[0] == 403
    assert ask(port, "/api/action", act, **{"X-Helfer": "1"})[0] == 200


def test_second_start_finds_the_running_helper(server, tmp_path):
    port, _hub = server
    assert is_helper(port)
    app = BrowserApp(Core(Store(str(tmp_path / "zwei"))))
    app.port = port
    assert app._bind() is False                                  # läuft schon: nur den Browser öffnen


def test_foreign_program_on_the_port_is_skipped(tmp_path):
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        app = BrowserApp(Core(Store(str(tmp_path))))
        app.port = s.getsockname()[1]
        assert app._bind() is True and app.server.server_address[1] != app.port
        app.server.server_close()


def test_update_hint_once_a_day_and_only_with_a_project(tmp_path, monkeypatch):
    calls, now = [], [1000.0]

    def http(url):
        calls.append(url)
        return {"tag_name": "v9.0.1"}
    u = UP.UpdateCheck(str(tmp_path), http=http, clock=lambda: now[0])
    assert u.to_ui()["new"] == ""
    monkeypatch.setattr(version, "repo", lambda: "jemand/PoE2-Helfer")
    u.refresh()
    assert u.to_ui() == {"version": version.VERSION, "new": "v9.0.1", "url": "https://github.com/jemand/PoE2-Helfer/releases/latest"}
    assert calls == ["https://api.github.com/repos/jemand/PoE2-Helfer/releases/latest"]
    assert UP.number("v1.10.0") > UP.number("v1.9.9") and UP.number("quatsch") == ()


def test_sources_stay_within_the_rules():
    """Keine Abfragen an die Trade-Seite, poe.ninja oder Guide-Seiten; Adressen nur aus dieser Liste."""
    allowed = ("https://web.poecdn.com/api/currency-exchange/", "https://raw.githubusercontent.com/PathOfBuildingCommunity/",
               "https://raw.githubusercontent.com/repoe-fork/", "https://api.github.com/repos/", "https://github.com/",
               "https://www.pathofexile.com/trade2/search/poe2/", "https://www.pathofexile.com/developer/docs", "https://raw.githubusercontent.com/grindinggear/",
               "https://api.pob.codes/", "https://pobb.in/", "https://maxroll.gg/", "https://poe2db.tw/", "https://pastebin.com/")
    for f in glob.glob(os.path.join(ROOT, "helfer", "*.py")) + [os.path.join(ROOT, "helfer", "data", "tree_art.json")]:
        with open(f, encoding="utf-8") as fh:
            for url in re.findall(r"https://[\w./-]+", fh.read()):
                assert url.startswith(allowed), (os.path.basename(f), url)
