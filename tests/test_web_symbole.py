"""Jedes benutzte Symbol muss in icons.svg stehen, und der Webserver muss die Datei ausliefern."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from helfer import webserver as WS                     # noqa: E402


def read(name: str) -> str:
    with open(os.path.join(WS.WEB_DIR, name), encoding="utf-8") as f:
        return f.read()


def test_symbole_vorhanden():
    ids = set(re.findall(r'<symbol id="([^"]+)"', read("icons.svg")))
    js, html = read("app.js"), read("index.html")
    used = set(re.findall(r'\b(?:ic|hd)\("([\w-]+)"', js)) | set(re.findall(r'"(u-[\w-]+)"', js))
    used |= set(re.findall(r'icons\.svg#([\w-]+)', html))
    assert used and not used - ids
    assert WS.STATIC["/icons.svg"][1] == "image/svg+xml"


def test_alle_reiter_in_der_leiste():
    tabs = re.findall(r'data-tab="(\w+)"', read("index.html"))
    known = re.search(r"const TABS = \[(.*?)\]", read("app.js")).group(1)
    assert sorted(tabs) == sorted(re.findall(r'"(\w+)"', known))
