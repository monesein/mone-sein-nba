from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
WEB_DATA_DIR = ROOT / "web" / "data"

# ESPN labels a season by the year it ends: 2027 = the 2026-27 season.
CURRENT_SEASON = 2027
SEASONS = [2024, 2025, 2026, 2027]

# Default model parameters; backtest.py tunes these and writes data/params.json.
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
