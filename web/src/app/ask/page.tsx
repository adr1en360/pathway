"use client";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { usePathway } from "@/lib/store";
import type { Facts } from "@/lib/engine";
import { cardList, firstMissing, HELP_CHOICES } from "@/lib/intake-cards";

// The intake as a chat, per the Paper design: a familiar thread, the forms
// melding out of it, and her progress as a path down the side. The logic is
// the card flow that already shipped (same draft state, same resume on the
// first missing answer); only the presentation changed. Typed answers are
// shown as her bubbles and are sent first to the engine's /understand, whose
// optional model layer reads them into the same facts the cards produce.
// With no key configured the engine returns no facts, and the chat falls
// back to its keyword match on the needs card, then to the cards themselves.

const NEEDS = [
  { id: "food", label: "Food" },
  { id: "childcare", label: "Childcare" },
  { id: "health-cover", label: "Health cover" },
  { id: "school-meals", label: "School meals" },
];
const BANDS = [
  { id: "under-1500", label: "Under $1,500" },
  { id: "1500-2500", label: "$1,500 to $2,500" },
  { id: "2500-3500", label: "$2,500 to $3,500" },
  { id: "over-3500", label: "Over $3,500" },
];
const RAIL: Record<string, string> = {
  needs: "What you need",
  household: "Your household",
  city: "Where you live",
  income: "Money coming in",
  work: "Work or training",
  hours: "Your hours",
  pregnant: "Pregnancy",
  help: "Help you already get",
};

type Draft = Facts;
const EMPTY: Draft = { needs: [], adults: null, childAges: [], city: null, incomeBand: null, works: null, hours: null, pregnant: null, helpAlready: [] };

