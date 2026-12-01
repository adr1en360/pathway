# Tools used

The contest rules ask for a statement of which Product capabilities, third-party tools and AI tools
the entry uses. This is that statement.

## Relate capabilities the product uses

- **A single-file store** (`data/pathway.rl`) as the whole database. It is committed, so a judge can
  open it without starting anything, and it holds the rules and any journey in the same file.
- **Cypher for every read and every write**, reached only through Relate's own MCP server and its
  three real tools: `get_schema`, `read_cypher`, `write_cypher`. There is no direct database handle
  and no CLI in the query path.
- **A full-text index** (`docSearch`, over document names and aliases) to match a plain-words problem
  report like "they said I need proof of address" to the document it means.
- **Pattern traversal, variable-length paths and aggregation** for the dependency frontier, the
  conferral chains and the layer ordering.
- **Write-back**: completing a step writes its state into the same file the rules live in, so the rule
  and the family's progress can be read side by side.

**Not used, and why.** No vector search: every match here is exact or full-text, and embeddings would
add a dependency for no gain. No geospatial: `Location` and `Area` are deferred (`docs/schema.md` s2).
No Bolt or HTTP surface on Relate itself: the app talks to our engine over HTTP and the engine talks
to Relate over MCP. No markdown vault mode: this graph is data, not notes.

## Third-party tools and data

- **Feed America**, HSDS 3.0 feed at `feedam.org`, EIN 92-1761881, used under **CC BY 4.0**. The food
  layer's source. Three CSVs ship in `data/data-check/` with that attribution.
- **Official rule sources**, cited on every rule edge with URL, section and read date: Indiana FSSA
  Division of Family Resources, Indiana FSSA OMPP, Indiana Department of Health WIC, the Indiana CCDF
  Policy Manual, USDA FNS, and the CFR via eCFR. The full list is generated into `data/provenance.md`.
- **Indiana 211 records.** Reached through a third-party extract that carries no licence, so those rows
  are **not redistributed**. Only the 12 hand-mapped organisations ship, each cited to a public page.
- **Next.js 16, React 19, TypeScript** (MIT) for the app.
- **Relate** itself is Apache-2.0.
- **Fonts.** The app uses the system UI stack, so nothing is fetched from a font service at run time.

## AI tools used to build this

These were used while building. **None of them runs at run time.**

- **DeepSeek** through the DeepSeek Harness agent wrote the code, the cited rules layer, the tests and
  these documents, and ran the verifications recorded in the repository.
- **Keenable** was used for web research, to read the official Indiana and federal pages that the rules
  are quoted from. The product does not call it.
- **Anthropic Claude** was used for design review passes against Apple's Human Interface Guidelines and
  for the screen design, in a separate session from the code.

## What the product sends anywhere

Nothing. The engine binds to `127.0.0.1`, the app talks to it locally, and Relate runs embedded in the
same process. There is no telemetry in the product and no outbound request of any kind.

One note for completeness: Relate's own standalone CLI collects anonymous usage metrics by default. It
sends no query text, no file paths and no data, and it can be turned off with `relate telemetry off`.
The embedded Python and MCP paths the engine uses do not collect it.
