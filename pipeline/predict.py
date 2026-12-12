"""Daily run: refresh data, fit ratings, predict upcoming games, compare with AU odds, write JSON for the web app."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd  # noqa: E402

import update_data  # noqa: E402
from nbapred import collect, explain, odds_au, players, selfcheck  # noqa: E402
from nbapred.backtest import prepare  # noqa: E402
from nbapred.config import (CURRENT_SEASON, DATA_DIR, DEFAULT_PARAMS, EDGE_ML_PROB,  # noqa: E402
                            EDGE_SPREAD_PTS, EDGE_TOTAL_PTS, WEB_DATA_DIR)
from nbapred.model import fit, norm_cdf  # noqa: E402

STATUS_PROB = {"out": 1.0, "doubtful": 0.8, "questionable": 0.45, "day-to-day": 0.35, "probable": 0.1}
PICK_LOG = DATA_DIR / "pick_log.json"


def r1(x):
    return None if x is None else round(float(x), 1)


def prob_out(status: str) -> float:
    s = (status or "").lower()
    for k, v in STATUS_PROB.items():
        if k in s:
            return v
    return 0.25


def market_view(au: dict | None, espn: dict | None) -> dict | None:
    if au and au.get("books"):
        return au
    if espn and espn.get("home_spread") is not None:
        ih = 1 / espn["ml_home_dec"] if espn.get("ml_home_dec") else None
        ia = 1 / espn["ml_away_dec"] if espn.get("ml_away_dec") else None
        return {"source": "espn", "provider": espn.get("provider"), "books": [],
                "spread_home": espn["home_spread"], "total": espn.get("total"),
                "ml_home_prob": round(ih / (ih + ia), 4) if ih and ia else None,
                "best": {"ml_home": {"price": espn.get("ml_home_dec"), "book": espn.get("provider")} if espn.get("ml_home_dec") else None,
                         "ml_away": {"price": espn.get("ml_away_dec"), "book": espn.get("provider")} if espn.get("ml_away_dec") else None}}
    return None


def edges(margin: float, total: float, p_home: float, mkt: dict | None, params: dict, home: dict, away: dict) -> dict:
    out = {}
    if not mkt:
        return out
    best = mkt.get("best") or {}
    sm, st = params["margin_sigma"], params["total_sigma"]
    L = mkt.get("spread_home")
    if L is not None:
        diff = margin + L  # >0 means home covers by that many points in expectation
        p_cover = norm_cdf(diff / sm)
        side_home = diff > 0
        b = best.get("spread_home" if side_home else "spread_away")
        out["spread"] = {"side": home["abbr"] if side_home else away["abbr"], "side_is_home": side_home,
                         "line": L if side_home else -L, "edge_pts": r1(abs(diff)),
                         "prob": round(p_cover if side_home else 1 - p_cover, 3),
                         "price": b["price"] if b else None, "book": b["book"] if b else None,
                         "pick": abs(diff) >= EDGE_SPREAD_PTS, "strong": abs(diff) >= 1.5 * EDGE_SPREAD_PTS}
    T = mkt.get("total")
    if T is not None:
        diff = total - T
        p_over = 1 - norm_cdf((T - total) / st)
        over = diff > 0
        b = best.get("over" if over else "under")
        out["total"] = {"side": "Over" if over else "Under", "line": T, "edge_pts": r1(abs(diff)),
                        "prob": round(p_over if over else 1 - p_over, 3),
                        "price": b["price"] if b else None, "book": b["book"] if b else None,
                        "pick": abs(diff) >= EDGE_TOTAL_PTS, "strong": abs(diff) >= 1.5 * EDGE_TOTAL_PTS}
    mp = mkt.get("ml_home_prob")
    if mp is not None:
        e = p_home - mp
        side_home = e > 0
        b = best.get("ml_home" if side_home else "ml_away")
        p = p_home if side_home else 1 - p_home
        out["ml"] = {"side": home["abbr"] if side_home else away["abbr"], "side_is_home": side_home,
                     "prob": round(p, 3), "market_prob": round(mp if side_home else 1 - mp, 3), "edge": round(abs(e), 3),
                     "price": b["price"] if b else None, "book": b["book"] if b else None,
                     "ev": round(p * b["price"] - 1, 3) if b and b.get("price") else None,
                     "pick": abs(e) >= EDGE_ML_PROB, "strong": abs(e) >= 1.6 * EDGE_ML_PROB}
    return out


def grade(entry: dict, hs: float, as_: float) -> dict:
    margin, total = hs - as_, hs + as_
    res = {"home_score": hs, "away_score": as_, "winner_correct": (entry["model"]["margin"] > 0) == (margin > 0)}
    e = entry.get("edges", {})
    if "spread" in e and e["spread"]:
        s = e["spread"]
        cover = margin + (s["line"] if s["side_is_home"] else -s["line"])
        v = cover if s["side_is_home"] else -cover
        res["spread"] = "push" if v == 0 else ("win" if v > 0 else "loss")
    if "total" in e and e["total"]:
        t = e["total"]
        v = (total - t["line"]) * (1 if t["side"] == "Over" else -1)
        res["total"] = "push" if v == 0 else ("win" if v > 0 else "loss")
    if "ml" in e and e["ml"]:
        m = e["ml"]
        res["ml"] = "win" if (margin > 0) == m["side_is_home"] else "loss"
    return res


def _rec() -> dict:
    return {"bets": 0, "wins": 0, "losses": 0, "pushes": 0, "profit": 0.0}


def _add(rec: dict, result: str, price: float | None) -> None:
    rec["bets"] += 1
    if result == "win":
        rec["wins"] += 1
        rec["profit"] += (price or 1.91) - 1
    elif result == "loss":
        rec["losses"] += 1
        rec["profit"] -= 1
    else:
        rec["pushes"] += 1


def _finish(rec: dict) -> dict:
    n = rec["wins"] + rec["losses"]
    return {**rec, "profit": round(rec["profit"], 2),
            "win_pct": round(rec["wins"] / n, 4) if n else None,
            "roi": round(rec["profit"] / rec["bets"], 4) if rec["bets"] else None}


def market_margin(entry: dict) -> float | None:
    sp = (entry.get("edges") or {}).get("spread")
    if not sp:
        return None
    spread_home = sp["line"] if sp["side_is_home"] else -sp["line"]
    return -spread_home


def live_record(graded: list[dict]) -> dict:
    """Live results of logged pre-tip predictions, in three groups: every prediction, ✓ only and ★ only."""
    secs = {"all": {"spread": _rec(), "total": _rec()},
            "check": {"ml": _rec(), "spread": _rec(), "total": _rec()},
            "star": {"ml": _rec(), "spread": _rec(), "total": _rec()}}
    errs = {"m": [], "mm": [], "t": [], "mt": []}
    correct = 0
    for x in graded:
        res, e, m = x["result"], x.get("edges") or {}, x["model"]
        correct += bool(res["winner_correct"])
        am, at = res["home_score"] - res["away_score"], res["home_score"] + res["away_score"]
        errs["m"].append(abs(am - m["margin"]))
        errs["t"].append(abs(at - m["total"]))
        mm = market_margin(x)
        if mm is not None:
            errs["mm"].append(abs(am - mm))
        if e.get("total"):
            errs["mt"].append(abs(at - e["total"]["line"]))
        for kind in ("ml", "spread", "total"):
            ed, r = e.get(kind), res.get(kind)
            if not ed or not r:
                continue
            band = "star" if ed.get("strong") else "check" if ed.get("pick") else None
            if kind != "ml":
                _add(secs["all"][kind], r, ed.get("price"))
            if band:
                _add(secs[band][kind], r, ed.get("price"))

    def avg(v):
        return round(sum(v) / len(v), 2) if v else None

    return {"games": len(graded), "winner": {"correct": correct, "games": len(graded)},
            "margin_mae": avg(errs["m"]), "market_margin_mae": avg(errs["mm"]),
            "total_mae": avg(errs["t"]), "market_total_mae": avg(errs["mt"]),
            "sections": {s: {k: _finish(v) for k, v in d.items()} for s, d in secs.items()}}


def main() -> None:
    update_data.main()
    params = dict(DEFAULT_PARAMS)
    if (DATA_DIR / "params.json").exists():
        params.update(json.loads((DATA_DIR / "params.json").read_text()))
    teams = {t["id"]: t for t in json.loads((DATA_DIR / "teams.json").read_text())}
    abbr_of = {tid: t["abbr"] for tid, t in teams.items()}
    games = collect.load_games()
    pg = pd.read_csv(collect.PLAYER_GAMES_CSV)
    names = pd.read_csv(collect.PLAYERS_CSV).set_index("athlete_id")["name"].to_dict()
    miss, tracker = players.build(games, pg, params["injury_repl"])
    g = prepare(games, miss, params["injury_k"])
    now = pd.Timestamp(datetime.now(timezone.utc))
    team_ids = sorted(teams)
    ratings = fit(g, now, params, team_ids, CURRENT_SEASON)
    book = odds_au.BOOK_LABEL
    thr = {"spread": EDGE_SPREAD_PTS, "total": EDGE_TOTAL_PTS, "ml": EDGE_ML_PROB}
    thr_strong = {"spread": 1.5 * EDGE_SPREAD_PTS, "total": 1.5 * EDGE_TOTAL_PTS, "ml": 1.6 * EDGE_ML_PROB}

    # ---- grade finished games in the log, then measure the model's own recent misses
    log = json.loads(PICK_LOG.read_text()) if PICK_LOG.exists() else {}
    finals = games[games["final"]].set_index("event_id")
    for eid, entry in log.items():
        if "result" not in entry and int(eid) in finals.index:
            row = finals.loc[int(eid)]
            entry["result"] = grade(entry, float(row.home_score), float(row.away_score))
    graded = sorted((dict(v, event_id=k) for k, v in log.items() if "result" in v), key=lambda x: x["date_utc"])
    rm = [x["result"]["home_score"] - x["result"]["away_score"] - x["model"].get("margin_raw", x["model"]["margin"]) for x in graded]
    rt = [x["result"]["home_score"] + x["result"]["away_score"] - x["model"].get("total_raw", x["model"]["total"]) for x in graded]
    sc = selfcheck.state(rm, rt)
    corr_m = sc["margin_corr"] if params.get("self_correct_margin") else 0.0
    corr_t = sc["total_corr"] if params.get("self_correct_total") else 0.0
    sc = {**sc, "margin_on": bool(params.get("self_correct_margin")), "total_on": bool(params.get("self_correct_total")),
          "margin_applied": corr_m, "total_applied": corr_t}
    print("self-check:", sc)

    # ---- upcoming games: anything not final that starts within the next 40 hours (or is live)
    up = g[(~g["final"]) & (g["date"] > now - pd.Timedelta(hours=4)) & (g["date"] < now + pd.Timedelta(hours=40))]
    up = up.sort_values("date")
    print(f"{len(up)} upcoming games")

    injuries = collect.fetch_injuries()
    inj_by_team: dict[int, list[dict]] = {}
    name_to_team = {t["name"]: tid for tid, t in teams.items()}
    for i in injuries:
        tid = i["team_id"] if i["team_id"] in teams else name_to_team.get(i["team_name"])
        if tid:
            inj_by_team.setdefault(tid, []).append(i)

    au_events, au_meta = odds_au.fetch()
    print("AU odds:", au_meta)
    espn_up = collect.upcoming_espn_odds(up["event_id"].tolist()) if len(up) else {}

    playing = sorted(set(up.home_id) | set(up.away_id))
    with ThreadPoolExecutor(8) as ex:
        news = dict(zip(playing, ex.map(lambda t: collect.fetch_team_news(t), playing)))

    def team_injuries(tid: int) -> tuple[list[dict], float]:
        regs = {pid: (v, sh) for pid, v, sh in tracker.regulars(tid)}
        rows, total_miss = [], 0.0
        for i in inj_by_team.get(tid, []):
            v, sh = regs.get(i["athlete_id"], (0.0, 0.0))
            po = prob_out(i["status"])
            impact = v * params["injury_k"] * po
            total_miss += impact
            p = tracker.players.get(i["athlete_id"])
            rows.append({"athlete_id": i["athlete_id"], "name": i["name"], "pos": i["pos"], "status": i["status"],
                         "short": i["short"], "long": i["long"],
                         "date": i["date"], "return_date": i.get("return_date"), "prob_out": po,
                         "value": round(v * params["injury_k"], 2), "impact": round(impact, 2),
                         "rotation": i["athlete_id"] in regs, "recent_share": round(sh, 2),
                         "mpg": r1(p.mins) if p else None, "gs36": r1(tracker.gs36(p)) if p else None})
        rows.sort(key=lambda r: -r["value"])
        return rows, total_miss

    def team_block(tid: int, rest: float) -> dict:
        t = teams[tid]
        return {**{k: t[k] for k in ("id", "abbr", "name", "short", "color", "logo")},
                "off": r1(ratings.off(tid)), "def": r1(ratings.deff(tid)), "net": r1(ratings.off(tid) + ratings.deff(tid)),
                "rest_days": int(rest), "b2b": rest == 0}

    out_games = []
    for r in up.itertuples():
        home, away = teams[r.home_id], teams[r.away_id]
        inj_h, miss_h = team_injuries(r.home_id)
        inj_a, miss_a = team_injuries(r.away_id)
        po = r.season_type == 3
        base_h, base_a = ratings.predict_pts(r.home_id, r.away_id, bool(r.neutral), r.rest_home, r.rest_away, playoff=po)
        hp_raw, ap_raw = ratings.predict_pts(r.home_id, r.away_id, bool(r.neutral), r.rest_home, r.rest_away, miss_h, miss_a, playoff=po)
        comps = explain.components(ratings, r.home_id, r.away_id, bool(r.neutral), r.rest_home, r.rest_away, miss_h, miss_a, po)
        comps["margin"]["self_correction"], comps["total"]["self_correction"] = round(corr_m, 2), round(corr_t, 2)
        margin, total = hp_raw - ap_raw + corr_m, hp_raw + ap_raw + corr_t
        hp, ap = (total + margin) / 2, (total - margin) / 2
        assert abs(sum(comps["margin"].values()) - margin) < 0.1 and abs(sum(comps["total"].values()) - total) < 0.1
        p_home = norm_cdf(margin / params["margin_sigma"])
        au = None
        if au_events:
            ev = odds_au.match_event(au_events, home, away, r.date.to_pydatetime())
            au = odds_au.summarize(ev, home) if ev else None
        # With an odds key, show only the chosen AU bookmaker (no US fallback if it hasn't posted a game yet).
        mkt = market_view(au, None if au_events else espn_up.get(r.event_id))
        e = edges(margin, total, p_home, mkt, params, home, away)
        f = ratings.fixed()
        hb, ab = team_block(r.home_id, r.rest_home), team_block(r.away_id, r.rest_away)
        why = explain.why(hb, ab, comps, margin, total, p_home, mkt, e, inj_h, inj_a,
                          book if (mkt or {}).get("source") == "au" else "The market", thr, thr_strong)
        game = {
            "id": int(r.event_id), "date_utc": r.date_utc, "status": r.status, "neutral": bool(r.neutral),
            "home": hb, "away": ab,
            "model": {"home_pts": r1(hp), "away_pts": r1(ap), "margin": r1(margin), "total": r1(total),
                      "margin_raw": r1(hp_raw - ap_raw), "total_raw": r1(hp_raw + ap_raw),
                      "home_win_prob": round(p_home, 3), "home_line": r1(-margin),
                      "base_margin": r1(base_h - base_a), "base_total": r1(base_h + base_a),
                      "injury_home": round(miss_h, 2), "injury_away": round(miss_a, 2),
                      "hca": 0 if r.neutral else r1(f["hca"])},
            "comps": comps, "why": why,
            "market": mkt, "edges": e,
            "injuries": {"home": inj_h, "away": inj_a},
            "news": {"home": news.get(r.home_id, []), "away": news.get(r.away_id, [])},
        }
        out_games.append(game)
        if r.status == "STATUS_SCHEDULED":  # keep the latest pre-tip prediction for grading
            assumed = [{"athlete_id": i["athlete_id"], "name": i["name"], "team": t["abbr"], "status": i["status"],
                        "prob_out": i["prob_out"], "impact": i["impact"]}
                       for t, rows in ((home, inj_h), (away, inj_a)) for i in rows if i["rotation"] and i["athlete_id"]]
            log[str(r.event_id)] = {"date_utc": r.date_utc, "home": home["abbr"], "away": away["abbr"],
                                    "model": game["model"], "comps": comps, "why": why, "edges": e,
                                    "ratings": {"home": hb["net"], "away": ab["net"]},
                                    "injuries": assumed, "market_source": (mkt or {}).get("source"),
                                    "logged_at": now.isoformat()}

    # ---- post-match reviews for graded games
    todo = [k for k, v in log.items() if "result" in v and (v.get("review") or {}).get("v") != explain.REVIEW_VERSION
            and int(k) in finals.index]
    if todo:
        pgd = pg.merge(games[["event_id", "date"]], on="event_id").sort_values("date")
        pl = pgd[pgd["played"]].copy()
        grp = pl.groupby("athlete_id")
        pl["avg_pts"] = grp["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        pl["avg_min"] = grp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        avg = pl.set_index(["event_id", "athlete_id"])[["avg_pts", "avg_min"]]
        box_by_game = pg.groupby("event_id")
        for k in todo:
            entry, row = log[k], finals.loc[int(k)]
            eid = int(k)
            box = []
            if eid in box_by_game.groups:
                for b in box_by_game.get_group(eid).itertuples():
                    a = avg.loc[(eid, b.athlete_id)] if (eid, b.athlete_id) in avg.index else None
                    box.append({"athlete_id": int(b.athlete_id), "name": names.get(b.athlete_id, str(b.athlete_id)),
                                "team": abbr_of.get(int(b.team_id), ""), "played": bool(b.played), "min": float(b.min),
                                "pts": float(b.pts),
                                "avg_pts": None if a is None or pd.isna(a["avg_pts"]) else float(a["avg_pts"]),
                                "avg_min": None if a is None or pd.isna(a["avg_min"]) else float(a["avg_min"])})
            sat = {side: [(pid, v * params["injury_k"]) for pid, v in lst]
                   for side, lst in tracker.missing.get(eid, {}).items()}
            tip = row.date
            rb = fit(g, tip - pd.Timedelta(minutes=1), params, team_ids, int(row.season))
            ra = fit(g, tip + pd.Timedelta(hours=10), params, team_ids, int(row.season))

            def net(rt, tid):
                return round(rt.off(tid) + rt.deff(tid), 1)

            rats = {"home": (net(rb, row.home_id), net(ra, row.home_id)), "away": (net(rb, row.away_id), net(ra, row.away_id))}
            entry["review"] = explain.review(entry, float(row.home_score), float(row.away_score), params["margin_sigma"],
                                             sat, entry.get("injuries"), box, rats, sc, names)
        print(f"wrote {len(todo)} post-match reviews")
    PICK_LOG.write_text(json.dumps(log, indent=1), encoding="utf-8")

    # ---- season-to-date team table
    cur = g[g["final"] & (g["season"] == CURRENT_SEASON)]
    table = []
    for tid in team_ids:
        tg = cur[(cur.home_id == tid) | (cur.away_id == tid)].sort_values("date")
        won = ((tg.home_id == tid) & (tg.home_score > tg.away_score)) | ((tg.away_id == tid) & (tg.away_score > tg.home_score))
        last10 = won.tail(10)
        pf = tg.apply(lambda x: x.home_score if x.home_id == tid else x.away_score, axis=1)
        pa = tg.apply(lambda x: x.away_score if x.home_id == tid else x.home_score, axis=1)
        t = teams[tid]
        table.append({"id": tid, "abbr": t["abbr"], "name": t["name"], "logo": t["logo"], "color": t["color"],
                      "off": r1(ratings.off(tid)), "def": r1(ratings.deff(tid)), "net": r1(ratings.off(tid) + ratings.deff(tid)),
                      "wins": int(won.sum()), "losses": int(len(tg) - won.sum()),
                      "last10": f"{int(last10.sum())}-{int(len(last10) - last10.sum())}",
                      "ppg": r1(pf.mean()) if len(tg) else None, "oppg": r1(pa.mean()) if len(tg) else None,
                      "injured_out": [i["name"] for i in inj_by_team.get(tid, []) if prob_out(i["status"]) >= 0.8]})
    table.sort(key=lambda x: -x["net"])
    for i, t in enumerate(table):
        t["rank"] = i + 1

    # ---- live record and review pages
    graded = sorted((dict(v, event_id=k) for k, v in log.items() if "result" in v), key=lambda x: x["date_utc"], reverse=True)
    logos = {t["abbr"]: t["logo"] for t in teams.values()}
    rows, reviews = [], {}
    for x in graded:
        rv = x.get("review") or {}
        res = x["result"]
        rows.append({"id": int(x["event_id"]), "date_utc": x["date_utc"], "home": x["home"], "away": x["away"],
                     "home_score": res["home_score"], "away_score": res["away_score"],
                     "pred_home": x["model"]["home_pts"], "pred_away": x["model"]["away_pts"],
                     "winner": rv.get("winner"), "line": rv.get("line"), "total": rv.get("total")})
        reviews[str(x["event_id"])] = {"id": int(x["event_id"]), "date_utc": x["date_utc"],
                                       "home": {"abbr": x["home"], "logo": logos.get(x["home"])},
                                       "away": {"abbr": x["away"], "logo": logos.get(x["away"])},
                                       "result": res, "model": x["model"], "why_before": x.get("why"),
                                       "comps": x.get("comps"), "edges": x.get("edges"), "review": rv}
    results = {"live": live_record(graded), "self_check": sc, "games": rows}

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    meta = {"generated_at": now.isoformat(), "season": f"{CURRENT_SEASON-1}-{str(CURRENT_SEASON)[2:]}",
            "odds_source": "au" if au_events else "espn", "odds_book": book if au_events else None,
            "odds_meta": au_meta, "params": params, "thresholds": thr, "thresholds_strong": thr_strong,
            "fixed_effects": {k: r1(v) for k, v in ratings.fixed().items()}}
    for name, obj in (("predictions", {"meta": meta, "games": out_games}), ("ratings", {"meta": meta, "teams": table}),
                      ("results", {"meta": meta, **results}), ("reviews", reviews)):
        (WEB_DATA_DIR / f"{name}.json").write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    print(f"wrote {len(out_games)} games, {len(rows)} graded -> {WEB_DATA_DIR}")


if __name__ == "__main__":
    main()
