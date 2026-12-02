"use client";
import { useState } from "react";
import Link from "next/link";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { usePathway, type StepState } from "@/lib/store";

// The tracker on the wide sheet. Same journey state, same blocker flow as
// the shipped app; the layout follows the Paper design, including the
// designer's removals: no progress dots, no footer on this screen.

const STAMP: Record<StepState, { text: string; kind: string }> = {
  "not-started": { text: "Not started", kind: "todo" },
  doing: { text: "In progress", kind: "now" },
  waiting: { text: "Waiting", kind: "wait" },
  blocked: { text: "Blocked", kind: "blocked" },
  done: { text: "Approved", kind: "done" },
};

export default function TrackerPage() {
  const { facts, ready, steps, engine, journey, setStep, blockers, setBlocker, askBlocker, confirmBlocker } = usePathway();
  const [reporting, setReporting] = useState<string | null>(null);
  const [reportText, setReportText] = useState("");
  const [pending, setPending] = useState<{ id: string; report: string; question: string } | null>(null);
  const [busy, setBusy] = useState(false);

  if (!ready) return <SiteShell><PageHead eyebrow="YOUR TRACKER" title="Where things stand" /><p className="page-sub">Loading.</p></SiteShell>;

  if (!facts) return (
    <SiteShell>
      <PageHead eyebrow="YOUR TRACKER" title="No route yet" sub="Your tracker fills in once your route is built." />
      <div className="hero-ctas"><Link href="/ask" className="btn-primary">Start the questions</Link></div>
    </SiteShell>
  );

  const stateOf = (id: string): StepState => {
    if (id === "school" && journey["snap"] === "done") return "done";
    return journey[id] ?? "not-started";
  };
  const doneCount = steps.filter((s) => stateOf(s.id) === "done").length;
  const blockedStep = steps.find((s) => stateOf(s.id) === "blocked");

  async function findFix(id: string) {
    setBusy(true);
    try {
      const r = await askBlocker(id, reportText);
      if (r.matched) {
        setPending({ id, report: reportText, question: r.question });
      } else {
        setBlocker(id, reportText, r.question);
        setStep(id, "blocked");
        setReporting(null);
        setReportText("");
      }
    } finally {
      setBusy(false);
    }
  }

  async function confirmFix() {
    if (!pending) return;
    setBusy(true);
    try {
      const fix = await confirmBlocker(pending.id, pending.report);
      setBlocker(pending.id, pending.report, fix);
      setStep(pending.id, "blocked");
      setPending(null);
      setReporting(null);
      setReportText("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <SiteShell>
      <PageHead
        eyebrow="YOUR TRACKER"
        title="Where things stand"
        sub={engine.loading
          ? "Checking the rules."
          : `${doneCount} of ${steps.length} are done.${blockedStep ? " One step is blocked, and its fix is written under it." : " Nothing is blocked."}`}
      />
      <div className="wpath" style={{ marginTop: 34 }}>
        {steps.map((s, i) => {
          const st = stateOf(s.id);
          const stamp = STAMP[st];
          const blocker = blockers[s.id];
          return (
            <div className={`wstep ${st}`} key={s.id}>
              <div className="wnum">{st === "done" ? "✓" : i + 1}</div>
              <div className="wcard">
                <div className="whead">
                  <div className="t">{s.title}</div>
                  <span className={`stamp ${stamp.kind}`}>{stamp.text}</span>
                </div>
                <div className="d">
                  {s.id === "school" && st === "done" ? "Certified from your food assistance approval. Nothing was filed." : s.body}
                </div>
                {s.applyUrl && (
                  <p className="apply">
                    <a href={s.applyUrl} target="_blank" rel="noreferrer">{s.applyLabel ?? "Open the official site"} →</a>
                  </p>
                )}
                {s.applyNote && <p className="apply-note">{s.applyNote}</p>}
                {st === "blocked" && blocker && (
                  <div className="note fix"><b>The fix.</b> {blocker.fix}</div>
                )}
                {st === "blocked" && blocker && (
                  <button className="smallbtn" onClick={() => setStep(s.id, "waiting")}>I sent the fix, mark as waiting</button>
                )}
                {st !== "done" && (
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    {st === "not-started" && <button className="smallbtn" onClick={() => setStep(s.id, "doing")}>Start this step</button>}
                    {st === "doing" && <button className="smallbtn" onClick={() => setStep(s.id, "done")}>Mark as approved</button>}
                    {st === "doing" && <button className="smallbtn" onClick={() => setStep(s.id, "waiting")}>Mark as waiting</button>}
                    {(st === "doing" || st === "blocked") && reporting !== s.id && (
                      <button className="smallbtn" onClick={() => { setReporting(s.id); setPending(null); }}>Report a problem</button>
                    )}
                  </div>
                )}
                {reporting === s.id && (
                  <div>
                    <label style={{ fontSize: 14, fontWeight: 600 }}>What did the office say?
                      <textarea aria-label="What did the office say" value={reportText} onChange={(e) => setReportText(e.target.value)} placeholder="Say it in your own words." />
                    </label>
                    <button className="smallbtn" disabled={busy || reportText.trim().length < 3} onClick={() => findFix(s.id)}>
                      {busy ? "Checking the rules" : "Find the fix"}
                    </button>
                  </div>
                )}
                {pending && pending.id === s.id && (
                  <div className="note fix">
                    <b>Before anything changes.</b> {pending.question}
                    <div style={{ display: "flex", gap: 8, marginTop: 8, flexWrap: "wrap" }}>
                      <button className="smallbtn" disabled={busy} onClick={confirmFix}>{busy ? "Re-planning" : "Yes, that is it"}</button>
                      <button className="smallbtn" disabled={busy} onClick={() => setPending(null)}>No, let me reword</button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="apply-panel">
        <div>
          <div className="ap2-title">Did something change?</div>
          <div className="ap2-body">Tell Pathway in the chat, in your own words, and it re-plans the route around it.</div>
        </div>
        <Link href="/ask" style={{ color: "var(--accent-deep)", fontWeight: 700, fontSize: 14.5, whiteSpace: "nowrap", textDecoration: "none" }}>Open the chat →</Link>
      </div>
      <div className="hero-ctas" style={{ marginTop: 4 }}>
        <Link href="/checklist" className="btn-ghost">See my checklist →</Link>
      </div>
    </SiteShell>
  );
}
