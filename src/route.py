"""Pathway route operations: build_route, complete_step, handle_blocker, inspect_journey.

All four reach the store only through Relate's MCP server (see relate_mcp.py), and all
of the reasoning here is deterministic: the arithmetic and the ordering come from graph
facts and the household's answers, never from a model.

Route objective, in order (confirmed 2026-11-30):
  1. fewest distinct documents
  2. fewest distinct submission channels
Deadlines appear only as annotations with a source. Where no published deadline is
cited, a step says so rather than inventing an estimate.

    RELATE_BIN=/path/to/relate python src/route.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from relate_mcp import Mcp, STORE, lit          # noqa: E402
import qualify                                   # noqa: E402

REQUIRED, SHORTCUT = "REQUIRED", "SHORTCUT"
JOURNEY = "demo-persona-journey"


# --------------------------------------------------------------------------- helpers

def _rule_ref(r):
    return {"id": r.get("source_key") or r.get("source_url") or "uncited",
            "source_url": r.get("source_url"),
            "rule_text": (r.get("rule_text") or "")[:180],
            "reference": r.get("reference"),
            "retrieved_date": r.get("retrieved_date")}


def _greedy_set_cover(candidates):
    """Fewest distinct documents covering every open test. Relate has no graph
    algorithms, so set cover is app code, as the schema says.

    candidates: {test_id: [document_id, ...]}
    Returns (chosen_documents, {test_id: document_id})."""
    uncovered = {t for t, docs in candidates.items() if docs}
    chosen, covers = set(), {}
    while uncovered:
        best, best_cover = None, set()
        for doc in {d for t in uncovered for d in candidates[t]}:
            c = {t for t in uncovered if doc in candidates[t]}
            if len(c) > len(best_cover):
                best, best_cover = doc, c
        if not best:
            break
        chosen.add(best)
        for t in best_cover:
            covers[t] = best
        uncovered -= best_cover
    # a test whose only document is already chosen still needs its mapping recorded
    for t, docs in candidates.items():
        if t not in covers and docs:
            pick = next((d for d in docs if d in chosen), docs[0])
            covers[t] = pick
    return chosen, covers


# ----------------------------------------------------------------------- build_route

def build_route(hh, journey_id=JOURNEY, mcp=None):
    """Work out the ordered route and persist it as a Journey of Steps."""
    own = mcp is None
    mcp = mcp or Mcp()
    try:
        elig = qualify.qualifies(hh, mcp=mcp)

        live = [p for p in elig["programmes"]
                if p["verdict"] in ("likely eligible", "possibly eligible")]

        # What each programme still needs a document for, and which tests we expect an
        # earlier programme to satisfy by conferral (that is the SHORTCUT saving).
        conferrals = mcp.rows(
            "MATCH (p:Programme)-[r:SATISFIES_TEST]->(t:Test) "
            "RETURN p.id AS from_programme, t.id AS test, t.programme_id AS in_programme, "
            "r.kind AS kind, r.source_key AS source_key, r.source_url AS source_url, "
            "r.rule_text AS rule_text, r.reference AS reference, r.retrieved_date AS retrieved_date, "
            "r.scope_note AS scope_note")
        satisfied_by = mcp.rows(
            "MATCH (t:Test)-[r:SATISFIED_BY]->(d:Document) "
            "RETURN t.id AS test, d.id AS document, d.name AS document_name, "
            "r.source_key AS source_key, r.source_url AS source_url, r.rule_text AS rule_text, "
            "r.reference AS reference, r.retrieved_date AS retrieved_date")

        # She can tell us she already gets a programme and give a band that rules it out, in the
        # same breath. Both cannot be current, and the rules do not settle that by themselves:
        # they say a change like this has to be reported. So the answer is not a step to apply
        # and not silence, it is the disagreement said out loud, with the reporting rule cited.
        reporting = mcp.one(
            "MATCH (s:Source {id: $id}) RETURN s.source_url AS source_url, "
            "s.rule_text AS rule_text, s.reference AS reference, "
            "s.retrieved_date AS retrieved_date", {"id": "cfr273_12"}) or {}
        notices = []
        for p in elig["programmes"]:
            if p["programme"] in (hh.get("receives") or []) and p["verdict"] == "not eligible":
                failed = next((t for t in p["tests"] if t["status"] == "failed"), None)
                remains = failed["reason"] if failed else "a required test fails"
                notices.append({
                    "programme": p["programme"],
                    "name": p["name"],
                    "message": (
                        f"You told us you already get {p['name']}, and on the income you gave "
                        f"{remains}. Both cannot be current. An income change has to be reported "
                        "to the state, and the FSSA Benefits Portal has a Report changes page for "
                        "exactly that. The rule behind it is cited with this notice."),
                    "source_url": reporting.get("source_url"),
                    "rule_text": reporting.get("rule_text"),
                    "reference": reporting.get("reference"),
                    "retrieved_date": reporting.get("retrieved_date"),
                })

    finally:
        if own:
            mcp.close()

    # a test is covered by conferral when an earlier programme in the route satisfies it
    sources = [p["programme"] for p in live]
    # A programme that is not eligible on its own can still be unlocked by one that is:
    # school meals follow a SNAP approval with no application from the family.
    in_scope = {p["programme"]: p for p in elig["programmes"]}
    for c in conferrals:
        if (c["from_programme"] in sources and c["in_programme"] in in_scope
                and c["in_programme"] not in sources):
            candidate = in_scope[c["in_programme"]]
            # A conferral can carry a programme the family never applied for, which is the
            # whole point for school meals: a SNAP approval certifies them outright. It
            # cannot cure a test that failed on the facts. Without this guard a household
            # with no children was handed a WIC application step, because SNAP covers WIC's
            # income test while WIC's own category test had failed.
            if any(t["status"] == "failed" for t in candidate["tests"]):
                continue
            live.append(candidate)
            sources.append(candidate["programme"])
    # Several programmes can confer the same test: SNAP and Medicaid both satisfy WIC's income
    # test. Prefer SNAP, because it is a household benefit, so its conferral covers everyone,
    # while Medicaid's adjunctive route reaches only the member who is certified. Ties beyond
    # that break on the programme id, so one route does not depend on query order.
    covered_by_conferral = {}
    ranked = sorted(conferrals, key=lambda c: (c["from_programme"] != "SNAP", c["from_programme"]))
    for c in ranked:
        if c["from_programme"] in sources and c["in_programme"] != c["from_programme"]:
            covered_by_conferral.setdefault(c["test"], c)

    open_tests, action_tests = [], []
    for p in live:
        for t in p["tests"]:
            if t["status"] == "action":
                action_tests.append((p, t))
            elif t["status"] in ("open", "undetermined"):
                open_tests.append((p, t))

    # Documents are the *proof* an agency asks for. Passing the arithmetic on her answers
    # does not mean the agency will take her word for it, so every test of a live
    # programme is a document candidate. The tests an earlier programme will cover by
    # conferral are the ones we can genuinely save.
    test_owner = {t["test"]: p["programme"] for p in live for t in p["tests"]}
    candidates, expected_conferral = {}, {}
    for p in live:
        for t in p["tests"]:
            if t["kind"] == "CLINIC":
                continue
            if t["test"] in covered_by_conferral:
                expected_conferral[t["test"]] = covered_by_conferral[t["test"]]
                continue
            docs = [d["document"] for d in satisfied_by if d["test"] == t["test"]]
            if docs:
                candidates[t["test"]] = docs

    chosen, covers = _greedy_set_cover(candidates)
    doc_names = {d["document"]: d["document_name"] for d in satisfied_by}
    doc_refs = {d["document"]: _rule_ref(d) for d in satisfied_by}

    # school meals is never a parent application: direct certification is performed by
    # the school system once SNAP is received, so it becomes a confirm step.
    automatic = {"SCHOOL_MEALS"}

    steps, deps = [], []

    for doc in sorted(chosen):
        steps.append({"id": f"doc-{doc.lower()}", "label": f"Gather: {doc_names.get(doc, doc)}",
                      "kind": "document", "document": doc, "class": REQUIRED,
                      "why": f"covers {', '.join(sorted(t for t, d in covers.items() if d == doc))}",
                      "rule": doc_refs.get(doc, {})})

    for p, t in action_tests:
        steps.append({"id": f"act-{t['test'].lower()}", "label": f"Do: {t['test_name']}",
                      "kind": "action", "programme": p["programme"], "test": t["test"],
                      "class": REQUIRED, "why": t["reason"], "rule": t.get("rule", {})})

    for p in live:
        pid = p["programme"]
        needs = sorted({doc for test, doc in covers.items() if test_owner.get(test) == pid})
        sid = f"apply-{pid.lower()}"
        if pid in automatic:
            label = f"Confirm with the school: free meals for the children"
            why = "direct certification is done by the school system, not the parent"
        else:
            label = f"Apply for {p['name']}"
            why = p["verdict_reason"]
        steps.append({"id": sid, "label": label, "kind": "application", "programme": pid,
                      "class": REQUIRED, "why": why, "rule": {}})
        for doc in needs:
            deps.append((sid, f"doc-{doc.lower()}"))

    # ordering rules: an earlier programme that confers a test on a later one. Only the chosen
    # conferral per test is used, because DEPENDS_ON means "wait for this", and a test satisfied
    # by either SNAP or Medicaid must not be made to wait for both.
    ordering = []
    for c in covered_by_conferral.values():
        a, b = c["from_programme"], c["in_programme"]
        if a not in sources or b not in sources or b in automatic or a == b:
            continue
        need = f"apply-{a.lower()}"
        after = f"apply-{b.lower()}"
        if any(s["id"] == need for s in steps) and any(s["id"] == after for s in steps):
            deps.append((after, need))
            # If that test would otherwise have needed a document of its own, ordering A
            # first is a SHORTCUT: it saves gathering that proof twice. Where a cited rule
            # forces the order, the class is REQUIRED instead.
            doc_route = next((d["document"] for d in satisfied_by if d["test"] == c["test"]), None)
            saves = bool(doc_route) and c["test"] not in covers
            klass = SHORTCUT if saves else REQUIRED
            why = (f"apply for {a} first: its {c['kind']} satisfies {c['test']} of {b}"
                   + (f", so {doc_names.get(doc_route, doc_route)} is not gathered twice" if saves else ""))
            ordering.append({"after": after, "before": need, "class": klass, "why": why,
                             "saves_document": doc_route if saves else None, "rule": _rule_ref(c)})
    if "SCHOOL_MEALS" in sources and "SNAP" in sources:
        deps.append(("apply-school_meals", "apply-snap"))
        ordering.append({"after": "apply-school_meals", "before": "apply-snap", "class": REQUIRED,
                         "why": "a SNAP approval is what directly certifies the children, so the "
                                "school step cannot complete before SNAP is received",
                         "rule": _rule_ref(covered_by_conferral["SCHOOL_MEALS_ELIGIBILITY"])})

    # a first benefit often needs no document at all: the SNAP application itself is the
    # gateway, so keep the application steps independent when they need no document.
    layers = _layer(steps, deps)

    if own:
        mcp = Mcp()
    try:
        mcp.write("MERGE (j:Journey {id: $id}) SET j.household_id = $hh, j.objective = $obj, "
                  "j.started_at = '2026-11-30', j.state = 'active'",
                  {"id": journey_id, "hh": hh["id"],
                   "obj": "fewest distinct documents, then fewest submission channels"})
        # clear a previous run of this journey so rebuilds are clean
        mcp.write("MATCH (j:Journey {id: $id})-[r:HAS_STEP]->(s:Step) DETACH DELETE s", {"id": journey_id})
        mcp.write("MATCH (j:Journey {id: $id})-[r:HAS_DOCUMENT]->(d:Document) DELETE r", {"id": journey_id})
        for s in steps:
            mcp.write(
                "MATCH (j:Journey {id: $j}) MERGE (s:Step {id: $id}) "
                "SET s.label=$label, s.kind=$kind, s.state='not_started', s.class=$class, "
                "s.why=$why, s.layer=$layer, s.deadline_note=$deadline, s.journey_id=$j, "
                "s.document=$document, s.programme=$programme, s.test=$test "
                "MERGE (j)-[:HAS_STEP]->(s)",
                {"j": journey_id, "id": s["id"], "label": s["label"], "kind": s["kind"],
                 "class": s["class"], "why": s["why"], "layer": layers.get(s["id"], 0),
                 "deadline": None, "document": s.get("document"),
                 "programme": s.get("programme"), "test": s.get("test")})
        for a, b in deps:
            mcp.write("MATCH (a:Step {id: $a}), (b:Step {id: $b}) MERGE (a)-[:DEPENDS_ON]->(b)",
                      {"a": a, "b": b})
        stored = mcp.one("MATCH (j:Journey {id: $id})-[:HAS_STEP]->(s:Step) "
                         "RETURN count(s) AS steps", {"id": journey_id})
    finally:
        if own:
            mcp.close()

    return {"journey": journey_id,
            "household": hh["id"],
            "objective": "fewest distinct documents, then fewest submission channels",
            "notices": notices,
            "steps": sorted(steps, key=lambda s: (layers.get(s["id"], 0), s["id"])),
            "layers": layers,
            "dependencies": [{"step": a, "depends_on": b} for a, b in deps],
            "document_packet": sorted(chosen),
            "document_packet_names": [doc_names.get(d, d) for d in sorted(chosen)],
            "covers": covers,
            "saved_by_conferral": {t: c["from_programme"] for t, c in expected_conferral.items()},
            "ordering": ordering,
            "steps_persisted": (stored or {}).get("steps"),
            "deadlines": "none cited from an official source, so no step carries an estimate"}


def _layer(steps, deps):
    """Longest-path layering over the dependency graph (documents first)."""
    ids = [s["id"] for s in steps]
    layer = {i: 0 for i in ids}
    for _ in range(len(ids) + 1):
        changed = False
        for a, b in deps:
            if layer.get(a, 0) <= layer.get(b, 0):
                layer[a] = layer[b] + 1
                changed = True
        if not changed:
            break
    return layer


# --------------------------------------------------------------------- complete_step

def complete_step(step_id, journey_id=JOURNEY, outcome="done", mcp=None):
    """Mark a step done, gather its document if it was one, recompute the frontier."""
    own = mcp is None
    mcp = mcp or Mcp()
    try:
        stats = mcp.write("MATCH (s:Step {id: $id}) SET s.state = $state",
                          {"id": step_id, "state": outcome})
        row = mcp.one("MATCH (s:Step {id: $id}) RETURN s.kind AS kind, s.document AS doc", {"id": step_id})
        if row and row.get("kind") == "document" and row.get("doc"):
            mcp.write("MATCH (j:Journey {id: $j}), (d:Document {id: $d}) "
                      "MERGE (j)-[:HAS_DOCUMENT]->(d)", {"j": journey_id, "d": row["doc"]})
        frontier = _frontier(mcp, journey_id)
        return {"step": step_id, "state": outcome,
                "mutations": stats,
                "gathered_document": (row or {}).get("doc") if (row or {}).get("kind") == "document" else None,
                "newly_available": [f["step"] for f in frontier],
                "frontier": frontier}
    finally:
        if own:
            mcp.close()


def _frontier(mcp, journey_id):
    return mcp.rows(
        "MATCH (j:Journey {id: $j})-[:HAS_STEP]->(s:Step) "
        "WHERE s.state = 'not_started' "
        "AND NOT EXISTS { MATCH (s)-[:DEPENDS_ON]->(d) WHERE "
        "  (d:Step AND d.state <> 'done') "
        "  OR (d:Document AND NOT EXISTS { MATCH (j)-[:HAS_DOCUMENT]->(d) }) } "
        "RETURN s.id AS step, s.label AS label, s.layer AS layer, s.class AS class "
        "ORDER BY s.layer, s.id", {"j": journey_id})


# -------------------------------------------------------------------- handle_blocker

def handle_blocker(step_id, report, journey_id=JOURNEY, confirm=False, mcp=None):
    """A plain-words problem report, matched to the graph with Relate's full-text index.

    Nothing changes until the match is confirmed - the caller passes confirm=True on a
    second call. With no cited alternative the answer is the question to ask the agency
    and a conservative fallback, never an invented workaround.
    """
    own = mcp is None
    mcp = mcp or Mcp()
    try:
        step = mcp.one("MATCH (s:Step {id: $id}) RETURN s.label AS label, s.document AS doc, "
                       "s.programme AS programme", {"id": step_id})
        if not step:
            return {"error": f"no such step: {step_id}"}

        # full-text over document names and aliases. A whole sentence is a poor query, so
        # try it, then its meaningful words, then a plain contains match as the floor.
        def search(q):
            try:
                return mcp.rows(
                    "CALL db.index.fulltext.queryNodes('docSearch', $q) YIELD node, score "
                    "RETURN node.id AS document, node.name AS name, score ORDER BY score DESC LIMIT 5",
                    {"q": q})
            except Exception:
                return []

        STOP = {"they", "said", "need", "needs", "want", "have", "has", "with", "that", "this",
                "proof", "will", "not", "the", "and", "for", "you", "your", "ask", "asking", "was"}
        candidates = search(report)
        if not candidates:
            words = [w for w in "".join(c if c.isalnum() else " " for c in (report or "").lower()).split()
                     if len(w) > 3 and w not in STOP]
            for w in words:
                found = search(w)
                if found:
                    candidates = found
                    break
        if not candidates:
            candidates = mcp.rows(
                "MATCH (d:Document) WHERE toLower(d.name) CONTAINS $t "
                "OR any(a IN d.aliases WHERE toLower(a) CONTAINS $t) "
                "RETURN d.id AS document, d.name AS name, 0.0 AS score LIMIT 5",
                {"t": next((w for w in "".join(c if c.isalnum() else " " for c in (report or "").lower()).split()
                            if len(w) > 3 and w not in STOP), (report or "").lower())})
        needed = step.get("doc")

        alternatives = mcp.rows(
            "MATCH (d:Document)-[r:ACCEPTABLE_ALTERNATIVE]->(alt:Document) "
            "RETURN d.id AS document, alt.id AS alternative, alt.name AS alternative_name, "
            "r.source_key AS source_key, r.source_url AS source_url, r.rule_text AS rule_text, "
            "r.reference AS reference, r.retrieved_date AS retrieved_date, r.display_wording AS display_wording")

        best = None
        for c in candidates:
            if c["document"] == needed:
                best = c
                break
        if best is None and candidates:
            best = candidates[0]

        if best is None:
            return {"step": step_id, "matched": None,
                    "message": "nothing in the cited rules matches that description",
                    "ask_the_agency": f"Ask the caseworker what document satisfies: {step['label']}",
                    "fallback": "continue with the other steps while that is answered",
                    "changed": False}

        alt = next((a for a in alternatives if a["document"] == best["document"]), None)
        out = {"step": step_id, "report": report,
               "matched": {"document": best["document"], "name": best["name"],
                           "score": round(best["score"], 3)},
               "candidates": [c["document"] for c in candidates],
               "needs_confirmation": not confirm,
               "changed": False}

        if not confirm:
            out["question"] = (f"You reported: \"{report}\". Does that mean "
                               f"{best['name']} ({best['document']})?")
            out["candidate_alternative"] = alt["alternative_name"] if alt else None
            return out

        if alt:
            new_id = f"doc-{alt['alternative'].lower()}"
            mcp.write(
                "MATCH (j:Journey {id: $j}) MERGE (s:Step {id: $id}) "
                "SET s.label=$label, s.kind='document', s.document=$doc, s.state='not_started', "
                "s.class='SHORTCUT', s.why=$why, s.layer=0, s.journey_id=$j "
                "MERGE (j)-[:HAS_STEP]->(s)",
                {"j": journey_id, "id": new_id,
                 "label": f"Gather: {alt['alternative_name']}",
                 "doc": alt["alternative"],
                 "why": f"cited alternative to {best['name']}"})
            mcp.write("MATCH (old:Step {id: $old}), (new:Step {id: $new}) "
                      "SET old.state='replaced', old.replaced_by=$new", {"old": step_id, "new": new_id})
            for dep in mcp.rows("MATCH (a:Step)-[:DEPENDS_ON]->(o:Step {id: $old}) "
                                "RETURN a.id AS step", {"old": step_id}):
                mcp.write("MATCH (a:Step {id: $a}), (new:Step {id: $new}) "
                          "MERGE (a)-[:DEPENDS_ON]->(new)", {"a": dep["step"], "new": new_id})
            out.update({"changed": True, "replanned": True, "new_step": new_id,
                        "resolution": alt["alternative_name"],
                        "display_wording": alt.get("display_wording"),
                        "rule": _rule_ref(alt),
                        "route_survives": True})
        else:
            out.update({"changed": False, "replanned": False, "route_survives": False,
                        "message": f"no cited alternative exists for {best['name']}",
                        "ask_the_agency": f"Ask the caseworker exactly what will satisfy: {best['name']}",
                        "fallback": "the other steps continue; this one stays blocked with its reason"})
        out["frontier"] = _frontier(mcp, journey_id)
        return out
    finally:
        if own:
            mcp.close()


# ------------------------------------------------------------------- inspect_journey

def inspect_journey(journey_id=JOURNEY, mcp=None):
    """The judges' view: the route subgraph, every step's state, and the document summary."""
    own = mcp is None
    mcp = mcp or Mcp()
    try:
        j = mcp.one("MATCH (j:Journey {id: $id}) RETURN j.id AS id, j.household_id AS household, "
                    "j.objective AS objective, j.state AS state", {"id": journey_id})
        steps = mcp.rows(
            "MATCH (j:Journey {id: $j})-[:HAS_STEP]->(s:Step) "
            "RETURN s.id AS id, s.label AS label, s.kind AS kind, s.state AS state, "
            "s.class AS class, s.layer AS layer, s.why AS why, s.deadline_note AS deadline "
            "ORDER BY s.layer, s.id", {"j": journey_id})
        deps = mcp.rows(
            "MATCH (a:Step)-[:DEPENDS_ON]->(b) WHERE a.journey_id = $j "
            "RETURN a.id AS step, b.id AS depends_on ORDER BY a.id", {"j": journey_id})
        docs = mcp.rows(
            "MATCH (j:Journey {id: $j})-[:HAS_DOCUMENT]->(d:Document) "
            "RETURN d.id AS id, d.name AS name ORDER BY d.id", {"j": journey_id})
        return {"journey": j, "steps": steps, "dependencies": deps,
                "documents_gathered": docs,
                "frontier": _frontier(mcp, journey_id),
                "counts": {"steps": len(steps), "documents": len(docs),
                           "done": sum(1 for s in steps if s["state"] == "done")}}
    finally:
        if own:
            mcp.close()


# ------------------------------------------------------------------------------ demo

def main():
    hh = qualify.PERSONA
    print("=" * 78)
    print("build_route")
    print("=" * 78)
    m = Mcp()
    try:
        r = build_route(hh, mcp=m)
        print(f"journey {r['journey']} persisted with {r['steps_persisted']} steps")
        print(f"objective: {r['objective']}")
        print(f"\ndocument packet — {len(r['document_packet'])} document(s):")
        for d in r["document_packet_names"]:
            print(f"   - {d}")
        if r["saved_by_conferral"]:
            print("\nnot needed at all, because an earlier programme covers the test:")
            for t, src in r["saved_by_conferral"].items():
                print(f"   - {t} <- {src}")
        print("\nsteps by layer:")
        for s in r["steps"]:
            print(f"   L{r['layers'][s['id']]}  {s['id']:26} {s['class']:9} {s['label']}")
        print("\nordering:")
        for o in r["ordering"]:
            print(f"   {o['after']} after {o['before']}  [{o['class']}]  {o['why']}")
            print(f"        rule: {o['rule']['id']}")
        print(f"\ndeadlines: {r['deadlines']}")

        print("\n" + "=" * 78)
        print("complete_step — finish the first document step")
        print("=" * 78)
        first_doc = next((s["id"] for s in r["steps"] if s["kind"] == "document"), None)
        if first_doc:
            c = complete_step(first_doc, mcp=m)
            print(f"{first_doc} -> {c['state']}, gathered {c['gathered_document']}")
            print(f"newly available: {c['newly_available']}")

        print("\n" + "=" * 78)
        print("handle_blocker — she reports a problem in plain words")
        print("=" * 78)
        b = handle_blocker("doc-proof_residency", "they said I need proof of address", mcp=m)
        print(f"matched: {b.get('matched')}")
        print(f"question: {b.get('question')}")
        b2 = handle_blocker("doc-proof_residency", "they said I need proof of address",
                            confirm=True, mcp=m)
        print(f"after confirmation -> replanned={b2.get('replanned')} resolution={b2.get('resolution')}")
        print(f"route survives: {b2.get('route_survives')}")
        if b2.get("rule"):
            print(f"cited to: {b2['rule']['id']}")
        print(f"frontier now: {[f['step'] for f in b2.get('frontier', [])]}")

        print("\n-- and a report that matches nothing --")
        b3 = handle_blocker("doc-work_hours_proof",
                            "they said my case was closed and they lost the file", mcp=m)
        print(f"matched={b3.get('matched')}  changed={b3.get('changed')}")
        print(f"ask the agency: {b3.get('ask_the_agency')}")

        print("\n" + "=" * 78)
        print("inspect_journey")
        print("=" * 78)
        v = inspect_journey(mcp=m)
        print(f"journey {v['journey']['id']}  state={v['journey']['state']}")
        print(f"counts: {v['counts']}")
        for s in v["steps"]:
            print(f"   [{s['state']:11}] L{s['layer']} {s['id']:26} {s['label']}")
        print(f"\ndocuments gathered: {[d['id'] for d in v['documents_gathered']]}")
    finally:
        m.close()


if __name__ == "__main__":
    main()