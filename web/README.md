# Pathway (OpenUI example)

A working example of Pathway's locked intake card library, built with the
open-source OpenUI packages. It runs fully locally. No hosted service and
no API key are involved: the screen is rendered from a program assembled
by deterministic logic (the next missing fact decides the next card).

Run it:

    npm install
    npm run dev

Then open http://localhost:3000/pathway

Key files:

- `src/lib/pathway-library.tsx` — the component library. It contains only
  the intake cards, nothing else can be rendered.
- `src/app/pathway/page.tsx` — the screen. It builds the OpenUI Lang
  program from the household facts held so far and renders it.
