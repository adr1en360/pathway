"use client";
import Link from "next/link";
import { Shell } from "@/components/Shell";
import { usePathway } from "@/lib/store";

export default function RoutePage() {
  const { facts, ready, steps, engine, setStep } = usePathway();

  if (!ready) return <Shell where="Your route"><p className="sub">Loading.</p></Shell>;

  if (!facts) return (
    <Shell where="Your route">
      <h1>No answers yet</h1>
      <p className="sub">Answer the questions first, and your route is built from them.</p>
      <Link href="/" style={{ textDecoration: "none" }}><button className="cta">Start the questions</button></Link>
    </Shell>
  );

  if (engine.loading) return (
    <Shell where="Your route">
      <h1>Building your route</h1>
      <p className="sub">Reading the cited rules for your household. This takes a second.</p>
    </Shell>
  );

  if (engine.error === "missing-income") return (
    <Shell where="Your route">
      <h1>One answer is missing</h1>
      <p className="sub">Your route needs your income band. Most of the limits are checked against it, so the route cannot be built without it.</p>
      <Link href="/" style={{ textDecoration: "none" }}><button className="cta">Answer the income question</button></Link>
    </Shell>
  );

  if (engine.error) return (
    <Shell where="Your route">
      <h1>Your route could not be built</h1>
      <p className="sub">{engine.error}</p>
      <p className="sub">Your answers are saved. Try again in a moment.</p>
      <button className="cta" onClick={() => window.location.reload()}>Try again</button>
      <Link href="/" style={{ textDecoration: "none" }}><button className="smallbtn">Back to the questions</button></Link>
    </Shell>
  );

  return (
    <Shell where="Your route" tab="route">
      <h1>Your route, in order</h1>
      <p className="sub">
        Every reason below comes from a cited rule. Where the rules do not settle a programme, the
        step says so instead of guessing.
      </p>
      <div className="path">
        {steps.map((s) => (
          <div className={`pstep ${s.stampKind === "now" ? "now" : ""}`} key={s.id}>
            <div className="node"></div>
            <span className={`stamp ${s.stampKind}`}>{s.stamp}</span>
            <div className="t">{s.title}</div>
            <div className="d">{s.body}</div>
            {s.note && <div className="note good">{s.note}</div>}
            {s.applyUrl && (
              <p className="apply">
                <a href={s.applyUrl} target="_blank" rel="noreferrer">{s.applyLabel ?? "Open the official site"}</a>
              </p>
            )}
            {s.applyNote && <p className="apply-note">{s.applyNote}</p>}
          </div>
        ))}
      </div>
      <Link href="/tracker" style={{ textDecoration: "none" }}>
        <button className="cta" onClick={() => setStep("snap", "doing")}>Start with food assistance</button>
      </Link>
      <Link href="/checklist" style={{ textDecoration: "none" }}>
        <button className="smallbtn">Print my checklist</button>
      </Link>
    </Shell>
  );
}