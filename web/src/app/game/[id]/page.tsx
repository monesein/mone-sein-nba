import Link from "next/link";
import { notFound } from "next/navigation";
import LocalTime from "@/components/LocalTime";
import { marketSpreadText, spreadText } from "@/components/GameCard";
import { ResultChips, ReviewBody } from "@/components/Review";
import { bookName, games, getGame, getReview, line, meta, pct, price, reviews, signed } from "@/lib/data";
import type { Edge, Game, GameReview, Injury, News, TeamSide } from "@/lib/types";

export function generateStaticParams() {
  const ids = new Set([...games.map((g) => String(g.id)), ...Object.keys(reviews)]);
  return [...ids].map((id) => ({ id }));
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }) {
  const id = (await params).id;
  const g = getGame(id);
  const r = getReview(id);
  if (!g && r) return { title: `${r.away.abbr} @ ${r.home.abbr} review · Court Edge` };
  return { title: g ? `${g.away.abbr} @ ${g.home.abbr} · Court Edge` : "Game · Court Edge" };
}

function EdgeBox({ title, e, text }: { title: string; e?: Edge; text: string }) {
  if (!e) return <div className="tile"><div className="tile-label">{title}</div><div className="tile-value">–</div><div className="tile-sub">No market yet</div></div>;
  return (
    <div className="tile" style={e.pick ? { borderColor: e.strong ? "var(--gold)" : "var(--good)" } : undefined}>
      <div className="row between">
        <span className="tile-label">{title}</span>
        {e.pick ? <span className={`chip ${e.strong ? "gold" : "good"}`}>{e.strong ? "Big gap" : "Gap"}</span> : <span className="chip">Lean</span>}
      </div>
      <div className="tile-value num" style={{ fontSize: 20 }}>{text}</div>
      <div className="tile-sub">
        Model chance {pct(e.prob)}
        {e.market_prob != null ? ` vs market ${pct(e.market_prob)}` : ""}
        {e.edge_pts != null ? ` · gap ${e.edge_pts} pts` : ""}
      </div>
      {e.price ? <div className="tile-sub">{e.book} price {e.price.toFixed(2)}{e.ev != null ? ` · EV ${signed(e.ev * 100, 1)}%` : ""}</div> : null}
    </div>
  );
}

function InjuryTable({ team, rows }: { team: TeamSide; rows: Injury[] }) {
  return (
    <div className="panel">
      <h3>{team.short} injuries</h3>
      {rows.length ? (
        <div style={{ display: "grid", gap: 10 }}>
          {rows.map((i) => (
            <div key={i.name} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 10 }}>
              <div className="row between wrap">
                <strong>{i.name} <span className="muted small">{i.pos}</span></strong>
                <span className="row" style={{ gap: 6 }}>
                  <span className={`chip ${i.prob_out >= 0.8 ? "bad" : "gold"}`}>{i.status}</span>
                  {i.rotation ? <span className="chip info">−{i.impact.toFixed(1)} pts</span> : <span className="chip">Not in rotation</span>}
                </span>
              </div>
              <div className="small muted" style={{ marginTop: 4 }}>{i.long || i.short}</div>
              {i.mpg ? <div className="small muted">{i.mpg} min/g · {i.gs36} game score per 36 · full value {i.value.toFixed(1)} pts</div> : null}
            </div>
          ))}
        </div>
      ) : <div className="muted small">No injuries reported.</div>}
    </div>
  );
}

function NewsList({ team, items }: { team: TeamSide; items: News[] }) {
  return (
    <div className="panel">
      <h3>{team.short} news</h3>
      {items.length ? items.map((n) => (
        <a key={n.headline} className="news-item" href={n.url ?? "#"} target="_blank" rel="noreferrer">
          <div className="h">{n.headline}</div>
          <div className="small muted">{n.published ? <LocalTime iso={n.published} /> : null} · {n.description}</div>
        </a>
      )) : <div className="muted small">No recent headlines.</div>}
    </div>
  );
}

