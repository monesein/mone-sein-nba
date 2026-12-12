"""Australian bookmaker odds via The Odds API (free tier: 500 credits/month).

One call = h2h + line + total for every NBA game and costs 3 credits.
Only the bookmakers in BOOKMAKERS are used (keys from The Odds API's AU list: sportsbet, tab, tabtouch,
ladbrokes_au, neds, pointsbetau, unibet, betr_au, betright, playup, betfair_ex_au, ...).
Set ODDS_API_KEY in the environment (or in a .env file at the project root).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from statistics import median

import requests

from .config import DATA_DIR, ROOT

URL = "https://api.the-odds-api.com/v4/sports/basketball_nba/odds"
BOOKMAKERS = ["sportsbet"]
BOOK_LABEL = "Sportsbet"  # shown on the site, e.g. "Sportsbet odds"


def api_key() -> str | None:
    key = os.environ.get("ODDS_API_KEY")
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ODDS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"')
    return key or None


def fetch() -> tuple[list[dict], dict]:
    cached = DATA_DIR / "odds_au_latest.json"
    if os.environ.get("ODDS_USE_CACHE") and cached.exists():  # local testing without spending credits
        d = json.loads(cached.read_text(encoding="utf-8"))
        return d["events"], {**d["meta"], "status": "cached"}
    key = api_key()
    if not key:
        return [], {"status": "no_key"}
    r = requests.get(URL, params={"apiKey": key, "bookmakers": ",".join(BOOKMAKERS),
                                  "markets": "h2h,spreads,totals", "oddsFormat": "decimal"}, timeout=30)
    meta = {"status": "ok" if r.ok else f"error {r.status_code}",
            "remaining": r.headers.get("x-requests-remaining"), "used": r.headers.get("x-requests-used"),
            "fetched_at": datetime.now(timezone.utc).isoformat()}
    if not r.ok:
        meta["message"] = r.text[:300]
        return [], meta
    data = r.json()
    (DATA_DIR / "odds_au_latest.json").write_text(json.dumps({"meta": meta, "events": data}), encoding="utf-8")
    return data, meta


def _matches(name: str, team: dict) -> bool:
    n = name.lower()
    return n == team["name"].lower() or n.endswith(" " + team["short"].lower())


def match_event(events: list[dict], home: dict, away: dict, start: datetime) -> dict | None:
    for e in events:
        t = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
        if abs((t - start).total_seconds()) < 12 * 3600 and _matches(e["home_team"], home) and _matches(e["away_team"], away):
            return e
    return None


def summarize(event: dict, home: dict) -> dict:
    """Per-book prices plus market consensus and best available price for each bet."""
    books = []
    for b in event.get("bookmakers", []):
        if b["key"] not in BOOKMAKERS:
            continue
        title = BOOK_LABEL if len(BOOKMAKERS) == 1 else b["title"]
        row = {"key": b["key"], "title": title, "updated": b.get("last_update")}
        for m in b.get("markets", []):
            for o in m.get("outcomes", []):
                is_home = _matches(o["name"], home)
                if m["key"] == "h2h":
                    row["ml_home" if is_home else "ml_away"] = o["price"]
                elif m["key"] == "spreads":
                    if is_home:
                        row["spread_home"], row["spread_home_price"] = o.get("point"), o["price"]
                    else:
                        row["spread_away"], row["spread_away_price"] = o.get("point"), o["price"]
                elif m["key"] == "totals":
                    if o["name"] == "Over":
                        row["total"], row["over_price"] = o.get("point"), o["price"]
                    else:
                        row["under_total"], row["under_price"] = o.get("point"), o["price"]
        books.append(row)
    return {"source": "au", "books": books, **consensus(books)}


def consensus(books: list[dict]) -> dict:
    def med(k):
        v = [b[k] for b in books if b.get(k) is not None]
        return round(median(v), 2) if v else None

    out = {"spread_home": med("spread_home"), "total": med("total")}
    ph = [1 / b["ml_home"] for b in books if b.get("ml_home") and b.get("ml_away")]
    pa = [1 / b["ml_away"] for b in books if b.get("ml_home") and b.get("ml_away")]
    out["ml_home_prob"] = round(median(h / (h + a) for h, a in zip(ph, pa)), 4) if ph else None

    def best(price_key, point_key=None, point=None):
        cands = [b for b in books if b.get(price_key)]
        if point_key is not None and point is not None:
            cands = [b for b in cands if b.get(point_key) == point] or cands
        if not cands:
            return None
        b = max(cands, key=lambda x: x[price_key])
        return {"price": b[price_key], "book": b["title"], "point": b.get(point_key) if point_key else None}

    out["best"] = {
        "ml_home": best("ml_home"), "ml_away": best("ml_away"),
        "spread_home": best("spread_home_price", "spread_home", out["spread_home"]),
        "spread_away": best("spread_away_price", "spread_away", -out["spread_home"] if out["spread_home"] is not None else None),
        "over": best("over_price", "total", out["total"]),
        "under": best("under_price", "under_total", out["total"]),
    }
    return out
