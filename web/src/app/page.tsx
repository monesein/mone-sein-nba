import Slate from "@/components/Slate";
import LocalTime from "@/components/LocalTime";
import { games, meta } from "@/lib/data";

export default function Home() {
  const au = meta.odds_source === "au";
  return (
    <>
      <h1>Upcoming games</h1>
      <p className="subhead">
        {meta.season} season · updated <LocalTime iso={meta.generated_at} /> ·{" "}
        {au ? <span className="chip good">Australian bookmaker odds</span> : <span className="chip gold">US market lines (add an Odds API key for AU odds)</span>}
      </p>
      <div className="note" style={{ marginBottom: 18 }}>
        Each card shows the model&apos;s projected score, win chance, line and total next to the bookmaker market. A highlighted cell means the
        model disagrees with the market by at least {meta.thresholds.spread} pts on the line, {meta.thresholds.total} pts on the total, or{" "}
        {Math.round(meta.thresholds.ml * 100)}% on win chance (★ = big gap). A gap is not a guaranteed edge. See Performance for the track record.
      </div>
      <Slate
        games={games.map((g) => ({
          ...g,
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
