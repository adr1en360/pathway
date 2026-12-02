import Link from "next/link";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { PROGRAMMES } from "@/lib/programmes-content";

export default function ProgrammesIndex() {
  return (
    <SiteShell current="programmes">
      <PageHead
        eyebrow="PROGRAMMES"
        title="The five programmes on the graph."
        sub="Each one is a page of its own: who it is for, the tests it runs, what its approval unlocks, and the office that decides. Nothing here is a summary of a summary. Each page names its source."
      />
      <div style={{ marginTop: 30 }}>
        {PROGRAMMES.map((p) => (
          <div key={p.id} className="panel-card">
            <div className="pc-head" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div className="pc-title">{p.name}</div>
              <Link href={`/programmes/${p.id}`} style={{ fontSize: 14, fontWeight: 700, color: "var(--accent)", whiteSpace: "nowrap", textDecoration: "none" }}>Read the rules →</Link>
            </div>
            <p className="pc-body">{p.intro}</p>
            <div className="prog-cols">
              <div className="col">The limit, household of 4<b>{p.limitLine}</b></div>
              <div className="col">Where you apply<b>{p.applyWhere}</b></div>
              <div className="col" style={{ color: p.unlocksLine ? "var(--amber-ink)" : "var(--muted)", alignSelf: "end" }}>
                {p.unlocksLine ?? "Unlocks nothing for the others. It stands on its own."}
              </div>
            </div>
          </div>
        ))}
      </div>
    </SiteShell>
  );
}
