"""Tune model settings on the 2024-25 season, then test honestly on 2025-26 and 2026-27 to date.

Writes data/params.json (used by daily predictions) and web/data/backtest.json (shown in the app).
"""
import itertools
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd  # noqa: E402

from nbapred import backtest as bt, players  # noqa: E402
from nbapred.collect import ODDS_CSV, PLAYER_GAMES_CSV, load_games  # noqa: E402
from nbapred.config import CURRENT_SEASON, DATA_DIR, DEFAULT_PARAMS, WEB_DATA_DIR  # noqa: E402

TUNE = [CURRENT_SEASON - 2]
TEST = [CURRENT_SEASON - 1, CURRENT_SEASON]


def objective(p: pd.DataFrame) -> float:
    s = bt.score(p)
    return s["margin_mae"] + 0.5 * s["total_mae"]


def main() -> None:
    games = load_games()
    pg = pd.read_csv(PLAYER_GAMES_CSV)
    odds = pd.read_csv(ODDS_CSV)
    team_ids = sorted(set(games.home_id) | set(games.away_id))
    params = dict(DEFAULT_PARAMS)

    miss_cache = {}

    def miss_for(repl):
        if repl not in miss_cache:
            miss_cache[repl] = players.build(games, pg, repl)[0]
        return miss_cache[repl]

    print("stage 1: team-rating settings")
    g = bt.prepare(games, miss_for(params["injury_repl"]), params["injury_k"])
    best = None
    for hl, rg, pw in itertools.product([60, 90, 135, 200, 300], [1, 2, 4, 8], [0.4, 0.7, 1.0]):
        trial = {**params, "half_life_days": hl, "ridge": rg, "prior_season_weight": pw}
        obj = objective(bt.walk_forward(g, trial, TUNE, team_ids, step_days=3))
        if best is None or obj < best[0]:
            best = (obj, trial)
        print(f"  hl={hl} ridge={rg} prior={pw} -> {obj:.3f}")
    params = best[1]
    print("best:", {k: params[k] for k in ("half_life_days", "ridge", "prior_season_weight")})

    print("stage 2: injury settings")
    best = None
    for repl, k in itertools.product([8.0, 10.0, 12.0], [0.0, 0.2, 0.35, 0.5, 0.7]):
        trial = {**params, "injury_repl": repl, "injury_k": k}
        gk = bt.prepare(games, miss_for(repl), k)
        obj = objective(bt.walk_forward(gk, trial, TUNE, team_ids, step_days=3))
        if best is None or obj < best[0]:
            best = (obj, trial)
        print(f"  repl={repl} k={k} -> {obj:.3f}")
    params = best[1]
    print("best:", {k: params[k] for k in ("injury_repl", "injury_k")})

    print("stage 3: league scoring trend")
    gk = bt.prepare(games, miss_for(params["injury_repl"]), params["injury_k"])
    best = None
    for dhl in [0, 7, 14, 28, 45]:
        trial = {**params, "drift_half_life_days": dhl}
        obj = objective(bt.walk_forward(gk, trial, TUNE, team_ids, step_days=3))
        if best is None or obj < best[0]:
            best = (obj, trial)
        print(f"  drift_hl={dhl} -> {obj:.3f}")
    params = best[1]
    print("best:", {"drift_half_life_days": params["drift_half_life_days"]})

    print("test seasons (refit daily)...")
    g = bt.prepare(games, miss_for(params["injury_repl"]), params["injury_k"])
    preds = bt.walk_forward(g, params, TEST, team_ids, step_days=1)
    ms, ts = bt.residual_sigma(preds)
    params["margin_sigma"], params["total_sigma"] = round(ms, 2), round(ts, 2)
    # same settings without injury adjustment, to show what it adds
    g0 = bt.prepare(games, miss_for(params["injury_repl"]), 0.0)
    preds0 = bt.walk_forward(g0, {**params, "injury_k": 0.0}, TEST, team_ids, step_days=1)

    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "params": params,
              "tuned_on": "2024-25", "tested_on": "2025-26 + 2026-27 to date", "seasons": {}}
    for s in TEST:
        ps = preds[preds.season == s]
        label = f"{s-1}-{str(s)[2:]}"
        report["seasons"][label] = {**bt.market_report(ps, odds, params),
                                    "no_injury_margin_mae": round(bt.score(preds0[preds0.season == s])["margin_mae"], 2)}
    report["all"] = bt.market_report(preds, odds, params)
    report["calibration"] = bt.calibration(preds, params["margin_sigma"])

    (DATA_DIR / "params.json").write_text(json.dumps(params, indent=1), encoding="utf-8")
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (WEB_DATA_DIR / "backtest.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report["all"].items() if not k.endswith("by_edge")}, indent=1))
    print("spread:", report["all"]["spread_by_edge"])
    print("total:", report["all"]["total_by_edge"])
    print("ml:", report["all"].get("moneyline_by_edge"))


if __name__ == "__main__":
    main()
