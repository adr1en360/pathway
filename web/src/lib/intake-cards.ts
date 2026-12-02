// The intake's card order, and where to resume. Pure logic, no React, so it can be run
// and checked on its own: node --experimental-strip-types src/lib/intake-cards.check.mts

import type { Facts } from "./engine";

// What she already gets. The value stored is the id the engine accepts; the label is what
// she reads. Keeping them here means the id contract can be checked
// (src/lib/intake-cards.check.mts), which is what these were getting wrong.
export const HELP_CHOICES = [
  { id: "snap", label: "Food assistance (SNAP)" },
  { id: "wic", label: "WIC" },
  { id: "medicaid", label: "Medicaid" },
  { id: "ccdf", label: "Childcare help" },
  { id: "school", label: "Free school meals" },
];

// The card order is fixed logic: the next missing fact, in this order. It lives here so the
// resume reads the same order the screen shows.
export function cardList(works: boolean | null): string[] {
  const list = ["needs", "household", "city", "income", "work"];
  if (works) list.push("hours");
  list.push("pregnant", "help");
  return list;
}

export function firstMissing(d: Facts, cards: string[]): number {
  const answered = (card: string) => {
    switch (card) {
      case "needs": return d.needs.length > 0;
      case "household": return d.adults != null;
      case "city": return Boolean(d.city);
      case "income": return Boolean(d.incomeBand);
      case "work": return d.works != null;
      case "hours": return d.hours != null;
      case "pregnant": return d.pregnant != null;
      default: return true; // "help" is a tap list, and tapping nothing is a valid answer
    }
  };
  const i = cards.findIndex((c) => !answered(c));
  return i === -1 ? cards.length : i;
}
