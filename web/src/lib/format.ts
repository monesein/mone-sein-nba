// Formatting helpers. Kept apart from data.ts so client components don't pull the data files into the browser.

/** Name of the bookmaker the site compares against, e.g. "Sportsbet". */
export const bookName = (m: { odds_book?: string | null }) => m.odds_book || "Bookmaker";

export const pct = (x: number | null | undefined, d = 0) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
export const signed = (x: number | null | undefined, d = 1) => {
  if (x == null) return "–";
  const s = Math.abs(x).toFixed(d);
  return Number(s) === 0 ? s : `${x > 0 ? "+" : "-"}${s}`;
};
/** Betting line: a zero line is a pick'em. */
export const line = (x: number | null | undefined, d = 1) =>
  x != null && Number(Math.abs(x).toFixed(d)) === 0 ? "PK" : signed(x, d);
export const price = (x: number | null | undefined) => (x == null ? "" : `@ ${x.toFixed(2)}`);
