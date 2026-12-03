// The programme pages' content. Written once, from the same sources the
// graph cites; the index and the five detail pages both render from here,
// so a correction lands in one place. The apply destinations are the
// verified official ones, as the apply-links amendment requires: they
// live in programme data, never typed into a screen.

export type ProgrammeContent = {
  id: string;
  eyebrow: string;
  name: string;
  short: string; // one line, for the home rows
  intro: string;
  limitLine: string; // household of 4, for the index
  applyWhere: string; // short, for the index
  unlocksLine?: string; // index, amber line
  tests: { name: string; desc: string; cite?: string }[];
  unlocks: string;
  documents: string;
  apply: { where: string; url: string | null; label: string };
  honest: string;
};

export const PROGRAMMES: ProgrammeContent[] = [
  {
    id: "snap",
    eyebrow: "PROGRAMMES · FOOD ASSISTANCE",
    name: "Food assistance (SNAP)",
    short: "Monthly help with groceries, loaded on a Hoosier Works card.",
    intro:
      "Monthly help with groceries, on a Hoosier Works card. It is step 1 on most routes, and the reason is on this page: its approval does work for two other programmes.",
    limitLine: "Under $3,575 a month gross",
    applyWhere: "FSSA Benefits Portal",
    unlocksLine: "Unlocks: WIC's income test · free school meals",
    tests: [
      { name: "You live in Indiana", desc: "The programme is run by the state, so the rules on this page are Indiana's reading of the federal ones." },
      { name: "Your household", desc: "The people who live together and share food. Pathway asks who they are once and reuses the answer everywhere." },
      { name: "Gross income", desc: "Under $3,575 a month for a household of 4, before deductions.", cite: "Federal limit Indiana follows, from 1 October 2026" },
      { name: "Net income", desc: "Under $2,750 a month for a household of 4, after the deductions the rules allow.", cite: "Federal limit Indiana follows, from 1 October 2026" },
    ],
    unlocks:
      "Two edges leave this programme. Its approval satisfies WIC's income test, under the federal rule for adjunctive eligibility (7 CFR 246.7). And it certifies school-age children for free school meals directly, with no second form (7 CFR 245.2). No other programme on the graph unlocks as much, which is why the route starts here.",
    documents: "Photo ID · proof of where you live · proof of income",
    apply: {
      where: "Online on the state's portal, by phone on 1-800-403-0864, or at a local Division of Family Resources office.",
      url: "https://fssabenefits.in.gov/bp/#/",
      label: "Apply on the official site · FSSA Benefits Portal",
    },
    honest:
      "Pathway's word is \"likely eligible\". The office interviews you and decides. If the answer is no, tell Pathway what the letter says and the route re-plans.",
  },
  {
    id: "wic",
    eyebrow: "PROGRAMMES · BABY AND CHILD NUTRITION",
    name: "Baby and child nutrition (WIC)",
    short: "Food packages, nutrition support and clinic care for mothers and children under 5.",
    intro:
      "Food packages, nutrition support and clinic care for mothers and young children. It is the programme the route works hardest to make easy, because its hardest test is borrowed from step 1.",
    limitLine: "Under $61,050 a year, or approved for SNAP",
    applyWhere: "Your local WIC clinic",
    tests: [
      { name: "Category", desc: "Pregnant, a new mother, or a child under 5. WIC is the only programme on the graph with an age door this narrow." },
      { name: "You live in Indiana", desc: "WIC is delivered by local clinics across all 92 counties." },
      { name: "Income", desc: "Under $61,050 a year for a household of 4, at 185% of the federal poverty line. Or no income test at all, if the household already gets food assistance, TANF or Medicaid.", cite: "Adjunctive eligibility, 7 CFR 246.7" },
      { name: "The clinic's own check", desc: "At the appointment, the clinic does a short health and diet assessment. Only the clinic can do this part." },
    ],
    unlocks:
      "Nothing leaves this programme. It is a destination, not a bridge. What flows into it matters more: a food assistance or Medicaid approval satisfies its income test before she reaches the clinic.",
    documents: "Photo ID for you and the children · proof of where you live · proof of income, or the award letter · immunisation records for children under 2",
    apply: {
      where: "There is no online application in Indiana. Find the clinic for your county and book the certification appointment. Help line: 1-800-522-0874.",
      url: "https://www.in.gov/health/wic/how-do-i-apply-for-wic",
      label: "Find your clinic",
    },
    honest:
      "Pathway cannot finish this one on a screen. The clinic visit is part of the programme, children present. What Pathway removes is the paperwork hunt before it.",
  },
  {
    id: "medicaid",
    eyebrow: "PROGRAMMES · HEALTH COVER",
    name: "Health cover (Medicaid and CHIP)",
    short: "Health cover for children and parents, judged by age bands.",
    intro:
      "Health cover judged person by person, by age band. It is the programme Pathway nearly shipped as a guess, and did not: its standards sit in a state manual, and the manual had to be read first.",
    limitLine: "By age band, up to $5,720 a month",
    applyWhere: "FSSA Benefits Portal",
    tests: [
      { name: "Children under 1", desc: "Household income under $5,720 a month for 4, at 208% of the poverty line.", cite: "Indiana Medicaid Policy Manual, Chapter 3000, from 1 March 2026" },
      { name: "Children aged 1 to 5", desc: "Under $3,878 a month for a household of 4, at 141%.", cite: "Indiana Medicaid Policy Manual, Chapter 3000" },
      { name: "Children aged 6 to 18", desc: "Under $2,915 a month for a household of 4, at 106%. A bridge band reaches $4,345 at 158% for children who fit its conditions.", cite: "Indiana Medicaid Policy Manual, Chapter 3000" },
      { name: "Pregnant women", desc: "Under $5,720 a month for a household of 4, at 208%.", cite: "Indiana Medicaid Policy Manual, Chapter 3000" },
      { name: "Adults 19 to 64", desc: "Under $3,658 a month for a household of 4, at 133%, through the Healthy Indiana Plan.", cite: "Indiana Medicaid Policy Manual, Chapter 3000" },
      { name: "Proof of where you live", desc: "A document in your name, or a written statement from a third party who knows where you live. The manual accepts the statement in its own words.", cite: "Indiana Medicaid Policy Manual, residency rule" },
    ],
    unlocks:
      "One edge leaves it. A Medicaid approval satisfies WIC's income test for the person certified, under the same adjunctive eligibility rule. It is the graph's second source, narrower than food assistance because it reaches one person at a time, not the whole household.",
    documents: "Photo ID · proof of where you live · proof of income",
    apply: {
      where: "Online on the state's portal, the same one that takes the food assistance application.",
      url: "https://fssabenefits.in.gov/bp/#/",
      label: "Apply on the official site · FSSA Benefits Portal",
    },
    honest:
      "The manual's figures are net income standards, and the state also sets aside 5% of income before judging, which can only help. Where the comparison is not safe, Pathway says undetermined and names the missing test, rather than guessing. For household sizes other than 4, the Medicaid table is not yet encoded, and Pathway says so.",
  },
  {
    id: "ccdf",
    eyebrow: "PROGRAMMES · CHILDCARE HELP",
    name: "Childcare help (CCDF)",
    short: "Help paying for childcare while a parent works or trains.",
    intro:
      "Help paying for childcare while a parent works. It is also the programme where Pathway's honesty is tested hardest, because the true answer includes a wait.",
    limitLine: "Under $3,713 a month gross",
    applyWhere: "Early Ed Connect",
    tests: [
      { name: "You live in Indiana", desc: "Run by the state's Office of Early Childhood and Out-of-School Learning." },
      { name: "Income", desc: "Under $3,713 a month gross for a household of 4, at 135% of the federal poverty line.", cite: "FSSA child care assistance page" },
      { name: "A reason for care", desc: "A parent working, in school, or in training. Childcare help exists so the work can happen." },
      { name: "The child's age", desc: "From birth to age 13, with a provider the programme accepts." },
    ],
    unlocks:
      "Nothing leaves this programme, and one common belief is wrong: a food assistance approval does not unlock it. Childcare counts income its own way, and food assistance income being left out of that count is an exclusion, not an unlock. The graph has no such edge, on purpose.",
    documents: "Proof of income · your work hours · proof of where you live",
    apply: {
      where: "Online through Early Ed Connect, the state's application for childcare help and On My Way Pre-K.",
      url: "https://earlyedconnect.fssa.in.gov/onlineApp/home",
      label: "Apply on the official site · Early Ed Connect",
    },
    honest:
      "Indiana places new applicants on a waiting list. Families on the list are asked to confirm their details every 90 days to hold their place. The state publishes no date for when a place opens, so Pathway shows the wait and promises nothing.",
  },
  {
    id: "school",
    eyebrow: "PROGRAMMES · SCHOOL MEALS",
    name: "School meals",
    short: "Free school meals for children in school.",
    intro:
      "Free school meals for the children. The shortest page on the graph, because for most families on a route there is nothing to apply for at all.",
    limitLine: "Certified free through SNAP",
    applyWhere: "Your child's school",
    tests: [
      { name: "Door one: direct certification", desc: "If the household gets food assistance or TANF, the children are certified for free school meals on that approval. No form, no second income test.", cite: "Direct certification, 7 CFR 245.2" },
      { name: "Door two: the school's form", desc: "Without that approval, the school takes a household application and judges free or reduced price meals by income." },
    ],
    unlocks:
      "Nothing leaves this programme. It is where an edge lands, not where one starts: the food assistance approval arrives here and turns into meals, without the mother carrying anything across.",
    documents: "Nothing, through door one. The school's own form, through door two.",
    apply: {
      where: "Through your child's school. There is no state portal for this programme.",
      url: null,
      label: "Ask at the school office",
    },
    honest:
      "If the route reaches this page without food assistance, Pathway says which door is open and what the school's form will ask. It does not invent a link that does not exist.",
  },
];

export function programmeById(id: string): ProgrammeContent | undefined {
  return PROGRAMMES.find((p) => p.id === id);
}
