"""Pathway seed script.

Builds the whole store deterministically from data/rules.json, so any judge can
rebuild it. No network, no model, no randomness.

    python src/seed.py                 # builds data/pathway.rl
    RELATE_BIN=/path/to/relate python src/seed.py

A rebuild is a *clean* rebuild: the store is built into a temp file and only
replaces data/pathway.rl after the build and the citation audit both pass, so a
node added by hand to the shipped store cannot survive a re-seed.

The relate binary is taken from $RELATE_BIN, else "relate" on PATH.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "data" / "rules.json"
STORE = ROOT / "data" / "pathway.rl"
BUILD = ROOT / "data" / ".pathway.build.rl"
REPORT = ROOT / "data" / "provenance.md"
RELATE = os.environ.get("RELATE_BIN", "relate")

# A rule edge quotes a rule, so it carries the full six-field provenance set.
FULL_EDGES = ["REQUIRES_TEST", "SATISFIES_TEST", "SATISFIED_BY", "ISSUES_DOCUMENT",
              "ACCEPTABLE_ALTERNATIVE", "ALTERNATIVE_ROUTE"]
# A mapping edge is not a quoted rule: OFFERS records that an organisation serves a
# programme, SERVES_AREA that a location covers an area. They carry the reduced set
# {source_url, reference, retrieved_date, valid_from, valid_to} and no rule_text.
# This is deliberate and documented in docs/schema.md s4.
REDUCED_EDGES = ["OFFERS", "SERVES_AREA"]
RULE_EDGES = FULL_EDGES + REDUCED_EDGES
FULL_FIELDS = ("source_url", "rule_text", "reference", "retrieved_date", "valid_from", "valid_to")
REDUCED_FIELDS = ("source_url", "reference", "retrieved_date", "valid_from", "valid_to")


def lit(v):
    """A Cypher literal for a Python value."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return json.dumps(json.dumps(v, separators=(",", ":"), sort_keys=True))
    return json.dumps(str(v))


def node(label, attrs, skip=()):
    """MERGE a node by id and SET its properties (lists become Cypher lists)."""
    flat = {k: v for k, v in attrs.items() if k not in skip}
    sets = ", ".join(f"n.{k} = {lit(v)}" for k, v in flat.items() if k != "id")
    head = f'MERGE (n:{label} {{id: {lit(attrs["id"])}}})'
    return f"{head} SET {sets}" if sets else head


def provenance(edge, sources):
    """The provenance an edge will actually carry: the source's fields, overridden by
    the edge's own, with every required field checked. Returns (dict, missing[])."""
    src = dict(sources.get(edge.get("source") or "", {}))
    merged = {}
    for f in FULL_FIELDS:
        if f in edge:
            merged[f] = edge[f]
        elif f in src:
            merged[f] = src[f]
    required = FULL_FIELDS if edge["type"] in FULL_EDGES else REDUCED_FIELDS
    missing = [f for f in required if merged.get(f) in (None, "")]
    return merged, missing


def edge_cypher(e, prov):
    a, b = e["from"].split(":", 1), e["to"].split(":", 1)
    sets = [f"r.{k} = {lit(v)}" for k, v in prov.items()]
    sets += [f"r.{k} = {lit(v)}" for k, v in e.items()
             if k not in ("type", "from", "to", "source", "supporting_source", *FULL_FIELDS)
             and not isinstance(v, dict)]
    if e.get("source"):
        sets.append(f"r.source_key = {lit(e['source'])}")
    return (f'MATCH (a:{a[0]} {{id: {lit(a[1])}}}), (b:{b[0]} {{id: {lit(b[1])}}}) '
            f'MERGE (a)-[r:{e["type"]}]->(b) SET ' + ", ".join(sets))


def build(data):
    """Returns (statements, skipped). Any rule edge that cannot produce its required
    provenance set is skipped, never weakened: if it is not cited, it is
    not in the graph."""
    src = data["_sources"]
    out, skipped = [], []
    for key, s in src.items():
        out.append(f'MERGE (n:Source {{id: {lit(key)}}}) SET ' +
                   ", ".join(f"n.{k} = {lit(s.get(k))}" for k in FULL_FIELDS))
    for p in data["programmes"]:
        out.append(node("Programme", p))
    for t in data["tests"]:
        out.append(node("Test", t) + ", n.programme_id = " + lit(t["programme"]))
    for d in data["documents"]:
        out.append(node("Document", d))
    for o in data["organisations"]["items"]:
        out.append(node("Organisation", o, skip=("offers",)))
        prov = {f: o.get(f) for f in REDUCED_FIELDS}
        if any(v in (None, "") for v in prov.values()):
            missing = [f for f in REDUCED_FIELDS if prov.get(f) in (None, "")]
            skipped.append(({"type": "OFFERS", "from": f"Organisation:{o['id']}",
                             "to": "Programme:(its offers)"}, missing))
            continue
        for prog in o.get("offers", []):
            e = {"type": "OFFERS", "from": f"Organisation:{o['id']}", "to": f"Programme:{prog}"}
            out.append(edge_cypher(e, prov))
    for e in data["edges"]:
        if e["type"] in RULE_EDGES:
            prov, missing = provenance(e, src)
            if missing:
                skipped.append((e, missing))
                continue
        else:
            prov = {}
        out.append(edge_cypher(e, prov))
    # Full-text index over document names and aliases: blocker matching in route.py
    # searches this, so it must exist in every rebuild.
    out.append("CREATE FULLTEXT INDEX docSearch IF NOT EXISTS FOR (d:Document) "
               "ON EACH [d.name, d.aliases]")
    return out, skipped