function Books({ g }: { g: Game }) {
  const m = g.market;
  if (!m) return <div className="panel muted">{meta.odds_book ? `${meta.odds_book} hasn't` : "No bookmaker has"} posted odds for this game yet. Lines usually appear the day before.</div>;
  if (!m.books.length)
    return <div className="warn">Showing the US market ({m.provider}): line {marketSpreadText(g)}, total {m.total}. Add a free Odds API key to see Australian bookmakers.</div>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Bookmaker</th>
            <th className="r">{g.away.abbr} win</th><th className="r">{g.home.abbr} win</th>
            <th className="r">{g.home.abbr} line</th><th className="r">Over</th><th className="r">Under</th>
          </tr>
        </thead>
        <tbody>
          {m.books.map((b) => (
            <tr key={b.key}>
              <td>{b.title}</td>
              <td className="r num">{b.ml_away?.toFixed(2) ?? "–"}</td>
              <td className="r num">{b.ml_home?.toFixed(2) ?? "–"}</td>
              <td className="r num">{b.spread_home != null ? `${line(b.spread_home)} ${price(b.spread_home_price)}` : "–"}</td>
              <td className="r num">{b.total != null ? `${b.total} ${price(b.over_price)}` : "–"}</td>
              <td className="r num">{b.under_price ? `${price(b.under_price)}` : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function FinishedGame({ r }: { r: GameReview }) {
  const res = r.result;
  return (
    <>
      <Link href="/performance" className="small muted">← Performance</Link>
      <div className="panel" style={{ marginTop: 12 }}>
        <div className="hero">
          {[{ t: r.away, s: res.away_score, p: r.model.away_pts }, { t: r.home, s: res.home_score, p: r.model.home_pts }].map(({ t, s, p }, i) => (
            <div className="hero-team" key={t.abbr} style={i === 1 ? { order: 3 } : undefined}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {t.logo ? <img src={t.logo} alt="" /> : null}
              <strong>{t.abbr}</strong>
              <span className="hero-score num">{s}</span>
              <span className="small muted">predicted {p.toFixed(0)}</span>
            </div>
          ))}
          <div className="hero-mid" style={{ order: 2 }}>
            <div className="small"><LocalTime iso={r.date_utc} /></div>
            <div style={{ fontSize: 13, marginTop: 6 }}>Final</div>
          </div>
        </div>
      </div>
      <div style={{ marginTop: 12 }}><ResultChips row={r.review} /></div>
      <h2>Post-match review</h2>
      <div className="panel"><ReviewBody r={r} /></div>
    </>
  );
}

export default async function GamePage({ params }: { params: Promise<{ id: string }> }) {
  const id = (await params).id;
  const g = getGame(id);
  const rv = getReview(id);
  if (!g && rv) return <FinishedGame r={rv} />;
  if (!g) notFound();
  const m = g.model;
  const e = g.edges || {};
  const fx = meta.fixed_effects;
  return (
    <>
      <Link href="/" className="small muted">← All games</Link>
      <div className="panel" style={{ marginTop: 12 }}>
        <div className="hero">
          {[g.away, g.home].map((t, i) => (
            <div className="hero-team" key={t.id} style={i === 1 ? { order: 3 } : undefined}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={t.logo} alt="" />
              <strong>{t.name}</strong>
              <span className="hero-score num">{(i === 0 ? m.away_pts : m.home_pts).toFixed(0)}</span>
              <span className="small muted">{pct(i === 0 ? 1 - m.home_win_prob : m.home_win_prob)} to win</span>
            </div>
          ))}
          <div className="hero-mid" style={{ order: 2 }}>
            <div className="small"><LocalTime iso={g.date_utc} /></div>
            <div style={{ fontSize: 13, marginTop: 6 }}>Projected score</div>
            <div className="small">{g.neutral ? "Neutral site" : `at ${g.home.short}`}</div>
          </div>
        </div>
      </div>

      <h2>Model vs market</h2>
      <div className="tiles">
        <EdgeBox title="Winner" e={e.ml} text={e.ml ? `${e.ml.side} ${e.ml.price ? `@ ${e.ml.price.toFixed(2)}` : ""}` : ""} />
        <EdgeBox title={`Line · model ${spreadText(g)}`} e={e.spread} text={e.spread ? `${e.spread.side} ${line(e.spread.line)}` : ""} />
        <EdgeBox title={`Total · model ${m.total.toFixed(1)}`} e={e.total} text={e.total ? `${e.total.side} ${e.total.line}` : ""} />
      </div>

      {rv?.review ? (
        <>
          <h2>Post-match review</h2>
          <div className="panel"><ReviewBody r={rv} /></div>
        </>
      ) : null}

      {g.why ? (
        <>
          <h2>Why these predictions</h2>
          <div className="panel" style={{ padding: 0 }}>
            <dl className="explain">
              <dt>Winner</dt><dd>{g.why.winner}</dd>
              <dt>Line</dt><dd>{g.why.line}</dd>
              <dt>Total</dt><dd>{g.why.total}</dd>
            </dl>
          </div>
        </>
      ) : null}

      <h2>How the projection is built</h2>
      <div className="grid grid-split">
        <div className="table-wrap">
          <table className="breakdown">
            <tbody>
              <tr><td>Team strength (net rating, pts vs average)</td><td className="r num">{g.away.abbr} {signed(g.away.net)} · {g.home.abbr} {signed(g.home.net)}</td></tr>
              <tr><td>Offense / defense</td><td className="r num">{g.away.abbr} {signed(g.away.off)}/{signed(g.away.def)} · {g.home.abbr} {signed(g.home.off)}/{signed(g.home.def)}</td></tr>
              <tr><td>Home court</td><td className="r num">{signed(m.hca)}</td></tr>
              <tr><td>Rest</td><td className="r num">{g.away.abbr} {g.away.rest_days}d · {g.home.abbr} {g.home.rest_days}d{(g.away.b2b || g.home.b2b) ? ` (B2B costs ≈ ${signed(fx.b2b_off - fx.b2b_def)} pts)` : ""}</td></tr>
              <tr><td>Home margin before injuries</td><td className="r num">{signed(m.base_margin)}</td></tr>
              <tr><td>Injury effect (expected pts lost)</td><td className="r num">{g.away.abbr} −{m.injury_away.toFixed(1)} · {g.home.abbr} −{m.injury_home.toFixed(1)}</td></tr>
              <tr><td><strong>Final home margin / total</strong></td><td className="r num"><strong>{signed(m.margin)} / {m.total.toFixed(1)}</strong></td></tr>
            </tbody>
          </table>
        </div>
        <div className="panel small muted">
          Team ratings come from every game this season and last, with recent games counting more. Each team&apos;s offense and defense are rated
          against the strength of its opponents. Injured players are valued by their recent production per minute above a replacement-level
          player, times how likely they are to sit. The win chance assumes the real margin lands within about ±{meta.params.margin_sigma?.toFixed(0)} points
          of the projection two-thirds of the time.
        </div>
      </div>

      <h2>{bookName(meta)} odds</h2>
      <Books g={g} />

      <h2>Injuries</h2>
      <div className="grid grid-2">
        <InjuryTable team={g.away} rows={g.injuries.away} />
        <InjuryTable team={g.home} rows={g.injuries.home} />
      </div>

      <h2>Latest news</h2>
      <div className="grid grid-2">
        <NewsList team={g.away} items={g.news.away} />
        <NewsList team={g.home} items={g.news.home} />
      </div>
    </>
  );
}
