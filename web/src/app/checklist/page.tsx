"use client";
import Link from "next/link";
import { usePathway } from "@/lib/store";
import { householdSize } from "@/lib/engine";

export default function ChecklistPage() {
  const { facts, ready, steps, docs, journey } = usePathway();

  if (!ready) return <div className="sheetdoc"><p>Loading.</p></div>;

  if (!facts) return (
    <div className="sheetdoc">
      <h1>My checklist</h1>
      <p className="meta">Answer the questions in Pathway first, and this page is built from your route.</p>
      <Link href="/">Start the questions</Link>
    </div>
  );

  const today = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

  return (
    <div style={{ background: "#fff", minHeight: "100dvh" }}>
      <div className="sheetdoc">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/pathway-logo.webp" width={46} height={46} alt="Pathway logo" style={{ borderRadius: 10, marginBottom: 16 }} />
        <h1>My checklist</h1>
        <p className="meta">Family of {householdSize(facts)}, {facts.city ?? "Indiana"}. Made on {today}. Tick each box as you finish it, and bring this page with you.</p>

        <h2>Do these, in this order</h2>
        {steps.map((s) => (
          <div className="check" key={s.id}>
            <div className={`box ${journey[s.id] === "done" ? "tick" : ""}`}>{journey[s.id] === "done" ? "✓" : ""}</div>
            <div><b>{s.title}</b><small>{s.body}</small></div>
          </div>
        ))}

        <h2>Papers to take with you</h2>
        {docs.map((d) => (
          <div className="check" key={d.name}>
            <div className="box"></div>
            <div><b>{d.name}</b><small>{d.detail}</small></div>
          </div>
        ))}

        <h2>Where to go</h2>
        <div className="check"><div className="box"></div><div><b>Questions about any benefit</b><small>Call Indiana 211. Dial 2-1-1.</small></div></div>

        <p className="foot">Made by Pathway from Indiana&apos;s published rules. Every rule behind this page is quoted and sourced in the app. If an office tells you something different from this page, tell Pathway what they said and it will find the fix.</p>
        <p style={{ marginTop: 20 }}><Link href="/tracker">Back to the tracker</Link></p>
      </div>
    </div>
  );
}