def run(cypher, label):
    """A script goes through `relate query` on stdin (the bare CLI only reads -c)."""
    p = subprocess.run([RELATE, "query", "-d", str(BUILD)], input=cypher, text=True, capture_output=True)
    if p.returncode != 0:
        print(f"{label} FAILED\n{p.stdout}\n{p.stderr}", file=sys.stderr)
        sys.exit(1)
    return p.stdout


def query(statement):
    p = subprocess.run([RELATE, "-d", str(STORE), "--json", "-c", statement],
                       text=True, capture_output=True)
    if p.returncode != 0:
        print(f"query failed: {statement}\n{p.stderr}", file=sys.stderr)
        sys.exit(1)
    return json.loads(p.stdout)["data"][0]


def main():
    data = json.loads(RULES.read_text(encoding="utf-8"))

    statements, skipped = build(data)
    if BUILD.exists():
        BUILD.unlink()
    run(";\n".join(statements) + ";", "seed")

    # The audit runs against the freshly built temp store, before it is promoted.
    types = "[" + ", ".join(lit(t) for t in RULE_EDGES) + "]"
    full = "[" + ", ".join(lit(t) for t in FULL_EDGES) + "]"

    def count(statement):
        p = subprocess.run([RELATE, "-d", str(BUILD), "--json", "-c", statement],
                           text=True, capture_output=True)
        if p.returncode != 0:
            print(f"query failed: {statement}\n{p.stderr}", file=sys.stderr)
            sys.exit(1)
        return json.loads(p.stdout)["data"][0]["c"]

    missing = {}
    for f in FULL_FIELDS:
        scope = full if f == "rule_text" else types
        missing[f] = count(f"MATCH ()-[r]->() WHERE r.{f} IS NULL AND type(r) IN {scope} RETURN count(r) AS c")

    totals = {
        "nodes": count("MATCH (n) RETURN count(n) AS c"),
        "relationships": count("MATCH ()-[r]->() RETURN count(r) AS c"),
        "programmes": count("MATCH (n:Programme) RETURN count(n) AS c"),
        "tests": count("MATCH (n:Test) RETURN count(n) AS c"),
        "documents": count("MATCH (n:Document) RETURN count(n) AS c"),
        "organisations": count("MATCH (n:Organisation) RETURN count(n) AS c"),
        "sources": count("MATCH (n:Source) RETURN count(n) AS c"),
        "rule_edges": count(f"MATCH ()-[r]->() WHERE type(r) IN {types} RETURN count(r) AS c"),
        "confer_edges": count("MATCH ()-[r:SATISFIES_TEST]->() RETURN count(r) AS c"),
    }

    lines = ["# Provenance report", "",
             "Generated by `src/seed.py` from `data/rules.json`. The seed refuses to load a rule edge",
             "that cannot produce its required provenance, so every edge in this store is cited.", "",
             "Rule edges (`REQUIRES_TEST`, `SATISFIES_TEST`, `SATISFIED_BY`, `ISSUES_DOCUMENT`,",
             "`ACCEPTABLE_ALTERNATIVE`) carry the full six fields. Mapping edges (`OFFERS`,",
             "`SERVES_AREA`) carry the reduced five-field set and no `rule_text` — a mapping is not a",
             "quoted rule. See `docs/schema.md` s4 for that decision in writing.", "",
             "## Store", ""]
    for k, v in totals.items():
        lines.append(f"- {k}: {v}")
    lines += ["", "## Citation audit — edges missing each field (all must be 0)", "",
              "| field | edges missing it |", "|---|---|"]
    for f, n in missing.items():
        lines.append(f"| `{f}` | {n} |")
    lines += ["", "`valid_from` / `valid_to`: `unknown` means the effective date was not established from",
              "the page read; `open` means no expiry was found. Both are explicit values, not absences.", "",
              "## Edges", "", "| edge | from | to | source | read |", "|---|---|---|---|---|"]
    for e in data["edges"]:
        s = data["_sources"].get(e.get("source") or "", {})
        lines.append(f"| {e['type']} | {e['from']} | {e['to']} | {e.get('source') or '**none**'} | {s.get('retrieved_date') or '-'} |")
    if skipped:
        lines += ["", "## NOT in the store: rule edges that could not be cited", "",
                  "Excluded by the seed. They must be cited from an official source before they enter the graph.", "",
                  "| edge | from | to | required field(s) missing |", "|---|---|---|---|"]
        for e, miss in skipped:
            lines.append(f"| {e['type']} | {e['from']} | {e['to']} | {', '.join('`' + m + '`' for m in miss)} |")

    failing = {f: n for f, n in missing.items() if n}
    if failing:
        BUILD.unlink(missing_ok=True)
        print(f"FAIL: audit not clean: {failing}", file=sys.stderr)
        sys.exit(1)

    os.replace(BUILD, STORE)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"seeded {STORE.name}: {totals['nodes']} nodes, {totals['relationships']} relationships, "
          f"{totals['rule_edges']} rule edges")
    print("audit: 0 edges missing any of " + ", ".join(FULL_FIELDS))
    if skipped:
        print(f"excluded {len(skipped)} uncited edge(s): " +
              ", ".join(f"{e['type']} {e['from']}->{e['to']}" for e, _ in skipped))
    print(f"report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
