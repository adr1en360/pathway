# Pathway design system

Direction: utilitarian and clinical. Government paperwork done properly. The person using this is
mid-errand, probably on a phone, and wants the next action. Nothing here is decorative.

## What it is not

Not a card UI. Not a chat bubble UI. Not a wireframe with rounded corners. The previous pass used
rounded boxes and coloured pills for everything, which is what made it read as a template. Cards are
gone. Rows are separated by hairlines, and state is a word, not a badge.

## Tokens

Every colour and font comes from the `:root` block in `ui/tokens.css`. Nothing literal past it.

| Token | Value | Job | Contrast |
|---|---|---|---|
| `--surface` | `#fcfdfc` | page and card surface, a hair off white, tinted toward the accent | 17.49:1 against ink |
| `--surface-sunk` | `#f1f3f2` | the mat behind the page | 1.09:1 against surface |
| `--ink` | `#15181a` | headings and primary text | 17.49:1 |
| `--ink-2` | `#454d54` | body text, citations, secondary | 8.43:1 |
| `--rule` | `#d9dddf` | hairline between rows, decorative | 1.34:1 |
| `--rule-strong` | `#8a9297` | boundaries that identify a control | 3.10:1 |
| `--accent` | `#1d6b4f` | the one accent: primary action, "do this now" | 6.43:1 |
| `--on-accent` | `#f6faf8` | text on the accent | 6.10:1 |
| `--warn` | `#7d540e` | waiting states | 6.67:1 |
| `--stop` | `#99281f` | blocked and unconfirmed states | 7.84:1 |

The green is the one Adrien chose. It already cleared AA, so it stays.

`--rule` is deliberately below the 3:1 non-text threshold. It separates rows and carries no meaning on
its own, which WCAG 1.4.11 does not cover. No state is conveyed by a rule alone.

## Type

Two faces, both IBM Plex. Plex was drawn for IBM's product interface and is used across government and
enterprise forms, which is the world this product lives in. It has real tabular figures, so amounts and
limits line up in a column instead of wobbling.

- `IBM Plex Sans`, 400 and 500 and 600, for everything.
- `IBM Plex Mono`, 400 and 500, only for numbers and citations.

Body is 16px. Step titles 17px/600. Citations 12px mono. Labels are sentence case, untracked, at 13px.
No uppercase, no letter-spacing.

## The signature

**The citation is part of the interface.** Under every claim sits the rule it came from, in mono, with
the date it was read, and a link to the source. No benefits tool shows you the regulation inline. It is
the product's whole argument, and it is the one thing a visitor should remember.

That is also what makes it not generic. A card grid and a progress bar look like every other app. A
screen where every sentence is footnoted to 7 CFR does not.

## Layout

One column, capped at 720px, centred, 16px gutters on a phone. The route is an ordered list. Each step
is a two-column grid: a 34px gutter holding the mono step number, then the content. State is a word at
13px, coloured only when it is not neutral. Notes sit in a bordered block with a 2px left edge, not a
rounded card. The primary action is sticky at the bottom on a phone and static at the end on print.

## Motion

One moment: the route reveals in order, 320ms, staggered 50ms, `cubic-bezier(0.16, 1, 0.3, 1)`. Nothing
else moves. Fully disabled under `prefers-reduced-motion: reduce`.

## Print

The route prints as a clean page. Actions and the sample-data tag are dropped, notes lose their wash,
and steps avoid breaking across pages. She can carry it.

## Honesty rules the interface must hold

- Sample data is labelled. The masthead carries a "Sample family" tag whenever the figures are not real.
- Eligibility the engine cannot determine is shown as a state, not hidden and not guessed. Medicaid
  reads "one check needed" and the screen says which figure is missing.
- No invented date, deadline, number or approval. The previous pass showed "Approved 4 Dec" and
  "Tuesday 10 Dec" with no sample label, and 10 December 2026 is a Thursday.
- The citation under a claim is the same one the graph stores.

## Known gaps

- Dark mode is not built. `prefers-color-scheme` needs a second pass on the token block.
- Only the route screen exists in this system. Intake, tracker and checklist come next, and they must
  reuse these tokens rather than inventing their own.
