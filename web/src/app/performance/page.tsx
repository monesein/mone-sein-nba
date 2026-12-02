import LocalTime from "@/components/LocalTime";
import { bt, line, pct, record, signed } from "@/lib/data";
import type { EdgeRow, Record3 } from "@/lib/types";

export const metadata = { title: "Performance · Court Edge" };

const rec = (r: Record3) => {
  const n = r.wins + r.losses;
  return { text: `${r.wins}-${r.losses}${r.pushes ? `-${r.pushes}` : ""}`, pct: n ? r.wins / n : null };
};

function EdgeTable({ title, rows, unit }: { title: string; rows?: EdgeRow[]; unit: string }) {
  if (!rows) return null;
  return (
    <div>
      <h3>{title}</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Gap at least</th><th className="r">Bets</th><th className="r">Win %</th><th className="r">Return per bet</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.min_edge}>
                <td className="num">{unit === "%" ? `${Math.round(r.min_edge * 100)}%` : `${r.min_edge} pts`}</td>
                <td className="r num">{r.bets}</td>
                <td className="r num">{pct(r.win_pct, 1)}</td>
                <td className={`r num ${(r.roi ?? 0) >= 0 ? "pos" : "neg"}`}>{r.roi == null ? "–" : `${signed(r.roi * 100, 1)}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Performance() {
  const a = bt.all;
  const live = record;
  return (
    <>
      <h1>Performance</h1>
      <p className="subhead">How the model has done. It is tested only on games it had not seen, compared with the closing bookmaker lines.</p>

      <h2>Live tracking this season</h2>
      {live.winner.games ? (
        <div className="tiles">
          <div className="tile"><div className="tile-label">Winners picked</div><div className="tile-value num">{pct(live.winner.correct / live.winner.games, 1)}</div><div className="tile-sub">{live.winner.correct}/{live.winner.games} games</div></div>
          {(["spread", "total", "ml"] as const).map((k) => {
            const r = rec(live.picks[k]);
            return (
              <div className="tile" key={k}>
                <div className="tile-label">{k === "ml" ? "Winner bets" : k === "spread" ? "Line bets" : "Total bets"} (flagged gaps)</div>
                <div className="tile-value num">{r.text}</div>
                <div className="tile-sub">{pct(r.pct, 1)} · all leans {rec(live.all_leans[k]).text}</div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="panel muted">Tracking starts once the first predicted games finish. Every prediction made before tip-off is saved and checked against the result.</div>
      )}

      {live.recent.length ? (
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table>
            <thead><tr><th>Game</th><th>Date</th><th className="r">Score</th><th className="r">Model margin</th><th>Winner</th><th>Line</th><th>Total</th></tr></thead>
            <tbody>
              {live.recent.slice(0, 30).map((x) => (
                <tr key={x.event_id}>
                  <td>{x.away} @ {x.home}</td>
                  <td className="small muted"><LocalTime iso={x.date_utc} /></td>
                  <td className="r num">{x.result.away_score}-{x.result.home_score}</td>
                  <td className="r num">{signed(x.model.margin)}</td>
                  <td className={x.result.winner_correct ? "pos" : "neg"}>{x.result.winner_correct ? "✓" : "✗"}</td>
                  <td className={x.result.spread === "win" ? "pos" : x.result.spread === "loss" ? "neg" : "muted"}>{x.edges.spread ? `${x.edges.spread.side} ${line(x.edges.spread.line)} ${x.edges.spread.pick ? "★" : ""} · ${x.result.spread}` : "–"}</td>
                  <td className={x.result.total === "win" ? "pos" : x.result.total === "loss" ? "neg" : "muted"}>{x.edges.total ? `${x.edges.total.side} ${x.edges.total.line} ${x.edges.total.pick ? "★" : ""} · ${x.result.total}` : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      <h2>Backtest ({bt.tested_on}, {a.games} games)</h2>
      <p className="subhead">
        Each month was predicted with settings tuned only on the 12 months of games before it, the same way the live model re-tunes
        itself every Monday. No game was predicted by settings that had already seen it.
      </p>
      <div className="tiles">
        <div className="tile"><div className="tile-label">Winner accuracy</div><div className="tile-value num">{pct(a.model_winner_acc, 1)}</div><div className="tile-sub">Market favourite: {pct(a.market_winner_acc, 1)}</div></div>
        <div className="tile"><div className="tile-label">Avg margin error</div><div className="tile-value num">{a.model_margin_mae} pts</div><div className="tile-sub">Closing line: {a.market_margin_mae} pts</div></div>
        <div className="tile"><div className="tile-label">Avg total error</div><div className="tile-value num">{a.model_total_mae} pts</div><div className="tile-sub">Closing total: {a.market_total_mae} pts</div></div>
        <div className="tile"><div className="tile-label">Win-chance log loss</div><div className="tile-value num">{a.model_logloss}</div><div className="tile-sub">Lower is better (coin flip = 0.693)</div></div>
      </div>

      <div className="warn" style={{ marginTop: 14 }}>
        The model gets close to the closing lines, but betting every gap against them would have lost money in testing. At standard
        prices (about 1.91) you need to win 52.4% just to break even. Closing lines are the sharpest version of the market. Earlier
        lines and slower Australian books can be softer, which is where any real edge would come from. Treat flagged gaps as a starting point
        for your own research, not as bets.
      </div>

      <div className="grid grid-3" style={{ marginTop: 14 }}>
        <EdgeTable title="Line bets vs closing line" rows={a.spread_by_edge} unit="pts" />
        <EdgeTable title="Total bets vs closing total" rows={a.total_by_edge} unit="pts" />
        <EdgeTable title="Winner bets vs closing price" rows={a.moneyline_by_edge} unit="%" />
      </div>

      <h2>By season</h2>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Season</th><th className="r">Games</th><th className="r">Winner acc.</th><th className="r">Margin error</th><th className="r">Market margin error</th><th className="r">Without injury adj.</th><th className="r">Total error</th><th className="r">Market total error</th></tr></thead>
          <tbody>
            {Object.entries(bt.seasons).map(([s, r]) => (
              <tr key={s}>
                <td>{s}</td><td className="r num">{r.games}</td><td className="r num">{pct(r.model_winner_acc, 1)}</td>
                <td className="r num">{r.model_margin_mae}</td><td className="r num">{r.market_margin_mae}</td><td className="r num">{r.no_injury_margin_mae ?? "–"}</td>
                <td className="r num">{r.model_total_mae}</td><td className="r num">{r.market_total_mae}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Are the win chances honest?</h2>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Model said</th><th className="r">Games</th><th className="r">Avg predicted</th><th className="r">Actually won</th></tr></thead>
          <tbody>
            {bt.calibration.map((c) => (
              <tr key={c.bucket}><td>{c.bucket}</td><td className="r num">{c.games}</td><td className="r num">{pct(c.predicted, 1)}</td><td className="r num">{pct(c.actual, 1)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {bt.monthly_settings?.length ? (
        <>
          <h2>How the settings changed</h2>
          <p className="subhead">What the monthly re-tune picked. Memory = after how many days an old game counts half. Injury weight = how much a missing player&apos;s value is trusted.</p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Month</th><th className="r">Games</th><th className="r">Memory (days)</th><th className="r">Last season counts</th><th className="r">Injury weight</th></tr></thead>
              <tbody>
                {bt.monthly_settings.map((m) => (
                  <tr key={m.month}>
                    <td>{m.month}</td><td className="r num">{m.games}</td><td className="r num">{m.half_life_days}</td>
                    <td className="r num">{pct(m.prior_season_weight)}</td><td className="r num">{m.injury_k}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
      <p className="small muted" style={{ marginTop: 10 }}>Backtest generated <LocalTime iso={bt.generated_at} />. Settings tuned on {bt.tuned_on}.</p>
    </>
  );
}
