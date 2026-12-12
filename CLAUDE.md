# Court Edge: NBA predictor (notes for Claude)

NBA-only predictor for winner, line (spread) and total, compared against **Sportsbet** odds. The owner is in Australia
(show times in AEST/Sydney). Live site: https://mone-sein-nba.vercel.app/ · Repo: github.com/monesein/mone-sein-nba (public).

## How the owner likes to work
- Explain in plain, non-technical language and in detail. They are not a programmer.
- Make small decisions yourself; ask only for big ones (accounts, deploying, money, deleting things).
- Uploading (commit + push to `main`) is approved for finished work they asked for. Say what changed afterwards.
- Never create accounts or type in passwords or keys. The owner pastes keys into `.env` themselves.
- Keep the site honest about performance: always show losses and backtest results, and never call ✓/★ "sure bets".
  The footer keeps the gambling-help line.
- Free tools only.

## Hard rules
- Odds come only from Sportsbet via The Odds API (`BOOKMAKERS = ["sportsbet"]` in `pipeline/nbapred/odds_au.py`).
  Each live run costs 3 credits; the free plan gives 500 a month, and the GitHub bot also uses them.
- TAB's API blocks bots (403). Do not try to get around it.
- `.env` holds `ODDS_API_KEY`. Never print it, commit it or put it in a URL. On GitHub it is the `ODDS_API_KEY` secret.

## Layout
- `pipeline/`: Python 3.13 (`.venv`, `requirements.txt`).
  - `predict.py`: the main run. Updates the data, predicts upcoming games, grades finished ones, writes post-match
    reviews, then writes `web/data/*.json`.
  - `backtest_tune.py`: the weekly re-tune. Takes about 10–18 min, so run it in the background. Writes
    `data/params.json` and `web/data/backtest.json`.
  - `nbapred/`: `model.py` (ratings), `players.py` (injury values), `explain.py` (the "why" text and match reviews;
    bump `REVIEW_VERSION` to rewrite old reviews), `selfcheck.py` (correction from its own recent misses),
    `backtest.py`, `odds_au.py`, `collect.py` (ESPN data), `config.py` (thresholds; the season rolls over in September).
- `data/`: games, box scores, `params.json`, `pick_log.json` (every pre-tip prediction plus its result and review).
- `web/`: Next.js 15 static site that reads `web/data/*.json` at build time. Plain CSS in `src/app/globals.css`.
  Client components import helpers from `src/lib/format.ts`, not `data.ts`.
- Marks: ✓ means the gap with Sportsbet is at least 3 pts (line), 4 pts (total) or 5% (win chance); ★ means at least 1.5×
  that (1.6× for win chance). The Performance page shows them as separate groups.

## Automation (nothing to do by hand)
- `.github/workflows/update.yml` runs 4× a day: runs `predict.py`, then commits `data/` and `web/data/`.
- `.github/workflows/retune.yml` runs every Monday at 15:00 UTC.
- Vercel redeploys on every push to `main`.

## Working notes
- **Always `git pull --rebase` before starting**, because the bot commits several times a day.
- Test without spending odds credits: set `ODDS_USE_CACHE=1` (reuses `data/odds_au_latest.json`).
- Preview: the dev server is `npm --prefix web run dev` (port 3000). **Stop it before `npm --prefix web run build`**:
  both use `web/.next`. If the build fails with "no direct app page entry", delete `web/.next` and rebuild.
- Windows PowerShell 5.1: `Get-Content`/`Set-Content` garble ✓ and ★. Use the Edit/Write tools, or Python with
  `encoding="utf-8"`.
- Commit messages: write them to a file and use `git commit -F`. Inline here-strings get mangled.
- Pushing needs the GitHub sign-in as **monesein**. If the background shell can't prompt for it, run `git push` in
  the Terminal panel.
