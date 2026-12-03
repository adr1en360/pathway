// Client for the Pathway engine.
//
// All eligibility logic lives in the Python engine (src/server.py), which reads the
// cited rules out of the graph through Relate's MCP server. This file only asks it
// questions over /api/* and maps the answers into the shapes the screens render.
//
// Nothing here decides eligibility. If you find arithmetic in this file, it is a bug.

export type Facts = {
  needs: string[];
  adults: number | null;
  childAges: number[];
  city: string | null;
  incomeBand: string | null;
  works: boolean | null;
  hours: number | null;
  pregnant: boolean | null;
  helpAlready: string[];
};

// Display only: the engine owns the band to figure mapping (src/server.py).
export const BAND_MONTHLY: Record<string, number> = {
  "under-1500": 1200,
  "1500-2500": 2400,
  "2500-3500": 3000,
  "over-3500": 4200,
};

export function householdSize(f: Facts): number {
  return (f.adults ?? 0) + f.childAges.length;
}

export type Verdict = "likely" | "open" | "undetermined" | "none";

export type ProgrammeResult = {
  id: string;
  name: string;
  verdict: Verdict;
  reason: string;
};

export type RouteStep = {
  id: string;
  title: string;
  stamp: string;
  stampKind: "now" | "wait" | "todo" | "done" | "blocked";
  body: string;
  note?: string;
  // Where she applies. The URL and its label come from the programme data in the graph,
  // never from a screen.
  applyUrl?: string;
  applyLabel?: string;
  applyNote?: string;
};

// The optional model layer, wording a packet the engine already computed. Null means either
// there is no key configured, or the wording tripped the fence, and the caller keeps its own
// fixed text. Nothing here decides anything.
export async function phraseChecklist(packet: unknown): Promise<string | null> {
  const r = await post<{ text: string | null; phrased: boolean }>("/api/phrase", {
    packet,
    kind: "checklist",
  });
  return r.phrased ? r.text : null;
}

export type DocItem = { name: string; detail: string };

// When her own answers disagree, the engine says so instead of picking one. It carries the
// citation it is resting on, so the screen prints a rule and not an opinion.
export type RouteNotice = {
  programme: string;
  name: string;
  message: string;
  reference?: string;
  sourceUrl?: string;
};
export type BlockerResult = { matched: boolean; text: string; needsConfirm?: boolean };

// ---- engine wire types (only what we read) -------------------------------------

type EngineTest = {
  test: string;
  test_name: string;
  status: string;
  reason: string;
  rule: { id: string };
};

type EngineProgramme = {
  programme: string;
  name: string;
  verdict: string;
  verdict_reason: string;
  tests: EngineTest[];
  missing_tests?: string[];
};

type EngineRoute = {
  steps: { id: string; label: string; kind: string; class: string; why: string }[];
  document_packet: string[];
  document_packet_names: string[];
  ordering: { after: string; before: string; class: string; why: string; rule: { id: string } }[];
  programme_notes?: Record<string, { note: string; source: string }>;
  programme_apply?: Record<string, { url: string | null; label: string | null; note: string | null }>;
  notices?: {
    programme: string;
    name: string;
    message: string;
    source_url: string | null;
    rule_text: string | null;
    reference: string | null;
    retrieved_date: string | null;
  }[];
  error?: string;
  unknown_income?: boolean;
};

export const GRAPH_ID: Record<string, string> = {
  snap: "SNAP",
  wic: "WIC",
  school: "SCHOOL_MEALS",
  ccdf: "CCDF",
  medicaid: "MEDICAID_CHIP",
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = (await r.json()) as T & { error?: string; detail?: string };
  if (data && typeof data === "object" && "error" in data && data.error) {
    throw new Error(String(data.detail ?? data.error));
  }
  return data as T;
}

function verdictOf(map: Record<string, EngineProgramme>, uiId: string): EngineProgramme | undefined {
  return map[GRAPH_ID[uiId]];
}

export async function qualify(f: Facts): Promise<ProgrammeResult[]> {
  const q = await post<{ programmes: EngineProgramme[] }>("/api/qualify", { facts: f });
  const map: Record<string, EngineProgramme> = {};
  for (const p of q.programmes ?? []) map[p.programme] = p;
  return Object.keys(GRAPH_ID).map((uiId) => {
    const p = verdictOf(map, uiId);
    const v: Verdict =
      !p ? "undetermined"
        : p.verdict === "likely eligible" ? "likely"
        : p.verdict === "possibly eligible" ? "open"
        : p.verdict === "open" ? "open"
        : p.verdict === "not eligible" ? "none"
        : "undetermined";
    return {
      id: uiId,
      name: p?.name ?? uiId,
      verdict: v,
      reason: p?.verdict_reason ?? "The engine did not return this programme.",
    };
  });
}

