"""Player impact values and "who was missing" offsets.

Each player's value = (GameScore per 36 min - replacement level) x minutes share, in points of margin.
We walk through every game in date order so a game's absences only use information from before it.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

import pandas as pd

ALPHA = 0.12          # EWMA weight of the newest appearance (~last 15 games)
RECENT = 10           # appearance share is measured over the team's last 10 games
MIN_MPG = 12.0        # below this a player is not a rotation regular
MIN_SHARE = 0.3       # must have played in 30% of recent team games to count as "expected"
OFF_SHARE = 0.6       # share of a missing player's value that hits his own team's scoring (rest: defense)


@dataclass
class PState:
    gmsc: float = 0.0
    mins: float = 0.0
    apps: int = 0
    team: int | None = None
    joined_idx: int = 0  # index into the team's game list when he joined


@dataclass
class Tracker:
    repl: float
    players: dict[int, PState] = field(default_factory=dict)
    team_games: dict[int, list[int]] = field(default_factory=lambda: defaultdict(list))
    team_apps: dict[int, dict[int, deque]] = field(default_factory=lambda: defaultdict(dict))
    # event_id -> {"home": [(player_id, raw_value)], "away": [...]}: regulars who sat out that game
    missing: dict[int, dict[str, list[tuple[int, float]]]] = field(default_factory=dict)

    def gs36(self, p: PState) -> float:
        return 36.0 * p.gmsc / p.mins if p.mins > 1 else 0.0

    def raw_value(self, p: PState) -> float:
        """Value with k=1 (scale by injury_k later)."""
        return max(0.0, self.gs36(p) - self.repl) * p.mins / 48.0

    def share(self, pid: int, team: int) -> float:
        p = self.players[pid]
        games = self.team_games[team]
        n_since = len(games) - p.joined_idx
        window = min(RECENT, n_since)
        if window <= 0:
            return 0.0
        recent = set(games[-window:])
        apps = self.team_apps[team].get(pid, deque())
        return sum(1 for e in apps if e in recent) / window

    def regulars(self, team: int) -> list[tuple[int, float, float]]:
        """(player_id, raw_value, appearance_share) for players currently expected in the rotation."""
        out = []
        for pid in self.team_apps[team]:
            p = self.players.get(pid)
            if p is None or p.team != team or p.apps < 3 or p.mins < MIN_MPG:
                continue
            sh = self.share(pid, team)
            if sh >= MIN_SHARE:
                out.append((pid, self.raw_value(p), sh))
        return out

    def record(self, event_id: int, team: int, rows: pd.DataFrame) -> None:
        self.team_games[team].append(event_id)
        for r in rows.itertuples():
            if not r.played or r.min <= 0:
                continue
            p = self.players.setdefault(r.athlete_id, PState())
            if p.team != team:
                p.team = team
                p.joined_idx = len(self.team_games[team]) - 1
            if p.apps == 0:
                p.gmsc, p.mins = r.gmsc, r.min
            else:
                p.gmsc = (1 - ALPHA) * p.gmsc + ALPHA * r.gmsc
                p.mins = (1 - ALPHA) * p.mins + ALPHA * r.min
            p.apps += 1
            dq = self.team_apps[team].setdefault(r.athlete_id, deque(maxlen=40))
            dq.append(event_id)


def build(games: pd.DataFrame, player_games: pd.DataFrame, repl: float) -> tuple[pd.DataFrame, Tracker]:
    """Return per-game raw missing value for each side (k=1), plus the tracker state as of today."""
    tr = Tracker(repl=repl)
    pg = player_games.groupby("event_id")
    have_box = set(player_games["event_id"].unique())
    out = []
    for g in games[games["final"]].sort_values("date").itertuples():
        miss = {"home": 0.0, "away": 0.0}
        if g.event_id in have_box:
            box = pg.get_group(g.event_id)
            sat = {}
            for side, tid in (("home", g.home_id), ("away", g.away_id)):
                played = set(box[(box.team_id == tid) & box.played]["athlete_id"])
                sat[side] = [(pid, v) for pid, v, _ in tr.regulars(tid) if pid not in played]
                miss[side] = sum(v for _, v in sat[side])
            tr.missing[g.event_id] = sat
            for tid in (g.home_id, g.away_id):
                tr.record(g.event_id, tid, box[box.team_id == tid])
        out.append({"event_id": g.event_id, "miss_home": miss["home"], "miss_away": miss["away"]})
    return pd.DataFrame(out), tr
