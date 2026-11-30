# Pathway — graph schema

Committed document, dev-spec Phase 1.1. Frozen once building starts; corrections are recorded here
the day they are found (dev-spec s16).

Scope authority: `pathway-dev-spec.md`. Where the two specs disagree, the dev-spec governs —
**5 programmes, no LIHEAP** (decision 2026-11-30).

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
(dev-spec s9).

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
held as properties on `Organisation` for now. The reason is evidential, not laziness: a `SERVES_AREA`
edge asserts that a location covers an area, and no source we have read states the service area of these
offices — the Indiana 211 extract that would carry it has no per-record verified date (s5.1). Building
the edge without that source would put an uncited claim in the graph, which s4 forbids. **Owner: Phase 3**
(the route surface and the "nearest pantry" feature need it). Until then the schema and the store agree:
neither has them.
| `Household` | `id` | persona facts only: `size`, `income_band`, `children_ages`, `work_hours`, `pregnant`, `county` |
| `Journey` | `id` | `household_id`, `started_at`, `route_objective` |
| `Step` | `id` | `journey_id`, `label`, `state`, `deadline_note`, `class` |

**`Step.state`** is exactly one of: `not_started`, `ready`, `in_progress`, `waiting`, `blocked`, `done`.
A benefit is never `done` on submission — it becomes `received` only on user confirmation or evidence
(dev-spec s4). `waiting` may carry a `deadline_note` that is a **published maximum**, labelled as such.

---

## 3. Edges

| Edge | Direction | Provenance required |
|---|---|---|
| `REQUIRES_TEST` | `Programme → Test` | yes |
| `SATISFIED_BY` | `Test → Document` | yes |
| `SATISFIES_TEST` | `Programme → Test` | yes |
| `ISSUES_DOCUMENT` | `Programme → Document` | yes |
| `ACCEPTABLE_ALTERNATIVE` | `Document → Document` | yes |
| `DEPENDS_ON` | `Step → Step`, `Step → Document` | no (journey state) |
| `OFFERS` | `Organisation → Programme` | yes |
| `SERVES_AREA` | `Location → Area` | yes |

`SATISFIES_TEST.kind` is `ADJUNCT_INCOME` or `FULL`. **The edge always targets a `Test`, never a whole
programme** — that is what keeps partial eligibility honest.

---

## 4. Provenance (non-negotiable)

### Two provenance sets, on purpose

A **rule edge** quotes a rule, so it carries all six fields. A **mapping edge** asserts a relationship
between two things we looked up; it quotes no rule text, because there is none to quote.

| Edge class | Edges | Required fields |
|---|---|---|
| Rule edges | `REQUIRES_TEST`, `SATISFIES_TEST`, `SATISFIED_BY`, `ISSUES_DOCUMENT`, `ACCEPTABLE_ALTERNATIVE` | all six |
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

`schema_audit` fails the build if any rule edge is missing a field (dev-spec Phase 4.4).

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

**Consequence: the directory layer makes NO freshness claim at all.** Not "recent", not "verified
this month". It is a May 2026 snapshot of a statewide listing, and every organisation row we ship
carries the snapshot date and nothing stronger. The dev-spec already downgraded this layer to **10–15
hand-mapped organisations, each with a source URL and a retrieved date**; that is the whole plan.
There is no bulk ingestion and no "hours are live" promise.

Indiana 211 publishes **no official bulk download and no HSDS-format feed** (dev-spec s9), so the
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
feature may show `last_modified` as "record last changed", explicitly **not** as "verified". And because
`required_documents` is absent, the app can never tell a family what to bring to a pantry; it must say
to call.

### 5.3 What this costs the demo

The spec-sheet's stale-listing re-route is dropped, which the dev-spec had already decided (s11,
`pathway-spec (1).md` s11): **the climax is the blocked document and its cited alternative.** That
climax is unaffected by these limits, because it runs on the hand-authored rules layer, not on the
directory or food feeds.

### 5.4 Raw artefacts — **still an open action**

The verified raw files live outside this repo, in the gate 0.3 data-check folder
(`hidden_files/data-check/`) on the machine that ran the check. They were **not reachable from the
machine that wrote this document**: a recursive search of `Documents`, `Desktop`, `Downloads`,
`~/.dsh` and `%LOCALAPPDATA%\dsh` on 2026-11-30 found no file matching `hoosier`, `feed-america`,
`assured`, `services.csv`, `locations.csv` or `data-check`, and no `hidden_files` directory exists
within three levels of the user profile.

**So the numbers in s5.1 and s5.2 are recorded from the check's stated results, not re-derived from the
artefacts.** Until the files land in `data/data-check/`, the README must not present those figures as
independently reproducible — it currently states only the *shape* of the limit (no per-record date, a
null `assured_date`), which is the part that changes how the app behaves. Copying the files in is an
open action, tracked as such in the workspace `TRACKER.md`.

---

## 6. Route objective

Dev-spec s10, confirmed 2026-11-30 — optimise, in this order:

1. **Fewest distinct documents.**
2. **Fewest distinct submission channels.**

Deadlines appear **only as annotations with sources**. No expected-time promises. Where no published
deadline exists, the step says "no published deadline" — never an invented estimate.

Every ordering is labelled `REQUIRED` (a cited rule forces it) or `SHORTCUT` (it saves a document or a
duplicate proof).

---

## 7. The five in-scope programmes

`SNAP`, `WIC`, `MEDICAID_CHIP`, `CCDF`, `SCHOOL_MEALS` (dev-spec s7).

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

**Still unverified, must not be coded as certain**

1. **SNAP → LIHEAP (census edge 5)** — out of scope, and the census flagged it second-hand itself.
2. **Indiana MAGI table for Medicaid/CHIP** — not yet read. The Medicaid income test cannot be
   evaluated until it is.
3. **Indiana SNAP's own residency wording** — the demo's alternative is read from the **OMPP
   (Medicaid)** manual, FSSA 2406.35.00. Indiana SNAP guidance is stated to say the same in
   substance, but it has not been read directly. The edge is labelled to the programme it was read
   from and is **not** claimed for a programme it was not read from.

### Correction: the CCDF waitlist claim was stale

The dev-spec says Indiana projects **no new CCDF voucher enrolments through calendar 2026, with
roughly 31,000 children waiting as of September 2025**. That is no longer the position:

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

## 8. Frontier query (the one that proves the graph)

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
