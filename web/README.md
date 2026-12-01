# Pathway web app

The interface for Pathway. It renders what the Python engine returns and computes no eligibility of
its own. There is no API key, no account and no model.

## Run it

Two processes. The engine owns the rules and the graph; this app owns the screens.

```bash
# terminal 1, from the repository root
python src/server.py          # engine on http://127.0.0.1:8787

# terminal 2, from this folder
npm install
npm run dev                   # app on http://localhost:3000
```

Open http://localhost:3000 and press **Use the demo family**.

You need Node 18 or later. `PATHWAY_ENGINE_URL` points the bridge at a different engine if it is not
on the default port.

## How it talks to the engine

`src/lib/engine.ts` is a client. It posts to four bridge routes under `src/app/api/`, and those proxy
to the engine over HTTP. If you find eligibility arithmetic in `engine.ts`, that is a bug: the limits,
the tests and the ordering all live in `../data/rules.json` and are evaluated by `../src/qualify.py`
and `../src/route.py` over Relate's MCP server.

If the engine is not running, the screens say so instead of showing something invented.

## Layout

```
src/app/page.tsx            intake: one fact at a time, fixed order
src/app/route/page.tsx      the ordered route, with what each step unlocks
src/app/tracker/page.tsx    step states, and the cited fix for a blocked step
src/app/checklist/page.tsx  the printable page
src/lib/engine.ts           the client: no decisions, only mapping
src/lib/store.tsx           state, and the engine call when the facts change
src/app/globals.css         the design system, tokens first
```

## Screening

Four screenshots live in `../docs/screenshots/`.