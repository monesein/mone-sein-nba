"use client";

import { useState } from "react";
import GameCard from "./GameCard";
import type { Game } from "@/lib/types";

const hasPick = (g: Game) => !!(g.edges?.ml?.pick || g.edges?.spread?.pick || g.edges?.total?.pick);

export default function Slate({ games }: { games: Game[] }) {
  const [filter, setFilter] = useState<"all" | "picks">("all");
  const shown = filter === "picks" ? games.filter(hasPick) : games;
  const nPicks = games.filter(hasPick).length;
  return (
    <>
      <div className="filters">
        <button className={filter === "all" ? "on" : ""} onClick={() => setFilter("all")}>All games ({games.length})</button>
        <button className={filter === "picks" ? "on" : ""} onClick={() => setFilter("picks")}>Model disagrees with market ({nPicks})</button>
      </div>
      {shown.length ? (
        <div className="grid grid-2">{shown.map((g) => <GameCard key={g.id} g={g} />)}</div>
      ) : (
        <div className="panel empty">{filter === "picks" ? "No games where the model and the market disagree enough today." : "No games in the next 40 hours."}</div>
      )}
    </>
  );
}