export async function loadRoute(f: Facts): Promise<{
  verdicts: ProgrammeResult[];
  steps: RouteStep[];
  docs: DocItem[];
  engineSteps: string[];
  notices: RouteNotice[];
}> {
  // Sequential, not parallel: each engine call opens the store, and Relate takes one
  // writer at a time. Two at once collide.
  const q = await post<{ programmes: EngineProgramme[] }>("/api/qualify", { facts: f });
  const r = await post<EngineRoute>("/api/route", { facts: f });
  if (r.error) throw new Error(r.error);
  if (r.unknown_income) throw new Error("missing-income");

  const map: Record<string, EngineProgramme> = {};
  for (const p of q.programmes ?? []) map[p.programme] = p;

  const snap = verdictOf(map, "snap");
  const wic = verdictOf(map, "wic");
  const school = verdictOf(map, "school");
  const ccdf = verdictOf(map, "ccdf");
  const medicaid = verdictOf(map, "medicaid");
  const snapLikely = snap?.verdict === "likely eligible";

  const verdicts: ProgrammeResult[] = Object.keys(GRAPH_ID).map((uiId) => {
    const p = verdictOf(map, uiId);
    const v: Verdict =
      !p ? "undetermined"
        : p.verdict === "likely eligible" ? "likely"
        : p.verdict === "possibly eligible" ? "open"
        : p.verdict === "open" ? "open"
        : p.verdict === "not eligible" ? "none"
        : "undetermined";
    return { id: uiId, name: p?.name ?? uiId, verdict: v, reason: p?.verdict_reason ?? "Not returned." };
  });

  // What the graph says this ordering buys her. The edges are the graph's; the phrasing
  // is the screen's, so nothing internal (ADJUNCT_INCOME, WIC_INCOME) reaches a person.
  const CONFER_PHRASE: Record<string, string> = {
    "apply-wic": "covers the income test for WIC",
    "apply-school_meals": "certifies the children for free school meals",
  };
  const phrases = r.ordering
    .filter((o) => o.before === "apply-snap")
    .map((o) => CONFER_PHRASE[o.after])
    .filter(Boolean);
  const conferral = phrases.length
    ? `Getting this first ${phrases.join(" and ")}. Both are cited rules.`
    : undefined;

  const clinic = r.steps.find((s) => s.id === "act-wic_clinic");
  const waitNote = r.programme_notes?.CCDF?.note ?? "";

  const applyFor = (uiId: string) => {
    const a = r.programme_apply?.[GRAPH_ID[uiId]];
    if (!a) return {};
    return { applyUrl: a.url ?? undefined, applyLabel: a.label ?? undefined, applyNote: a.note ?? undefined };
  };
  // School meals are directly certified when SNAP is on the route, so showing "apply through
  // your child's school" would contradict the step's own cited line and send her on an errand
  // she does not have. The note appears only when she really does have to apply.
  const schoolApply = snapLikely ? {} : applyFor("school");

  // The engine's verdict_reason is written for a log ("every required test is
  // satisfied"). The screen needs the fact behind it, so we take the reason off the
  // decisive test, which already carries the real numbers.
  const incomeReason = (p?: EngineProgramme) => {
    const t = p?.tests.find((x) => /income/i.test(x.test_name));
    return t && t.status === "satisfied" ? t.reason : undefined;
  };

  const snapIncome = incomeReason(snap);
  const snapBody = snapIncome
    ? `${cap(snapIncome)}. Apply first, before the others.`
    : `${snap?.verdict_reason ?? ""} Apply first, before the others.`;

  const wicBody = snapLikely
    ? "Food assistance covers the income test for WIC, so the approval letter is your income proof. Book the clinic appointment once it arrives."
    : `${cap(incomeReason(wic) ?? wic?.verdict_reason ?? "")}.${clinic ? ` ${cap(clinic.why)}.` : ""}`;

  const schoolBody = snapLikely
    ? "The school certifies the children from the SNAP record. Nothing to file."
    : "Your school can certify your child once food assistance is approved, or you can apply through the school.";

  const ccdfBody = `${cap(incomeReason(ccdf) ?? ccdf?.verdict_reason ?? "")}.${
    waitNote ? ` ${waitNote}` : ""
  } You prove this with your own papers either way.`;

  // Health cover was encoded from the Indiana Medicaid Policy Manual (Ch. 3000)
  // after this mapping was first written, and the step was never updated off
  // its placeholder: it claimed the table had not been read while the engine
  // was already returning likely eligible. The step now reads the verdict
  // like every other: the decisive test's reason when likely, the engine's
  // own reason when open, an honest undetermined when it cannot settle.
  const medicaidLikely = medicaid?.verdict === "likely eligible";
  const medicaidBody = medicaidLikely
    ? `${cap(incomeReason(medicaid) ?? medicaid?.verdict_reason ?? "")}.`
    : medicaid?.verdict === "possibly eligible" || medicaid?.verdict === "open"
      ? `${cap(medicaid?.verdict_reason ?? "")}. One more check settles it.`
      : "Pathway cannot settle health cover for this household yet, and it will not guess. This is not a refusal.";

  const steps: RouteStep[] = [
    {
      id: "snap",
      title: snap?.name ?? "Food assistance (SNAP)",
      stamp: snapLikely ? "Do now" : "Check first",
      stampKind: snapLikely ? "now" : "todo",
      body: snapBody,
      note: conferral,
      ...applyFor("snap"),
    },
    {
      id: "wic",
      title: wic?.name ?? "WIC",
      stamp: snapLikely ? "After step one" : "When ready",
      stampKind: "wait",
      body: wicBody,
      ...applyFor("wic"),
    },
    {
      id: "school",
      title: school?.name ?? "Free school meals",
      stamp: snapLikely ? "After step one" : "When ready",
      stampKind: "wait",
      body: schoolBody,
      ...schoolApply,
    },
    {
      id: "ccdf",
      title: ccdf?.name ?? "Help paying for childcare",
      stamp: "Do now",
      stampKind: "now",
      body: ccdfBody,
      ...applyFor("ccdf"),
    },
    {
      id: "medicaid",
      title: medicaid?.name ?? "Health cover (Medicaid and CHIP)",
      stamp: medicaidLikely ? "Do now" : "One more check",
      stampKind: medicaidLikely ? "now" : "todo",
      body: medicaidBody,
      ...applyFor("medicaid"),
    },
  ];

  // A programme the engine has ruled out is not a step to take. It used to be rendered like
  // any other, with the failing test's own words as its instruction, so the screen said "do
  // this" and "a required test fails" at the same time. The programme pages still explain
  // what each programme tests and who it is for.
  const ruledOut = new Set(
    Object.keys(GRAPH_ID).filter((uiId) => verdictOf(map, uiId)?.verdict === "not eligible"),
  );

  return {
    verdicts,
    steps: steps.filter((s) => !ruledOut.has(s.id)),
    docs: docsFrom(r),
    engineSteps: r.steps.map((s) => s.id),
    notices: (r.notices ?? []).map((n) => ({
      programme: n.programme,
      name: n.name,
      message: n.message,
      reference: n.reference ?? undefined,
      sourceUrl: n.source_url ?? undefined,
    })),
  };
}

