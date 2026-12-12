"""Self-correction from the model's own past misses.

After every game the model compares what it predicted with what happened. If its recent predictions lean
one way on average (for example totals too high, or home teams over-rated), new predictions are shifted
back by that average, shrunk toward zero while there are few games to go on:

    correction = average(actual - predicted over the last WINDOW games) x n / (n + SHRINK)

Misses are measured against the raw model numbers (before any correction), so the correction does not feed
on itself. The weekly backtest tests this the same way, using only earlier games, and switches each part
(margin, total) off if it made predictions worse.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW = 200
SHRINK = 100


def state(resid_margin: list[float], resid_total: list[float]) -> dict:
    rm, rt = np.asarray(resid_margin[-WINDOW:], float), np.asarray(resid_total[-WINDOW:], float)
    n = len(rm)
    if n == 0:
        return {"n": 0, "margin_bias": 0.0, "total_bias": 0.0, "margin_corr": 0.0, "total_corr": 0.0}
    k = n / (n + SHRINK)
    mb, tb = float(rm.mean()), float(rt.mean())
    return {"n": n, "margin_bias": round(mb, 2), "total_bias": round(tb, 2),
            "margin_corr": round(mb * k, 2), "total_corr": round(tb * k, 2)}


def apply_sequential(preds: pd.DataFrame) -> pd.DataFrame:
    """Backtest version: each day's correction uses only games from earlier days."""
    df = preds.sort_values("game_day").reset_index(drop=True).copy()
    rm = (df.margin - df.pred_margin).tolist()
    rt = (df.total - df.pred_total).tolist()
    corr_m = np.zeros(len(df))
    corr_t = np.zeros(len(df))
    days = df["game_day"].to_numpy()
    start = 0
    for i in range(len(df)):
        if i > 0 and days[i] != days[i - 1]:
            start = i
        s = state(rm[:start], rt[:start])
        corr_m[i], corr_t[i] = s["margin_corr"], s["total_corr"]
    df["corr_margin"], df["corr_total"] = corr_m, corr_t
    return df
