import { NextRequest } from "next/server";
import { forward } from "@/lib/gateway";
export function POST(req: NextRequest) {
  return forward(req, "/process-pdf", 4 * 1024 * 1024 + 16384);
}
