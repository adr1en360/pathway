"use client";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Shell } from "@/components/Shell";
import { usePathway } from "@/lib/store";
import type { Facts } from "@/lib/engine";
import { cardList, firstMissing } from "@/lib/intake-cards";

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
const HELP = ["Food assistance (SNAP)", "WIC", "Medicaid", "Childcare help", "Free school meals"];

type Draft = Facts;
const EMPTY: Draft = { needs: [], adults: null, childAges: [], city: null, incomeBand: null, works: null, hours: null, pregnant: null, helpAlready: [] };

export default function Intake() {
  const { setFacts, loadDemo, reset, facts, ready } = usePathway();
  const router = useRouter();
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [step, setStep] = useState(0);
  const [children, setChildren] = useState(0);
  const [seeded, setSeeded] = useState(false);

  const cards = useMemo(() => cardList(draft.works), [draft.works]);

  // Coming back for a missing answer: restore what she already told us and open on the first
  // card she has not answered, so the route's button lands where its label says it does.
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
  function skip(field: keyof Draft) { setDraft((d) => ({ ...d, [field]: field === "pregnant" || field === "works" ? null : d[field] })); next(); }

  function finish() {
    setFacts({ ...draft, adults: draft.adults ?? 1, childAges: draft.childAges });
    router.push("/route");
  }

  const answered: { q: string; v: string }[] = [];
  if (step > cards.indexOf("needs") && draft.needs.length) answered.push({ q: "Help wanted", v: draft.needs.map((n) => NEEDS.find((x) => x.id === n)?.label ?? n).join(", ") });
  if (draft.adults != null && step > cards.indexOf("household")) answered.push({ q: "Who lives with you", v: `You${draft.childAges.length ? ` and ${draft.childAges.length} children, ages ${draft.childAges.join(", ")}` : ""}` });
  if (draft.city && step > cards.indexOf("city")) answered.push({ q: "Where you live", v: draft.city });
  if (draft.incomeBand && step > cards.indexOf("income")) answered.push({ q: "Money in each month", v: BANDS.find((b) => b.id === draft.incomeBand)?.label ?? "" });

  return (
    <Shell where={done ? "All answered" : `Question ${Math.min(step + 1, cards.length)} of ${cards.length}`}>
      <div className="msg">What do you need help with? Answer with taps. Type only if none of these fit.</div>

      {answered.map((a) => (
        <div className="answered" key={a.q}>
          <div><div className="q">{a.q}</div><div className="v">{a.v}</div></div>
        </div>
      ))}

      {!done && current === "needs" && (
        <div className="slip">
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
        </div>
      )}

      {!done && current === "household" && (
        <div className="slip">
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
        </div>
      )}

      {!done && current === "city" && (
        <div className="slip">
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
        </div>
      )}

      {!done && current === "income" && (
        <form className="slip" onSubmit={(e) => { e.preventDefault(); next(); }}>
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
        </form>
      )}

      {!done && current === "work" && (
        <div className="slip">
          <div className="q">Do you work, or are you in school or training?</div>
          <p className="why">Childcare help asks this. Food help does not depend on it.</p>
          <div className="yesno">
            <button aria-pressed={draft.works === true} onClick={() => { setDraft((d) => ({ ...d, works: true })); }}>Yes</button>
            <button aria-pressed={draft.works === false} onClick={() => { setDraft((d) => ({ ...d, works: false })); next(); }}>No</button>
          </div>
          <div className="foot"><button type="button" onClick={() => skip("works")}>Skip this one</button></div>
        </div>
      )}

      {!done && current === "hours" && (
        <div className="slip">
          <div className="q">How many hours a week?</div>
          <p className="why">Childcare help is built around your working hours.</p>
          <div className="hoursval">{draft.hours ?? 24} hours</div>
          <input type="range" min={1} max={60} aria-label="Hours per week" value={draft.hours ?? 24} onChange={(e) => setDraft((d) => ({ ...d, hours: Number(e.target.value) }))} />
          <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
        </div>
      )}

      {!done && current === "pregnant" && (
        <div className="slip">
          <div className="q">Is anyone in the home pregnant?</div>
          <p className="why">Pregnancy opens WIC and changes the health cover check.</p>
          <div className="yesno">
            <button aria-pressed={draft.pregnant === true} onClick={() => { setDraft((d) => ({ ...d, pregnant: true })); next(); }}>Yes</button>
            <button aria-pressed={draft.pregnant === false} onClick={() => { setDraft((d) => ({ ...d, pregnant: false })); next(); }}>No</button>
          </div>
          <div className="foot"><button type="button" onClick={() => skip("pregnant")}>Skip this one</button></div>
        </div>
      )}

      {!done && current === "help" && (
        <div className="slip">
          <div className="q">Do you already get any of these?</div>
          <p className="why">Help you already have can prove things for the next programme, so you do not prove them twice.</p>
          <div className="taps" role="group" aria-label="Help you already get" style={{ marginTop: 14 }}>
            {HELP.map((h) => (
              <button key={h} className="tap" aria-pressed={draft.helpAlready.includes(h)}
                onClick={() => setDraft((d) => ({ ...d, helpAlready: d.helpAlready.includes(h) ? d.helpAlready.filter((x) => x !== h) : [...d.helpAlready, h] }))}>
                {h}
              </button>
            ))}
            <button className="tap" aria-pressed={draft.helpAlready.length === 0} onClick={() => setDraft((d) => ({ ...d, helpAlready: [] }))}>None of these</button>
          </div>
          <div className="foot"><button type="button" onClick={next}>Not sure</button><button type="button" onClick={next}>Skip this one</button></div>
        </div>
      )}

      {done ? (
        <>
          <button className="cta" onClick={finish}>Show my route</button>
          <p className="fineprint">You can change any answer later.</p>
        </>
      ) : (
        current !== "household" && current !== "city" && (
          <button className="cta" onClick={next}>Continue</button>
        )
      )}

      <div style={{ marginTop: 22, display: "flex", gap: 16, justifyContent: "center" }}>
        <button className="linkbtn" onClick={() => { loadDemo(false); router.push("/route"); }}>Use the demo family</button>
        <button className="linkbtn" onClick={() => { reset(); setDraft(EMPTY); setStep(0); setChildren(0); }}>Start over</button>
      </div>
    </Shell>
  );
}
