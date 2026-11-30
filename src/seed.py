"""Pathway seed script (dev-spec Phase 1.4).

Builds the whole store deterministically from data/rules.json, so any judge can
rebuild it. No network, no model, no randomness.

    python src/seed.py                 # builds data/pathway.rl
    RELATE_BIN=/path/to/relate python src/seed.py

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
REPORT = ROOT / "data" / "provenance.md"
RELATE = os.environ.get("RELATE_BIN", "relate")

# edge types that must carry provenance (docs/schema.md s4)
RULE_EDGES = {
    "REQUIRES_TEST", "SATISFIES_TEST", "SATISFIED_BY",
    "ISSUES_DOCUMENT", "ACCEPTABLE_ALTERNATIVE", "OFFERS", "SERVES_AREA",
}
PROV = ["source_url", "rule_text", "reference", "retrieved_date", "valid_from", "valid_to"]


def lit(v):
    """A Cypher literal for a Python value."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, dict)):
        return json.dumps(v)
    return json.dumps(str(v))


def node(label, attrs, skip=()):
    """MERGE a node by id and SET its properties (lists become Cypher lists)."""
    flat = {k: v for k, v in attrs.items() if not isinstance(v, dict) and k not in skip}
    sets = ", ".join(f"n.{k} = {lit(v)}" for k, v in flat.items() if k != "id")
    head = f'MERGE (n:{label} {{id: {lit(attrs["id"])}}})'
    return f"{head} SET {sets}" if sets else head


def edge(e, sources):
    """MERGE a relationship between two existing nodes, carrying provenance."""
    a, b = e["from"].split(":", 1), e["to"].split(":", 1)
    rel = e["type"]
    sets = [f"r.{k} = {lit(v)}" for k, v in e.items()
            if k not in ("type", "from", "to", "source", "supporting_source") and not isinstance(v, dict)]
    src = sources.get(e.get("source")) if e.get("source") else None
    if src:
        for k in PROV:
            if src.get(k) is not None:
                sets.append(f"r.{k} = {lit(src[k])}")
        sets.append(f"r.source_key = {lit(e['source'])}")
        if src.get("verification_pending"):
            sets.append(f"r.verification = {lit(src['verification_pending'])}")
    body = ", ".join(["r.verified_date = " + lit(src.get("retrieved_date") if src else None)] + sets)
    return (
        f'MATCH (a:{a[0]} {{id: {lit(a[1])}}}), (b:{b[0]} {{id: {lit(b[1])}}}) '
        f'MERGE (a)-[r:{rel}]->(b) SET {body}'
    )


def build(data):
    """Returns (statements, skipped). A rule edge with no resolvable citation is
    skipped, never weakened: dev-spec s8, "if it is not cited, it is not in the graph"."""
    src = data["_sources"]
    out, skipped = [], []
    for key, s in src.items():
        out.append(f'MERGE (n:Source {{id: {lit(key)}}}) SET ' + ", ".join(
            f"n.{k} = {lit(v)}" for k, v in s.items()))
    for p in data["programmes"]:
        out.append(node("Programme", p))
    for t in data["tests"]:
        out.append(node("Test", t) + ", n.programme_id = " + lit(t["programme"]))
    for d in data["documents"]:
        out.append(node("Document", d))
    for o in data["organisations"]["items"]:
        out.append(node("Organisation", o, skip=("offers",)))
        for prog in o.get("offers", []):
            out.append(
                f'MATCH (a:Organisation {{id: {lit(o["id"])}}}), (b:Programme {{id: {lit(prog)}}}) '
                f'MERGE (a)-[r:OFFERS]->(b) SET r.source_url = {lit(o["source_url"])}, '
                f'r.reference = {lit(o["source_url"])}, r.retrieved_date = {lit(o["retrieved_date"])}, '
                f'r.verified_date = {lit(o["retrieved_date"])}')
    for e in data["edges"]:
        if e["type"] in RULE_EDGES and not (e.get("source") and src.get(e["source"])):
            skipped.append(e)
            continue
        out.append(edge(e, src))
    return out, skipped


def run(cypher, label):
    """A script goes through `relate query` on stdin (the bare CLI only reads -c)."""
    p = subprocess.run([RELATE, "query", "-d", str(STORE)], input=cypher, text=True, capture_output=True)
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
    run(";\n".join(statements) + ";", "seed")

    checks = {
        "nodes": "MATCH (n) RETURN count(n) AS c",
        "relationships": "MATCH ()-[r]->() RETURN count(r) AS c",
        "programmes": "MATCH (n:Programme) RETURN count(n) AS c",
        "tests": "MATCH (n:Test) RETURN count(n) AS c",
        "documents": "MATCH (n:Document) RETURN count(n) AS c",
        "organisations": "MATCH (n:Organisation) RETURN count(n) AS c",
        "confer_edges": "MATCH ()-[r:SATISFIES_TEST]->() RETURN count(r) AS c",
        "edges_missing_citation":
            "MATCH ()-[r]->() WHERE r.retrieved_date IS NULL AND type(r) IN "
            "['REQUIRES_TEST','SATISFIES_TEST','SATISFIED_BY','ISSUES_DOCUMENT',"
            "'ACCEPTABLE_ALTERNATIVE','OFFERS','SERVES_AREA'] RETURN count(r) AS c",
    }
    got = {k: query(v)["c"] for k, v in checks.items()}

    lines = ["# Provenance report", "",
             "Generated by `src/seed.py` from `data/rules.json`. Every rule edge below carries its",
             "source, the quoted rule and the date it was read.", "",
             f"- nodes: {got['nodes']}",
             f"- relationships: {got['relationships']}",
             f"- programmes: {got['programmes']}  tests: {got['tests']}  documents: {got['documents']}  organisations: {got['organisations']}",
             f"- conferral edges: {got['confer_edges']}", "",
             "## Rule edges without a cited retrieval date", "",
             f"{got['edges_missing_citation']}" + ("" if got["edges_missing_citation"] == 0 else
                                                   "  <-- FAIL: must be zero before submission"), "",
             "## Edges", "", "| edge | from | to | source | read |", "|---|---|---|---|---|"]
    for e in data["edges"]:
        s = data["_sources"].get(e.get("source") or "", {})
        lines.append(f"| {e['type']} | {e['from']} | {e['to']} | {e.get('source') or '**none**'} | {s.get('retrieved_date') or '-'} |")
    if skipped:
        lines += ["", "## NOT in the store: rule edges with no citation", "",
                  "Excluded by the seed. They must be cited from an official source before they enter the graph.", "",
                  "| edge | from | to | reason |", "|---|---|---|---|"]
        for e in skipped:
            lines.append(f"| {e['type']} | {e['from']} | {e['to']} | {e.get('verification') or 'no source cited'} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"seeded {STORE.name}: {got['nodes']} nodes, {got['relationships']} relationships")
    print(f"report: {REPORT.relative_to(ROOT)}")
    if got["edges_missing_citation"]:
        print(f"FAIL: {got['edges_missing_citation']} rule edges have no retrieved_date", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()