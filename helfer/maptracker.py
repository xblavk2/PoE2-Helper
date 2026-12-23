"""Map-Tracker aus der Client.txt: Läufe, Sitzungen, Bestwerte und Handelsanfragen.

Was die Client.txt in PoE2 1.0 hergibt (geprüft an echten Mitschnitten):
- Jeder Gebietswechsel: `Generating level 79 area "MapRiverside" with seed 1234` (+ `[SCENE] Set Source [Name]`).
  Städte und Verstecke haben immer seed 1. Maps beginnen mit „Map“.
- Ein Lauf ist eine Instanz: (Gebiets-ID, Seed). Raus ins Versteck pausiert ihn, wieder rein (gleicher Seed)
  setzt ihn fort, eine neue Map beendet ihn. Unterbereiche (Abyss, Expedition …) zählen zur Map.
- Waystone-Tier = Gebietslevel − 64 (T1 = 65 … T16 = 80).
- Tod: `: Name has been slain.`, Level: `: Name (Klasse) is now level N`.
- Flüstern: `@From Name: …` – Kaufanfragen von der Trade-Seite haben einen festen Text.

Der Tracker liest nur mit und löst nie etwas im Spiel aus.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from .sprache import T

SESSION_GAP = 30 * 60        # so lange Pause = neue Sitzung
SEGMENT_MAX = 40 * 60        # länger am Stück in einer Map zählt nicht (AFK)
IDLE_GAP = 300
KEEP_RUNS = 300
KEEP_SESSIONS = 60

_SUB = re.compile(r"^(Abyss_|ExpeditionSubArea|Expedition_|.*SubArea|Breach|Ritual|Delirium|Vault_|Sanctum)", re.I)
_TOWN = re.compile(r"(_town$|^G_Endgame_Town|town)", re.I)
TRADE_RE = re.compile(r"^Hi, I(?: would|'d) like to buy your (?P<item>.+?)(?: listed for (?P<price>[\d.,]+) "
                      r"(?P<cur>\S+))? in (?P<rest>.+)$")
STASH_RE = re.compile(r'^(?P<league>.+?) \(stash tab "(?P<tab>.*?)"; position: left (?P<left>\d+), top (?P<top>\d+)\)')
WHISPER_RE = re.compile(r"\] @From (?:<[^>]*> )?(?P<name>[^:]+): (?P<msg>.+)$")


def area_kind(area: str) -> str:
    a = area or ""
    if a.lower().startswith("hideout"):
        return "hideout"
    if _TOWN.search(a):
        return "town"
    if a.startswith("Map") and not a.lower().startswith("mapdevice"):
        return "map"
    if _SUB.match(a) or a.startswith("Conquerors_"):
        return "sub"
    return "other"


def tier_for(level: int | None) -> int | None:
    if not level or level < 65:
        return None
    return level - 64


def nice_name(area: str) -> str:
    """„MapRiverside“ -> „Riverside“ (falls die [SCENE]-Zeile fehlt)."""
    a = area[3:] if area.startswith("Map") else area
    a = re.sub(r"_?(NoBoss|Boss|Unique|Uber)$", "", a)
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", a).replace("_", " ").strip() or area


@dataclass
class Run:
    area: str
    seed: int
    level: int
    started: float
    name: str = ""
    secs: float = 0.0
    deaths: int = 0
    levels: int = 0
    char: str = ""
    entered: float | None = None
    ended: float | None = None
    visits: int = 1

    @property
    def tier(self) -> int | None:
        return tier_for(self.level)

    def total(self, now: float | None = None) -> float:
        extra = 0.0
        if self.entered is not None and now is not None:
            extra = max(0.0, min(SEGMENT_MAX, now - self.entered))
        return self.secs + extra

    def to_ui(self, now: float | None = None) -> dict:
        return {"name": self.name or nice_name(self.area), "area": self.area, "tier": self.tier, "level": self.level,
                "secs": round(self.total(now)), "deaths": self.deaths, "levels": self.levels, "char": self.char,
                "started": self.started, "ended": self.ended, "inside": self.entered is not None}


@dataclass
class MapTracker:
    runs: list = field(default_factory=list)          # beendete Läufe (Run), älteste zuerst
    cur: Run | None = None
    session_start: float | None = None
    session_active: float = 0.0
    session_levels: int = 0
    session_deaths: int = 0
    sessions: list = field(default_factory=list)      # Zusammenfassungen früherer Sitzungen
    last_ts: float | None = None
    trades: list = field(default_factory=list)        # Kaufanfragen (neueste zuletzt)
    _name_wait: bool = False

    # ---- Zeit
    def tick(self, ts: float) -> None:
        if self.last_ts is not None:
            gap = ts - self.last_ts
            if gap > SESSION_GAP:
                self._end_session(self.last_ts)
            elif 0 < gap <= IDLE_GAP:
                self.session_active += gap
        if self.session_start is None:
            self.session_start = ts
        self.last_ts = ts

    def log_opened(self, ts: float | None) -> None:
        """Spiel neu gestartet: laufende Map abschließen (die Instanz gibt es danach nicht mehr)."""
        if self.cur is not None:
            self._finish(self.last_ts or ts or 0.0)

    def _end_session(self, ts: float) -> None:
        if self.cur is not None:
            self._finish(ts)
        if self.session_start is not None:
            mine = [r for r in self.runs if r.started >= self.session_start]
            if mine or self.session_active > 120:
                self.sessions.append({"start": self.session_start, "end": ts, "maps": len(mine),
                                      "map_secs": round(sum(r.secs for r in mine)), "deaths": self.session_deaths,
                                      "levels": self.session_levels, "active": round(self.session_active)})
                del self.sessions[:-KEEP_SESSIONS]
        self.session_start = None
        self.session_active = 0.0
        self.session_levels = self.session_deaths = 0

    # ---- Ereignisse
    def area(self, ts: float, area: str, seed: int, level: int, char: str = "") -> None:
        kind = area_kind(area)
        cur = self.cur
        if kind == "map":
            if cur is not None and cur.area == area and cur.seed == seed:
                if cur.entered is None:
                    cur.entered = ts
                    cur.visits += 1
                return
            if cur is not None:
                self._finish(ts)
            self.cur = Run(area=area, seed=seed, level=level, started=ts, char=char or "", entered=ts)
            self._name_wait = True
            return
        if kind == "sub":
            if cur is not None and cur.entered is None:
                cur.entered = ts
            return
        if cur is not None and cur.entered is not None:        # Versteck, Stadt oder Kampagne: Pause
            cur.secs += max(0.0, min(SEGMENT_MAX, ts - cur.entered))
            cur.entered = None
        if kind == "other" and cur is not None:
            self._finish(ts)
        self._name_wait = False

    def scene(self, name: str) -> None:
        if self._name_wait and self.cur is not None and not self.cur.name:
            self.cur.name = name
        self._name_wait = False

    def death(self) -> None:
        self.session_deaths += 1
        if self.cur is not None and self.cur.entered is not None:
            self.cur.deaths += 1

    def level_up(self) -> None:
        self.session_levels += 1
        if self.cur is not None and self.cur.entered is not None:
            self.cur.levels += 1

    def whisper(self, ts: float, name: str, msg: str) -> bool:
        m = TRADE_RE.match(msg.strip())
        if not m:
            return False
        d = m.groupdict()
        rest = d["rest"]
        sm = STASH_RE.match(rest)
        league = sm.group("league") if sm else re.split(r"[.(]", rest, 1)[0]
        self.trades.append({"ts": ts, "buyer": name.strip(), "item": d["item"], "price": d.get("price"),
                            "currency": (d.get("cur") or "").strip(), "league": league.strip(),
                            "tab": sm.group("tab") if sm else None, "left": sm.group("left") if sm else None,
                            "top": sm.group("top") if sm else None})
        del self.trades[:-15]
        return True

    def _finish(self, ts: float) -> None:
        cur = self.cur
        if cur is None:
            return
        if cur.entered is not None:
            cur.secs += max(0.0, min(SEGMENT_MAX, ts - cur.entered))
            cur.entered = None
        cur.ended = ts
        if cur.secs >= 20:                       # kurz rein und raus zählt nicht als Lauf
            self.runs.append(cur)
            del self.runs[:-KEEP_RUNS]
        self.cur = None

    # ---- Auswertung
    def session(self, now: float) -> dict:
        start = self.session_start
        mine = [r for r in self.runs if start is not None and r.started >= start]
        done_secs = [r.secs for r in mine if r.secs > 0]
        count = len(mine) + (1 if self.cur is not None else 0)
        active_h = max(self.session_active, 1.0) / 3600
        return {"start": start, "maps": count, "finished": len(mine),
                "avg_secs": round(sum(done_secs) / len(done_secs)) if done_secs else None,
                "map_secs": round(sum(done_secs) + (self.cur.total(now) if self.cur else 0)),
                "deaths": self.session_deaths, "levels": self.session_levels,
                "active": round(self.session_active),
                "per_hour": round(len(mine) / active_h, 1) if self.session_active >= 600 and mine else None}

    def records(self, level: int | None = None) -> list[dict]:
        """Bestwerte und Meilensteine – nur aus echten Läufen, ohne Druck: nichts verfällt."""
        runs = [r for r in self.runs if r.secs >= 60]
        out: list[dict] = []
        every = self.runs + ([self.cur] if self.cur is not None else [])
        hi = [r for r in every if r.tier]
        if hi:
            best = max(hi, key=lambda r: (r.tier or 0, -r.started))
            out.append({"name": T("Höchstes Tier: T{}", best.tier), "detail": best.name or nice_name(best.area),
                        "when": best.started, "got": True})
        for t in (15, 16):
            got = next((r for r in every if (r.tier or 0) >= t), None)
            out.append({"name": T("Erste T{}-Map", t), "detail": (got.name or nice_name(got.area)) if got else
                        T("noch nicht"), "when": got.started if got else None, "got": bool(got)})
        if runs:
            fast = min(runs, key=lambda r: r.secs)
            out.append({"name": T("Schnellste Map: {}", _mmss(fast.secs)), "detail": fast.name or nice_name(fast.area),
                        "when": fast.started, "got": True})
        best_streak = streak = 0
        for r in self.runs:
            streak = streak + 1 if r.deaths == 0 else 0
            best_streak = max(best_streak, streak)
        if self.runs:
            out.append({"name": T("Längste Serie ohne Tod: {} Maps", best_streak),
                        "detail": T("gerade: {}", streak), "when": None, "got": best_streak > 0})
        sess = list(self.sessions)
        if self.session_start is not None:
            sess.append({"maps": len([r for r in self.runs if r.started >= self.session_start]),
                         "start": self.session_start})
        if sess:
            top = max(sess, key=lambda s: s.get("maps", 0))
            if top.get("maps"):
                out.append({"name": T("Meiste Maps an einem Abend: {}", top['maps']), "detail": "",
                            "when": top.get("start"), "got": True})
        total = len(self.runs)
        for goal in (100, 250, 500):
            if total < goal:
                out.append({"name": T("{} Maps gelaufen", goal), "detail": T("{} von {}", total, goal), "when": None,
                            "got": False, "progress": total / goal})
                break
        else:
            out.append({"name": T("{} Maps gelaufen", total), "detail": "", "when": None, "got": True})
        if level:
            for goal in (85, 90, 95, 100):
                if level < goal:
                    out.append({"name": f"Level {goal}", "detail": T("jetzt {}", level), "when": None, "got": False})
                    break
        return out

    def to_ui(self, now: float, level: int | None = None, n: int = 25) -> dict:
        runs = [r.to_ui(now) for r in self.runs[-n:]][::-1]
        return {"cur": self.cur.to_ui(now) if self.cur else None, "runs": runs, "session": self.session(now),
                "sessions": self.sessions[-10:][::-1], "records": self.records(level), "total": len(self.runs),
                "trades": self.trades[-10:][::-1]}

    # ---- Speichern
    def to_dict(self) -> dict:
        return {"runs": [asdict(r) for r in self.runs], "cur": asdict(self.cur) if self.cur else None,
                "session_start": self.session_start, "session_active": self.session_active,
                "session_levels": self.session_levels, "session_deaths": self.session_deaths,
                "sessions": self.sessions, "last_ts": self.last_ts, "trades": self.trades}

    @classmethod
    def from_dict(cls, d: dict | None) -> "MapTracker":
        d = d or {}
        mt = cls()
        try:
            mt.runs = [Run(**r) for r in d.get("runs") or []]
            mt.cur = Run(**d["cur"]) if d.get("cur") else None
        except TypeError:
            mt.runs, mt.cur = [], None
        mt.session_start = d.get("session_start")
        mt.session_active = float(d.get("session_active") or 0.0)
        mt.session_levels = int(d.get("session_levels") or 0)
        mt.session_deaths = int(d.get("session_deaths") or 0)
        mt.sessions = list(d.get("sessions") or [])
        mt.last_ts = d.get("last_ts")
        mt.trades = list(d.get("trades") or [])
        return mt


def _mmss(secs: float) -> str:
    s = int(round(secs))
    return f"{s // 60}:{s % 60:02d}"
