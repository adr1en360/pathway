import { callEngine } from "@/lib/engine-bridge";

export const dynamic = "force-dynamic";

// Her typed words, read by the engine's optional model layer (src/phrase.py).
// With no key configured the engine answers with no facts, and the chat
// falls back to its keyword match and its cards. Nothing here decides a
// verdict; the facts that come back are the same values the cards produce.
export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  return callEngine("/understand", body);
}
