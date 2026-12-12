import Link from "next/link";
import LocalTime from "@/components/LocalTime";
import { ResultChips, ReviewBody } from "@/components/Review";
import { bookName, bt, meta, pct, record, reviews, signed } from "@/lib/data";
import type { BetRecord, EdgeRow } from "@/lib/types";

export const metadata = { title: "Performance · Court Edge" };

const AU_DAY: Intl.DateTimeFormatOptions = { timeZone: "Australia/Sydney", weekday: "long", day: "numeric", month: "long" };

const wl = (r?: BetRecord) => (r ? `${r.wins}-${r.losses}${r.pushes ? `-${r.pushes}` : ""}` : "–");
const roi = (r?: BetRecord) => (r?.roi == null ? "–" : `${signed(r.roi * 100, 1)}%`);

function BetTile({ label, r, sub }: { label: string; r?: BetRecord; sub?: string }) {
  const n = r ? r.wins + r.losses : 0;
  return (
    <div className="tile">
      <div className="tile-label">{label}</div>
      <div className="tile-value num">{n ? wl(r) : "–"}</div>
      <div className="tile-sub">
        {n ? <>Won {pct(r!.win_pct, 0)} · <span className={(r!.roi ?? 0) >= 0 ? "pos" : "neg"}>{roi(r)} per $1</span></> : "No bets yet"}
        {sub ? <> · {sub}</> : null}
      </div>
    </div>
  );
}

