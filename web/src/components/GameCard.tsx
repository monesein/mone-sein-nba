import Link from "next/link";
import LocalTime from "./LocalTime";
import type { Edge, Game } from "@/lib/types";
import { line, pct, price, signed } from "@/lib/format";

const SUFFIX = /^(jr\.?|sr\.?|ii|iii|iv|v)$/i;
const lastName = (full: string) => {
  const parts = full.split(" ");
  while (parts.length > 1 && SUFFIX.test(parts[parts.length - 1])) parts.pop();
  return parts[parts.length - 1];
};

function BetCell({ label, model, market, edge, pickText }: { label: string; model: string; market: string; edge?: Edge; pickText?: string }) {
  const cls = edge?.strong && edge.pick ? "bet strong" : edge?.pick ? "bet pick" : "bet";
  return (
    <div className={cls}>
      <span className="bet-label">{label}</span>
      <span className="bet-model num">{model}</span>
      <span className="bet-mkt num">{market}</span>
      {edge?.pick && pickText ? <span className="bet-pick" title={pickText}>{edge.strong ? "★ " : "✓ "}{pickText}</span> : null}
    </div>
  );
}

export function spreadText(g: Game) {
  const fav = g.model.margin >= 0 ? g.home : g.away;
  return `${fav.abbr} ${line(-Math.abs(g.model.margin))}`;
}

export function marketSpreadText(g: Game) {
  const L = g.market?.spread_home;
  if (L == null) return "no line yet";
  return L <= 0 ? `${g.home.abbr} ${line(L)}` : `${g.away.abbr} ${line(-L)}`;
}

export default function GameCard({ g }: { g: Game }) {
  const pHome = g.model.home_win_prob;
  const e = g.edges || {};
  const live = g.status !== "STATUS_SCHEDULED";
  const keyInj = [...g.injuries.away.map((i) => ({ ...i, t: g.away.abbr })), ...g.injuries.home.map((i) => ({ ...i, t: g.home.abbr }))]
    .filter((i) => i.rotation && i.prob_out >= 0.35)
    .sort((a, b) => b.impact - a.impact)
    .slice(0, 4);
  const mlPick = e.ml?.pick ? `${e.ml.side} ${price(e.ml.price)}` : undefined;
  const spPick = e.spread?.pick ? `${e.spread.side} ${line(e.spread.line)} ${price(e.spread.price)}` : undefined;
  const totPick = e.total?.pick ? `${e.total.side} ${e.total.line} ${price(e.total.price)}` : undefined;
  const mktWin = g.market?.ml_home_prob;

  return (
    <div className="card">
    <Link href={`/game/${g.id}`} className="card-link">
      <div className="card-top">
        <span><LocalTime iso={g.date_utc} /></span>
        <span className="row" style={{ gap: 6 }}>
          {live ? <span className="chip bad">{g.status === "STATUS_FINAL" ? "Final" : "Live"}</span> : null}
          {g.away.b2b ? <span className="chip">{g.away.abbr} B2B</span> : null}
          {g.home.b2b ? <span className="chip">{g.home.abbr} B2B</span> : null}
        </span>
      </div>
      <div className="matchup">
        {[{ t: g.away, pts: g.model.away_pts, p: 1 - pHome }, { t: g.home, pts: g.model.home_pts, p: pHome }].map(({ t, pts, p }) => (
          <div className="team-line" key={t.id}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={t.logo} alt="" loading="lazy" />
            <div>
              <div className="team-name">{t.short}</div>
              <div className="team-sub">{t === g.home ? "Home" : "Away"} · Net {signed(t.net)}</div>
            </div>
            <div className="prob num">{pct(p)}</div>
            <div className="proj num">{pts.toFixed(0)}</div>
          </div>
        ))}
        <div className="winbar" aria-hidden>
          <div style={{ width: `${(1 - pHome) * 100}%`, background: g.away.color }} />
          <div style={{ width: `${pHome * 100}%`, background: g.home.color }} />
        </div>
      </div>
      <div className="bets">
        <BetCell
          label="Winner"
          model={`${pHome >= 0.5 ? g.home.abbr : g.away.abbr} ${pct(Math.max(pHome, 1 - pHome))}`}
          market={mktWin == null ? "no market yet" : `Mkt ${pct(pHome >= 0.5 ? mktWin : 1 - mktWin)}`}
          edge={e.ml}
          pickText={mlPick}
        />
        <BetCell label="Line" model={spreadText(g)} market={`Mkt ${marketSpreadText(g)}`} edge={e.spread} pickText={spPick} />
        <BetCell
          label="Total"
          model={g.model.total.toFixed(1)}
          market={g.market?.total != null ? `Mkt ${g.market.total}` : "no line yet"}
          edge={e.total}
          pickText={totPick}
        />
      </div>
      {keyInj.length ? (
        <div className="card-foot">
          {keyInj.map((i) => (
            <span key={i.name} className={`inj-chip ${i.prob_out < 0.8 ? "q" : ""}`} title={i.short}>
              {i.t} {lastName(i.name)} · {i.status}
            </span>
          ))}
        </div>
      ) : null}
    </Link>
      {g.why ? (
        <details className="why">
          <summary>Why these predictions</summary>
          <dl>
            <dt>Winner</dt><dd>{g.why.winner}</dd>
            <dt>Line</dt><dd>{g.why.line}</dd>
            <dt>Total</dt><dd>{g.why.total}</dd>
          </dl>
        </details>
      ) : null}
    </div>
  );
}
