"""Plain-English explanations.

components()  splits a prediction into its parts (team strength, home court, rest, injuries, league trend).
why()         turns those parts into short "why the model thinks this" text for winner, line and total.
review()      writes the post-match review: what happened, why each prediction won or lost, and how the
              model adjusts afterwards.
"""
from __future__ import annotations

import numpy as np

from .model import Ratings
from .players import OFF_SHARE

REVIEW_VERSION = 3


def sgn(x: float, d: int = 1) -> str:
    s = f"{abs(x):.{d}f}"
    return s if float(s) == 0 else (f"+{s}" if x > 0 else f"-{s}")


def num(x: float, d: int = 1) -> str:
    return f"{abs(x):.{d}f}"


def score_txt(x: float) -> str:
    return f"{x:.0f}" if float(x).is_integer() else f"{x:.1f}"


# --------------------------------------------------------------------------- parts of a prediction
def components(r: Ratings, home: int, away: int, neutral: bool, rest_h: float, rest_a: float,
               miss_h: float, miss_a: float, playoff: bool = False) -> dict:
    """Home margin and total, split into named parts that add up to the model's numbers."""
    f = r.fixed()
    b2bh, b2ba = float(rest_h == 0), float(rest_a == 0)
    adv = float(np.clip(rest_h - rest_a, -2, 2))
    hca = 0.0 if neutral else f["hca"]
    oh, dh, oa, da = r.off(home), r.deff(home), r.off(away), r.deff(away)
    margin = {
        "strength": (oh + dh) - (oa + da),
        "home_court": hca,
        "rest": (f["b2b_off"] - f["b2b_def"]) * (b2bh - b2ba) + f["rest_adv"] * adv,
        "injuries": miss_a - miss_h,
    }
    total = {
        "league": 2 * (f["mu"] - f["drift"]),
        "trend": 2 * f["drift"],
        "offense": oh + oa,
        "defense": -(dh + da),
        "home_court": hca,
        "rest": (f["b2b_off"] + f["b2b_def"]) * (b2bh + b2ba),
        "injuries": (1 - 2 * OFF_SHARE) * (miss_h + miss_a),
        "playoff": 2 * f["playoff"] if playoff else 0.0,
    }
    return {"margin": {k: round(float(v), 2) for k, v in margin.items()},
            "total": {k: round(float(v), 2) for k, v in total.items()}}


SUFFIXES = {"jr.", "sr.", "jr", "sr", "ii", "iii", "iv", "v"}


def last_name(full: str) -> str:
    parts = full.split()
    while len(parts) > 1 and parts[-1].lower() in SUFFIXES:
        parts = parts[:-1]
    return parts[-1] if parts else full


def _inj_names(rows: list[dict], n: int = 3) -> str:
    out = [r for r in rows if r.get("rotation") and r.get("prob_out", 0) >= 0.35]
    out.sort(key=lambda r: -r.get("impact", 0))
    names = [f"{last_name(r['name'])} ({r['status'].lower()})" for r in out[:n]]
    if len(out) > n:
        names.append(f"{len(out) - n} more")
    return ", ".join(names)


def _mark(e: dict | None) -> str:
    if not e:
        return ""
    if e.get("strong"):
        return "★"
    if e.get("pick"):
        return "✓"
    return ""


def market_line_text(spread_home: float | None, home: dict, away: dict) -> str:
    if spread_home is None:
        return "no line"
    if spread_home == 0:
        return "pick'em"
    return f"{home['abbr']} -{num(spread_home)}" if spread_home < 0 else f"{away['abbr']} -{num(spread_home)}"


