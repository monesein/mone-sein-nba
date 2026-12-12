"""Weekly re-tune: fit the model settings to the most recent 12 months of games.

The live model's settings (data/params.json) are tuned on the 12 months of games before today.

The backtest shown in the app (web/data/backtest.json) copies that routine honestly: for every month of
last season and this season, settings are tuned only on the 12 months before that month, then used to
predict that month's games (ratings refit daily, using only earlier games). No game is ever predicted by
settings that saw it.
"""
import itertools
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd  # noqa: E402

from nbapred import backtest as bt, players, selfcheck  # noqa: E402
from nbapred.collect import ODDS_CSV, PLAYER_GAMES_CSV, load_games  # noqa: E402
from nbapred.config import CURRENT_SEASON, DATA_DIR, DEFAULT_PARAMS, WEB_DATA_DIR  # noqa: E402

TUNE_DAYS = 365                                  # tune on the last 12 months of games
TEST = [CURRENT_SEASON - 1, CURRENT_SEASON]      # seasons shown in the app's backtest
MIN_TUNE_GAMES = 300                             # below this, keep the previous settings
TUNED_KEYS = ("half_life_days", "ridge", "prior_season_weight", "injury_repl", "injury_k", "drift_half_life_days")


def season_label(s: int) -> str:
    return f"{s - 1}-{str(s)[2:]}"


def objective(p: pd.DataFrame) -> float:
    s = bt.score(p)
    return s["margin_mae"] + 0.5 * s["total_mae"]


class Tuner:
    def __init__(self, games: pd.DataFrame, pg: pd.DataFrame, team_ids: list[int]):
        self.games, self.pg, self.team_ids = games, pg, team_ids
        self._miss: dict = {}
        self._prep: dict = {}

    def prepared(self, repl: float, k: float) -> pd.DataFrame:
        if repl not in self._miss:
            self._miss[repl] = players.build(self.games, self.pg, repl)[0]
        if (repl, k) not in self._prep:
            self._prep[(repl, k)] = bt.prepare(self.games, self._miss[repl], k)
        return self._prep[(repl, k)]

    def tune(self, end: pd.Timestamp, base: dict) -> dict | None:
        """Grid-search settings on final games in the TUNE_DAYS before `end`. None if too few games."""
        start = end - pd.Timedelta(days=TUNE_DAYS)
        n = int((self.games["final"] & (self.games["date"] >= start) & (self.games["date"] < end)).sum())
        if n < MIN_TUNE_GAMES:
            return None

        def run(p: dict) -> float:
            g = self.prepared(p["injury_repl"], p["injury_k"])
            return objective(bt.walk_forward(g, p, None, self.team_ids, step_days=3, start=start, end=end))

        def search(params: dict, grid: dict) -> dict:
            best = None
            for combo in itertools.product(*grid.values()):
                trial = {**params, **dict(zip(grid.keys(), combo))}
                obj = run(trial)
                if best is None or obj < best[0]:
                    best = (obj, trial)
            return best[1]

        p = dict(base)
        p = search(p, {"half_life_days": [60, 90, 135, 200, 300], "ridge": [1, 2, 4, 8], "prior_season_weight": [0.4, 0.7, 1.0]})
        p = search(p, {"injury_repl": [8.0, 10.0, 12.0], "injury_k": [0.0, 0.2, 0.35, 0.5, 0.7]})
        p = search(p, {"drift_half_life_days": [0, 7, 14, 28, 45]})
        return p


