// Runnable check for the intake's card order and its resume. No framework, no runner:
//
//   cd web && node --experimental-strip-types --no-warnings src/lib/intake-cards.check.mts
//
// The rule it guards: coming back for a missing answer must land on that answer's card,
// not on question one with her earlier answers thrown away.

import { cardList, firstMissing, HELP_CHOICES } from "./intake-cards.ts";

const base = {
  needs: ["food"],
  adults: 1,
  childAges: [2, 4, 7],
  city: "Indianapolis, Indiana",
  incomeBand: "1500-2500",
  works: true,
  hours: 24,
  pregnant: false,
  helpAlready: [],
} as Parameters<typeof firstMissing>[0];

let failures = 0;
function check(label: string, got: unknown, want: unknown) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  console.log(`  [${ok ? "PASS" : "FAIL"}] ${label}`);
  if (!ok) {
    console.log(`         got  ${JSON.stringify(got)}`);
    console.log(`         want ${JSON.stringify(want)}`);
    failures++;
  }
}

console.log("card order");
check("working household gets the hours card", cardList(true).includes("hours"), true);
check("non-working household does not", cardList(false).includes("hours"), false);
check("hours sits after work", cardList(true).indexOf("hours") > cardList(true).indexOf("work"), true);
check("help is last", cardList(true).at(-1), "help");

console.log("\nresume");
check("nothing answered yet opens on the first card", firstMissing({ ...base, needs: [] }, cardList(true)), 0);
check("only income missing opens on income", firstMissing({ ...base, incomeBand: null }, cardList(true)), cardList(true).indexOf("income"));
check("only hours missing opens on hours", firstMissing({ ...base, hours: null }, cardList(true)), cardList(true).indexOf("hours"));
check("only the pregnancy question missing opens there", firstMissing({ ...base, pregnant: null }, cardList(true)), cardList(true).indexOf("pregnant"));
check("everything answered opens the finished screen", firstMissing(base, cardList(true)), cardList(true).length);
check("an empty help list is still an answer", firstMissing({ ...base, helpAlready: [] }, cardList(true)), cardList(true).length);

console.log("\nthe help list stores what the engine accepts, not what she reads");
// server.py maps exactly these five ids onto graph programmes. Stored labels instead of
// ids is a bug that shows up as a quietly empty answer, so it is checked here.
const ENGINE_IDS = ["snap", "wic", "school", "ccdf", "medicaid"];
check("every value is an engine id", HELP_CHOICES.map((h) => h.id).every((id) => ENGINE_IDS.includes(id)), true);
check("all five are offered", HELP_CHOICES.length, ENGINE_IDS.length);
check("ids are unique", new Set(HELP_CHOICES.map((h) => h.id)).size, ENGINE_IDS.length);
check("each one still shows a readable label", HELP_CHOICES.every((h) => h.label.length > 2), true);
check("the label is never the stored value", HELP_CHOICES.some((h) => h.id === h.label), false);

if (failures) {
  console.log(`\n${failures} check(s) failed`);
  process.exit(1);
}
console.log("\nall checks passed");