function cap(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

const DOC_DETAIL: Record<string, string> = {
  PROOF_INCOME: "Recent pay slips, or your food assistance approval letter once you have it. Childcare needs your own pay slips either way.",
  PROOF_RESIDENCY: "A bill or letter with your name and address. If you cannot get one, a written statement from a third party who knows where you live counts for health cover.",
  WORK_HOURS_PROOF: "A letter from your employer, or your timesheet. Childcare needs proof that you work or study.",
  TANF_BENEFIT_LETTER: "Your TANF benefit letter, if you receive cash assistance.",
  THIRD_PARTY_RESIDENCY_LETTER: "A signed statement from someone who knows where you live.",
  PHOTO_ID: "For you.",
  BIRTH_CERTIFICATE: "One per child.",
};

function docsFrom(r: EngineRoute): DocItem[] {
  const docs: DocItem[] = r.document_packet.map((id, i) => ({
    name: r.document_packet_names[i] ?? id,
    detail: DOC_DETAIL[id] ?? "Needed for the steps above.",
  }));
  // The WIC appointment needs these, which is a document list, not an eligibility test.
  docs.push(
    { name: "Photo ID", detail: "Needed at the WIC appointment, for you and the children." },
    { name: "Birth certificates and immunisation records", detail: "Needed at the WIC appointment for each child." },
  );
  return docs;
}

export type BlockerOutcome = {
  matched: boolean;
  question?: string;
  text: string;
  needsConfirm: boolean;
};

export async function handleBlocker(
  programmeId: string,
  report: string,
  confirm: boolean,
  candidateSteps: string[],
): Promise<BlockerOutcome> {
  const graph = GRAPH_ID[programmeId] ?? programmeId;
  const candidates = [`apply-${graph.toLowerCase()}`, ...candidateSteps];
  let lastError = "";

  for (const stepId of candidates) {
    let res: {
      error?: string;
      matched?: { name?: string } | null;
      question?: string;
      message?: string;
      resolution?: string;
      ask_the_agency?: string;
      fallback?: string;
      replanned?: boolean;
    };
    try {
      res = await post("/api/blocker", { stepId, report, confirm });
    } catch (e) {
      // the engine rejects a step id it does not hold; try the next candidate
      lastError = e instanceof Error ? e.message : String(e);
      continue;
    }
    if (!confirm) {
      return {
        matched: Boolean(res.matched),
        question: res.question,
        text: res.question ?? res.message ?? "",
        needsConfirm: Boolean(res.matched),
      };
    }
    const text = res.replanned
      ? `${res.resolution ?? ""}. That is the rule, so the route survives.`
      : `${res.message ?? "No cited alternative."} ${res.ask_the_agency ?? ""} ${res.fallback ?? ""}`.trim();
    return { matched: Boolean(res.matched), text, needsConfirm: false };
  }
  return {
    matched: false,
    text: `The engine could not take that report (${lastError || "no step matched"}). Nothing has changed.`,
    needsConfirm: false,
  };
}

export const DEMO_FACTS: Facts = {
  needs: ["food", "childcare"],
  adults: 1,
  childAges: [2, 4, 7],
  city: "Indianapolis, Indiana",
  incomeBand: "1500-2500",
  works: true,
  hours: 24,
  pregnant: false,
  helpAlready: [],
};