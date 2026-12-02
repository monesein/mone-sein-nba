import { meta, signed, teams } from "@/lib/data";

export const metadata = { title: "Team ratings · Court Edge" };

export default function Ratings() {
  return (
    <>
      <h1>Team power ratings</h1>
      <p className="subhead">
        Points per game better or worse than an average team on a neutral court, adjusted for opponents ({meta.season}). Offense = extra points
        scored, defense = points prevented. Recent games count more.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th><th>Team</th><th className="r">Net</th><th className="r">Off</th><th className="r">Def</th>
              <th className="r">W-L</th><th className="r">Last 10</th><th className="r">PPG</th><th className="r">Opp PPG</th><th>Out</th>
            </tr>
          </thead>
          <tbody>
            {teams.map((t) => (
              <tr key={t.id}>
                <td className="num muted">{t.rank}</td>
                <td>
                  <span className="row" style={{ gap: 8 }}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={t.logo} alt="" width={22} height={22} />
                    {t.name}
                  </span>
                </td>
                <td className={`r num ${t.net >= 0 ? "pos" : "neg"}`}>{signed(t.net)}</td>
                <td className="r num">{signed(t.off)}</td>
                <td className="r num">{signed(t.def)}</td>
                <td className="r num">{t.wins}-{t.losses}</td>
                <td className="r num">{t.last10}</td>
                <td className="r num">{t.ppg ?? "–"}</td>
                <td className="r num">{t.oppg ?? "–"}</td>
                <td className="small muted" style={{ whiteSpace: "normal", minWidth: 280 }}>{t.injured_out.join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted" style={{ marginTop: 12 }}>
        League effects: home court {signed(meta.fixed_effects.hca)} pts · back-to-back {signed(meta.fixed_effects.b2b_off)} pts scored /{" "}
        {signed(meta.fixed_effects.b2b_def)} pts allowed · average team {meta.fixed_effects.mu} pts.
      </p>
    </>
  );
}
