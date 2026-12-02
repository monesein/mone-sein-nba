# Court Edge: NBA predictions with Australian odds

Predicts the **winner, line (spread) and total** for every NBA game and compares them with Australian bookmaker odds.
Everything runs on free services.

```
pipeline/            Python: data download, model, backtest, daily predictions
  update_data.py     download/refresh games, box scores, closing lines (ESPN)
  backtest_tune.py   weekly: tune settings on the last 12 months -> data/params.json; backtest that re-tunes
                     monthly on the prior 12 months over last season + this season -> web/data/backtest.json
  predict.py         daily run -> web/data/predictions.json, ratings.json, results.json
data/                stored games, player box scores, closing lines, pick log (committed so updates are incremental)
web/                 Next.js site (deploys to Vercel); reads web/data/*.json at build time
.github/workflows/   update.yml (4x daily) and retune.yml (weekly)
```

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env        # then paste your Odds API key into .env
.\.venv\Scripts\python.exe pipeline\predict.py
npm --prefix web install
npm --prefix web run dev      # http://localhost:3000
```

## Data sources (free)
- **ESPN public feeds**: schedule, scores, box scores, injury report, team news, and US closing lines used for backtesting.
- **The Odds API** (free tier, 500 credits/month): Sportsbet odds (change `BOOKMAKERS` in `pipeline/nbapred/odds_au.py`
  to use other AU books). Each update costs 3 credits; 4 updates/day ≈ 370/month.
  Without a key the app falls back to the US market line from ESPN.

The season rolls over automatically on 1 September (set `NBA_SEASON=2027` to pin one).

## Model in one paragraph
Weighted ridge regression rates every team's offense and defense (recent games count more; 90-day half-life), with
home court, back-to-backs, rest, playoffs and a short-term league scoring trend. Player values come from game score per 36
minutes above replacement, scaled by minutes. Historical ratings are corrected for who was missing, and today's
injury report is applied using the chance each player sits. Projected points give the line and total, and a normal error model
(σ ≈ 14 pts margin, 19 pts total) gives win chances.

## Honest results
Tested on 1,627 unseen games against **closing** lines, re-tuning monthly on only the prior 12 months:
winner accuracy 67.6% (market 68.2%), margin error 11.4 vs 11.0, total error 15.0 vs 14.5.
Betting every gap against closing lines lost money in testing. Use flagged gaps as research prompts, not bets.

Gamble responsibly · Gambling Help Online 1800 858 858.
