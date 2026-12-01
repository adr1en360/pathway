"""Pathway qualify() - who likely qualifies for what.

Deterministic: the eligibility arithmetic is graph queries plus plain Python. No
model decides anything. Every sentence this produces carries the id of the rule
edge behind it, and `validate` strips any sentence that does not.

The graph is reached the way the spec says it must be: through Relate's own MCP
server (`relate serve --mcp stdio`), using only its three real tools,
`get_schema`, `read_cypher` and `write_cypher`.

    RELATE_BIN=/path/to/relate python src/qualify.py
"""

import json
import sys
from pathlib import Path

from relate_mcp import Mcp, STORE

sys.path.insert(0, str(Path(__file__).resolve().parent))

# The demo persona: mother in Indianapolis, three children (2, 4, 7), part-time
# 24 hours a week, household of four, no benefit currently received.
PERSONA = {
    "id": "demo-persona",
    "label": "Mother in Indianapolis, three children aged 2, 4 and 7",
    "size": 4,
    "county": "MARION",
    "state": "IN",
    "gross_monthly_income": 2400,
    "children_ages": [2, 4, 7],
    "pregnant": False,
    "work_hours_weekly": 24,
    "in_school_or_training": False,
    "receives": [],           # programmes already received
    "all_members_on_tanf_or_ssi": False,   # drives the categorical-eligibility shortcut
    "citizenship_declared": True,
}

SATISFIED, OPEN, FAILED, UNKNOWN, ACTION = "satisfied", "open", "failed", "undetermined", "action"


class Claim:
    """A sentence, always attached to the rule edge that supports it."""

    def __init__(self, text, edge):
        self.text, self.edge = text, edge

    def as_dict(self):
        return {"sentence": self.text, "rule": self.edge}


def _medicaid_income(limits, hh):
    """Medicaid MAGI: every person the household claims must fit their own band.

    The manual's charts are net income standards and the figure we hold is gross, so this
    comparison is conservative: it can understate eligibility, never overstate it.
    """
    size = hh["size"]
    income = hh["gross_monthly_income"]
    if income is None:
        return UNKNOWN, "the income band was not answered", True
    if size != limits.get("household_size"):
        return UNKNOWN, (f"the manual's table for a household of {size} has not been extracted, "
                         "and figures are not scaled between sizes"), True

    members = []
    for age in sorted(hh["children_ages"]):
        band = next((b for b in limits["children"] if age < b["max_age"]), None)
        if band:
            members.append((f"the child aged {age}", band["limit"], band["band"]))
    if hh["pregnant"]:
        pg = limits["pregnant_or_infant"]
        members.append(("you, pregnant", pg["limit"], pg["band"]))
    adults = size - len(hh["children_ages"])
    if adults > 0:
        a = limits["adult_19_64"]
        members.append((f"the adult{'s' if adults > 1 else ''} aged 19 to 64", a["limit"], a["band"]))
    if not members:
        return UNKNOWN, "no member of this household falls in a covered category", True

    bridge = limits.get("ma9_bridge") or {}
    fitted, bridged, failed = [], [], []
    for who, limit, band in members:
        if income <= limit:
            fitted.append((who, limit, band))
        elif bridge and who.startswith("the child") and income <= bridge["limit"]:
            bridged.append((who, bridge["limit"], bridge["band"]))
        else:
            failed.append((who, limit, band))

    if failed and not fitted and not bridged:
        who, limit, band = failed[0]
        return FAILED, f"income ${income:,}/month is above the ${limit:,.0f} standard for {who} ({band})", False
    if failed:
        who, limit, band = failed[0]
        return UNKNOWN, (f"{who} is above the ${limit:,.0f} standard ({band}) while other members fit, "
                         "so the answer depends on which members are claiming"), True

    who, limit, band = min(fitted + bridged, key=lambda m: m[1])
    reason = f"income ${income:,}/month is at or below the ${limit:,.0f} standard for {who} ({band}), the tightest band that applies"
    if bridged:
        reason += f"; {bridged[0][0]} qualifies only through the MA 9 bridge, whose conditions are not modelled"
    return SATISFIED, reason, False