def main() -> None:
    t0 = time.time()
    games = load_games()
    pg = pd.read_csv(PLAYER_GAMES_CSV)
    odds = pd.read_csv(ODDS_CSV)
    team_ids = sorted(set(games.home_id) | set(games.away_id))
    tuner = Tuner(games, pg, team_ids)
    params_file = DATA_DIR / "params.json"
    previous = {**DEFAULT_PARAMS, **(json.loads(params_file.read_text()) if params_file.exists() else {})}

    # ---- honest backtest: re-tune at the start of every month, predict that month
    test = games[games["final"] & games["season"].isin(TEST)]
    months = sorted(test["date"].dt.tz_convert("UTC").dt.tz_localize(None).dt.to_period("M").unique())
    preds, preds0, monthly = [], [], []
    for m in months:
        start = pd.Timestamp(m.start_time, tz="UTC")
        end = pd.Timestamp((m + 1).start_time, tz="UTC")
        p = tuner.tune(start, previous) or previous
        g = tuner.prepared(p["injury_repl"], p["injury_k"])
        preds.append(bt.walk_forward(g, p, TEST, team_ids, step_days=1, start=start, end=end))
        # same settings without the injury adjustment, to show what it adds
        g0 = tuner.prepared(p["injury_repl"], 0.0)
        preds0.append(bt.walk_forward(g0, {**p, "injury_k": 0.0}, TEST, team_ids, step_days=1, start=start, end=end))
        monthly.append({"month": str(m), "games": len(preds[-1]), **{k: p[k] for k in TUNED_KEYS}})
        print(f"  {m}: {len(preds[-1])} games  " + " ".join(f"{k}={p[k]}" for k in TUNED_KEYS), flush=True)
    preds = pd.concat(preds, ignore_index=True)
    preds0 = pd.concat(preds0, ignore_index=True)

    # ---- self-correction from its own misses: test it day by day using only earlier games
    sc = selfcheck.apply_sequential(preds)
    raw = bt.score(sc)
    mae_m = float((sc.pred_margin + sc.corr_margin - sc.margin).abs().mean())
    mae_t = float((sc.pred_total + sc.corr_total - sc.total).abs().mean())
    use_m, use_t = mae_m <= raw["margin_mae"], mae_t <= raw["total_mae"]
    self_report = {"margin_mae_without": round(raw["margin_mae"], 3), "margin_mae_with": round(mae_m, 3),
                   "total_mae_without": round(raw["total_mae"], 3), "total_mae_with": round(mae_t, 3),
                   "margin_on": bool(use_m), "total_on": bool(use_t),
                   "window": selfcheck.WINDOW, "shrink": selfcheck.SHRINK}
    print("self-correction:", self_report)
    if use_m:
        sc["pred_margin"] = sc.pred_margin + sc.corr_margin
    if use_t:
        sc["pred_total"] = sc.pred_total + sc.corr_total
    preds = sc.drop(columns=["corr_margin", "corr_total"])
    ms, ts = bt.residual_sigma(preds)

    # ---- live settings: tuned on the 12 months before now
    now = pd.Timestamp(datetime.now(timezone.utc))
    params = tuner.tune(now, previous) or previous
    params["margin_sigma"], params["total_sigma"] = round(ms, 2), round(ts, 2)
    params["self_correct_margin"], params["self_correct_total"] = bool(use_m), bool(use_t)
    print("live settings:", {k: params[k] for k in TUNED_KEYS})

    report = {"generated_at": now.isoformat(), "params": params,
              "tuned_on": "the 12 months of games before each month (re-tuned monthly)",
              "tested_on": " + ".join(season_label(s) + (" to date" if s == CURRENT_SEASON else "") for s in TEST),
              "monthly_settings": monthly, "self_correction": self_report, "seasons": {}}
    for s in TEST:
        ps = preds[preds.season == s]
        if len(ps):
            report["seasons"][season_label(s)] = {**bt.market_report(ps, odds, params),
                                                  "no_injury_margin_mae": round(bt.score(preds0[preds0.season == s])["margin_mae"], 2)}
    report["all"] = bt.market_report(preds, odds, params)
    report["calibration"] = bt.calibration(preds, params["margin_sigma"])

    params_file.write_text(json.dumps(params, indent=1), encoding="utf-8")
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (WEB_DATA_DIR / "backtest.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report["all"].items() if not k.endswith("by_edge")}, indent=1))
    print("spread:", report["all"]["spread_by_edge"])
    print("total:", report["all"]["total_by_edge"])
    print("ml:", report["all"].get("moneyline_by_edge"))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
