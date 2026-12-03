"""Static content checks: the two homes for a programme fact have to agree.

No engine, no store and no network needed:

    python tests/test_content.py

The route and tracker steps take their apply destinations from the graph (`data/rules.json`),
while the programme pages keep their own copy in `web/src/lib/programmes-content.ts`. Two homes
for one fact drift unless something checks them, and a wrong apply URL costs a family a wasted
trip. The pages' labels do differ on purpose (they add the office name), so only the
destinations are compared, and the figures the pages print are checked against the cited layer.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = json.loads((ROOT / "data" / "rules.json").read_text(encoding="utf-8"))
PAGES = (ROOT / "web" / "src" / "lib" / "programmes-content.ts").read_text(encoding="utf-8")

# the page ids to the graph's programme ids
UI_TO_GRAPH = {"snap": "SNAP", "wic": "WIC", "medicaid": "MEDICAID_CHIP",
               "ccdf": "CCDF", "school": "SCHOOL_MEALS"}

failures = []


def check(label, condition, detail=""):
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}" + (f"  ({detail})" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def page_entries(text):
    """Each programme block in the page content, keyed by id."""
    out = {}
    for block in re.split(r"\n  \{\n", text)[1:]:
        found = re.search(r'id: "(\w+)"', block)
        if found:
            out[found.group(1)] = block
    return out


entries = page_entries(PAGES)
print(f"programme pages found: {len(entries)} ({', '.join(sorted(entries)) or 'none'})")

print("\n1. every apply destination on the pages matches the graph's own")
for ui, block in sorted(entries.items()):
    graph_id = UI_TO_GRAPH.get(ui)
    wanted = next((p.get("apply_url") for p in RULES["programmes"] if p["id"] == graph_id), None)
    found = re.search(r'url: "([^"]*)"|url: (null)', block)
    got = found.group(1) if found and found.group(1) else None
    check(f"{ui}: destination matches the graph", got == wanted, f"page={got} graph={wanted}")

print("\n2. school meals invents no link")
school = entries.get("school", "")
check("school meals carries no url", "url: null" in school, school[:80])
check("and says where to go instead", bool(re.search(r'label: "[^"]+"', school)))

print("\n3. every figure the pages print is a figure the cited layer holds")
cited = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", json.dumps(RULES))}
page_figures = {n.replace(",", "") for n in re.findall(r"\$([\d,]+)", PAGES)}
missing = sorted(f for f in page_figures if f not in cited)
check("no printed figure is uncited", not missing, str(missing))
print(f"     figures printed: {sorted(page_figures)}")

if failures:
    print(f"\n{len(failures)} check(s) failed:")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print("\nall content checks passed")
