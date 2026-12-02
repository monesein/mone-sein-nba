"""Download / refresh all historical data. First run takes ~10-15 minutes; later runs are incremental."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nbapred import collect  # noqa: E402
from nbapred.config import CURRENT_SEASON, DATA_DIR  # noqa: E402


def main() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    print("teams...")
    teams = collect.fetch_teams()
    (DATA_DIR / "teams.json").write_text(json.dumps(teams, indent=1), encoding="utf-8")
    print("games...")
    games = collect.update_games([t["id"] for t in teams])
    games = collect.load_games()
    print(f"  {len(games)} games, {int(games['final'].sum())} final")
    print("box scores...")
    collect.update_player_games(games, [CURRENT_SEASON - 2, CURRENT_SEASON - 1, CURRENT_SEASON])
    print("closing lines...")
    collect.update_espn_odds(games, [CURRENT_SEASON - 1, CURRENT_SEASON])
    print("done")


if __name__ == "__main__":
    main()
