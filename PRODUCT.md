# Pathway, product context

## What it is

A benefits navigator for one family. A mother in Indianapolis with three children describes her
situation once. Pathway works out which support programmes she likely qualifies for, builds the
ordered route through them, tells her the smallest set of documents that covers everything, and
tracks her until the benefit arrives. When an office rejects a document, it finds the cited
alternative instead of leaving her stuck.

## Who uses it

The primary user is a parent who needs more than one programme at once and has been passed between
agencies. She is likely on a phone, likely not on a desktop, and likely short of time. She is not
browsing. She has a specific errand and wants to know what to do next.

The secondary audience is the judging panel, who will run it from a README and read the interface as
evidence of whether the graph is doing real work.

## The single job of each screen

| Screen | Job |
|---|---|
| Intake | Collect the household facts the qualification checks need, one fact at a time |
| Route | Show what to do, in what order, and what each step unlocks |
| Tracker | Show where each step stands, and what to do about a blocked one |
| Checklist | Give her one printable page to carry to an office |

## What is true, and therefore what the interface may say

- SNAP, WIC, CCDF and Medicaid/CHIP read as likely eligible for the demo household. Medicaid is
  decided on the Indiana Medicaid Policy Manual's own standards, with one caveat recorded on the test:
  those charts are net income standards while the household figure we hold is gross, so the comparison
  is conservative. Where a rule is not held, the interface says so rather than guessing.
- Food assistance satisfies WIC's income test and certifies the children for free school meals. That
  is cited to 7 CFR 246.7(d)(2)(vi) and 7 CFR 245.2. Nothing confers onto childcare, so she proves
  her income to CCDF herself.
- Childcare is waitlisted. Indiana re-opened the waitlist on 18 September 2026.
- Every rule the app states carries its source, its quote and the date it was read.

## What it must never do

Invent a number, a deadline, a date or a rule. Present sample data as real. Claim an eligibility
edge the graph does not contain. Ask her to choose programmes before the facts are known.

## Tone

Utilitarian and clinical. This is paperwork that a person is forced to do, and the design should make
it feel fast and trustworthy, not friendly and soft. Numbers are exact. Rules are hairline. Nothing
is decorative.
