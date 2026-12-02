"""Download games, box scores, closing lines, injuries and news from ESPN's free endpoints."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd

from . import espn
from .config import CURRENT_SEASON, DATA_DIR, SEASONS

GAMES_CSV = DATA_DIR / "games.csv"
PLAYER_GAMES_CSV = DATA_DIR / "player_games.csv"
PLAYERS_CSV = DATA_DIR / "players.csv"
ODDS_CSV = DATA_DIR / "espn_odds.csv"


# ---------------------------------------------------------------- teams
def fetch_teams() -> list[dict]:
    data = espn.get_json(f"{espn.SITE}/teams")
    out = []
    for t in data["sports"][0]["leagues"][0]["teams"]:
        t = t["team"]
        out.append({
            "id": int(t["id"]),
            "abbr": t["abbreviation"],
            "name": t["displayName"],
            "short": t["shortDisplayName"],
            "color": "#" + t.get("color", "333333"),
            "alt_color": "#" + t.get("alternateColor", "999999"),
            "logo": (t.get("logos") or [{}])[0].get("href", ""),
        })
    return out


# ---------------------------------------------------------------- games
def _score(c: dict) -> float | None:
    s = c.get("score")
    if isinstance(s, dict):
        return s.get("value")
    try:
        return float(s) if s not in (None, "") else None
    except ValueError:
        return None


def _team_schedule(team_id: int, season: int, season_type: int) -> list[dict]:
    url = f"{espn.SITE}/teams/{team_id}/schedule"
    params = {"season": season, "seasontype": season_type}
    if season < CURRENT_SEASON:
        data = espn.cached_json(f"sched_{season}_{season_type}_{team_id}", url, params)
    else:
        data = espn.get_json(url, params)
    rows = []
    for e in data.get("events", []):
        c = e["competitions"][0]
        teams = {x["homeAway"]: x for x in c["competitors"]}
        if "home" not in teams or "away" not in teams:
            continue
        rows.append({
            "event_id": int(e["id"]),
            "date_utc": e["date"],
            "season": season,
            "season_type": season_type,
            "home_id": int(teams["home"]["id"]),
            "away_id": int(teams["away"]["id"]),
            "home_score": _score(teams["home"]),
            "away_score": _score(teams["away"]),
            "status": c["status"]["type"]["name"],
            "neutral": bool(c.get("neutralSite", False)),
        })
    return rows


def update_games(team_ids: list[int]) -> pd.DataFrame:
    """Past seasons are fetched once and kept in games.csv; the current season is refreshed every run."""
    old = pd.read_csv(GAMES_CSV) if GAMES_CSV.exists() else pd.DataFrame(columns=["season"])
    keep = old[old["season"] < CURRENT_SEASON]
    seasons = [s for s in SEASONS if s == CURRENT_SEASON or s not in set(keep["season"])]
    jobs = [(t, s, st) for s in seasons for st in (2, 3) for t in team_ids]
    with ThreadPoolExecutor(8) as ex:
        chunks = list(ex.map(lambda j: _team_schedule(*j), jobs))
    df = pd.DataFrame([r for ch in chunks for r in ch])
    if len(keep):
        df = pd.concat([keep.drop(columns=["final"], errors="ignore"), df], ignore_index=True)
    df = df.drop_duplicates("event_id").sort_values("date_utc").reset_index(drop=True)
    df["final"] = df["status"].eq("STATUS_FINAL") & df["home_score"].notna()
    df.to_csv(GAMES_CSV, index=False)
    return df


def load_games() -> pd.DataFrame:
    df = pd.read_csv(GAMES_CSV)
    df["date"] = pd.to_datetime(df["date_utc"], utc=True)
    # NBA "game day" in US Eastern time (UTC-5 is close enough for day boundaries)
    df["game_day"] = (df["date"] - pd.Timedelta(hours=5)).dt.date
    return df


# ---------------------------------------------------------------- box scores
def _boxscore(event_id: int) -> tuple[list[dict], list[dict]]:
    data = espn.cached_json(f"box_{event_id}", f"{espn.SITE}/summary", {"event": event_id})
    rows, people = [], []
    for team in data.get("boxscore", {}).get("players", []):
        tid = int(team["team"]["id"])
        st = team["statistics"][0]
        keys = st.get("keys", [])
        for a in st.get("athletes", []):
            ath = a.get("athlete") or {}
            if not ath.get("id"):
                continue
            people.append({"athlete_id": int(ath["id"]), "name": ath["displayName"],
                           "pos": (ath.get("position") or {}).get("abbreviation", "")})
            stats = dict(zip(keys, a.get("stats", [])))
            played = bool(stats) and not a.get("didNotPlay") and stats.get("minutes") not in (None, "", "0", "--")

            def num(k: str) -> float:
                try:
                    return float(str(stats.get(k, 0)).replace("+", ""))
                except ValueError:
                    return 0.0

            def pair(k: str) -> tuple[float, float]:
                v = str(stats.get(k, "0-0"))
                m = re.match(r"(\d+)-(\d+)", v)
                return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)

            fgm, fga = pair("fieldGoalsMade-fieldGoalsAttempted")
            ftm, fta = pair("freeThrowsMade-freeThrowsAttempted")
            pts, oreb, dreb = num("points"), num("offensiveRebounds"), num("defensiveRebounds")
            gmsc = (pts + 0.4 * fgm - 0.7 * fga - 0.4 * (fta - ftm) + 0.7 * oreb + 0.3 * dreb
                    + num("steals") + 0.7 * num("assists") + 0.7 * num("blocks") - 0.4 * num("fouls") - num("turnovers"))
            rows.append({
                "event_id": event_id, "team_id": tid, "athlete_id": int(ath["id"]),
                "starter": bool(a.get("starter")), "played": played,
                "min": num("minutes") if played else 0.0, "pts": pts,
                "gmsc": round(gmsc, 2) if played else 0.0, "pm": num("plusMinus") if played else 0.0,
            })
    return rows, people


def update_player_games(games: pd.DataFrame, seasons: list[int]) -> pd.DataFrame:
    have = pd.read_csv(PLAYER_GAMES_CSV) if PLAYER_GAMES_CSV.exists() else pd.DataFrame(columns=["event_id"])
    players = pd.read_csv(PLAYERS_CSV) if PLAYERS_CSV.exists() else pd.DataFrame(columns=["athlete_id", "name", "pos"])
    need = games[games["final"] & games["season"].isin(seasons) & ~games["event_id"].isin(have["event_id"])]
    ids = need["event_id"].tolist()
    if ids:
        print(f"  fetching {len(ids)} box scores...")
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(_boxscore, ids))
        new_rows = pd.DataFrame([r for rows, _ in res for r in rows])
        new_people = pd.DataFrame([p for _, ppl in res for p in ppl])
        have = pd.concat([have, new_rows], ignore_index=True) if len(have) else new_rows
        players = pd.concat([players, new_people], ignore_index=True).drop_duplicates("athlete_id", keep="last")
        have.to_csv(PLAYER_GAMES_CSV, index=False)
        players.to_csv(PLAYERS_CSV, index=False)
    return have


# ---------------------------------------------------------------- ESPN market lines
def _espn_odds(event_id: int, final: bool) -> dict | None:
    url = f"{espn.CORE}/events/{event_id}/competitions/{event_id}/odds"
    data = espn.cached_json(f"odds_{event_id}", url) if final else espn.get_json(url)
    items = [i for i in data.get("items", []) if "live" not in i.get("provider", {}).get("name", "").lower()]
    if not items:
        return None
    it = sorted(items, key=lambda i: int(i["provider"].get("priority", 0)))[0]
    home = it.get("homeTeamOdds") or {}

    def american_to_float(v):
        try:
            return float(str(v).replace("+", "").replace("PK", "0").replace("EVEN", "0"))
        except (TypeError, ValueError):
            return None

    spread = None
    close = home.get("close") or {}
    if close.get("pointSpread"):
        spread = american_to_float(close["pointSpread"].get("american"))
    if spread is None and it.get("spread") is not None:
        mag = abs(float(it["spread"]))
        spread = -mag if home.get("favorite") else mag
    total = it.get("overUnder")
    away = it.get("awayTeamOdds") or {}

    def ml_dec(side: dict) -> float | None:
        for stage in ("close", "current", "open"):
            d = ((side.get(stage) or {}).get("moneyLine") or {}).get("decimal")
            if d:
                return float(d)
        a = american_to_float(side.get("moneyLine"))
        if a:
            return round(1 + (a / 100 if a > 0 else 100 / -a), 3)
        return None

    ml_home, ml_away = ml_dec(home), ml_dec(away)
    return {"event_id": event_id, "provider": it["provider"].get("name"), "home_spread": spread,
            "total": float(total) if total is not None else None, "ml_home_dec": ml_home, "ml_away_dec": ml_away}


def update_espn_odds(games: pd.DataFrame, seasons: list[int]) -> pd.DataFrame:
    have = pd.read_csv(ODDS_CSV) if ODDS_CSV.exists() else pd.DataFrame(columns=["event_id"])
    need = games[games["final"] & games["season"].isin(seasons) & ~games["event_id"].isin(have["event_id"])]
    ids = need["event_id"].tolist()
    if ids:
        print(f"  fetching {len(ids)} closing lines...")
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(lambda e: _espn_odds(e, True), ids))
        new = pd.DataFrame([r if r else {"event_id": e} for e, r in zip(ids, res)])
        have = pd.concat([have, new], ignore_index=True) if len(have) else new
        have.to_csv(ODDS_CSV, index=False)
    return have


def upcoming_espn_odds(event_ids: list[int]) -> dict[int, dict]:
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda e: _espn_odds(e, False), event_ids))
    return {e: r for e, r in zip(event_ids, res) if r}


# ---------------------------------------------------------------- injuries & news
def fetch_injuries() -> list[dict]:
    data = espn.get_json(f"{espn.SITE}/injuries")
    out = []
    for team in data.get("injuries", []):
        for inj in team.get("injuries", []):
            ath = inj.get("athlete", {})
            aid = None
            for link in ath.get("links", []):
                m = re.search(r"/id/(\d+)", link.get("href", ""))
                if m:
                    aid = int(m.group(1))
                    break
            team_id = None
            tref = (ath.get("team") or {}).get("id") or team.get("id")
            try:
                team_id = int(tref)
            except (TypeError, ValueError):
                pass
            out.append({
                "team_name": team.get("displayName"), "team_id": team_id, "athlete_id": aid,
                "name": ath.get("displayName"), "pos": (ath.get("position") or {}).get("abbreviation", ""),
                "status": inj.get("status", ""), "short": inj.get("shortComment", ""),
                "long": inj.get("longComment", ""), "date": inj.get("date"),
                "detail": ((inj.get("details") or {}).get("type") or ""),
                "return_date": (inj.get("details") or {}).get("returnDate"),
            })
    return out


def fetch_team_news(team_id: int, limit: int = 6) -> list[dict]:
    data = espn.get_json(f"{espn.SITE}/news", {"team": team_id, "limit": limit})
    out = []
    for a in data.get("articles", []):
        out.append({
            "headline": a.get("headline"), "description": a.get("description", ""),
            "published": a.get("published"),
            "url": ((a.get("links") or {}).get("web") or {}).get("href"),
        })
    return out


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
