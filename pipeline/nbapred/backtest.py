"""Walk-forward backtest: for each game day, fit only on earlier games, predict, then score.

Market comparison uses ESPN's closing lines (US books), which are the toughest benchmark available for free.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .model import add_rest, fit, norm_cdf

STANDARD_PRICE = 1.91  # typical decimal price for line / total bets (-110)


def prepare(games: pd.DataFrame, miss: pd.DataFrame, k: float) -> pd.DataFrame:
    g = add_rest(games)
    g = g.merge(miss, on="event_id", how="left")
    g[["miss_home", "miss_away"]] = g[["miss_home", "miss_away"]].fillna(0.0) * k
    return g


def walk_forward(g: pd.DataFrame, params: dict, seasons: list[int] | None, team_ids: list[int], step_days: int = 1,
                 start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Predict every final game in `seasons` (or all seasons if None) whose tip-off is in [start, end),
    refitting ratings every `step_days` using only games played before each day."""
    target = g[g["final"]]
    if seasons is not None:
        target = target[target["season"].isin(seasons)]
    if start is not None:
        target = target[target["date"] >= start]
    if end is not None:
        target = target[target["date"] < end]
    target = target.copy()
    days = sorted(target["game_day"].unique())
    out = []
    ratings = None
    last_fit_day = None
    for d in days:
        day_games = target[target["game_day"] == d]
        as_of = day_games["date"].min() - pd.Timedelta(minutes=1)
        season = int(day_games["season"].iloc[0])
        if ratings is None or last_fit_day is None or (pd.Timestamp(d) - pd.Timestamp(last_fit_day)).days >= step_days:
            ratings = fit(g, as_of, params, team_ids, season)
            last_fit_day = d
        for r in day_games.itertuples():
            hp, ap = ratings.predict_pts(r.home_id, r.away_id, bool(r.neutral), r.rest_home, r.rest_away,
                                         r.miss_home, r.miss_away, playoff=r.season_type == 3)
            out.append({"event_id": r.event_id, "season": r.season, "game_day": d, "home_id": r.home_id, "away_id": r.away_id,
                        "pred_margin": hp - ap, "pred_total": hp + ap,
                        "margin": r.home_score - r.away_score, "total": r.home_score + r.away_score})
    return pd.DataFrame(out)


def score(preds: pd.DataFrame) -> dict:
    return {"margin_mae": float((preds.pred_margin - preds.margin).abs().mean()),
            "total_mae": float((preds.pred_total - preds.total).abs().mean())}


def _record(wins: int, losses: int, pushes: int, price: float = STANDARD_PRICE) -> dict:
    n = wins + losses
    profit = wins * (price - 1) - losses
    return {"bets": n + pushes, "wins": wins, "losses": losses, "pushes": pushes,
            "win_pct": round(wins / n, 4) if n else None,
            "roi": round(profit / (n + pushes), 4) if n + pushes else None}


def market_report(preds: pd.DataFrame, odds: pd.DataFrame, params: dict) -> dict:
    df = preds.merge(odds, on="event_id", how="inner")
    df = df.dropna(subset=["home_spread", "total_y" if "total_y" in df.columns else "total"])
    df = df.rename(columns={"total_x": "total", "total_y": "mkt_total"}) if "total_y" in df.columns else df
    df["mkt_margin"] = -df["home_spread"]
    rep: dict = {"games": int(len(df))}
    rep["model_margin_mae"] = round(float((df.pred_margin - df.margin).abs().mean()), 2)
    rep["market_margin_mae"] = round(float((df.mkt_margin - df.margin).abs().mean()), 2)
    rep["model_total_mae"] = round(float((df.pred_total - df.total).abs().mean()), 2)
    rep["market_total_mae"] = round(float((df.mkt_total - df.total).abs().mean()), 2)
    rep["model_winner_acc"] = round(float(((df.pred_margin > 0) == (df.margin > 0)).mean()), 4)
    rep["market_winner_acc"] = round(float(((df.mkt_margin > 0) == (df.margin > 0)).mean()), 4)

    # log loss of win probability
    p = df.pred_margin.apply(lambda m: norm_cdf(m / params["margin_sigma"])).clip(0.01, 0.99)
    y = (df.margin > 0).astype(float)
    rep["model_logloss"] = round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 4)

    spread_rows, total_rows = [], []
    for thr in (0, 1, 2, 3, 4, 5, 6):
        diff = df.pred_margin - df.mkt_margin
        pick = df[diff.abs() >= max(thr, 0.5)]
        res = np.sign(pick.pred_margin - pick.mkt_margin) * (pick.margin - pick.mkt_margin)
        spread_rows.append({"min_edge": thr, **_record(int((res > 0).sum()), int((res < 0).sum()), int((res == 0).sum()))})
        tdiff = df.pred_total - df.mkt_total
        tpick = df[tdiff.abs() >= max(thr, 0.5)]
        tres = np.sign(tpick.pred_total - tpick.mkt_total) * (tpick.total - tpick.mkt_total)
        total_rows.append({"min_edge": thr, **_record(int((tres > 0).sum()), int((tres < 0).sum()), int((tres == 0).sum()))})
    rep["spread_by_edge"] = spread_rows
    rep["total_by_edge"] = total_rows

    # moneyline: bet when model prob beats no-vig market prob by 5%+
    ml = df.dropna(subset=["ml_home_dec", "ml_away_dec"]).copy()
    if len(ml):
        ih, ia = 1 / ml.ml_home_dec, 1 / ml.ml_away_dec
        ml["mkt_p"] = ih / (ih + ia)
        ml["p"] = ml.pred_margin.apply(lambda m: norm_cdf(m / params["margin_sigma"]))
        ml_rows = []
        for thr in (0.03, 0.05, 0.08):
            bets = profit = wins = 0
            for r in ml.itertuples():
                if r.p - r.mkt_p >= thr:
                    bets += 1; won = r.margin > 0; wins += won; profit += (r.ml_home_dec - 1) if won else -1
                elif r.mkt_p - r.p >= thr:
                    bets += 1; won = r.margin < 0; wins += won; profit += (r.ml_away_dec - 1) if won else -1
            ml_rows.append({"min_edge": thr, "bets": bets, "wins": wins,
                            "win_pct": round(wins / bets, 4) if bets else None,
                            "roi": round(profit / bets, 4) if bets else None})
        rep["moneyline_by_edge"] = ml_rows
    rep["bands"] = bands(df, ml if len(ml) else None)
    return rep