def evaluate(test, kind, limits, hh):
    """Returns (status, reason, edge_needed). Deterministic; no guessing."""
    size = hh["size"]
    key = str(size)
    extra = max(0, size - 8)

    if kind == "INCOME":
        if not limits:
            return UNKNOWN, "no income table is cited for this programme", True
        if "adult_19_64" in limits:                # Medicaid: a standard per member band
            return _medicaid_income(limits, hh)
        if "gross" in limits:                      # SNAP: monthly gross, then net
            table = limits["gross"]
            limit = float(table.get(key, 0)) + extra * limits.get("per_additional", {}).get("gross", 0)
            if not limit:
                return UNKNOWN, f"the cited table has no row for a household of {size}", True
            if hh["gross_monthly_income"] <= limit:
                return SATISFIED, f"gross income ${hh['gross_monthly_income']:,}/month is at or below the ${limit:,.0f} limit for {size}", False
            return FAILED, f"gross income ${hh['gross_monthly_income']:,}/month is above the ${limit:,.0f} limit for {size}", False
        if "ceiling_monthly" in limits:            # CCDF: 135% band ceiling, monthly gross
            table = limits["ceiling_monthly"]
            limit = float(table.get(key, 0))
            if not limit:
                return UNKNOWN, f"the cited schedule has no line for a family of {size}", True
            band = limits.get("band", "the 135% band")
            if hh["gross_monthly_income"] <= limit:
                return SATISFIED, f"gross income ${hh['gross_monthly_income']:,}/month is within {band} (ceiling ${limit:,.0f} for {size})", False
            return FAILED, f"gross income ${hh['gross_monthly_income']:,}/month is above {band} (ceiling ${limit:,.0f} for {size})", False
        if "annual" in limits:                      # WIC: annual, household size counts pregnancy as two
            n = size + (1 if hh["pregnant"] else 0)
            table = limits["annual"]
            k2 = str(n)
            limit = float(table.get(k2, 0)) + max(0, n - 8) * limits.get("per_additional", {}).get("annual", 0)
            if not limit:
                return UNKNOWN, f"the cited table has no row for a household of {n}", True
            annual = hh["gross_monthly_income"] * 12
            if annual <= limit:
                return SATISFIED, f"annual income ${annual:,} is at or below the ${limit:,.0f} guideline for {n}", False
            return FAILED, f"annual income ${annual:,} is above the ${limit:,.0f} guideline for {n}", False
        return UNKNOWN, "the cited income table has an unrecognised shape", True

    if kind == "RESIDENCY":
        if hh["state"] == "IN":
            return SATISFIED, f"resident in {hh['county']} County, Indiana", False
        return FAILED, "not an Indiana resident", False

    if kind == "WORK_HOURS":
        # Indiana CCDF: no minimum number of working hours for the employment service need.
        if hh["work_hours_weekly"] > 0 or hh["in_school_or_training"]:
            return SATISFIED, f"a service need is present ({hh['work_hours_weekly']} hours a week); the manual sets no minimum", False
        return OPEN, "no employment, education or training service need recorded", False

    if kind == "CITIZENSHIP":
        if hh["citizenship_declared"]:
            return SATISFIED, "US citizenship declared, which the SNAP manual accepts unless questionable", False
        return OPEN, "citizenship not declared", False

    if kind == "CATEGORY":
        if test.startswith("MEDICAID"):
            kids = [a for a in hh["children_ages"] if a < 19]
            adults = hh["size"] - len(hh["children_ages"])
            if kids:
                return SATISFIED, f"the child aged {min(kids)} is in a covered category", False
            if hh["pregnant"]:
                return SATISFIED, "pregnant, which is a covered category", False
            if adults > 0:
                return SATISFIED, ("an adult aged 19 to 64 is a covered category; the application "
                                   "collects no adult ages, so that band is assumed"), False
            return FAILED, "no member of this household is in a covered category", False
        if test.startswith("WIC"):
            kids = [a for a in hh["children_ages"] if a < 5]
            if hh["pregnant"]:
                return SATISFIED, "pregnant, which is a WIC category", False
            if kids:
                return SATISFIED, f"child aged {kids[0]} is under 5, which is a WIC category", False
            return FAILED, "no pregnant woman, infant or child under 5 in the household", False
        return OPEN, "eligibility group not determined from the facts given", False

    if kind == "CLINIC":
        # An appointment the family must attend. It is not a determination, so it must
        # neither pass nor block eligibility - it becomes a step on the route.
        return ACTION, "a WIC clinic appointment is required and cannot be established from paperwork", False

    return OPEN, f"no rule evaluator for a {kind} test", False


