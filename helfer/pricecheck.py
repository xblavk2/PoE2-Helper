"""Preise für das zuletzt geprüfte Item.

- Tauschware (Währung, Omen, Essenzen, Runen, Fragmente, Uncut Gems …): stündlicher Currency-Exchange-Feed von
  Grinding Gear Games. Er ist öffentlich und dokumentiert (https://www.pathofexile.com/developer/docs/reference).
  Höchstens ein Abruf je Stunde, und nur, wenn der Helfer wirklich einen Kurs braucht.
- Uniques, Rares und geschliffene Gems: dafür gibt es keine freigegebene Quelle ohne Anmeldung. Der Helfer baut nur
  den Link zur passenden Suche auf der Trade-Seite, gesucht wird im Browser. Er fragt die Trade-Seite nie selbst ab.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import fahrplan as FP
from . import spieldaten as SD
from . import version
from .itemparse import Item, ParseError, parse_item
from .storage import read_json, write_json
from .sprache import T, zahl

FEED = "https://web.poecdn.com/api/currency-exchange/poe2/{}"
HOUR = 3600
KEEP_RATES = 7 * 24 * HOUR          # Kurs einer Ware, die gerade niemand tauscht, bleibt so lange als „Stand …“ stehen
MAX_BODY = 40_000_000
DIVINE, CHAOS, EXALTED = "Divine Orb", "Chaos Orb", "Exalted Orb"

# Item Class aus der Kopie -> Kategorie auf der Trade-Seite
CATEGORY = {
    "rings": "accessory.ring", "amulets": "accessory.amulet", "belts": "accessory.belt",
    "gloves": "armour.gloves", "boots": "armour.boots", "helmets": "armour.helmet",
    "body armours": "armour.chest", "quivers": "armour.quiver", "shields": "armour.shield",
    "bucklers": "armour.buckler", "foci": "armour.focus",
    "bows": "weapon.bow", "crossbows": "weapon.crossbow", "wands": "weapon.wand", "sceptres": "weapon.sceptre",
    "staves": "weapon.staff", "quarterstaves": "weapon.warstaff", "spears": "weapon.spear",
    "claws": "weapon.claw", "daggers": "weapon.dagger", "flails": "weapon.flail", "talismans": "weapon.talisman",
    "one hand maces": "weapon.onemace", "two hand maces": "weapon.twomace",
    "one hand swords": "weapon.onesword", "two hand swords": "weapon.twosword",
    "one hand axes": "weapon.oneaxe", "two hand axes": "weapon.twoaxe",
    "jewels": "jewel", "charms": "flask.charm", "life flasks": "flask.life", "mana flasks": "flask.mana",
}


class PriceError(Exception):
    """Abfrage ging schief; der Text ist für den Nutzer gedacht."""


def http_json(url: str, timeout: float = 20.0) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": version.user_agent(), "Accept": "application/json",
                                               "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(MAX_BODY + 1)
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
    except urllib.error.HTTPError as e:
        raise PriceError(T("Der Kurs-Server antwortet gerade nicht (Fehler {}).", e.code)) from e
    except OSError as e:
        raise PriceError(T("Keine Verbindung zum Kurs-Server. Prüfe deine Internetverbindung.")) from e
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise PriceError(T("Der Kurs-Server hat eine unlesbare Antwort geschickt.")) from e


# ------------------------------------------------------------------ Ergebnis
@dataclass
class PriceResult:
    status: str                      # ok, none, error, loading
    source: str = ""                 # feed, link
    title: str = ""                  # kurze Überschrift, z. B. „ca. 1,8 Div“
    lines: list[str] = field(default_factory=list)
    url: str = ""                    # Trade-Suche zum Selbst-Nachschauen
    value_div: float | None = None
    checked_at: float = 0.0
    conv: list[str] = field(default_factory=list)        # Wert in allen drei Währungen: Div, Chaos, Ex
    conv_stack: list[str] = field(default_factory=list)  # dasselbe für den ganzen Stapel
    stack: int = 1
    item: dict = field(default_factory=dict)             # Name, Basis, Seltenheit (für den Verlauf)

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in ("status", "source", "title", "lines", "url", "value_div", "checked_at", "conv",
                                              "conv_stack", "stack", "item")}


def _amount(v: float) -> str:
    """Kurz und lesbar: 0,004 / 0,25 / 1,9 / 46 / 1.250"""
    if v >= 1000:
        return f"{v:,.0f}".replace(",", zahl(".") == "," and "." or ",")
    d = 0 if v >= 10 else 1 if v >= 1 else 2 if v >= 0.1 else 3
    s = f"{v:.{d}f}"
    if d:
        s = s.rstrip("0").rstrip(".")
    return zahl("<0.001" if s in ("0", "") and v > 0 else s)


def convert(div: float, rates: dict) -> list[str]:
    """Ein Wert in Divine, Chaos und Exalted (soweit Kurse da sind)."""
    out = [f"{_amount(div)} Div"]
    for name, unit in ((CHAOS, "Chaos"), (EXALTED, "Ex")):
        if rates.get(name):
            out.append(f"{_amount(div / rates[name])} {unit}")
    return out


def fmt_price(div: float, rates: dict) -> str:
    """Preis in der passenden Währung: ab 1 Div in Div, sonst Chaos, ganz billig Exalted."""
    if div >= 0.95 or not (rates.get(CHAOS) and rates.get(EXALTED)):
        return f"{_amount(div)} Div"
    chaos = div / rates[CHAOS]
    return f"{_amount(chaos)} Chaos" if chaos >= 1 else f"{_amount(div / rates[EXALTED])} Exalted"


# ------------------------------------------------------------------ Kurse
def _worth(m: dict, item: str, base: str) -> tuple[float, float] | None:
    """(Preis eines Stücks in der Basiswährung, getauschte Menge der Basis) aus einem Markt der letzten Stunde."""
    vol = m.get("volume_traded") or {}
    a, b = vol.get(item) or 0, vol.get(base) or 0
    return (b / a, b) if a > 0 and b > 0 else None


def rates_from(markets: list[dict], names: dict[str, str]) -> dict[str, dict[str, float]]:
    """Kurse je Liga: {Liga: {Name: Wert in Divine}}. Gerechnet wird mit dem, was wirklich getauscht wurde."""
    ids = {v: k for k, v in names.items()}
    div, chaos, ex = ids.get(DIVINE), ids.get(CHAOS), ids.get(EXALTED)
    by_league: dict[str, list[dict]] = {}
    for m in markets:
        if len(m.get("market_pair") or []) == 2 and m.get("league"):
            by_league.setdefault(m["league"], []).append(m)
    out = {}
    for league, ms in by_league.items():
        base = {div: 1.0} if div else {}
        for cur in (chaos, ex):
            hit = next((w for m in ms if set(m["market_pair"]) == {cur, div} and (w := _worth(m, cur, div))), None)
            if hit:
                base[cur] = hit[0]
        best: dict[str, tuple[float, float]] = {}
        for m in ms:
            for item, other in (m["market_pair"], m["market_pair"][::-1]):
                if other not in base or item == div or (item in base and other != div):
                    continue
                w = _worth(m, item, other)
                if w and w[1] * base[other] > best.get(item, (0, -1))[1]:
                    best[item] = (w[0] * base[other], w[1] * base[other])        # der Markt mit dem größten Umsatz zählt
        rates = {names[i]: v for i, (v, _n) in best.items() if i in names}
        if div:
            rates[DIVINE] = 1.0
        out[league] = rates
    return out


class Market:
    """Kurse der eingestellten Liga, höchstens einmal pro Stunde geladen und auf der Platte gemerkt."""

    def __init__(self, folder: str | None, league: str = FP.DEFAULT_LEAGUE, http=None, clock=time.time):
        self.path = os.path.join(folder, "kurse.json") if folder else None
        self.league, self.http, self.clock = league, http or http_json, clock
        d = (read_json(self.path) if self.path else None) or {}
        self.hour = int(d.get("stunde") or 0)
        self.volume: dict[str, int] = d.get("ligen") or {}                   # Liga -> Zahl der Märkte
        self.data: dict[str, dict[str, list]] = d.get("kurse") or {}         # Liga -> Name -> [Wert, Stunde]
        self.tried = 0.0
        self.lock = threading.Lock()

    def set_league(self, league: str) -> None:
        if league:
            self.league = league

    def refresh(self) -> None:
        """Letzte abgeschlossene Stunde holen, falls sie noch fehlt."""
        with self.lock:
            now = self.clock()
            want = int(now // HOUR - 1) * HOUR
            if self.hour >= want or (self.hour and now - self.tried < 5 * 60):
                return
            self.tried = now
            err: PriceError | None = None
            for h in (want, want - HOUR):            # kurz nach der vollen Stunde fehlt die neueste manchmal noch
                if h <= self.hour:
                    return
                try:
                    raw = self.http(FEED.format(h))
                except PriceError as e:
                    err = e
                    continue
                markets = raw.get("markets") if isinstance(raw, dict) else None
                if markets:
                    self._merge(markets, h, now)
                    return
            if not self.hour:
                raise err or PriceError(T("Für diese Stunde gibt es noch keine Kurse."))

    def _merge(self, markets: list[dict], hour: int, now: float) -> None:
        count: dict[str, int] = {}
        for m in markets:
            if any((m.get("volume_traded") or {}).values()):
                count[m.get("league", "")] = count.get(m.get("league", ""), 0) + 1
        for league, rates in rates_from(markets, SD.spiel().get("goods") or {}).items():
            old = {n: v for n, v in (self.data.get(league) or {}).items() if now - v[1] < KEEP_RATES}
            self.data[league] = {**old, **{n: [v, hour] for n, v in rates.items()}}
        self.volume, self.hour = {k: v for k, v in count.items() if k}, hour
        if self.path:
            write_json(self.path, {"stunde": hour, "ligen": self.volume, "kurse": self.data})

    def leagues(self) -> list[str]:
        """Alle Ligen aus dem Feed, die belebteste zuerst."""
        self.refresh()
        return sorted(self.volume, key=lambda k: -self.volume[k])

    def rates(self) -> dict[str, float]:
        return {n: v[0] for n, v in (self.data.get(self.league) or {}).items()}

    def find(self, name: str) -> tuple[float, int] | None:
        """(Wert in Divine, Stunde des Kurses)"""
        table = self.data.get(self.league) or {}
        hit = table.get(name) or next((v for n, v in table.items() if n.lower() == name.lower()), None)
        return (float(hit[0]), int(hit[1])) if hit else None


# ------------------------------------------------------------------ Links zur Trade-Seite
_STACK = re.compile(r"^Stack Size:\s*([\d.,]+)\s*/", re.M)
_GEM_LEVEL = re.compile(r"^Level:\s*(\d+)", re.M)
_ELE = ("res_fire", "res_cold", "res_lightning")


def _stack(raw: str) -> int:
    m = _STACK.search(raw)
    return max(1, int(re.sub(r"\D", "", m.group(1)) or 1)) if m else 1


def link_query(item: Item) -> dict:
    """Suche für den Browser: Uniques nach Name, Gems nach Stufe, Rares nach Kategorie und den wichtigsten Werten."""
    from .scoring import bow_dps, extract_stats
    q: dict = {"status": {"option": "securable"}}
    rarity, cls = (item.rarity or "").lower(), (item.item_class or "").lower()
    if rarity == "unique" and item.name:
        return {**q, "name": item.name, **({"type": item.base} if item.base else {})}
    if "gem" in cls or rarity == "gem":
        q["type"] = item.name or item.base
        if (m := _GEM_LEVEL.search(item.raw)) and int(m.group(1)) > 1:
            q["filters"] = {"misc_filters": {"filters": {"gem_level": {"min": int(m.group(1))}}}}
        return q
    cat = CATEGORY.get(cls)
    if rarity != "rare" or not cat or item.unidentified:
        return {**q, "type": item.base or item.name} if (item.base or item.name) else q
    st = extract_stats(item)
    low = lambda v: int(v * 0.9)  # noqa: E731
    both, stats = [], []
    if st.get("life"):
        both.append({"id": "pseudo.pseudo_total_life", "value": {"min": low(st["life"])}})
    if (res := sum(st.get(k, 0) for k in _ELE)):
        both.append({"id": "pseudo.pseudo_total_elemental_resistance", "value": {"min": low(res)}})
    if both:
        stats.append({"type": "and", "filters": both})
    for key, name in (("spirit", "spirit"), ("move", "move"), ("proj_lvl", "atk_lvl")):
        if st.get(key) and not (key == "spirit" and item.spirit):
            if key == "proj_lvl" and not any("Attack Skills" in m.text for m in item.mods):
                continue
            stats.append({"any": name, "min": int(st[key]) if key != "spirit" else low(st[key])})
    f: dict = {"type_filters": {"filters": {"category": {"option": cat}, "rarity": {"option": "nonunique"}}}}
    if cat.startswith("weapon.") and item.is_martial and (dps := sum(bow_dps(item).values())):
        f["equipment_filters"] = {"filters": {"dps": {"min": low(dps)}}}
    return FP.expand_query({**q, "stats": stats, "filters": f})


def check(item: Item, market: Market, now: float | None = None) -> PriceResult:
    now = now if now is not None else time.time()
    rarity, cls = (item.rarity or "").lower(), (item.item_class or "").lower()
    name = item.name or item.base
    if rarity not in ("unique", "rare", "magic") and name:
        lookup = name
        if name.lower().startswith("uncut ") and "(level" not in name.lower() and (m := _GEM_LEVEL.search(item.raw)):
            lookup = f"{name} (Level {m.group(1)})"
        market.refresh()
        hit = market.find(lookup)
        if hit:
            div, hour = hit
            rates, n = market.rates(), _stack(item.raw)
            lines = [T("Stapel mit {}: zusammen {}", n, fmt_price(div * n, rates))] if n > 1 else []
            age = int((market.clock() - hour) // HOUR) - 1
            lines.append(T("Kurs der letzten Stunde im Currency Exchange") if age <= 1 else
                         T("Zuletzt vor {} Stunden getauscht", age) if age < 48 else T("Zuletzt vor {} Tagen getauscht", age // 24))
            return PriceResult("ok", "feed", f"ca. {fmt_price(div, rates)}", lines, value_div=div, checked_at=now,
                               conv=convert(div, rates), stack=n, conv_stack=convert(div * n, rates) if n > 1 else [])
        if rarity == "currency" or "gem" not in cls:
            if rarity in ("currency", "") or not CATEGORY.get(cls):
                return PriceResult("none", "feed", T("Kein Kurs"), [T("Das wurde in den letzten Tagen nicht im Currency Exchange getauscht.")],
                                   checked_at=now)
    url = FP.trade_url(link_query(item), market.league)
    if item.unidentified:
        return PriceResult("none", "link", T("Unidentifiziert"), [T("Erst identifizieren, dann nachsehen.")], url=url, checked_at=now)
    return PriceResult("none", "link", T("Preis im Trade nachsehen"),
                       [T("Der Link öffnet die Trade-Seite mit einer passenden Suche.")], url=url, checked_at=now)


# ------------------------------------------------------------------ Im Hintergrund
class PriceChecker:
    """Prüft im Hintergrund; das zuletzt angefragte Item gewinnt. Ergebnisse bleiben 10 Minuten gültig."""

    KEEP = 10 * 60
    RETRY = 60            # nach einem Fehler erst nach einer Minute von selbst nochmal

    def __init__(self, market: Market, on_change=None, enabled=lambda: True):
        self.market, self.on_change, self.enabled = market, on_change, enabled
        self.results: dict[str, PriceResult] = {}
        self.pending: str | None = None
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None

    def result(self, raw: str | None) -> dict | None:
        with self.lock:
            r = self.results.get(raw or "")
        return r.to_dict() if r else None

    def history(self, n: int = 30) -> list[dict]:
        """Die zuletzt geprüften Items, neueste zuerst (für den Reiter „Markt“)."""
        with self.lock:
            items = [(raw, r) for raw, r in self.results.items() if r.status in ("ok", "none") and r.item]
        items.sort(key=lambda x: -x[1].checked_at)
        return [{"raw": raw, **r.to_dict()} for raw, r in items[:n]]

    def request(self, raw: str | None, force: bool = False) -> None:
        if not raw or not self.enabled():
            return
        with self.lock:
            r = self.results.get(raw)
            if r is not None and not force:
                if r.status == "loading" or time.time() - r.checked_at < (self.RETRY if r.status == "error" else self.KEEP):
                    return
            self.results[raw] = PriceResult("loading", title=T("Preis wird gesucht …"), checked_at=time.time(),
                                            item=r.item if r else {})
            self.pending = raw
            if self.thread is None:
                self.thread = threading.Thread(target=self._run, name="preis-check", daemon=True)
                self.thread.start()

    def _one(self, raw: str) -> PriceResult:
        info: dict = {}
        try:
            item = parse_item(raw)
            info = {"name": item.name, "base": item.base, "rarity": item.rarity, "class": item.item_class}
            res = check(item, self.market)
        except ParseError:
            res = PriceResult("none", "", T("Kein Item"), checked_at=time.time())
        except PriceError as e:
            res = PriceResult("error", "", T("Preis nicht abrufbar"), [str(e)], checked_at=time.time())
        except Exception as e:  # noqa: BLE001 – Preis ist ein Extra, darf nie den Helfer stören
            res = PriceResult("error", "", T("Preis nicht abrufbar"), [T("Interner Fehler: {}", e)], checked_at=time.time())
        res.item = info
        return res

    def _run(self) -> None:
        while True:
            with self.lock:
                raw, self.pending = self.pending, None
                if raw is None:
                    self.thread = None        # unter der Sperre: eine neue Anfrage startet sonst keinen Thread
                    return
            res = self._one(raw)
            with self.lock:
                self.results[raw] = res
                for k in sorted(self.results, key=lambda k: self.results[k].checked_at)[:-40]:
                    self.results.pop(k, None)
            if self.on_change:
                try:
                    self.on_change()
                except Exception:  # noqa: BLE001
                    pass
