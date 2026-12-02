import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
WEB_DATA_DIR = ROOT / "web" / "data"


def season_for(d: datetime) -> int:
    """ESPN labels a season by the year it ends: 2027 = the 2026-27 season.
    The new season takes over on 1 September (finals end in June, preseason starts in October)."""
    return d.year + 1 if d.month >= 9 else d.year


# Rolls over automatically each year; set NBA_SEASON=2027 (for example) to pin a season by hand.
CURRENT_SEASON = int(os.environ.get("NBA_SEASON") or season_for(datetime.now(timezone.utc)))
SEASONS = list(range(CURRENT_SEASON - 3, CURRENT_SEASON + 1))  # current season plus the three before it

# Default model parameters; backtest_tune.py re-tunes these weekly and writes data/params.json.
DEFAULT_PARAMS = {
    "half_life_days": 45.0,     # how fast old games fade
    "ridge": 8.0,               # shrink team ratings toward average
    "prior_season_weight": 0.5, # extra discount for last season's games
    "injury_k": 0.4,            # points of margin per GameScore/36 above replacement
    "injury_repl": 8.0,         # replacement-level GameScore per 36 minutes
    "drift_half_life_days": 14.0,  # memory of the league-wide scoring trend
    "margin_sigma": 12.5,       # std dev of actual margin around prediction
    "total_sigma": 18.0,        # std dev of actual total around prediction
}

# Bets are only flagged when the model disagrees with the market by at least this much.
EDGE_SPREAD_PTS = 3.0
EDGE_TOTAL_PTS = 4.0
EDGE_ML_PROB = 0.05