def qualifies(hh, mcp=None):
    own = mcp is None
    mcp = mcp or Mcp(STORE)
    try:
        stats = mcp.write(
            "MERGE (h:Household {id: $id}) SET h.size=$size, h.county=$county, h.state=$state, "
            "h.gross_monthly_income=$income, h.children_ages=$ages, h.pregnant=$pregnant, "
            "h.work_hours_weekly=$hours, h.label=$label",
            {"id": hh["id"], "size": hh["size"], "county": hh["county"], "state": hh["state"],
             "income": hh["gross_monthly_income"], "ages": hh["children_ages"],
             "pregnant": hh["pregnant"], "hours": hh["work_hours_weekly"], "label": hh["label"]})
        stored = mcp.rows(f"MATCH (h:Household {{id: '{hh['id']}'}}) RETURN h.size AS size")

        programmes = {r["id"]: r for r in mcp.rows(
            "MATCH (p:Programme) RETURN p.id AS id, p.name AS name, p.in_scope AS in_scope, "
            "p.agency AS agency, p.expected_tests AS expected_tests")}
        required = mcp.rows(
            "MATCH (p:Programme)-[r:REQUIRES_TEST]->(t:Test) "
            "RETURN p.id AS programme, t.id AS test, t.kind AS kind, t.name AS test_name, "
            "t.limits AS limits, t.scope_note AS scope_note, r.source_url AS source_url, "
            "r.rule_text AS rule_text, r.reference AS reference, r.source_key AS source_key, "
            "r.retrieved_date AS retrieved_date")
        confers = mcp.rows(
            "MATCH (p:Programme)-[r:SATISFIES_TEST]->(t:Test) "
            "RETURN p.id AS from_programme, t.id AS test, r.kind AS confer_kind, "
            "r.source_url AS source_url, r.rule_text AS rule_text, r.reference AS reference, "
            "r.source_key AS source_key, r.scope_note AS scope_note")
        shortcuts = mcp.rows(
            "MATCH (p:Programme)-[r:ALTERNATIVE_ROUTE]->(t:Test) "
            "RETURN p.id AS programme, t.id AS test, t.name AS test_name, r.kind AS kind, "
            "r.source_url AS source_url, r.rule_text AS rule_text, r.reference AS reference, "
            "r.source_key AS source_key, r.retrieved_date AS retrieved_date, r.scope_note AS scope_note")
    finally:
        if own:
            mcp.close()

    def edge_id(r):
        return r.get("source_key") or r.get("source_url") or "uncited"

    def edge_ref(r):
        return {"id": edge_id(r), "source_url": r.get("source_url"),
                "rule_text": (r.get("rule_text") or "")[:180],
                "reference": r.get("reference"), "retrieved_date": r.get("retrieved_date")}

    # conferral: a programme the household already receives can satisfy some tests
    confer_by_test = {}
    for c in confers:
        if c["from_programme"] in hh["receives"]:
            confer_by_test.setdefault(c["test"], []).append(c)

    result = {"household": {k: v for k, v in hh.items()}, "stored": stored,
              "programmes": [], "sentences": []}

    for pid, p in sorted(programmes.items()):
        if not p.get("in_scope"):
            continue
        tests = [r for r in required if r["programme"] == pid]
        rows, statuses = [], []
        for r in tests:
            limits = json.loads(r["limits"]) if r.get("limits") else None
            status, reason, _ = evaluate(r["test"], r["kind"], limits, hh)
            via = None
            if status in (OPEN, FAILED, UNKNOWN) and r["test"] in confer_by_test:
                c = confer_by_test[r["test"]][0]
                status, via = SATISFIED, c
                reason = (f"already receiving {c['from_programme']}, which satisfies this test "
                          f"({c['confer_kind']})")
            statuses.append(status)
            edge = edge_ref(via or r)
            rows.append({"test": r["test"], "test_name": r["test_name"], "kind": r["kind"],
                         "status": status, "reason": reason, "via_conferral": bool(via),
                         "rule": edge})

        # A programme whose tests are not all cited yet cannot be called eligible: the
        # missing test is an absence of evidence, not a pass.
        expected = p.get("expected_tests") or []
        present = {r["test"] for r in tests}
        missing = [t for t in expected if t not in present]

        if missing:
            verdict, why = "undetermined", ("not every test for this programme is cited yet; "
                                            "the store has no rule for " + ", ".join(missing))
        elif UNKNOWN in statuses:
            verdict, why = "undetermined", "a cited rule could not be evaluated on these facts"
        elif FAILED in statuses:
            verdict, why = "not eligible", "a required test fails"
        elif all(s in (SATISFIED, ACTION) for s in statuses) and statuses:
            n = statuses.count(ACTION)
            verdict = "likely eligible"
            why = "every required test is satisfied" + (f", with {n} step(s) still to do" if n else "")
        elif SATISFIED in statuses:
            verdict, why = "possibly eligible", "some tests are satisfied, others are still open"
        else:
            verdict, why = "open", "nothing established yet"

        satisfied = [t for t in rows if t["status"] == SATISFIED]
        actions = [t for t in rows if t["status"] == ACTION]

        # Shortcuts are reported, never required: their absence must not downgrade anyone.
        prog_shortcuts = []
        for s in shortcuts:
            if s["programme"] != pid:
                continue
            if s["kind"] == "CATEGORICAL":
                applies = bool(hh.get("all_members_on_tanf_or_ssi"))
                condition = "every household member receives TANF cash assistance or SSI"
            else:
                applies, condition = False, "condition not modelled"
            prog_shortcuts.append({"test": s["test"], "name": s["test_name"], "kind": s["kind"],
                                   "condition": condition, "applies": applies,
                                   "scope_note": s.get("scope_note"), "rule": edge_ref(s)})

        result["programmes"].append({"programme": pid, "name": p["name"], "verdict": verdict,
                                     "verdict_reason": why,
                                     "missing_tests": missing,
                                     "tests": rows, "actions": actions, "shortcuts": prog_shortcuts,
                                     "why": sorted({edge_id(t["rule"]) for t in satisfied}),
                                     "basis": [f"{t['test']}: {t['reason']}" for t in satisfied]})

    # sentences, each bound to an edge id; validate() strips any that is not
    for pr in result["programmes"]:
        for t in pr["tests"]:
            if t["status"] in (SATISFIED, FAILED):
                result["sentences"].append(Claim(
                    f"{pr['name']}: {t['test_name']} - {t['reason']}.", t["rule"]).as_dict())
    result["sentences"] = validate(result["sentences"])

    # programmes unlocked by conferral but never applied for
    unlocked = []
    for pid, p in sorted(programmes.items()):
        if not p.get("in_scope"):
            continue
        for c in confers:
            if c["from_programme"] in hh["receives"] and c["test"] not in [
                    t["test"] for pr in result["programmes"] if pr["programme"] == pid for t in pr["tests"]]:
                unlocked.append({"programme": pid, "test": c["test"], "rule": edge_ref(c),
                                 "scope_note": c.get("scope_note")})
    result["cross_programme"] = unlocked

    # The chain that makes the route worth computing: a programme she has NOT applied for
    # yet would satisfy a test of another one. This is the answer a checklist cannot give.
    chain = []
    verdicts = {pr["programme"]: pr["verdict"] for pr in result["programmes"]}
    for c in confers:
        src = c["from_programme"]
        if src in hh["receives"] or verdicts.get(src) in ("likely eligible", "possibly eligible"):
            target = next((pr for pr in result["programmes"]
                           if any(t["test"] == c["test"] for t in pr["tests"])), None)
            if target and c["test"] in {t["test"] for t in target["tests"]}:
                chain.append({"if_obtained": src, "already_received": src in hh["receives"],
                              "satisfies_test": c["test"], "in_programme": target["programme"],
                              "confer_kind": c.get("confer_kind"),
                              "scope_note": c.get("scope_note"), "rule": edge_ref(c)})
    result["chain"] = chain
    return result


