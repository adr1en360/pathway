# Pathway

**A benefits navigator that works the whole journey, not just the referral.**
One mother in Indianapolis describes her situation once. The agent works out which programmes she
likely qualifies for, builds the ordered route through them as a graph, tells her the smallest set of
documents that covers everything, and tracks her step by step until the benefit is actually in her
hands — re-planning with a cited alternative when a step fails.

Built for the **Relate by Neo4j Hackathon**. MIT.

> **Status: the engine is built; the interface is not.** The cited rules layer, the graph schema, the
> seeded store and all five operations — `qualify`, `build_route`, `complete_step`,
> `handle_blocker`, `inspect_journey` — are built and tested from the command line. Screens are next.
> This README says what exists and what does not.

## API keys: none are required

The whole journey — intake, qualification, the route, the tracker and blocker recovery — runs with
**no API key of any kind**. Intake is card-driven and its order is deterministic: the next missing fact
from the qualification list, never chosen by a model.

A model is an **optional** layer over exactly two things: reading a free-text opening, and reading a
free-text blocker report ("they said I need proof of address"). With no key, both fall back to fixed
choices and the user loses nothing structural.

**Provider and model, for the optional layer only:** OpenAI `gpt-4o-mini`, keyed by `OPENAI_API_KEY`.
`OPENAI_BASE_URL` can point at any OpenAI-compatible endpoint instead. That layer is **not built**, so
this entry uses no paid service, no model and no key today. Naming it here is the disclosure the rules
ask for, not a dependency: nothing in the current build reads `OPENAI_API_KEY`.

---

## Why the graph is the product

Eligibility is **partial**. A programme is not simply locked or unlocked — each of its tests is
satisfied or open, and finishing one programme satisfies *some* tests of another while the rest stay
open.

One SNAP approval in Indiana satisfies **three** different things:

- WIC's income test (7 CFR 246.7(d)(2)(vi) — adjunctive eligibility),
- free school meals for the children (7 CFR 245.2 — direct certification),
- and it issues the SNAP notice that documents the WIC claim.

A checklist cannot express that. Neither can a table of "you may qualify for". The route is a
traversal: which tests are already satisfied, which documents cover the most of what is still open, and
which steps depend on which.

## Storage mode: a single `.rl` file, deliberately

The store is **`data/pathway.rl`** — Relate's single-file mode. The committed file is the **clean
seed**: the cited rules, the tests, the documents and the organisations, and nothing else. A journey is
created at run time, in the same file, and that is the point of the format: one file holds the rule and
one family's live state side by side, so a judge can open it without starting the app. The committed
seed carries no `Journey` and no `Step`, and `tests/test_frontier.py` asserts that.

Rebuild it from the committed sources at any time:

```bash
python src/seed.py          # deterministic: same input, same store
```

## Quickstart

```bash
pip install relate-db        # or install the CLI: https://relatedb.ai
python src/seed.py           # builds data/pathway.rl from data/rules.json
relate -d data/pathway.rl --json -c "MATCH (n) RETURN count(n) AS nodes"
```

If the binary is not on `PATH`, point at it: `RELATE_BIN=/path/to/relate python src/seed.py`.

Check the route logic on its own, with no app and no framework:

```bash
python tests/test_frontier.py
```

It copies the store to a scratch file, walks a journey through four states, and asserts the
frontier matches a recomputation from the same step states at every stage. It also asserts that
`data/pathway.rl` still holds no journey, so the committed file stays a clean seed.

Prove the graph earns its keep — ask who can satisfy one WIC test:

```bash
relate -d data/pathway.rl --json -c \
  "MATCH (p:Programme)-[r:SATISFIES_TEST]->(t:Test) WHERE t.id = 'WIC_INCOME' RETURN p.name, r.kind, r.source_url"
```

## Run the web app

Two processes. The engine owns the rules; the app owns the screens and asks it questions.

```bash
# terminal 1, from the repo root
python src/server.py          # engine on http://127.0.0.1:8787

# terminal 2
cd web
npm install
npm run dev                   # app on http://localhost:3000
```

Then open the app and press **Use the demo family**. No key, no account, no model.

The engine finds `relate` in this order: `$RELATE_BIN`, then `relate` on your `PATH`, then a
verified binary at `../tools/relate.exe`. Point `PATHWAY_ENGINE_URL` at a different engine if it is
not on the default port.

Every screen is answered by the engine. It evaluates the household against the cited rules in the
graph, and the app renders what comes back, including the reasons, the document packet, the
ordering labels, and the cited alternative when an office rejects a document. If the engine is not
running, the app says so instead of showing something invented.

## What is cited, and how

Every rule edge stores its `source_url`, the quoted rule text, the regulation or manual reference, the
date it was read, and the dates it is valid from and to. `data/provenance.md` is generated from the
store and lists every edge with its source.

The seed **refuses to load a rule edge with no citation** and reports the excluded ones instead —
because in this domain a regulatorily wrong claim costs a family a wasted trip.

Sources are read from official Indiana and federal pages, for example:

| Rule | Source |
|---|---|
| SNAP income limits (household of 4: gross $3,575/mo, net $2,750/mo) | Indiana DFR SNAP income page |
| WIC adjunctive eligibility and its proof documents | Indiana WIC eligibility and application pages |
| SNAP → school meals direct certification | 7 CFR 245.2 / 245.6 |
| SNAP, Medicaid, TANF → WIC income test | 7 CFR 246.7(d)(2)(vi) |
| CCDF eligibility, service need and residency | Indiana CCDF Policy Manual, rev. 9/6/26 |
| Residency alternative (the demo's blocked-document recovery) | Indiana FSSA OMPP 2406.35.00 |

## What this app does not claim

Honesty is scored here, so the limits are written down rather than hidden.

- **The directory layer makes no freshness claim.** The Indiana 211 extract carries no per-record
  verified date — only a May 2026 snapshot date. So we ship 12 **hand-mapped** organisations, each
  with its own source and read date, and no "hours are live" promise. The extract's
  `documents_required` and `counties_served` fields are real (see `docs/schema.md` s5.4) but the bulk
  rows are not ingested in Phase 1.
- **The food layer's `assured_date` is null on every record.** We may show `last_modified` as "record
  last changed" — never as "verified". Food-assistance data: **Data from [Feed America](https://feedam.org),
  EIN 92-1761881, used under CC BY 4.0.** This feed has no `required_documents` field
  at all, so the food layer must say to call rather than guess.
- **CCDF is waitlisted, and the waitlist is shrinking.** Indiana re-implemented a waitlist in September
  2026: **17,732 across CCDF and On My Way Pre-K combined, of which CCDF alone is 17,512** (FSSA QFR,
  Sept 2026). A 78% cut was announced in November 2026. The agent says that, and never invents a
  decision date or claims enrolment is impossible. The combined figure is never presented as "the CCDF
  waitlist".
- **School meals are not a parent action.** Direct certification is performed by the state or the
  school district; the graph shows it as automatic propagation, or as "confirm with the school".
- **"Likely eligible" only.** Never "you qualify"; never a promise of enrolment or timing.
- **Personas only.** No real user data, ever.

## Repo map

```
data/rules.json      the cited rules layer: programmes, tests, documents, organisations, edges
data/pathway.rl      the seeded store (generated; committed so a judge can open it)
data/provenance.md   generated report: every edge and its source
docs/schema.md       the graph model, the provenance rule, the route objective, the data limits
src/seed.py          deterministic builder, with a citation audit that fails the build
```

## Licence

MIT. See [LICENSE](LICENSE).