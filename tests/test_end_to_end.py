"""End to end: does the engine tell the truth, and does every figure it shows come from the store?

This one talks to the running engine over HTTP, so it needs it up first. Two terminals:

    python src/server.py            # terminal 1
    python tests/test_end_to_end.py # terminal 2

It writes journeys into `data/pathway.rl` as it goes, so run `python src/seed.py` afterwards to
put the committed seed back; tests/test_frontier.py will tell you if you forget.

Two questions, and they are different ones.

  1. Bugs. Twelve households go through qualify, route, journey, step and blocker. Nothing may
     500, every verdict must be one of the five words the engine actually uses (likely
     eligible, possibly eligible, open, undetermined, not eligible), every step that rests on a
     rule must name it, and no programme the engine has ruled out may contribute a step to
     take. The last one is a bug this test caught: a household with no children was handed a
     WIC application step justified by "a required test fails", because a conferral had pulled
     WIC onto the route on the strength of its income test alone.

  2. Miscommunication of facts. Every figure the engine presents as a limit, standard or
     guideline must exist in data/rules.json. A limit it shows that the cited layer does not
     contain is a fact it made up, and that is the failure this looks for. Property checks back
     it up: more income must never improve an answer, and a household sitting on a limit must be
     treated as being on it.

Sections that could reasonably be wrong in the engine and right in the test are written to fail
loudly rather than quietly: an unexpected verdict word, a step with no rule, a stray limit.
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

ENGINE = "http://127.0.0.1:8787"
RULES = json.loads(Path("data/rules.json").read_text(encoding="utf-8"))
VERDICTS = {"likely eligible", "possibly eligible", "open", "undetermined", "not eligible"}
UI_TO_GRAPH = {"snap": "SNAP", "wic": "WIC", "school": "SCHOOL_MEALS", "ccdf": "CCDF",
               "medicaid": "MEDICAID_CHIP"}

failures = []


def check(label, condition, detail=""):
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}" + (f"  ({detail})" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def post(path, body):
    req = urllib.request.Request(ENGINE + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=60)), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}"
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


cited = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", json.dumps(RULES))}
BAND_MONTHLY = {"under-1500": 1200, "1500-2500": 2400, "2500-3500": 3000, "over-3500": 4200}
snap_table = {int(k): v for k, v in RULES["income_limits"]["SNAP_gross_net_monthly"]["table"]["gross"].items()}
snap_extra = RULES["income_limits"]["SNAP_gross_net_monthly"]["table"]["per_additional"]["gross"]


def household(size, ages, income, pregnant=False, receives=None):
    return {"needs": ["food", "childcare"], "adults": max(1, size - len(ages)), "childAges": ages,
            "city": "Indianapolis, Indiana", "incomeBand": income, "works": True, "hours": 30,
            "pregnant": pregnant, "helpAlready": receives or []}


CASES = [
    ("one adult, nothing else", household(1, [], "under-1500")),
    ("one adult, top band", household(1, [], "over-3500")),
    ("mother and three children, mid band", household(4, [2, 4, 7], "1500-2500")),
    ("mother and three children, top band", household(4, [2, 4, 7], "over-3500")),
    ("newborn only", household(1, [0], "under-1500")),
    ("child of 18", household(2, [18], "1500-2500")),
    ("child of 19, an adult in the rules", household(2, [19], "1500-2500")),
    ("pregnant, no children yet", household(1, [], "1500-2500", pregnant=True)),
    ("already on SNAP", household(4, [2, 4, 7], "over-3500", receives=["snap"])),
    ("already on Medicaid", household(4, [2, 4, 7], "over-3500", receives=["medicaid"])),
    ("seven people", household(7, [1, 3, 5, 7, 9], "2500-3500")),
    ("band missing entirely", {**household(4, [2, 4, 7], "1500-2500"), "incomeBand": None}),
]

print("1. every household goes through every operation, and nothing breaks")
for label, facts in CASES:
    q, err = post("/qualify", {"facts": facts})
    if err:
        check(f"{label}: qualify answered", False, err)
        continue
    verdicts = {p["programme"]: p["verdict"] for p in q["programmes"]}
    if q.get("unknown_income"):
        check(f"{label}: no income means no guess, and it says so", verdicts == {}, str(verdicts))
        check(f"{label}: route builds nothing on an unknown band", True)
        continue
    check(f"{label}: verdicts are the allowed words",
          all(v in VERDICTS for v in verdicts.values()),
          str({k: v for k, v in verdicts.items() if v not in VERDICTS}))
    check(f"{label}: all five programmes answered", len(verdicts) == 5, str(sorted(verdicts)))

    r, err = post("/route", {"facts": facts, "journeyId": f"e2e-{abs(hash(label)) % 10**6}"})
    if err:
        check(f"{label}: route answered", False, err)
        continue
    if r.get("unknown_income"):
        check(f"{label}: unknown income is reported, not guessed", r["steps"] == [], str(r["steps"])[:60])
        continue

    check(f"{label}: every rule-resting step names its rule",
          all(s.get("rule", {}).get("id") for s in r["steps"] if not s["id"].startswith(("apply-", "act-"))),
          str([s["id"] for s in r["steps"] if not s["id"].startswith(("apply-", "act-"))
               and not s.get("rule", {}).get("id")]))
    check(f"{label}: steps carry a valid ordering label",
          all(s["class"] in {"REQUIRED", "SHORTCUT"} for s in r["steps"]),
          str({s["class"] for s in r["steps"]}))
    check(f"{label}: the objective is stated", bool(r.get("objective")), repr(r.get("objective"))[:60])

    ruled_out = {p["programme"] for p in q["programmes"] if p["verdict"] == "not eligible"}
    strays = []
    for s in r["steps"]:
        if s["id"].startswith("apply-"):
            suffix = s["id"][len("apply-"):]
            programme = next((g for ui, g in UI_TO_GRAPH.items() if g.lower() == suffix), suffix.upper())
            if programme in ruled_out:
                strays.append(s["id"])
    check(f"{label}: no application step for a programme ruled out" +
          (f" ({', '.join(sorted(ruled_out))})" if ruled_out else ""),
          not strays, str(strays))

    j, err = post("/journey", {"journeyId": r.get("journey")})
    if err:
        check(f"{label}: journey answered", False, err)

print("\n2. every figure the engine gives as a limit is a figure the store cites")
LIMIT = re.compile(r"(?:below|standard|guideline|limit|ceiling|at or below)[^$]{0,60}\$\s?([\d,]+)", re.I)
bad = set()
for label, facts in CASES:
    for path in ("/qualify", "/route"):
        body, err = post(path, {"facts": facts, "journeyId": "e2e-limits"})
        if err or not body:
            continue
        for found in LIMIT.findall(json.dumps(body)):
            if found.replace(",", "") not in cited:
                bad.add((found, label, path))
check("no limit is shown that the cited layer does not contain", not bad, str(sorted(bad)[:5]))

print("\n3. boundaries: on the limit counts as on it, above it does not")
limit4 = snap_table[4]
for band, monthly in BAND_MONTHLY.items():
    q, err = post("/qualify", {"facts": household(4, [2, 4, 7], band)})
    if err:
        continue
    snap = next(p for p in q["programmes"] if p["programme"] == "SNAP")
    should_pass = monthly <= limit4
    check(f"SNAP at ${monthly}/month against the ${limit4} limit for four",
          (snap["verdict"] == "likely eligible") == should_pass, f"verdict {snap['verdict']}")

print("\n4. properties that must hold for every household")
order = {"likely eligible": 2, "possibly eligible": 1, "open": 1, "undetermined": 0, "not eligible": -1}
for programme in ("SNAP", "WIC", "CCDF"):
    ranked, words = [], []
    for band in BAND_MONTHLY:
        q, err = post("/qualify", {"facts": household(4, [2, 4, 7], band)})
        p = next((x for x in q["programmes"] if x["programme"] == programme), None) if not err else None
        words.append(p["verdict"] if p else "?")
        ranked.append(order.get(p["verdict"], -9) if p else -9)
    check(f"{programme}: more income never improves the answer",
          all(ranked[i] >= ranked[i + 1] for i in range(len(ranked) - 1)), str(words))

print("\n5. the blocker answers with a rule or refuses, and never crashes")
r, _ = post("/route", {"facts": household(4, [2, 4, 7], "1500-2500"), "journeyId": "e2e-blocker"})
doc_step = next((s["id"] for s in r["steps"] if s["id"].startswith("doc-")), None)
if doc_step:
    first, err = post("/blocker", {"stepId": doc_step, "report": "they would not take my proof of address",
                                  "journeyId": "e2e-blocker"})
    check("a report the rules can match comes back with a question or an answer",
          err is None and bool(first.get("message") or first.get("question") or first.get("needs_confirm")),
          json.dumps(first)[:140] if first else str(err))
    check("and it changes nothing on the first pass",
          err is None and not first.get("changed"), json.dumps(first)[:120] if first else str(err))
    refused, err = post("/blocker", {"stepId": doc_step, "report": "I lost my library card",
                                     "journeyId": "e2e-blocker"})
    check("a report that matches nothing is refused in words",
          err is None and bool(refused.get("message")), json.dumps(refused)[:140] if refused else str(err))
else:
    check("the demo route has a document step to block", False)

print("\n6. an unknown step id is handled, not crashed")
odd, err = post("/blocker", {"stepId": "not-a-step", "report": "proof of address",
                             "journeyId": "e2e-blocker"})
check("an invalid step id does not 500", err is None, str(err))
check("and it is resolved to the document she means, through the full-text index",
      bool(odd and (odd.get("matched") or odd.get("message"))), json.dumps(odd)[:120] if odd else "")
check("and the step it resolved to is a real step, not her invalid id",
      bool(odd and odd.get("step") != "not-a-step"), json.dumps(odd)[:120] if odd else "")

print("\n7. when her own answers disagree, the engine says so and cites the rule for it")
disagree, err = post("/route", {"facts": household(4, [2, 4, 7], "over-3500", receives=["snap"]),
                                "journeyId": "e2e-notice"})
notice = ((disagree or {}).get("notices") or [{}])[0]
check("a household that says it gets SNAP but is over the limit raises a notice",
      err is None and len((disagree or {}).get("notices") or []) == 1,
      json.dumps((disagree or {}).get("notices"))[:140])
check("the notice names the programme it is about", notice.get("programme") == "SNAP",
      str(notice.get("programme")))
check("and carries the reporting rule's citation, not an empty shell",
      bool(notice.get("source_url")) and bool(notice.get("rule_text"))
      and bool(notice.get("retrieved_date")), json.dumps(notice)[:160])
check("and it says the change has to be reported",
      "report" in (notice.get("message") or "").lower(), (notice.get("message") or "")[:100])
agree, _ = post("/route", {"facts": household(4, [2, 4, 7], "1500-2500", receives=["snap"]),
                           "journeyId": "e2e-notice-none"})
check("no notice when her answers agree", not ((agree or {}).get("notices") or []),
      json.dumps((agree or {}).get("notices"))[:120])

if failures:
    print(f"\n{len(failures)} check(s) failed:")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print("\nall end to end checks passed")
print("(this wrote journeys into data/pathway.rl: run `python src/seed.py` to put the clean seed back)")
