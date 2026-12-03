import { callEngine } from "@/lib/engine-bridge";

export const dynamic = "force-dynamic";

// The checklist's plain-English wording, from the engine's optional model layer
// (src/phrase.py). The packet sent is the engine's own document set, so the wording
// can only rephrase what the graph already worked out. With no key configured the
// engine answers phrased:false and the page renders exactly as it does today.
export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  return callEngine("/phrase", body);
}