def bands(df: pd.DataFrame, ml: pd.DataFrame | None) -> dict:
    """Records for three groups, matching the site's marks: every lean, ✓ only (gap at least the threshold but
    below the star level) and ★ only (big gap). Line and total use a standard 1.91 price; winner uses real prices."""
    from .config import EDGE_ML_PROB, EDGE_SPREAD_PTS, EDGE_TOTAL_PTS
    out: dict = {}
    for kind, pred, mkt, actual, thr, strong in (
            ("spread", df.pred_margin, df.mkt_margin, df.margin, EDGE_SPREAD_PTS, 1.5 * EDGE_SPREAD_PTS),
            ("total", df.pred_total, df.mkt_total, df.total, EDGE_TOTAL_PTS, 1.5 * EDGE_TOTAL_PTS)):
        gap = (pred - mkt).abs()
        res = np.sign(pred - mkt) * (actual - mkt)
        groups = {"all": gap > 0, "check": (gap >= thr) & (gap < strong), "star": gap >= strong}
        out[kind] = {g: _record(int(((res > 0) & sel).sum()), int(((res < 0) & sel).sum()), int(((res == 0) & sel).sum()))
                     for g, sel in groups.items()}
    if ml is not None:
        gap = ml["p"] - ml["mkt_p"]
        won = np.where(gap > 0, ml.margin > 0, ml.margin < 0)
        price = np.where(gap > 0, ml.ml_home_dec, ml.ml_away_dec)
        profit = np.where(won, price - 1, -1.0)
        a = gap.abs()
        groups = {"all": a > 0, "check": (a >= EDGE_ML_PROB) & (a < 1.6 * EDGE_ML_PROB), "star": a >= 1.6 * EDGE_ML_PROB}
        out["ml"] = {}
        for g, sel in groups.items():
            n = int(sel.sum())
            w = int(won[sel.to_numpy()].sum())
            out["ml"][g] = {"bets": n, "wins": w, "losses": n - w, "pushes": 0,
                            "win_pct": round(w / n, 4) if n else None,
                            "roi": round(float(profit[sel.to_numpy()].sum()) / n, 4) if n else None}
    return out


def calibration(preds: pd.DataFrame, sigma: float) -> list[dict]:
    p = preds.pred_margin.apply(lambda m: norm_cdf(m / sigma))
    y = (preds.margin > 0).astype(float)
    bins = np.clip((p * 10).astype(int), 0, 9)
    out = []
    for b in range(10):
        sel = bins == b
        if sel.sum() >= 10:
            out.append({"bucket": f"{b*10}-{b*10+10}%", "games": int(sel.sum()),
                        "predicted": round(float(p[sel].mean()), 3), "actual": round(float(y[sel].mean()), 3)})
    return out


def residual_sigma(preds: pd.DataFrame) -> tuple[float, float]:
    return (float((preds.margin - preds.pred_margin).std()), float((preds.total - preds.pred_total).std()))


def safe(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x
