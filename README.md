# Pathway

**A benefits navigator that works the whole journey, not just the referral.**
One mother in Indianapolis describes her situation once. The agent works out which programmes she
likely qualifies for, builds the ordered route through them as a graph, tells her the smallest set of
documents that covers everything, and tracks her step by step until the benefit is actually in her
hands, and re-planning with a cited alternative when a step fails.

Built for the **Relate by Neo4j Hackathon**. MIT.

> **Status: built and connected.** The cited rules layer, the graph schema, the seeded store, all five
> operations, and the web app that calls them. The engine is covered by `tests/test_frontier.py`,
> the optional model layer by `tests/test_phrase.py`, and the app's own client is verified against the
> live engine; the screens are verified by type checking and by that same client run, with a browser
> pass the one check still outstanding. This README says what exists and what does not.

## API keys: none are required

Intake, qualification, the route, the tracker and blocker recovery all run with
**no API key of any kind**. Intake is card-driven and its order is deterministic: the next missing fact
from the qualification list, never chosen by a model.

A model is an **optional** layer, and it decides nothing. Two jobs were built for it in `src/phrase.py`:
reading her typed words into the same facts the cards collect, and wording a packet the engine already
computed. **Only the first is wired to a screen.** The chat at `/ask` sends what she types to
`/api/understand`, and the facts that come back fill the same draft the cards fill; anything the model
says that falls outside the fact vocabulary is dropped rather than stored. The wording job is built and
tested at `POST /phrase`, but no screen calls it yet. Blocker reports never go near a model: they go to
the graph's own full-text index, which is why a report matching nothing is answered honestly instead of
being guessed at.

Where the model does write words, every number and identifier in them is checked against the packet it
was handed before she sees them. When that check fails, or there is no key, the fixed text is used.

**Provider and model:** OpenRouter (`https://openrouter.ai/api/v1`), an OpenAI-compatible endpoint,
keyed by `OPENAI_API_KEY` and named by `OPENAI_MODEL`. This entry was run with **`openai/gpt-4o-mini`**,
which is the value the setup below names. `OPENAI_BASE_URL` can point at any OpenAI-compatible endpoint
instead, and `OPENAI_MODEL` deliberately has no default, so the model that runs is always the model that
is named.

**Turning it on.** Copy `.env.example` to `.env` in this folder and fill in `OPENAI_MODEL` and
`OPENAI_API_KEY`. The engine reads that file when it starts, so the three variables do not have to be
exported, and a variable already set in the shell wins over the file. `.env` is gitignored and must never
be committed; `.env.example` carries no values. `GET /health` reports whether a model is configured, and
never the key.

This layer is **off by default**. With no key set, `src/phrase.py` answers with nothing and the app
uses its fixed text: the keyless path above is the whole product, and it runs with nothing
configured. The demo shows both, because the rules ask that a feature needing a key be shown
working: the whole journey keyless, and one typed answer read aloud with a key set.

**What leaves the machine, and when.** Nothing, until a key is set and a text field is actually used.
When one is, the words she typed go to that endpoint, and so does the packet being reworded. Requests
to OpenRouter ask for providers that do not collect her data and that keep nothing after answering
(`data_collection: "deny"`, `zdr: true`); excluding Safety Retention endpoints as well is an account
setting on the key, which a request cannot demand. Nothing else about her is sent anywhere, and no key
is stored in this repository.

---

## Why the graph is the product

Eligibility is **partial**. A programme is not simply locked or unlocked. Each of its tests is
satisfied or open, and finishing one programme satisfies *some* tests of another while the rest stay
open.

One SNAP approval in Indiana satisfies **three** different things:

- WIC's income test under 7 CFR 246.7(d)(2)(vi),
- free school meals for the children under 7 CFR 245.2, direct certification,
- and it issues the SNAP notice that documents the WIC claim.

A checklist cannot express that. Neither can a table of "you may qualify for". The route is a
traversal: which tests are already satisfied, which documents cover the most of what is still open, and
which steps depend on which.

## Storage mode: a single `.rl` file, deliberately

The store is **`data/pathway.rl`**, which is Relate's single-file mode. The committed file is the **clean
seed**: the cited rules, the tests, the documents and the organisations, and nothing else. A journey is
created at run time, in the same file, and that is the point of the format: one file holds the rule and
one family's live state side by side, so a judge can open it without starting the app. The committed
seed carries no `Journey` and no `Step`, and `tests/test_frontier.py` asserts that.

Rebuild it from the committed sources at any time:

```bash
python src/seed.py          # deterministic: same input, same graph
```

