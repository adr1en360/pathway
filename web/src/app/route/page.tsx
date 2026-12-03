"use client";
import Link from "next/link";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { usePathway } from "@/lib/store";

// The route on the wide sheet: numbered step cards down a stitched path.
// Every word on a card comes from the engine's route answer, including the
// apply link and its label, which the graph's programme data carries.
export default function RoutePage() {
  const { facts, ready, steps, notices, engine, setStep } = usePathway();

  if (!ready) return <SiteShell current="route"><PageHead eyebrow="YOUR ROUTE" title="Your route, in order" /><p className="page-sub">Loading.</p></SiteShell>;

  if (!facts) return (
    <SiteShell current="route">
      <PageHead eyebrow="YOUR ROUTE" title="No answers yet" sub="Answer the questions first, and your route is built from them." />
      <div className="hero-ctas"><Link href="/ask" className="btn-primary">Start the questions</Link></div>
    </SiteShell>
  );

  if (engine.loading) return (
    <SiteShell current="route">
      <PageHead eyebrow="YOUR ROUTE" title="Building your route" sub="Reading the cited rules for your household. This takes a second." />
    </SiteShell>
  );

  if (engine.error === "missing-income") return (
    <SiteShell current="route">
      <PageHead eyebrow="YOUR ROUTE" title="One answer is missing" sub="Your route needs your income band. Most of the limits are checked against it, so the route cannot be built without it." />
      <div className="hero-ctas"><Link href="/ask" className="btn-primary">Answer the income question</Link></div>
    </SiteShell>
  );

  if (engine.error) return (
    <SiteShell current="route">
      <PageHead eyebrow="YOUR ROUTE" title="Your route could not be built" sub={engine.error} />
      <p className="page-sub">Your answers are saved. Try again in a moment.</p>
      <div className="hero-ctas">
        <button className="btn-primary" onClick={() => window.location.reload()}>Try again</button>
        <Link href="/ask" className="btn-ghost">Back to the questions</Link>
      </div>
    </SiteShell>
  );

  const whyNotes = steps.filter((s) => s.note);

  return (
    <SiteShell current="route">
      <PageHead
        eyebrow="YOUR ROUTE"
        title="Your route, in order"
        sub="Five programmes checked against your answers. The order is the point: step 1 is first because its approval does work for steps 2 and 3. Where a programme's rules do not settle your case, the step says so."
      />
      {/* Her own answers can disagree. The engine says so and cites the rule that covers it,
          rather than picking one answer and quietly dropping the other. */}
      {notices.map((n) => (
        <div className="amber-panel" key={n.programme} style={{ marginTop: 28 }}>
          <div className="ap-title">Two of your answers disagree</div>
          <p className="ap-body">{n.message}</p>
          {n.reference && (
            <p className="fineprint" style={{ marginTop: 8 }}>
              Cited: {n.reference}
              {n.sourceUrl && <> · <a href={n.sourceUrl} target="_blank" rel="noreferrer">read the rule</a></>}
            </p>
          )}
        </div>
      ))}

      <div className="wpath" style={{ marginTop: 34 }}>
        {steps.map((s, i) => (
          <div className={`wstep ${s.stampKind === "now" ? "now" : ""}`} key={s.id}>
            <div className="wnum">{i + 1}</div>
            <div className="wcard">
              <div className="whead">
                <div className="t">{s.title}</div>
                <span className={`stamp ${s.stampKind}`}>{s.stamp}</span>
              </div>
              <div className="d">{s.body}</div>
              {s.note && <div className="note unlock">{s.note}</div>}
              {s.applyUrl && (
                <p className="apply">
                  <a href={s.applyUrl} target="_blank" rel="noreferrer">{s.applyLabel ?? "Open the official site"} →</a>
                </p>
              )}
              {s.applyNote && <p className="apply-note">{s.applyNote}</p>}
            </div>
          </div>
        ))}
      </div>

      {whyNotes.length > 0 && (
        <div className="amber-panel">
          <div className="ap-title">Why this order</div>
          {whyNotes.map((s) => (
            <p className="ap-body" key={s.id}>{s.note}</p>
          ))}
          <p className="ap-body">
            Health cover and childcare help unlock nothing for the others, so nothing is gained by
            filing them first. If an office refuses something, tell Pathway. The route is re-planned
            around the refusal, from the same rules.
          </p>
        </div>
      )}

      <p style={{ fontSize: 14.5, color: "var(--muted)", lineHeight: 1.55, maxWidth: 760 }}>
        Pathway works out the order and the papers. The applications are filed by you, on the
        official sites, and the decisions are made by the state.
      </p>
      <div className="hero-ctas">
        <Link href="/tracker" className="btn-primary" onClick={() => setStep("snap", "doing")}>Start with food assistance</Link>
        <Link href="/checklist" className="btn-ghost">See my checklist →</Link>
      </div>
    </SiteShell>
  );
}
