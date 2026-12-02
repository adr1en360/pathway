import { notFound } from "next/navigation";
import { SiteShell, PageHead } from "@/components/SiteShell";
import { PROGRAMMES, programmeById } from "@/lib/programmes-content";

export function generateStaticParams() {
  return PROGRAMMES.map((p) => ({ id: p.id }));
}

export default async function ProgrammePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const p = programmeById(id);
  if (!p) notFound();

  return (
    <SiteShell current="programmes">
      <PageHead eyebrow={p.eyebrow} title={p.name} sub={p.intro} />

      <div className="section-label" style={{ marginTop: 34 }}>THE TESTS IT RUNS</div>
      {p.tests.map((t) => (
        <div key={t.name} className="test-card">
          <div className="tn">{t.name}</div>
          <div className="td">{t.desc}</div>
          {t.cite && <div className="tc">{t.cite}</div>}
        </div>
      ))}

      <div className="section-label">WHAT ITS APPROVAL UNLOCKS</div>
      <p style={{ fontSize: 15, lineHeight: 1.55, maxWidth: 900, marginBottom: 16 }}>{p.unlocks}</p>

      <div className="section-label">DOCUMENTS IT ASKS FOR</div>
      <p style={{ fontSize: 15, marginBottom: 20 }}>{p.documents}</p>

      <div className="apply-panel">
        <div>
          <div className="ap2-title">Where to apply</div>
          <div className="ap2-body">{p.apply.where}</div>
        </div>
        {p.apply.url
          ? <a href={p.apply.url} target="_blank" rel="noreferrer">{p.apply.label} →</a>
          : <span style={{ color: "var(--accent-deep)", fontWeight: 700, fontSize: 14.5, whiteSpace: "nowrap" }}>{p.apply.label}</span>}
      </div>

      <div className="amber-panel">
        <div className="ap-title">The honest limit</div>
        <p className="ap-body">{p.honest}</p>
      </div>
    </SiteShell>
  );
}