# --------------------------------------------------------------------------- why (upcoming games)
def why(home: dict, away: dict, comps: dict, margin: float, total: float, p_home: float, mkt: dict | None,
        edges: dict, inj_h: list[dict], inj_a: list[dict], book: str, thr: dict, thr_strong: dict) -> dict:
    H, A = home["abbr"], away["abbr"]
    cm, ct = comps["margin"], comps["total"]
    fav, dog = (home, away) if margin >= 0 else (away, home)
    p_fav = p_home if margin >= 0 else 1 - p_home

    # ---- winner
    s = []
    diff = home["net"] - away["net"]
    if abs(diff) < 0.5:
        s.append(f"The teams rate almost the same ({H} {sgn(home['net'])}, {A} {sgn(away['net'])} pts per game vs average).")
    else:
        better, worse = (home, away) if diff > 0 else (away, home)
        s.append(f"{better['short']} rate {sgn(better['net'])} per game vs {worse['short']} {sgn(worse['net'])}, "
                 f"so {better['abbr']} is {num(diff)} pts better on a neutral floor.")
    if cm["home_court"]:
        s.append(f"Home court adds {num(cm['home_court'])} for {H}.")
    if abs(cm["rest"]) >= 0.3:
        tired = [t["abbr"] for t in (home, away) if t.get("b2b")]
        who = H if cm["rest"] > 0 else A
        if tired:
            s.append(f"{' and '.join(tired)} on a back-to-back: rest is worth {num(cm['rest'])} to {who}.")
        else:
            s.append(f"Extra rest is worth {num(cm['rest'])} to {who}.")
    ih, ia = _inj_names(inj_h), _inj_names(inj_a)
    if ih or ia or abs(cm["injuries"]) >= 0.3:
        parts = []
        if ih:
            parts.append(f"{H} without {ih}")
        if ia:
            parts.append(f"{A} without {ia}")
        net = cm["injuries"]
        tail = "they roughly cancel out" if abs(net) < 0.5 else f"net effect {num(net)} pts to {H if net > 0 else A}"
        s.append(f"Injuries: {'; '.join(parts) or 'minor'} - {tail}.")
    if abs(cm.get("self_correction", 0)) >= 0.2:
        sc = cm["self_correction"]
        s.append(f"Self-correction from its recent misses: {num(sc)} to {H if sc > 0 else A}.")
    s.append(f"Expected result: {fav['abbr']} by {num(margin)}, which makes a {p_fav * 100:.0f}% win chance.")
    if mkt and mkt.get("ml_home_prob") is not None:
        mp = mkt["ml_home_prob"] if margin >= 0 else 1 - mkt["ml_home_prob"]
        s.append(f"{book} gives {fav['abbr']} {mp * 100:.0f}%.")
        e = edges.get("ml")
        if e and e.get("pick"):
            s.append(f"The model rates {e['side']} {e['edge'] * 100:.0f}% higher than {book} does "
                     f"({_mark(e)} {'big gap' if e.get('strong') else 'gap'}), so its value side is {e['side']}"
                     f"{f' at {e['price']:.2f}' if e.get('price') else ''}.")
    winner = " ".join(s)

    # ---- line
    e = edges.get("spread")
    model_line = f"{fav['abbr']} -{num(margin)}" if abs(margin) >= 0.05 else "pick'em"
    if not mkt or mkt.get("spread_home") is None or not e:
        line = f"Model line {model_line}. {book} has not posted a line yet."
    else:
        L = mkt["spread_home"]
        mf, mo = (home, away) if L <= 0 else (away, home)
        model_mf = margin if mf is home else -margin  # model margin for the market favourite
        d = model_mf - abs(L)
        mf_lose = model_mf < 0
        if d >= 0:
            rel = f"expects {mf['short']} to win by {num(d)} more than {book}'s line"
        elif mf_lose:
            rel = f"has {mf['short']} losing, {num(d)} pts away from {book}'s line"
        else:
            rel = f"expects {mf['short']} to win by {num(d)} less than {book}'s line"
        mark = _mark(e)
        label = (f"★ big gap (at least {thr_strong['spread']:g} pts)" if mark == "★" else
                 f"✓ gap (at least {thr['spread']:g} pts)" if mark == "✓" else
                 f"small gap ({e['edge_pts']} pts), no mark: just a lean")
        line = (f"Model line {model_line}; {book} {market_line_text(L, home, away)}. The model {rel}, so its side is "
                f"{e['side']} {sgn(e['line']) if e['line'] else 'pk'} (it gives that {e['prob'] * 100:.0f}% to cover). {label[0].upper() + label[1:]}.")
        if mark == "★":
            line += " Big gaps often mean the market knows something the model doesn't (late injury news, rest), so check the news."

    # ---- total
    e = edges.get("total")
    build = (f"League-average game {ct['league']:.1f}, offenses {sgn(ct['offense'])} ({H} offense {sgn(home['off'])}, {A} offense {sgn(away['off'])}), "
             f"defenses {sgn(ct['defense'])} ({H} defense {sgn(-home['def'])}, {A} defense {sgn(-away['def'])}; a good defense lowers the total), "
             f"recent league scoring trend {sgn(ct['trend'])}")
    extra = ct["home_court"] + ct["rest"]
    if abs(extra) >= 0.1:
        build += f", home/rest {sgn(extra)}"
    if abs(ct["injuries"]) >= 0.1:
        build += f", injuries {sgn(ct['injuries'])}"
    if ct.get("playoff"):
        build += f", playoff pace {sgn(ct['playoff'])}"
    if abs(ct.get("self_correction", 0)) >= 0.2:
        build += f", self-correction {sgn(ct['self_correction'])}"
    build += f" = {total:.1f}."
    if not mkt or mkt.get("total") is None or not e:
        tot = f"Model total {total:.1f}. {book} has not posted a total yet. {build}"
    else:
        mark = _mark(e)
        label = (f"★ big gap (at least {thr_strong['total']:g} pts)" if mark == "★" else
                 f"✓ gap (at least {thr['total']:g} pts)" if mark == "✓" else "small gap, no mark: just a lean")
        tot = (f"Model {total:.1f} vs {book} {e['line']:g}, so it leans {e['side']} by {e['edge_pts']} pts "
               f"({e['prob'] * 100:.0f}% by its numbers); {label}. How it got there: {build}")
    return {"winner": winner, "line": line, "total": tot}