function BandTable({ band }: { band: "all" | "check" | "star" }) {
  const b = bt.all.bands;
  if (!b) return null;
  const rows = [
    ...(band === "all" ? [] : [{ k: "Winner (value side)", r: b.ml?.[band], price: "real closing prices; mostly underdogs, so a lower win % can still pay" }]),
    { k: "Line", r: b.spread[band], price: "standard 1.91 price" },
    { k: "Total", r: b.total[band], price: "standard 1.91 price" },
  ];
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Backtest ({bt.all.games} games)</th><th className="r">Bets</th><th className="r">W-L</th><th className="r">Win %</th><th className="r">Return per $1</th><th>Priced at</th></tr></thead>
        <tbody>
          {rows.map(({ k, r, price }) => (
            <tr key={k}>
              <td>{k}</td><td className="r num">{r?.bets ?? "–"}</td><td className="r num">{wl(r)}</td>
              <td className="r num">{pct(r?.win_pct, 1)}</td>
              <td className={`r num ${(r?.roi ?? 0) >= 0 ? "pos" : "neg"}`}>{roi(r)}</td>
              <td className="small muted">{price}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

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
  const L = record.live;
  const S = L.sections;
  const t = meta.thresholds;
  const ts = meta.thresholds_strong ?? { spread: 4.5, total: 6, ml: 0.08 };
  const book = bookName(meta);
  const sc = record.self_check;
  const scb = bt.self_correction;

  // Match reviews, newest first, grouped by Australian (Sydney) date, last 30 days.
  const cutoff = new Date(meta.generated_at).getTime() - 30 * 86400e3;
  const days: { day: string; rows: typeof record.games }[] = [];
  for (const g of record.games.filter((g) => new Date(g.date_utc).getTime() >= cutoff)) {
    const day = new Date(g.date_utc).toLocaleDateString("en-AU", AU_DAY);
    if (days.at(-1)?.day !== day) days.push({ day, rows: [] });
    days.at(-1)!.rows.push(g);
  }

  return (
    <>
      <h1>Performance</h1>
      <p className="subhead">
        How every prediction turned out, split into three groups so you can see what each kind of pick is worth. &ldquo;Live&rdquo; is
        this season&apos;s real predictions, saved before tip-off and checked against the final score. &ldquo;Backtest&rdquo; is the same
        model replayed on {a.games} past games it had not seen, against the closing lines.
      </p>

      <h2>How to read this page</h2>
      <div className="legend">
        <div className="tile">
          <b>Normal prediction (lean)</b>
          <span className="small">For every game the model picks a winner, a side of the line and Over/Under, purely from its own numbers.
            The &ldquo;winner %&rdquo; below counts <strong>every game</strong>, marked or not.</span>
        </div>
        <div className="tile">
          <b><span className="pos">✓</span> Green tick</b>
          <span className="small">The model disagrees with {book} by a fair amount: at least {t.spread} pts on the line, {t.total} pts on
            the total, or {Math.round(t.ml * 100)}% on the win chance, but less than the ★ level.</span>
        </div>
        <div className="tile">
          <b><span style={{ color: "var(--gold, #f5c451)" }}>★</span> Gold star</b>
          <span className="small">A big disagreement: at least {ts.spread} pts on the line, {ts.total} pts on the total, or
            {" "}{Math.round(ts.ml * 100)}% on the win chance. ✓ and ★ are separate groups here, so no bet is counted twice.</span>
        </div>
        <div className="tile">
          <b>Breaking even</b>
          <span className="small">Line and total bets pay about 1.91, so you need to win <strong>52.4%</strong> to break even. Winner bets
            are priced individually; &ldquo;return per $1&rdquo; already accounts for the price.</span>
        </div>
      </div>

      {/* ---------------- section 1 */}
      <div className="sec-head"><h2>1 · Normal predictions</h2><span className="chip">every game</span></div>
      <p className="sec-note">
        The model&apos;s own call on every game, whether or not it disagrees with {book}. The line and total records are what you would
        get betting the model&apos;s side every single game.
      </p>
      {L.games ? (
        <div className="tiles">
          <div className="tile">
            <div className="tile-label">Winner picked right</div>
            <div className="tile-value num">{pct(L.winner.correct / L.winner.games, 1)}</div>
            <div className="tile-sub">{L.winner.correct} of {L.winner.games} games · backtest {pct(a.model_winner_acc, 1)}</div>
          </div>
          <BetTile label="Line, model's side every game" r={S.all.spread} />
          <BetTile label="Total, model's side every game" r={S.all.total} />
          <div className="tile">
            <div className="tile-label">Average miss (live)</div>
            <div className="tile-value num">{L.margin_mae} pts</div>
            <div className="tile-sub">margin ({book} line {L.market_margin_mae}) · total {L.total_mae} ({book} {L.market_total_mae})</div>
          </div>
        </div>
      ) : (
        <div className="panel muted">Live tracking starts once the first predicted games finish.</div>
      )}
      <div style={{ marginTop: 10 }}><BandTable band="all" /></div>

      {/* ---------------- section 2 */}
      <div className="sec-head"><h2>2 · <span className="pos">✓</span> Green-tick picks</h2><span className="chip">medium gap with {book}</span></div>
      <p className="sec-note">Only bets marked ✓ before the game, at the {book} price shown at the time.</p>
      <div className="tiles">
        <BetTile label="Winner bets ✓" r={S.check.ml} />
        <BetTile label="Line bets ✓" r={S.check.spread} />
        <BetTile label="Total bets ✓" r={S.check.total} />
      </div>
      <div style={{ marginTop: 10 }}><BandTable band="check" /></div>

      {/* ---------------- section 3 */}
      <div className="sec-head"><h2>3 · <span style={{ color: "var(--gold, #f5c451)" }}>★</span> Star picks</h2><span className="chip">big gap with {book}</span></div>
      <p className="sec-note">Only bets marked ★ before the game. A bigger gap means the model disagrees more, not that it is more likely to be right.</p>
      <div className="tiles">
        <BetTile label="Winner bets ★" r={S.star.ml} />
        <BetTile label="Line bets ★" r={S.star.spread} />
        <BetTile label="Total bets ★" r={S.star.total} />
      </div>
      <div style={{ marginTop: 10 }}><BandTable band="star" /></div>

      <div className="warn" style={{ marginTop: 14 }}>
        Live samples are small: {L.games} games so far, and a dozen bets can swing either way by luck alone. The backtest is the better
        guide, and there none of the three groups made money against closing lines. Treat ✓ and ★ as &ldquo;worth a closer look&rdquo;,
        not as bets.
      </div>

      {/* ---------------- self-learning */}
      <h2>Does it learn from its mistakes?</h2>
      <div className="panel" style={{ display: "grid", gap: 10, fontSize: 14, lineHeight: 1.55 }}>
        <div><strong>After every game:</strong> team ratings are re-fitted with the new result (recent games count most), and each
          player&apos;s value is updated from his box score, so what an absence is worth changes too.</div>
        <div><strong>Every Monday:</strong> the settings (how fast old games fade, how much last season counts, how much injuries matter)
          are re-tuned on the last 12 months of results, keeping whatever predicted best.</div>
        <div>
          <strong>Self-check (new):</strong> the model keeps a log of its own misses. If its last {scb?.window ?? 200} predictions lean
          one way on average, new predictions are shifted back by that amount (scaled down while there are few games).
          {sc ? (
            <> Right now, over its last {sc.n} logged games, it has been {signed(sc.margin_bias)} pts on home margins and
              {" "}{signed(sc.total_bias)} on totals (actual minus predicted). Current shift: margin{" "}
              <strong>{sc.margin_on ? signed(sc.margin_applied) : "off"}</strong>, total{" "}
              <strong>{sc.total_on ? signed(sc.total_applied) : "off"}</strong>.</>
          ) : null}
        </div>
        {scb ? (
          <div className="small muted">
            Tested honestly on the backtest, using only earlier games each day: margin miss {scb.margin_mae_without} →{" "}
            {scb.margin_mae_with} pts ({scb.margin_on ? "kept on" : "made it worse, so it is switched off"}); total miss{" "}
            {scb.total_mae_without} → {scb.total_mae_with} pts ({scb.total_on ? "kept on" : "made it worse, so it is switched off"}).
            The effect is small. Most misses are just basketball randomness that no correction can remove.
          </div>
        ) : null}
      </div>

      {/* ---------------- reviews */}
      <h2>Match reviews</h2>
      <p className="sec-note">
        Every finished game from the last 30 days (Sydney dates). Tap a game to see why the model predicted what it did, what actually
        happened, and how it adjusts. Chips: Winner = straight-up pick; Value = the winner bet when it was ✓/★; Line and Total = the
        model&apos;s side.
      </p>
      {days.length ? (
        days.map(({ day, rows }) => (
          <div key={day}>
            <div className="rv-day">{day}</div>
            <div className="rv-list">
              {rows.map((g) => {
                const r = reviews[String(g.id)];
                return (
                  <details className="rv" key={g.id}>
                    <summary>
                      <span className="rv-teams">
                        {g.away} {g.away_score} @ {g.home} {g.home_score}
                        <span className="small muted"> · predicted {g.pred_away.toFixed(0)}-{g.pred_home.toFixed(0)}</span>
                      </span>
                      <ResultChips row={g} />
                    </summary>
                    {r?.review ? <ReviewBody r={r} /> : <div className="rv-body muted">Review not available.</div>}
                    <div className="rv-body"><Link href={`/game/${g.id}`}>Open full game page →</Link></div>
                  </details>
                );
              })}
            </div>
          </div>
        ))
      ) : (
        <div className="panel muted">No finished games yet.</div>
      )}

      {/* ---------------- backtest details */}
      <h2>More test details</h2>
      <p className="subhead">
        Backtest on {bt.tested_on}: each month was predicted with settings tuned only on the 12 months before it, the same way the live
        model re-tunes every Monday.
      </p>
      <div className="tiles">
        <div className="tile"><div className="tile-label">Winner accuracy</div><div className="tile-value num">{pct(a.model_winner_acc, 1)}</div><div className="tile-sub">Market favourite: {pct(a.market_winner_acc, 1)}</div></div>
        <div className="tile"><div className="tile-label">Avg margin miss</div><div className="tile-value num">{a.model_margin_mae} pts</div><div className="tile-sub">Closing line: {a.market_margin_mae} pts</div></div>
        <div className="tile"><div className="tile-label">Avg total miss</div><div className="tile-value num">{a.model_total_mae} pts</div><div className="tile-sub">Closing total: {a.market_total_mae} pts</div></div>
        <div className="tile"><div className="tile-label">Win-chance log loss</div><div className="tile-value num">{a.model_logloss}</div><div className="tile-sub">Lower is better (coin flip = 0.693)</div></div>
      </div>
      <h3 style={{ marginTop: 16 }}>Results by gap size (cumulative: &ldquo;at least&rdquo;)</h3>
      <div className="grid grid-3">
        <EdgeTable title="Line vs closing line" rows={a.spread_by_edge} unit="pts" />
        <EdgeTable title="Total vs closing total" rows={a.total_by_edge} unit="pts" />
        <EdgeTable title="Winner vs closing price" rows={a.moneyline_by_edge} unit="%" />
      </div>

      <h3 style={{ marginTop: 16 }}>By season</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Season</th><th className="r">Games</th><th className="r">Winner acc.</th><th className="r">Margin miss</th><th className="r">Market margin miss</th><th className="r">Without injury adj.</th><th className="r">Total miss</th><th className="r">Market total miss</th></tr></thead>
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

      <h3 style={{ marginTop: 16 }}>Are the win chances honest?</h3>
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
          <h3 style={{ marginTop: 16 }}>How the settings changed</h3>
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
