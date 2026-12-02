import { SiteShell, PageHead } from "@/components/SiteShell";

const STEPS = [
  {
    n: "1",
    t: "She tells it once",
    d: "In a chat that looks like any chat she already uses. She taps a suggestion or types what she needs. The questions arrive one at a time, and the forms open out of the chat, so she can type an answer or fill it in. Pathway asks only for facts it still needs, and her answers so far run down the side, as a path filling in.",
  },
  {
    n: "2",
    t: "The graph does the work",
    d: "Her facts are checked against each programme's tests, read from the official rules and manuals, with the source attached to every rule. Then Pathway walks the connections between programmes and builds the route: which application first, because its approval satisfies another's test, which documents cover the most steps, which office decides.",
  },
  {
    n: "3",
    t: "She tracks it, and it re-plans",
    d: "Every step has a state: ready, waiting, blocked, done. When one approval lands, the steps it unlocks open on their own. When something is refused, she says what happened, in her own words, and Pathway looks for the accepted alternative in the rules, the way the manual's own sentence answers a refused proof of address.",
  },
];

export default function HowItWorks() {
  return (
    <SiteShell current="how">
      <PageHead
        eyebrow="HOW IT WORKS"
        title="One conversation. One route. Nothing carried twice."
        sub="Pathway is built on a simple observation: the programmes are not five separate doors. They are one system with an order hidden inside it, and the order is where families lose weeks."
      />
      <div style={{ marginTop: 30 }}>
        {STEPS.map((s) => (
          <div key={s.n} className="panel-card" style={{ display: "flex", gap: 18 }}>
            <div style={{ flex: "none", width: 40, height: 40, borderRadius: "50%", background: "var(--accent)", color: "var(--on-accent)", fontFamily: "var(--font-display)", fontSize: 18, display: "flex", alignItems: "center", justifyContent: "center" }}>{s.n}</div>
            <div>
              <div style={{ fontFamily: "var(--font-display)", fontSize: 21 }}>{s.t}</div>
              <p style={{ fontSize: 15, lineHeight: 1.55, marginTop: 6, maxWidth: 860 }}>{s.d}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="amber-panel">
        <div className="ap-title">How an answer is decided</div>
        <p className="ap-body">
          Not by a model, and not by opinion. Every verdict comes from a rule that was read in the
          source document and stored with its citation, its quoted text and its dates. Where the
          rules do not settle her case, Pathway says undetermined and names the missing test. A
          model, when one is connected, only reads her typed words and writes the graph&apos;s
          answers in simpler English. It generates words, never facts.
        </p>
      </div>
      <div className="apply-panel" style={{ background: "var(--selected-bg)" }}>
        <div>
          <div className="ap2-title" style={{ fontFamily: "var(--font-display)", fontSize: 18 }}>What Pathway cannot do</div>
          <div className="ap2-body" style={{ color: "var(--ink)", fontSize: 15, lineHeight: 1.55, maxWidth: 900 }}>
            It cannot file an application for her, decide her case, or move her up a waiting list.
            The agencies decide. What it removes is the part that was never her job: holding the map
            of how the programmes connect, in her head, while being bounced between offices.
          </div>
        </div>
      </div>
    </SiteShell>
  );
}
