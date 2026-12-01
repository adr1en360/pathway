import { callEngine } from "@/lib/engine-bridge";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  return callEngine("/qualify", body);
}