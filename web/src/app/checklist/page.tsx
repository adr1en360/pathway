"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { usePathway } from "@/lib/store";
import { phraseChecklist, type DocItem } from "@/lib/engine";

// The checklist from the Paper design: her document packet, grouped the
// way the graph computes it. The documents themselves come from the
// engine's route answer (the set-cover over her route), never from a
// static list; only the grouping is presentation, by what a document is.

function groupOf(d: DocItem): 0 | 1 | 2 {
  const n = d.name.toLowerCase();
  if (n.includes("award") || n.includes("letter from")) return 2; // arrives from step 1
  if (n.includes("birth") || n.includes("immun") || n.includes("shot")) return 1; // the children's papers
  return 0; // the papers that cover most of the route
}
const GROUP_LABELS = ["THE PAPERS THAT COVER MOST OF THE ROUTE", "FOR THE CHILDREN'S PROGRAMMES", "COMES LATER, ON ITS OWN"];

export default function ChecklistPage() {
  const { facts, ready, docs, engine } = usePathway();
  const [ticked, setTicked] = useState<Record<string, boolean>>({});
  const [wording, setWording] = useState<string | null>(null);

  // The optional model layer, if the engine has a key: the same list, said in plain English.
  // The packet handed over is the engine's own document set, so the wording can only rephrase
  // what the graph already worked out. With no key, or if the wording trips the fence, this
  // stays null and the page is exactly as it was.
  useEffect(() => {
    let live = true;
    if (!facts || docs.length === 0) {
      setWording(null);
      return;
    }
    phraseChecklist({
      documents: docs.map((d) => ({ name: d.name, detail: d.detail })),
      household: {
        size: (facts.adults ?? 0) + facts.childAges.length,
        incomeBand: facts.incomeBand,
      },
    })
      .then((t) => { if (live) setWording(t); })
      .catch(() => { if (live) setWording(null); });
    return () => { live = false; };
  }, [facts, docs]);

  if (!ready) return <SiteShell><PageHead eyebrow="YOUR CHECKLIST" title="Everything you need, gathered once." /><p className="page-sub">Loading.</p></SiteShell>;

  if (!facts) return (
    <SiteShell>
      <PageHead eyebrow="YOUR CHECKLIST" title="Everything you need, gathered once." sub="Answer the questions in Pathway first, and this page is built from your route." />
      <div className="hero-ctas"><Link href="/ask" className="btn-primary">Start the questions</Link></div>
    </SiteShell>
  );

  if (engine.loading) return (
    <SiteShell>
      <PageHead eyebrow="YOUR CHECKLIST" title="Everything you need, gathered once." sub="Working out the smallest set of papers that satisfies your route." />
    </SiteShell>
  );

  const groups: DocItem[][] = [[], [], []];
  docs.forEach((d) => groups[groupOf(d)].push(d));

  return (
    <SiteShell>
      <PageHead
        eyebrow="YOUR CHECKLIST"
        title="Everything you need, gathered once."
        sub="This list is worked out from your route, not copied from a leaflet. Five programmes ask for overlapping papers, so Pathway asks for each paper once and uses it everywhere it counts."
      />

      {/* The model's own wording, when the engine has a key. It says the same list; every
          number and identifier in it is checked against the packet before it is shown.
          pre-line keeps the model's own line breaks, so a numbered list stays a list. */}
      {wording && (
        <p className="page-sub" style={{ marginTop: 18, whiteSpace: "pre-line" }}>{wording}</p>
      )}

      <div style={{ marginTop: 30 }}>
        {groups.map((g, gi) => g.length === 0 ? null : (
          <div key={gi}>
            <div className="section-label">{GROUP_LABELS[gi]}</div>
            {g.map((d) => {
              const later = gi === 2;
              const on = !!ticked[d.name];
              return (
                <div className="doc-row" key={d.name}>
                  <button
                    className={`box ${later ? "later" : ""} ${on ? "tick" : ""}`}
                    aria-label={later ? undefined : `Mark ${d.name} as gathered`}
                    aria-pressed={later ? undefined : on}
                    onClick={later ? undefined : () => setTicked((t) => ({ ...t, [d.name]: !t[d.name] }))}
                  >{on ? "✓" : ""}</button>
                  <div>
                    <div className="dn">{d.name}</div>
                    <div className="du">{d.detail}</div>
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </div>

      <div className="amber-panel" style={{ marginTop: 10 }}>
        <div className="ap-title">Why the list is short</div>
        <p className="ap-body">
          Gathered the old way, five programmes would send you after the same papers five times.
          Pathway reads every programme&apos;s requirements together and keeps the smallest set
          that satisfies them all. A different route would give a different list. This one is yours.
        </p>
      </div>
      <div className="hero-ctas">
        <Link href="/tracker" className="btn-ghost">Back to the tracker →</Link>
      </div>
    </SiteShell>
  );
}