# --------------------------------------------------------------------------- post-match review
def review(entry: dict, hs: float, as_: float, sigma: float, sat: dict, assumed: list[dict] | None,
           box: list[dict], ratings: dict, selfcheck: dict, names: dict) -> dict:
    """entry: logged pre-tip prediction. sat: regulars who actually sat out {home|away: [(pid, pts)]}.
    assumed: injuries the model priced in (None for old log entries). box: player lines with recent averages.
    ratings: {'home': (before, after), 'away': (before, after)} net ratings."""
    m, e, res = entry["model"], entry.get("edges") or {}, entry["result"]
    H, A = entry["home"], entry["away"]
    am, at = hs - as_, hs + as_
    pm, pt = m["margin"], m["total"]
    winner_team = H if am > 0 else A
    out: dict = {"v": REVIEW_VERSION}

    # ---- the three predictions
    pick = H if pm > 0 else A
    p = m["home_win_prob"] if pm > 0 else 1 - m["home_win_prob"]
    w = {"pick": pick, "prob": round(p, 3), "correct": res["winner_correct"],
         "text": f"Picked {pick} ({p * 100:.0f}%). {winner_team} won by {score_txt(abs(am))}."}
    ml = e.get("ml")
    if ml and ml.get("pick"):
        won = res.get("ml") == "win"
        w["value_bet"] = {"side": ml["side"], "price": ml.get("price"), "mark": _mark(ml), "result": res.get("ml")}
        w["text"] += (f" Value side {ml['side']}{f' @ {ml['price']:.2f}' if ml.get('price') else ''} ({_mark(ml)}): "
                      f"{'won' if won else 'lost'}.")
    out["winner"] = w

    sp = e.get("spread")
    if sp:
        v = am + (sp["line"] if sp["side_is_home"] else -sp["line"])
        v = v if sp["side_is_home"] else -v
        out["line"] = {"side": sp["side"], "line": sp["line"], "mark": _mark(sp), "result": res.get("spread"),
                       "by": round(abs(v), 1),
                       "text": (f"Side {sp['side']} {sgn(sp['line']) if sp['line'] else 'pk'}"
                                f"{' (' + _mark(sp) + ')' if _mark(sp) else ''}. {winner_team} won by {score_txt(abs(am))}, so it "
                                + ("pushed." if v == 0 else f"{'covered' if v > 0 else 'missed'} by {score_txt(abs(v))}."))}
    tt = e.get("total")
    if tt:
        v = (at - tt["line"]) * (1 if tt["side"] == "Over" else -1)
        out["total"] = {"side": tt["side"], "line": tt["line"], "mark": _mark(tt), "result": res.get("total"),
                        "by": round(abs(v), 1),
                        "text": (f"Side {tt['side']} {tt['line']:g}{' (' + _mark(tt) + ')' if _mark(tt) else ''}. "
                                 f"Final total {score_txt(at)}, so it " +
                                 ("pushed." if v == 0 else f"{'won' if v > 0 else 'lost'} by {score_txt(abs(v))}."))}

    # ---- why it went that way
    why_lines = []
    miss = am - pm
    size = ("very close to the prediction" if abs(miss) <= 4 else
            f"a normal miss (two-thirds of NBA games land within about {sigma:.0f} pts of a prediction)" if abs(miss) <= sigma else
            "a big miss")
    why_lines.append(f"Predicted {H} {score_txt(round(m['home_pts'], 1))}-{score_txt(round(m['away_pts'], 1))} {A}; "
                     f"final {H} {score_txt(hs)}-{score_txt(as_)} {A}. The margin was off by {num(miss)} pts: {size}.")
    dh, da = hs - m["home_pts"], as_ - m["away_pts"]
    big = (H, dh, m["home_pts"], hs) if abs(dh) >= abs(da) else (A, da, m["away_pts"], as_)
    if abs(big[1]) >= 6:
        other = (A, da) if big[0] == H else (H, dh)
        why_lines.append(f"Most of the difference came from {big[0]} scoring {score_txt(big[3])} vs {big[2]:.0f} expected "
                         f"({sgn(big[1], 0)}); {other[0]} was {sgn(other[1], 0)} vs expected.")

    def nm(pid):
        return names.get(pid, f"#{pid}")

    surprise_out, surprise_in = [], []
    side_abbr = {"home": H, "away": A}
    if assumed is not None:
        expected_out = {a["athlete_id"]: a for a in assumed if a.get("athlete_id") and a.get("prob_out", 0) >= 0.5}
        for side in ("home", "away"):
            for pid, val in sat.get(side, []):
                if pid not in expected_out and val >= 1.0:
                    surprise_out.append((side_abbr[side], nm(pid), val))
        played = {b["athlete_id"]: b for b in box if b["played"]}
        for pid, a in expected_out.items():
            if pid in played:
                b = played[pid]
                surprise_in.append((a["team"], a["name"], a["status"], b["min"], b["pts"]))
        for t, n, v in surprise_out:
            why_lines.append(f"Surprise absence: {n} ({t}) didn't play and wasn't listed as out (worth about {v:.1f} pts to {t}).")
        for t, n, st, mins, pts in surprise_in:
            why_lines.append(f"{n} ({t}) was listed {st.lower()} but played {mins:.0f} min ({pts:.0f} pts).")
    else:
        for side in ("home", "away"):
            sat_side = [(nm(pid), v) for pid, v in sat.get(side, []) if v >= 1.0]
            if sat_side:
                txt = ", ".join(n for n, _ in sat_side[:4])
                why_lines.append(f"{side_abbr[side]} played without {txt} (expected injury cost {m['injury_' + side]:.1f} pts, "
                                 f"actual absences worth about {sum(v for _, v in sat_side):.1f}).")

    stand = sorted([b for b in box if b["played"] and b.get("avg_pts") is not None and (b.get("avg_min") or 0) >= 15],
                   key=lambda b: -abs(b["pts"] - b["avg_pts"]))
    for b in stand[:2]:
        d = b["pts"] - b["avg_pts"]
        if abs(d) >= 10:
            why_lines.append(f"{b['name']} ({b['team']}) scored {b['pts']:.0f}, {num(d, 0)} {'above' if d > 0 else 'below'} "
                             f"his recent average of {b['avg_pts']:.0f}.")
    if len(why_lines) == 1 and abs(miss) > 4:
        why_lines.append("No single cause stands out: shooting streaks and late-game swings move NBA results this much all the time.")
    out["why"] = why_lines

    # ---- how the model adjusts
    adj = []
    rb, ra = ratings.get("home"), ratings.get("away")
    if rb and ra:
        adj.append(f"Team ratings after this game: {H} {sgn(rb[0])} -> {sgn(rb[1])}, {A} {sgn(ra[0])} -> {sgn(ra[1])}. "
                   "Every result pulls the ratings toward what actually happened (recent games count most).")
    if surprise_out:
        adj.append("Absences that weren't on the injury report can't be priced in beforehand. "
                   "From the next game the model uses the updated report and who actually played.")
    if surprise_in:
        adj.append("Players who return are counted in full again from their next game.")
    if any(abs(b["pts"] - b["avg_pts"]) >= 10 for b in stand[:2]):
        adj.append("Unusual individual games nudge that player's value, which changes how much his future absences matter.")
    raw_m = m.get("margin_raw", pm)
    raw_t = m.get("total_raw", pt)
    adj.append(f"Self-check: this game's misses ({sgn(am - raw_m)} on the home margin, {sgn(at - raw_t)} on the total) go into the "
               "model's error log. If its recent predictions lean one way on average, new predictions are shifted back "
               "(see the self-check on the Performance page).")
    adj.append("Every Monday the model also re-tunes its settings on the last 12 months of games, this one included.")
    out["adjust"] = adj
    return out
