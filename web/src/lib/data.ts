import predictions from "../../data/predictions.json";
import ratings from "../../data/ratings.json";
import results from "../../data/results.json";
import backtest from "../../data/backtest.json";
import type { Backtest, Game, Meta, Results, TeamRow } from "./types";

export const meta = predictions.meta as unknown as Meta;
export const games = predictions.games as unknown as Game[];
export const teams = ratings.teams as unknown as TeamRow[];
export const record = results as unknown as Results;
export const bt = backtest as unknown as Backtest;

export const getGame = (id: string) => games.find((g) => String(g.id) === id);

export const pct = (x: number | null | undefined, d = 0) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
export const signed = (x: number | null | undefined, d = 1) =>
  x == null ? "–" : x === 0 ? "PK" : `${x > 0 ? "+" : ""}${x.toFixed(d)}`;
export const price = (x: number | null | undefined) => (x == null ? "" : `@ ${x.toFixed(2)}`);
