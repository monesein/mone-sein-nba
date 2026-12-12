import { bookName, meta } from "@/lib/data";

export const metadata = { title: "How it works · Court Edge" };

export default function How() {
  const p = meta.params;
  return (
    <>
      <h1>How it works</h1>
      <p className="subhead">A plain-English tour of the model, the data and its limits.</p>
      <div className="grid grid-2">
        <div className="panel">
          <h3>1. Team ratings</h3>
          <p className="small muted">
            Every finished game from this season and last is used to rate each team&apos;s offense (points it scores above average) and defense
            (points it holds opponents below average). Ratings are adjusted for opponent strength, home court and back-to-backs. A game from{" "}
            {Math.round(p.half_life_days)} days ago counts half as much as last night&apos;s.
          </p>
        </div>
        <div className="panel">
          <h3>2. Injuries</h3>
          <p className="small muted">
            Each rotation player gets a value from his recent box scores (game score per 36 minutes above a replacement player, scaled by
            minutes). When a player is listed Out, Doubtful or Questionable, his value is taken off his team, weighted by how likely he is to sit.
            Historical ratings are corrected the same way, so a team that played without its star still gets full credit once he&apos;s back.
          </p>
        </div>
        <div className="panel">
          <h3>3. Winner, line and total</h3>
          <p className="small muted">
            The model projects each team&apos;s points. The difference is the line, the sum is the total, and the win chance comes from how
            far the margin usually lands from the projection (about ±{p.margin_sigma?.toFixed(0)} pts). Margins over 10 points are common in the NBA.
          </p>
        </div>
        <div className="panel">
          <h3>4. Comparing with {bookName(meta)}</h3>
          <p className="small muted">
            {bookName(meta)} odds for the winner, line and total come from The Odds API. A bet is marked ✓ when the model and the odds disagree
            by at least {meta.thresholds.spread} pts (line), {meta.thresholds.total} pts (total) or {Math.round(meta.thresholds.ml * 100)}% (win
            chance), and ★ when the gap is about half as big again. Testing found these gaps did not win often enough to beat the bookmaker&apos;s margin.
          </p>
        </div>
        <div className="panel">
          <h3>Data sources (all free)</h3>
          <ul className="small muted" style={{ paddingLeft: 18, margin: 0 }}>
            <li>ESPN public feeds: schedule, scores, box scores, injury report, team news, US closing lines for testing</li>
            <li>The Odds API free tier: {bookName(meta)} odds (500 credits a month, about 3 per update)</li>
            <li>Refreshed automatically several times each morning (Australian time) before games tip off</li>
            <li>Every Monday the model re-tunes its settings on the last 12 months of games, so it keeps up as the league changes</li>
            <li>Self-check: after each game the model logs its own miss. If its recent predictions lean one way on average (for
              example totals too low), new predictions are shifted back. Each part stays on only if it improved the backtest</li>
          </ul>
        </div>
        <div className="panel">
          <h3>Limits to keep in mind</h3>
          <ul className="small muted" style={{ paddingLeft: 18, margin: 0 }}>
            <li>Late scratches after the last update are missed. Check news close to tip-off.</li>
            <li>Player values use box scores only, so defense-first players are undervalued.</li>
            <li>Trades, new coaches and playing-time changes take a few games to show up.</li>
            <li>The market already knows most of this. Testing shows the model has not beaten closing lines.</li>
          </ul>
        </div>
      </div>
    </>
  );
}
