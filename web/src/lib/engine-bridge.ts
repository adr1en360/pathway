// Server-side bridge to the Python engine. The browser never talks to it directly,
// so there is no CORS and the engine address stays on the server.
//
// Nothing here uses a model and nothing here needs an API key.

const ENGINE = process.env.PATHWAY_ENGINE_URL ?? "http://127.0.0.1:8787";

export async function callEngine(path: string, body: unknown): Promise<Response> {
  try {
    const r = await fetch(`${ENGINE}${path}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body ?? {}),
      cache: "no-store",
    });
    const data = await r.json();
    return Response.json(data, { status: r.status });
  } catch (e) {
    return Response.json(
      {
        error: "engine_unreachable",
        detail: `The part of Pathway that works out your route did not respond.`,
        cause: String(e),
      },
      { status: 502 },
    );
  }
}
