"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { SiteShell } from "@/components/SiteShell";
import { usePathway } from "@/lib/store";
import { PROGRAMMES } from "@/lib/programmes-content";

const CHIPS = ["Food", "Childcare", "Health cover", "School meals"];
const STAMPS: Record<string, string> = {
  snap: "START HERE",
  wic: "UNDER 5s",
  medicaid: "BY AGE BAND",
  ccdf: "WAITING LIST",
  school: "NO FORM",
};

export default function Home() {
  const { loadDemo } = usePathway();
  const router = useRouter();

  return (
    <SiteShell>
      <div className="eyebrow">INDIANAPOLIS · INDIANA</div>
      <h1 className="page-title">The help exists. The order is the hard part.</h1>
      <p className="page-sub">
        Food help, baby nutrition, health cover, childcare help and school meals were not designed
        together, but they connect. One approval can satisfy another programme&apos;s hardest test.
        Pathway works out what your family qualifies for, puts the applications in that order, and
        tracks them with you.
      </p>
      <div className="hero-chips">
        {CHIPS.map((c) => (
          <Link key={c} href="/ask" className="tap" style={{ textDecoration: "none", display: "inline-flex", alignItems: "center" }}>
            {c}
          </Link>
        ))}
      </div>
      <div className="hero-ctas">
        <Link href="/ask" className="btn-primary">Start your route</Link>
        <button
          className="btn-ghost"
          onClick={() => { loadDemo(false); router.push("/route"); }}
        >
          See the demo family&apos;s route →
        </button>
      </div>
      <div className="honesty-strip">
        <span className="tick">✓</span>
        <span>
          Pathway is a guide, not an agency. It does not decide your case and it does not promise
          approval. What it gives you is the map, the order, and the documents, so no office can
          bounce you to another office for a paper you already hold.
        </span>
      </div>

      <div className="section-label">THE FIVE PROGRAMMES</div>
      {PROGRAMMES.map((p) => (
        <Link key={p.id} href={`/programmes/${p.id}`} className="panel-card prog-row">
          <div className="pc-head">
            <div className="pc-title">{p.name}</div>
            <span className="stamp todo">{STAMPS[p.id]}</span>
          </div>
          <p className="pc-body">{p.short}</p>
          <div className="prog-cols">
            <div className="col">The limit, household of 4<b>{p.limitLine}</b></div>
            <div className="col">Where you apply<b>{p.applyWhere}</b></div>
            {p.unlocksLine && <div className="col" style={{ color: "var(--amber-ink)" }}>{p.unlocksLine}</div>}
          </div>
        </Link>
      ))}

      <div className="section-label">HOW IT WORKS</div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 16 }}>
        {[
          { n: "1", t: "Tell it once", d: "One short chat. Your household, your income, what you need. Pathway asks only for facts it still needs." },
          { n: "2", t: "It walks the graph", d: "Your facts are checked against the rules of all five programmes, and the route is ordered so one approval unlocks the next." },
          { n: "3", t: "You track it together", d: "Every step has a state. When something is blocked, Pathway looks for the accepted alternative in the rules." },
        ].map((s) => (
          <div key={s.n} className="panel-card" style={{ marginBottom: 0 }}>
            <div style={{ display: "flex", gap: 14, alignItems: "flex-start" }}>
              <div style={{ flex: "none", width: 38, height: 38, borderRadius: "50%", background: "var(--accent)", color: "var(--on-accent)", fontFamily: "var(--font-display)", fontSize: 17, display: "flex", alignItems: "center", justifyContent: "center" }}>{s.n}</div>
              <div>
                <div style={{ fontFamily: "var(--font-display)", fontSize: 19 }}>{s.t}</div>
                <p style={{ fontSize: 14.5, lineHeight: 1.55, color: "var(--muted)", marginTop: 5 }}>{s.d}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="amber-panel" style={{ marginTop: 26 }}>
        <div className="ap-title">What Pathway will not do</div>
        <p className="ap-body">
          It will not guess. Where the rules do not settle your case, the step says undetermined and
          names the test that is missing. It will not invent a date for the childcare waiting list.
          And it stops at the agency&apos;s door: the applications are yours to file, and the
          decisions are the state&apos;s.
        </p>
      </div>
    </SiteShell>
  );
}
