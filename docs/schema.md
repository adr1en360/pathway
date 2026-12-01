# Pathway — graph schema

Committed document. Frozen once building starts; corrections are recorded here the day they are found.

Scope: **five programmes in one metro — SNAP, WIC, Medicaid/CHIP, CCDF and free school meals.**
LIHEAP is excluded (decision 2026-11-30).

---

## 1. What the graph has to answer

The route is a graph, not a list, because eligibility is **partial**: a programme is not
locked or unlocked as a whole — its individual **tests** are satisfied or open, and one programme's
completion can satisfy *some* tests of another while the rest stay open. Three query shapes depend on
that:

1. **Conferral** — which of programme B's open tests does completing programme A satisfy?
2. **Shared documents** — the smallest set of documents covering every open test on the route.
3. **Frontier** — which steps have all their dependencies satisfied right now?

Shapes 1 and 3 are pure Cypher. Shape 2 (set cover) is app code — Relate has no graph algorithms
(verified against the running database).

---

## 2. Nodes

| Label | Key | Carries |
|---|---|---|
| `Programme` | `id` | `name`, `agency`, `in_scope` |
| `Test` | `id` | `name`, `kind` (`INCOME`, `RESIDENCY`, `CATEGORY`, `CLINIC`, `WORK_HOURS`, `CITIZENSHIP`, `OTHER`), `scope_note` |
| `Document` | `id` | `name`, `aliases` (list, for full-text blocker matching), `issuer` |
| `Organisation` | `id` | `name`, `phone`, `source_url`, `retrieved_date` |
| `Location` | `id` | `address`, `hours`, `source_url`, `retrieved_date`, `assured_date`, `last_modified` |
| `Area` | `id` | `name`, `kind` (`METRO`, `COUNTY`, `ZIP`) |

**Phase 1 status of `Location`, `Area` and `SERVES_AREA`: not built, deliberately deferred.** The store
contains no `Location` or `Area` node and no `SERVES_AREA` edge. Organisation addresses and hours are
held as properties on `Organisation` for now. The reason is scope, not evidence: a `SERVES_AREA` edge asserts that a location covers an area, and
Phase 1's organisation layer is 12 hand-mapped rows rather than the Indiana 211 extract that carries
the `counties_served` field (s5.4). Ingesting those rows would make the edge buildable, but the extract
has no per-record freshness date, so those rows would carry weaker provenance than the hand-mapped set. **Owner: Phase 3**
(the route surface and the "nearest pantry" feature need it). Until then the schema and the store agree:
neither has them.
| `Household` | `id` | persona facts only: `size`, `income_band`, `children_ages`, `work_hours`, `pregnant`, `county` |
| `Journey` | `id` | `household_id`, `started_at`, `route_objective` |
| `Step` | `id` | `journey_id`, `label`, `state`, `deadline_note`, `class` |

**`Step.state`** is exactly one of: `not_started`, `ready`, `in_progress`, `waiting`, `blocked`, `done`.
A benefit is never `done` on submission — it becomes `received` only on user confirmation or evidence
(see s4). `waiting` may carry a `deadline_note` that is a **published maximum**, labelled as such.

---

## 3. Edges

| Edge | Direction | Provenance required |
|---|---|---|
| `REQUIRES_TEST` | `Programme → Test` | yes |
| `ALTERNATIVE_ROUTE` | `Programme → Test` | yes |
| `SATISFIED_BY` | `Test → Document` | yes |
| `SATISFIES_TEST` | `Programme → Test` | yes |
| `ISSUES_DOCUMENT` | `Programme → Document` | yes |
| `ACCEPTABLE_ALTERNATIVE` | `Document → Document` | yes |
| `DEPENDS_ON` | `Step → Step`, `Step → Document` | no (journey state) |
| `OFFERS` | `Organisation → Programme` | yes |
| `SERVES_AREA` | `Location → Area` | yes |

`SATISFIES_TEST.kind` is `ADJUNCT_INCOME` or `FULL`. **The edge always targets a `Test`, never a whole
programme** — that is what keeps partial eligibility honest.

### A gate and a shortcut are different edges

`REQUIRES_TEST` is a **gate**: fail it and the applicant is refused. `ALTERNATIVE_ROUTE` is a
**shortcut**: a second way in that *skips* work, and its absence must never count against anyone.

This distinction was learned the hard way. SNAP's categorical eligibility — a household where every
member receives TANF cash assistance or SSI skips the income and resource tests — was first modelled as
a `REQUIRES_TEST`, which marked an ordinary working mother "possibly eligible" forever because a test
that does not apply to her was "open". A shortcut is reported next to the verdict, with whether it
applies, and it never blocks one.

---

## 4. Provenance (non-negotiable)

### Two provenance sets, on purpose

