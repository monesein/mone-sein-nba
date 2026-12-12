import Slate from "@/components/Slate";
import LocalTime from "@/components/LocalTime";
import { bookName, games, meta } from "@/lib/data";

export default function Home() {
  const au = meta.odds_source === "au";
  const book = bookName(meta);
  const t = meta.thresholds;
  const s = meta.thresholds_strong ?? { spread: 1.5 * t.spread, total: 1.5 * t.total, ml: 1.6 * t.ml };
  return (
    <>
      <h1>Upcoming games</h1>
      <p className="subhead">
        {meta.season} season · updated <LocalTime iso={meta.generated_at} /> ·{" "}
        {au ? <span className="chip good">{book} odds</span> : <span className="chip gold">US market lines (add an Odds API key for AU odds)</span>}
      </p>
      <div className="note" style={{ marginBottom: 18 }}>
        Each card shows the model&apos;s projected score, win chance, line and total next to {au ? `${book}'s` : "the bookmaker"} odds.{" "}
        <strong>✓ green</strong> = the model disagrees with the odds by at least {t.spread} pts on the line, {t.total} pts on the total or{" "}
        {Math.round(t.ml * 100)}% on win chance. <strong>★ gold</strong> = a bigger gap ({s.spread} pts, {s.total} pts or {Math.round(s.ml * 100)}%).
        A gap is not an edge: in testing, flagged bets of every size lost money overall. Open &ldquo;Why these predictions&rdquo; on any
        card for the reasoning, and see Performance for how every past prediction turned out.
      </div>
      <Slate
        games={games.map((g) => ({
          ...g,
          comps: undefined,
          news: { home: [], away: [] },
          market: g.market ? { ...g.market, books: [] } : null,
          injuries: {
            home: g.injuries.home.map((i) => ({ ...i, long: "" })),
            away: g.injuries.away.map((i) => ({ ...i, long: "" })),
          },
        }))}
      />
    </>
  );
}
