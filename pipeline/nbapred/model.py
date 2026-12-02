"""Team offense/defense ratings fitted on points scored (weighted ridge regression).

home_pts = mu + hca + O[home] - D[away] + rest effects - missing-player offsets
away_pts = mu       + O[away] - D[home] + rest effects - missing-player offsets

Spread, total and win probability all come from these two numbers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .players import OFF_SHARE

N_FIXED = 6  # mu, hca, b2b_off, b2b_def, rest_adv, playoff


def add_rest(games: pd.DataFrame) -> pd.DataFrame:
    """Back-to-back flags from the schedule (works for future games too)."""
    g = games.sort_values("date").copy()
    long = pd.concat([
        g[["event_id", "game_day", "home_id"]].rename(columns={"home_id": "team"}).assign(side="home"),
        g[["event_id", "game_day", "away_id"]].rename(columns={"away_id": "team"}).assign(side="away"),
    ]).sort_values(["team", "game_day"])
    long["prev"] = long.groupby("team")["game_day"].shift(1)
    long["rest"] = (pd.to_datetime(long["game_day"]) - pd.to_datetime(long["prev"])).dt.days - 1
    long["rest"] = long["rest"].fillna(3).clip(0, 3)
    piv = long.pivot_table(index="event_id", columns="side", values="rest", aggfunc="first")
    g = g.drop(columns=[c for c in ("rest_home", "rest_away") if c in g.columns])
    g = g.merge(piv.rename(columns={"home": "rest_home", "away": "rest_away"}), left_on="event_id", right_index=True, how="left")
    g[["rest_home", "rest_away"]] = g[["rest_home", "rest_away"]].fillna(3)
    return g


@dataclass
class Ratings:
    team_ids: list[int]
    coef: np.ndarray
    as_of: pd.Timestamp
    drift: float = 0.0  # recent league-wide scoring vs the ratings (pts per team)

    @property
    def idx(self) -> dict[int, int]:
        return {t: i for i, t in enumerate(self.team_ids)}

    def fixed(self) -> dict[str, float]:
        mu, hca, b2b_off, b2b_def, rest_adv, playoff = self.coef[:N_FIXED]
        return {"mu": mu + self.drift, "hca": hca, "b2b_off": b2b_off, "b2b_def": b2b_def, "rest_adv": rest_adv,
                "playoff": playoff, "drift": self.drift}

    def off(self, t: int) -> float:
        return float(self.coef[N_FIXED + self.idx[t]])

    def deff(self, t: int) -> float:
        n = len(self.team_ids)
        return float(self.coef[N_FIXED + n + self.idx[t]])

    def predict_pts(self, home: int, away: int, neutral: bool, rest_home: float, rest_away: float,
                    miss_home: float = 0.0, miss_away: float = 0.0, playoff: bool = False) -> tuple[float, float]:
        f = self.fixed()
        if playoff:
            f["mu"] += f["playoff"]
        b2b_h, b2b_a = float(rest_home == 0), float(rest_away == 0)
        adv = np.clip(rest_home - rest_away, -2, 2)
        hp = (f["mu"] + (0 if neutral else f["hca"]) + self.off(home) - self.deff(away)
              + f["b2b_off"] * b2b_h + f["b2b_def"] * b2b_a + f["rest_adv"] * adv / 2
              - OFF_SHARE * miss_home + (1 - OFF_SHARE) * miss_away)
        ap = (f["mu"] + self.off(away) - self.deff(home)
              + f["b2b_off"] * b2b_a + f["b2b_def"] * b2b_h - f["rest_adv"] * adv / 2
              - OFF_SHARE * miss_away + (1 - OFF_SHARE) * miss_home)
        return float(hp), float(ap)


def fit(games: pd.DataFrame, as_of: pd.Timestamp, params: dict, team_ids: list[int],
        target_season: int, max_age_days: int = 500) -> Ratings:
    """Fit on final games strictly before `as_of`. games must have rest_* and miss_* columns (miss already x k)."""
    g = games[games["final"] & (games["date"] < as_of)]
    age = (as_of - g["date"]).dt.total_seconds() / 86400
    g = g[age <= max_age_days]
    age = age[age <= max_age_days].to_numpy()
    n = len(team_ids)
    idx = {t: i for i, t in enumerate(team_ids)}
    w = 0.5 ** (age / params["half_life_days"])
    w = w * np.where(g["season"].to_numpy() < target_season, params["prior_season_weight"], 1.0)

    m = len(g)
    p = N_FIXED + 2 * n
    X = np.zeros((2 * m, p))
    y = np.zeros(2 * m)
    hi = g["home_id"].map(idx).to_numpy()
    ai = g["away_id"].map(idx).to_numpy()
    neutral = g["neutral"].astype(bool).to_numpy()
    rh, ra = g["rest_home"].to_numpy(), g["rest_away"].to_numpy()
    b2bh, b2ba = (rh == 0).astype(float), (ra == 0).astype(float)
    adv = np.clip(rh - ra, -2, 2) / 2
    mh, ma = g["miss_home"].to_numpy(), g["miss_away"].to_numpy()
    po = (g["season_type"].to_numpy() == 3).astype(float)
    r = np.arange(m)
    # home rows
    X[r, 0] = 1; X[r, 1] = ~neutral; X[r, 2] = b2bh; X[r, 3] = b2ba; X[r, 4] = adv; X[r, 5] = po
    X[r, N_FIXED + hi] = 1; X[r, N_FIXED + n + ai] = -1
    y[r] = g["home_score"].to_numpy() + OFF_SHARE * mh - (1 - OFF_SHARE) * ma
    # away rows
    r2 = r + m
    X[r2, 0] = 1; X[r2, 2] = b2ba; X[r2, 3] = b2bh; X[r2, 4] = -adv; X[r2, 5] = po
    X[r2, N_FIXED + ai] = 1; X[r2, N_FIXED + n + hi] = -1
    y[r2] = g["away_score"].to_numpy() + OFF_SHARE * ma - (1 - OFF_SHARE) * mh

    W = np.concatenate([w, w])
    XtW = X.T * W
    A = XtW @ X
    reg = np.full(p, params["ridge"])
    reg[:N_FIXED] = 1e-6
    A[np.diag_indices(p)] += reg
    coef = np.linalg.solve(A, XtW @ y)

    # League scoring drifts within a season (rule emphasis, pace, fatigue). Track it with a much
    # shorter memory than the team ratings: weighted mean residual of recent games.
    drift = 0.0
    dhl = params.get("drift_half_life_days") or 0
    if dhl > 0:
        resid = y - X @ coef
        a2 = np.concatenate([age, age])
        wd = 0.5 ** (a2 / dhl) * (a2 < 4 * dhl)
        if wd.sum() > 5:
            drift = float((wd * resid).sum() / (wd.sum() + params.get("drift_shrink", 4.0)))
    return Ratings(team_ids=team_ids, coef=coef, as_of=as_of, drift=drift)


def norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))
