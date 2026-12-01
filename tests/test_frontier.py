"""Frontier test: does the graph release the right step at the right time?

This is the one piece of logic where a wrong answer quietly gives someone the wrong order of
steps, which is worse than an outright failure because it looks like it worked.

Run it with no arguments and no framework:

    RELATE_BIN=/path/to/relate python tests/test_frontier.py

It copies the committed store to a scratch file first, so the committed store stays a clean
seed. The last check asserts that, in case a future edit points the test at the real file.
"""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# relate_mcp reads RELATE_BIN at import time, so resolve it before importing anything.
if not os.environ.get("RELATE_BIN"):
    for candidate in (ROOT.parent / "tools" / "relate.exe", ROOT / "tools" / "relate.exe"):
        if candidate.exists():
            os.environ["RELATE_BIN"] = str(candidate)
            break

sys.path.insert(0, str(ROOT / "src"))

import qualify          # noqa: E402
import route            # noqa: E402
from relate_mcp import Mcp  # noqa: E402

JOURNEY = "frontier-test"
failures = []


def check(label, condition, detail=""):
    mark = "PASS" if condition else "FAIL"
    print(f"  [{mark}] {label}" + (f"  ({detail})" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def frontier(mcp):
    return {s["step"] for s in route._frontier(mcp, JOURNEY)}


def invariant(mcp, deps, stage):
    """The Cypher frontier must equal a Python recomputation from the same step states."""
    steps = route.inspect_journey(JOURNEY, mcp=mcp)["steps"]
    done = {s["id"] for s in steps if s["state"] == "done"}
    expected = {
        s["id"] for s in steps
        if s["state"] == "not_started" and all(dep in done for dep in deps.get(s["id"], set()))
    }
    got = frontier(mcp)
    check(f"{stage}: frontier equals the dependency recomputation",
          got == expected, f"got={sorted(got)} expected={sorted(expected)}")
    return got


def main():
    committed = ROOT / "data" / "pathway.rl"
    if not committed.exists():
        print(f"missing store: {committed}. Run: python src/seed.py")
        return 1

    scratch = ROOT / ".cache" / f"{JOURNEY}.rl"
    scratch.parent.mkdir(exist_ok=True)
    shutil.copyfile(committed, scratch)

    mcp = Mcp(scratch)
    try:
        built = route.build_route(qualify.PERSONA, journey_id=JOURNEY, mcp=mcp)
        deps = {}
        for d in built["dependencies"]:
            deps.setdefault(d["step"], set()).add(d["depends_on"])

        print(f"\nroute built: {len(built['steps'])} steps, "
              f"packet of {len(built['document_packet'])}, "
              f"{len(deps)} step(s) with dependencies")

        print("\n1. before anything is gathered")
        f0 = invariant(mcp, deps, "stage 1")
        check("document steps are available", "doc-proof_income" in f0)
        check("SNAP is not available: its documents are outstanding", "apply-snap" not in f0)
        check("WIC is not available: it waits on SNAP", "apply-wic" not in f0)

        route.complete_step("doc-proof_income", journey_id=JOURNEY, mcp=mcp)
        print("\n2. after one of SNAP's two documents")
        f1 = invariant(mcp, deps, "stage 2")
        check("a finished step leaves the frontier", "doc-proof_income" not in f1)
        check("SNAP still waits on the other document", "apply-snap" not in f1)
        check("the other documents are still offered", "doc-proof_residency" in f1)

        route.complete_step("doc-proof_residency", journey_id=JOURNEY, mcp=mcp)
        print("\n3. after both of SNAP's documents")
        f2 = invariant(mcp, deps, "stage 3")
        check("SNAP becomes available", "apply-snap" in f2)
        check("WIC still waits on the SNAP step", "apply-wic" not in f2)
        check("school meals still wait on the SNAP step", "apply-school_meals" not in f2)

        route.complete_step("apply-snap", journey_id=JOURNEY, mcp=mcp)
        print("\n4. after SNAP is done: the ordering edge releases two steps")
        f3 = invariant(mcp, deps, "stage 4")
        check("WIC is released by the SNAP step", "apply-wic" in f3)
        check("school meals are released by the SNAP step", "apply-school_meals" in f3)
        check("SNAP is no longer offered", "apply-snap" not in f3)

        print("\n5. the ordering labels came from the graph, not from this test")
        classes = {o["after"]: o["class"] for o in built["ordering"]}
        check("WIC after SNAP is SHORTCUT", classes.get("apply-wic") == "SHORTCUT",
              str(classes.get("apply-wic")))
        check("school meals after SNAP is REQUIRED",
              classes.get("apply-school_meals") == "REQUIRED",
              str(classes.get("apply-school_meals")))
    finally:
        mcp.close()

    print("\n6. the committed store is still a clean seed")
    committed_mcp = Mcp(committed)
    try:
        j = committed_mcp.one("MATCH (j:Journey) RETURN count(j) AS c")
        s = committed_mcp.one("MATCH (s:Step) RETURN count(s) AS c")
        check("no Journey in data/pathway.rl", (j or {}).get("c") == 0, str(j))
        check("no Step in data/pathway.rl", (s or {}).get("c") == 0, str(s))
    finally:
        committed_mcp.close()

    scratch.unlink(missing_ok=True)

    if failures:
        print(f"\n{len(failures)} check(s) failed: {failures}")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())