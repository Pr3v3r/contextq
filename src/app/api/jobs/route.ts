import { NextRequest } from "next/server";
import { forward } from "@/lib/gateway";
export function GET(req: NextRequest) {
  const id = req.nextUrl.searchParams.get("id");
  if (!id || !/^[a-f0-9-]{36}$/.test(id))
    return new Response(null, { status: 400 });
  return forward(req, "/jobs/" + id);
}
