export type Best = { price: number; book: string; point?: number | null } | null;

export type Book = {
  key: string;
  title: string;
  updated?: string;
  ml_home?: number;
  ml_away?: number;
  spread_home?: number;
  spread_home_price?: number;
  spread_away?: number;
  spread_away_price?: number;
  total?: number;
  over_price?: number;
  under_price?: number;
};

export type Market = {
  source: "au" | "espn";
  provider?: string;
  books: Book[];
  spread_home: number | null;
  total: number | null;
  ml_home_prob: number | null;
  best?: Record<string, Best>;
};

export type Edge = {
  side: string;
  side_is_home?: boolean;
  line?: number;
  edge_pts?: number;
  edge?: number;
  prob: number;
  market_prob?: number;
  price: number | null;
  book: string | null;
  ev?: number | null;
  pick: boolean;
  strong: boolean;
};

export type TeamSide = {
  id: number;
  abbr: string;
  name: string;
  short: string;
  color: string;
  logo: string;
  off: number;
  def: number;
  net: number;
  rest_days: number;
  b2b: boolean;
};

export type Injury = {
  name: string;
  pos: string;
  status: string;
  short: string;
  long: string;
  date: string;
  return_date?: string | null;
  prob_out: number;
  value: number;
  impact: number;
  rotation: boolean;
  recent_share: number;
  mpg: number | null;
  gs36: number | null;
};

export type News = { headline: string; description: string; published: string; url: string | null };

export type Game = {
  id: number;
  date_utc: string;
  status: string;
  neutral: boolean;
  home: TeamSide;
  away: TeamSide;
  model: {
    home_pts: number;
    away_pts: number;
    margin: number;
    total: number;
    home_win_prob: number;
    home_line: number;
    base_margin: number;
    base_total: number;
    injury_home: number;
    injury_away: number;
    hca: number;
  };
  market: Market | null;
  edges: { spread?: Edge; total?: Edge; ml?: Edge };
  injuries: { home: Injury[]; away: Injury[] };
  news: { home: News[]; away: News[] };
};

export type Meta = {
  generated_at: string;
  season: string;
  odds_source: "au" | "espn";
  odds_book?: string | null;
  odds_meta: { status: string; remaining?: string; used?: string; message?: string };
  params: Record<string, number>;
  thresholds: { spread: number; total: number; ml: number };
  thresholds_strong?: { spread: number; total: number; ml: number };
  fixed_effects: Record<string, number>;
};

export type TeamRow = {
  id: number;
  abbr: string;
  name: string;
  logo: string;
  color: string;
  off: number;
  def: number;
  net: number;
  wins: number;
  losses: number;
  last10: string;
  ppg: number | null;
  oppg: number | null;
  injured_out: string[];
  rank: number;
};

export type Record3 = { wins: number; losses: number; pushes: number };

export type Results = {
  meta: Meta;
  winner: { correct: number; games: number };
  picks: Record<"spread" | "total" | "ml", Record3>;
  all_leans: Record<"spread" | "total" | "ml", Record3>;
  recent: {
    event_id: string;
    date_utc: string;
    home: string;
    away: string;
    model: Game["model"];
    edges: Game["edges"];
    market_source?: string;
    result: { home_score: number; away_score: number; winner_correct: boolean; spread?: string; total?: string; ml?: string };
  }[];
};

export type EdgeRow = { min_edge: number; bets: number; wins: number; losses?: number; pushes?: number; win_pct: number | null; roi: number | null };

export type SeasonReport = {
  games: number;
  model_margin_mae: number;
  market_margin_mae: number;
  model_total_mae: number;
  market_total_mae: number;
  model_winner_acc: number;
  market_winner_acc: number;
  model_logloss: number;
  no_injury_margin_mae?: number;
  spread_by_edge: EdgeRow[];
  total_by_edge: EdgeRow[];
  moneyline_by_edge?: EdgeRow[];
};

export type Backtest = {
  generated_at: string;
  params: Record<string, number>;
  tuned_on: string;
  tested_on: string;
  monthly_settings?: {
    month: string; games: number; half_life_days: number; ridge: number; prior_season_weight: number;
    injury_repl: number; injury_k: number; drift_half_life_days: number;
  }[];
  seasons: Record<string, SeasonReport>;
  all: SeasonReport;
  calibration: { bucket: string; games: number; predicted: number; actual: number }[];
};