export default function Intake() {
  const { setFacts, loadDemo, reset, facts, ready } = usePathway();
  const router = useRouter();
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [step, setStep] = useState(0);
  const [children, setChildren] = useState(0);
  const [seeded, setSeeded] = useState(false);
  const [typed, setTyped] = useState<{ text: string; reply?: string }[]>([]);
  const [composer, setComposer] = useState("");

  const cards = useMemo(() => cardList(draft.works), [draft.works]);

  useEffect(() => {
    if (!ready || seeded) return;
    setSeeded(true);
    if (!facts) return;
    setDraft(facts);
    setChildren(facts.childAges.length);
    setStep(firstMissing(facts, cardList(facts.works)));
  }, [ready, seeded, facts]);

  const current = cards[Math.min(step, cards.length - 1)];
  const done = step >= cards.length;

  function next() { setStep((s) => s + 1); }
  function skip(field: keyof Draft) { setDraft((d) => ({ ...d, [field]: d[field] })); next(); }

  function finish() {
    setFacts({ ...draft, adults: draft.adults ?? 1, childAges: draft.childAges });
    router.push("/route");
  }

  // What the model layer made of her words, said back in one breath. Every
  // phrase names something it actually recorded; nothing is paraphrased.
  function summarise(f: Partial<Facts>): string {
    const parts: string[] = [];
    if (f.needs?.length) parts.push(`Added ${f.needs.map((n) => NEEDS.find((x) => x.id === n)?.label.toLowerCase() ?? n).join(" and ")}`);
    if (f.adults != null || f.childAges?.length) parts.push("Noted who lives with you");
    if (f.city) parts.push(`Noted ${f.city}`);
    if (f.incomeBand) parts.push("Noted your income");
    if (f.works != null || f.hours != null) parts.push("Noted your work");
    if (f.pregnant != null) parts.push("Noted your answer on pregnancy");
    if (f.helpAlready?.length) parts.push("Noted the help you already get");
    return parts.join(". ") + ".";
  }

  async function sendTyped() {
    const text = composer.trim();
    if (!text) return;
    setComposer("");
    const slot = typed.length;
    setTyped((x) => [...x, { text }]);
    const answer = (reply: string) =>
      setTyped((x) => x.map((m, i) => (i === slot ? { ...m, reply } : m)));

    // First, the model layer: her words read into facts by the engine. No
    // key, no network or nothing understood all land in the same place: the
    // fallback below, which is the behaviour this chat shipped with.
    try {
      const r = await fetch("/api/understand", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await r.json().catch(() => null);
      if (data?.understood && data.facts) {
        const f = data.facts as Partial<Facts>;
        const merged: Draft = {
          ...draft,
          needs: f.needs ? Array.from(new Set([...draft.needs, ...f.needs])) : draft.needs,
          helpAlready: f.helpAlready ? Array.from(new Set([...draft.helpAlready, ...f.helpAlready])) : draft.helpAlready,
          adults: f.adults ?? draft.adults,
          childAges: f.childAges ?? draft.childAges,
          city: f.city ?? draft.city,
          incomeBand: f.incomeBand ?? draft.incomeBand,
          works: f.works ?? draft.works,
          hours: f.hours ?? draft.hours,
          pregnant: f.pregnant ?? draft.pregnant,
        };
        setDraft(merged);
        if (f.childAges) setChildren(f.childAges.length);
        setStep((s) => Math.max(s, firstMissing(merged, cardList(merged.works))));
        answer(summarise(f));
        return;
      }
    } catch {
      // The engine did not answer. The fallback is the product, not an error.
    }

    let reply: string | undefined;
    if (current === "needs" && !done) {
      const t = text.toLowerCase();
      const match = NEEDS.find((n) =>
        (n.id === "food" && t.includes("food")) ||
        (n.id === "childcare" && (t.includes("child") || t.includes("care"))) ||
        (n.id === "health-cover" && (t.includes("health") || t.includes("doctor") || t.includes("medical"))) ||
        (n.id === "school-meals" && t.includes("school")));
      if (match) {
        setDraft((d) => ({ ...d, needs: d.needs.includes(match.id) ? d.needs : [...d.needs, match.id] }));
        reply = `Added ${match.label.toLowerCase()}. Tap anything else that fits, or continue.`;
      }
    }
    answer(reply ?? "Noted. The card is how I record it, so pick the closest answer there and I will get it exactly right.");
  }

  const answered: { q: string; v: string }[] = [];
  if (step > cards.indexOf("needs") && draft.needs.length) answered.push({ q: "Help wanted", v: draft.needs.map((n) => NEEDS.find((x) => x.id === n)?.label ?? n).join(", ") });
  if (draft.adults != null && step > cards.indexOf("household")) answered.push({ q: "Who lives with you", v: `You${draft.childAges.length ? ` and ${draft.childAges.length} children, ages ${draft.childAges.join(", ")}` : ""}` });
  if (draft.city && step > cards.indexOf("city")) answered.push({ q: "Where you live", v: draft.city });
  if (draft.incomeBand && step > cards.indexOf("income")) answered.push({ q: "Money in each month", v: BANDS.find((b) => b.id === draft.incomeBand)?.label ?? "" });
  if (draft.works != null && step > cards.indexOf("work")) answered.push({ q: "Work or training", v: draft.works ? "Yes" : "No" });
  if (draft.hours != null && step > cards.indexOf("hours")) answered.push({ q: "Hours a week", v: `${draft.hours}` });
  if (draft.pregnant != null && step > cards.indexOf("pregnant")) answered.push({ q: "Anyone pregnant", v: draft.pregnant ? "Yes" : "No" });

  const railState = (card: string, i: number) => {
    if (done || i < step) return "done";
    if (i === step) return "now";
    return "upcoming";
  };

  return (
    <SiteShell>
      <PageHead
        eyebrow="START YOUR ROUTE"
        title="Tell Pathway what you need."
        sub="Answer in the chat, by tapping or typing. Nothing you say here is sent to any agency. Pathway works out the route first, and you decide what to file."
      />
      <div className="chat-grid">
        <aside className="rail" aria-label="Your path so far">
          <div className="rlabel">YOUR PATH SO FAR</div>
          {cards.map((c, i) => {
            const st = railState(c, i);
            const ans = answered.find((a) => a.q === RAIL[c] || (c === "needs" && a.q === "Help wanted") || (c === "household" && a.q === "Who lives with you") || (c === "income" && a.q === "Money in each month") || (c === "work" && a.q === "Work or training") || (c === "hours" && a.q === "Hours a week") || (c === "pregnant" && a.q === "Anyone pregnant"));
            return (
              <div key={c} className={`rnode ${st}`}>
                <div className="rdot">{st === "done" ? "✓" : ""}</div>
                <div>
                  <div className="rt">{RAIL[c]}</div>
                  <div className="rs">{st === "done" ? (ans ? ans.v : "Answered") : st === "now" ? "You are here" : "Not answered yet"}</div>
                </div>
              </div>
            );
          })}
          <div className="demo-card">
            <div className="dt">Just looking? Use the demo family</div>
            <div className="dd">A mother in Indianapolis, three children, part-time work. Her route is already worked out.</div>
            <button className="dl" onClick={() => { loadDemo(false); router.push("/route"); }}>See their route</button>
            <button className="dl" onClick={() => { loadDemo(true); router.push("/tracker"); }}>See their tracker</button>
          </div>
        </aside>

        <div className="chat-main">
        <div className="thread">
          <div className="bubble">
            Hello. I work out what your family qualifies for, and the order to apply in, so one
            approval can unlock the next. What do you need help with? Tap, or type it in your own words.
          </div>

          {answered.map((a) => (
            <div className="answered-bar" key={a.q}>
              <span><span className="aq">{a.q}</span>{a.v}</span>
            </div>
          ))}

          {typed.map((m, i) => (
            <div key={i} style={{ display: "contents" }}>
              <div className="bubble her">{m.text}</div>
              {m.reply && <div className="bubble">{m.reply}</div>}
            </div>
          ))}

          {!done && current === "needs" && (
            <div className="embed"><div className="slip">
              <div className="q">What do you need help with?</div>
              <p className="why">Tap all that fit. This decides which programmes we check for you.</p>
              <div className="taps" role="group" aria-label="What you need help with" style={{ marginTop: 14 }}>
                {NEEDS.map((n) => (
                  <button key={n.id} className="tap" aria-pressed={draft.needs.includes(n.id)}
                    onClick={() => setDraft((d) => ({ ...d, needs: d.needs.includes(n.id) ? d.needs.filter((x) => x !== n.id) : [...d.needs, n.id] }))}>
                    {n.label}
                  </button>
                ))}
              </div>
              <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
            </div></div>
          )}

          {!done && current === "household" && (
            <div className="embed"><div className="slip">
              <div className="q">Who lives with you?</div>
              <p className="why">Programme limits count everyone in the home, and children&apos;s ages decide which help fits.</p>
              <p style={{ marginTop: 14, fontWeight: 600, fontSize: 15 }}>Adults, including you</p>
              <div className="stepper">
                <button aria-label="Fewer adults" onClick={() => setDraft((d) => ({ ...d, adults: Math.max(1, (d.adults ?? 1) - 1) }))}>−</button>
                <span className="n">{draft.adults ?? 1}</span>
                <button aria-label="More adults" onClick={() => setDraft((d) => ({ ...d, adults: Math.min(6, (d.adults ?? 1) + 1) }))}>+</button>
              </div>
              <p style={{ marginTop: 16, fontWeight: 600, fontSize: 15 }}>Children</p>
              <div className="stepper">
                <button aria-label="Fewer children" onClick={() => { const n = Math.max(0, children - 1); setChildren(n); setDraft((d) => ({ ...d, childAges: d.childAges.slice(0, n) })); }}>−</button>
                <span className="n">{children}</span>
                <button aria-label="More children" onClick={() => { const n = Math.min(8, children + 1); setChildren(n); setDraft((d) => ({ ...d, childAges: [...d.childAges, 4] })); }}>+</button>
              </div>
              {children > 0 && (
                <div className="ages">
                  {Array.from({ length: children }).map((_, i) => (
                    <label key={i}>Child {i + 1} age
                      <select aria-label={`Child ${i + 1} age`} value={draft.childAges[i] ?? 4}
                        onChange={(e) => setDraft((d) => { const ages = [...d.childAges]; ages[i] = Number(e.target.value); return { ...d, childAges: ages }; })}>
                        {Array.from({ length: 18 }).map((_, a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </label>
                  ))}
                </div>
              )}
              <div className="foot"><button type="button" onClick={() => { setDraft((d) => ({ ...d, adults: d.adults ?? 1 })); next(); }}>That is everyone</button></div>
            </div></div>
          )}

          {!done && current === "city" && (
            <div className="embed"><div className="slip">
              <div className="q">Where do you live?</div>
              <p className="why">The rules and offices are different in each state. Pathway&apos;s checked rules cover Indiana.</p>
              <div className="citypick">
                <label style={{ fontSize: 14, fontWeight: 600 }}>City and state
                  <select aria-label="City and state" value={draft.city ?? "Indianapolis, Indiana"} style={{ display: "block", width: "100%", marginTop: 6 }}
                    onChange={(e) => setDraft((d) => ({ ...d, city: e.target.value }))}>
                    <option>Indianapolis, Indiana</option>
                    <option>Fort Wayne, Indiana</option>
                    <option>Evansville, Indiana</option>
                    <option>Somewhere else</option>
                  </select>
                </label>
              </div>
              <div className="foot"><button type="button" onClick={() => { setDraft((d) => ({ ...d, city: d.city ?? "Indianapolis, Indiana" })); next(); }}>Continue with this</button><button type="button" onClick={next}>Skip this one</button></div>
            </div></div>
          )}

          {!done && current === "income" && (
            <div className="embed"><form className="slip" onSubmit={(e) => { e.preventDefault(); next(); }}>
              <div className="q">How much money comes in each month?</div>
              <p className="why">This decides which food help fits you. A rough idea is fine. Nobody sees this but you.</p>
              <div className="bands">
                {BANDS.map((b) => (
                  <span key={b.id}>
                    <input type="radio" name="income" id={b.id} checked={draft.incomeBand === b.id} onChange={() => setDraft((d) => ({ ...d, incomeBand: b.id }))} />
                    <label htmlFor={b.id}>{b.label} <span className="ring"></span></label>
                  </span>
                ))}
              </div>
              <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
            </form></div>
          )}

          {!done && current === "work" && (
            <div className="embed"><div className="slip">
              <div className="q">Do you work, or are you in school or training?</div>
              <p className="why">Childcare help asks this. Food help does not depend on it.</p>
              <div className="yesno">
                <button aria-pressed={draft.works === true} onClick={() => { setDraft((d) => ({ ...d, works: true })); }}>Yes</button>
                <button aria-pressed={draft.works === false} onClick={() => { setDraft((d) => ({ ...d, works: false })); next(); }}>No</button>
              </div>
              <div className="foot"><button type="button" onClick={() => skip("works")}>Skip this one</button></div>
            </div></div>
          )}

          {!done && current === "hours" && (
            <div className="embed"><div className="slip">
              <div className="q">How many hours a week?</div>
              <p className="why">Childcare help is built around your working hours.</p>
              <div className="hoursval">{draft.hours ?? 24} hours</div>
              <input type="range" min={1} max={60} aria-label="Hours per week" value={draft.hours ?? 24} onChange={(e) => setDraft((d) => ({ ...d, hours: Number(e.target.value) }))} />
              <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
            </div></div>
          )}

          {!done && current === "pregnant" && (
            <div className="embed"><div className="slip">
              <div className="q">Is anyone in the home pregnant?</div>
              <p className="why">Pregnancy opens WIC and changes the health cover check.</p>
              <div className="yesno">
                <button aria-pressed={draft.pregnant === true} onClick={() => { setDraft((d) => ({ ...d, pregnant: true })); next(); }}>Yes</button>
                <button aria-pressed={draft.pregnant === false} onClick={() => { setDraft((d) => ({ ...d, pregnant: false })); next(); }}>No</button>
              </div>
              <div className="foot"><button type="button" onClick={() => skip("pregnant")}>Skip this one</button></div>
            </div></div>
          )}

          {!done && current === "help" && (
            <div className="embed"><div className="slip">
              <div className="q">Do you already get any of these?</div>
              <p className="why">Help you already have can prove things for the next programme, so you do not prove them twice.</p>
              <div className="taps" role="group" aria-label="Help you already get" style={{ marginTop: 14 }}>
                {HELP_CHOICES.map((h) => (
                  <button key={h.id} className="tap" aria-pressed={draft.helpAlready.includes(h.id)}
                    onClick={() => setDraft((d) => ({ ...d, helpAlready: d.helpAlready.includes(h.id) ? d.helpAlready.filter((x) => x !== h.id) : [...d.helpAlready, h.id] }))}>
                    {h.label}
                  </button>
                ))}
                <button className="tap" aria-pressed={draft.helpAlready.length === 0} onClick={() => setDraft((d) => ({ ...d, helpAlready: [] }))}>None of these</button>
              </div>
              <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
            </div></div>
          )}

          {done ? (
            <div className="embed">
              <button className="cta" onClick={finish}>Show my route</button>
              <p className="fineprint">You can change any answer later.</p>
            </div>
          ) : (
            current !== "household" && current !== "city" && (
              <div className="embed"><button className="cta" onClick={next}>Continue</button></div>
            )
          )}

        </div>

          {!done && (
            <form className="composer" onSubmit={(e) => { e.preventDefault(); sendTyped(); }}>
              <input aria-label="Type your answer" placeholder="Type your answer, or use the card" value={composer} onChange={(e) => setComposer(e.target.value)} />
              <button type="submit" aria-label="Send">↑</button>
            </form>
          )}
          <p className="fineprint" style={{ textAlign: "left" }}>
            Nothing is sent to any agency.{" "}
            <button className="linkbtn" onClick={() => { reset(); setDraft(EMPTY); setChildren(0); setStep(0); setTyped([]); }}>Start again</button>
          </p>
        </div>
      </div>
    </SiteShell>
  );
}