The same rules build the same graph every time. Two seeds from the same sources give an identical set
of nodes and relationships, with identical properties, checked by dumping both through the CLI and
comparing. The file's bytes still change, because Relate lays the store out differently on each build,
so reseeding shows up as a modification to `data/pathway.rl` even when nothing about the graph changed.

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

Check the optional model layer with no key, no network and no model:

```bash
python tests/test_phrase.py
```

It asserts the layer's fact vocabulary, that an invented number or identifier is refused before she
sees it, that an OpenRouter request asks for providers that collect nothing, and that everything
falls back when nothing is configured.

With the engine running, check the whole path over HTTP: twelve households through qualify, route,
journey, step and blocker, every figure the engine shows against the cited layer, the boundaries on
each income limit, and the rule that more income never improves an answer.

```bash
python tests/test_end_to_end.py   # needs the engine up; writes journeys, so reseed afterwards
```

Prove the graph earns its keep. Ask who can satisfy one WIC test:

```bash
relate -d data/pathway.rl --json -c \
  "MATCH (p:Programme)-[r:SATISFIES_TEST]->(t:Test) WHERE t.id = 'WIC_INCOME' RETURN p.name, r.kind, r.source_url"
```

## Run the web app

Two processes. The engine owns the rules; the app owns the screens and asks it questions.

You need Python 3.12 or later, Node 18 or later, and a Relate binary. The engine needs no packages
beyond the standard library.

```bash
# terminal 1, from the repo root
python src/server.py          # engine on http://127.0.0.1:8787

# terminal 2
cd web
npm install
npm run dev                   # app on http://localhost:3000
```

For a production serve of the built app, `npm run build` then `npx next start`. Next warns that
`next start` does not work with `output: standalone`, which this app sets so it can also be
self-hosted, but it serves the styling correctly. Serving `.next/standalone/server.js` directly
needs `web/public` and `web/.next/static` copied into `.next/standalone` first: without that the
pages arrive unstyled and the stylesheet 404s.