def validate(sentences):
    """A claim with no rule behind it does not reach the user."""
    kept, dropped = [], []
    for s in sentences:
        rule = s.get("rule") or {}
        if rule.get("id") and rule.get("id") != "uncited" and rule.get("source_url"):
            kept.append(s)
        else:
            dropped.append(s)
    if dropped:
        print(f"validate: dropped {len(dropped)} sentence(s) with no cited rule", file=sys.stderr)
    return kept


def main():
    r = qualifies(PERSONA)
    stored = r["stored"][0]["size"] if r["stored"] else "?"
    print(f"household written to the store through write_cypher, read back size={stored}")
    print()
    for p in r["programmes"]:
        print(f"{p['verdict'].upper():18} {p['name']}  - {p['verdict_reason']}")
        for t in p["tests"]:
            mark = {"satisfied": "+", "open": "~", "failed": "x", "undetermined": "?", "action": ">"}[t["status"]]
            via = " (by conferral)" if t["via_conferral"] else ""
            print(f"   {mark} {t['test_name']}{via}")
            print(f"       {t['reason']}   [{t['rule']['id']}]")
        for s in p.get("shortcuts", []):
            state = "APPLIES" if s["applies"] else "not applicable here"
            print(f"   = shortcut: {s['name']} ({state})")
            print(f"       skips work when {s['condition']}   [{s['rule']['id']}]")
        print()
    if r["chain"]:
        print("WHAT UNLOCKS WHAT  (the answer a checklist cannot give)")
        for c in r["chain"]:
            print(f"   if {c['if_obtained']} is obtained -> satisfies {c['satisfies_test']} "
                  f"of {c['in_programme']} ({c['confer_kind']})   [{c['rule']['id']}]")
            if c.get("scope_note"):
                print(f"       scope: {c['scope_note']}")
        print()
    print(f"cited sentences: {len(r['sentences'])} (every one carries a rule id)")
    out = ROOT / "data" / "qualify-demo-persona.json"
    out.write_text(json.dumps(r, indent=2), encoding="utf-8")
    print(f"full result: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
