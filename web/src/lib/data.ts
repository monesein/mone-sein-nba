// Server-side data. Import only from server components (pages); client components use ./format.
import predictions from "../../data/predictions.json";
import ratings from "../../data/ratings.json";
import results from "../../data/results.json";
import backtest from "../../data/backtest.json";
import reviewsJson from "../../data/reviews.json";
import type { Backtest, Game, GameReview, Meta, Results, TeamRow } from "./types";

export * from "./format";

export const meta = predictions.meta as unknown as Meta;
export const games = predictions.games as unknown as Game[];
export const teams = ratings.teams as unknown as TeamRow[];
export const record = results as unknown as Results;
export const bt = backtest as unknown as Backtest;
export const reviews = reviewsJson as unknown as Record<string, GameReview>;

export const getGame = (id: string) => games.find((g) => String(g.id) === id);
export const getReview = (id: string) => reviews[id];