Then open the app at `http://localhost:3000` and press **See the demo family's route** on the landing
page. No key, no account, no model. The route and tracker screens are in the header; the intake itself
is at `/ask` (the header's **Start your route**), where **Use the demo family** loads the same family.

The engine finds `relate` in this order: `$RELATE_BIN`, then `relate` on your `PATH`, then a
verified binary at `../tools/relate.exe`. Point `PATHWAY_ENGINE_URL` at a different engine if it is
not on the default port.

Every screen is answered by the engine. It evaluates the household against the cited rules in the
graph, and the app renders what comes back, including the reasons, the document packet, the
ordering labels, and the cited alternative when an office rejects a document. If the engine is not
running, the app says so instead of showing something invented.

## See the graph do the work

Two commands build a journey, and two queries show what is in the file afterwards. These are the
exact commands, run against the committed store.

```bash
# 1. build a journey for the demo family (writes Journey and Step nodes into the store)
curl -s -X POST localhost:8787/route -H "content-type: application/json" \
     --data-binary @data/demo-facts.json | head -c 300

# 2. read it back: every step, its state, its dependencies and what she can do now
curl -s -X POST localhost:8787/journey -H "content-type: application/json" -d '{}'
```

```bash
# 3. the conferral that makes the ordering matter: SNAP satisfies a test of WIC and of school meals
relate -d data/pathway.rl "MATCH (a:Programme {id:'SNAP'})-[r:SATISFIES_TEST]->(t:Test)<-[:REQUIRES_TEST]-(b:Programme) RETURN a.name, t.name, b.name, r.source_key"

# 4. the write-back: the journey lives in the same file as the rules
relate -d data/pathway.rl "MATCH (j:Journey)-[:HAS_STEP]->(s:Step)-[:DEPENDS_ON]->(x:Step) RETURN s.label, x.label LIMIT 5"
```

Running the first command writes a journey into `data/pathway.rl`, which is the point: the store is
the app's store. `python src/seed.py` rebuilds the clean seed afterwards, with no journey in it.

The last two use the `relate` CLI. If it is not on your `PATH`, substitute `$RELATE_BIN` for `relate`.

Query 3 is the whole argument for the graph. It returns SNAP satisfying WIC's income test and the
children's meal certification, each with the citation key behind it, which is why applying for SNAP
first saves gathering the same proof twice. Query 4 shows the state written back into the same single
file the rules live in, so the rule and the family's progress can be read side by side.

`data/provenance.md` lists every rule edge with its source if you want the full citations.

## Screenshots

Ten screens as of **3 December 2026**, captured from the built app at 1440x900 with the demo family
loaded through the app's own button, so what is in them is engine output:

[home](docs/screenshots/1-home.png) · [the questions](docs/screenshots/2-ask.png) ·
[your route](docs/screenshots/3-route.png) · [the tracker](docs/screenshots/4-tracker.png) ·
[the checklist](docs/screenshots/5-checklist.png) · [programmes](docs/screenshots/6-programmes.png) ·
[one programme](docs/screenshots/7-programme-medicaid.png) ·
[how it works](docs/screenshots/8-how-it-works.png) · [help](docs/screenshots/9-help.png) ·
[the chat at laptop size](docs/screenshots/10-ask-laptop-924x607.png)

The last one is the size the layout was corrected for. Measured in a real browser: at 924x607 the chat
fits with no page scroll and the thread scrolls inside it, the composer sits 6px below the thread rather
than over it with nothing drawn across it, and at 800x600 the lock releases and the page scrolls.

## What is cited, and how

Every rule edge stores its `source_url`, the quoted rule text, the regulation or manual reference, the
date it was read, and the dates it is valid from and to. `data/provenance.md` is generated from the
store and lists every edge with its source.

The seed **refuses to load a rule edge with no citation**, and reports the ones it excluded. In this
domain a regulatorily wrong claim costs a family a wasted trip.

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
  verified date, only a May 2026 snapshot date. So we ship 12 **hand-mapped** organisations, each
  with its own source and read date, and no "hours are live" promise. The extract's
  `documents_required` and `counties_served` fields are real (see `docs/schema.md` s5.4) but the bulk
  rows are not ingested in Phase 1.
- **The food layer's `assured_date` is null on every record.** We may show `last_modified` as "record
  last changed", never as "verified". Food-assistance data: **Data from [Feed America](https://feedam.org),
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
data/rules.json        the cited rules layer: programmes, tests, documents, organisations, edges
data/pathway.rl        the seeded store (generated, no journey; committed so a judge can open it)
data/demo-facts.json   the demo family's answers, for building a journey from the command line
data/provenance.md     generated report: every edge and its source
data/data-check/       the gate 0.3 data check: Feed America CSVs under CC BY 4.0, and its findings
docs/schema.md         the graph model, the provenance rule, the route objective, the data limits
docs/screenshots/      the ten screens, captured 3 December 2026
src/seed.py            deterministic builder, with a citation audit that fails the build
src/qualify.py         who likely qualifies, and why, with a rule id on every sentence
src/route.py           the route, the document packet, the frontier, and blocker recovery
src/server.py          the five operations over HTTP, for the app
src/phrase.py          the optional model layer: her words to facts, a packet to plain English
tests/test_frontier.py the route logic test, no framework needed
tests/test_phrase.py   the model layer test: vocabulary, the fence, and the keyless fallback
tests/test_end_to_end.py  the whole path over HTTP, and every figure against the cited layer
web/                   the app: Next.js, no API key, renders what the engine returns
```

## What this uses

The rules ask for a statement of which Product capabilities, third-party tools and AI tools a
project uses. This is that statement.

**Relate capabilities.** The engine reaches the graph only through Relate's MCP server and its
three tools, `get_schema`, `read_cypher` and `write_cypher`. Used: the embedded single-file store,
Cypher reads and writes, and the full-text index (`docSearch`) that matches a plain description of
a blocked document to the document she means. Not used: Relate's vector or embedding features, its
HTTP server, replication, and the standalone CLI at run time (the CLI appears only in the
judge-visible traversals under "See the graph do the work" above).

**Third-party tools and data.** Next.js 16, React 19 and TypeScript (MIT) for the app; Relate
itself is Apache-2.0. The food layer is the Feed America HSDS feed at `feedam.org`, EIN
92-1761881, used under **CC BY 4.0**, with three CSVs in `data/data-check/` carrying that
attribution. The Indiana 211 extract that carried no licence is **not redistributed**. Every rule
edge is cited to an official Indiana or federal source with its quoted text and read date, and
`data/provenance.md` is generated from the store. Fonts are the system UI stack, so nothing is
fetched from a font service at run time.

**AI tools used to build this.** The code, the cited rules layer, the tests and this README were
written with **DeepSeek** through the DeepSeek Harness agent. **Keenable** was used to read the
official Indiana and federal pages the rules quote. **Anthropic Claude** was used for design
review against Apple's Human Interface Guidelines and for the screen designs, in a separate
session. **None of those three runs at run time.**

**The one model call at run time, and it is optional.** `src/phrase.py`, described under "API
keys" above: off unless a key is configured, reading her typed words into facts and wording a
packet the engine computed. Blocker reports never go to a model; they are matched against the
graph's own full-text index.

## Licence

MIT. See [LICENSE](LICENSE).