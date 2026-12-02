"use client";
import { useState } from "react";
import Link from "next/link";
import { Shell } from "@/components/Shell";
import { usePathway, type StepState } from "@/lib/store";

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

  if (!ready) return <Shell where="Tracker"><p className="sub">Loading.</p></Shell>;

  if (!facts) return (
    <Shell where="Tracker">
      <h1>No route yet</h1>
      <p className="sub">Your tracker fills in once your route is built.</p>
      <Link href="/" style={{ textDecoration: "none" }}><button className="cta">Start the questions</button></Link>
    </Shell>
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
    <Shell where="Tracker" tab="tracker">
      <h1>Where things stand</h1>
      <p className="sub">
        {engine.loading
          ? "Checking the rules."
          : `${doneCount} of ${steps.length} are done.${
              blockedStep ? " One step is blocked, and its fix is written under it." : " Nothing is blocked."
            }`}
      </p>
      <div className="path">
        {steps.map((s) => {
          const st = stateOf(s.id);
          const stamp = STAMP[st];
          const blocker = blockers[s.id];
          return (
            <div className={`pstep ${st === "done" ? "done" : ""} ${st === "blocked" ? "blocked" : ""} ${st === "doing" ? "now" : ""}`} key={s.id}>
              <div className="node"></div>
              <span className={`stamp ${stamp.kind}`}>{stamp.text}</span>
              <div className="t">{s.title}</div>
              <div className="d">
                {s.id === "school" && st === "done" ? "Certified from your food assistance approval. Nothing was filed." : s.body}
              </div>
            {s.applyUrl && (
              <p className="apply">
                <a href={s.applyUrl} target="_blank" rel="noreferrer">{s.applyLabel ?? "Open the official site"}</a>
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
          );
        })}
      </div>
      <Link href="/checklist" style={{ textDecoration: "none" }}>
        <button className="cta">Print my checklist</button>
      </Link>
    </Shell>
  );
}