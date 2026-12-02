import Link from "next/link";
import { SiteShell, PageHead } from "@/components/SiteShell";

const OFFICES = [
  { t: "Food assistance, health cover, cash help", d: "The state office that runs all three. Applications, interviews, case questions.", a: "FSSA · 1-800-403-0864", href: undefined },
  { t: "WIC clinics", d: "Find your clinic, book or move a certification appointment.", a: "WIC · 1-800-522-0874", href: undefined },
  { t: "Childcare help", d: "Questions about the waiting list, your place on it, and eligible providers.", a: "Child Care Support · 1-800-299-1627", href: undefined },
  { t: "Everything else local", d: "Food banks, housing help, utilities, and services Pathway does not cover. Indiana 211 is free and answers day and night.", a: "Dial 211", href: undefined },
];

const OWED = [
  { t: "Pathway said undetermined", d: "That means a rule or a fact is missing, and Pathway named which one. The programme page for that benefit shows the test it could not settle and where the answer lives.", a: "Read the programme page", href: "/programmes" },
  { t: "A document was refused", d: "Do not start again. Tell Pathway in the chat what the letter said. If the rules accept another proof, Pathway finds it. If they do not, it gives you the exact question to ask the office.", a: "Open the chat", href: "/ask" },
  { t: "Pathway cannot answer my question", d: "Then the honest answer is the official document. Every programme page names its source, and the office lines above reach the people who decide.", a: "See the programmes", href: "/programmes" },
];

export default function Help() {
  return (
    <SiteShell current="help">
      <PageHead
        eyebrow="HELP"
        title="When you need a person, or an answer Pathway owes you."
        sub="Pathway answers from the rules it holds. When the answer is not in them, it says so and sends you to the office or the document that does hold it. These are the real doors."
      />
      <div className="section-label" style={{ marginTop: 34 }}>THE OFFICES</div>
      {OFFICES.map((o) => (
        <div key={o.t} className="panel-card help-row">
          <div>
            <div style={{ fontSize: 16.5, fontWeight: 700 }}>{o.t}</div>
            <p style={{ fontSize: 14.5, lineHeight: 1.5, color: "var(--muted)", marginTop: 4, maxWidth: 700 }}>{o.d}</p>
          </div>
          <span className="ha">{o.a}</span>
        </div>
      ))}

      <div className="section-label">ANSWERS PATHWAY OWES YOU</div>
      {OWED.map((o) => (
        <div key={o.t} className="panel-card help-row">
          <div>
            <div style={{ fontSize: 16.5, fontWeight: 700 }}>{o.t}</div>
            <p style={{ fontSize: 14.5, lineHeight: 1.5, color: "var(--muted)", marginTop: 4, maxWidth: 700 }}>{o.d}</p>
          </div>
          <Link href={o.href} className="ha" style={{ textDecoration: "none" }}>{o.a} →</Link>
        </div>
      ))}
    </SiteShell>
  );
}
