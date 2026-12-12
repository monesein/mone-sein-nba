import type { GameReview, ResultRow, ReviewPick } from "@/lib/types";

const RESULT: Record<string, string> = { win: "Won", loss: "Lost", push: "Push" };

export function Chip({ label, result, text }: { label: string; result?: string | boolean; text: string }) {
  const r = result === true ? "win" : result === false ? "loss" : result ?? "push";
  return (
    <span className={`res ${r}`} title={text}>
      {label} {text} · {typeof result === "boolean" ? (result ? "Right" : "Wrong") : RESULT[r] ?? "–"}
    </span>
  );
}

function pickText(p?: ReviewPick, isTotal = false) {
  if (!p) return "";
  const ln = isTotal ? `${p.line}` : p.line === 0 ? "pk" : `${p.line > 0 ? "+" : ""}${p.line}`;
  return `${p.mark ? p.mark + " " : ""}${p.side} ${ln}`;
}

export function ResultChips({ row }: { row: Pick<ResultRow, "winner" | "line" | "total"> }) {
  return (
    <span className="rv-chips">
      {row.winner ? <Chip label="Winner" result={row.winner.correct} text={row.winner.pick} /> : null}
      {row.winner?.value_bet ? (
        <Chip label="Value" result={row.winner.value_bet.result}
              text={`${row.winner.value_bet.mark} ${row.winner.value_bet.side}${row.winner.value_bet.price ? ` @ ${row.winner.value_bet.price.toFixed(2)}` : ""}`} />
      ) : null}
      {row.line ? <Chip label="Line" result={row.line.result} text={pickText(row.line)} /> : null}
      {row.total ? <Chip label="Total" result={row.total.result} text={pickText(row.total, true)} /> : null}
    </span>
  );
}

export function ReviewBody({ r }: { r: GameReview }) {
  const rv = r.review;
  return (
    <div className="rv-body">
      {r.why_before ? (
        <div>
          <h4>Before the game: why it predicted this</h4>
          <ul>
            <li><strong>Winner:</strong> {r.why_before.winner}</li>
            <li><strong>Line:</strong> {r.why_before.line}</li>
            <li><strong>Total:</strong> {r.why_before.total}</li>
          </ul>
        </div>
      ) : (
        <div className="small muted">The pre-game reasoning was not recorded for games before 12 Dec 2026; the numbers below are what it predicted.</div>
      )}
      <div>
        <h4>Result of each prediction</h4>
        <ul>
          <li><strong>Winner:</strong> {rv.winner.text} {rv.winner.correct ? "Right." : "Wrong."}</li>
          {rv.line ? <li><strong>Line:</strong> {rv.line.text}</li> : <li><strong>Line:</strong> no line was available before tip-off.</li>}
          {rv.total ? <li><strong>Total:</strong> {rv.total.text}</li> : <li><strong>Total:</strong> no total was available before tip-off.</li>}
        </ul>
      </div>
      <div>
        <h4>Why it went this way</h4>
        <ul>{rv.why.map((w) => <li key={w}>{w}</li>)}</ul>
      </div>
      <div>
        <h4>How the model corrects itself</h4>
        <ul>{rv.adjust.map((w) => <li key={w}>{w}</li>)}</ul>
      </div>
    </div>
  );
}