A **rule edge** quotes a rule, so it carries all six fields. A **mapping edge** asserts a relationship
between two things we looked up; it quotes no rule text, because there is none to quote.

| Edge class | Edges | Required fields |
|---|---|---|
| Rule edges | `REQUIRES_TEST`, `SATISFIES_TEST`, `SATISFIED_BY`, `ISSUES_DOCUMENT`, `ACCEPTABLE_ALTERNATIVE`, `ALTERNATIVE_ROUTE` | all six |
| Mapping edges | `OFFERS`, `SERVES_AREA` | `source_url`, `reference`, `retrieved_date`, `valid_from`, `valid_to` — **no `rule_text`** |

For a mapping edge, `reference` names what the page actually states ("Find My Local DFR Office, Marion
County: office page and the online application link"), not a repeat of the URL. This is a written
reduction, not an oversight: the seed enforces it per edge class, and the citation audit in
`data/provenance.md` reports a missing-field count for every one of the six fields, all of which must be
zero for the build to pass.

### The six fields

A rule edge — the five above — stores:

```
source_url       the address the rule was read from
rule_text        the quoted wording of the rule
reference        the regulation / manual section
retrieved_date   the date it was read
valid_from       when the rule takes effect
valid_to         when it expires
```

`valid_from` and `valid_to` are never absent. `unknown` means the page read did not establish the
effective date; `open` means no expiry was found. Both are explicit values with a decided meaning, so a
reader can tell "we looked and it does not expire" apart from "we never looked".

`schema_audit` fails the build if any rule edge is missing a field; the citation audit in
`data/provenance.md` reports a count for each of the six, all of which must be zero.

**Correction recorded 2026-11-30, gate 0.1:** `write_cypher` returns no rows — only `stats`. Every
write is therefore fire-and-check: write through MCP, then read the new state back with
`read_cypher`. A first write to a new property key raises `01N52 UnknownPropertyKeyWarning`, which is
harmless; branch on `isError`, never on `notifications` being empty.

---

## 5. Data limits — what the data does NOT let us claim

Measured in gate 0.3, **2026-11-30**. These are **hard limits**, written in rather than softened. The
README, the write-up and the UI must not claim more than this.

### 5.1 Directory layer (Indiana 211 via the HoosierHelp extract)

| Fact | Value |
|---|---|
| Records | 9,987 statewide |
| Indianapolis subset | 1,463 |
| Per-record verified date | **absent** |
| Snapshot date | 2026-05-05 only |
| Source | Indiana 211's public resource search, snapshot 2026-05-05, reached through a third-party extract (`github.com/yiyang-ian-li/hoosierhelp`) that carries **no licence**. The rows are **not redistributed** in this repository |

**Consequence: the directory layer makes NO freshness claim at all.** Not "recent", not "verified
this month". It is a May 2026 snapshot of a statewide listing, and every organisation row we ship
carries the snapshot date and nothing stronger. This layer is deliberately held to **12
hand-mapped organisations, each with a source URL and a retrieved date**; that is the whole plan.
There is no bulk ingestion and no "hours are live" promise.

Indiana 211 publishes **no official bulk download and no HSDS-format feed**, so the
per-record dates one would want do not exist upstream.

### 5.2 Food layer (Feeding America HSDS 3.0)

| Fact | Value |
|---|---|
| Indianapolis services pulled | 720 |
| `assured_date` | **null on all 720** |
| `last_modified` | present on all 720, range 2026-01-18 → 2026-10-19 |
| `required_documents` | **field absent** |

**Consequence:** the Open Referral "90 days stale" rule from the earlier spec sheet is
**unusable as written** — it keys off `assured_date`, and every record's is null. The pantry-while-waiting
feature may show `last_modified` as "record last changed", explicitly **not** as "verified". `required_documents` is absent from this feed entirely, so the food layer must tell a family to call
rather than guess. (The Indiana 211 extract does carry the field — see s5.4.)

### 5.3 What this costs the demo

The stale-listing re-route is dropped (a decision taken earlier and unchanged:
`pathway-spec (1).md` s11): **the climax is the blocked document and its cited alternative.** That
climax is unaffected by these limits, because it runs on the hand-authored rules layer, not on the
directory or food feeds.

### 5.4 Raw artefacts — present, and the numbers are now checkable

The gate 0.3 check ran **30 Nov 2026**. Its **Feed America** files are committed at `data/data-check/`
and every Feed America figure in s5.2 is re-derivable from them. The **Indiana 211** figures in s5.1 are
not: that extract comes from a third-party repository that carries **no licence**, so the rows are held
privately and are deliberately **not redistributed** in this repository. Those numbers stand as findings
from the check, not as data a reader can reproduce here. The licence position in full is in
`data/data-check/DATA-CHECK.md`.

| Claim | Verified from the file |
|---|---|
| 9,987 statewide rows | recorded as a finding; the rows are **not shipped** (unlicensed source, see below) |
| 1,463 Indianapolis rows | recorded as a finding; the rows are **not shipped** |
| no per-record date | no column among the 25 fields holds a date, verified, assured, updated or retrieved value |
| 720 Indianapolis services | `feedamerica_indianapolis_services.csv` — 720 rows (locations 720, addresses 720) |
| `assured_date` null on all | 720 / 720 empty |
| `last_modified` present | 720 / 720, range 2026-01-18 to 2026-10-19 |
| no `required_documents` | absent from all 23 service fields |

The Feed America data is
HSDS 3.0 from `feedam.org/hsds/v3`, CC BY 4.0, pulled with no city filter and then filtered to
`city=Indianapolis, state_province=IN`. The feed's own total at pull time was **275,305** services,
locations and addresses — so the 275,305 figure was correct, and an earlier note here questioning it was
wrong and is withdrawn.

**Two of this document's own claims were wrong, and are corrected here:**

1. s5.2 said the app "can never tell a family what to bring to a pantry". That is true only of the Feed
   America services feed. The Indiana 211 extract **does** carry `documents_required`, populated on
   **1,238 of 1,463 rows (84%)** — though the most common value is the unhelpful "Nothing needed" (469).
   The accurate statement is: we have no required-documents data for the food layer, and the directory
   layer's own values are too coarse to hand a family without saying so.
2. The s2 deferral of `Location` / `Area` / `SERVES_AREA` gave "no source states the service area" as its
   reason. That is false: the extract has a `counties_served` field (e.g. `MARION`). The deferral stands
   on the real reason — Phase 1's organisation layer is 12 hand-mapped rows, not the extract, and the
   extract carries no per-record freshness date. `SERVES_AREA` becomes buildable in Phase 3 from
   `counties_served` if we ingest those rows.

---

## 6. Route objective

The route objective, confirmed 2026-11-30 — optimise, in this order:

1. **Fewest distinct documents.**
2. **Fewest distinct submission channels.**

Deadlines appear **only as annotations with sources**. No expected-time promises. Where no published
deadline exists, the step says "no published deadline" — never an invented estimate.

Every ordering is labelled `REQUIRED` (a cited rule forces it) or `SHORTCUT` (it saves a document or a
duplicate proof).

---

## 7. The five in-scope programmes

`SNAP`, `WIC`, `MEDICAID_CHIP`, `CCDF`, `SCHOOL_MEALS`.

- **CCDF is apply-then-waitlisted.** FSSA re-implemented a waitlist for new CCDF and On My Way Pre-K
  applicants on 18 Sep 2026. The graph models it as `apply → waiting`, and the agent says so, with no
  invented decision date. A navigator that lies about a waitlist is worthless.
- **School meals are never a parent action.** Direct certification is performed by the state or local
  education agency (7 CFR 245.6). The graph shows it as automatic propagation, or as a "confirm with
  the school" step.
- **`TANF` is not in scope** but appears as the source node of the verified two-level chain
  (TANF → SNAP → WIC / school meals). It is seeded with its conferring edges and no tests of its own.

### Verified conferral edges

Five CONFERS edges across five programmes, two document chains and one two-level chain — see
`edge-census-2026-11-25.md`. Each is stored with full provenance per section 4.

### Verified during the 30 Nov research pass (Keenable)

**Resolved since the first draft:**

1. **`SNAP ISSUES_DOCUMENT Notice of Eligibility → WIC income test`** — now **confirmed for Indiana**
   from the state's own WIC application page: *"You may automatically be income eligible if you or
   certain family members participate in Medicaid, TANF or SNAP. Proof of eligibility is needed:
   Medicaid card, Award letter for TANF or SNAP."* The Virginia citation is superseded.
2. **SNAP income test** — cited to the official DFR table. Household of four: gross $3,575/month,
   net $2,750/month, maximum allotment $1,023.
3. **WIC income test** — cited to the 2026 Indiana WIC Income Guidelines. Household of four:
   $61,050/year, $5,088/month.
4. **CCDF** — read from the Indiana CCDF Policy Manual (rev. 9/6/26, effective 4 Oct 2026):
   financial eligibility is 135% or less of the Sliding Fee Scale, and there is **no minimum number
   of working hours** for the employment service need.
5. **Indiana Medicaid MAGI standards** — read from the Indiana Medicaid Policy Manual, Chapter 3000
   (3010.30.10, 3010.30.20, 3010.30.25, 3010.30.30, 3010.30.40), effective 1 March 2026, retrieved
   1 Dec 2026. Household of four: children 1 to 5 at 141% ($3,878), children 6 to 18 at 106%
   ($2,915), children under 19 up to 158% under the MA 9 bridge ($4,345), pregnant women and infants
   at 208% ($5,720), adults 19 to 64 at 133% ($3,658). Two caveats ride on the test itself: the
   manual's charts are **net** income standards while the engine holds a **gross** figure, so the
   comparison is conservative and can understate, never overstate; and only the household-of-4 row is
   extracted, so any other size returns undetermined rather than scaled figures.

**Still unverified, must not be coded as certain**

1. **SNAP → LIHEAP (census edge 5)** — out of scope, and the census flagged it second-hand itself.
2. ~~Indiana MAGI table for Medicaid/CHIP~~ — read on 1 Dec 2026 and encoded; see the resolved list
   above.
3. **Indiana SNAP's own residency wording** — the demo's alternative is read from the **OMPP
   (Medicaid)** manual, FSSA 2406.35.00. Indiana SNAP guidance is stated to say the same in
   substance, but it has not been read directly. The edge is labelled to the programme it was read
   from and is **not** claimed for a programme it was not read from.

### Correction: the CCDF waitlist claim was stale

An earlier draft recorded **no new CCDF voucher enrolments through calendar 2026, with roughly 31,000
children waiting as of September 2025**. That is no longer the position:

| When | What | Source |
|---|---|---|
| 2025-10-29 | Indiana reported as issuing no new vouchers until 2027 | wfyi.org |
| 2026-09-18 | FSSA **re-implemented** a waitlist for new CCDF and OMWPK applicants | in.gov/fssa/carefinder |
| 2026-09-30 | Wait list **17,732** — CCDF *and* On My Way Pre-K combined; **CCDF alone is 17,512**; 46,579 vouchers issued | iga.in.gov exhibit; FSSA QFR Sept 2026 |
| 2026-11-02 | Gov. Braun announces a **78% cut** to the child care waitlist | events.in.gov |

A waitlist is real and current, but it is being **reduced**, not frozen: the September 2026 wait list was
**17,732 across CCDF and On My Way Pre-K combined** (CCDF alone: **17,512**), and a 78% cut was announced
in November 2026. The demo must not say "no new enrolments through 2026" and must not cite 31,000. Never
present the combined figure as "the CCDF waitlist".

---

## 8. The five operations, as built

All four reach the store **only** through Relate's own MCP server (`relate serve --mcp stdio`),
using its three real tools — `get_schema`, `read_cypher`, `write_cypher`. No direct database handle
and no CLI in the query path, so the claim in the README is the thing the code actually does.

| Operation | Input | What it returns |
|---|---|---|
| `build_route` | household facts | the ordered steps, the document packet, the ordering with `REQUIRED`/`SHORTCUT` labels, and what each conferral saves |
| `complete_step` | step id | the new state, the document gathered, and the **frontier** recomputed from the graph |
| `handle_blocker` | step id + plain words | a proposed match that must be confirmed, then a cited alternative or an honest refusal |
| `inspect_journey` | journey id | the route subgraph, every step's state and the documents gathered — the judges' view |

**Documents are proof, not arithmetic.** Passing the income test on the household's own answers does
not mean the agency will take her word for it, so every test of a live programme is a document
candidate and set cover picks the smallest set that covers them all. What a conferral *removes* from
that set is exactly what the `SHORTCUT` label measures: applying for SNAP first saves gathering proof
of income twice, because SNAP's `ADJUNCT_INCOME` satisfies WIC's income test. School meals are the
opposite case — a cited rule forces the order, so that ordering is `REQUIRED` and the step belongs to
the school system, not the parent.

**Blocker matching uses Relate's full-text index** (`docSearch`, over document names and aliases,
created by the seed). A whole sentence is a poor query, so the matcher tries the sentence, then its
meaningful words, then a plain contains match — and when nothing matches it changes nothing and
returns the question to ask the agency. Nothing is re-planned until the user confirms the match.

**Runnable check:** `python src/route.py` walks the route operations for the demo persona, including
the blocked-document recovery and a report that matches nothing.

---

## 9. Frontier query (the one that proves the graph)

Plain Cypher, stays in Relate:

```cypher
MATCH (j:Journey {id: $journey})-[:HAS_STEP]->(s:Step)
WHERE s.state = 'not_started'
  AND NOT EXISTS {
        MATCH (s)-[:DEPENDS_ON]->(d)
        WHERE (d:Step AND d.state <> 'done')
           OR (d:Document AND NOT EXISTS { MATCH (:Journey {id: $journey})-[:HAS_DOCUMENT]->(d) })
      }
RETURN s.id AS step, s.label AS label
```

Confirm this shape against the real schema during Phase 2.2 before relying on it.
